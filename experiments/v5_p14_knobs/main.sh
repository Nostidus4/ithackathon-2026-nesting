#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
R=experiments/v5_p14_knobs/run.sh
while pgrep -f "release/sparrow|harness/bench.py|run_kas.py" >/dev/null; do sleep 60; done
$R 0,1 ctrl
$R 0,1 s2x KAS_SAMPLES=100,50,3
$R 0,1 s05x KAS_SAMPLES=25,12,3
$R 0,1 pen015 KAS_PEN_EXP=0.15
$R 0,1 pen040 KAS_PEN_EXP=0.4
$R 0,1 ordlarge KAS_ORDER=large
$R 0,1 ordsmall KAS_ORDER=small
$R 0,1 fit KAS_FIT=1
$R 0,1 jam KAS_JAM=1
$R 0,1 adapt KAS_ADAPT=1
$R 0,1 swapsim KAS_SWAPSIM=1
$R 0,1 disrupt2 KAS_DISRUPT_N=2
$R 0,1 shrinksub2 KAS_SHRINK_SUB=2
$R 0,1 lns4 KAS_LNS=4
$R 0,1 raster16 KAS_RASTER=16
echo ALLDONE >> results/bench/v5_p14_knobs/log.txt
