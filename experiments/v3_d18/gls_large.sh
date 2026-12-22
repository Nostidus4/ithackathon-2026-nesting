#!/bin/bash
# GLS (blk batch) on large-only multisets. Temp instances d18lg_* are written to data/official_repo/train and removed afterwards.
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d18
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
BLK=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8/kas/target/release/blk
OUT=results/bench/v3_d18/gls_large
for s in 000583 000720 000888 000287 000408 000278 000445 000101; do
  $PY -c "import sys;sys.path.insert(0,'experiments/v3_d18');import common;common.write_large_instance('$s')"
  for k in 2 4; do
    caffeinate -i $BLK batch --sets d18lg_$s --k $k --seeds 0 --t 60 --workers 2 --jobs 1 --out $OUT
  done
done
rm -f /Users/mac/Documents/ITHackathon/data/official_repo/train/d18lg_*.json
echo DONE
