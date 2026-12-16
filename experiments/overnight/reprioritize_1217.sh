#!/bin/bash
# Report-first ordering (Opus, 17/12): let WP1 finish t100_s1 (seed variance, mini_30), then pause WP1 so the
# report-relevant runs go first (sparrow fresh150 s0 -> ESICUP check -> kas/sparrow fresh150 s1).
# After chain_1718 finishes, resume the rest of WP1 (+ a clean re-run of t300_s0, whose first run was under heavy load).
R=/Users/mac/Documents/ITHackathon; cd $R
L=results/bench/quality/wp1_queue.log
until grep -q "chain_1718 ALLDONE" results/bench/chain_1718.log 2>/dev/null; do sleep 60; done
while pgrep -x kas >/dev/null || pgrep -x sparrow >/dev/null; do sleep 30; done
echo "ESICUP sparrow rerun start $(date)" >> $L
ESICUP_NICE=0 .venv/bin/python experiments/esicup/esicup.py run --instances trousers,shirts,swim --engines sparrow --gaps none --T 80 --seeds 0,1,2,3 --workers 2 --jobs 3 --split native --out results/bench/esicup/bench3_t80 >> results/bench/esicup/bench3_t80/rerun.log 2>&1
.venv/bin/python experiments/esicup/analyze.py --a results/bench/esicup/bench3_t80:ours --b results/bench/esicup/bench3_t80:sparrow > results/bench/esicup/bench3_t80/analysis2.txt 2>&1
echo "ESICUP sparrow rerun end $(date)" >> $L
echo "WP1 RESUMED $(date)" >> $L
Q=experiments/quality/run_cfg.sh
run() { echo "begin $1 $(date) load $(uptime | sed 's/.*load averages*: //')" >> $L; bash $Q "$@"; echo "end $1 $(date)" >> $L; }
run t600_s0 600 0
run t100_s2 100 2
run t300_s1 300 1
run t300_s0b 300 0
echo WP1_QUEUE_DONE $(date) >> $L
