#!/bin/zsh
# usage: run_ablation.sh cfg1 cfg2 ...   (time 120 s, mini_30, 2 workers)
cd /Users/mac/Documents/ITHackathon
for c in "$@"; do
  PYTHONPATH=src .venv/bin/python experiments/harness/bench.py --solver nfp_blf.solver:$c --split mini_30 --time ${T:-120} --seed 0 --workers 2 --out results/bench/nfp_blf_$c.csv > results/bench/nfp_blf_$c.log 2>&1
done
