#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
B=kas/target/release/blk; O=results/bench/v5_p3_throughput
for S in 000339 000882 000043 000589 000890 000874 000450 000266 000444 000832; do
 for T in 40 160; do
  caffeinate -is $B batch --sets set_$S --k 2 --seeds 0,1 --t $T --workers 2 --jobs 1 --orient 0.7:0,0.3:free --out $O/T$T >> $O/T$T.log 2>&1
 done
done
echo DONE > $O/done.flag
