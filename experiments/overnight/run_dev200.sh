#!/bin/bash
# Paired dev-200 run: for each dev set, run kas default then kas base (--no-k34 --no-tail), 100 s each, one at a time.
# usage: run_dev200.sh OUTDIR [seed]   (Opus, 2026-12-14). Partial results are paired, so stopping early is fine.
R=/Users/mac/Documents/ITHackathon
BIN=${BIN:-$R/results/bench/dev200/bin_m9_81c0773/kas}
OUT=$1; SEED=${2:-0}
mkdir -p $OUT/new $OUT/base
for s in $(python3 -c "import json;print(' '.join(json.load(open('$R/results/dataset_analysis/split.json'))['dev']))"); do
  for cfg in new base; do
    [ -f $OUT/$cfg/$s.json ] && continue
    while pgrep -x kas >/dev/null; do sleep 30; done
    extra=""; [ $cfg = base ] && extra="--no-k34 --no-tail"
    up=$(uptime | sed 's/.*load averages*: //')
    t0=$(python3 -c "import time;print(time.time())")
    $BIN --input $R/data/official_repo/train/$s.json --output $OUT/$cfg/$s.json --time 100 --seed $SEED $extra 2> $OUT/$cfg/$s.log
    rc=$?
    t1=$(python3 -c "import time;print(time.time())")
    v=$($BIN validate --instance $R/data/official_repo/train/$s.json --output $OUT/$cfg/$s.json --json)
    echo "{\"set\":\"$s\",\"cfg\":\"$cfg\",\"rc\":$rc,\"wall\":$(python3 -c "print(round($t1-$t0,2))"),\"load\":\"$up\",\"rust_validate\":$v}" >> $OUT/summary.jsonl
  done
done
echo ALLDONE >> $OUT/summary.jsonl
