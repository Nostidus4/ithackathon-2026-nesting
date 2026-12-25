#!/bin/bash
# V5-P1: KAS_NO_NARROW paired block runs, interleaved control/nonarrow. k=2 T=60 workers=2, 1 job at a time.
# usage: caffeinate -is nohup experiments/v5_p1_narrow/run.sh > results/bench/v5_p1_narrow/run.log 2>&1 &
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/blk; OUT=$W/results/bench/v5_p1_narrow
SETS="000339 000043 000890 000450 000444 000832 000547 000768 000902 000422 000290 000200 000882 000589 000874 000266"
PROD="KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9"
cd $W
for sd in 0 1; do for s in $SETS; do for arm in control nonarrow; do
  d=$OUT/$arm
  if [ -f $d/results.jsonl ] && grep -q "\"seed\":$sd,\"set\":\"set_$s\"" $d/results.jsonl; then continue; fi
  extra=""; [ $arm = nonarrow ] && extra="KAS_NO_NARROW=1"
  echo "$(date +%T) $arm set_$s s$sd load=$(uptime | sed 's/.*averages*: *//')"
  env $PROD $extra nice -n 5 $BIN batch --sets set_$s --k 2 --seeds $sd --t 60 --workers 2 --jobs 1 --orient 0.7:0,0.3:free --out $d >/dev/null 2>$d.err
done; done; done
echo ALLDONE
