#include "policy.hpp"
using namespace lab;
namespace {
constexpr int folds = 6;
struct Row {
    State s;
    V truth;
    int fold;
    std::string id;
    int step;
};
using Rows = std::vector<Row>;
Rows loadRows(const fs::path& cases, const fs::path& states, char splitName) {
    auto c = readCases(cases);
    auto f = input(states);
    std::string line;
    std::getline(f, line);
    require(line.find("id,step,L_I,L_II,M_I,M_II,P_I,P_II,H_I,H_II,") == 0, "bad labels");
    std::map<std::string, int> group;
    for (auto& q : c)
        group[q.key()] = 0;
    require(int(group.size()) >= folds, "too few plates");
    std::vector<int> fold(group.size());
    std::iota(fold.begin(), fold.end(), 0);
    std::mt19937_64 rng(61127);
    for (size_t j = fold.size(); j > 1; j--)
        std::swap(fold[j - 1], fold[rng() % j]);
    size_t counter = 0;
    for (auto& v : group)
        v.second = fold[counter++] % folds;
    Rows out;
    for (auto& q : c) {
        require(q.id[0] == splitName, "wrong split");
        Path p = q.initial;
        for (int j = 0; j < blocks; j++) {
            std::getline(f, line);
            auto v = split(line);
            require(v.size() == 16 && q.id == v[0] && integer(v[1]) == j + 1, "states out of order");
            auto pair = [&](int i) { return V{number(v[i]), number(v[i + 1])}; };
            Estimate cheap{pair(2), pair(4), number(v[14]), number(v[15])};
            V target = pair(8) * 2 - pair(6);
            out.push_back({observe(q, p, j, cheap), target, group.at(q.key()), q.id, j + 1});
            auto a = action(p, target, q.sigma[j]);
            advance(p, a, q);
            require((p.back() * 100 - pair(10)).norm() < 1.e-8 &&
                        std::abs(number(v[12]) - a.angle) < 1.e-7 &&
                        std::abs(number(v[13]) - a.mm) < 1.e-9,
                    "state mismatch");
        }
    }
    require(!std::getline(f, line), "trailing data");
    return out;
}
// X is p x n, in Fortran column-major format. Recall that all rows
// from one physical geometry are omitted together during cross-fitting.
struct System {
    int p;
    std::vector<double> gram, rhs;
    System(const Rows& rows, int degree, int omit) {
        p = int(expand(X{}, degree).size());
        std::vector<double> Xmat, Y;
        Xmat.reserve(rows.size() * p);
        Y.reserve(rows.size() * 2);
        for (auto& r : rows)
            if (r.fold != omit) {
                auto x = expand(r.s.x, degree);
                Xmat.insert(Xmat.end(), x.begin(), x.end());
                auto e = r.truth - r.s.base;
                Y.push_back(e.x);
                Y.push_back(e.y);
            }
        int n = int(Y.size() / 2), k = 2;
        double one = 1, zero = 0;
        char N = 'N', T = 'T';
        gram.resize(p * p);
        rhs.resize(p * k);
        bem::dgemm_(&N, &T, &p, &p, &n, &one, Xmat.data(), &p, Xmat.data(), &p, &zero, gram.data(), &p);
        bem::dgemm_(&N, &T, &p, &k, &n, &one, Xmat.data(), &p, Y.data(), &k, &zero, rhs.data(), &p);
    }
    Ridge fit(int degree, double lambda) const {
        auto A = gram, B = rhs;
        int n = p, k = 2, info = 0;
        for (int i = 1; i < p; i++)
            A[i + p * i] += lambda;
        std::vector<int> piv(p);
        dgesv_(&n, &k, A.data(), &n, piv.data(), B.data(), &n, &info);
        require(info == 0, "ridge system failed");
        Ridge m{degree, lambda, {}};
        for (int i = 0; i < p; i++)
            m.beta.push_back({B[i], B[i + p]});
        return m;
    }
};
struct RiskRow {
    RiskX x;
    double y;
};
int grow(Tree& t, const std::vector<RiskRow>& data, const std::vector<int>& idx, int depth,
         std::mt19937_64& rng) {
    int j = int(t.nodes.size()), n = int(idx.size());
    double tot = 0;
    for (int i : idx)
        tot += data[i].y;
    t.nodes.push_back({-1, -1, -1, 0, tot / n});
    if (n < 16 || depth == depthLimit)
        return j;
    double best = 0, cut = 0;
    int col = -1;
    for (int s = 0; s < 24; s++) {
        int f = int(rng() % riskP);
        double lo = data[idx[0]].x[f], hi = lo;
        for (int i : idx) {
            lo = std::min(lo, data[i].x[f]);
            hi = std::max(hi, data[i].x[f]);
        }
        if (!(hi > lo))
            continue;
        double split = lo + (hi - lo) * uniform(rng), sum = 0;
        int left = 0;
        for (int i : idx)
            if (data[i].x[f] <= split) {
                sum += data[i].y;
                left++;
            }
        if (left < 8 || n - left < 8)
            continue;
        double d = sum / left - (tot - sum) / (n - left);
        double gain = double(left) * (n - left) * d * d / n;
        if (gain > best) {
            best = gain;
            cut = split;
            col = f;
        }
    }
    if (col < 0)
        return j;
    std::vector<int> L, R;
    for (int i : idx)
        (data[i].x[col] <= cut ? L : R).push_back(i);
    int a = grow(t, data, L, depth + 1, rng), b = grow(t, data, R, depth + 1, rng);
    t.nodes[j] = {col, a, b, cut, tot / n};
    return j;
}
double err(const Row& r, V v) {
    return (r.s.propose(v).offset() - r.s.propose(r.truth).offset()).norm();
}
struct Config {
    int degree;
    double lambda;
    std::vector<V> oof;
};
} // namespace
int main(int argc, char** argv) try {
    require(argc == 6, "fit train.csv train_states.csv cal.csv cal_states.csv output_dir");
    Timer time;
    auto train = loadRows(argv[1], argv[2], 'T'), cal = loadRows(argv[3], argv[4], 'V');
    fs::path dir = argv[5];
    Policy policy;
    auto report = output(dir / "crossfit.csv");
    report << "degree,lambda,mean_mm,p95_mm,max_mm,objective_mm\n";
    std::vector<Config> configs;
    for (int degree : {1, 2, 3}) {
        size_t first = configs.size();
        for (double lambda : {.001, .01, .1, 1., 10.})
            configs.push_back({degree, lambda, std::vector<V>(train.size())});
        parallel(folds, [&](int f) {
            System a(train, degree, f);
            for (size_t c = first; c < configs.size(); c++) {
                auto& cfg = configs[c];
                Ridge m = a.fit(degree, cfg.lambda);
                for (size_t i = 0; i < train.size(); i++)
                    if (train[i].fold == f)
                        cfg.oof[i] = m.predict(train[i].s);
            }
        });
    }
    double opt = 1.e99;
    size_t best = 0;
    for (size_t c = 0; c < configs.size(); c++) {
        auto& cfg = configs[c];
        std::vector<double> errors;
        for (size_t i = 0; i < train.size(); i++)
            errors.push_back(err(train[i], cfg.oof[i]));
        double m = mean(errors), p = quantile(errors, .95), loss = m + .25 * p;
        report << cfg.degree << ',' << cfg.lambda << ',' << m << ',' << p << ',' << quantile(errors, 1)
               << ',' << loss << '\n';
        if (loss < opt) {
            best = c;
            opt = loss;
        }
    }
    auto& win = configs[best];
    policy.model = System(train, win.degree, -1).fit(win.degree, win.lambda);
    std::vector<RiskRow> rdata;
    auto oof = output(dir / "oof.csv");
    oof << "id,step,fold,estimated_I,estimated_II,error_mm\n";
    for (size_t i = 0; i < train.size(); i++) {
        auto& r = train[i];
        auto z = win.oof[i];
        double error = err(r, z);
        rdata.push_back({riskX(r.s, z), error});
        oof << r.id << ',' << r.step << ',' << r.fold << ',' << z.x << ',' << z.y << ',' << error
            << '\n';
    }
    std::vector<int> idx(train.size());
    std::iota(idx.begin(), idx.end(), 0);
    parallel(ntree, [&](int i) {
        std::mt19937_64 rng(711709ULL + 1987ULL * i);
        grow(policy.forest[i], rdata, idx, 0, rng);
    });
    auto check = output(dir / "calibration.csv");
    check << "id,step,score_mm,guard,raw_error_mm,learned_error_mm,refine\n";
    auto grid = output(dir / "risk_grid.csv");
    grid << "sd_weight,floor,threshold_mm,refinements,remaining_mse_mm2\n";
    double bestRisk = 1.e90, bestSD = 0, bestFloor = 0;
    for (double w : {0., .25, 1.})
        for (double f : {.05, .10, .15}) {
            policy.spread = w;
            policy.floor = f;
            std::vector<double> scores;
            std::vector<Decision> decisions;
            for (auto& r : cal) {
                auto d = policy.decide(r.s);
                scores.push_back(d.score);
                decisions.push_back(d);
            }
            double t = quantile(scores, .95), loss = 0;
            int used = 0;
            for (size_t j = 0; j < cal.size(); j++) {
                if (scores[j] > t || decisions[j].guard) {
                    used++;
                    continue;
                }
                double e = err(cal[j], decisions[j].corrected);
                loss += e * e / cal.size();
            }
            grid << w << ',' << f << ',' << t << ',' << used << ',' << loss << '\n';
            if (loss < bestRisk) {
                bestRisk = loss;
                bestSD = w;
                bestFloor = f;
            }
        }
    policy.spread = bestSD;
    policy.floor = bestFloor;
    std::vector<double> scores, base, learn, passed;
    for (auto& r : cal)
        scores.push_back(policy.decide(r.s).score);
    policy.threshold = quantile(scores, .95);
    int count = 0, guards = 0;
    for (auto& r : cal) {
        auto d = policy.decide(r.s);
        double raw = err(r, r.s.base), e = err(r, d.corrected);
        bool fine = d.guard || d.score > policy.threshold;
        count += fine;
        guards += d.guard;
        base.push_back(raw);
        learn.push_back(e);
        passed.push_back(fine ? 0. : e);
        check << r.id << ',' << r.step << ',' << d.score << ',' << d.guard << ',' << raw << ',' << e
              << ',' << fine << '\n';
    }
    policy.save(dir / "policy.txt");
    auto copy = Policy::load(dir / "policy.txt");
    for (auto& r : cal)
        require(copy.decide(r.s).score == policy.decide(r.s).score, "model roundtrip");
    auto summary = output(dir / "fit.csv");
    summary << "train_steps,cal_steps,degree,lambda,coeff_per_mode,threshold_mm,calls,guards,mean_ext_"
               "mm,mean_learned_mm,mean_gated_mm,p95_gated_mm,wall_s,cpu_s\n";
    summary << train.size() << ',' << cal.size() << ',' << win.degree << ',' << win.lambda << ','
            << policy.model.beta.size() << ',' << policy.threshold << ',' << count << ',' << guards
            << ',' << mean(base) << ',' << mean(learn) << ',' << mean(passed) << ','
            << quantile(passed, .95) << ',' << time.wall() << ',' << time.proc() << '\n';
    std::cout << "degree " << win.degree << " lambda " << win.lambda << " threshold " << policy.threshold
              << " mm, " << count << "/" << cal.size() << " requested on calibration states\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
