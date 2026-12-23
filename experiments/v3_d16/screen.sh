#!/bin/bash
# screen: 4 weak/large-kit sets, k=2, T=60, seed 0
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16
B=kas/target/release/blk; O=results/bench/v3_d16/screen
SETS=set_000583,set_000720,set_000888,set_000287
for A in default S1 S2 S3 S4 S4m S5; do
  if [ $A = default ]; then X=""; else X="--rot-map results/bench/v3_d16/maps/$A.json"; fi
  caffeinate -i $B batch --sets $SETS --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --out $O/$A $X > $O/$A.log 2>&1
done
