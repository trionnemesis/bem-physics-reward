#include "qwen.hpp"
int main(int argc, char** argv) try {
    if (argc < 4 || argc > 6)
        throw std::runtime_error(
            "encode model.safetensors prompt_number output.tsv [count] [batch_size]");
    Timer tm;
    int alt = std::stoi(argv[2]);
    auto cases = grid();
    int n = argc > 4 ? std::stoi(argv[4]) : int(cases.size()),
        batch = argc > 5 ? std::stoi(argv[5]) : 96;
    if (n < 1 || n > int(cases.size()) || batch < 1 || batch > 512)
        throw std::runtime_error("bad count or batch");
    qwen::Model net(argv[1]);
    auto f = output(argv[3]);
    f << std::setprecision(9);
    for (int i = 0; i < n; i += batch) {
        int end = std::min(i + batch, n);
        auto rows = net.encode({cases.begin() + i, cases.begin() + end}, alt);
        for (int j = i; j < end; j++) {
            f << cases[j].id();
            for (float v : rows[j - i]) {
                if (!std::isfinite(v))
                    throw std::runtime_error("nonfinite feature");
                f << '\t' << v;
            }
            f << "\n";
        }
        f.flush();
        std::cerr << end << "/" << n << "\n";
    }
    f.close();
    tm.print("qwen_prompt" + std::to_string(alt));
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << "\n";
    return 1;
}
