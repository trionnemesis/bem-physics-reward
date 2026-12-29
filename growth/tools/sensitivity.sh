#!/usr/bin/env bash
set -euo pipefail
cases=$1
out=$2
mkdir -p "$out/study"
# Four plates per family, all three loading histories. Use input order only.
awk -F, 'NR==1 || ++n[substr($1,1,1)]<=12' "$cases" > "$out/study/cases.csv"
for mode in dense half; do
  ./build/reference "$mode" "$out/study/cases.csv" "$out/study/$mode"
  ./build/score "$out/study/$mode/steps.csv" "$out/truth/reference/steps.csv" "$out/study/eval_$mode"
done
for mode in agent reference; do
  source="$out/blind/agent/steps.csv"
  if [[ "$mode" == reference ]]; then source="$out/truth/reference/steps.csv"; fi
  awk -F, 'NR==FNR {wanted[$1]=1;next} $1 in wanted' "$out/study/cases.csv" "$source" > "$out/study/$mode.csv"
done
./build/score "$out/study/agent.csv" "$out/study/reference.csv" "$out/study/eval_agent"
./build/score "$out/study/agent.csv" "$out/study/dense/steps.csv" "$out/study/eval_agent_vs_dense"

