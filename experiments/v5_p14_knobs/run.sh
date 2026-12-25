#!/bin/bash
# usage: run.sh SEEDS ARM [KNOB=VAL ...]
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
SEEDS=$1; ARM=$2; shift 2
echo "== $ARM $(date +%T) $(uptime)" >> results/bench/v5_p14_knobs/log.txt
env KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 "$@" nice -n 5 kas/target/release/blk batch --sets set_000043,set_000339,set_000422,set_000444,set_000768,set_000882 --k 2 --seeds $SEEDS --t 60 --workers 2 --jobs 4 --orient 0.7:0,0.3:free --out results/bench/v5_p14_knobs/$ARM > results/bench/v5_p14_knobs/$ARM.out 2>&1
