#include "core.hpp"
using namespace lab;
// Generate exactly the old train + validation footprint. This optional run
// pays all 4,800 N96 costs from scratch. No previous study files are required.
int main(int argc, char** argv) try {
    ensure(argc == 2, "recreate destination");
    fs::path dst = argv[1];
    fs::create_directories(dst);
    auto log = timings(dst / "time.csv");
    Cases c;
    for (int x = 30; x <= 68; x += 2) {
        if (x == 36 || x == 44 || x == 54 || x == 64)
            continue;
        for (int d = 42; d <= 96; d += 6)
            for (int a = 10; a <= 20; a += 2) {
                std::string id = std::to_string(x) + "_" + std::to_string(d) + "_" + std::to_string(a);
                c.push_back({id, x == 40 || x == 60 ? 'V' : 'T', 0, double(x), double(d), double(a)});
            }
    }
    ensure(c.size() == 960, "pilot shape");
    for (int n : {24, 32, 96}) {
        Timer time;
        auto out = output(dst / ("pilot" + std::to_string(n) + ".csv"));
        out << std::setprecision(12)
            << "id,split,x_mm,d_mm,a_mm,action,mass_pct,r_mm,RI,RII,LI,LII,driving,retention,reward,"
               "open_lb,balance\n";
        Grid data(c.size());
        for (int j = 0; j <= 4; j++) {
            bem::Geometry g{.1, {.3, -.42}, radius(j), {0., 1.}};
            bem::Boundary B(g, n);
            std::vector<std::string> err(c.size());
#pragma omp parallel for schedule(static)
            for (size_t i = 0; i < c.size(); i++) {
                try {
                    const auto& z = c[i];
                    // Preserve original millimetre-to-unit conversion for reproducibility.
                    auto s = B.slit(z.a / 100., {z.x / 100., -z.d / 100.}, modes(n));
                    data[i][j] = {s.tension, s.opening_lb, s.equilibrium};
                    data[i][j].check(z.id);
                } catch (const std::exception& e) {
                    err[i] = e.what();
                }
            }
            for (auto& e : err)
                ensure(e.empty(), e);
        }
        Stats sm;
        sm.n = n;
        sm.blocks = 5;
        for (size_t i = 0; i < c.size(); i++)
            for (int j = 0; j <= 4; j++) {
                auto& z = data[i][j];
                auto& a = c[i];
                double s = ratio(data[i], j, STRAIGHT);
                out << a.id << ',' << (a.group == 'T' ? "train" : "val") << ',' << a.x << ',' << a.d
                    << ',' << a.a << ',' << j << ',' << j * 5 << ',' << 100 * radius(j);
                for (double v : z.tips.k)
                    out << ',' << v;
                out << ',' << z.tips.peak() << ',' << s << ',' << (s >= tau ? j * .25 : -1.) << ','
                    << z.lb << ',' << z.bal << '\n';
                sm.minOpening = std::min(sm.minOpening, z.lb);
                sm.maxBalance = std::max(sm.maxBalance, z.bal);
                ++sm.calls;
            }
        out.close();
        sm.elapsed = time.wall();
        sm.cpu = time.cpu();
        sm.dump(log, "old_data");
        log.flush();
        std::cout << "pilot N" << n << " " << sm.calls << " calls in " << sm.elapsed << " seconds\n";
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
