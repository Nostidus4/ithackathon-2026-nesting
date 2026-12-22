#!/bin/bash
export VECLIB_MAXIMUM_THREADS=1 OMP_NUM_THREADS=1
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d2/experiments/v3_d2
OUT=../../results/bench/v3_d2; : > $OUT/fill.jsonl
for s in $(python3 -c "import json;print(' '.join(json.load(open('$OUT/instances.json'))))"); do
 for t in 3 1; do for sd in 0 1; do
  /Users/mac/Documents/ITHackathon/.venv/bin/python fill.py $s $t $sd >> $OUT/fill.jsonl
 done; done; done
