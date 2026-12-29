#include "core.hpp"
using namespace lab;
namespace {
struct Point {
    unsigned lower = 0, fine = 0;
    int proposed = -1, decision = -1;
    std::array<std::array<double, 4>, 4> values{};
};
std::vector<Point> get(const fs::path& dir, const Cases& c) {
    auto bands = input(dir / "bands.csv"), dec = input(dir / "decisions.csv"),
         gate = input(dir / "gate.csv");
    std::string line;
    std::getline(dec, line);
    std::getline(bands, line);
    std::getline(gate, line);
    std::vector<Point> data;
    for (auto& v : c) {
        Point p;
        std::getline(dec, line);
        auto d = split(line, 5);
        std::getline(gate, line);
        auto g = split(line, 5);
        ensure(v.id == d[0] && v.id == g[0], "bad point key");
        p.decision = integer(d[2]);
        p.proposed = integer(g[4]);
        p.lower = integer(g[1]);
        p.fine = integer(g[2]);
        for (int j = 0; j < 4; j++) {
            std::getline(bands, line);
            auto b = split(line, 10);
            ensure(v.id == b[0] && integer(b[1]) == j + 1, "bad band key");
            p.values[j] = {value(b[2]), value(b[4]), value(b[7]), value(b[8])};
        }
        data.push_back(p);
    }
    return data;
}
// Optional further holdout. The primary N96 table also works without this block.
void secondary(std::ostream& f, const fs::path& path) {
    if (!fs::exists(path / "eval/summary.csv")) {
        f << "const hasAdditional=false;\n";
        return;
    }
    auto deck = readCases(path / "cases.csv");
    auto oracle = readGrid(path / "oracle/n192.csv", deck, true);
    auto pred = input(path / "blind/decisions.csv"), bands = input(path / "blind/gate.csv");
    auto summary = input(path / "eval/summary.csv");
    std::string s;
    std::getline(summary, s);
    f << "const hasAdditional=true;\n";
    while (std::getline(summary, s)) {
        auto t = split(s, 14);
        ensure((t[0] + t[1]).find_first_not_of("EFabcdefghijklmnopqrstuvwxyz_") == std::string::npos,
               "key");
        int actions = integer(t[5]);
        f << "scores['0_" << t[0] << '_' << t[1] << "']=[" << integer(t[2]) << ',' << actions << ','
          << integer(t[7]) << ',' << integer(t[8]) << ',' << integer(t[4]) << ",0];\n";
    }
    std::getline(pred, s);
    std::getline(bands, s);
    for (size_t i = 0; i < deck.size(); i++) {
        auto& c = deck[i];
        ensure(c.id.find_first_not_of("EF-0123456789") == std::string::npos, "key");
        std::getline(pred, s);
        auto d = split(s, 6);
        ensure(c.id == d[0], "secondary case");
        std::ostringstream values;
        values << std::setprecision(14);
        unsigned start = 1;
        for (int j = 1; j <= 4; ++j) {
            std::getline(bands, s);
            auto v = split(s, 10);
            ensure(c.id == v[0] && j == integer(v[1]), "secondary gate");
            if (value(v[6]) >= tau)
                start |= 1u << j;
            values << ",[" << value(v[2]) << ',' << value(v[4]) << ',' << value(v[6]) << ','
                   << value(v[7]) << ',' << ratio(oracle[i], j, STRAIGHT) << ']';
        }
        f << "cases.push(['" << c.id << "'," << c.x << ',' << c.d << ',' << c.a << ',' << c.angle << ','
          << c.hx << ',' << c.hy << ",[" << integer(d[1]) << ',' << integer(d[3]) << ','
          << highest(start) << ',' << integer(d[5]) << ',' << highest(bits(oracle[i], STRAIGHT)) << ",-1"
          << values.str() << "]]);\n";
        if (integer(d[3]))
            f << "scores['0_" << c.group << "_adjusted'][5]++;\n";
    }
}

} // namespace
int main(int argc, char** argv) try {
    ensure(argc == 5, "explorer cases.csv report_dir template.html output.html");
    auto c = readCases(argv[1]);
    fs::path base = argv[2];
    auto ref = readGrid(base / "oracle/n96.csv", c, true);
    auto v0 = get(base / "blind/straight", c), v1 = get(base / "blind/mts", c);
    Grid dense(c.size());
    if (fs::exists(base / "dense/n192.csv"))
        dense = readGrid(base / "dense/n192.csv", c);
    auto f = output(argv[4]);
    auto in = input(argv[3]);
    std::string s;
    f << std::setprecision(14);
    bool ok = false;
    while (std::getline(in, s)) {
        if (s != "/* DATA */") {
            f << s << '\n';
            continue;
        }
        ok = true;
        f << "const scores={\n";
        for (auto crit : {STRAIGHT, MTS}) {
            auto t = input(base / "eval" / label(crit) / "summary.csv");
            std::string l;
            std::getline(t, l);
            while (std::getline(t, l)) {
                auto v = split(l, 19);
                ensure((v[0] + v[1])
                               .find_first_not_of(
                                   "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_") ==
                           std::string::npos,
                       "method");
                f << "'" << int(crit) << "_" << v[0] << "_" << v[1] << "':[" << integer(v[2]) << ','
                  << integer(v[5]) << ',' << integer(v[8]) << ',' << integer(v[10]) << ','
                  << integer(v[4]) << ',' << integer(v[6]) << "],\n";
            }
        }
        f << "};\nconst cases=[\n";
        for (size_t i = 0; i < c.size(); i++) {
            auto& g = c[i];
            ensure(g.id.find_first_not_of("ABCD-0123456789") == std::string::npos, "unsafe key");
            f << "['" << g.id << "'," << g.x << ',' << g.d << ',' << g.a << ',' << g.angle << ',' << g.hx
              << ',' << g.hy;
            for (auto crit : {STRAIGHT, MTS}) {
                auto& p = (crit == STRAIGHT ? v0 : v1)[i];
                bool hasAudit = available(dense[i]) == all;
                f << ",[" << p.lower << ',' << p.fine << ',' << p.proposed << ',' << p.decision << ','
                  << highest(bits(ref[i], crit)) << ','
                  << (hasAudit ? highest(bits(dense[i], crit)) : -1);
                for (int j = 1; j <= 4; j++) {
                    f << ",[";
                    for (double v : p.values[j - 1])
                        f << v << ',';
                    f << ratio(ref[i], j, crit);
                    if (hasAudit)
                        f << ',' << ratio(dense[i], j, crit);
                    f << ']';
                }
                f << ']';
            }
            f << "],\n";
        }
        f << "];\n";
        secondary(f, base / "extra");
    }
    ensure(ok, "missing data marker");
    f.close();
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
