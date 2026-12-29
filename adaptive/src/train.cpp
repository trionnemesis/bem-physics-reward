#include "pilot.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    ensure(argc == 3, "train pilot_directory model_directory");
    fs::path dst = argv[2];
    fs::create_directories(dst);
    auto log = timings(dst / "time.csv");
    Timer time;
    Pilot p(argv[1]);
    auto f = output(dst / "calibration.csv");
    f << "criterion,alpha,screen,old_minimal_halfband,max_validation_residual,richardson_halfband,q5,"
         "q10,q15,q20,nodes,validation_mae_n32,validation_mae_projected,validation_mae_forest\n";
    for (auto c : {STRAIGHT, MTS}) {
        Agent a = p.fit(c, f);
        auto path = dst / (std::string(label(c)) + ".model");
        a.save(path);
        Agent restored = Agent::read(path);
        for (size_t i = 0; i < p.cases.size(); i += 7)
            for (int j = 1; j <= 4; j++) {
                auto z = a.estimate(p.cases[i], j, p.g24[i], p.g32[i]);
                auto w = restored.estimate(p.cases[i], j, p.g24[i], p.g32[i]);
                ensure(z.center == w.center && z.width == w.width, "model round trip");
            }
        std::cout << label(c) << " model fitted on 840, calibrated on 120, alpha=" << a.alpha
                  << " screen=" << a.screen << '\n';
    }
    f.close();
    total(log, time, "training_and_io");
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
