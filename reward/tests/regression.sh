#!/usr/bin/env bash
# Strict same-platform regression. Other BLAS implementations can differ numerically.
set -euo pipefail
cd "$(dirname "$0")/.."
mode="${1:-quick}"
case "$mode" in quick|physics|full) ;; *) echo 'choose quick, physics or full'; exit 1 ;; esac
bash run.sh "$mode"
bash extras.sh "$mode"
dst="results/$mode"
for name in history summary predictions sensitivity transfer transfer_choices diagnosis kink shift; do
  cmp "report/$name.csv" "$dst/$name.csv"
done
if [ "$mode" != "quick" ]; then
  cmp report/selective.csv "$dst/selective.csv"
  for n in 32 64 96; do cmp "data/n$n.csv" "$dst/n$n.csv"; done
fi
make explore
cache=data
if [ "$mode" = "full" ]; then cache="$dst"; fi
./explore "$dst" "$cache" view/template.html "$dst/lab.html"
cmp view/BEM_Lab.html "$dst/lab.html"
echo 'All comparison tables and chart data matched the reference.'
