#include "core.hpp"
using namespace lab;
// Independent full-resolution evaluator. It needs only case definitions, has
// no trainable code, and recomputes even the pairs the agent already queried.
int main(int argc, char** argv) try {
    ensure(argc == 3, "reference cases.csv output_dir");
    auto c = readCases(argv[1]);
    fs::path dst = argv[2];
    fs::create_directories(dst);
    Grid full;
    auto timing = timings(dst / "timing.csv");
    Timer totalTime;
    auto s = solveJobs(c, Mask(c.size(), all), 96, full, true);
    s.dump(timing, "exhaustive");
    timing.flush();
    auto f = output(dst / "answers.csv");
    f << "id,straight_mask,straight_choice,mts_mask,mts_choice\n";
    for (size_t i = 0; i < c.size(); i++) {
        unsigned a = bits(full[i], STRAIGHT), b = bits(full[i], MTS);
        f << c[i].id << ',' << a << ',' << highest(a) << ',' << b << ',' << highest(b) << '\n';
    }
    f.close();
    total(timing, totalTime, "decision_total");
    writeGrid(dst / "n96.csv", c, full);
    total(timing, totalTime, "including_grid_exports");
    std::cout << "Independent reference " << s.calls << " calls\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
