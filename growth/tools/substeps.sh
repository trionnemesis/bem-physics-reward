#!/usr/bin/env bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
study=$1
out=$2
stage=$3
make -j2 substeps
case "$stage" in
  blind)
    if [[ -e "$out" ]]; then echo 'Choose a new output directory' >&2; exit 1; fi
    python3 tools/time_study.py prepare "$study" "$out"
    for k in 2 4; do
        target="$out/$k"
        for m in agent learned; do
          "build/sub$k/deploy" "$m" "$target/cases.csv" "$target/$m" report/model/policy.txt
        done
        "build/sub$k/deploy" extrapolate "$target/cases.csv" "$target/extrapolate"
    done
    (cd "$out" && sha256sum */cases.csv */*/steps.csv > sealed.sha256)
    python3 tools/time_study.py blind "$study" "$out"
    ;;
  reference)
    (cd "$out" && sha256sum -c sealed.sha256)
    ./build/sub4/reference reference "$out/4/cases.csv" "$out/4/reference"
    for k in 2 4; do
        target="$out/$k"
        ref="$target/reference"
        if [[ "$k" == 2 ]]; then ref="$study/half"; fi
        for m in agent learned extrapolate; do
            "build/sub$k/score" "$target/$m/steps.csv" "$ref/steps.csv" "$target/eval_$m"
            grep '^ALL,' "$target/eval_$m/summary.csv"
        done
    done
    ./build/sub2/score "$out/4/reference/steps.csv" "$study/half/steps.csv" "$out/4/eval_previous"
    python3 tools/time_study.py verify "$study" "$out"
    ;;
  *) exit 2 ;;
esac

