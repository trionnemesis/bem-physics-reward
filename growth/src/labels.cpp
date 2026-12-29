#include "base.hpp"
using namespace lab;
// Teacher demonstration only. Labels are never available to the deployment binary.
int main(int argc, char** argv) try {
    require(argc == 3, "labels train_or_cal.csv output_directory");
    Timer tm;
    auto c = readCases(argv[1]);
    fs::path dir = argv[2];
    for (auto& q : c)
        require(q.id[0] == 'V' || q.id[0] == 'T', "use development cases only");
    Bank bank;
    bank.prepare(c, {coarse.a, coarse.b, high.a, high.b});
    std::vector<std::string> rows(c.size());
    double setup = tm.wall();
    int finished = 0;
    parallel(c.size(), [&](int i) {
        auto& q = c[i];
        Path p = q.initial;
        std::ostringstream f;
        f << std::setprecision(17);
        for (int j = 0; j < blocks; j++) {
            auto u = pairSolve(bank, q, coarse, p, q.tau[j]);
            auto h = pairSolve(bank, q, high, p, q.tau[j]);
            auto a = action(p, h.rich(), q.sigma[j]);
            advance(p, a, q);
            f << q.id << ',' << j + 1;
            for (V k : {u.low, u.mid, h.low, h.mid})
                f << ',' << k.x << ',' << k.y;
            f << ',' << p.back().x * 100 << ',' << p.back().y * 100 << ',' << a.angle << ',' << a.mm
              << ',' << std::min(u.opening, h.opening) << ',' << std::max(u.bal, h.bal) << '\n';
        }
        rows[i] = f.str();
#pragma omp critical
        {
            finished++;
            if (finished % 24 == 0)
                std::cerr << finished << " / " << c.size() << " in " << tm.wall() << " s\n";
        }
    });
    auto f = output(dir / "states.csv");
    f << "id,step,L_I,L_II,M_I,M_II,P_I,P_II,H_I,H_II,x_mm,y_mm,angle_deg,step_mm,min_U,max_aux\n";
    for (auto& r : rows)
        f << r;
    f.close();
    auto t = output(dir / "timing.csv");
    t << "paths,threads,setup_s,wall_s,cpu_s,L,M,P,H\n"
      << c.size() << ',' << omp_get_max_threads() << ',' << setup << ',' << tm.wall() << ','
      << tm.proc();
    for (int i = 0; i < 4; i++)
        t << ',' << c.size() * blocks;
    t << '\n';
    std::cout << dir << " completed in " << tm.wall() << " s\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
