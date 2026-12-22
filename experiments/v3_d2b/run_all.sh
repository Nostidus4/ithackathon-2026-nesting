#!/bin/bash
# D2b: sequential (<=2 threads). A/B 30 s per (set,seed), then equal-compute joint (blk --t 70).
ROOT=/Users/mac/Documents/ITHackathon
WT=$ROOT/.claude/worktrees/v3-d2
export PYTHONPATH=$ROOT/src D2B_BIN=${D2B_BIN:?}
SETS="${SETS:-$(cat /tmp/sets_d2b.txt)}"
cd $ROOT
for s in $SETS; do for seed in 0 1; do for m in A B; do
  caffeinate -i $ROOT/.venv/bin/python $WT/experiments/v3_d2b/d2b.py $s $seed $m 30 3 | tail -1 >> $WT/results/bench/v3_d2b/ab.jsonl
done; done; done
caffeinate -i $ROOT/kas/target/release/blk batch --sets $(echo $SETS | tr ' ' ',') --k 2 --seeds 0,1 --t 70 --workers 2 --jobs 1 --out $WT/results/bench/v3_d2b/joint70 > $WT/results/bench/v3_d2b/joint70.log 2>&1
