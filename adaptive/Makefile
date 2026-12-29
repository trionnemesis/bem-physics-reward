CXX ?= g++
CXXFLAGS ?= -std=c++17 -O3 -Wall -Wextra -Wpedantic
# Prefer an optimized LP64 OpenBLAS. On minimal Debian systems with only
# runtime libraries installed, use the system LAPACK and BLAS sonames.
ifndef BLAS
ifneq ($(shell $(CXX) -print-file-name=libopenblas.so),libopenblas.so)
BLAS := -lopenblas
else ifneq ($(shell $(CXX) -print-file-name=libopenblas.so.0),libopenblas.so.0)
BLAS := -l:libopenblas.so.0
else ifneq ($(shell $(CXX) -print-file-name=liblapack.so.3),liblapack.so.3)
BLAS := -l:liblapack.so.3 -l:libblas.so.3
else
BLAS := -llapack -lblas
endif
endif
HEADERS := $(wildcard src/*.hpp)
BINS := design check train deploy reference score audit demo recreate explorer benchmark transfer reference192
.PHONY: all test
all: $(addprefix build/,$(BINS))
build/%: src/%.cpp $(HEADERS) Makefile
	mkdir -p build
	$(CXX) $(CXXFLAGS) -fopenmp $< -o $@ $(BLAS)
test: build/check
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 ./build/check data

