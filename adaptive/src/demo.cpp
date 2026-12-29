#include "agent.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    ensure(argc == 8 || argc == 9,
           "demo model x_mm d_mm half_length_mm angle_deg hx_mm hy_mm [--verify]");
    bool verify = argc == 9;
    if (verify)
        ensure(std::string(argv[8]) == "--verify", "only --verify is accepted");
    auto a = Agent::read(argv[1]);
    Case c{
        "interactive",  'X',           0, value(argv[2]), value(argv[3]), value(argv[4]), value(argv[5]),
        value(argv[6]), value(argv[7])};
    c.check();
    ensure(c.x >= 30 && c.x <= 68 && c.d >= 42 && c.d <= 132 && c.a >= 6 && c.a <= 23 &&
               std::abs(c.angle) <= 20 && std::abs(c.hx) <= 12 && c.hy >= 90 && c.hy <= 105,
           "示範範圍 x 30–68，d 42–132，a 6–23，角度 ±20°，孔心 x ±12、y 90–105 mm");
    Grid coarse, low, precise;
    Timer timer;
    auto s32 = solveJobs({c}, {all}, 32, coarse);
    unsigned lowMask = a.requestLow(coarse[0]);
    auto s24 = solveJobs({c}, {lowMask}, 24, low);
    auto d = decide(c, a, coarse[0], low[0]);
    auto s96 = solveJobs({c}, {d.fine}, 96, precise);
    unsigned selection = finish(a.criterion, d, precise[0]);
    std::cout << "起裂準則　" << (a.criterion == STRAIGHT ? "直進" : "最大環向應力") << "\n"
              << "裂縫中心 (" << c.x << ", " << -c.d << ") mm，半長 " << c.a << " mm，角度 " << c.angle
              << "°，孔中心 (" << c.hx << ", " << c.hy << ") mm\n"
              << std::fixed << std::setprecision(9);
    for (int j = 1; j <= 4; j++) {
        auto& e = d.estimate[j];
        std::cout << "\n減重 " << 5 * j << "%   粗算 " << ratio(coarse[0], j, a.criterion) * 100 << "%";
        if (has(lowMask, j))
            std::cout << "   外推與學習修正 " << e.center * 100 << "%";
        std::cout << "\n  判讀區間 [" << 100 * (e.center - e.width) << "%, "
                  << 100 * (e.center + e.width) << "%]   ";
        if (has(d.fine, j))
            std::cout << "跨過 95%，呼叫 N96，得到 " << 100 * ratio(precise[0], j, a.criterion) << "%";
        else
            std::cout << "未跨過 95%，略過 N96";
        std::cout << "   " << (has(selection, j) ? "通過" : "未通過") << "\n";
    }
    std::cout << "\n最大可行減重 " << 5 * highest(selection) << "%，N32 / N24 / N96 各 " << s32.calls
              << " / " << s24.calls << " / " << s96.calls << " 次，歷時 " << timer.wall() << " 秒。\n";
    if (verify) {
        Grid full;
        solveJobs({c}, {all}, 96, full);
        unsigned truth = bits(full[0], a.criterion);
        std::cout << "另做五次 N96 驗算，參考最大減重 " << 5 * highest(truth) << "%，選擇"
                  << (highest(truth) == highest(selection) ? "一致" : "不一致") << "。\n";
    }
    std::cout << "判讀區間為經驗值。新輸入可能超出研究分布，結果只適用於指定裂縫的起裂評估。\n";
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
