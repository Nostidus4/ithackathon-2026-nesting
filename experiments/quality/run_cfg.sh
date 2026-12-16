#!/bin/bash
# usage: run_cfg.sh NAME TIME SEED [extra kas args]   -> results/bench/quality/NAME/{set.json,set.log,summary.jsonl}
# mini_30, one instance at a time, 8 threads, frozen binary results/bench/quality/bin/kas. Resumable (skips finished sets).
R=/Users/mac/Documents/ITHackathon; NAME=$1; TIME=$2; SEED=$3; shift 3
OUT=$R/results/bench/quality/$NAME; DIR=$R/data/official_repo/train; BIN=$R/results/bench/quality/bin/kas
mkdir -p $OUT
SETS="set_000033 set_000037 set_000041 set_000048 set_000070 set_000096 set_000101 set_000136 set_000249 set_000264 set_000270 set_000278 set_000293 set_000400 set_000412 set_000459 set_000486 set_000537 set_000572 set_000590 set_000688 set_000693 set_000787 set_000824 set_000837 set_000853 set_000863 set_000903 set_000925 set_000979"
for s in $SETS; do
  grep -q "\"set\":\"$s\"" $OUT/summary.jsonl 2>/dev/null && continue
  up=$(uptime | sed 's/.*load averages*: //')
  t0=$(python3 -c "import time;print(time.time())")
  $BIN --input $DIR/$s.json --output $OUT/$s.json --time $TIME --seed $SEED "$@" 2> $OUT/$s.log
  rc=$?
  t1=$(python3 -c "import time;print(time.time())")
  v=$($BIN validate --instance $DIR/$s.json --output $OUT/$s.json --json)
  echo "{\"set\":\"$s\",\"rc\":$rc,\"wall\":$(python3 -c "print(round($t1-$t0,2))"),\"load\":\"$up\",\"rust_validate\":$v}" >> $OUT/summary.jsonl
done
grep -q ALLDONE $OUT/summary.jsonl || echo ALLDONE >> $OUT/summary.jsonl
