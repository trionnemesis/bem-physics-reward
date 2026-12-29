#include "base.hpp"
using namespace lab;
// A physical reflection of the whole problem, including signed shear.
// Does not read model weights or any reference solutions.
int main(int argc, char** argv) try {
    require(argc == 4, "reflect cases|steps input.csv output.csv");
    std::string mode = argv[1];
    if (mode == "cases") {
        auto c = readCases(argv[2]);
        for (auto& q : c) {
            q.hy = -q.hy;
            for (auto& v : q.initial)
                v.y = -v.y;
            for (auto& v : q.tau)
                v = -v;
        }
        writeCases(argv[3], c);
    } else {
        require(mode == "steps", "invalid format");
        auto f = input(argv[2]);
        auto o = output(argv[3]);
        std::string line;
        std::getline(f, line);
        auto names = split(line);
        o << line << '\n';
        std::set<std::string> odd{"y0_mm", "y_mm", "previous_deg", "angle_deg", "turn_deg",
                                  "FII",   "dKII", "L_II",         "M_II",      "pred_II",
                                  "P_II",  "H_II", "D_II",         "tau_ratio"};
        for (auto& k : odd)
            require(std::count(names.begin(), names.end(), k) == 1, "missing " + k);
        while (std::getline(f, line)) {
            auto v = split(line);
            require(v.size() == names.size(), "wrong step count");
            for (size_t i = 0; i < v.size(); i++) {
                if (i)
                    o << ',';
                if (odd.count(names[i]) && !v[i].empty())
                    o << -number(v[i]);
                else
                    o << v[i];
            }
            o << '\n';
        }
    }
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
