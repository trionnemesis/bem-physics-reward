#pragma once
#include "bem.hpp"
#include <limits>
#include <string>

// All coordinates passed to this file are in units of plate half-width.
// The crack is x-monotone, oriented from the stationary left tip to the
// growing right tip. Unit tension + signed shear. No contact / plasticity.
namespace bem {
using Path = std::vector<V>;
inline V unit(V a) {
    double l = a.norm();
    if (!(std::isfinite(l) && l > 1.e-10))
        throw std::invalid_argument("degenerate segment");
    return a * (1 / l);
}
inline double dist(V p, V a, V b) {
    V t = unit(b - a);
    return (p - a - t * std::clamp((p - a).dot(t), 0., (b - a).norm())).norm();
}
inline void admissible(const Geometry& g, const Path& p) {
#if defined(BEM_TIME_FACTOR) && BEM_TIME_FACTOR == 4
    constexpr size_t max_vertices = 72; // 4 initial vertices + 64 advances
#else
    constexpr size_t max_vertices = 64;
#endif
    if (p.size() < 2 || p.size() > max_vertices)
        throw std::invalid_argument("invalid path size");
    for (size_t i = 0; i < p.size(); ++i) {
        if (!(std::abs(p[i].x) < 1 && std::abs(p[i].y) < g.H))
            throw std::domain_error("exited plate");
        if (!i)
            continue;
        if (!(p[i].x > p[i - 1].x + 1.e-9))
            throw std::domain_error("not an increasing-x path");
        if (g.r > 0 && dist(g.hole, p[i - 1], p[i]) <= g.r)
            throw std::domain_error("crack reached the void");
    }
}
struct Sym {
    double xx, yy, xy;
    Sym operator-(Sym b) const { return {xx - b.xx, yy - b.yy, xy - b.xy}; }
    Sym operator*(double a) const { return {xx * a, yy * a, xy * a}; }
    void set(double* m, int stride) const {
        m[0] = xx;
        m[1] = xy;
        m[stride] = xy;
        m[stride + 1] = yy;
    }
};
inline Sym G(V r) {
    const double s = r.dot(r), l = -.5 * std::log(s), w = 1. / s;
    return {l + r.x * r.x * w, l + r.y * r.y * w, r.x * r.y * w};
}
// Traction of a positive dislocation at offset r, on a left normal.
// This is -d_t G. Both components of the source are in fixed global axes.
inline Sym traction_kernel(V r, V t) {
    const double w = 1. / r.dot(r), g = r.dot(t) * w;
    return {g + 2 * r.x * w * (g * r.x - t.x), g + 2 * r.y * w * (g * r.y - t.y),
            w * (2 * g * r.x * r.y - t.x * r.y - t.y * r.x)};
}
struct Mesh {
    int N, m;      // panels on width, cells per grown segment
    int first = 6; // initial slit uses first*m cells
    bool grade = true;
};
inline Path discretize(const Path& p, Mesh z) {
    if (z.first < 1 || z.m < 1 || z.m > 128 || z.first > 32 || (p.size() - 2 + z.first) * z.m > 2500)
        throw std::invalid_argument("unsupported cell count");
    Path q{p[0]};
    for (size_t j = 1; j < p.size(); j++) {
        int n = (j == 1 ? z.first : 1) * z.m;
        for (int i = 1; i < n; i++) {
            double f = double(i) / n;
            if (z.grade)
                f = .5 - .5 * std::cos(pi * f);
            q.push_back(p[j - 1] + (p[j] - p[j - 1]) * f);
        }
        q.push_back(p[j]);
    }
    return q;
}
struct PolyResult {
    Tips F; // dimensionless F = K/(sigma*sqrt(pi*L/2)), L=total arclength
    double length = 0, min_jump = std::numeric_limits<double>::infinity(), balance = 0;
    int cells = 0;
};
class PolyBoundary : public Boundary {
    Mesh mesh;

