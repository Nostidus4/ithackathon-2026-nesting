#!/bin/bash
# WP1 queue: waits for fresh150 ALLDONE + fresh150_result.json + no kas process, then runs configs sequentially. Resumable.
R=/Users/mac/Documents/ITHackathon; cd $R
L=results/bench/quality/wp1_queue.log
echo "wp1 queue waiting $(date)" >> $L
while ! grep -q ALLDONE results/bench/fresh150/s0/summary.jsonl 2>/dev/null || [ ! -f results/bench/ai_forecast/fresh150_result.json ]; do sleep 30; done
echo "gate open $(date)" >> $L
while pgrep -x kas >/dev/null; do sleep 15; done
echo "start $(date)" >> $L
Q=experiments/quality/run_cfg.sh
run() { echo "begin $1 $(date) load $(uptime | sed 's/.*load averages*: //')" >> $L; bash $Q "$@"; echo "end $1 $(date)" >> $L; }
run t300_s0 300 0
run t100_s1 100 1
run t600_s0 600 0
run t100_s2 100 2
run t300_s1 300 1
echo WP1_QUEUE_DONE $(date) >> $L
