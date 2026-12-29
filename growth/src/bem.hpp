#pragma once
// Indirect plane-stress BEM for a traction-loaded rectangle with a rotated
// internal slit and optionally one circular void. Unit thickness, E=1, nu=0.30.
// The crack uses analytic, weighted Chebyshev dislocation elements.
#include <algorithm>
#include <array>
#include <cmath>
#include <complex>
#include <stdexcept>
#include <vector>
extern "C" void dgesv_(int*, int*, double*, int*, int*, double*, int*, int*);
namespace bem {
inline constexpr double pi = 3.1415926535897932384626433832795;
struct V {
    double x, y;
    V operator+(V b) const { return {x + b.x, y + b.y}; }
    V operator-(V b) const { return {x - b.x, y - b.y}; }
    V operator*(double c) const { return {x * c, y * c}; }
    V left() const { return {-y, x}; }
    double dot(V b) const { return x * b.x + y * b.y; }
    double norm() const { return std::hypot(x, y); }
};
struct Stress {
    double xx, yy, xy;
    V traction(V n) const { return {xx * n.x + xy * n.y, xy * n.x + yy * n.y}; }
};
struct Panel {
    V mid, t, n;
    double h; // half length
    Panel(V a, V b)
        : mid((a + b) * .5), t((b - a) * (1. / (b - a).norm())), n(t.left() * (-1)),
          h(.5 * (b - a).norm()) {}
};
struct Geometry {
    double a;
    V center;
    double r;
    V hole;
    double H = 2.; // half width = 1
    void check(double phi = 0.) const {
        if (!std::isfinite(phi) || !std::isfinite(a) || !std::isfinite(H) || !std::isfinite(r))
            throw std::invalid_argument("non-finite geometry");
        const V tangent{std::cos(phi), std::sin(phi)};
        if (!(a > 0 && std::abs(center.x) + a * std::abs(tangent.x) < 1. &&
              std::abs(center.y) + a * std::abs(tangent.y) < H && r >= 0))
            throw std::invalid_argument("crack must be strictly internal");
        V v = hole - center;
        V distance = v - tangent * std::clamp(v.dot(tangent), -a, a);
        if (r > 0 && !(std::abs(hole.x) + r < 1. && std::abs(hole.y) + r < H && distance.norm() > r))
            throw std::invalid_argument("void must be internal and separate from crack");
    }
};
// Integrate the traction over BOTH straight panels. For a point force the
// integrated Cartesian traction on a path with right normal (dy,-dx) is
// c times the endpoint increment of the matrix
// [(k+1)theta+xy/r^2, -k log(r)-x^2/r^2; k log(r)-x^2/r^2, (k+1)theta-xy/r^2].
// Average this potential analytically along the source in its local frame.
struct Pot {
    double theta, logr, xx, xy;
};
inline Pot integrated(double x, double y, double h) {
    double a = x - h, b = x + h;
    double l1 = std::log(std::hypot(a, y)), l2 = std::log(std::hypot(b, y));
    if (a == 0 && y == 0)
        l1 = 0; // continuous limits of u log r, v log r
    if (b == 0 && y == 0)
        l2 = 0;
    double A = std::atan2(y * h, a * x + y * y), B = std::atan2(-y * h, b * x + y * y);
    double xy = y * (l2 - l1), xx = 2 * h - y * (A - B);
    return {b * B - a * A + xy, b * l2 - a * l1 - xx, xx, xy};
}
inline std::array<V, 2> single(const Panel& s, const Panel& target) {
    constexpr double nu = .30 / 1.30, k = 1. - 2. * nu;
    double c = -1. / (4 * pi * (1. - nu) * 2 * target.h);
    V t = s.t, l = t.left(), d = target.mid - s.mid, step = target.t * target.h;
    double u = d.dot(t), v = d.dot(l), dx = step.dot(t), dy = step.dot(l);
    Pot a = integrated(u - dx, v - dy, s.h), b = integrated(u + dx, v + dy, s.h);
    double th =
        (k + 1) * (b.theta - a.theta +
                   2 * s.h * std::atan2(2 * (u * dy - v * dx), u * u + v * v - dx * dx - dy * dy));
    double L = k * (b.logr - a.logr), D = b.xx - a.xx, E = b.xy - a.xy;
    V ft = (t * (th + E) + l * (L - D)) * c;
    V fl = (t * (-L - D) + l * (th - E)) * c;
    return {ft * t.x + fl * l.x, ft * t.y + fl * l.y};
}
// Point observation on the slit, off the regular panels.
// Exact line integrals of the full-plane Kelvin point-force stress. Local
// coordinates follow the tangent t and left normal l. The two answers are
// tractions at p (normal n) per unit global x or y force density on panel s.
inline std::array<V, 2> single(const Panel& s, V p, V n) {
    constexpr double nu = .30 / 1.30, k = 1. - 2. * nu, c = -1. / (4 * pi * (1. - nu));
    V t = s.t, l = t.left(), d = p - s.mid;
    double u = d.dot(t), v = d.dot(l), b = u + s.h, a = u - s.h, R = b * b + v * v, L = a * a + v * v;
    double A = .5 * std::log(R / L), B = std::atan2(2 * s.h * v, v * v + a * b);
    double D = .5 * v * v * (1. / L - 1. / R), E = .5 * (B - v * (b / R - a / L));
    Stress st{k * A + 2 * (A - D), -k * A + 2 * D, k * B + 2 * E};
    Stress sl{-k * B + 2 * E, k * B + 2 * (B - E), k * A + 2 * D};
    V vec{n.dot(t), n.dot(l)};
    V ft = st.traction(vec) * c, fl = sl.traction(vec) * c;
    ft = t * ft.x + l * ft.y;
    fl = t * fl.x + l * fl.y;
    return {ft * t.x + fl * l.x, ft * t.y + fl * l.y};
}
// q_n(s) = T_n(s)/(pi sqrt(1-s^2)), n >= 1. Each density integrates
// to zero (crack closure). Its Cauchy transform I_n=w^n/sqrt(z^2-1).
template <class Fill> inline void crack_modes(V p, V n, int m, Fill fill) {
    using Z = std::complex<double>;
    const Z z{p.x, p.y}, root = std::sqrt(z - 1.) * std::sqrt(z + 1.);
    const Z w = 1. / (z + root);
    Z I = 1. / root;
    for (int j = 1; j <= m; j++) {
        I *= w;
        Z yp = -p.y * I * (double(j) / root + z / (root * root));
        const Stress open{I.real() - yp.imag(), I.real() + yp.imag(), -yp.real()};
        const Stress slide{2 * I.imag() + yp.real(), -yp.real(), I.real() - yp.imag()};
        fill(j - 1, open.traction(n), slide.traction(n));
    }
}
struct Tips { // coefficients normalized by sqrt(pi*a), right I,II then left I,II
    std::array<double, 4> k{};
    double peak() const { return std::max(std::hypot(k[0], k[1]), std::hypot(k[2], k[3])); }
};
struct Solution {
    Tips tension, shear;
    double opening_lb = 0.;  // sufficient condition for a fully open slit, unit tension
    double equilibrium = 0.; // magnitude of auxiliary balancing coefficients
    Tips at(double tau) const {
        Tips u;
        for (int i = 0; i < 4; i++)
            u.k[i] = tension.k[i] + tau * shear.k[i];
        return u;
    }
};
extern "C" void dgetrf_(int*, int*, double*, int*, int*, int*);
extern "C" void dgetrs_(char*, int*, int*, const double*, int*, const int*, double*, int*, int*);
extern "C" void dgemm_(const char*, const char*, int*, int*, int*, double*, const double*, int*,
                       const double*, int*, double*, double*, int*);
// Factor the regular exterior+hole block just once per radius. In the block
// equations A f + B z = b and C f + D z = d, solve the small Schur system
// (D - C A^-1 B) z = d - C A^-1 b. z contains both crack mode densities.
class Boundary {
  protected:
    std::vector<Panel> s;
    Geometry base;
    std::vector<double> lu;
    std::vector<int> piv;
    int outer = 0, nb = 0, nf = 0;
    bool inf;

