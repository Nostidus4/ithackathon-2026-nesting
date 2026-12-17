#!/bin/bash
# Resume chain_1718 stage 3 (sparrow fresh150 seed 1) with the Low-Power-Mode-aware gate, then finish like chain_1718.
R=/Users/mac/Documents/ITHackathon; cd $R
LOG=results/bench/chain_1718.log; PY=.venv/bin/python
say(){ echo "$(date '+%F %T') $*" | tee -a "$LOG"; }
export PYTHONPATH=src COMPARE_OUT=$R/results/bench/compare_fresh150_s1 SPARROW_SEED=1 KAS_FRESH_DIR=results/bench/fresh150/s1
say "STAGE3 resume (gate: battery+LowPowerMode)"
$PY -u experiments/compare/runner_fresh150.py run
$PY -u experiments/compare/runner_fresh150.py import_kas
nice -n 19 $PY -u experiments/compare/postcheck.py
echo ALLDONE "$(date)" >> "$COMPARE_OUT/go.log"
say "chain_1718 ALLDONE"
