#include "pilot.hpp"

using namespace lab;
namespace {
using Values = std::array<double, choices>;
using Sel = std::vector<size_t>;
struct Metrics {
    int n = 0, n32 = 0, n24 = 0, n96 = 0, queried = 0, correct = 0, unsafe = 0, under = 0, wrong = 0,
        fp = 0, fn = 0;
    double absErr = 0, maxErr = 0, acceptedMass = 0;
    void add(unsigned mask, unsigned reference, const Values& estimates, const Values& truth,
             int initial, int extra, int precise) {
        ++n;
        n32 += initial;
        n24 += extra;
        n96 += precise;
        queried += precise > 0;
        int a = highest(mask), b = highest(reference);
        correct += a == b;
        unsafe += !has(reference, a);
        under += a < b && has(reference, a);
        if (has(reference, a))
            acceptedMass += 5 * a;
        for (int j = 1; j <= 4; j++) {
            wrong += has(mask, j) != has(reference, j);
            fp += has(mask, j) && !has(reference, j);
            fn += !has(mask, j) && has(reference, j);
            double e = std::abs(estimates[j] - truth[j]);
            absErr += e;
            maxErr = std::max(maxErr, e);
        }
    }
    void print(std::ostream& out, const std::string& key, const std::string& name) const {
        ensure(n > 0 && correct + unsafe + under == n, "inconsistent scoring");
        out << key << ',' << name << ',' << n << ',' << n32 << ',' << n24 << ',' << n96 << ',' << queried
            << ',' << (1. - n96 / (5. * n)) * 100 << ',' << correct << ',' << 100. * correct / n << ','
            << unsafe << ',' << under << ',' << acceptedMass / n << ',';
        if (name == "descending")
            out << "NA,NA,NA,NA,NA";
        else
            out << wrong << ',' << fp << ',' << fn << ',' << absErr / (4 * n) << ',' << maxErr;
        out << ',' << (n96 * 2 <= n && correct == n) << '\n';
    }
};
struct Fact {
    Values y{}, coarse{}, rich{}, linear{}, forecast{}, width{};
    unsigned lowMask = 0, fineMask = 0, agentChoice = 0, answer = 0;
};
unsigned evaluate(const Values& v) {
    unsigned m = 1;
    for (int j = 1; j <= 4; j++)
        if (v[j] >= tau)
            m |= (1u << j);
    return m;
}
unsigned near(const Values& v, double band) {
    unsigned m = 0;
    for (int j = 1; j <= 4; j++)
        if (std::abs(v[j] - tau) <= band)
            request(m, j);
    return m;
}
unsigned gate(const Fact& f, double weight) {
    unsigned m = 0;
    for (int j = 1; j <= 4; j++)
        if (has(f.lowMask, j) && std::abs(f.forecast[j] - tau) <= weight * f.width[j])
            request(m, j);
    return m;
}
Values replace(const Values& v, unsigned mask, const Values& y) {
    Values out = v;
    for (int j = 1; j <= 4; j++)
        if (has(mask, j))
            out[j] = y[j];
    return out;
}
// Give a non-learning comparator access to the same *number* of high-resolution
// calls in each 480-case batch. Only its coarse margins decide which pair to buy.
// In the 10% variant the count is fixed before any agent outputs are inspected.
void prioritize(const std::vector<Fact>& facts, const Sel& indices, int budget, Mask& mask) {
    std::vector<std::tuple<double, size_t, int>> order;
    for (size_t i : indices)
        for (int j = 1; j <= 4; j++)
            order.emplace_back(std::abs(facts[i].coarse[j] - tau), i, j);
    std::sort(order.begin(), order.end());
    for (auto [dist, i, j] : order) {
        (void)dist;
        int cost = mask[i] ? 1 : 2;
        if (cost <= budget) {
            request(mask[i], j);
            budget -= cost;
        }
        if (!budget)
            break;
    }
    ensure(budget <= 1, "incorrect priority budget");
}
void run(const Cases& c, const Agent& policy, const fs::path& paths, const fs::path& truthFile,
         const fs::path& dst) {
    const size_t n = c.size();
    auto crit = policy.criterion;
    Grid coarse = readGrid(paths / "n32.csv", c, true), low = readGrid(paths / "n24.csv", c),
         precise = readGrid(paths / "queried96.csv", c);
    std::vector<Fact> facts(n);
    // Rebuild the locked policy from its own trace before opening the oracle.
    auto d = input(paths / "decisions.csv"), g = input(paths / "gate.csv");
    std::string line;
    std::getline(d, line);
    std::getline(g, line);
    for (size_t i = 0; i < n; i++) {
        auto& f = facts[i];
        auto s = decide(c[i], policy, coarse[i], low[i]);
        f.agentChoice = finish(crit, s, precise[i]);
        f.lowMask = s.low;
        f.fineMask = s.fine;
        for (int j = 1; j <= 4; j++) {
            f.coarse[j] = ratio(coarse[i], j, crit);
            f.rich[j] = has(s.low, j) ? prediction(low[i], coarse[i], j, crit, richardson) : f.coarse[j];
            f.linear[j] = s.estimate[j].p;
            f.forecast[j] = s.estimate[j].center;
            f.width[j] = s.estimate[j].width;
        }
        ensure(bool(std::getline(d, line)), "incomplete decisions");
        auto z = split(line, 5);
        ensure(z[0] == c[i].id && integer(z[1]) == int(f.agentChoice) &&
                   integer(z[2]) == highest(f.agentChoice) && integer(z[3]) == pop(s.low) &&
                   integer(z[4]) == pop(s.fine),
               "policy replay mismatch");
        ensure(bool(std::getline(g, line)), "incomplete gate");
        auto h = split(line, 5);
        ensure(h[0] == c[i].id && integer(h[1]) == int(s.low) && integer(h[2]) == int(s.fine) &&
                   integer(h[3]) == highest(evaluate(f.coarse)) &&
                   integer(h[4]) == highest(evaluate(f.forecast)),
               "gate mismatch");
        ensure(gate(f, 1.) == s.fine, "gate width mismatch");
    }
    ensure(!std::getline(d, line) && !std::getline(g, line), "extra rows");
    Grid reference = readGrid(truthFile, c, true);
    std::map<std::string, Sel> groups, batches;
    auto per = output(dst / "cases.csv");
    per << "id,group,batch,ref_choice,coarse_choice,projected_choice,forest_choice,agent_choice,N24_"
           "mask,N96_mask,N96_calls,chosen_S96,min_margin32,min_margin96,agent_matches,unsafe\n";
    for (size_t i = 0; i < n; i++) {
        auto& f = facts[i];
        f.answer = bits(reference[i], crit);
        double dist = 1, dist32 = 1;
        for (int j = 0; j <= 4; j++) {
            if (has(f.fineMask, j))
                for (int k = 0; k < 4; k++)
                    ensure(std::abs(precise[i][j].tips.k[k] - reference[i][j].tips.k[k]) < 2.e-9,
                           "oracle and live solve disagree");
            if (j > 0) {
                f.y[j] = ratio(reference[i], j, crit);
                dist = std::min(dist, std::abs(f.y[j] - tau));
                dist32 = std::min(dist32, std::abs(f.coarse[j] - tau));
            }
        }
        ensure(evaluate(replace(f.forecast, f.fineMask, f.y)) == f.agentChoice, "unlocked decisions");
        const auto& z = c[i];
        std::string name(1, z.group), batch = name + '-' + std::to_string(z.batch);
        batches[batch].push_back(i);
        groups[name].push_back(i);
        if (z.group != 'D')
            groups["ABC"].push_back(i);
        groups["ALL"].push_back(i);
        int choice = highest(f.agentChoice);
        per << z.id << ',' << z.group << ',' << z.batch << ',' << highest(f.answer) << ','
            << highest(evaluate(f.coarse)) << ',' << highest(evaluate(f.linear)) << ','
            << highest(evaluate(f.forecast)) << ',' << choice << ',' << f.lowMask << ',' << f.fineMask
            << ',' << pop(f.fineMask) << ',' << (choice ? f.y[choice] : 1.) << ',' << dist32 << ','
            << dist << ',' << (choice == highest(f.answer)) << ',' << (!has(f.answer, choice)) << '\n';
    }
    per.close();
    // Match budgets within each batch. No fine label determines the order.
    Mask matched(n), ten(n);
    for (auto& [key, indices] : batches) {
        int cap = 0;
        for (auto i : indices)
            cap += pop(facts[i].fineMask);
        prioritize(facts, indices, cap, matched);
        prioritize(facts, indices, int(indices.size() / 2), ten);
    }
    auto table = output(dst / "summary.csv");
    auto batchTable = output(dst / "batches.csv");
    for (auto* p : {&table, &batchTable})
        *p << "group,method,n,n32,n24,n96,geometries_refined,saved_pct,correct,agreement_pct,unsafe,"
              "under,accepted_mass_pct,wrong_action_labels,false_positive,false_negative,S_mae,S_max_"
              "error,strict_pass\n";
    auto analysis = [&](const std::string& key, const Sel& indices, std::ostream& out) {
        std::map<std::string, Metrics> metrics;
        for (size_t i : indices) {
            auto& f = facts[i];
            auto record = [&](const std::string& name, const Values& prior, unsigned req, int smaller) {
                auto final = replace(prior, req, f.y);
                metrics[name].add(evaluate(final), f.answer, final, f.y, 5, smaller, pop(req));
            };
            metrics["full"].add(f.answer, f.answer, f.y, f.y, 0, 0, 5);
            metrics["descending"].add(f.answer, f.answer, f.y, f.y, 0, 0,
                                      std::min(5, 6 - highest(f.answer)));
            record("coarse", f.coarse, 0, 0);
            record("old_band", f.coarse, near(f.coarse, .006), 0);
            record("calibrated_band", f.coarse, near(f.coarse, policy.oldTight), 0);
            record("matched_budget", f.coarse, matched[i], 0);
            record("ten_percent", f.coarse, ten[i], 0);
            int u = pop(f.lowMask);
            record("rich_only", f.rich, 0, u);
            record("rich_guard", f.rich, near(f.rich, policy.richardsonGuard), u);
            record("linear_only", f.linear, 0, u);
            record("forest_only", f.forecast, 0, u);
            unsigned lin = 0;
            for (int j = 1; j <= 4; j++) {
                double width = (c[i].shifted() ? 1.5 : 1.) *
                               (2 * policy.q[j] + .05 * std::abs(f.linear[j] - f.coarse[j]));
                if (has(f.lowMask, j) && std::abs(f.linear[j] - tau) <= width)
                    request(lin, j);
            }
            record("linear_guard", f.linear, lin, u);
            auto v = replace(f.forecast, f.fineMask, f.y);
            metrics["agent"].add(f.agentChoice, f.answer, v, f.y, 5, u, pop(f.fineMask));
        }
        for (auto& [name, m] : metrics)
            m.print(out, key, name);
        if (key == "ABC" || key == "D")
            metrics.at("agent").print(std::cout, key, "agent");
    };
    for (auto& [key, v] : groups)
        analysis(key, v, table);
    for (auto& [key, v] : batches)
        analysis(key, v, batchTable);
    // Sensitivity analysis only. Never used to change the locked model.
    auto sweep = output(dst / "sensitivity.csv");
    sweep << "group,method,multiplier,n96,correct,unsafe,wrong_labels\n";
    for (auto& [key, indices] : groups) {
        for (double k : {0., .01, .025, .05, .1, .2, .25, .5, .75, 1., 1.5, 2., 3., 4.})
            for (bool learn : {false, true}) {
                Metrics m;
                for (auto i : indices) {
                    auto& f = facts[i];
                    unsigned mask = learn ? gate(f, k) : near(f.coarse, .006 * k);
                    auto v = replace(learn ? f.forecast : f.coarse, mask, f.y);
                    m.add(evaluate(v), f.answer, v, f.y, 5, learn ? pop(f.lowMask) : 0, pop(mask));
                }
                sweep << key << ',' << (learn ? "agent" : "old_band") << ',' << k << ',' << m.n96 << ','
                      << m.correct << ',' << m.unsafe << ',' << m.wrong << '\n';
            }
    }
}
} // namespace
int main(int argc, char** argv) try {
    ensure(argc == 6, "score cases.csv model agent_output_dir full_n96.csv output_dir");
    auto g = readCases(argv[1]);
    auto policy = Agent::read(argv[2]);
    fs::create_directories(argv[5]);
    run(g, policy, argv[3], argv[4], argv[5]);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
