#pragma once
#include "bem.hpp"
#include <string>
#include <iostream>
#include <chrono>
#include <fstream>
#include <iomanip>
#include <sstream>
#include <sys/resource.h>
struct Timer {
    std::chrono::steady_clock::time_point start = std::chrono::steady_clock::now();
    void print(const std::string& name) const {
        rusage u{};
        getrusage(RUSAGE_SELF, &u);
        double wall = std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
        std::cerr << name << " wall_s=" << std::fixed << std::setprecision(4) << wall << " cpu_s="
                  << u.ru_utime.tv_sec + u.ru_stime.tv_sec +
                         1e-6 * (u.ru_utime.tv_usec + u.ru_stime.tv_usec)
                  << " maxrss_KiB=" << u.ru_maxrss << "\n";
    }
};
inline constexpr int actions = 5;
using Row = std::array<double, actions>;
struct Case {
    int x, d, a;
    std::string split() const {
        if (d >= 102)
            return "far";
        if (x == 36 || x == 44 || x == 54 || x == 64)
            return "interior";
        if (x == 40 || x == 60)
            return "val";
        return "train";
    }
    std::string id() const {
        return std::to_string(x) + "_" + std::to_string(d) + "_" + std::to_string(a);
    }
};
inline std::vector<Case> grid() {
    std::vector<Case> all;
    for (int x = 30; x <= 68; x += 2)
        for (int d = 42; d <= 108; d += 6)
            for (int a = 10; a <= 20; a += 2)
                all.push_back({x, d, a});
    return all;
}
inline double radius(int j) { return std::sqrt(8. * .05 * j / bem::pi); }
inline double reward(int j, double retention) {
    if (!std::isfinite(retention) || retention <= 0)
        throw std::logic_error("invalid retention");
    return retention >= .95 ? j / 4. : -1.;
}
inline int best(const Row& r) { return std::max_element(r.begin(), r.end()) - r.begin(); }
inline std::ofstream output(const std::string& path) {
    std::ofstream f(path);
    f.exceptions(std::ios::badbit | std::ios::failbit);
    f << std::setprecision(12);
    return f;
}
