#pragma once
#include "poly.hpp"
#include "kink.hpp"
#include <chrono>
#include <ctime>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <map>
#include <memory>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <omp.h>
namespace lab {
namespace fs = std::filesystem;
using bem::Geometry;
using bem::Mesh;
using bem::Path;
using bem::pi;
using bem::V;
// For the separate time-resolution experiment only. Standard targets keep
// the original 16 blocks and the original number of cycles per decision.
#ifndef BEM_TIME_FACTOR
#define BEM_TIME_FACTOR 1
#endif
static_assert(BEM_TIME_FACTOR == 1 || BEM_TIME_FACTOR == 2 || BEM_TIME_FACTOR == 4);
constexpr int blocks = 16 * BEM_TIME_FACTOR;
constexpr double rad = pi / 180., cycles = 2.e4 / BEM_TIME_FACTOR, ParisC = 1.e-11,
                 halfWidthMM = 100.;
inline void require(bool ok, const std::string& msg) {
    if (!ok)
        throw std::runtime_error(msg);
}
inline double number(const std::string& s) {
    size_t p = 0;
    double x = std::stod(s, &p);
    require(p == s.size() && std::isfinite(x), "invalid number " + s);
    return x;
}
inline int integer(const std::string& s) {
    size_t p = 0;
    int v = std::stoi(s, &p);
    require(p == s.size(), "invalid integer " + s);
    return v;
}
inline unsigned long long seedValue(const std::string& s) {
    require(!s.empty() && s.find_first_not_of("0123456789") == std::string::npos, "invalid seed");
    return std::stoull(s);
}
inline std::ifstream input(const fs::path& p) {
    std::ifstream f(p);
    require(bool(f), "cannot open " + p.string());
    return f;
}
inline std::ofstream output(const fs::path& p) {
    if (p.has_parent_path())
        fs::create_directories(p.parent_path());
    std::ofstream f(p);
    require(bool(f), "cannot write " + p.string());
    f.exceptions(std::ios::badbit | std::ios::failbit);
    f << std::setprecision(17);
    return f;
}
inline std::vector<std::string> split(const std::string& s, char c = ',') {
    std::vector<std::string> a;
    std::istringstream f(s);
    for (std::string w; std::getline(f, w, c);) {
        if (!w.empty() && w.back() == '\r')
            w.pop_back();
        a.push_back(w);
    }
    return a;
}
struct Timer {
    std::chrono::steady_clock::time_point t = std::chrono::steady_clock::now();
    std::clock_t cpu = std::clock();
    double wall() const {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - t).count();
    }
    double proc() const { return double(std::clock() - cpu) / CLOCKS_PER_SEC; }
};
inline double uniform(std::mt19937_64& r) { return double(r() >> 11) * 0x1.p-53; }
inline double bearing(V v) { return std::atan2(v.y, v.x) / rad; }
inline V direction(double a) { return {std::cos(a * rad), std::sin(a * rad)}; }
inline double delta(double a, double b) { return std::remainder(a - b, 360.); }
inline double heading(const Path& p) { return bearing(p.back() - p[p.size() - 2]); }
inline double arclength(const Path& p) {
    double y = 0;
    for (size_t i = 1; i < p.size(); i++)
        y += (p[i] - p[i - 1]).norm();
    return y;
}
inline double quantile(std::vector<double> x, double p) {
    require(!x.empty() && p >= 0 && p <= 1, "bad quantile");
    std::sort(x.begin(), x.end());
    return x[std::max(1, int(std::ceil(p * x.size()))) - 1];
}
inline double mean(const std::vector<double>& x) {
    require(!x.empty(), "empty mean");
    return std::accumulate(x.begin(), x.end(), 0.) / x.size();
}
struct Spec {
    std::string id;
    double hx = 0, hy = 0, r = 0; // mm
    Path initial;                 // half-width units
    std::array<double, blocks> sigma{}, tau{};
    Geometry plate() const {
        // Boundary also supports a straight-crack basis. That constructor
        // validates a dummy slit here, never used in the polyline solver.
        // Put it opposite the void to avoid rejecting a valid off-axis hole.
        return {.01, {0, hy < 0 ? 1.95 : -1.95}, .01 * r, {.01 * hx, .01 * hy}};
    }
    std::string key() const { return id.substr(0, id.size() - 1); }
    char history() const { return id.back(); }
    void check() const {
        require(id.size() > 1 &&
                    id.find_first_not_of("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-") == std::string::npos,
                "bad id");
        plate().check();
        bem::admissible(plate(), initial);
        for (int i = 0; i < blocks; i++)
            require(sigma[i] > 0 && sigma[i] <= 200 && std::abs(tau[i]) <= .5, "bad load");
    }
};
using Cases = std::vector<Spec>;
inline Path parsePath(const std::string& s) {
    Path p;
    for (auto& pt : split(s, '|')) {
        auto v = split(pt, ':');
        require(v.size() == 2, "bad vertex");
        p.push_back({number(v[0]) * .01, number(v[1]) * .01});
    }
    return p;
}
inline std::string caseHeader() {
    std::ostringstream f;
    f << "id,hx_mm,hy_mm,r_mm,vertices_mm";
    for (int j = 1; j <= blocks; j++)
        f << ",dsigma_MPa_" << j << ",tau_ratio_" << j;
    return f.str();
}
inline void writeCases(const fs::path& path, const Cases& c) {
    auto f = output(path);
    f << caseHeader() << '\n';
    for (const auto& g : c) {
        g.check();
        f << g.id << ',' << g.hx << ',' << g.hy << ',' << g.r << ',';
        for (size_t j = 0; j < g.initial.size(); j++) {
            if (j)
                f << '|';
            f << 100 * g.initial[j].x << ':' << 100 * g.initial[j].y;
        }
        for (int j = 0; j < blocks; j++)
            f << ',' << g.sigma[j] << ',' << g.tau[j];
        f << '\n';
    }
}
inline Cases readCases(const fs::path& path) {
    auto f = input(path);
    std::string line;
    std::getline(f, line);
    if (line.rfind("\xEF\xBB\xBF", 0) == 0)
        line.erase(0, 3); // Excel UTF-8 BOM
    if (!line.empty() && line.back() == '\r')
        line.pop_back();
    require(line == caseHeader(), "bad case header or load column order");
    Cases c;
    std::set<std::string> ids;
    while (std::getline(f, line)) {
        if (!line.empty() && line.back() == '\r')
            line.pop_back();
        require(!line.empty() && line.back() != ',', "empty case or trailing field");
        auto v = split(line);
        require(v.size() == 5 + 2 * blocks, "bad case row");
        Spec g;
        g.id = v[0];
        g.hx = number(v[1]);
        g.hy = number(v[2]);
        g.r = number(v[3]);
        require(!v[4].empty() && v[4].back() != '|' && v[4].back() != ':',
                "bad vertex delimiter");
        g.initial = parsePath(v[4]);
        for (int j = 0; j < blocks; j++) {
            g.sigma[j] = number(v[5 + 2 * j]);
            g.tau[j] = number(v[6 + 2 * j]);
        }
        g.check();
        require(ids.insert(g.id).second, "duplicate id");
        c.push_back(g);
    }
    require(!c.empty(), "empty case file");
    return c;
}
// Shared, read-only LU for the unchanging rectangle and hole. No crack
// matrix, BEM response or trajectory is reused between policies or steps.
struct Bank {
    using Key = std::tuple<double, double, double, int, int>;
    std::map<Key, std::shared_ptr<const bem::PolyBoundary>> operators;
    using K = std::tuple<double, double, double>;
    void prepare(const Cases& c, std::vector<Mesh> levels) {
        std::map<K, Geometry> shapes;
        for (const Spec& q : c)
            shapes[{q.hx, q.hy, q.r}] = q.plate();
        for (auto [key, g] : shapes)
            for (auto z : levels)
                operators.emplace(std::tuple_cat(key, std::make_tuple(z.N, z.m)),
                                  std::make_shared<bem::PolyBoundary>(g, z));
    }
    bem::PolyResult at(const Spec& q, Mesh z, const Path& p, double tau) const {
        auto res = operators.at({q.hx, q.hy, q.r, z.N, z.m})->calc(p, tau);
        require(res.min_jump > 0 && res.F.k[0] > 0 && res.F.k[2] > 0,
                q.id + " closed crack, contact not implemented");
        return res;
    }
};
struct MF {
    Mesh a, b;
};
constexpr MF coarse{{16, 3}, {32, 6}}, high{{48, 10}, {96, 20}}, higher{{96, 20}, {192, 40}};
inline V kvec(const bem::PolyResult& r) { return {r.F.k[0], r.F.k[1]}; }
struct Estimate {
    V low, mid;
    double opening, bal;
    V rich() const { return mid * 2 - low; }
};
inline Estimate pairSolve(const Bank& b, const Spec& q, MF z, const Path& p, double tau) {
    auto lo = b.at(q, z.a, p, tau), hi = b.at(q, z.b, p, tau);
    return {kvec(lo), kvec(hi), std::min(lo.min_jump, hi.min_jump), std::max(lo.balance, hi.balance)};
}
struct Move {
    V K; // MPa sqrt(m), signed mode II
    double turn, angle, drive, mm;
    V offset() const { return direction(angle) * mm; }
};
inline Move action(const Path& p, V F, double dsigma, double dN = cycles) {
    double s = dsigma * std::sqrt(pi * arclength(p) * (.001 * halfWidthMM) / 2);
    V K = F * s;
    auto z = kink::tip(K.x, K.y);
    double mm = 1000. * dN * ParisC * z.driving * z.driving * z.driving;
    require(std::isfinite(mm) && mm > 0, "invalid extension");
    return {K, z.degrees, heading(p) + z.degrees, z.driving, mm};
}
inline void advance(Path& p, const Move& a, const Spec& q) {
    p.push_back(p.back() + a.offset() * (1. / halfWidthMM));
    bem::admissible(q.plate(), p);
}
template <class F> inline void parallel(size_t n, F fn) {
    std::vector<std::string> fail(n);
#pragma omp parallel for schedule(dynamic, 1)
    for (int i = 0; i < int(n); i++) {
        try {
            fn(i);
        } catch (const std::exception& e) {
            fail[i] = e.what();
        }
    }
    for (size_t i = 0; i < n; i++)
        if (!fail[i].empty())
            throw std::runtime_error("row " + std::to_string(i) + ": " + fail[i]);
}
} // namespace lab
