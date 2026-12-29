#!/usr/bin/env bash
# Optional. The main script never needs the third template.
set -euo pipefail
cd "$(dirname "$0")"
mode="${1:-quick}"
case "$mode" in quick|physics|full) ;; *) echo 'choose quick, physics or full'; exit 1 ;; esac
dst="results/$mode"
if [ ! -s "$dst/exact.adapter" ] || [ ! -s "$dst/predictions.csv" ]; then
  bash run.sh "$mode"
fi
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS="${THREADS:-4}"
make -j2 transfer kink
geom=data
cache=data
if [ "$mode" != "quick" ]; then geom="$dst"; fi
./kink "$geom/n96.csv" "$dst/predictions.csv" "$dst/kink.csv" "$dst/sensitivity.csv" 2>&1 | tee "$dst/kink.log"
if [ "$mode" = "full" ]; then
  cache="$dst"
  bash tools/model.sh
  OPENBLAS_NUM_THREADS="$OMP_NUM_THREADS" ./encode models/model.safetensors 2 "$dst/p2.tsv" 1440 96 2>&1 | tee "$dst/encode2.log"
fi
./transfer "$dst/exact.adapter" "$cache/p0.tsv" "$cache/p1.tsv" "$cache/p2.tsv" "$geom/n96.csv" "$dst" 2>&1 | tee "$dst/transfer.log"
cat "$dst/transfer.csv"
