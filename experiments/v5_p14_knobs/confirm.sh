#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
R=experiments/v5_p14_knobs/run.sh
pgrep -f "release/sparrow|harness/bench.py|run_kas.py" && echo busy
$R 2,3,4,5 ctrl_s2345
$R 2,3,4,5 shrinksub2_s2345 KAS_SHRINK_SUB=2
$R 0,1 shrinksub4 KAS_SHRINK_SUB=4
echo CONFDONE >> results/bench/v5_p14_knobs/log.txt
