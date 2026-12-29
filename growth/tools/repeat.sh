#!/usr/bin/env bash
# Run from the project directory. The primary frozen model is never refit here.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 BLIS_NUM_THREADS=1
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
out=$1
stage=$2
seed="${3:-732906}"
n="${4:-64}"
make -j2 build/design build/deploy build/score build/reference
case "$stage" in
  blind)
    if [[ -e "$out" ]]; then echo 'Choose a new directory' >&2; exit 1; fi
    mkdir -p "$out/model"
    cp report/model/policy.txt "$out/model/"
    ./build/design test "$n" "$seed" "$out/test.csv"
    python3 - "$out/test.csv" "$seed" <<'PY'
import sys,csv
from pathlib import Path
def pts(file):
    with open(file,encoding="utf8") as f:return {q["vertices_mm"] for q in csv.DictReader(f)}
a=pts(sys.argv[1])
for key in ['train','cal','test']:
    if pts("data/"+key+".csv")&a:raise ValueError("repeated geometry")
if Path("report/small/test.csv").exists() and sys.argv[2]!="732905":
    if pts("report/small/test.csv")&a:raise ValueError("repeated small case")
print("Verified distinct set of",len(a),"plates")
PY
    bash tools/blind.sh "$out/test.csv" "$out"
    (cd "$out" && sha256sum test.csv >> blind.sha256)
    python3 tools/verify.py "$out/test.csv" "$out" --blind
    ;;
  reference)
    cmp -s report/model/policy.txt "$out/model/policy.txt"
    bash tools/truth.sh "$out/test.csv" "$out"
    python3 tools/verify.py "$out/test.csv" "$out"
    # Supplemental, plate-clustered intervals for the equal-size replication.
    if [[ "$n" == 64 ]]; then
        python3 tools/analysis.py "$out" --paths-only
    fi
    ;;
  *) exit 2 ;;
esac

