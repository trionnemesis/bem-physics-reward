#include "policy.hpp"
using namespace learner;
struct Totals {
    int n = 0, fail = 0, correct = 0, hit20 = 0, guard = 0;
    double sum = 0, removed = 0;
    void add(int action, const Target& t) {
        n++;
        auto r = t.score[action];
        sum += r;
        fail += r < 0;
        correct += action == best(t.score);
        hit20 += action == 4 && r >= 0;
        if (r >= 0)
            removed += 5 * action;
        guard += t.s[action] < .952;
    }
    void report(std::ostream& f, const std::string& method, const std::string& split, int epoch) const {
        f << method << "," << split << "," << epoch << "," << n << "," << sum / n << "," << fail << ","
          << correct << "," << removed / n << "," << hit20 << "," << guard << "\n";
    }
};
int main(int argc, char** argv) try {
    if (argc != 5 && argc != 6)
        throw std::runtime_error(
            "train coarse.csv fine.csv main.tsv existing_output_dir [rephrased.tsv]");
    Timer tm;
    auto cases = grid();
    auto coarse = labels(cases, argv[1]);
    auto main_data = features(cases, argv[3]);
    std::string dir = std::string(argv[4]) + "/";
    auto log = output(dir + "history.csv");
    log << "method,epoch,val_reward\n";
    std::vector<std::pair<std::string, Fit>> fits;
    auto run = [&](const std::string& name, Loss mode, unsigned seed = 11, bool shuffle = false) {
        auto result = fit(cases, main_data, coarse, mode, seed, shuffle, log, name);
        result.selected.save(dir + name + ".adapter");
        result.selected.load(dir + name + ".adapter");
        fits.emplace_back(name, std::move(result));
    };
    run("exact", Loss::Exact);
    run("sft", Loss::CE);
    run("shuffled", Loss::Exact, 11, true);
    for (unsigned seed : {11, 23, 37, 53, 71})
        run("sample" + std::to_string(seed), Loss::Sampled, seed);
    log.close();
    tm.print("fit8");
    // Fine labels and alternate phrasing are read only AFTER checkpoint selection.
    auto fine = labels(cases, argv[2]);
    auto pred = output(dir + "predictions.csv");
    pred << "id,split,method,chosen,best,retention,reward\n";
    auto summary = output(dir + "summary.csv");
    summary
        << "method,split,epoch,n,mean_reward,violations,optimal,accepted_mass_pct,pass20,below_952\n";
    auto assess = [&](const std::string& name, int epoch, const auto& choose) {
        Totals combined, in, far;
        for (size_t i = 0; i < cases.size(); i++) {
            auto split = cases[i].split();
            if (split != "interior" && split != "far")
                continue;
            int a = choose(i);
            const auto& t = fine[i];
            combined.add(a, t);
            (split == "interior" ? in : far).add(a, t);
            pred << cases[i].id() << "," << split << "," << name << "," << a << "," << best(t.score)
                 << "," << t.s[a] << "," << t.score[a] << "\n";
        }
        combined.report(summary, name, "both", epoch);
        in.report(summary, name, "interior", epoch);
        far.report(summary, name, "far", epoch);
    };
    int fixed = fixed_choice(cases, coarse);
    assess("fixed" + std::to_string(fixed), 0, [&](size_t) { return fixed; });
    assess("knn", 0, [&](size_t i) { return neighbors(cases[i], cases, coarse); });
    assess("oracle", 0, [&](size_t i) { return best(fine[i].score); });
    assess("coarse_search", 0, [&](size_t i) { return best(coarse[i].score); });
    for (int re = 0; re < 1 + (argc == 6); re++) {
        std::string tag = re ? "_alt" : "";
        auto data = re ? features(cases, argv[5]) : main_data;
        assess("frozen" + tag, 0, [&](size_t i) { return best(data[i].base); });
        for (const auto& pair : fits) {
            const Fit& fit = pair.second;
            assess(pair.first + tag, fit.epoch,
                   [&](size_t i) { return best(fit.selected.logits(data[i])); });
        }
    }
    pred.close();
    summary.close();
    tm.print("train_total");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
