#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16
while pgrep -f "grid.sh" >/dev/null; do sleep 15; done
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
ALL=set_000583,set_000720,set_000888,set_000287,set_000408,set_000278,set_000445,set_000101
$PY experiments/v3_d16/twostage.py S3 42 18 0,1 $ALL
B=kas/target/release/blk; O=results/bench/v3_d16/grid
REST=set_000408,set_000278,set_000445,set_000101
A=S3_t3
X="--rot-map results/bench/v3_d16/maps/$A.json"
caffeinate -i $B batch --sets set_000583,set_000720,set_000888,set_000287 --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --out $O/$A/k2s --seeds 0 $X > $O/$A.k2s.log 2>&1
caffeinate -i $B batch --sets $REST --k 2 --seeds 0 --t 60 --workers 2 --jobs 1 --out $O/$A/k2a $X > $O/$A.k2a.log 2>&1
caffeinate -i $B batch --sets $ALL --k 2 --seeds 1 --t 60 --workers 2 --jobs 1 --out $O/$A/k2b $X > $O/$A.k2b.log 2>&1
