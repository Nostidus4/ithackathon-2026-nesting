#!/bin/bash
# usage: weak_arms_run.sh ARM SET N T SEED TAG   (N = n from progress_clean.csv)
S=/private/tmp/claude-501/s/844000506143/scratchpad/E
R=/Users/mac/Documents/ITHackathon
ARM=$1; SET=$2; N=$3; T=$4; SEED=$5; TAG=$6
OUT=$R/results/bench/weak_arms/$TAG; mkdir -p $OUT
INST=$R/data/official_repo/train/$SET.json
F=$(python3 -c "print($T/300)")
CT=$(python3 -c "print(20*$F)"); RT=$(python3 -c "print(110*$F)")
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_ORIENT=s3 KAS_ORIENT_SCHED=0.7:0,0.3:free
BASE="--time $T --seed $SEED --threads 3 --final-compact --compact-time $CT --compact-method lp --final-recompress --recompress-time $RT --rc-retry --rc-slp --rc-lp-first --lp-wall 1e-4 --wall-margin 5"
SL="--compact-slack 120 --recompress-slack 120"
case $ARM in
 A0) X="$SL";;
 A1) X="$SL --workers-per-job 1";;
 A2) X="$SL --workers-per-job 1 --jobs k2s0,k1s0,k$((N+1))s0";;
 A3) X="--compact-slack 400 --recompress-slack 400 --tail-window 0.05";;
esac
O=$OUT/${SET}_$ARM.json
while pgrep -x blk >/dev/null || ! python3 -c "import os,sys,subprocess;own=int(subprocess.run(['pgrep','-fc','scratchpad/E/kas --input'],capture_output=True,text=True).stdout.strip() or 0);sys.exit(0 if os.getloadavg()[0]-3*own<8 else 1)"; do sleep 15; done
L0=$(python3 -c "import os;print(round(os.getloadavg()[0],1))")
( while true; do pgrep -x blk >/dev/null && touch $OUT/${SET}_$ARM.blkseen; sleep 3; done ) & MON=$!
t0=$(date +%s.%N)
$S/kas --input $INST --output $O $BASE $X --verbose > $OUT/${SET}_$ARM.log 2>&1
t1=$(date +%s.%N)
kill $MON; CONT=$([ -e $OUT/${SET}_$ARM.blkseen ] && echo CONTAMINATED || echo clean); L1=$(python3 -c "import os;print(round(os.getloadavg()[0],1))")
V=$($S/kas validate --instance $INST --output $O --json 2>&1 | tr -d '\n')
echo "$SET $ARM $(python3 -c "print(round($t1-$t0,1))") $V" | sed "s/^\\(\\S* \\S* \\S*\\) /\\1 /"; echo "$L0 $L1 $CONT" > $OUT/${SET}_$ARM.load; echo "$SET $ARM $(python3 -c "print(round($t1-$t0,1))") $V" > $OUT/${SET}_$ARM.res
