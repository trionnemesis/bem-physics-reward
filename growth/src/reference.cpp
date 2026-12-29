#include "roll.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    require(argc == 4, "reference reference|dense|half cases.csv output_dir");
    std::string mode = argv[1];
    auto c = readCases(argv[2]);
    require(mode == "reference" || mode == "dense" || mode == "half", "reference mode only");
    rollout(mode, c, nullptr, argv[3]);
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
