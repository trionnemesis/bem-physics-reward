#include "agent.hpp"
using namespace lab;
// This binary has no reader for the fine answer table on its execution path.
// Each requested precision solve is actually executed in solveJobs.
int main(int argc, char** argv) try {
    ensure(argc == 4 || argc == 10, "deploy trained.model cases.csv output_dir | deploy trained.model "
                                    "--one output_dir x d a angle hx hy");
    auto agent = Agent::read(argv[1]);
    Cases cases;
    if (argc == 4)
        cases = readCases(argv[2]);
    else {
        ensure(std::string(argv[2]) == "--one", "expected --one");
        cases.push_back({"single", 'X', 0, value(argv[4]), value(argv[5]), value(argv[6]),
                         value(argv[7]), value(argv[8]), value(argv[9])});
        cases[0].check();
    }
    runAgent(cases, agent, argv[3], argc == 4);
    if (argc != 4) {
        auto d = input(fs::path(argv[3]) / "decisions.csv");
        std::cout << d.rdbuf();
        auto b = input(fs::path(argv[3]) / "bands.csv");
        std::cout << b.rdbuf();
        std::cout << "Check validity of geometry and model scope. Crack initiation only.\n";
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
