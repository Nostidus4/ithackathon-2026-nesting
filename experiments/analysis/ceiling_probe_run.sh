#!/bin/bash
# Ceiling probe: 3 jobs x 2 workers = 6 threads for every arm. Priority order per coordinator.
S=/private/tmp/claude-501/s/844000506143/scratchpad/S2
O=/Users/mac/Documents/ITHackathon/results/bench/ceiling_probe
ALL=set_000097,set_000091,set_000103,set_000064
LOW=set_000103,set_000064
run() { # tag bin t seeds sets
  top -l 1 | grep "CPU usage" >> $O/idle.log; echo "$1 $(date +%T)" >> $O/idle.log
  $2 batch --sets $5 --k 2 --seeds $4 --t $3 --workers 2 --jobs 3 --out $O/$1 > $O/$1.log 2>&1
}
mkdir -p $O
run seeds_t120 $S/bin/blk_gap1 120 0,1,2,3,4,5,6,7 $LOW
run budget_t30 $S/bin/blk_gap1 30 0 $ALL
run budget_t120 $S/bin/blk_gap1 120 0 set_000097,set_000091
run budget_t600 $S/bin/blk_gap1 600 0 $ALL
run gap001_t120 $S/bin/blk_gap001 120 0,1 $ALL
run budget_t300 $S/bin/blk_gap1 300 0 $ALL
run seeds_t120_hi $S/bin/blk_gap1 120 1,2,3,4 set_000097,set_000091
echo done > $O/DONE
