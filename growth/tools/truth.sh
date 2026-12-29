#!/usr/bin/env bash
# All deployment CSVs must still match their earlier checksums.
set -euo pipefail
cases=$1
out=$2
(cd "$out" && sha256sum -c blind.sha256)
./build/reference reference "$cases" "$out/truth/reference"
for mode in agent medium extrapolate learned periodic matched; do
  ./build/score "$out/blind/$mode/steps.csv" "$out/truth/reference/steps.csv" "$out/eval/$mode"
done
grep -E '^(group|ALL|ZA),' "$out/eval/agent/summary.csv"

