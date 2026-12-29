#include "pilot.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    ensure(argc == 2, "check pilot_directory");
    for (double angle : {-42., -20., -7., 0., 16., 22., 50.}) {
        double r = angle * bem::pi / 180., s = std::sin(r), c = std::cos(r);
        bem::Geometry g{.17, {.21, -.4}, 0, {0, 1}};
        auto v = bem::Boundary(g, 24, true).slit(g.a, g.center, 12, r);
        for (int i : {0, 2}) {
            ensure(std::abs(v.tension.k[i] - c * c) < 1e-10 &&
                       std::abs(v.tension.k[i + 1] - s * c) < 1e-10,
                   "inclined analytical tension");
            ensure(std::abs(v.shear.k[i] + 2 * s * c) < 1e-10 &&
                       std::abs(v.shear.k[i + 1] - (c * c - s * s)) < 1e-10,
                   "inclined analytical shear");
        }
    }
    bem::Geometry g{.17, {.43, -.82}, radius(4), {-.12, .9}};
    auto t = bem::Boundary(g, 48).slit(g.a, g.center, 16, .29);
    g.center.x *= -1;
    g.hole.x *= -1;
    auto v = bem::Boundary(g, 48).slit(g.a, g.center, 16, -.29);
    for (double shear : {0., -.23, .15}) {
        auto l = t.at(shear), r = v.at(-shear);
        for (int i = 0; i < 4; i++)
            ensure(std::abs(l.k[i] - (i % 2 ? -1 : 1) * r.k[(i + 2) % 4]) < 2.e-8, "mirror");
    }
    bool rejected = false;
    try {
        bem::Geometry{.5, {0, 0}, .1, {.25, .25}}.check(bem::pi / 4);
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    ensure(rejected, "oblique intersection not rejected");
    rejected = false;
    try {
        bem::Geometry{.3, {.5, 1.9}, 0, {0, 1}}.check(bem::pi / 4);
    } catch (const std::invalid_argument&) {
        rejected = true;
    }
    ensure(rejected, "slit beyond upper edge");
    ensure(std::abs(kink::tip(0, 1).degrees + 70.5287793655) < 1.e-8, "pure II angle");
    ensure(highest(21) == 4 && highest(5) == 2 && highest(1) == 0, "nonmonotone selections");
    unsigned mask = 0;
    request(mask, 2);
    request(mask, 2);
    request(mask, 4);
    ensure(mask == 21 && pop(mask) == 3, "baseline must be counted only once");
    Estimate band;
    band.center = tau;
    band.width = 0.;
    ensure(band.needsFine(), "boundary tie");
    Pilot p(argv[1]);
    double maxDiff = 0;
    Cases c{p.cases[0], p.cases[93], p.cases[501], p.cases.back()};
    for (int n : {24, 32, 96}) {
        Grid rr;
        auto st = solveJobs(c, Mask(c.size(), all), n, rr);
        ensure(st.calls == 20, "batch count");
        auto& r = n == 24 ? p.g24 : n == 32 ? p.g32 : p.g96;
        int i = 0;
        for (int z : {0, 93, 501, 959}) {
            for (int a = 0; a < 5; a++)
                for (int k = 0; k < 4; k++)
                    maxDiff = std::max(maxDiff, std::abs(rr[i][a].tips.k[k] - r[z][a].tips.k[k]));
            i++;
        }
    }
    ensure(maxDiff < 1.e-8, "horizontal regression");
    std::cout << "PASS: inclined analytic slit, tension/shear, reflection, intersection, mixed mode, "
                 "masks, 60 pilot solves. max |F-Fpilot|="
              << maxDiff << '\n';
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
