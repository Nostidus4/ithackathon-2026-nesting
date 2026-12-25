#!/bin/bash
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
D=$W/kas/target/release/blk; N=$W/results/bench/v5_p12_native/target/release/blk; O=$W/results/bench/v5_p12_native
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
cd $W; uptime > $O/uptime.txt
for s in 000043 000339 000422 000444 000768 000882; do
  nice -n 5 $D batch --sets set_$s --k 2 --seeds 0,1 --t 30 --workers 2 --jobs 2 --orient 0.7:0,0.3:free --out $O/def >/dev/null 2>>$O/err.txt &
  nice -n 5 $N batch --sets set_$s --k 2 --seeds 0,1 --t 30 --workers 2 --jobs 2 --orient 0.7:0,0.3:free --out $O/nat >/dev/null 2>>$O/err.txt &
  wait
done
echo DONE > $O/done