  public:
    Boundary(const Geometry& g, int N, bool infinite = false) : base(g), inf(infinite) {
        g.check();
        if (N < 4 || N > 256 || g.H > 10)
            throw std::invalid_argument("resolution outside supported range");
        auto line = [&](V a, V b, int np) {
            for (int i = 0; i < np; i++)
                s.emplace_back(a + (b - a) * (double(i) / np), a + (b - a) * (double(i + 1) / np));
        };
        if (!inf) {
            double h = g.H;
            int nh = int(std::ceil(h * N));
            line({-1, -h}, {1, -h}, N);
            line({1, -h}, {1, h}, nh);
            line({1, h}, {-1, h}, N);
            line({-1, h}, {-1, -h}, nh);
        }
        outer = int(s.size());
        if (g.r > 0) {
            auto circ = [&](int i) {
                return g.hole + V{std::cos(-pi * i / N), std::sin(-pi * i / N)} * g.r;
            };
            for (int i = 0; i < 2 * N; i++)
                s.emplace_back(circ(i), circ(i + 1));
        }
        nb = int(s.size());
        nf = 2 * nb + (inf ? 0 : 3);
        lu.resize(size_t(nf) * nf);
        piv.resize(nf);
        auto A = [&](int i, int j) -> double& { return lu[i + size_t(j) * nf]; };
        for (int i = 0; i < nb; i++) {
            auto col = [&](int j, V v) {
                A(2 * i, j) = v.x;
                A(2 * i + 1, j) = v.y;
            };
            for (int j = 0; j < nb; j++) {
                if (i == j) {
                    A(2 * i, 2 * i) = .5;
                    A(2 * i + 1, 2 * i + 1) = .5;
                    continue;
                }
                auto tr = single(s[j], s[i]);
                col(2 * j, tr[0]);
                col(2 * j + 1, tr[1]);
            }
            if (!inf) {
                // Zero resultant and moment of the auxiliary layer forces
                // remove three rigid-motion null modes of the Neumann problem.
                for (int j = 0; j < 3; j++) {
                    V q = j == 0 ? V{1, 0} : j == 1 ? V{0, 1} : s[i].mid.left();
                    col(2 * nb + j, q);
                    A(2 * nb + j, 2 * i) = 2 * s[i].h * q.x;
                    A(2 * nb + j, 2 * i + 1) = 2 * s[i].h * q.y;
                }
            }
        }
        int info = 0;
        if (nf)
            dgetrf_(&nf, &nf, lu.data(), &nf, piv.data(), &info);
        if (info)
            throw std::runtime_error("DGETRF failed");
    }
    // The crack basis lives in local (tangent,normal) axes. Transform both
    // influence blocks, the observation points and both remote load columns.
    Solution slit(double a, V center, int m, double phi = 0) const {
        Geometry g = base;
        g.a = a;
        g.center = center;
        g.check(phi);
        const V tangent{std::cos(phi), std::sin(phi)}, normal = tangent.left();
        auto local = [&](V v) { return V{tangent.dot(v), normal.dot(v)}; };
        auto global = [&](V v) { return tangent * v.x + normal * v.y; };
        if (m < 2 || m > 128)
            throw std::invalid_argument("2..128 crack modes required");
        int n = nf, k = 2 * m, nrhs = 2, p = k + nrhs, info = 0;
        std::vector<double> buf(n * p), obs(k * n), schur(k * p);
        // buf starts with [B b]. b cancels the background stress on the hole.
        for (int i = 0; i < nb; i++) {
            constexpr double nodes[] = {.2386191860831969, .6612093864662645, .9324695142031521};
            constexpr double wt[] = {.467913934572691, .3607615730481386, .1713244923791704};
            for (int h = 0; h < 3; h++)
                for (int sign : {-1, 1}) {
                    V pt = s[i].mid + s[i].t * (sign * nodes[h] * s[i].h);
                    crack_modes(local(pt - center) * (1. / a), local(s[i].n), m, [&](int j, V op, V sl) {
                        op = global(op);
                        sl = global(sl);
                        int l = 2 * i + 2 * j * n;
                        buf[l] += .5 * wt[h] * op.x;
                        buf[l + 1] += .5 * wt[h] * op.y;
                        buf[l + n] += .5 * wt[h] * sl.x;
                        buf[l + n + 1] += .5 * wt[h] * sl.y;
                    });
                }
            if (i >= outer) {
                int l = 2 * i + n * k;
                buf[l + 1] = -s[i].n.y;
                buf[l + n] = -s[i].n.y;
                buf[l + n + 1] = -s[i].n.x;
            }
        }
        for (int i = 0; i < m; i++) {
            double th = pi * (i + 1) / (m + 1);
            V pt = center + tangent * (a * std::cos(th));
            for (int j = 0; j < nb; j++) {
                auto tr = single(s[j], pt, normal);
                tr[0] = local(tr[0]);
                tr[1] = local(tr[1]);
                int l = 2 * i + 2 * j * k;
                obs[l] = tr[0].x;
                obs[l + 1] = tr[0].y;
                obs[l + k] = tr[1].x;
                obs[l + k + 1] = tr[1].y;
            }
            for (int j = 0; j < m; j++) {
                double f = -std::sin((j + 1) * th) / std::sin(th);
                int l = 2 * i + 2 * j * k;
                schur[l + 1] = f;
                schur[l + k] = f;
            }
            // Cancel uniform background tension and shear on the slit faces.
            V tension = local(Stress{0, 1, 0}.traction(normal));
            V shear = local(Stress{0, 0, 1}.traction(normal));
            schur[2 * i + k * k] = -tension.x;
            schur[2 * i + 1 + k * k] = -tension.y;
            schur[2 * i + (k + 1) * k] = -shear.x;
            schur[2 * i + 1 + (k + 1) * k] = -shear.y;
        }
        if (n) {
            char N = 'N';
            double minus = -1, one = 1;
            dgetrs_(&N, &n, &p, lu.data(), &n, piv.data(), buf.data(), &n, &info);
            if (info)
                throw std::runtime_error("DGETRS failed");
            dgemm_(&N, &N, &k, &p, &n, &minus, obs.data(), &k, buf.data(), &n, &one, schur.data(), &k);
        }
        std::vector<int> ip(k);
        double* z = schur.data() + k * k;
        dgesv_(&k, &nrhs, schur.data(), &k, ip.data(), z, &k, &info);
        if (info)
            throw std::runtime_error("DGESV failed");
        Solution res;
        res.opening_lb = z[0];
        // COD normal / sin(theta) proportional to sum c_j sin(j theta)/(j sin(theta)).
        // |sin(j theta)| <= j sin(theta) on [0,pi] gives a conservative lower bound.
        for (int j = 1; j < m; j++)
            res.opening_lb -= std::abs(z[2 * j]);
        for (int t = 0; t < 2; t++) {
            auto& val = t ? res.shear.k : res.tension.k;
            for (int j = 0; j < m; j++)
                for (int l = 0; l < 2; l++) {
                    double v = z[k * t + 2 * j + l];
                    val[l] += v;
                    val[l + 2] += j % 2 ? -v : v;
                }
            for (int i = 2 * nb; i < n; i++) {
                double w = buf[i + n * (k + t)];
                for (int j = 0; j < k; j++)
                    w -= buf[i + n * j] * z[k * t + j];
                res.equilibrium = std::max(res.equilibrium, std::abs(w));
            }
            for (double v : val)
                if (!std::isfinite(v))
                    throw std::runtime_error("nonfinite K");
        }
        return res;
    }
};
inline Solution solve(const Geometry& g, int N, int m, bool infinite = false) {
    return Boundary(g, N, infinite).slit(g.a, g.center, m);
}
} // namespace bem
