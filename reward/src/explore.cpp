// Pack precomputed experimental results into a single offline, read-only HTML chart.
// No model files or HTTP service are needed to read it.
#include "policy.hpp"
using namespace learner;
int main(int argc, char** argv) try {
    if (argc != 5)
        throw std::runtime_error("explore report_dir cache_dir template.html output.html");
    const std::string dir = std::string(argv[1]) + "/", cache = std::string(argv[2]) + "/";
    auto all = grid();
    Affine policy;
    policy.load(dir + "exact.adapter");
    auto f0 = features(all, cache + "p0.tsv");
    auto f1 = features(all, cache + "p1.tsv");
    auto f2 = features(all, cache + "p2.tsv");
    std::ifstream page(argv[3]), rows(dir + "kink.csv");
    auto html = output(argv[4]);
    std::string line;
    bool inserted = false;
    while (std::getline(page, line)) {
        if (line != "/* CASE_DATA */") {
            html << line << '\n';
            continue;
        }
        inserted = true;
        std::getline(rows, line);
        html << "const cases={\n";
        for (size_t i = 0; i < all.size(); ++i) {
            const auto& c = all[i];
            html << '"' << c.id() << "\":[\"" << c.split() << "\"," << best(policy.logits(f0[i])) << ','
                 << best(policy.logits(f1[i])) << ',' << best(policy.logits(f2[i]));
            for (int j = 0; j < actions; j++) {
                if (!std::getline(rows, line))
                    throw std::runtime_error("missing kink table");
                std::istringstream row(line);
                std::array<std::string, 9> s;
                for (auto& v : s)
                    if (!std::getline(row, v, ','))
                        throw std::runtime_error("invalid kink row");
                if (s[0] != c.id() || std::stoi(s[2]) != j || s[1] != c.split())
                    throw std::runtime_error("row order mismatch");
                html << ",[" << std::stod(s[3]) << ',' << std::stod(s[4]) << ',' << std::stod(s[6])
                     << "]";
            }
            html << "]" << (i + 1 == all.size() ? "\n" : ",\n");
        }
        html << "};\n";
    }
    if (!inserted)
        throw std::runtime_error("missing HTML template");
    html.close();
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
