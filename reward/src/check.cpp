#include "policy.hpp"
#include "kink.hpp"
#include <set>
using namespace learner;
void require(bool x, const std::string& why) {
    if (!x)
        throw std::runtime_error(why);
}
int main() try {
    Timer t;
    using namespace bem;
    auto tension = kink::tip(1, 0);
    auto slip = kink::tip(0, 1);
    require(tension.degrees == 0 && tension.driving == 1, "pure opening direction");
    require(std::abs(slip.degrees + 70.5287793655) < 1e-7 &&
                std::abs(slip.driving - 2. / std::sqrt(3.)) < 1e-10,
            "pure shear direction");
    for (double k : {-.8, -.1, .2, .7}) {
        auto d = kink::tip(1., k);
        require(std::abs(d.degrees + kink::tip(1., -k).degrees) < 1e-10, "mirror direction");
        for (int j = -1800; j <= 1800; j++)
            require(kink::hoop(1, k, j * bem::pi / 1800.) <= d.driving + 1.e-10, "maximum hoop stress");
    }
    auto plate = Geometry{.3, {0, 0}, 0, {0, 1}};
    auto inf = solve(plate, 16, 12, true).at(.37);
    require(std::abs(inf.k[0] - 1) < 1e-10 && std::abs(inf.k[1] - .37) < 1e-10 &&
                std::abs(inf.k[2] - 1) < 1e-10 && std::abs(inf.k[3] - .37) < 1e-10,
            "infinite slit");
    auto plain = solve(plate, 48, 14).tension;
    require(std::abs(plain.k[0] - plain.k[2]) < 1e-9 && std::abs(plain.k[1]) < 1e-9, "symmetry");
    require(std::abs(plain.peak() - 1.05824) < .001, "independent finite plate J");
    auto ref = Geometry{.16, {.44, -.66}, radius(4), {0, 1}};
    auto s1 = solve(ref, 48, 18);
    ref.center.x *= -1;
    auto s2 = solve(ref, 48, 18);
    auto v = s1.at(.17), w = s2.at(-.17);
    for (int j = 0; j < 4; j++)
        require(std::abs(v.k[j] - (j % 2 ? -1. : 1.) * w.k[(j + 2) % 4]) < 1e-8, "mirror/shear");
    require(std::abs(s1.tension.peak() - 1.09735) < .003, "independent open hole J");
    require(s1.opening_lb > 0 && s1.equilibrium < .001, "opening and balance");
    bool rejected = false;
    try {
        Geometry{.3, {0, 0}, .2, {0, 0}}.check();
    } catch (std::invalid_argument&) {
        rejected = true;
    }
    require(rejected, "intersecting geometry");
    auto cases = grid();
    std::map<std::string, int> count;
    std::set<std::string> unique;
    for (auto c : cases) {
        count[c.split()]++;
        unique.insert(c.id());
    }
    require(unique.size() == 1440 && count["train"] == 840 && count["val"] == 120 &&
                count["far"] == 240 && count["interior"] == 240,
            "groups");
    require(reward(4, .95) == 1 && reward(4, .94999) == -1 && reward(0, 1) == 0, "threshold");
    Row z{.9, -.6, .25, .13, -.4}, r{0, .25, .5, -1, -1};
    auto loss = [&](Row l, Loss mode) {
        auto p = probs(l);
        if (mode == Loss::CE)
            return -std::log(p[best(r)]);
        double q = 0;
        for (int j = 0; j < K; j++)
            q += p[j] * (temperature * std::log(p[j]) - r[j]);
        return q;
    };
    std::mt19937 rng(11);
    for (auto mode : {Loss::Exact, Loss::CE}) {
        auto g = gradient(z, r, mode, rng);
        for (int j = 0; j < K; j++) {
            auto plus = z, minus = z;
            plus[j] += 1.e-5;
            minus[j] -= 1.e-5;
            require(std::abs((loss(plus, mode) - loss(minus, mode)) / 2.e-5 - g[j]) < 1.e-8,
                    "analytic gradient");
        }
    }
    auto exact = gradient(z, r, Loss::Exact, rng);
    Row mean{};
    for (int i = 0; i < 100000; i++) {
        auto g = gradient(z, r, Loss::Sampled, rng);
        for (int j = 0; j < K; j++)
            mean[j] += g[j] / 100000;
    }
    for (int j = 0; j < K; j++)
        require(std::abs(mean[j] - exact[j]) < .003, "sampled gradient");
    std::cout << "PASS analytic slit, symmetry, independent FEM, reflection, admissibility, splits, "
                 "rewards, gradients and crack kinking\n";
    t.print("checks");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
