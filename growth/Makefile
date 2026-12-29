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
BINS := check design labels static fit deploy reference score audit reflect
.PHONY: all test
all: $(addprefix build/,$(BINS))
build/%: src/%.cpp $(HEADERS) Makefile
	mkdir -p build
	$(CXX) $(CXXFLAGS) -fopenmp $< -o $@ $(BLAS)
test: build/check
	OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=4 ./build/check

# Optional transfer experiment, kept out of the ordinary build.
.PHONY: substeps
substeps: build/sub2/deploy build/sub2/score build/sub4/deploy build/sub4/reference build/sub4/score
build/sub2/%: src/%.cpp $(HEADERS) Makefile
	mkdir -p build/sub2
	$(CXX) $(CXXFLAGS) -DBEM_TIME_FACTOR=2 -fopenmp $< -o $@ $(BLAS)
build/sub4/%: src/%.cpp $(HEADERS) Makefile
	mkdir -p build/sub4
	$(CXX) $(CXXFLAGS) -DBEM_TIME_FACTOR=4 -fopenmp $< -o $@ $(BLAS)

