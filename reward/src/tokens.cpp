#include "prompts.hpp"
int main() {
    for (int alt : {0, 1, 2})
        for (auto c : grid()) {
            std::cout << alt << " " << c.id();
            for (int i : prompt::tokens(c, alt))
                std::cout << " " << i;
            std::cout << "\n";
        }
}