  public:
    PolyBoundary(const Geometry& g, Mesh z, bool infinite = false)
        : Boundary(g, z.N, infinite), mesh(z) {}
    PolyResult calc(const Path& p, double tau) const {
        admissible(base, p);
        if (!std::isfinite(tau))
            throw std::invalid_argument("bad load");
        const Stress far{0, 1, tau};
        const Path q = discretize(p, mesh);
        int M = int(q.size()) - 1, n = nf, k = 2 * M, nrhs = 1, r = k + 1, info = 0;
        std::vector<double> buf(n * r), obs(k * n), schur(k * r);
        // A constant scaled displacement jump U=E'[u]/(4*pi) on [a,b]
        // contributes +U at b, -U at a. The regular panels use the
        // integrated right-normal traction. Adjacent cells share endpoints.
        for (int i = 0; i < nb; i++) {
            const Panel& h = s[i];
            V a = h.mid - h.t * h.h, b = h.mid + h.t * h.h;
            auto Q = [&](V src) { return G(b - src) - G(a - src); };
            Sym prev = Q(q[0]);
            for (int j = 0; j < M; j++) {
                Sym next = Q(q[j + 1]);
                ((next - prev) * (.5 / h.h)).set(buf.data() + 2 * i + 2 * j * n, n);
                prev = next;
            }
            if (i >= outer) {
                V f = far.traction(h.n);
                buf[2 * i + k * n] = -f.x;
                buf[2 * i + 1 + k * n] = -f.y;
            }
        }
        std::vector<double> s0(M + 1);
        std::vector<V> tangent(M);
        for (int i = 0; i < M; i++) {
            V x = (q[i] + q[i + 1]) * .5, t = unit(q[i + 1] - q[i]), normal = t.left();
            s0[i + 1] = s0[i] + (q[i + 1] - q[i]).norm();
            tangent[i] = t;
            for (int j = 0; j < nb; j++) {
                auto a = single(s[j], x, normal);
                int l = 2 * i + 2 * j * k;
                obs[l] = a[0].x;
                obs[l + 1] = a[0].y;
                obs[l + k] = a[1].x;
                obs[l + k + 1] = a[1].y;
            }
            Sym prev = traction_kernel(x - q[0], t);
            for (int j = 0; j < M; j++) {
                Sym next = traction_kernel(x - q[j + 1], t);
                (next - prev).set(schur.data() + 2 * i + 2 * j * k, k);
                prev = next;
            }
            V f = far.traction(normal);
            schur[2 * i + k * k] = -f.x;
            schur[2 * i + 1 + k * k] = -f.y;
        }
        if (n) {
            char N = 'N';
            double minus = -1, one = 1;
            dgetrs_(&N, &n, &r, lu.data(), &n, piv.data(), buf.data(), &n, &info);
            if (info)
                throw std::runtime_error("DGETRS failed");
            dgemm_(&N, &N, &k, &r, &n, &minus, obs.data(), &k, buf.data(), &n, &one, schur.data(), &k);
        }
        std::vector<int> ip(k);
        double* z = schur.data() + k * k;
        dgesv_(&k, &nrhs, schur.data(), &k, ip.data(), z, &k, &info);
        if (info)
            throw std::runtime_error("DGESV failed");
        PolyResult res;
        res.cells = M;
        for (int i = 2 * nb; i < n; i++) {
            double w = buf[i + n * k];
            for (int j = 0; j < k; j++)
                w -= buf[i + n * j] * z[j];
            res.balance = std::max(res.balance, std::abs(w));
        }
        // Correct the endpoint COD factor using a straight crack with
        // the SAME arclength partition. For a unit remote traction the
        // discrete on-line traction is (x-L/2) prod(x-mid)/prod(x-node);
        // its end residues are +R and -Lft. Curved cases need verification.
        double L = s0[M], R = .5 * L, Lft = R;
        res.length = L;
        for (int i = 0; i < M; i++) {
            double mid = .5 * (s0[i] + s0[i + 1]);
            R *= (L - mid) / (L - s0[i]);
            Lft *= mid / s0[i + 1];
            V U{z[2 * i], z[2 * i + 1]};
            double o = U.dot(tangent[i].left()), sl = U.dot(tangent[i]);
            if (!std::isfinite(o + sl))
                throw std::runtime_error("invalid crack displacement");
            res.min_jump = std::min(res.min_jump, o);
            if (i == 0) {
                res.F.k[2] = o;
                res.F.k[3] = sl;
            }
            if (i == M - 1) {
                res.F.k[0] = o;
                res.F.k[1] = sl;
            }
        }
        res.F.k[0] /= R;
        res.F.k[1] /= R;
        res.F.k[2] /= Lft;
        res.F.k[3] /= Lft;
        for (double v : res.F.k)
            if (!std::isfinite(v))
                throw std::runtime_error("nonfinite F");
        return res;
    }
};
} // namespace bem
