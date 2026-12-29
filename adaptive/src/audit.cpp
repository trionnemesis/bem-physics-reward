#include "core.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    ensure(argc == 4, "audit cases.csv full_n96.csv destination");
    auto cases = readCases(argv[1]);
    auto ref = readGrid(argv[2], cases, true);
    fs::path dir = argv[3];
    fs::create_directories(dir);
    std::vector<size_t> indices;
    std::vector<std::string> stratum;
    std::map<char, std::vector<std::pair<double, size_t>>> groups;
    for (size_t i = 0; i < cases.size(); i++) {
        double dist = 1;
        for (int j = 1; j <= 4; j++)
            dist = std::min(dist, std::abs(ratio(ref[i], j, STRAIGHT) - tau));
        groups[cases[i].group].emplace_back(dist, i);
    }
    for (auto& [g, v] : groups) {
        std::sort(v.begin(), v.end());
        const int nclose = std::min(80, int(v.size() * 2 / 3)),
                  ncontrol = std::min(40, int(v.size()) - nclose);
        std::mt19937_64 rng(2026123000ULL + int(g - 'A' + 1));
        for (int k = int(v.size()) - 1; k > nclose; k--) {
            int j = nclose + int(rng() % (k - nclose + 1));
            std::swap(v[j], v[k]);
        }
        for (int k = 0; k < nclose + ncontrol; k++) {
            indices.push_back(v[k].second);
            stratum.push_back(k < nclose ? "critical" : "random_rest");
        }
    }
    Cases subset;
    for (auto i : indices)
        subset.push_back(cases[i]);
    writeCases(dir / "cases.csv", subset);
    auto times = timings(dir / "timing.csv");
    Grid dense;
    auto stats = solveJobs(subset, Mask(subset.size(), all), 192, dense, true);
    stats.dump(times, "dense_audit");
    writeGrid(dir / "n192.csv", subset, dense);
    auto detail = output(dir / "comparison.csv");
    detail << "id,group,stratum,criterion,choice96,choice192,unsafe96,max_abs_S_delta,nearest96,"
              "nearest192\n";
    auto summary = output(dir / "summary.csv");
    summary << "group,stratum,criterion,n,changed,unsafe96,max_abs_S_delta\n";
    struct Count {
        int n = 0, change = 0, unsafe = 0;
        double error = 0;
    };
    std::map<std::tuple<char, std::string, std::string>, Count> counters;
    for (size_t t = 0; t < indices.size(); ++t)
        for (auto c : {STRAIGHT, MTS}) {
            size_t i = indices[t];
            auto a = highest(bits(ref[i], c)), b = highest(bits(dense[t], c));
            double error = 0., m1 = 1e6, m2 = 1e6;
            for (int j = 1; j <= 4; j++) {
                double x = ratio(ref[i], j, c), y = ratio(dense[t], j, c);
                error = std::max(error, std::abs(x - y));
                m1 = std::min(m1, std::abs(x - tau));
                m2 = std::min(m2, std::abs(y - tau));
            }
            bool unsafe = ratio(dense[t], a, c) < tau;
            detail << cases[i].id << ',' << cases[i].group << ',' << stratum[t] << ',' << label(c) << ','
                   << a << ',' << b << ',' << unsafe << ',' << error << ',' << m1 << ',' << m2 << '\n';
            for (char g : {cases[i].group, '*'}) {
                auto& m = counters[{g, stratum[t], label(c)}];
                ++m.n;
                m.change += a != b;
                m.unsafe += unsafe;
                m.error = std::max(m.error, error);
            }
        }
    for (auto& [key, v] : counters) {
        auto [group, t, c] = key;
        summary << group << ',' << t << ',' << c << ',' << v.n << ',' << v.change << ',' << v.unsafe
                << ',' << v.error << '\n';
    }
    std::cout << "N192 verification " << stats.calls << " calls\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
