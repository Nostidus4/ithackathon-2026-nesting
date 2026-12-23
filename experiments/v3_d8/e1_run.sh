#!/bin/bash
# E1: lattice warm start vs cold start, 20 s, 1 worker (the lattice computation shares the 2-thread budget), 2 seeds.
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8
B=kas/target/release/blk; O=results/bench/v3_d8/e1
rm -rf $O/cold $O/warm; mkdir -p $O/cold $O/warm
for sd in 0 1; do
 for n in $(python3 -c "import json;print(' '.join(p['name'] for p in json.load(open('$O/plan.json'))))"); do
  $B warm --set $n --k 1 --start $O/starts/$n.json --t 20 --seed $sd --workers 1 --out $O/warm --tag lat > /dev/null 2>&1
  $B batch --sets $n --k 1 --seeds $sd --t 20 --workers 1 --jobs 1 --out $O/cold > /dev/null 2>&1
 done
done
