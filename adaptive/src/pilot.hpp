#pragma once
#include "agent.hpp"

namespace lab {
constexpr double richardson = (1. - 32. * 32. / (96. * 96.)) / (32. * 32. / (24. * 24.) - 1.);
struct Pilot {
    Cases cases;
    Grid g24, g32, g96;
    Grid read(const fs::path& path, bool init) {
        auto f = input(path);
        std::string line;
        std::getline(f, line);
        Grid grid(960);
        int train = 0, cal = 0;
        for (size_t i = 0; i < grid.size(); i++)
            for (int j = 0; j < choices; j++) {
                ensure(bool(std::getline(f, line)), "incomplete old grid");
                auto z = split(line, 17);
                ensure(z[1] == "train" || z[1] == "val", "test rows must not enter training");
                char group = z[1] == "train" ? 'T' : 'V';
                Case c{z[0], group, 0, value(z[2]), value(z[3]), value(z[4])};
                c.check();
                if (!j) {
                    if (init)
                        cases.push_back(c);
                    if (group == 'T')
                        train++;
                    else
                        cal++;
                }
                ensure(cases[i].id == c.id && cases[i].shape() == c.shape() && cases[i].group == group &&
                           integer(z[5]) == j,
                       "pilot key mismatch");
                auto& e = grid[i][j];
                for (int k = 0; k < 4; k++)
                    e.tips.k[k] = value(z[8 + k]);
                e.lb = value(z[15]);
                e.bal = value(z[16]);
                e.check(c.id);
                ensure(std::abs(ratio(grid[i], j, STRAIGHT) - value(z[13])) < 1.e-8,
                       "old retention mismatch");
            }
        ensure(train == 840 && cal == 120 && !std::getline(f, line), "wrong pilot size");
        return grid;
    }
    explicit Pilot(const fs::path& p) {
        g24 = read(p / "pilot24.csv", true);
        g32 = read(p / "pilot32.csv", false);
        g96 = read(p / "pilot96.csv", false);
    }
    Agent fit(Criterion crit, std::ostream& info) const {
        Agent a;
        a.criterion = crit;
        double xy = 0, xx = 0;
        for (size_t i = 0; i < cases.size(); i++)
            if (cases[i].group == 'T')
                for (int j = 0; j < choices; j++)
                    for (int k = 0; k < 4; k++) {
                        double x = g32[i][j].tips.k[k] - g24[i][j].tips.k[k];
                        double y = g96[i][j].tips.k[k] - g32[i][j].tips.k[k];
                        xy += x * y;
                        xx += x * x;
                    }
        a.alpha = xy / xx;
        std::vector<Sample> data;
        for (size_t i = 0; i < cases.size(); i++)
            for (int j = 1; j < choices; j++) {
                double s = ratio(g32[i], j, crit), t = ratio(g96[i], j, crit);
                a.screen = std::max(a.screen, 3. * std::abs(s - t));
                if ((s >= tau) != (t >= tau))
                    a.oldTight = std::max(a.oldTight, std::abs(s - tau));
                double r = prediction(g24[i], g32[i], j, crit, richardson);
                a.richardsonGuard = std::max(a.richardsonGuard, 2. * std::abs(t - r));
                if (cases[i].group != 'T')
                    continue;
                double p = prediction(g24[i], g32[i], j, crit, a.alpha);
                a.q[j] = std::max(a.q[j], std::abs(t - p));
                data.push_back({features(cases[i], j, g24[i], g32[i], p, crit), t - p});
            }
        ensure(data.size() == 3360, "training size");
        std::vector<int> ids(data.size());
        std::iota(ids.begin(), ids.end(), 0);
        std::mt19937_64 rng(48151623ULL + int(crit));
        size_t nodes = 0;
        for (auto& t : a.trees) {
            t.build(data, ids, 0, rng);
            nodes += t.nodes.size();
        }
        double eCoarse = 0, eProjected = 0, eForecast = 0;
        int n = 0;
        for (size_t i = 0; i < cases.size(); i++)
            if (cases[i].group == 'V')
                for (int j = 1; j < choices; j++) {
                    auto e = a.estimate(cases[i], j, g24[i], g32[i]);
                    double y = ratio(g96[i], j, crit);
                    eCoarse += std::abs(y - ratio(g32[i], j, crit));
                    eProjected += std::abs(y - e.p);
                    eForecast += std::abs(y - e.center);
                    n++;
                    a.calibration = std::max(a.calibration, std::abs(y - e.center));
                }
        double floor = .5 * (*std::max_element(a.q.begin(), a.q.end()));
        for (int j = 1; j <= 4; j++)
            a.q[j] = std::max({a.q[j], floor, a.calibration});
        info << label(crit) << ',' << a.alpha << ',' << a.screen << ',' << a.oldTight << ','
             << a.calibration << ',' << a.richardsonGuard;
        for (int j = 1; j <= 4; j++)
            info << ',' << a.q[j];
        info << ',' << nodes << ',' << eCoarse / n << ',' << eProjected / n << ',' << eForecast / n
             << '\n';
        return a;
    }
};
} // namespace lab
