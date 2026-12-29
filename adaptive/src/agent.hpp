#pragma once
#include "core.hpp"

namespace lab {
constexpr int nFeature = 23;
constexpr int forestSize = 64;
using Features = std::array<double, nFeature>;
struct Sample {
    Features x;
    double y;
};
struct Node {
    int f = -1, left = -1, right = -1;
    double threshold = 0, mean = 0;
};
// Extremely randomized regression trees. Splits use only training examples.
// Each tree draws 12 feature/cut pairs per node and maximizes the reduction
// in squared error. Leaves contain at least 10 examples.
struct Tree {
    std::vector<Node> nodes;
    int build(const std::vector<Sample>& data, const std::vector<int>& ids, int depth,
              std::mt19937_64& rng) {
        const int here = int(nodes.size()), n = int(ids.size());
        nodes.push_back({});
        double sum = 0.;
        for (int id : ids)
            sum += data[id].y;
        nodes[here].mean = sum / n;
        if (depth >= 12 || n < 20)
            return here;
        double bestGain = 0, cut = 0;
        int feature = -1;
        for (int s = 0; s < 12; s++) {
            int k = int(rng() % nFeature);
            double lo = data[ids[0]].x[k], hi = lo;
            for (auto i : ids) {
                lo = std::min(lo, data[i].x[k]);
                hi = std::max(hi, data[i].x[k]);
            }
            if (!(hi > lo))
                continue;
            double t = lo + (hi - lo) * uniform(rng);
            int l = 0;
            double total = 0;
            for (int i : ids)
                if (data[i].x[k] <= t) {
                    l++;
                    total += data[i].y;
                }
            if (l < 10 || n - l < 10)
                continue;
            double d = total / l - (sum - total) / (n - l);
            double gain = double(l) * (n - l) / n * d * d;
            if (gain > bestGain) {
                bestGain = gain;
                feature = k;
                cut = t;
            }
        }
        if (feature < 0)
            return here;
        std::vector<int> small, large;
        for (int i : ids)
            (data[i].x[feature] <= cut ? small : large).push_back(i);
        int left = build(data, small, depth + 1, rng), right = build(data, large, depth + 1, rng);
        nodes[here] = {feature, left, right, cut, sum / n};
        return here;
    }
    double predict(const Features& v) const {
        int ix = 0;
        for (int h = 0; h <= 12; h++) {
            const auto& a = nodes.at(ix);
            if (a.f == -1)
                return a.mean;
            ix = v.at(a.f) <= a.threshold ? a.left : a.right;
        }
        throw std::runtime_error("invalid tree");
    }
};
struct Estimate {
    double p = 0, correction = 0, sd = 0, center = 0, width = 0;
    bool needsFine() const { return std::abs(center - tau) <= width; }
};
inline bem::Tips project(const Sol& low, const Sol& coarse, double alpha) {
    ensure(low.lb > 0 && coarse.lb > 0, "projection without required coarse values");
    auto z = coarse.tips;
    for (int k = 0; k < 4; k++)
        z.k[k] += alpha * (coarse.tips.k[k] - low.tips.k[k]);
    return z;
}
inline double prediction(const Row& low, const Row& coarse, int j, Criterion c, double alpha) {
    auto b = project(low[0], coarse[0], alpha), h = project(low[j], coarse[j], alpha);
    const double v = driving(b, c) / driving(h, c);
    ensure(std::isfinite(v) && v > 0, "invalid projected ratio");
    return v;
}
inline Features features(const Case& g, int j, const Row& low, const Row& coarse, double p,
                         Criterion c) {
    Features x{};
    int pos = 0;
    x[pos++] = j;
    x[pos++] = g.x;
    x[pos++] = g.d;
    x[pos++] = g.a;
    const double s = ratio(coarse, j, c);
    x[pos++] = s;
    x[pos++] = p - s;
    x[pos++] = s - ratio(low, j, c);
    for (int a : {0, j})
        for (int k = 0; k < 4; k++) {
            x[pos++] = coarse[a].tips.k[k];
            x[pos++] = coarse[a].tips.k[k] - low[a].tips.k[k];
        }
    ensure(pos == nFeature, "feature count");
    return x;
}
struct Agent {
    Criterion criterion = STRAIGHT;
    double alpha = 0, screen = 0, oldTight = 0, calibration = 0, richardsonGuard = 0;
    std::array<double, 5> q{};
    std::array<Tree, forestSize> trees;
    Estimate estimate(const Case& g, int j, const Row& low, const Row& coarse) const {
        double p = prediction(low, coarse, j, criterion, alpha);
        auto x = features(g, j, low, coarse, p, criterion);
        double mean = 0, var = 0;
        for (auto& t : trees) {
            double z = t.predict(x);
            mean += z;
            var += z * z;
        }
        mean /= forestSize;
        double sd = std::sqrt(std::max(0., var / forestSize - mean * mean));
        const double shift = g.shifted() ? 1.5 : 1.;
        double u = shift * (2 * q[j] + 2 * sd + .05 * std::abs(p - ratio(coarse, j, criterion)));
        return {p, mean, sd, p + mean, u};
    }
    unsigned requestLow(const Row& coarse) const {
        unsigned m = 0;
        for (int j = 1; j <= 4; j++)
            if (std::abs(ratio(coarse, j, criterion) - tau) <= screen)
                request(m, j);
        return m;
    }
    void save(const fs::path& path) const {
        auto f = output(path);
        f << "BEM-SELECT-1 " << int(criterion) << ' ' << alpha << ' ' << screen << ' ' << oldTight << ' '
          << calibration << ' ' << richardsonGuard << '\n';
        for (double h : q)
            f << h << ' ';
        f << '\n' << forestSize << ' ' << nFeature << '\n';
        for (auto& tree : trees) {
            f << tree.nodes.size() << '\n';
            for (auto& n : tree.nodes)
                f << n.f << ' ' << n.left << ' ' << n.right << ' ' << n.threshold << ' ' << n.mean
                  << '\n';
        }
        f.close();
    }
    static Agent read(const fs::path& p) {
        Agent a;
        auto f = input(p);
        int m = -1, n = -1, h = -1;
        std::string key;
        f >> key >> m >> a.alpha >> a.screen >> a.oldTight >> a.calibration >> a.richardsonGuard;
        ensure(key == "BEM-SELECT-1" && (m == 0 || m == 1) && a.alpha > 0 && a.screen > 0, "bad model");
        a.criterion = Criterion(m);
        for (double& x : a.q)
            f >> x;
        f >> n >> h;
        ensure(n == forestSize && h == nFeature, "incompatible ensemble");
        for (auto& tree : a.trees) {
            int size = 0;
            f >> size;
            ensure(size > 0 && size < 10000, "invalid node count");
            tree.nodes.resize(size);
            for (auto& t : tree.nodes) {
                f >> t.f >> t.left >> t.right >> t.threshold >> t.mean;
                ensure(bool(f) && t.f >= -1 && t.f < nFeature, "invalid node");
            }
        }
        return a;
    }
};
struct Decision {
    unsigned low = 0, fine = 0;
    std::array<Estimate, 5> estimate{};
};
inline Decision decide(const Case& g, const Agent& agent, const Row& coarse, const Row& low) {
    Decision s;
    s.low = agent.requestLow(coarse);
    ensure(available(low) == s.low, "lower mesh calls do not match policy");
    for (int j = 1; j <= 4; j++) {
        if (has(s.low, j)) {
            auto e = agent.estimate(g, j, low, coarse);
            if (e.needsFine())
                request(s.fine, j);
            s.estimate[j] = e;
        } else {
            double v = ratio(coarse, j, agent.criterion);
            s.estimate[j] = {v, 0, 0, v, agent.screen};
        }
    }
    return s;
}
inline unsigned finish(Criterion c, const Decision& s, const Row& fine) {
    ensure(available(fine) == s.fine, "unrequested or missing high-resolution result");
    unsigned mask = 1;
    for (int j = 1; j <= 4; j++) {
        double v = has(s.fine, j) ? ratio(fine, j, c) : s.estimate[j].center;
        if (v >= tau)
            mask |= 1u << j;
    }
    return mask;
}
inline std::vector<Decision> runAgent(const Cases& cases, const Agent& agent, const fs::path& dir,
                                      bool progress) {
    fs::create_directories(dir);
    auto time = timings(dir / "timing.csv");
    Timer totalTime;
    const size_t n = cases.size();
    const auto crit = agent.criterion;
    Grid coarse, low, fine;
    Mask lower(n), upper(n);
    std::vector<Decision> choices(n);
    auto c0 = solveJobs(cases, Mask(n, all), 32, coarse, progress);
    c0.dump(time, "initial");
    time.flush();
    for (size_t i = 0; i < n; i++)
        lower[i] = agent.requestLow(coarse[i]);
    auto c1 = solveJobs(cases, lower, 24, low, progress);
    c1.dump(time, "diagnostic");
    time.flush();
    auto gates = output(dir / "gate.csv");
    gates << "id,low_mask,fine_mask,coarse_choice,predicted_choice\n";
    auto audit = output(dir / "bands.csv");
    audit << "id,action,S32,uses24,projection,residual_prediction,tree_sd,center,width,request96\n";
    for (size_t i = 0; i < n; i++) {
        choices[i] = decide(cases[i], agent, coarse[i], low[i]);
        const auto& s = choices[i];
        upper[i] = s.fine;
        int pick = 0;
        for (int j = 1; j <= 4; j++) {
            auto& z = s.estimate[j];
            if (z.center >= tau)
                pick = j;
            audit << cases[i].id << ',' << j << ',' << ratio(coarse[i], j, crit) << ',' << has(s.low, j)
                  << ',' << z.p << ',' << z.correction << ',' << z.sd << ',' << z.center << ','
                  << z.width << ',' << has(s.fine, j) << '\n';
        }
        gates << cases[i].id << ',' << s.low << ',' << s.fine << ',' << highest(bits(coarse[i], crit))
              << ',' << pick << '\n';
    }
    // Close both logs before requesting even one fine solve.
    gates.close();
    audit.close();
    auto c2 = solveJobs(cases, upper, 96, fine, progress);
    c2.dump(time, "precision");
    time.flush();
    auto out = output(dir / "decisions.csv");
    out << "id,accepted_mask,action,low_calls,fine_calls\n";
    for (size_t i = 0; i < n; i++) {
        auto mask = finish(crit, choices[i], fine[i]);
        out << cases[i].id << ',' << mask << ',' << highest(mask) << ',' << pop(lower[i]) << ','
            << pop(upper[i]) << '\n';
    }
    out.close();
    total(time, totalTime, "decision_total");
    writeGrid(dir / "n32.csv", cases, coarse);
    writeGrid(dir / "n24.csv", cases, low);
    writeGrid(dir / "queried96.csv", cases, fine);
    total(time, totalTime, "including_grid_exports");
    std::cout << label(crit) << " geometries=" << n << " N32=" << c0.calls << " N24=" << c1.calls
              << " N96=" << c2.calls << "\n";
    return choices;
}
} // namespace lab
