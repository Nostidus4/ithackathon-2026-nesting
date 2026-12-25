#!/bin/bash
# V5-P7: (a) seed spread, prod config, 8 seeds; (b) KAS_CLONE=8 + explore-frac 0.7, seeds 0-3. k=2, T=60, 6 sets.
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/blk; O=$W/results/bench/v5_p7_seed
SETS=set_000043,set_000339,set_000422,set_000444,set_000768,set_000882
cd $W
echo "$(date +%T) A start"
env KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 nice -n 5 $BIN batch --sets $SETS --k 2 --seeds 0,1,2,3,4,5,6,7 --t 60 --workers 2 --jobs 4 --orient 0.7:0,0.3:free --out $O/A >/dev/null 2>>$O/A.err
echo "$(date +%T) B start"
env KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_CLONE=8 nice -n 5 $BIN batch --sets $SETS --k 2 --seeds 0,1,2,3 --t 60 --workers 2 --jobs 4 --explore-frac 0.7 --orient 0.7:0,0.3:free --out $O/B >/dev/null 2>>$O/B.err
echo "$(date +%T) DONE"
