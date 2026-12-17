#!/bin/bash
# eval-200 (held-out): kas default, --time 100, seed 0, one instance at a time. usage: run_eval200.sh OUTDIR BIN
R=/Users/mac/Documents/ITHackathon
OUT=$1; BIN=$2; SEED=${SEED:-0}   # SEED env (default 0 = original behaviour)
mkdir -p $OUT
for s in $(python3 -c "import json;print(' '.join(json.load(open('$R/results/dataset_analysis/fresh150.json'))['sets']))"); do
  [ -f $OUT/$s.json ] && continue
  while pgrep -x kas >/dev/null || pgrep -x sparrow >/dev/null; do sleep 30; done
  while pmset -g batt | grep -q "Battery Power"; do sleep 30; done   # wait for AC power: battery mode throttles CPU and biases results
  up=$(uptime | sed 's/.*load averages*: //')
  t0=$(python3 -c "import time;print(time.time())")
  $BIN --input $R/data/official_repo/train/$s.json --output $OUT/$s.json --time 100 --seed $SEED 2> $OUT/$s.log
  rc=$?
  t1=$(python3 -c "import time;print(time.time())")
  v=$($BIN validate --instance $R/data/official_repo/train/$s.json --output $OUT/$s.json --json)
  echo "{\"set\":\"$s\",\"rc\":$rc,\"wall\":$(python3 -c "print(round($t1-$t0,2))"),\"load\":\"$up\",\"rust_validate\":$v}" >> $OUT/summary.jsonl
done
echo ALLDONE >> $OUT/summary.jsonl
