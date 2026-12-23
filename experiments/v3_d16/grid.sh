#!/bin/bash
# full grid; k2 s0 on the first 4 sets reused from screen/
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16
while pgrep -f screen2.sh >/dev/null; do sleep 10; done
B=kas/target/release/blk; O=results/bench/v3_d16/grid
ALL=set_000583,set_000720,set_000888,set_000287,set_000408,set_000278,set_000445,set_000101
REST=set_000408,set_000278,set_000445,set_000101
mkdir -p $O
for A in "$@"; do
  if [ $A = default ]; then X=""; else X="--rot-map results/bench/v3_d16/maps/$A.json"; fi
  caffeinate -i $B batch --sets $REST --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --out $O/$A/k2a $X > $O/$A.k2a.log 2>&1
  caffeinate -i $B batch --sets $ALL --k 2 --seeds 1 --t 60 --workers 2 --jobs 1 --out $O/$A/k2b $X > $O/$A.k2b.log 2>&1
  caffeinate -i $B batch --sets $ALL --k 3 --seeds 0,1 --t 120 --workers 2 --jobs 1 --out $O/$A/k3 $X > $O/$A.k3.log 2>&1
done
