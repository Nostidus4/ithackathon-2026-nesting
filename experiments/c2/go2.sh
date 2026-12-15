#!/bin/bash
# C2 re-run (first attempt crashed: experiments/c2/select.py shadowed stdlib `select`). Waits for grain GRAINDONE.
cd /Users/mac/Documents/ITHackathon
for i in $(seq 1 720); do grep -q GRAINDONE results/bench/grain/go.log 2>/dev/null && ! pgrep -x kas >/dev/null && ! pgrep -x sparrow >/dev/null && break; sleep 60; done
PYTHONPATH=src .venv/bin/python -u experiments/c2/runner.py run --seed 0 --groups near,control --cfgs D,C
echo C2_RERUN_DONE $(date)
