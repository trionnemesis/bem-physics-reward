#pragma once
#include "base.hpp"
namespace lab {
// State available BEFORE requesting precision. No case id, split, timestep
// label, target coordinates, future tractions or high-grid features.
constexpr int P = 28;
using X = std::array<double, P>;
struct State {
    X x;
    V base;
    double scale, psi;
    Move propose(V F) const {
        auto K = F * scale;
        auto d = kink::tip(K.x, K.y);
        return {K, d.degrees, psi + d.degrees, d.driving,
                1000. * cycles * ParisC * std::pow(d.driving, 3)};
    }
};
inline State observe(const Spec& g, const Path& p, int step, const Estimate& z) {
    int n = int(p.size()) - 1;
    auto leg = [&](int i) { return p[i] - p[i - 1]; };
    auto bend = [&](int i) {
        if (i < 2)
            return 0.;
        return delta(bearing(leg(i)), bearing(leg(i - 1))) / 35.;
    };
    double length = arclength(p), psi = heading(p);
    double l1 = leg(1).norm(), l = leg(n).norm();
    double a = bend(n), b = bend(n - 1), c = bend(n - 2);
    double y = n >= 2 ? std::log(l / .006) : 0.;
    double v = n >= 3 ? std::log(l / leg(n - 1).norm()) : 0.;
    double w = n >= 4 ? std::log(leg(n - 1).norm() / leg(n - 2).norm()) : 0.;
    V D = z.mid - z.low, H = z.rich(), h = p.back() - V{g.hx, g.hy} * .01;
    double hole = g.r > 0 ? std::pow(.01 * g.r / h.norm(), 2) : 0;
    X x{(H.x - .85) / .17,
        H.y / .24,
        D.x / .009,
        D.y / .009,
        D.norm() / .012,
        psi / 25.,
        g.tau[step] / .12,
        a,
        std::abs(a),
        b,
        std::abs(b),
        c,
        delta(psi, bearing(p.back() - p.front())) / 24.,
        y,
        v,
        w,
        n == 1 ? 1. : 0.,
        n == 2 ? 1. : 0.,
        n == 3 ? 1. : 0.,
        1. / std::sqrt(n),
        (l1 - .2) / .02,
        (length - l1) / .12,
        hole / .12,
        hole * h.x / .024,
        h.y / .80,
        bearing(leg(1)) / 8.,
        (p.back().x) / .18,
        std::abs(H.y) / .24};
    return {x, H, g.sigma[step] * std::sqrt(.05 * pi * length), psi};
}
// Ridge on fixed, physically scaled linear or polynomial features. The
// targets are the two signed residuals about the two-grid extrapolation.
inline std::vector<double> expand(const X& x, int degree) {
    std::vector<double> v{1.};
    v.reserve(720);
    v.insert(v.end(), x.begin(), x.end());
    if (degree >= 2)
        for (int i = 0; i < P; i++)
            for (int j = 0; j <= i; j++)
                v.push_back(x[i] * x[j]);
    if (degree >= 3) {
        constexpr int p[] = {0, 1, 2, 3, 4, 7, 8, 9, 13, 14, 19, 22};
        for (int i = 0; i < 12; i++)
            for (int j = 0; j <= i; j++)
                for (int k = 0; k <= j; k++)
                    v.push_back(x[p[i]] * x[p[j]] * x[p[k]]);
    }
    return v;
}
struct Ridge {
    int degree = 0;
    double lambda = 0;
    std::vector<V> beta;
    V predict(const State& s) const {
        if (!degree)
            return s.base;
        auto x = expand(s.x, degree);
        V y = s.base;
        for (size_t i = 0; i < x.size(); i++)
            y = y + beta[i] * x[i];
        return y;
    }
};
constexpr int riskP = P + 8, ntree = 64, depthLimit = 11;
using RiskX = std::array<double, riskP>;
inline RiskX riskX(const State& s, V F) {
    RiskX x{};
    std::copy(s.x.begin(), s.x.end(), x.begin());
    Move a = s.propose(F), b = s.propose(s.base);
    x[P] = a.mm;
    x[P + 1] = std::abs(a.turn);
    x[P + 2] = std::abs(F.x - s.base.x);
    x[P + 3] = std::abs(F.y - s.base.y);
    x[P + 4] = (a.offset() - b.offset()).norm();
    x[P + 5] = std::abs(a.mm - b.mm);
    x[P + 6] = std::abs(a.angle - b.angle);
    x[P + 7] = a.mm * s.x[4];
    return x;
}
struct Node {
    int col = -1, l = -1, r = -1;
    double cut = 0, mean = 0;
};
struct Tree {
    std::vector<Node> nodes;
    double predict(const RiskX& x) const {
        int j = 0;
        for (int d = 0; d <= depthLimit; d++) {
            auto& t = nodes.at(j);
            if (t.col < 0)
                return t.mean;
            j = x.at(t.col) <= t.cut ? t.l : t.r;
        }
        throw std::runtime_error("tree depth exceeded");
    }
};
struct Decision {
    V corrected;
    double score;
    bool guard;
};
struct Policy {
    Ridge model;
    std::array<Tree, ntree> forest;
    double threshold = 0., spread = 0., floor = 0.;
    Decision decide(const State& s) const {
        V z = model.predict(s);
        if (!(z.x > 0 && std::isfinite(z.x + z.y)))
            return {s.base, 1.e3, true};
        RiskX x = riskX(s, z);
        double pred = 0, second = 0;
        for (auto& t : forest) {
            double z = t.predict(x);
            pred += z;
            second += z * z;
        }
        pred /= ntree;
        double sd = std::sqrt(std::max(0., second / ntree - pred * pred));
        // The floor protects against very large actions far outside the
        // training distribution. No oracle error is queried here.
        return {z, std::max(pred + spread * sd, floor * x[P + 4]),
                x[P + 6] > 3. || x[P + 5] > .05 * x[P]};
    }
    void save(fs::path file) const {
        auto f = output(file);
        f << "BEM_PATH_R2 " << P << ' ' << ntree << ' ' << model.degree << ' ' << model.lambda << ' '
          << spread << ' ' << floor << ' ' << threshold << '\n';
        for (auto q : model.beta)
            f << q.x << ' ' << q.y << '\n';
        for (auto& t : forest) {
            f << t.nodes.size() << '\n';
            for (auto& z : t.nodes)
                f << z.col << ' ' << z.l << ' ' << z.r << ' ' << z.cut << ' ' << z.mean << '\n';
        }
    }
    static Policy load(fs::path file) {
        auto f = input(file);
        Policy m;
        int p = 0, k = 0;
        std::string tag;
        f >> tag >> p >> k >> m.model.degree >> m.model.lambda >> m.spread >> m.floor >> m.threshold;
        require(tag == "BEM_PATH_R2" && p == P && k == ntree && m.model.degree >= 1 &&
                    m.model.degree <= 3 && m.threshold > 0,
                "model header");
        m.model.beta.resize(expand(X{}, m.model.degree).size());
        for (auto& v : m.model.beta)
            f >> v.x >> v.y;
        for (auto& t : m.forest) {
            int n = 0;
            f >> n;
            require(n > 0 && n <= 4095, "model tree");
            t.nodes.resize(n);
            for (auto& z : t.nodes)
                f >> z.col >> z.l >> z.r >> z.cut >> z.mean;
        }
        require(bool(f), "truncated policy");
        return m;
    }
};
} // namespace lab
