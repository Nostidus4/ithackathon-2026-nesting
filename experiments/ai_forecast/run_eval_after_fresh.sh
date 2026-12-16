#!/bin/bash
# Wait for fresh150 ALLDONE, then run the one-shot frozen-model evaluation exactly once.
cd /Users/mac/Documents/ITHackathon
until grep -q ALLDONE results/bench/fresh150/s0/summary.jsonl 2>/dev/null; do sleep 60; done
if [ ! -f results/bench/ai_forecast/fresh150_result.json ]; then
  PYTHONPATH=src .venv/bin/python experiments/ai_forecast/eval_fresh.py > results/bench/ai_forecast/fresh150_eval.log 2>&1
fi
echo "eval done $(date)" >> results/bench/ai_forecast/fresh150_eval.log
