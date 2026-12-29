#pragma once
#include "policy.hpp"
namespace lab {
struct Counts {
    int L = 0, M = 0, Pm = 0, H = 0, D = 0;
    Counts& operator+=(const Counts& b) {
        L += b.L;
        M += b.M;
        Pm += b.Pm;
        H += b.H;
        D += b.D;
        return *this;
    }
    void write(std::ostream& f) const { f << L << ',' << M << ',' << Pm << ',' << H << ',' << D; }
};
struct Trace {
    std::string rows;
    Counts counts;
    double wall = 0;
    int guards = 0;
};
inline std::vector<int> randomSchedule(int n, int k) {
    require(k >= 0 && k <= n, "schedule out of range");
    std::vector<int> a(n), mask(n);
    std::iota(a.begin(), a.end(), 0);
    std::mt19937_64 g(914734);
    for (int i = 0; i < k; i++) {
        int j = i + int(g() % (n - i));
        std::swap(a[i], a[j]);
        mask[a[i]] = 1;
    }
    return mask;
}
inline void rollout(const std::string& mode, const Cases& c, const Policy* model, const fs::path& dir,
                    int quota = 0) {
    Timer timer;
    const bool half = mode == "half", dense = mode == "dense",
               reference = mode == "reference" || dense || half;
    const bool medium = mode == "medium", extrap = mode == "extrapolate", fixed = mode == "periodic",
               matched = mode == "matched";
    const bool estimate = mode == "learned", agent = mode == "agent";
    const bool learned = agent || estimate || fixed || matched;
    const bool useHigh = reference || agent || fixed || matched;
    require(learned || medium || extrap || reference, "unknown mode");
    require(learned == (model != nullptr), "unexpected/missing model");
    const int subdivisions = half ? 2 : 1;
    std::vector<Mesh> levels;
    if (!reference) {
        if (!medium)
            levels.push_back(coarse.a);
        levels.push_back(coarse.b);
    }
    const MF target = dense ? higher : high;
    if (useHigh) {
        levels.push_back(target.a);
        levels.push_back(target.b);
    }
    Bank bank;
    bank.prepare(c, levels);
    auto mask = randomSchedule(int(c.size() * blocks), matched ? quota : 0);
    double setup = timer.wall();
    std::vector<Trace> traces(c.size());
    int done = 0;
    parallel(c.size(), [&](int i) {
        Timer clock;
        auto& tr = traces[i];
        auto& q = c[i];
        Path p = q.initial;
        double arc = 0;
        std::ostringstream f;
        f << std::setprecision(17);
        for (int j = 0; j < blocks * subdivisions; j++) {
            int h = j / subdivisions;
            double tau = q.tau[h], sigma = q.sigma[h];
            bool refine = reference;
            double minU = 1.e100, aux = 0;
            Counts count;
            auto solve = [&](Mesh z, int& cnt) {
                auto y = bank.at(q, z, p, tau);
                cnt++;
                minU = std::min(minU, y.min_jump);
                aux = std::max(aux, y.balance);
                return kvec(y);
            };
            V lo{}, mid{}, pred{}, pre{}, hi{}, deep{}, F{};
            Decision decision{};
            if (!reference) {
                if (!medium)
                    lo = solve(coarse.a, count.L);
                mid = solve(coarse.b, count.M);
                Estimate cheap{lo, mid, minU, aux};
                pred = medium ? mid : cheap.rich();
                if (learned) {
                    auto s = observe(q, p, h, cheap);
                    decision = model->decide(s);
                    pred = decision.corrected;
                    if (agent)
                        refine = decision.guard || decision.score > model->threshold;
                    else if (fixed)
                        refine = h == 7;
                    else if (matched)
                        refine = mask[i * blocks + h];
                    if (decision.guard)
                        tr.guards++;
                }
                F = pred;
            }
            if (refine) {
                if (dense) {
                    hi = solve(target.a, count.H);
                    deep = solve(target.b, count.D);
                    F = deep * 2 - hi;
                } else {
                    pre = solve(target.a, count.Pm);
                    hi = solve(target.b, count.H);
                    F = hi * 2 - pre;
                }
            }
            auto a = action(p, F, sigma, cycles / subdivisions);
            V start = p.back();
            double psi = heading(p);
            advance(p, a, q);
            arc += a.mm;
            f << q.id << ',' << j + 1 << ',' << (j + 1) * cycles / subdivisions << ',' << sigma << ','
              << tau << ',' << start.x * 100 << ',' << start.y * 100 << ',' << 100 * p.back().x << ','
              << 100 * p.back().y << ',' << psi << ',' << a.turn << ',' << a.angle << ',' << a.mm << ','
              << arc << ',' << F.x << ',' << F.y << ',' << a.K.x << ',' << a.K.y << ',' << a.drive
              << ',';
            if (learned)
                f << decision.score;
            f << ',' << decision.guard << ',' << refine << ',';
            count.write(f);
            tr.counts += count;
            auto pair = [&](V v, bool flag) {
                if (flag)
                    f << ',' << v.x << ',' << v.y;
                else
                    f << ",,";
            };
            pair(lo, count.L);
            pair(mid, count.M);
            pair(pred, !reference);
            pair(pre, count.Pm);
            pair(hi, count.H);
            pair(deep, count.D);
            f << ',' << minU << ',' << aux << '\n';
        }
        tr.rows = f.str();
        tr.wall = clock.wall();
#pragma omp critical
        {
            done++;
            if (done % 48 == 0)
                std::cerr << mode << " " << done << "/" << c.size() << " (" << timer.wall() << " s)\n";
        }
    });
    auto f = output(dir / "steps.csv"), t = output(dir / "paths.csv");
    f << "id,step,cycles,dsigma_MPa,tau_ratio,x0_mm,y0_mm,x_mm,y_mm,previous_deg,turn_deg,angle_deg,"
         "step_mm,growth_mm,FI,FII,dKI,dKII,dKtheta,score_mm,guard,refine,L,M,P,H,D,L_I,L_II,M_I,M_II,"
         "pred_I,pred_II,P_I,P_II,H_I,H_II,D_I,D_II,min_U,max_aux\n";
    t << "id,L,M,P,H,D,guards,elapsed_s\n";
    Counts sum;
    int guards = 0;
    for (size_t i = 0; i < c.size(); i++) {
        auto& tr = traces[i];
        f << tr.rows;
        t << c[i].id << ',';
        tr.counts.write(t);
        t << ',' << tr.guards << ',' << tr.wall << '\n';
        sum += tr.counts;
        guards += tr.guards;
    }
    f.close();
    t.close();
    if (matched)
        require(sum.H == quota, "unmatched count");
    auto u = output(dir / "timing.csv");
    u << "mode,paths,steps,threads,setup_s,wall_s,cpu_s,L,M,P,H,D,guards\n"
      << mode << ',' << c.size() << ',' << c.size() * blocks * subdivisions << ','
      << omp_get_max_threads() << ',' << setup << ',' << timer.wall() << ',' << timer.proc() << ',';
    sum.write(u);
    u << ',' << guards << '\n';
    std::cout << mode << ": " << c.size() << " paths, H=" << sum.H << ", " << timer.wall() << " s\n";
}
} // namespace lab
