#!/bin/bash
# V5-P6 (reduced): band k=1 H=749, seed 0, 8 sets. arm via $1 orient spec
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/blk; OUT=$W/results/bench/v5_p6_bands/$2
PROD="KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9"
cd $W
for s in 000339 000043 000890 000444 000768 000422 000882 000589; do
  echo "$(date +%T) $2 $s"
  env $PROD nice -n 5 $BIN batch --sets v5p6_set_$s --k 1 --seeds 0 --t 60 --workers 2 --jobs 1 --orient $1 --out $OUT >/dev/null 2>>$OUT.err
done
echo DONE
