#!/bin/bash
# Paired 300 s comparison: default schedule vs --schedule target300, seed 0, sequential. Usage: run.sh OUTDIR set_... 
# Each set: base then flag back to back (paired under the same load). Writes OUTDIR/<set>_{base,flag}.{json,log,val}.
KAS=${KAS:-kas/target/release/kas}
D=/Users/mac/Documents/ITHackathon/data/official_repo/train
OUT=$1; shift
mkdir -p "$OUT"
for s in "$@"; do
  for v in base flag; do
    extra=""; [ $v = flag ] && extra="--schedule target300"
    load=$(uptime | sed 's/.*load averages*: //')
    t0=$(date +%s)
    $KAS --input $D/$s.json --output $OUT/${s}_$v.json --time 300 --seed 0 $extra 2> $OUT/${s}_$v.log
    t1=$(date +%s)
    $KAS validate --instance $D/$s.json --output $OUT/${s}_$v.json --json > $OUT/${s}_$v.val
    echo "$s $v load=\"$load\" wall=$((t1-t0))" >> $OUT/runs.txt
  done
done
