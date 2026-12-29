#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
make -j2 build/design build/deploy build/score build/reference build/reflect
out=$1
stage=$2
case "$stage" in
    blind)
        if [[ -e "$out" ]]; then echo "Choose a new output directory" >&2; exit 1; fi
        mkdir -p "$out/normalized"
        ./build/design test 16 928113 "$out/drawn.csv"
        ./build/reflect cases "$out/drawn.csv" "$out/upper.csv"
        ./build/reflect cases "$out/upper.csv" "$out/lower.csv"
        ./build/deploy agent "$out/upper.csv" "$out/direct" report/model/policy.txt
        ./build/deploy agent "$out/lower.csv" "$out/lower" report/model/policy.txt
        ./build/reflect steps "$out/lower/steps.csv" "$out/normalized/steps.csv"
        cp "$out/lower/paths.csv" "$out/lower/timing.csv" "$out/normalized/"
        (cd "$out"; sha256sum *.csv direct/steps.csv lower/steps.csv normalized/steps.csv > sealed.sha256)
        ;;
    reference)
        (cd "$out";sha256sum -c sealed.sha256)
        ./build/reference reference "$out/upper.csv" "$out/reference"
        for m in direct normalized;do
            ./build/score "$out/$m/steps.csv" "$out/reference/steps.csv" "$out/eval_$m"
            grep '^ALL,' "$out/eval_$m/summary.csv"
        done
        python3 tools/check_reflection.py "$out"
        ;;
    *) exit 1 ;;
esac

