#!/usr/bin/env bash
# Linux and WSL2. Only "full" downloads weights. All modes leave data/ unchanged.
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:-quick}"
case "$mode" in quick|physics|full) ;; *) echo 'choose quick, physics or full'; exit 1 ;; esac
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS="${THREADS:-4}"
make -j2 all
mkdir -p "results/$mode"
dst="results/$mode"
./check 2>&1 | tee "$dst/check.log"
geom=data
if [ "$mode" != "quick" ]; then
  geom="$dst"
  for pair in '32 12' '64 18' '96 24'; do
    read -r n m <<< "$pair"
    ./generate "$n" "$m" "$dst/n$n.csv" 2>&1 | tee "$dst/n$n.log"
  done
fi
cache=data
if [ "$mode" = "full" ]; then
  cache="$dst"
  bash tools/model.sh
  for i in 0 1; do
    OPENBLAS_NUM_THREADS="$OMP_NUM_THREADS" ./encode models/model.safetensors "$i" "$dst/p$i.tsv" 1440 96 2>&1 | tee "$dst/encode$i.log"
  done
fi
./train "$geom/n32.csv" "$geom/n96.csv" "$cache/p0.tsv" "$dst" "$cache/p1.tsv" 2>&1 | tee "$dst/train.log"
if [ "$mode" != "quick" ]; then
  ./verify "$geom/n32.csv" "$geom/n64.csv" "$geom/n96.csv" > "$dst/selective.csv" 2>"$dst/selective.log"
  cat "$dst/selective.csv"
fi
./diagnose "$dst/exact.adapter" "$cache/p0.tsv" "$cache/p1.tsv" > "$dst/diagnosis.csv"
awk -F, 'NR==1 || $2=="both"' "$dst/summary.csv"
echo "Results: $dst/summary.csv"
./predict "$dst/exact.adapter" "$cache/p0.tsv" 44 66 16
# Optional exploratory checks can also be run separately, see extras.sh.
