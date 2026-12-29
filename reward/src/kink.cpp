#include "policy.hpp"
#include "kink.hpp"
#include <map>

using namespace learner;
struct RowMTS {
    Row angle{}, S{}, score{};
};
int main(int argc, char** argv) try {
    if (argc != 5)
        throw std::runtime_error("kink fine.csv predictions.csv kink.csv sensitivity.csv");
    Timer timer;
    auto cases = grid();
    auto fixed = labels(cases, argv[1]);
    std::ifstream source(argv[1]);
    std::string line;
    std::getline(source, line);
    auto detail = output(argv[3]);
    detail << "id,split,action,straight_S,MTS_S,driving_tip,abs_angle_deg,straight_choice,MTS_choice\n";
    int n = 0, changed = 0, straight_pass = 0, kink_pass = 0;
    std::map<std::string, RowMTS> target;
    for (size_t i = 0; i < cases.size(); ++i) {
        const std::string key = cases[i].id(), group = cases[i].split();
        auto& r = target[key];
        std::array<char, actions> side{};
        double base = 0;
        for (int j = 0; j < actions; ++j) {
            if (!std::getline(source, line))
                throw std::runtime_error("truncated K data");
            std::istringstream stream(line);
            std::array<std::string, 17> f;
            for (auto& s : f)
                std::getline(stream, s, ',');
            bem::Tips tips;
            for (int col = 0; col < 4; ++col)
                tips.k[col] = std::stod(f[8 + col]);
            if (std::abs(tips.peak() - std::stod(f[12])) > 1e-8)
                throw std::runtime_error("inconsistent peak at " + key);
            auto v = kink::peak(tips);
            side[j] = kink::tip(tips.k[0], tips.k[1]).driving >= kink::tip(tips.k[2], tips.k[3]).driving
                          ? 'R'
                          : 'L';
            if (j == 0)
                base = v.driving;
            r.angle[j] = std::abs(v.degrees);
            r.S[j] = base / v.driving;
            r.score[j] = reward(j, r.S[j]);
        }
        const int a = best(fixed[i].score), b = best(r.score);
        if (group == "interior" || group == "far") {
            ++n;
            changed += a != b;
            straight_pass += a == 4;
            kink_pass += b == 4;
        }
        for (int j = 0; j < actions; ++j)
            detail << key << ',' << group << ',' << j << ',' << fixed[i].s[j] << ',' << r.S[j] << ','
                   << side[j] << ',' << r.angle[j] << ',' << a << ',' << b << '\n';
    }
    detail.close();
    // Re-score the same proposals under MTS without fitting another policy.
    struct Counter {
        int n = 0, hits = 0, fails = 0, pass20 = 0;
        double sum = 0, accepted = 0;
        void add(const RowMTS& r, int choice) {
            ++n;
            hits += choice == best(r.score);
            const double u = r.score.at(choice);
            sum += u;
            fails += u < 0;
            pass20 += u >= 0 && choice == 4;
            if (u >= 0)
                accepted += 5 * choice;
        }
    };
    std::map<std::string, Counter> counts;
    std::ifstream prediction(argv[2]);
    std::getline(prediction, line);
    while (std::getline(prediction, line)) {
        std::istringstream s(line);
        std::string key, group, name, choice;
        std::getline(s, key, ',');
        std::getline(s, group, ',');
        std::getline(s, name, ',');
        std::getline(s, choice, ',');
        if (group != "interior" && group != "far")
            throw std::runtime_error("non-test prediction");
        const auto& r = target.at(key);
        counts[name].add(r, std::stoi(choice));
        if (name == "oracle")
            counts["MTS_oracle"].add(r, best(r.score));
    }
    if (counts["MTS_oracle"].n != n || n != 480)
        throw std::runtime_error("incomplete predictions");
    auto totals = output(argv[4]);
    totals << "method,n,mean_reward_MTS,violations_MTS,optimal_MTS,accepted_mass_pct_MTS,pass20_MTS\n";
    for (auto& [name, v] : counts) {
        if (v.n != n)
            throw std::runtime_error("incomplete predictions");
        totals << name << ',' << n << ',' << v.sum / n << ',' << v.fails << ',' << v.hits << ','
               << v.accepted / n << ',' << v.pass20 << '\n';
    }
    totals.close();
    std::cout << "test_cases=" << n << " changed=" << changed << " straight_pass20=" << straight_pass
              << " MTS_pass20=" << kink_pass << '\n';
    timer.print("kink");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
