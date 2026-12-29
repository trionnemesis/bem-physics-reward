#include "base.hpp"
using namespace lab;

// Each geometry produces F (fixed shear), A (alternating shear), R (random runs).
// All three share the initial vertices and the tensile stress range.
int main(int argc, char** argv) try {
    require(argc == 5, "design train|cal|test N_per_family seed output.csv");
    std::string which = argv[1];
    int n = integer(argv[2]);
    auto seed = seedValue(argv[3]);
    require(n > 0 && n <= 2000 && (which == "train" || which == "cal" || which == "test"),
            "invalid design");
    Cases cases;
    std::string families = which == "test" ? "SZ" : which == "train" ? "T" : "V";
    for (char family : families) {
        std::mt19937_64 rng(seed + uint64_t(family) * 1000003);
        auto draw = [&](double a, double b) { return a + (b - a) * uniform(rng); };
        auto sign = [&]() { return uniform(rng) < .5 ? 1. : -1.; };
        // The right-tip x grids are disjoint across all splits.
        double frac = (family == 'T' ? .125 : family == 'V' ? .375 : family == 'S' ? .625 : .875);
        for (int i = 0; i < n; i++) {
            Spec q;
            std::ostringstream id;
            id << family << '-' << seed << '-' << std::setw(4) << std::setfill('0') << i + 1;
            if (family == 'Z') {
                q.r = i % 2 ? 29 : 22;
                q.hx = (i / 2) % 2 ? 7 : -7;
                q.hy = 3;
            } else
                q.r = std::array<double, 4>{0, 20, 25, 30}[i % 4];
            double x = (std::floor(draw(-16000, 12000)) + frac) * .00001;
            double y = draw(-.90, -.66), length = draw(.18, .22), tilt = draw(-8, 8);
            int k = family == 'Z' ? 2 : family == 'S' ? 0 : (i / 4) % 2;
            V front{x, y};
            Path reverse{front};
            const double side = sign();
            for (int j = 0; j < k; j++) {
                double t = tilt + side * (j % 2 ? -1. : 1.) * draw(12, 21);
                front = front - direction(t) * draw(.006, .012);
                reverse.push_back(front);
            }
            reverse.push_back(front - direction(tilt) * length);
            q.initial = Path(reverse.rbegin(), reverse.rend());
            q.sigma.fill(draw(78, 84));
            for (char h : std::string("FAR")) {
                q.id = id.str() + h;
                if (h == 'F')
                    q.tau.fill(draw(-.065, .065));
                if (h == 'A') {
                    double v = sign() * draw(.08, .145);
                    for (double& a : q.tau) {
                        a = v;
                        v = -v;
                    }
                }
                if (h == 'R') {
                    double s = sign();
                    int left = 0;
                    for (double& a : q.tau) {
                        if (!left) {
                            s = -s;
                            left = 1 + int(4 * uniform(rng));
                        }
                        a = s * draw(.045, .16);
                        --left;
                    }
                }
                cases.push_back(q);
            }
        }
    }
    writeCases(argv[4], cases);
    require(readCases(argv[4]).size() == cases.size(), "invalid roundtrip");
    std::cout << which << " seed=" << seed << " plates=" << families.size() * n
              << " paths=" << cases.size() << '\n';
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
