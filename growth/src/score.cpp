#include "base.hpp"
using namespace lab;
namespace {
struct Step {
    int cycles;
    V start, tip;
    double angle, turn, mm, growth, tau, sigma;
    int fine;
};
using Sequence = std::vector<Step>;
using Database = std::map<std::string, Sequence>;
Database read(const fs::path& file) {
    auto f = input(file);
    std::string line;
    std::getline(f, line);
    require(line.find("id,step,cycles,dsigma_MPa,tau_ratio,x0_mm,y0_mm,x_mm,y_mm,previous_deg,turn_deg,"
                      "angle_deg,step_mm,growth_mm,") == 0,
            "bad step header");
    Database db;
    while (std::getline(f, line)) {
        auto r = split(line);
        require(r.size() == 41, "wrong step column count");
        require(!r[0].empty(), "empty identifier");
        Sequence& t = db[r[0]];
        auto d = [&](int col) { return number(r.at(col)); };
        require(integer(r[1]) == 1 + int(t.size()) && d(39) > 0, "bad step or closed crack");
        Step a{integer(r[2]), {d(5), d(6)}, {d(7), d(8)}, d(11), d(10),
               d(12),         d(13),        d(4),         d(3),  integer(r[25])};
        require((a.tip - a.start - direction(a.angle) * a.mm).norm() < 1.e-8 && a.mm > 0,
                "bad displacement");
        require(std::abs(a.growth - a.mm - (t.empty() ? 0. : t.back().growth)) < 1.e-8, "bad length");
        if (!t.empty())
            require((a.start - t.back().tip).norm() < 1.e-8, "path discontinuity");
        require(a.fine == integer(r[21]) && (a.fine == 0 || a.fine == 1), "H count");
        t.push_back(a);
    }
    require(!db.empty(), "no steps");
    return db;
}
struct Curve {
    Path p;
    std::vector<double> u, x;
    Curve(const Sequence& s) {
        p.push_back(s.at(0).start);
        u.push_back(0);
        x.push_back(p[0].x);
        for (auto& a : s) {
            p.push_back(a.tip);
            u.push_back(a.growth / s.back().growth);
            x.push_back(a.tip.x);
        }
        require(std::is_sorted(x.begin(), x.end()), "non-monotone curve");
    }
    V at(double z, bool commonX) const {
        auto& w = commonX ? x : u;
        size_t k = size_t(std::upper_bound(w.begin(), w.end(), z) - w.begin());
        if (k == 0)
            return p.front();
        if (k == w.size())
            return p.back();
        return p[k - 1] + (p[k] - p[k - 1]) * ((z - w[k - 1]) / (w[k] - w[k - 1]));
    }
};
// On each interval between combined breakpoints the displacement is
// affine. The Euclidean norm is convex, so testing endpoints is exact.
double continuous(const Sequence& a, const Sequence& b, bool commonX) {
    Curve A(a), B(b);
    double out = 0, limit = commonX ? std::min(A.x.back(), B.x.back()) : 1.;
    for (const Curve* c : {&A, &B})
        for (double z : commonX ? c->x : c->u)
            if (z <= limit)
                out = std::max(out, (A.at(z, commonX) - B.at(z, commonX)).norm());
    return out;
}
int reversals(const Sequence& s) {
    int last = 0, n = 0;
    for (auto& v : s)
        if (std::abs(v.turn) >= 3.) {
            int sign = v.turn > 0 ? 1 : -1;
            if (last && last != sign)
                n++;
            last = sign;
        }
    return n;
}
struct Metric {
    std::string id;
    int fine = 0;
    double peak = 0, end = 0, rel = 0, mae = 0, mape = 0, rmse = 0, shape = 0, lat = 0, lenerr = 0,
           turn = 0;
    int rev = 0, truth = 0;
};
void aggregate(std::ostream& o, const std::string& key, const std::vector<Metric>& m) {
    int n = int(m.size()), N = blocks * n, H = 0, over = 0, zeros = 0, worst = 0, reveq = 0, ok = 0,
        emax = 0, eper = 0;
    std::vector<double> pk, en, re, ma, mp, rm, sh, la, le, t;
    for (int i = 0; i < n; i++) {
        auto& r = m[i];
        H += r.fine;
        over += 10 * r.fine > blocks;
        zeros += r.fine == 0;
        if (r.peak > m[worst].peak)
            worst = i;
        reveq += r.rev == r.truth;
        ok += r.peak <= .1 && r.rel <= 1.;
        emax += r.peak > .1;
        eper += r.rel > 1.;
        pk.push_back(r.peak);
        en.push_back(r.end);
        re.push_back(r.rel);
        ma.push_back(r.mae);
        mp.push_back(r.mape);
        rm.push_back(r.rmse);
        sh.push_back(r.shape);
        la.push_back(r.lat);
        le.push_back(r.lenerr);
        t.push_back(r.turn);
    }
    bool accuracy =
        quantile(pk, .95) <= .1 && quantile(re, .95) <= 1. && mean(ma) <= 1. && mean(mp) <= 1.;
    o << key << ',' << n << ',' << N << ',' << H << ',' << 100. * (N - H) / N << ',' << zeros << ','
      << over << ',' << mean(pk) << ',' << quantile(pk, .5) << ',' << quantile(pk, .95) << ','
      << quantile(pk, 1) << ',' << mean(en) << ',' << quantile(en, .95) << ',' << mean(re) << ','
      << quantile(re, .95) << ',' << quantile(re, 1) << ',' << mean(ma) << ',' << mean(t) << ','
      << mean(mp) << ',' << mean(rm) << ',' << quantile(sh, .95) << ',' << quantile(la, .95) << ','
      << mean(le) << ',' << reveq << ',' << emax << ',' << eper << ',' << ok << ',' << m[worst].id << ','
      << accuracy << ',' << (10 * H <= N) << ',' << (accuracy && 10 * H <= N) << '\n';
}
} // namespace
int main(int argc, char** argv) try {
    require(argc == 4, "score candidate_steps.csv reference_steps.csv output_dir");
    auto pred = read(argv[1]), ref = read(argv[2]);
    fs::path dir = argv[3];
    auto p = output(dir / "paths.csv"), s = output(dir / "steps.csv"),
         summary = output(dir / "summary.csv");
    p << "id,group,H,max_mm,end_mm,end_pct,angle_mae_deg,turn_mae_deg,step_mape_pct,rmse_mm,arc_max_mm,"
         "transverse_max_mm,ref_growth_mm,growth_mm,abs_growth_error_pct,reversals,ref_reversals\n";
    s << "id,step,cycles,separation_mm,abs_angle_deg,abs_turn_deg,step_ape_pct,dx_mm,dy_mm,H\n";
    std::map<std::string, std::vector<Metric>> groups;
    for (auto& [id, a] : pred) {
        auto& b = ref.at(id);
        require(b.size() == blocks && (a.size() == blocks || a.size() == 2 * blocks), "incomplete path");
        require((a[0].start - b[0].start).norm() < 1.e-8, "start mismatch");
        Metric r;
        r.id = id;
        r.shape = continuous(a, b, false);
        r.lat = continuous(a, b, true);
        int mult = int(a.size()) / blocks;
        Sequence sameTime;
        for (int j = 0; j < blocks; j++) {
            auto y = b[j];
            auto x = a[(j + 1) * mult - 1];
            require(y.cycles == (j + 1) * cycles && x.cycles == y.cycles && y.fine == 1,
                    "reference count/time mismatch");
            int H = 0;
            for (int k = j * mult; k < (j + 1) * mult; k++) {
                require(a[k].tau == y.tau && a[k].sigma == y.sigma, "load mismatch");
                H += a[k].fine;
            }
            if (mult == 2) {
                auto& first = a[j * mult];
                x.start = first.start;
                x.mm += first.mm;
                x.angle = bearing(x.tip - x.start);
                x.turn = delta(x.angle, j ? sameTime.back().angle : first.angle - first.turn);
            }
            sameTime.push_back(x);
            V v = x.tip - y.tip;
            double d = v.norm(), da = std::abs(delta(x.angle, y.angle)),
                   dt = std::abs(delta(x.turn, y.turn)), error = 100 * std::abs(x.mm / y.mm - 1);
            r.peak = std::max(r.peak, d);
            r.end = d;
            r.mae += da / blocks;
            r.turn += dt / blocks;
            r.mape += error / blocks;
            r.rmse += d * d / blocks;
            r.fine += H;
            s << id << ',' << j + 1 << ',' << y.cycles << ',' << d << ',' << da << ',' << dt << ','
              << error << ',' << v.x << ',' << v.y << ',' << H << '\n';
        }
        r.rel = 100 * r.end / b.back().growth;
        r.rmse = std::sqrt(r.rmse);
        r.rev = reversals(sameTime);
        r.truth = reversals(b);
        r.lenerr = 100 * std::abs(a.back().growth / b.back().growth - 1.);
        std::string key{id[0], id.back()};
        p << id << ',' << key << ',' << r.fine << ',' << r.peak << ',' << r.end << ',' << r.rel << ','
          << r.mae << ',' << r.turn << ',' << r.mape << ',' << r.rmse << ',' << r.shape << ',' << r.lat
          << ',' << b.back().growth << ',' << a.back().growth << ',' << r.lenerr << ',' << r.rev << ','
          << r.truth << '\n';
        groups[key].push_back(r);
        groups["ALL"].push_back(r);
        groups[std::string(1, id[0])].push_back(r);
        // A custom case may use the same letter for specimen and load.
        // Add that trajectory only once to the single-character group.
        if (id.front() != id.back())
            groups[std::string(1, id.back())].push_back(r);
    }
    summary << "group,paths,steps,H,save_pct,no_H_paths,over_10pct_paths,mean_max_mm,p50_max_mm,p95_max_"
               "mm,worst_mm,mean_end_mm,p95_end_mm,mean_end_pct,p95_end_pct,worst_end_pct,angle_mae_deg,"
               "turn_mae_deg,step_mape_pct,mean_rmse_mm,p95_arc_mm,p95_transverse_mm,mean_abs_growth_"
               "pct,same_reversals,over_01mm,over_1pct,joint_count,worst_id,accuracy_ok,calls_ok,pass\n";
    for (auto& [k, v] : groups)
        aggregate(summary, k, v);
    std::cout << "Compared " << pred.size() << " trajectories in " << dir << "\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
