#!/bin/bash
# D9: paired block-level runs, 6 dev50 sets x seeds 0,1, 2 workers, one blk at a time. Resumable (skips finished configs).
# usage: caffeinate -i nohup experiments/v3_d9/run_d9.sh > results/bench/v3_d9/run.log 2>&1 &
R=/Users/mac/Documents/ITHackathon
W=$R/.claude/worktrees/v3-d9
NEW=$W/kas/target/release/blk
SIMD=$W/kas/target-simd/release/blk
OLD=$R/kas/target/release/blk
OUT=$W/results/bench/v3_d9
SETS=set_000720,set_000596,set_000565,set_000648,set_000190,set_000278
run() { # name bin k T [extra args]; env set by caller
  name=$1; bin=$2; k=$3; T=$4; shift 4
  d=$OUT/$name
  if [ -f $d/results.jsonl ] && [ $(wc -l < $d/results.jsonl) -ge 12 ]; then echo "skip $name"; return; fi
  rm -rf $d; echo "$(date +%T) start $name"
  nice -n 5 $bin batch --sets $SETS --k $k --seeds 0,1 --t $T --workers 2 --jobs 1 --out $d "$@" >/dev/null 2>&1
  echo "$(date +%T) done $name"
}
mkdir -p $OUT
run default      $NEW 2 120
run ef0.2        $NEW 2 120 --explore-frac 0.2
run ef0.35       $NEW 2 120 --explore-frac 0.35
run ef0.7        $NEW 2 120 --explore-frac 0.7
run k4_T240      $NEW 4 240
run k3_T180      $NEW 3 180
run k4_T240_ef0.7 $NEW 4 240 --explore-frac 0.7
[ -x $SIMD ] && run simd $SIMD 2 120
KAS_SAMPLES=100,50,3 run samples_hi $NEW 2 120
KAS_SAMPLES=25,12,3  run samples_lo $NEW 2 120
KAS_POLES=32:0,8:0.8,4:0.9 run poles_lo $NEW 2 120
KAS_SIMPL_TOL=0.003 run simpl003 $NEW 2 120
run ctrl_old     $OLD 2 120
echo ALLDONE
