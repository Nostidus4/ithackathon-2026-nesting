#!/bin/bash
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/blk; OUT=$W/results/bench/v5_p11_unbal/out
S="000043 000339 000422 000444 000768 000882"
U1=$(for s in $S; do printf "v5p11U1_set_$s,v5p11U2_set_$s,"; done); U1=${U1%,}
K2=$(for s in $S; do printf "set_$s,"; done); K2=${K2%,}
cd $W; uptime > $OUT.uptime 2>/dev/null || { mkdir -p $W/results/bench/v5_p11_unbal; uptime > $OUT.uptime; }
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
nice -n 5 $BIN batch --sets $U1 --k 1 --seeds 0,1 --t 60 --workers 2 --jobs 4 --orient 0.7:0,0.3:free --out $OUT >/dev/null 2>>$OUT.err
nice -n 5 $BIN batch --sets $K2 --k 2 --seeds 0,1 --t 60 --workers 2 --jobs 4 --orient 0.7:0,0.3:free --out $OUT >/dev/null 2>>$OUT.err
echo DONE > $OUT.done
