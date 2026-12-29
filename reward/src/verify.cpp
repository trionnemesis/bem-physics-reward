#include "policy.hpp"
#include <set>
// Exploratory deterministic alternative to running all 5 fine solves on
// each plate. The trigger is calibrated on the training group exclusively.
int main(int argc, char** argv) try {
    Timer tm;
    if (argc != 4)
        throw std::runtime_error("verify coarse.csv medium.csv fine.csv");
    auto cases = grid();
    auto a = learner::labels(cases, argv[1]), b = learner::labels(cases, argv[2]);
    double delta = 0;
    for (size_t i = 0; i < cases.size(); i++)
        if (cases[i].split() == "train")
            for (int j = 1; j < actions; j++)
                delta = std::max(delta, std::abs(a[i].s[j] - b[i].s[j]));
    double band = std::ceil(delta * 1000.) / 1000.;
    int coarse_calls = 0, fine_calls = 0, valid = 0, agree = 0, count = 0;
    std::map<size_t, int> pred;
    std::set<std::pair<size_t, int>> queue;
    for (size_t i = 0; i < cases.size(); i++)
        if (cases[i].split() == "interior" || cases[i].split() == "far") {
            coarse_calls += actions;
            for (int j = 1; j < actions; j++)
                if (std::abs(a[i].s[j] - .95) <= band) {
                    queue.emplace(i, 0);
                    queue.emplace(i, j);
                }
            pred[i] = 0;
        }
    std::map<std::pair<size_t, int>, double> k;
    for (int j = 0; j < actions; j++) {
        bem::Geometry g{.1, {.3, -.42}, radius(j), {0., 1.}};
        bem::Boundary boundary(g, 96);
        std::vector<size_t> idx;
        for (auto [i, code] : queue)
            if (code == j)
                idx.push_back(i);
        std::vector<double> ans(idx.size());
#pragma omp parallel for schedule(static)
        for (size_t ii = 0; ii < idx.size(); ii++) {
            auto c = cases[idx[ii]];
            auto z = boundary.slit(c.a / 100., {c.x / 100., -c.d / 100.}, 24);
            if (!(z.opening_lb > 0 && z.equilibrium < .002))
                ans[ii] = -1;
            else
                ans[ii] = z.tension.peak();
        }
        for (size_t ii = 0; ii < idx.size(); ii++) {
            if (ans[ii] <= 0)
                throw std::runtime_error("bad physics");
            k[{idx[ii], j}] = ans[ii];
            fine_calls++;
        }
    }
    for (auto& [i, action] : pred) {
        Row r = a[i].score;
        for (int j = 1; j < actions; j++)
            if (queue.count({i, j}))
                r[j] = reward(j, k.at({i, 0}) / k.at({i, j}));
        action = best(r);
    }
    tm.print("refine_and_select");
    auto ref = learner::labels(cases, argv[3]);
    for (auto [i, action] : pred) {
        count++;
        valid += ref[i].score[action] >= 0;
        agree += action == best(ref[i].score);
    }
    std::cout << "calibration_max,half_band,n,coarse_calls,fine_calls,pass,agree\n"
              << std::setprecision(12) << delta << "," << band << "," << count << "," << coarse_calls
              << "," << fine_calls << "," << valid << "," << agree << "\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
