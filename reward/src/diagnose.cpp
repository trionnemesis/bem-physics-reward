#include "policy.hpp"
// Post-hoc localization of the prompt failure. Mix logits and corrections
// from the two templates for the same cases. No fitting and no extra labels.
using namespace learner;
int main(int argc, char** argv) try {
    if (argc != 4)
        throw std::runtime_error("diagnose exact.adapter main.tsv alt.tsv");
    auto cases = grid();
    Affine model;
    model.load(argv[1]);
    std::array<std::vector<Example>, 2> data = {features(cases, argv[2]), features(cases, argv[3])};
    std::cout << "raw_logits,hidden_input,A,B,C,D,E,min_A_margin\n";
    for (int raw : {0, 1})
        for (int h : {0, 1}) {
            std::array<int, K> counts{};
            double margin = 1e100;
            for (size_t i = 0; i < cases.size(); i++) {
                auto s = cases[i].split();
                if (s != "interior" && s != "far")
                    continue;
                auto x = data[h][i];
                x.base = data[raw][i].base;
                Row z = model.logits(x);
                counts[best(z)]++;
                margin = std::min(margin, z[0] - *std::max_element(z.begin() + 1, z.end()));
            }
            std::cout << raw << "," << h;
            for (int n : counts)
                std::cout << "," << n;
            std::cout << "," << std::setprecision(10) << margin << "\n";
        }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
