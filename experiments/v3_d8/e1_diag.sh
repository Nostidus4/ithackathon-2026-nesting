#!/bin/bash
# E1 diagnostics: lattice warm start with compress-only (explore-frac 0) and short explore (0.1), 20 s, 1 worker.
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8
B=kas/target/release/blk; O=results/bench/v3_d8/e1
for f in 0 0.1; do mkdir -p $O/warm_f$f; for sd in 0 1; do
 for n in $(python3 -c "import json;print(' '.join(p['name'] for p in json.load(open('$O/plan.json'))))"); do
  $B warm --set $n --k 1 --start $O/starts/$n.json --t 20 --seed $sd --workers 1 --explore-frac $f --out $O/warm_f$f --tag lat > /dev/null 2>&1
 done; done; done
