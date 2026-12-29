#pragma once
#include "bem.hpp"
#include "kink.hpp"
#include <array>
#include <chrono>
#include <cstdint>
#include <ctime>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <iostream>
#include <map>
#include <numeric>
#include <random>
#include <set>
#include <sstream>
#include <string>
#include <tuple>
#include <sys/resource.h>
#include <omp.h>

namespace lab {
namespace fs = std::filesystem;
constexpr int choices = 5;
constexpr unsigned all = 31u;
constexpr double tau = .95;
enum Criterion { STRAIGHT = 0, MTS = 1 };
inline const char* label(Criterion c) { return c == STRAIGHT ? "straight" : "mts"; }
inline Criterion parse(const std::string& v) {
    if (v == "straight")
        return STRAIGHT;
    if (v == "mts")
        return MTS;
    throw std::runtime_error("choose straight or mts");
}
inline void ensure(bool ok, const std::string& msg) {
    if (!ok)
        throw std::runtime_error(msg);
}
inline std::ofstream output(const fs::path& p) {
    std::ofstream f(p);
    ensure(bool(f), "cannot write " + p.string());
    f.exceptions(std::ios::badbit | std::ios::failbit);
    f << std::setprecision(17);
    return f;
}
inline std::ifstream input(const fs::path& p) {
    std::ifstream f(p);
    ensure(bool(f), "cannot read " + p.string());
    return f;
}
inline std::vector<std::string> split(const std::string& line, int n) {
    std::vector<std::string> r;
    std::istringstream s(line);
    std::string v;
    while (std::getline(s, v, ','))
        r.push_back(v);
    ensure(int(r.size()) == n, "bad CSV columns: " + line.substr(0, 60));
    return r;
}
inline double value(const std::string& s) {
    size_t len = 0;
    double x = std::stod(s, &len);
    ensure(len == s.size() && std::isfinite(x), "invalid number " + s);
    return x;
}
inline int integer(const std::string& s) {
    size_t len = 0;
    int x = std::stoi(s, &len);
    ensure(len == s.size(), "invalid integer " + s);
    return x;
}
struct Timer {
    std::chrono::steady_clock::time_point start = std::chrono::steady_clock::now();
    std::clock_t cpu0 = std::clock();
    double wall() const {
        return std::chrono::duration<double>(std::chrono::steady_clock::now() - start).count();
    }
    double cpu() const { return double(std::clock() - cpu0) / CLOCKS_PER_SEC; }
};
inline long rss() {
    rusage u{};
    getrusage(RUSAGE_SELF, &u);
    return u.ru_maxrss;
}
inline int pop(unsigned mask) {
    int n = 0;
    while (mask) {
        n += mask & 1;
        mask >>= 1;
    }
    return n;
}
inline bool has(unsigned mask, int j) { return (mask >> j) & 1u; }
inline void request(unsigned& mask, int j) { mask |= 1u | (1u << j); }
inline int highest(unsigned mask) {
    for (int j = 4; j >= 0; j--)
        if (has(mask, j))
            return j;
    throw std::runtime_error("missing no-hole option");
}
inline double radius(int j) { return std::sqrt(.4 * j / bem::pi); }
struct Case {
    std::string id;
    char group = '?';
    int batch = 0;
    double x = 0, d = 0, a = 0, angle = 0, hx = 0, hy = 100;
    bool shifted() const { return angle != 0 || hx != 0 || hy != 100; }
    auto shape() const { return std::make_tuple(x, d, a, angle, hx, hy); }
    double radians() const { return angle * bem::pi / 180.; }
    bem::V center() const { return {x * .01, -d * .01}; }
    bem::V hole() const { return {hx * .01, hy * .01}; }
    void check() const {
        ensure(std::isfinite(x) && std::isfinite(d) && std::isfinite(a) && std::isfinite(angle) &&
                   std::isfinite(hx) && std::isfinite(hy),
               "nonfinite geometry " + id);
        ensure(a > 0 && std::abs(angle) < 90, "invalid crack length or angle " + id);
        bem::Geometry{a * .01, center(), radius(4), hole()}.check(radians());
    }
};
using Cases = std::vector<Case>;
inline void writeCases(const fs::path& path, const Cases& cases) {
    auto f = output(path);
    f << "id,group,batch,x_mm,d_mm,a_mm,angle_deg,hx_mm,hy_mm\n";
    for (auto& c : cases)
        f << c.id << ',' << c.group << ',' << c.batch << ',' << c.x << ',' << c.d << ',' << c.a << ','
          << c.angle << ',' << c.hx << ',' << c.hy << '\n';
    f.close();
}
inline Cases readCases(const fs::path& p, bool heldout = true) {
    Cases cases;
    auto in = input(p);
    std::string line;
    std::getline(in, line);
    ensure(line == "id,group,batch,x_mm,d_mm,a_mm,angle_deg,hx_mm,hy_mm", "bad geometry header");
    std::set<std::string> seen;
    std::set<decltype(Case{}.shape())> shapes;
    while (std::getline(in, line)) {
        auto r = split(line, 9);
        ensure(r[1].size() == 1 && !r[0].empty(), "bad key");
        Case c{r[0],        r[1][0],     integer(r[2]), value(r[3]), value(r[4]),
               value(r[5]), value(r[6]), value(r[7]),   value(r[8])};
        c.check();
        if (heldout)
            ensure(c.x != std::floor(c.x), "old-grid x coordinate used in blind sample");
        ensure(seen.insert(c.id).second && shapes.insert(c.shape()).second, "duplicate case: " + c.id);
        cases.push_back(c);
    }
    ensure(!cases.empty(), "zero geometries");
    return cases;
}
struct Sol {
    bem::Tips tips{};
    double lb = -1, bal = -1;
    void check(const std::string& id) const {
        ensure(lb > 0 && bal >= 0 && bal < .002 && tips.k[0] > 0 && tips.k[2] > 0 &&
                   std::isfinite(tips.k[0]) && std::isfinite(tips.k[1]) && std::isfinite(tips.k[2]) &&
                   std::isfinite(tips.k[3]),
               "opening or balance failed: " + id);
    }
};
using Row = std::array<Sol, choices>;
using Grid = std::vector<Row>;
using Mask = std::vector<unsigned>;
inline double driving(const bem::Tips& t, Criterion crit) {
    return crit == STRAIGHT ? t.peak() : kink::peak(t).driving;
}
inline double ratio(const Row& r, int j, Criterion crit) {
    ensure(r[0].lb > 0 && r[j].lb > 0, "unsolved retention queried");
    double s = driving(r[0].tips, crit) / driving(r[j].tips, crit);
    ensure(s > 0 && std::isfinite(s), "invalid retention");
    return s;
}
inline unsigned bits(const Row& r, Criterion c) {
    unsigned ans = 1;
    for (int j = 1; j < choices; j++)
        if (ratio(r, j, c) >= tau)
            ans |= (1u << j);
    return ans;
}
inline int modes(int n) {
    switch (n) {
    case 24:
        return 10;
    case 32:
        return 12;
    case 96:
        return 24;
    case 192:
        return 36;
    }
    throw std::runtime_error("unsupported N");
}
struct Stats {
    int n = 0, calls = 0, blocks = 0;
    std::map<char, int> counts;
    double elapsed = 0, cpu = 0, minOpening = 1e6, maxBalance = 0;
    void dump(std::ostream& out, const std::string& name) const {
        out << name << ',' << n << ',' << calls << ',' << blocks;
        for (char g : std::string("ABCD"))
            out << ',' << (counts.count(g) ? counts.at(g) : 0);
        out << ',' << elapsed << ',' << cpu << ',' << rss() << ',' << (calls ? minOpening : 0.) << ','
            << maxBalance << '\n';
    }
    void add(const Stats& b) {
        n = b.n;
        calls += b.calls;
        blocks += b.blocks;
        for (auto kv : b.counts)
            counts[kv.first] += kv.second;
        elapsed += b.elapsed;
        cpu += b.cpu;
        minOpening = std::min(minOpening, b.minOpening);
        maxBalance = std::max(maxBalance, b.maxBalance);
    }
};
inline std::ofstream timings(const fs::path& p) {
    auto f = output(p);
    f << "stage,N,calls,blocks,A,B,C,D,wall_s,cpu_s,peak_KiB,min_opening,max_balance\n";
    return f;
}
inline void total(std::ostream& f, const Timer& t, const std::string& name) {
    Stats s;
    s.elapsed = t.wall();
    s.cpu = t.cpu();
    s.dump(f, name);
    f.flush();
}
// A call is an actual application of Boundary::slit to one crack, one hole and
// one mesh. It is not a cost-free access to a precomputed high-resolution table.
inline Stats solveJobs(const Cases& c, const Mask& mask, int n, Grid& out, bool progress = false) {
    Timer t;
    ensure(c.size() == mask.size(), "mask length mismatch");
    out.clear();
    out.resize(c.size());
    using Key = std::tuple<int, double, double>;
    std::map<Key, std::vector<size_t>> jobs;
    Stats stats;
    stats.n = n;
    for (size_t i = 0; i < c.size(); i++) {
        ensure(mask[i] <= all && (!mask[i] || (mask[i] & 1u)), "bad mask");
        for (int j = 0; j < choices; j++)
            if (has(mask[i], j)) {
                jobs[{j, j ? c[i].hx : 0., j ? c[i].hy : 100.}].push_back(i);
                ++stats.counts[c[i].group];
            }
    }
    for (auto& [key, idx] : jobs) {
        auto [j, hx, hy] = key;
        // A dummy safe slit initializes only the regular panel block. Every
        // real slit is verified after rotation in Boundary::slit.
        bem::Geometry g{.05, {0, -1.9}, radius(j), {hx * .01, hy * .01}};
        bem::Boundary outer(g, n);
        ++stats.blocks;
        std::vector<std::string> err(idx.size());
        const int m = modes(n);
#pragma omp parallel for schedule(dynamic, 8)
        for (size_t k = 0; k < idx.size(); k++) {
            auto i = idx[k];
            try {
                auto z = outer.slit(.01 * c[i].a, c[i].center(), m, c[i].radians());
                auto& v = out[i][j];
                v = {z.tension, z.opening_lb, z.equilibrium};
                v.check(c[i].id + " action=" + std::to_string(j) + " n=" + std::to_string(n));
            } catch (const std::exception& e) {
                err[k] = e.what();
            }
        }
        for (size_t k = 0; k < idx.size(); k++) {
            ensure(err[k].empty(), err[k]);
            auto& z = out[idx[k]][j];
            stats.minOpening = std::min(stats.minOpening, z.lb);
            stats.maxBalance = std::max(stats.maxBalance, z.bal);
        }
        stats.calls += int(idx.size());
        if (progress)
            std::cerr << "N=" << n << " action=" << j << " hole=(" << hx << ',' << hy
                      << ") calls=" << stats.calls << " seconds=" << t.wall() << "\n";
    }
    stats.elapsed = t.wall();
    stats.cpu = t.cpu();
    ensure(stats.calls == std::accumulate(mask.begin(), mask.end(), 0,
                                          [](int s, unsigned v) { return s + pop(v); }),
           "call counter mismatch");
    return stats;
}
inline void writeGrid(const fs::path& p, const Cases& cases, const Grid& grid) {
    auto f = output(p);
    f << "id,action,RI,RII,LI,LII,opening,balance\n";
    for (size_t i = 0; i < cases.size(); i++)
        for (int j = 0; j < choices; j++) {
            const auto& v = grid[i][j];
            if (v.lb < 0)
                continue;
            f << cases[i].id << ',' << j;
            for (auto x : v.tips.k)
                f << ',' << x;
            f << ',' << v.lb << ',' << v.bal << '\n';
        }
    f.close();
}
inline Grid readGrid(const fs::path& p, const Cases& c, bool full = false) {
    auto f = input(p);
    std::string line;
    std::getline(f, line);
    ensure(line == "id,action,RI,RII,LI,LII,opening,balance", "grid header");
    std::map<std::string, size_t> id;
    for (size_t i = 0; i < c.size(); i++)
        id[c[i].id] = i;
    Grid g(c.size());
    int n = 0;
    while (std::getline(f, line)) {
        auto r = split(line, 8);
        auto& v = g.at(id.at(r[0])).at(integer(r[1]));
        ensure(v.lb < 0, "duplicate grid entry");
        for (int k = 0; k < 4; k++)
            v.tips.k[k] = value(r[2 + k]);
        v.lb = value(r[6]);
        v.bal = value(r[7]);
        v.check(r[0]);
        ++n;
    }
    if (full)
        ensure(size_t(n) == choices * c.size(), "incomplete grid");
    return g;
}
inline unsigned available(const Row& row) {
    unsigned m = 0;
    for (int j = 0; j < choices; j++)
        if (row[j].lb > 0)
            m |= (1u << j);
    return m;
}
inline double uniform(std::mt19937_64& g) { return double(g() >> 11) * 0x1.0p-53; }
} // namespace lab
