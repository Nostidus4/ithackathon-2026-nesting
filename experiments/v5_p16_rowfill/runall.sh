#!/bin/bash
# usage: runall.sh  (runs all 16 sets at n=kas+1 and n=kas, 7 procs)
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
P=/Users/mac/Documents/ITHackathon/.venv/bin/python
(cat experiments/v5_bench_all/sets.txt; echo) | tr "," "\n" | grep . | while read s; do
  k=$(awk -F, -v s=$s '$1==s{print $NF}' results/bench/v5_all/summary.csv | tr -d "\r")
  echo "$s $((k+1))"; echo "$s $k"
done | xargs -P 7 -L 1 sh -c 'nice -n 5 '$P' -I experiments/v5_p16_rowfill/rowfill.py $0 $1 30 >> results/bench/v5_p16_rowfill/all.jsonl 2>> results/bench/v5_p16_rowfill/all.err'
