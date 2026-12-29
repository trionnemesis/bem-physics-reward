#include "policy.hpp"
#include <array>

// A fixed checkpoint, three prompt templates, and two mean shifts. Calibration
// sees only paired TRAINING inputs. Reference labels are loaded after predictions.
using namespace learner;
int main(int argc, char** argv) try {
    if (argc != 7)
        throw std::runtime_error(
            "transfer exact.adapter p0.tsv p1.tsv p2.tsv n96.csv existing_output_dir");
    Timer timer;
    auto cases = grid();
    Affine model;
    model.load(argv[1]);
    auto out = output(std::string(argv[6]) + "/transfer.csv");
    auto detail = output(std::string(argv[6]) + "/transfer_choices.csv");
    auto shifts = output(std::string(argv[6]) + "/shift.csv");
    out << "template,method,n,reward,violations,optimal,changed_from_exact,A,B,C,D,E\n";
    detail << "id,template,method,chosen,best,retention,reward\n";
    shifts << "template,A,B,C,D,E\n";
    std::vector<Row> original(cases.size());
    std::map<std::pair<int, std::string>, std::vector<int>> choice;
    for (int t = 0; t < 3; ++t) {
        auto data = features(cases, argv[2 + t]);
        std::vector<Row> logits;
        Row shift{};
        int n = 0;
        for (size_t i = 0; i < cases.size(); ++i) {
            logits.push_back(model.logits(data[i]));
            if (t == 0)
                original[i] = logits[i];
            if (cases[i].split() == "train") {
                ++n;
                for (int j = 0; j < K; ++j)
                    shift[j] += logits[i][j] - original[i][j];
            }
        }
        if (n != 840)
            throw std::runtime_error("unexpected calibration count");
        shifts << t;
        for (double& z : shift) {
            z /= n;
            shifts << ',' << z;
        }
        shifts << '\n';
        for (size_t i = 0; i < cases.size(); ++i) {
            choice[{t, "frozen"}].push_back(best(data[i].base));
            choice[{t, "exact"}].push_back(best(logits[i]));
            if (t) {
                Row adjusted = logits[i];
                for (int j = 0; j < K; ++j)
                    adjusted[j] -= shift[j];
                choice[{t, "centered"}].push_back(best(adjusted));
            }
        }
    }
    auto fine = labels(cases, argv[5]);
    for (const auto& [key, selected] : choice) {
        auto [t, method] = key;
        std::array<int, K> count{};
        int n = 0, fail = 0, hit = 0, changed = 0;
        double total = 0;
        for (size_t i = 0; i < cases.size(); ++i) {
            auto g = cases[i].split();
            if (g != "interior" && g != "far")
                continue;
            int action = selected[i], optimal = best(fine[i].score);
            double r = fine[i].score[action];
            ++n;
            ++count[action];
            total += r;
            fail += r < 0;
            hit += action == optimal;
            changed += action != best(original[i]);
            detail << cases[i].id() << ',' << t << ',' << method << ',' << action << ',' << optimal
                   << ',' << fine[i].s[action] << ',' << r << '\n';
        }
        if (n != 480)
            throw std::runtime_error("wrong sample size");
        out << t << ',' << method << ',' << n << ',' << total / n << ',' << fail << ',' << hit << ','
            << changed;
        for (int v : count)
            out << ',' << v;
        out << '\n';
    }
    shifts.close();
    detail.close();
    out.close();
    timer.print("transfer");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
