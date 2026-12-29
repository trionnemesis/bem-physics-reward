#!/usr/bin/env bash
# Rebuild and verify. All generated results go under runs/, never report/.
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-4}"
export OPENBLAS_NUM_THREADS=1
export MKL_NUM_THREADS=1
mode="${1:-quick}"
case "$mode" in
  demo)
    make build/demo
    if [ "$#" -le 1 ]; then
        set -- demo 52.5515 79.7945 17.6735 11.1085 0 100 --verify
    fi
    shift
    exec ./build/demo report/models/straight.model "$@"
    ;;
  quick|live|full|smoke|view|bench|secondary|fresh) ;;
  *) echo "bash run.sh [quick|demo|live|full|smoke|view|bench|secondary|fresh]" >&2; exit 2 ;;
esac
dst="runs/${mode}_$(date +%Y%m%d_%H%M%S)_$$"
mkdir -p "$dst"
echo "Result directory $dst"
if [ "$mode" = fresh ]; then
    seed="${2:-$(date +%s)}"
    cohort="${3:-B}"
    echo "新測試組 $cohort，亂數種子 $seed，直進準則"
    make -j"${BUILD_JOBS:-2}" build/design build/deploy build/reference build/score
    deck="$dst/cases.csv"
    model=report/models/straight.model
    ./build/design "$dst" "$seed" "$cohort"
    ./build/deploy "$model" "$deck" "$dst/blind"
    (cd "$dst" && sha256sum cases.csv blind/*.csv > committed.sha256)
    ./build/reference "$deck" "$dst/oracle"
    ./build/score "$deck" "$model" "$dst/blind" "$dst/oracle/n96.csv" "$dst/eval"
    (cd "$dst" && sha256sum -c committed.sha256)
    awk -F, '$1=="ABC" && $2=="agent" {
        printf "選孔一致 %d / %d，誤放 %d，少選 %d。N96 共 %d / %d 次，減少 %.2f%%。%s\n",$9,$3,$11,$12,$6,5*$3,$8,($19==1?"達標":"未達標")
    }' "$dst/eval/summary.csv"
    exit
fi
if [ "$mode" = view ]; then
    make build/explorer
    exec ./build/explorer data/holdout/cases.csv report view/template.html "$dst/BEM_Agent.html"
fi
if [ "$mode" = bench ]; then
    make build/benchmark
    exec ./build/benchmark data/holdout/cases.csv report/models/straight.model "$dst"
fi
if [ "$mode" = secondary ]; then
    make -j"${BUILD_JOBS:-2}" build/transfer build/reference192
    ./build/transfer design "$dst"
    cmp "$dst/cases.csv" report/extra/cases.csv
    ./build/transfer predict "$dst/cases.csv" report/models/straight.model "$dst/blind"
    (cd "$dst" && sha256sum cases.csv sampling.csv blind/*.csv > committed.sha256)
    ./build/reference192 "$dst/cases.csv" "$dst/oracle"
    ./build/transfer score "$dst/cases.csv" report/models/straight.model "$dst/blind" "$dst/oracle/n192.csv" "$dst/eval"
    cat "$dst/eval/summary.csv"
    diff -u <(cut -d, -f1-6,8-11,14 report/extra/eval/summary.csv) <(cut -d, -f1-6,8-11,14 "$dst/eval/summary.csv")
    exit
fi
make -j"${BUILD_JOBS:-2}" all
./build/check data | tee "$dst/check.log"
pilot=data
deck=data/holdout/cases.csv
if [ "$mode" = full ]; then
    ./build/recreate "$dst/pilot"
    pilot="$dst/pilot"
    ./build/design "$dst/holdout"
    deck="$dst/holdout/cases.csv"
elif [ "$mode" = smoke ]; then
    ./build/design "$dst/holdout" 6
    deck="$dst/holdout/cases.csv"
fi
./build/train "$pilot" "$dst/models"
if [ "$mode" = quick ]; then
    (cd report/blind && sha256sum -c committed.sha256)
    (cd report/extra && sha256sum -c committed.sha256)
    ./build/transfer score report/extra/cases.csv "$dst/models/straight.model" report/extra/blind report/extra/oracle/n192.csv "$dst/extra/eval"
    diff -u <(cut -d, -f1-6,8-11,14 report/extra/eval/summary.csv) <(cut -d, -f1-6,8-11,14 "$dst/extra/eval/summary.csv")
    blind=report/blind
    truth=report/oracle/n96.csv
else
    blind="$dst/blind"
    for tag in straight mts; do
        ./build/deploy "$dst/models/$tag.model" "$deck" "$blind/$tag"
    done
    (cd "$blind" && sha256sum straight/*.csv mts/*.csv > committed.sha256)
    sha256sum "$deck" "$dst"/models/*.model build/deploy > "$blind/inputs.sha256"
    # Only after sealing BOTH deployments may the evaluation request the reference.
    if [ "$mode" = live ]; then
        truth=report/oracle/n96.csv
    else
        ./build/reference "$deck" "$dst/oracle"
        truth="$dst/oracle/n96.csv"
    fi
fi
for tag in straight mts; do
    ./build/score "$deck" "$dst/models/$tag.model" "$blind/$tag" "$truth" "$dst/eval/$tag"
    if [ "$mode" != smoke ]; then
        cut -d, -f1-7,9,11-12,14-16,19 "$dst/eval/$tag/summary.csv" > "$dst/$tag.out"
        cut -d, -f1-7,9,11-12,14-16,19 "report/eval/$tag/summary.csv" > "$dst/$tag.expected"
        diff -u "$dst/$tag.expected" "$dst/$tag.out"
    fi
done
if [ "$mode" = full ] || [ "$mode" = smoke ]; then
    ./build/audit "$deck" "$truth" "$dst/dense"
    ./build/explorer "$deck" "$dst" view/template.html "$dst/BEM_Agent.html"
fi
echo "Done. See $dst"
