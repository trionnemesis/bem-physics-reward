#include "core.hpp"

using namespace lab;
namespace {
double span(std::mt19937_64& r, int lo, int hi) {
    return lo + (std::floor(uniform(r) * ((hi - lo) * 1000)) + .5) / 1000.;
}
Case draw(char group, int batch, std::mt19937_64& r) {
    Case c;
    c.group = group;
    c.batch = batch;
    if (group == 'C') {
        c.x = span(r, 34, 68);
        c.d = span(r, 72, 132);
        c.a = uniform(r) < .5 ? span(r, 6, 10) : span(r, 20, 23);
        c.angle = (uniform(r) < .5 ? -1. : 1.);
        c.angle *= span(r, 5, 20);
        if (uniform(r) < .5) {
            c.hx = -12;
            c.hy = 90;
        } else {
            c.hx = 12;
            c.hy = 105;
        }
    } else if (group == 'B') {
        c.x = span(r, 30, 68);
        c.d = span(r, 50, 112);
        c.a = span(r, 8, 21);
        c.angle = (uniform(r) < .5 ? -1. : 1.);
        c.angle *= span(r, 5, 20);
    } else {
        c.x = span(r, 30, 68);
        c.d = span(r, 42, 108);
        c.a = span(r, 10, 20);
    }
    c.check();
    return c;
}
} // namespace
int main(int argc, char** argv) try {
    // Standalone replication. Use an eighth-grid x coordinate to preclude
    // overlap with the original half-grid and supplementary quarter-grid.
    if (argc == 4) {
        std::string seedText = argv[2], group = argv[3];
        ensure(!seedText.empty() && seedText.find_first_not_of("0123456789") == std::string::npos,
               "seed must be an unsigned integer");
        ensure(group == "A" || group == "B" || group == "C", "choose A, B or C");
        auto seed = std::stoull(seedText);
        std::mt19937_64 rng(seed);
        fs::path dir = argv[1];
        fs::create_directories(dir);
        Cases c;
        for (int i = 1; i <= 480; ++i) {
            auto g = draw(group.front(), 1, rng);
            g.x -= .000375;
            g.id = group + "-" + std::to_string(seed) + "-" + std::to_string(i);
            g.check();
            c.push_back(g);
        }
        writeCases(dir / "cases.csv", c);
        ensure(readCases(dir / "cases.csv").size() == 480, "fresh deck size");
        auto f = output(dir / "replication.csv");
        f << "group,seed,n\n" << group << ',' << seed << ",480\n";
        return 0;
    }
    ensure(argc == 2 || argc == 3, "design output_dir [small_batch_size]");
    const int per = argc == 3 ? integer(argv[2]) : 480;
    ensure(per >= 1 && per <= 480, "1..480");
    fs::path dest = argv[1];
    fs::create_directories(dest);
    auto sampling = output(dest / "sampling.csv");
    auto cost = timings(dest / "sampling_timing.csv");
    sampling << "group,batch,seed,generated,screened,used,last_accepted_index\n";
    Cases allCases;
    for (char group : std::string("ABCD")) {
        const int nBatch = per == 480 ? (group == 'D' ? 3 : 10) : 1;
        for (int batch = 1; batch <= nBatch; batch++) {
            const auto seed = 2026122900ULL + 100 * (group - 'A' + 1) + batch;
            std::mt19937_64 rng(seed);
            int generated = 0, accepted = 0, last = 0;
            Stats stats;
            while (accepted < per) {
                int block = group == 'D' ? (per < 100 ? 128 : 1024) : per;
                Cases buf;
                for (int k = 0; k < block; k++) {
                    auto c = draw(group, batch, rng);
                    c.id = std::string(1, group) + "-" + std::to_string(batch) + "-" +
                           std::to_string(++generated);
                    buf.push_back(c);
                }
                Grid coarse;
                if (group == 'D')
                    stats.add(solveJobs(buf, Mask(buf.size(), all), 32, coarse));
                for (int k = 0; k < block && accepted < per; k++) {
                    if (group == 'D') {
                        double dist = 1.;
                        for (int j = 1; j <= 4; j++)
                            dist = std::min(dist, std::abs(ratio(coarse[k], j, STRAIGHT) - tau));
                        if (dist > .003)
                            continue;
                    }
                    allCases.push_back(buf[k]);
                    accepted++;
                    last = generated - block + k + 1;
                }
                ensure(generated < 500000, "too few critical cases");
            }
            if (group == 'D')
                stats.dump(cost, "screen_batch_" + std::to_string(batch));
            sampling << group << ',' << batch << ',' << seed << ',' << generated << ','
                     << stats.calls / 5 << ',' << accepted << ',' << last << '\n';
            std::cerr << group << batch << " kept " << accepted << " of " << generated
                      << ", screening calls=" << stats.calls << '\n';
        }
    }
    writeCases(dest / "cases.csv", allCases);
    auto verified = readCases(dest / "cases.csv");
    ensure(verified.size() == size_t(per * (per == 480 ? 33 : 4)), "count mismatch");
    std::cout << "disjoint geometries " << verified.size() << '\n';
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
