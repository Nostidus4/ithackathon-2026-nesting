#!/bin/bash
# one job: multisolver_job.sh KIND TAG SET SEED T [ROTS]   KIND = S (sparrow blk) | P (PackingSolver)
# 3 threads per job; run at most 2 jobs concurrently (xargs -P 2 in multisolver_run.sh).
R=/Users/mac/Documents/ITHackathon; O=$R/results/bench/multisolver; BLK=/private/tmp/claude-501/s/844000506143/scratchpad/MS/blk_gap1
K=$1; TAG=$2; SET=$3; SEED=$4; T=$5; ROTS=${6:-free}
mkdir -p $O/$TAG
{ echo "$TAG $SET s$SEED T$T $ROTS $(date +%T)"; top -l 1 | grep "CPU usage"; } >> $O/idle.log
if [ $K = S ]; then
  RA=""; [ "$ROTS" != free ] && RA="--rotations $ROTS"
  $BLK batch --sets $SET --k 2 --seeds $SEED --t $T --workers 3 --jobs 1 $RA --out $O/$TAG/${SET}_s$SEED > $O/$TAG/${SET}_s$SEED.log 2>&1
else
  $R/.venv/bin/python -I $R/experiments/analysis/multisolver_ps.py $O/$TAG $SET $T $ROTS $SEED > $O/$TAG/${SET}_s$SEED.log 2>&1
fi
echo "$TAG $SET s$SEED finished $(date +%T)" >> $O/idle.log
