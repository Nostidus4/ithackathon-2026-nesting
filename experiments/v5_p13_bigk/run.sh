#!/bin/bash
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/blk; O=$W/results/bench/v5_p13_bigk; mkdir -p $O
S=$(for s in 000043 000339 000422 000444 000768 000882; do printf "set_$s,"; done); S=${S%,}
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
cd $W; uptime > $O/uptime.txt
for T in 120 240; do
nice -n 5 $BIN batch --sets $S --k 4 --seeds 0,1 --t $T --workers 2 --jobs 4 --orient 0.7:0,0.3:free --out $O/k4T$T >/dev/null 2>>$O/err.txt
done
echo DONE > $O/done
