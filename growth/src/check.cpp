#include "base.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    require(argc == 1, "check takes no arguments");
    static_cast<void>(argv);
    // 1. Exact infinite-plane traction for nonuniform partitions,
    // including straight paths artificially split into multiple segments.
    double flat = 0, mirror = 0, spectral = 0;
    Geometry g{.11, {-.2, -.5}, 0, {0, 0}};
    for (bool grade : {true, false})
        for (int m : {1, 3, 7, 15})
            for (double a : {-21., 0., 26.})
                for (double tau : {-.17, 0., .19}) {
                    V t = direction(a), n = t.left(), x = g.center - t * g.a;
                    auto v = bem::Stress{0, 1, tau}.traction(n);
                    auto z = bem::PolyBoundary(g, {8, m, 6, grade}, true)
                                 .calc({x, x + t * .021, x + t * .145, x + t * .22}, tau);
                    for (int j : {0, 2})
                        flat = std::max(
                            {flat, std::abs(z.F.k[j] - v.dot(n)), std::abs(z.F.k[j + 1] - v.dot(t))});
                }
    require(flat < 1.e-9, "flat infinite-plane discrepancy");
    // 2. A distinct spectral crack representation in the same finite plate.
    g.r = .27;
    g.hole = {.085, .045};
    bem::PolyBoundary op(g, {48, 20}), half(g, {48, 10});
    for (double a : {-15., 0., 12.})
        for (double tau : {-.13, .1}) {
            V t = direction(a);
            Path p{g.center - t * g.a, g.center + t * g.a};
            auto ref = op.slit(g.a, g.center, 28, a * rad).at(tau).k;
            auto hi = op.calc(p, tau).F.k, lo = half.calc(p, tau).F.k;
            for (int k = 0; k < 4; k++)
                spectral = std::max(spectral, std::abs(2 * hi[k] - lo[k] - ref[k]));
        }
    require(spectral < 2.e-4, "spectral slit regression");
    // 3. Reflection reverses mode II, K_I must remain unchanged.
    auto gm = g;
    gm.hole.y *= -1;
    Path p{{-.31, -.5}, {-.09, -.50}, {-.082, -.504}, {-.072, -.500}, {-.061, -.505}};
    auto a = op.calc(p, .12);
    for (auto& z : p)
        z.y *= -1;
    auto b = bem::PolyBoundary(gm, {48, 20}).calc(p, -.12);
    for (int k = 0; k < 4; k++)
        mirror = std::max(mirror, std::abs(a.F.k[k] - (k % 2 ? -1 : 1) * b.F.k[k]));
    require(mirror < 1.e-7, "mirror regression");
    require(std::abs(kink::tip(0, 1).degrees + 70.52877936550931) < 1.e-11 &&
                kink::tip(1, 0).degrees == 0,
            "MTS sign or pure-shear limit");
    auto A = action(p, {1, .1}, 80), B = action(p, {1, .1}, 40), C = action(p, {1, .1}, 80, cycles * .5);
    require(std::abs(A.mm / B.mm - 8) < 1.e-12 && std::abs(A.mm / C.mm - 2) < 1.e-12, "Paris units");
    bool bad = false;
    try {
        bem::admissible(g, {{-.5, 0}, {.5, 0}});
    } catch (std::domain_error&) {
        bad = true;
    }
    require(bad, "hole intersection accepted");
    bad = false;
    try {
        bem::admissible(g, {{-.1, -.5}, {-.2, -.55}});
    } catch (std::domain_error&) {
        bad = true;
    }
    require(bad, "invalid path accepted");
    std::cout << std::setprecision(8) << "flat_inf_max_abs=" << flat
              << "\nfinite_spectral_max_abs=" << spectral << "\nmirror_max_abs=" << mirror
              << "\nPASS: MTS signs, Paris scaling, invalid paths\n";
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
