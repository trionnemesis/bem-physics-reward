CXX ?= g++
CXXFLAGS ?= -O3 -std=c++17 -Wall -Wextra -Wpedantic
BLAS ?= -lopenblas
PROGRAMS := diagnose verify solve generate train check predict encode tokens kink transfer
.PHONY: all test
all: $(PROGRAMS)
test: check
	OPENBLAS_NUM_THREADS=1 ./check
verify generate encode predict: EXTRA_FLAGS = -fopenmp
%: src/%.cpp src/bem.hpp
	$(CXX) $(CXXFLAGS) $(EXTRA_FLAGS) $< -o $@ $(BLAS)
generate: src/design.hpp
encode predict: src/design.hpp src/qwen.hpp src/prompts.hpp
tokens: src/design.hpp src/prompts.hpp
diagnose train verify predict check kink transfer: src/design.hpp src/policy.hpp
predict check kink: src/kink.hpp

explore: src/design.hpp src/policy.hpp
