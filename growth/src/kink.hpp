#pragma once
#include "bem.hpp"

// Erdogan & Sih (1963). Positive opening, local crack-aligned frame.
// For each tip find the maximum tensile hoop stress in the singular field.
// This gives the onset angle only, not a finite-step trajectory.
namespace kink {
struct Direction {
    double degrees;
    double driving;
};
inline double hoop(double KI, double KII, double radians) {
    const double c = std::cos(radians / 2), s = std::sin(radians / 2);
    return c * c * (KI * c - 3 * KII * s);
}
inline Direction tip(double KI, double KII) {
    if (!std::isfinite(KI) || !std::isfinite(KII) || KI < 0 || (KI == 0 && KII == 0))
        throw std::invalid_argument("MTS requires an open or pure-shear tip");
    // Rationalized root. No division by KII when the mode is pure opening.
    double t = -2 * KII / (KI + std::hypot(KI, std::sqrt(8.) * KII));
    double theta = 2 * std::atan(t);
    return {theta * 180 / bem::pi, hoop(KI, KII, theta)};
}
inline Direction peak(const bem::Tips& f) {
    Direction right = tip(f.k[0], f.k[1]), left = tip(f.k[2], f.k[3]);
    return right.driving >= left.driving ? right : left;
}
} // namespace kink
