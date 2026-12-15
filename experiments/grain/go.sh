#!/bin/bash
# Waits for the overnight chain (E-A -> C2 -> eval-200, marker ALLDONE in eval200/s0/summary.jsonl, no kas/sparrow process),
# then runs the grain measurements one at a time.  Log: results/bench/grain/go.log
R=/Users/mac/Documents/ITHackathon; cd $R
export PYTHONPATH=src:experiments/grain
end=$(( $(date +%s) + 16*3600 ))
while true; do
  ok=1
  tail -n 3 results/bench/eval200/s0/summary.jsonl 2>/dev/null | grep -q ALLDONE || ok=0
  pgrep -x kas >/dev/null && ok=0
  pgrep -x sparrow >/dev/null && ok=0
  [ $ok = 1 ] && break
  [ $(date +%s) -gt $end ] && { echo "TIMEOUT waiting"; exit 2; }
  sleep 120
done
sleep 60; pgrep -x kas >/dev/null && { echo "kas running again"; exit 3; }
echo "start $(date)"
.venv/bin/python -u experiments/grain/grain_runner.py run --T 100
echo "RUNS_DONE $(date)"
.venv/bin/python -u experiments/harness/bench.py --solver mt_r2:solve --split mini_30 --time 30 --seed 0 --workers 1 --out results/bench/grain/mt_r2_30.csv > results/bench/grain/mt_r2_30.log 2>&1
echo "MT_DONE $(date)"
nice -n 19 .venv/bin/python -u experiments/grain/grain_postcheck.py
echo GRAINDONE $(date)
