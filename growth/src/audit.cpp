#include "base.hpp"
using namespace lab;
// Post-deployment counterfactual audit only. Keep the recorded geometry.
// At EVERY action, compare the original pre-gate proposal with the
// high-grid action on that same state. Never feed the answer back.
int main(int argc, char** argv) try {
    require(argc == 4, "audit cases.csv sealed_agent_steps.csv output_dir");
    Timer tm;
    auto c = readCases(argv[1]);
    auto f = input(argv[2]);
    std::string line;
    std::getline(f, line);
    fs::path dir = argv[3];
    require(line.find(",pred_I,pred_II,") != std::string::npos, "bad deployment header");
    std::vector<std::vector<std::string>> log;
    while (std::getline(f, line))
        log.push_back(split(line));
    require(log.size() == c.size() * blocks, "missing sealed steps");
    Bank bank;
    bank.prepare(c, {high.a, high.b});
    double setup = tm.wall();
    int done = 0;
    std::vector<std::string> rows(c.size());
    parallel(c.size(), [&](int i) {
        auto& q = c[i];
        Path p = q.initial;
        std::ostringstream o;
        o << std::setprecision(17);
        for (int j = 0; j < blocks; j++) {
            const auto& a = log[i * blocks + j];
            auto d = [&](int k) { return number(a.at(k)); };
            require(a.size() == 41 && a.at(0) == q.id && d(1) == j + 1, "bad trajectory");
            double gap = (p.back() * 100 - V{d(5), d(6)}).norm();
            require(gap < 1.e-8, "trace discontinuity");
            bool used = d(21) > 0;
            auto h = pairSolve(bank, q, high, p, q.tau[j]);
            auto hi = action(p, h.rich(), q.sigma[j]);
            auto pred = action(p, {d(31), d(32)}, q.sigma[j]);
            double error = (hi.offset() - pred.offset()).norm();
            V actual{d(7) - d(5), d(8) - d(6)};
            double finalError = (actual - hi.offset()).norm();
            require(std::abs(finalError - (used ? 0. : error)) < 2.e-7, "replayed action mismatch");
            o << q.id << ',' << j + 1 << ',' << used << ',' << d(19) << ',' << error << ',' << finalError
              << ',' << std::abs(delta(pred.angle, hi.angle)) << ','
              << 100 * std::abs(pred.mm / hi.mm - 1) << ',' << h.rich().x << ',' << h.rich().y << ','
              << hi.angle << ',' << hi.mm << '\n';
            p.push_back({d(7) * .01, d(8) * .01});
        }
        rows[i] = o.str();
#pragma omp critical
        {
            done++;
            if (done % 48 == 0)
                std::cerr << "audit " << done << "/" << c.size() << " (" << tm.wall() << " s)\n";
        }
    });
    auto out = output(dir / "steps.csv");
    out << "id,step,used,score_mm,proposal_error_mm,accepted_error_mm,proposal_heading_error_deg,"
           "proposal_step_ape_pct,FI,FII,high_angle_deg,high_step_mm\n";
    for (auto& r : rows)
        out << r;
    out.close();
    auto t = output(dir / "timing.csv");
    t << "mode,paths,steps,threads,setup_s,wall_s,cpu_s,L,M,P,H,D,guards\naudit," << c.size() << ','
      << log.size() << ',' << omp_get_max_threads() << ',' << setup << ',' << tm.wall() << ','
      << tm.proc() << ",0,0," << log.size() << ',' << log.size() << ",0,0\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
