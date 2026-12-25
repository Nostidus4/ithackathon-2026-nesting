#!/bin/bash
# usage: run.sh tag seed time [extra flags...]
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
TAG=$1; SEED=$2; T=$3; shift 3
D=results/bench/v5_p10_c08d; IN=results/bench/v5_p9_robust/inst/c08d_collinear_dup.json
KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_ORIENT=s3 KAS_ORIENT_SCHED=0.7:0,0.3:free nice -n 5 timeout 200 kas/target/release/kas --input $IN --output $D/$TAG.json --time $T --seed $SEED --threads 2 --final-compact --compact-slack 120 --compact-time 20 --compact-method lp --final-recompress --recompress-slack 120 --rc-retry --rc-slp --rc-lp-first --lp-wall 1e-4 --wall-margin 5 --verbose "$@" >/dev/null 2>$D/$TAG.stderr
echo "$TAG: $(grep -c 'commit n=' $D/$TAG.stderr) commits; $(grep 'dp mix' $D/$TAG.stderr | head -3 | tr '\n' '|'); $(grep 'done n=' $D/$TAG.stderr)"
