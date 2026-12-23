#!/bin/bash
# more seeds (2,3) for the top arms, k=2 T=60, all 8 screen sets; 2 solver threads only (--jobs 1 --workers 2), no lock (coordinator quota rule)
R=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d22
B=$R/kas/target/release/blk; O=$R/results/bench/v3_d22/screen_c
export KAS_POLES=32:0,8:0.8,4:0.9 KAS_ROTBIAS=8
S=set_000232,set_000438,set_000422,set_000441,set_000227,set_000621,set_000513,set_000596
for a in free: prog:0.5:0,0.2:2,0.15:5,0.15:free two:0.7:0,0.3:free e4:0.4:0,0.3:sel2,0.3:sel2; do
  arm=${a%%:*}; ori=${a#*:}
  nice -n 19 $B batch --sets $S --k 2 --seeds 2,3 --t 60 --workers 2 --jobs 1 --out $O/$arm ${ori:+--orient $ori} > /dev/null
done
echo SCREEN3_DONE
