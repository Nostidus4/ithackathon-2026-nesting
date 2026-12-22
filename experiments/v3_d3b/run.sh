#!/bin/bash
# D3b: width/kit vs k. Sequential, 2 workers (2 threads). Order: seed 0 for all sets, then seed 1.
BLK=${BLK:-/private/tmp/claude-501/s/553273331523/scratchpad/blk}
OUT=${OUT:-/Users/mac/Documents/ITHackathon/results/bench/v3_d3b/raw}
SETS="set_000196 set_000801 set_000295 set_000400 set_000101 set_000159 set_000026 set_000128"
for sd in 0 1; do for s in $SETS; do
  $BLK batch --sets $s --k 8 --seeds $sd --t 240 --workers 2 --out $OUT >/dev/null     # eq-wall + eq-compute(k=8)
  $BLK batch --sets $s --k 12,4,2 --seeds $sd --t 240 --workers 2 --out $OUT >/dev/null # eq-wall
  $BLK batch --sets $s --k 2 --seeds $sd --t 60 --workers 2 --out $OUT >/dev/null       # eq-compute 30s*k
  $BLK batch --sets $s --k 4 --seeds $sd --t 120 --workers 2 --out $OUT >/dev/null
  $BLK batch --sets $s --k 12 --seeds $sd --t 360 --workers 2 --out $OUT >/dev/null
done; done
