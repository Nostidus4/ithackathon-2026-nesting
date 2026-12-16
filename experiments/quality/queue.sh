#!/bin/bash
# Waits for fresh150 ALLDONE + 10 min + no kas process, then runs the quality queue (priority order). Log: results/bench/quality/queue.log
R=/Users/mac/Documents/ITHackathon; cd $R
L=results/bench/quality/queue.log
echo "queue waiting $(date)" >> $L
while ! grep -q ALLDONE results/bench/fresh150/s0/summary.jsonl 2>/dev/null; do sleep 60; done
echo "fresh150 ALLDONE seen $(date); extra wait 600 s" >> $L
sleep 600
while pgrep -x kas >/dev/null; do sleep 30; done
echo "start $(date)" >> $L
Q=experiments/quality/run_cfg.sh
run() { echo "begin $1 $(date)" >> $L; bash $Q "$@"; echo "end $1 $(date)" >> $L; }
run t100_s0 100 0
run t300_s0 300 0
run t600_s0 600 0
run t100_s1 100 1
run t100_s2 100 2
run t300_s1 300 1
run t300_base_s0 300 0 --no-k34 --no-tail
echo QUEUE_DONE $(date) >> $L
