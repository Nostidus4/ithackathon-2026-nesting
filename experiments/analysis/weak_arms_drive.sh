#!/bin/bash
# usage: weak_arms_drive.sh T SEED TAG "ARMS" "sets as set:n ..."
T=$1; SEED=$2; TAG=$3; ARMS=$4; SETS=$5
D=/Users/mac/Documents/ITHackathon/experiments/analysis
while pgrep -x kas >/dev/null; do sleep 20; done
for s in $SETS; do for a in $ARMS; do echo "$a ${s%%:*} ${s##*:} $T $SEED $TAG"; done; done | xargs -P 2 -L 1 $D/weak_arms_run.sh
