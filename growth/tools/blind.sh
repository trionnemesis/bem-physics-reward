#!/usr/bin/env bash
# Run only the prediction-side policies. This stage never reads a reference file.
set -euo pipefail
cases=$1
out=$2
model=$out/model/policy.txt
mkdir -p "$out/blind"
if [[ -e "$out/truth" ]]; then
  echo "Use a new run directory without a truth folder" >&2
  exit 1
fi
./build/deploy agent "$cases" "$out/blind/agent" "$model"
h=$(awk -F, 'NR==2 {print $11}' "$out/blind/agent/timing.csv")
for mode in medium extrapolate; do
  ./build/deploy "$mode" "$cases" "$out/blind/$mode"
done
for mode in learned periodic; do
  ./build/deploy "$mode" "$cases" "$out/blind/$mode" "$model"
done
./build/deploy matched "$cases" "$out/blind/matched" "$model" "$h"
(cd "$out" && sha256sum model/policy.txt blind/*/steps.csv > blind.sha256)

