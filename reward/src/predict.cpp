#include "policy.hpp"
#include "kink.hpp"
#include "qwen.hpp"
using namespace learner;
int main(int argc, char** argv) try {
    if (argc != 6)
        throw std::runtime_error("predict adapter cache.tsv|model.safetensors x_mm d_mm a_mm");
    auto mm = [](std::string value) {
        size_t n = 0;
        int result = std::stoi(value, &n);
        if (n != value.size())
            throw std::invalid_argument("coordinates must be integer millimeters");
        return result;
    };
    Case c{mm(argv[3]), mm(argv[4]), mm(argv[5])};
    if (c.x < 30 || c.x > 68 || c.d < 42 || c.d > 108 || c.a < 10 || c.a > 20)
        throw std::invalid_argument("stay inside the studied range x=30..68,d=42..108,a=10..20");
    Affine model;
    model.load(argv[1]);
    Example f;
    std::string path = argv[2];
    Timer t;
    if (path.size() >= 4 && path.substr(path.size() - 4) == ".tsv") {
        auto all = grid();
        auto cache = features(all, path);
        auto pos = std::find_if(all.begin(), all.end(), [&](Case v) { return v.id() == c.id(); });
        if (pos == all.end())
            throw std::runtime_error("point not in grid, use original .safetensors");
        f = cache[pos - all.begin()];
    } else {
        qwen::Model q(path);
        auto v = q.encode({c}, 0)[0];
        std::copy_n(v.begin(), K, f.base.begin());
        std::copy_n(v.begin() + K, H, f.h.begin());
    }
    int action = best(model.logits(f));
    int final = 0, turning = 0;
    std::cout << std::fixed << std::setprecision(6) << "model proposes " << char('A' + action)
              << ", removal " << 5 * action << "%\n";
    double reference = 0, mts_reference = 0;
    std::cout << "code mass_removed_pct radius_mm Khat_right_I Khat_right_II Khat_left_I Khat_left_II "
                 "straight_S straight MTS_S MTS abs_angle_deg\n";
    for (int j = 0; j < K; j++) {
        auto z = bem::solve({c.a / 100., {c.x / 100., -c.d / 100.}, radius(j), {0, 1}}, 96, 24);
        if (z.opening_lb <= 0. || z.equilibrium > .002)
            throw std::runtime_error("invalid contact or balance");
        const auto direction = kink::peak(z.tension);
        if (j == 0) {
            reference = z.tension.peak();
            mts_reference = direction.driving;
        }
        const double mts = mts_reference / direction.driving;
        double s = reference / z.tension.peak();
        std::cout << char('A' + j) << " " << 5 * j << " " << 100 * radius(j);
        for (double k : z.tension.k)
            std::cout << " " << k;
        std::cout << " " << s << " " << (s >= .95 ? "pass" : "fail") << " " << mts << " "
                  << (mts >= .95 ? "pass" : "fail") << " " << std::abs(direction.degrees)
                  << (std::min(std::abs(s - .95), std::abs(mts - .95)) < .002 ? " (near limit)" : "")
                  << "\n";
        if (s >= .95)
            final = j;
        if (mts >= .95)
            turning = j;
    }
    std::cout << "BEM maximum over five choices, straight: " << char('A' + final)
              << ", MTS: " << char('A' + turning)
              << ". Crack-only criterion, not a safety certification.\n";
    t.print("predict_and_check");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
