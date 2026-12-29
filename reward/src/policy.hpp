#pragma once
#include "design.hpp"
#include <numeric>
#include <random>
#include <limits>
#include <map>
extern "C" void cblas_dgemm(int, int, int, int, int, int, double, const double*, int, const double*, int,
                            double, double*, int);
namespace learner {
constexpr int H = 896, D = H + 1, K = actions;
constexpr double temperature = .08, lambda = .01, rate = .003;
using Vec = std::vector<double>;
struct Example {
    Row base{};
    std::array<double, H> h{};
};
struct Target {
    Row score{}, s{};
};
struct Affine {
    std::array<double, H> mean{}, sd{};
    Vec weights = Vec(K * D); // five rows, last column is bias
    Row logits(const Example& x) const {
        Row y = x.base;
        for (int j = 0; j < K; j++) {
            y[j] += weights[j * D + H];
            for (int i = 0; i < H; i++)
                y[j] += weights[j * D + i] * (x.h[i] - mean[i]) / sd[i];
        }
        return y;
    }
    void save(const std::string& path) const {
        auto out = output(path);
        out << std::setprecision(17) << "bem-qwen-v1\n";
        for (auto v : mean)
            out << v << " ";
        out << "\n";
        for (auto v : sd)
            out << v << " ";
        out << "\n";
        for (auto v : weights)
            out << v << " ";
        out << "\n";
    }
    void load(const std::string& path) {
        std::ifstream in(path);
        in.exceptions(std::ios::failbit | std::ios::badbit);
        std::string s;
        in >> s;
        if (s != "bem-qwen-v1")
            throw std::runtime_error("wrong adapter version");
        for (auto& v : mean)
            in >> v;
        for (auto& v : sd) {
            in >> v;
            if (v <= 0)
                throw std::runtime_error("bad scale");
        }
        for (auto& v : weights)
            in >> v;
    }
};
inline std::vector<Example> features(const std::vector<Case>& cases, const std::string& path) {
    std::ifstream in(path);
    std::vector<Example> data(cases.size());
    for (size_t i = 0; i < cases.size(); i++) {
        std::string id;
        in >> id;
        if (id != cases[i].id())
            throw std::runtime_error("feature key mismatch at " + cases[i].id() + " in " + path);
        for (double& v : data[i].base)
            in >> v;
        for (double& v : data[i].h)
            in >> v;
        if (!in)
            throw std::runtime_error("truncated features");
    }
    std::string extra;
    if (in >> extra)
        throw std::runtime_error("unexpected extra feature rows");
    return data;
}
inline std::vector<Target> labels(const std::vector<Case>& cases, const std::string& path) {
    std::ifstream in(path);
    std::vector<Target> d(cases.size());
    std::string line;
    std::getline(in, line);
    for (size_t i = 0; i < cases.size(); i++)
        for (int j = 0; j < K; j++) {
            if (!std::getline(in, line))
                throw std::runtime_error("missing row in " + path);
            std::istringstream ss(line);
            std::array<std::string, 17> fields;
            for (auto& v : fields)
                if (!std::getline(ss, v, ','))
                    throw std::runtime_error("CSV fields");
            if (fields[0] != cases[i].id() || fields[1] != cases[i].split() || std::stoi(fields[5]) != j)
                throw std::runtime_error("invalid CSV ordering");
            d[i].s[j] = std::stod(fields[13]);
            d[i].score[j] = reward(j, d[i].s[j]);
            if (d[i].score[j] != std::stod(fields[14]))
                throw std::runtime_error("inconsistent score");
        }
    if (std::getline(in, line))
        throw std::runtime_error("extra label rows");
    return d;
}
inline Row probs(const Row& z) {
    auto m = *std::max_element(z.begin(), z.end());
    Row p{};
    double total = 0;
    for (int i = 0; i < K; i++)
        total += p[i] = std::exp(z[i] - m);
    if (!(total > 0))
        throw std::runtime_error("bad softmax");
    for (auto& q : p)
        q /= total;
    return p;
}
enum class Loss { Exact, CE, Sampled };
// Derivative wrt the five candidate logits. This minimizes -E[r]-T*H,
// or the supervised cross-entropy. In sampled mode only four rewards per
// context enter the gradient, with a leave-one-out baseline.
inline Row gradient(const Row& z, const Row& r, Loss mode, std::mt19937& rng) {
    auto p = probs(z);
    if (mode == Loss::CE) {
        p[best(r)] -= 1.;
        return p;
    }
    double ez = 0, er = 0;
    for (int j = 0; j < K; j++) {
        ez += p[j] * z[j];
        if (mode == Loss::Exact)
            er += p[j] * r[j];
    }
    Row g{};
    for (int j = 0; j < K; j++) {
        g[j] = p[j] * temperature * (z[j] - ez);
        if (mode == Loss::Exact)
            g[j] += p[j] * (er - r[j]);
    }
    if (mode == Loss::Sampled) {
        std::array<int, 4> drawn{};
        double total = 0;
        for (auto& a : drawn) {
            double u = rng() / 4294967296.;
            while (a < K - 1 && u >= p[a]) {
                u -= p[a];
                a++;
            }
            total += r[a];
        }
        // baseline = (total - r[a])/3, sum of the four advantages is zero.
        for (auto a : drawn)
            g[a] -= (r[a] - total / 4.) / 3.;
    }
    return g;
}
struct Fit {
    Affine selected;
    int epoch = 0;
    double validation = -1e9;
};
inline Fit fit(const std::vector<Case>& cases, const std::vector<Example>& data,
               const std::vector<Target>& coarse, Loss mode, unsigned seed, bool shuffle,
               std::ostream& log, const std::string& name) {
    std::mt19937 rng(seed);
    std::vector<int> train, val;
    for (int i = 0; i < int(cases.size()); i++) {
        if (cases[i].split() == "train")
            train.push_back(i);
        if (cases[i].split() == "val")
            val.push_back(i);
    }
    int n = int(train.size());
    if (!n || val.empty())
        throw std::runtime_error("empty split");
    Affine model;
    Fit fit;
    for (int i : train)
        for (int h = 0; h < H; h++)
            model.mean[h] += data[i].h[h] / n;
    for (int i : train)
        for (int h = 0; h < H; h++) {
            auto x = data[i].h[h] - model.mean[h];
            model.sd[h] += x * x / n;
        }
    for (double& x : model.sd)
        x = std::max(1e-6, std::sqrt(x));
    Vec X(n * D, 1), Z(n * K), G(K * D), u(K * D), v(K * D);
    for (int i = 0; i < n; i++)
        for (int h = 0; h < H; h++)
            X[i * D + h] = (data[train[i]].h[h] - model.mean[h]) / model.sd[h];
    auto label_idx = train;
    if (shuffle)
        for (int i = n - 1; i > 0; i--)
            std::swap(label_idx[i], label_idx[rng() % (i + 1)]);
    for (int step = 1; step <= 150; step++) {
        cblas_dgemm(101, 111, 112, n, K, D, 1., X.data(), D, model.weights.data(), D, 0., Z.data(), K);
        for (int i = 0; i < n; i++) {
            Row z = data[train[i]].base;
            for (int j = 0; j < K; j++)
                z[j] += Z[i * K + j];
            auto g = gradient(z, coarse[label_idx[i]].score, mode, rng);
            for (int j = 0; j < K; j++)
                Z[i * K + j] = g[j];
        }
        cblas_dgemm(101, 112, 111, K, D, n, 1. / n, Z.data(), K, X.data(), D, 0., G.data(), D);
        double a = 1 - std::pow(.9, step), b = 1 - std::pow(.999, step);
        for (int k = 0; k < K * D; k++) {
            double g = G[k] + lambda * model.weights[k];
            u[k] = .9 * u[k] + .1 * g;
            v[k] = .999 * v[k] + .001 * g * g;
            model.weights[k] -= rate * (u[k] / a) / (std::sqrt(v[k] / b) + 1e-8);
        }
        if (step % 5 == 0) {
            double score = 0;
            for (int i : val)
                score += coarse[i].score[best(model.logits(data[i]))];
            score /= val.size();
            log << name << "," << step << "," << score << "\n";
            if (score > fit.validation)
                fit = {model, step, score};
        }
    }
    return fit;
}
inline int fixed_choice(const std::vector<Case>& cases, const std::vector<Target>& train) {
    Row sum{};
    for (size_t i = 0; i < cases.size(); i++)
        if (cases[i].split() == "train")
            for (int j = 0; j < K; j++)
                sum[j] += train[i].score[j];
    return best(sum);
}
inline int neighbors(Case c, const std::vector<Case>& cases, const std::vector<Target>& train) {
    std::vector<std::pair<int, int>> dist;
    for (int i = 0; i < int(cases.size()); i++)
        if (cases[i].split() == "train") {
            int dx = (c.x - cases[i].x) / 2, dy = (c.d - cases[i].d) / 6, da = (c.a - cases[i].a) / 2;
            dist.emplace_back(dx * dx + dy * dy + da * da, i);
        }
    std::nth_element(dist.begin(), dist.begin() + 4, dist.end());
    Row sum{};
    for (auto [r, i] : dist)
        if (r <= dist[4].first)
            for (int j = 0; j < K; j++)
                sum[j] += train[i].score[j];
    return best(sum);
}
} // namespace learner
