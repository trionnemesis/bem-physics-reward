#include "design.hpp"
int main(int argc, char** argv) try {
    Timer tm;
    if (argc != 4)
        throw std::runtime_error("generate N modes output.csv");
    int N = std::stoi(argv[1]), m = std::stoi(argv[2]);
    const auto all = grid();
    std::vector<std::array<bem::Solution, actions>> results(all.size());
    for (int j = 0; j < actions; j++) {
        bem::Geometry g{.1, {.3, -.42}, radius(j), {0., 1.}};
        bem::Boundary outer(g, N);
#pragma omp parallel for schedule(static)
        for (int i = 0; i < int(all.size()); i++) {
            const auto c = all[i];
            results[i][j] = outer.slit(c.a / 100., {c.x / 100., -c.d / 100.}, m);
        }
    }
    auto f = output(argv[3]);
    f << "id,split,x_mm,d_mm,a_mm,action,mass_pct,r_mm,RI,RII,LI,LII,driving,retention,reward,open_lb,"
         "balance\n";
    for (size_t i = 0; i < all.size(); i++)
        for (int j = 0; j < actions; j++) {
            auto c = all[i];
            auto z = results[i][j];
            auto& t = z.tension;
            if (!(z.opening_lb > 0. && z.equilibrium < .002))
                throw std::runtime_error("opening/balance test failed " + c.id());
            double s = results[i][0].tension.peak() / t.peak();
            f << c.id() << "," << c.split() << "," << c.x << "," << c.d << "," << c.a << "," << j << ","
              << 5 * j << "," << 100 * radius(j);
            for (double v : t.k)
                f << "," << v;
            f << "," << t.peak() << "," << s << "," << reward(j, s) << "," << z.opening_lb << ","
              << z.equilibrium << "\n";
        }
    f.close();
    tm.print("bem_" + std::to_string(N) + "_" + std::to_string(m));
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
