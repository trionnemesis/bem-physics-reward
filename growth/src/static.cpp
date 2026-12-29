#include "base.hpp"
using namespace lab;
int main(int argc, char** argv) try {
    require(argc == 3, "static data/kinks.csv output.csv");
    auto f = input(argv[1]);
    std::string line;
    std::getline(f, line);
    auto o = output(argv[2]);
    o << "id,N,m,cells,FI,FII,ext_FI,ext_FII,aux,min_U\n";
    while (std::getline(f, line)) {
        auto w = split(line);
        require(w.size() == 6, "bad static row");
        Spec q;
        q.id = w[0];
        q.hx = number(w[1]);
        q.hy = number(w[2]);
        q.r = number(w[3]);
        double tau = number(w[4]);
        q.initial = parsePath(w[5]);
        V prev{0., 0.};
        for (Mesh z : {coarse.a, coarse.b, Mesh{24, 5}, high.a, high.b, higher.b}) {
            auto r = bem::PolyBoundary(q.plate(), z).calc(q.initial, tau);
            auto F = kvec(r);
            o << q.id << ',' << z.N << ',' << z.m << ',' << r.cells << ',' << F.x << ',' << F.y << ',';
            if (z.m == 3 || z.m == 5)
                o << ',';
            else {
                auto e = F * 2 - prev;
                o << e.x << ',' << e.y;
            }
            o << ',' << r.balance << ',' << r.min_jump << '\n';
            prev = F;
        }
        o.flush();
    }
    return 0;
} catch (std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
