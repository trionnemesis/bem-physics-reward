#include "agent.hpp"
using namespace lab;
namespace {
// Timing on one fixed 480-geometry mix. No oracle I/O or reuse between methods.
// "descending" computes the no-hole baseline and tests the largest removal first.
struct Result {
    Mask answer;
    int coarse = 0, low = 0, fine = 0;
    double seconds = 0, cpu = 0;
    explicit Result(size_t n) : answer(n, 1) {}
};
Result measure(const Cases& c, const Agent& p, const std::string& method) {
    Timer timer;
    const auto n = c.size();
    Result r(n);
    if (method == "full") {
        Grid g;
        r.fine = solveJobs(c, Mask(n, all), 96, g).calls;
        for (size_t i = 0; i < n; i++)
            r.answer[i] = bits(g[i], p.criterion);
    } else if (method == "descending") {
        // Each partial stage uses only the requested hole. Reuse no-hole results.
        Grid g;
        r.fine = solveJobs(c, Mask(n, 1), 96, g).calls;
        for (int j = 4; j > 0; --j) {
            std::map<std::pair<double, double>, std::vector<size_t>> pending;
            for (size_t i = 0; i < n; ++i)
                if (r.answer[i] == 1)
                    pending[{c[i].hx, c[i].hy}].push_back(i);
            for (auto& [pos, ids] : pending) {
                bem::Boundary B({.05, {0, -1.9}, radius(j), {.01 * pos.first, .01 * pos.second}}, 96);
                std::vector<std::string> err(ids.size());
#pragma omp parallel for schedule(dynamic, 8)
                for (size_t t = 0; t < ids.size(); ++t) {
                    const size_t i = ids[t];
                    try {
                        auto z = B.slit(.01 * c[i].a, c[i].center(), modes(96), c[i].radians());
                        g[i][j] = {z.tension, z.opening_lb, z.equilibrium};
                        g[i][j].check(c[i].id);
                        if (ratio(g[i], j, p.criterion) >= tau)
                            r.answer[i] |= (1u << j);
                    } catch (const std::exception& e) {
                        err[t] = e.what();
                    }
                }
                for (auto& msg : err)
                    ensure(msg.empty(), msg);
                r.fine += int(ids.size());
            }
        }
    } else {
        Grid g, l, h;
        r.coarse = solveJobs(c, Mask(n, all), 32, g).calls;
        Mask small(n), big(n);
        std::vector<Decision> s(n);
        if (method == "agent") {
            for (size_t i = 0; i < n; i++)
                small[i] = p.requestLow(g[i]);
            r.low = solveJobs(c, small, 24, l).calls;
            for (size_t i = 0; i < n; i++) {
                s[i] = decide(c[i], p, g[i], l[i]);
                big[i] = s[i].fine;
            }
        } else {
            ensure(method == "old_band", "unknown benchmark");
            for (size_t i = 0; i < n; i++) {
                for (int j = 1; j <= 4; j++) {
                    double y = ratio(g[i], j, p.criterion);
                    if (std::abs(y - tau) <= .006)
                        request(big[i], j);
                    s[i].estimate[j].center = y;
                }
                s[i].fine = big[i];
            }
        }
        r.fine = solveJobs(c, big, 96, h).calls;
        for (size_t i = 0; i < n; i++)
            r.answer[i] = finish(p.criterion, s[i], h[i]);
    }
    r.seconds = timer.wall();
    r.cpu = timer.cpu();
    return r;
}
} // namespace
int main(int argc, char** argv) try {
    ensure(argc == 4, "benchmark cases.csv model output_dir");
    auto deck = readCases(argv[1]);
    auto p = Agent::read(argv[2]);
    Cases c;
    std::map<char, int> used;
    for (auto& g : deck)
        if (g.group != 'D' && used[g.group]++ < 160)
            c.push_back(g);
    ensure(c.size() == 480, "need 160 cases each of A B C");
    fs::path dst = argv[3];
    fs::create_directories(dst);
    writeCases(dst / "cases.csv", c);
    auto f = output(dst / "benchmark.csv");
    f << "repeat,slot,method,n,n32,n24,n96,wall_s,cpu_s,wrong\n";
    std::array<std::string, 4> methods = {"full", "agent", "descending", "old_band"};
    for (int repeat = 0; repeat < 4; repeat++) {
        std::map<std::string, Result> out;
        for (int slot = 0; slot < 4; slot++) {
            auto name = methods[(slot + repeat) % 4];
            auto r = measure(c, p, name);
            std::cerr << repeat + 1 << " " << name << " " << r.seconds << " s\n";
            out.emplace(name, std::move(r));
        }
        for (int slot = 0; slot < 4; slot++) {
            auto name = methods[(slot + repeat) % 4];
            auto& r = out.at(name);
            int mistakes = 0;
            for (size_t i = 0; i < c.size(); ++i)
                mistakes += highest(r.answer[i]) != highest(out.at("full").answer[i]);
            f << repeat + 1 << ',' << slot + 1 << ',' << name << ',' << c.size() << ',' << r.coarse
              << ',' << r.low << ',' << r.fine << ',' << r.seconds << ',' << r.cpu << ',' << mistakes
              << '\n';
        }
        f.flush();
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
