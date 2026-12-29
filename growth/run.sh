#!/usr/bin/env bash
# Usage: bash run.sh [demo|case file.csv|quick|refit|fresh [seed [per_family]]|full|viewer|fem|audit-report]
# Keep original data and report files read-only in spirit. Use a new run dir.
set -euo pipefail
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
mode=${1:-demo}
case "$mode" in
  demo|case|quick|refit|fresh|full|viewer|fem|audit-report) ;;
  *) echo 'Options: demo | case input.csv | quick | refit | fresh [seed [per_family]] | full | viewer | fem | audit-report' >&2; exit 2 ;;
esac
mkdir -p runs
out=$(mktemp -d "runs/$mode.XXXXXXXX")
echo "Output directory: $PWD/$out"
makebins() { make -j "${JOBS:-2}" "$@"; }
case "$mode" in
  demo|case)
    makebins build/check build/deploy build/reference build/score
    ./build/check
    mkdir -p "$out/model"
    cp report/model/policy.txt "$out/model/"
    cases=data/demo.csv
    if [[ "$mode" == case ]]; then
      if [[ $# -ne 2 ]]; then echo 'Use: bash run.sh case path/to/your.csv' >&2; exit 2; fi
      cases=$2
    fi
    cp -- "$cases" "$out/cases.csv"
    ./build/deploy agent "$out/cases.csv" "$out/blind/agent" "$out/model/policy.txt"
    (cd "$out" && sha256sum model/policy.txt cases.csv blind/agent/steps.csv > blind.sha256)
    ./build/reference reference "$out/cases.csv" "$out/truth/reference"
    (cd "$out" && sha256sum -c blind.sha256)
    ./build/score "$out/blind/agent/steps.csv" "$out/truth/reference/steps.csv" "$out/eval/agent"
    awk -F, 'BEGIN {print "id              step  heading_deg   length_mm   risk_um   fine"} NR>1{printf "%-15s %4d %12.4f %11.5f %9.4f %6d\n",$1,$2,$12,$13,1000*$20,$22}' "$out/blind/agent/steps.csv"
    cat "$out/eval/agent/paths.csv"
    if command -v python3 >/dev/null; then python3 tools/verify.py "$out/cases.csv" "$out"; fi
    ;;
  audit-report)
    python3 tests/check_release.py
    python3 tools/verify.py data/test.csv report
    python3 tools/check_reflection.py report/reflection
    python3 tools/time_study.py verify report/study report/time_transfer
    for label in small repeat; do
      (cd "report/$label" && sha256sum -c blind.sha256)
      cmp "report/$label/model/policy.txt" report/model/policy.txt
      python3 tools/verify.py "report/$label/test.csv" "report/$label"
    done
    for label in main repeat; do
      src=report
      if [[ "$label" == repeat ]]; then src=report/repeat; fi
      python3 tools/batches.py "$src/blind/agent/paths.csv" "$out/$label"
      cmp "$src/batch/histogram.csv" "$out/$label/histogram.csv"
    done
    ;;
  refit)
    makebins build/fit build/design
    mkdir -p "$out/model"
    ./build/design train 72 732901 "$out/train.csv"
    ./build/design cal 32 732902 "$out/cal.csv"
    ./build/design test 64 732903 "$out/test.csv"
    for part in train cal test; do
      if ! cmp -s "data/$part.csv" "$out/$part.csv"; then
        echo "Notice: $part generation differs at byte level. Refit uses archived design." >&2
      fi
    done
    ./build/fit data/train.csv report/train/states.csv data/cal.csv report/cal/states.csv "$out/model"
    if cmp -s report/model/policy.txt "$out/model/policy.txt"; then
      echo "Identical fitted model, including gate threshold."
    else
      echo "Model differs at byte level. Check numerical libraries, fit.csv and operating point."
      head -1 report/model/policy.txt
      head -1 "$out/model/policy.txt"
    fi
    ;;
  quick)
    makebins build/check build/score
    ./build/check
    (cd report && sha256sum -c blind.sha256)
    for method in agent medium extrapolate learned periodic matched; do
      ./build/score "report/blind/$method/steps.csv" report/truth/reference/steps.csv "$out/$method"
    done
    grep -E '^(group|ALL|ZA),' "$out/agent/summary.csv"
    python3 tools/verify.py data/test.csv report
    ;;
  fresh|full)
    makebins
    ./build/check
    mkdir -p "$out/model"
    if [[ "$mode" == full ]]; then
      ./build/static data/kinks.csv "$out/static.csv"
      ./build/design train 72 732901 "$out/train.csv"
      ./build/design cal 32 732902 "$out/cal.csv"
      ./build/labels "$out/train.csv" "$out/train"
      ./build/labels "$out/cal.csv" "$out/cal"
      ./build/fit "$out/train.csv" "$out/train/states.csv" "$out/cal.csv" "$out/cal/states.csv" "$out/model"
      ./build/deploy agent "$out/cal.csv" "$out/cal/policy" "$out/model/policy.txt"
      python3 tools/cal_check.py "$out" "$out/cal.csv" > "$out/cal/evaluated.csv"
      ./build/design test 64 732903 "$out/test.csv"
    else
      cp report/model/policy.txt "$out/model/"
      ./build/design test "${3:-1}" "${2:-732904}" "$out/test.csv"
    fi
    bash tools/blind.sh "$out/test.csv" "$out"
    python3 tools/verify.py "$out/test.csv" "$out" --blind
    bash tools/truth.sh "$out/test.csv" "$out"
    python3 tools/verify.py "$out/test.csv" "$out"
    if [[ "$mode" == full ]]; then
      ./build/audit "$out/test.csv" "$out/blind/agent/steps.csv" "$out/audit"
      bash tools/sensitivity.sh "$out/test.csv" "$out"
      python3 tools/analysis.py "$out"
    fi
    python3 tools/make_viewer.py "$out/test.csv" "$out" "$out/paths.html"
    ;;
  viewer)
    python3 tools/make_viewer.py data/test.csv report "$out/paths.html"
    python3 tests/check_viewer.py "$out/paths.html" ;;
  fem)
    python3 tools/fem_validation.py > "$out/fem.csv" ;;
esac
echo "Saved in $PWD/$out"

