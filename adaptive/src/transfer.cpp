#include "agent.hpp"
using namespace lab;
namespace {
constexpr int n = 480;
void design(const fs::path& root) {
    fs::create_directories(root);
    auto sample = output(root / "sampling.csv");
    sample << "group,seed,generated,accepted,last_id,n32,wall_s,cpu_s\n";
    Cases deck;
    for (char group : std::string("EF")) {
        Timer time;
        const uint64_t seed = group == 'E' ? 2026122981ULL : 2026122982ULL;
        std::mt19937_64 rng(seed);
        auto span = [&](int lo, int hi) {
            return lo + (std::floor(uniform(rng) * ((hi - lo) * 1000)) + .25) / 1000.;
        };
        int used = 0, generated = 0, calls = 0;
        while (used < n) {
            ensure(generated < 100000, "screening limit");
            Cases v;
            for (int i = 0; i < (group == 'E' ? n : 512); ++i) {
                Case c;
                c.id = std::string(1, group) + "-1-" + std::to_string(++generated);
                c.group = group;
                c.batch = 1;
                c.x = span(31, 67);
                c.d = span(60, 115);
                c.a = span(8, 22);
                c.angle = (uniform(rng) < .5 ? -1. : 1.);
                c.angle *= span(7, 20);
                c.hx = 8;
                c.hy = 97;
                c.check();
                v.push_back(c);
            }
            Grid g;
            if (group == 'F')
                calls += solveJobs(v, Mask(v.size(), all), 32, g).calls;
            for (size_t i = 0; i < v.size() && used < n; ++i) {
                if (group == 'F') {
                    double minD = 1;
                    for (int j = 1; j <= 4; ++j)
                        minD = std::min(minD, std::abs(ratio(g[i], j, STRAIGHT) - tau));
                    if (minD > .003)
                        continue;
                }
                deck.push_back(v[i]);
                ++used;
            }
        }
        sample << group << ',' << seed << ',' << generated << ',' << used << ',' << deck.back().id << ','
               << calls << ',' << time.wall() << ',' << time.cpu() << '\n';
    }
    writeCases(root / "cases.csv", deck);
    ensure(readCases(root / "cases.csv").size() == 2 * n, "new deck size");
}
struct Pair {
    Decision nominal, adjusted;
};
Pair policy(const Case& g, const Agent& a, const Row& co, const Row& lo) {
    Pair z;
    z.nominal = decide(g, a, co, lo);
    z.adjusted = z.nominal;
    z.adjusted.fine = 0;
    for (int j = 1; j <= 4; j++)
        if (has(z.nominal.low, j)) {
            auto& e = z.adjusted.estimate[j];
            const double delta = 3. / 32. * (e.center - ratio(co, j, STRAIGHT));
            e.center += delta;
            e.width += std::abs(delta);
            if (e.needsFine())
                request(z.adjusted.fine, j);
        }
    ensure((z.nominal.fine & z.adjusted.fine) == z.nominal.fine, "nested requests");
    return z;
}
void predict(const Cases& deck, const Agent& model, const fs::path& dest) {
    ensure(model.criterion == STRAIGHT, "straight only");
    fs::create_directories(dest);
    auto log = output(dest / "timing.csv");
    log << "stage,n,calls,E,F,wall_s,cpu_s,peak_KiB\n";
    auto timing = [&](std::string stage, Stats s) {
        log << stage << ',' << s.n << ',' << s.calls << ',' << s.counts['E'] << ',' << s.counts['F']
            << ',' << s.elapsed << ',' << s.cpu << ',' << rss() << '\n';
    };
    Timer totalTimer;
    const size_t N = deck.size();
    Grid co, lo, hi;
    timing("coarse", solveJobs(deck, Mask(N, all), 32, co));
    Mask lm(N), hm(N);
    std::vector<Pair> z(N);
    for (size_t i = 0; i < N; ++i)
        lm[i] = model.requestLow(co[i]);
    timing("diagnostic", solveJobs(deck, lm, 24, lo));
    auto g = output(dest / "gate.csv");
    g << "id,action,S32,uses24,center96,width96,center192,width192,nominal_query,adjusted_query\n";
    for (size_t i = 0; i < N; ++i) {
        z[i] = policy(deck[i], model, co[i], lo[i]);
        hm[i] = z[i].adjusted.fine;
        for (int j = 1; j <= 4; j++) {
            auto& a = z[i].nominal.estimate[j];
            auto& b = z[i].adjusted.estimate[j];
            g << deck[i].id << ',' << j << ',' << ratio(co[i], j, STRAIGHT) << ',' << has(lm[i], j)
              << ',' << a.center << ',' << a.width << ',' << b.center << ',' << b.width << ','
              << has(z[i].nominal.fine, j) << ',' << has(hm[i], j) << '\n';
        }
    }
    g.close();
    timing("precision", solveJobs(deck, hm, 192, hi, true));
    auto d = output(dest / "decisions.csv");
    d << "id,n24_mask,nominal_n192_mask,n192_mask,accepted_mask,action\n";
    for (size_t i = 0; i < N; i++) {
        auto m = finish(STRAIGHT, z[i].adjusted, hi[i]);
        d << deck[i].id << ',' << lm[i] << ',' << z[i].nominal.fine << ',' << hm[i] << ',' << m << ','
          << highest(m) << '\n';
    }
    d.close();
    Stats t;
    t.elapsed = totalTimer.wall();
    t.cpu = totalTimer.cpu();
    timing("decision_total", t);
    writeGrid(dest / "n32.csv", deck, co);
    writeGrid(dest / "n24.csv", deck, lo);
    writeGrid(dest / "queried192.csv", deck, hi);
}

void score(const Cases& deck, const Agent& a, const fs::path& pred, const fs::path& truthFile,
           const fs::path& dst) {
    fs::create_directories(dst);
    auto co = readGrid(pred / "n32.csv", deck, true);
    auto lo = readGrid(pred / "n24.csv", deck);
    auto hi = readGrid(pred / "queried192.csv", deck);
    auto inputLog = input(pred / "decisions.csv");
    std::string line;
    std::getline(inputLog, line);
    std::vector<Pair> z;
    for (size_t i = 0; i < deck.size(); i++) {
        auto s = policy(deck[i], a, co[i], lo[i]);
        const unsigned bits = finish(STRAIGHT, s.adjusted, hi[i]);
        ensure(bool(std::getline(inputLog, line)), "incomplete deployment");
        auto row = split(line, 6);
        ensure(row[0] == deck[i].id && integer(row[1]) == int(s.adjusted.low) &&
                   integer(row[2]) == int(s.nominal.fine) && integer(row[3]) == int(s.adjusted.fine) &&
                   integer(row[4]) == int(bits) && integer(row[5]) == highest(bits),
               "deployment mismatch");
        z.push_back(s);
    }
    ensure(!std::getline(inputLog, line), "extra rows");
    auto ref = readGrid(truthFile, deck, true);
    auto sum = output(dst / "summary.csv");
    auto detail = output(dst / "comparison.csv");
    sum << "group,method,n,n32,n24,n192,saved_pct,correct,unsafe,under,wrong_labels,S_mae,S_max_error,"
           "strict_pass\n";
    detail << "id,method,choice,answer,unsafe,low_mask,query_mask,chosen_S192\n";
    for (char key : std::string("EF")) {
        int limit = 0;
        std::vector<std::tuple<double, size_t, int>> order;
        for (size_t i = 0; i < deck.size(); i++)
            if (deck[i].group == key) {
                limit += pop(z[i].adjusted.fine);
                for (int j = 1; j <= 4; j++)
                    order.emplace_back(std::abs(ratio(co[i], j, STRAIGHT) - tau), i, j);
                if (key == 'F') {
                    auto end = order.end();
                    ensure(std::get<0>(*std::min_element(end - 4, end)) <= .003,
                           "supplementary selection");
                }
                for (int j = 0; j <= 4; j++)
                    if (has(z[i].adjusted.fine, j))
                        for (int k = 0; k < 4; k++)
                            ensure(std::abs(hi[i][j].tips.k[k] - ref[i][j].tips.k[k]) < 2e-9,
                                   "query mismatch");
            }
        std::sort(order.begin(), order.end());
        Mask matched(deck.size());
        for (auto [distance, i, j] : order) {
            (void)distance;
            if (!limit)
                break;
            const int price = matched[i] ? 1 : 2;
            if (price <= limit) {
                request(matched[i], j);
                limit -= price;
            }
        }
        ensure(limit <= 1, "matching failure");
        for (std::string method : {"adjusted", "nominal", "coarse", "matched_budget", "full"}) {
            int n32 = 0, n24 = 0, n192 = 0, correct = 0, unsafe = 0, under = 0, count = 0, wrong = 0;
            double totalError = 0, maxError = 0;
            for (size_t i = 0; i < deck.size(); i++)
                if (deck[i].group == key) {
                    count++;
                    const bool learning = method == "adjusted" || method == "nominal";
                    auto& d = method == "adjusted" ? z[i].adjusted : z[i].nominal;
                    unsigned query = learning                     ? d.fine
                                     : method == "matched_budget" ? matched[i]
                                     : method == "full"           ? all
                                                                  : 0;
                    unsigned low = learning ? d.low : 0;
                    n32 += method != "full" ? 5 : 0;
                    n24 += pop(low);
                    n192 += pop(query);
                    unsigned m = 1;
                    for (int j = 1; j <= 4; j++) {
                        const double y = ratio(ref[i], j, STRAIGHT);
                        double v = has(query, j) ? (learning ? ratio(hi[i], j, STRAIGHT) : y)
                                   : learning    ? d.estimate[j].center
                                                 : ratio(co[i], j, STRAIGHT);
                        if (v >= tau)
                            m |= 1u << j;
                        totalError += std::abs(v - y);
                        maxError = std::max(maxError, std::abs(v - y));
                    }
                    unsigned truth = bits(ref[i], STRAIGHT);
                    int pick = highest(m), answer = highest(truth);
                    correct += pick == answer;
                    unsafe += !has(truth, pick);
                    under += has(truth, pick) && pick < answer;
                    wrong += pop(m ^ truth);
                    detail << deck[i].id << ',' << method << ',' << pick << ',' << answer << ','
                           << !has(truth, pick) << ',' << low << ',' << query << ','
                           << ratio(ref[i], pick, STRAIGHT) << '\n';
                }
            ensure(count == n && correct + unsafe + under == n, "bad group");
            sum << key << ',' << method << ',' << count << ',' << n32 << ',' << n24 << ',' << n192 << ','
                << 100. * (1. - n192 / (5. * n)) << ',' << correct << ',' << unsafe << ',' << under
                << ',' << wrong << ',' << totalError / (4 * n) << ',' << maxError << ','
                << (correct == n && n192 <= n / 2) << '\n';
        }
    }
}
} // namespace
int main(int argc, char** argv) try {
    const std::string help = "transfer design dir | predict cases.csv model dest | score cases.csv "
                             "model deployed reference.csv dest";
    ensure(argc >= 3, help);
    std::string cmd = argv[1];
    if (cmd == "design" && argc == 3)
        design(argv[2]);
    else if (cmd == "predict" && argc == 5)
        predict(readCases(argv[2]), Agent::read(argv[3]), argv[4]);
    else if (cmd == "score" && argc == 7)
        score(readCases(argv[2]), Agent::read(argv[3]), argv[4], argv[5], argv[6]);
    else
        throw std::runtime_error(help);
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
