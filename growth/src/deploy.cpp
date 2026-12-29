#include "roll.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    require(argc >= 4, "deploy mode cases.csv output_dir [policy.txt [matched_count]]");
    std::string mode = argv[1];
    auto c = readCases(argv[2]);
    if (mode == "medium" || mode == "extrapolate") {
        require(argc == 4, "no model needed");
        rollout(mode, c, nullptr, argv[3]);
    } else {
        require(mode == "agent" || mode == "learned" || mode == "periodic" || mode == "matched",
                "deployment mode only");
        require(argc == (mode == "matched" ? 6 : 5), "expected a model and optional count");
        const Policy model = Policy::load(argv[4]);
        rollout(mode, c, &model, argv[3], mode == "matched" ? integer(argv[5]) : 0);
    }
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
