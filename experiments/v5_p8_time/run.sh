#!/bin/bash
# V5-P8: real util at --time 110 (~120 s wall) vs --time 290 (~300 s wall), prod config, seed 0, threads 6, 8 sets (2/regime, wall>=119 & gap>=2 in friend CSV)
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/probes
BIN=$W/kas/target/release/kas; TRAIN=$W/data/official_repo/train; O=$W/results/bench/v5_p8_time
FLAGS="--final-compact --compact-slack 120 --compact-time 20 --compact-method lp --final-recompress --recompress-time 110 --recompress-slack 120 --rc-retry --rc-slp --rc-lp-first --lp-wall 1e-4 --wall-margin 5"
ENVS="KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_ORIENT=s3 KAS_ORIENT_SCHED=0.7:0,0.3:free"
for T in 110 290; do mkdir -p $O/T$T; done
for s in set_000507 set_000751 set_000819 set_000557 set_000149 set_000689 set_000228 set_000760; do
 for T in 110 290; do
  t0=$(date +%s)
  env $ENVS nice -n 5 $BIN --input $TRAIN/$s.json --output $O/T$T/$s.json --time $T --seed 0 --threads 6 $FLAGS 2> $O/T$T/$s.log
  t1=$(date +%s)
  v=$($BIN validate --instance $TRAIN/$s.json --output $O/T$T/$s.json --json 2>/dev/null | tr -d "\n"); v=${v:-null}
  echo "{\"set\":\"$s\",\"T\":$T,\"wall\":$((t1-t0)),\"val\":$v}" >> $O/results.jsonl
  echo "$(date +%T) $s T$T wall $((t1-t0))"
 done
done
echo DONE
