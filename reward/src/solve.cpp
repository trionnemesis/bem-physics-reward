#include "bem.hpp"
#include <iostream>
#include <iomanip>
int main(int argc, char** v) try {
    if (argc < 10 || argc > 12) {
        std::cerr << "solve a cx cy radius hx hy shear panels modes [halfheight=2] [infinite=0]\n";
        return 1;
    }
    auto f = [&](int i) { return std::stod(v[i]); };
    bem::Geometry g{f(1), {f(2), f(3)}, f(4), {f(5), f(6)}, argc > 10 ? f(10) : 2.};
    auto s = bem::solve(g, std::stoi(v[8]), std::stoi(v[9]), argc > 11 && std::stoi(v[11]));
    auto t = s.at(f(7));
    std::cout << std::setprecision(12);
    for (auto x : t.k)
        std::cout << x << " ";
    std::cout << t.peak() << " " << s.equilibrium << " " << s.opening_lb << "\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 2;
}
