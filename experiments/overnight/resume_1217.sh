#!/bin/bash
# Resume the report-first queue after a manual pause (17/12): chain_1718 (ESICUP sparrow rerun -> kas fresh150 s1 rest -> sparrow fresh150 s1)
# then reprioritize_1217 (ESICUP analysis -> WP1 remainder). All stages are resumable.
cd /Users/mac/Documents/ITHackathon
nohup caffeinate -dims bash experiments/overnight/chain_1718.sh >> results/bench/chain_1718.out 2>&1 &
sleep 2
nohup caffeinate -dims bash experiments/overnight/reprioritize_1217.sh >/dev/null 2>&1 &
echo "resumed $(date)"
