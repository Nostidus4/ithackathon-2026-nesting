#!/bin/bash
# wait for WP1 queue + any kas to finish (poll 60 s), then sparrow on fresh150 @100 s (E-A protocol), import kas records, postcheck both.
# Log: results/bench/compare_fresh150/go.log
R=/Users/mac/Documents/ITHackathon; cd $R
export PYTHONPATH=src COMPARE_OUT=$R/results/bench/compare_fresh150
mkdir -p $COMPARE_OUT
PY=${PY:-.venv/bin/python}
SPARROW_BIN=${SPARROW_BIN:-external/sparrow/target/release/sparrow}
[ -x "$SPARROW_BIN" ] || { echo "no sparrow binary"; exit 2; }
echo "waiting $(date)"
while pgrep -f wp1_queue.sh >/dev/null || pgrep -x kas >/dev/null; do sleep 60; done
sleep 30
while pgrep -f wp1_queue.sh >/dev/null || pgrep -x kas >/dev/null; do sleep 60; done
echo "start $(date)"
$PY -u experiments/compare/runner_fresh150.py run
$PY -u experiments/compare/runner_fresh150.py import_kas
nice -n 19 $PY -u experiments/compare/postcheck.py
echo ALLDONE $(date)
