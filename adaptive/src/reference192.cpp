#include "core.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    ensure(argc == 3, "reference192 cases.csv output_dir");
    auto c = readCases(argv[1]);
    fs::path d = argv[2];
    fs::create_directories(d);
    Grid g;
    auto s = solveJobs(c, Mask(c.size(), all), 192, g, true);
    auto t = output(d / "timing.csv");
    t << "stage,n,calls,E,F,wall_s,cpu_s,peak_KiB,min_opening,max_balance\n";
    t << "exhaustive,192," << s.calls << ',' << s.counts['E'] << ',' << s.counts['F'] << ',' << s.elapsed
      << ',' << s.cpu << ',' << rss() << ',' << s.minOpening << ',' << s.maxBalance << '\n';
    writeGrid(d / "n192.csv", c, g);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
