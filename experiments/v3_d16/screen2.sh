#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16
while pgrep -f screen.sh >/dev/null; do sleep 10; done
B=kas/target/release/blk; O=results/bench/v3_d16/screen
SETS=set_000583,set_000720,set_000888,set_000287
for A in S6 S7; do
  caffeinate -i $B batch --sets $SETS --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --out $O/$A --rot-map results/bench/v3_d16/maps/$A.json > $O/$A.log 2>&1
done
