#!/bin/bash
# extension of the block screen: part A = 4 more sets k=2 T=60; part B = k=3 T=120 on the first 4 sets. Hold cpu.lock (<= 30 min per part).
R=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d22
B=$R/kas/target/release/blk; O=$R/results/bench/v3_d22
export KAS_POLES=32:0,8:0.8,4:0.9 KAS_ROTBIAS=8
part=$1
if [ "$part" = A ]; then
  S=set_000227,set_000621,set_000513,set_000596; K=2; T=60; D=$O/screen_b; ARMS="free: prog:0.5:0,0.2:2,0.15:5,0.15:free two:0.7:0,0.3:free e1:0.1:0,0.9:free:full e4:0.4:0,0.3:sel2,0.3:sel2"
else
  S=set_000232,set_000438,set_000422,set_000441; K=3; T=120; D=$O/screen_k3; ARMS="free: prog:0.5:0,0.2:2,0.15:5,0.15:free two:0.7:0,0.3:free"
fi
for a in $ARMS; do
  arm=${a%%:*}; ori=${a#*:}
  nice -n 19 $B batch --sets $S --k $K --seeds 0,1 --t $T --workers 2 --jobs 3 --out $D/$arm ${ori:+--orient $ori} > /dev/null
done
