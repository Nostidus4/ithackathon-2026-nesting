#!/bin/bash
# D9 phase 2: time-interleaved paired runs (each (set,seed) runs all configs back to back, so load drift cancels).
# phases: rep (poles replication seeds 2,3), combo2 (k=2 T=120 seeds 0,1), combo3 (k=3 T=180 seeds 0,1)
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d9
NEW=$W/kas/target/release/blk
OUT=$W/results/bench/v3_d9
SETS="set_000720 set_000596 set_000565 set_000648 set_000190 set_000278"
PLO=32:0,8:0.8,4:0.9; PVLO=16:0,4:0.8,2:0.9
one() { # dir k T set seed  (env from caller)
  [ -f $OUT/$1/results.jsonl ] && grep -q "\"set\":\"$4\",\"T\":$3,\"seed\":$5\b" $OUT/$1/results.jsonl 2>/dev/null && return
  python3 - "$OUT/$1/results.jsonl" "$4" "$5" <<'P' && return
import sys,json,os
p,s,sd=sys.argv[1:]
sys.exit(0 if os.path.exists(p) and any(json.loads(l)["set"]==s and json.loads(l)["seed"]==int(sd) for l in open(p)) else 1)
P
  nice -n 5 $NEW batch --sets $4 --k $2 --seeds $5 --t $3 --workers 2 --jobs 1 --out $OUT/$1 >/dev/null 2>&1
  echo "$(date +%T) $1 $4 s$5 load=$(sysctl -n vm.loadavg)"
}
phase=$1
case $phase in
rep) for sd in 2 3; do for s in $SETS; do
  one default_s23 2 120 $s $sd
  KAS_POLES=$PLO one poles_lo_s23 2 120 $s $sd
  KAS_POLES=$PVLO one poles_vlo_s23 2 120 $s $sd
done; done;;
combo2) for sd in 0 1; do for s in $SETS; do
  one i2_default 2 120 $s $sd
  KAS_POLES=$PLO one i2_pl 2 120 $s $sd
  KAS_POLES=$PLO KAS_SIMPL_TOL=0.003 one i2_pl_sp 2 120 $s $sd
  KAS_POLES=$PLO KAS_SIMPL_TOL=0.003 KAS_SAMPLES=100,50,3 one i2_pl_sp_sh 2 120 $s $sd
done; done;;
combo3) for sd in 0 1; do for s in $SETS; do
  one i3_default 3 180 $s $sd
  KAS_POLES=$PLO KAS_SIMPL_TOL=0.003 one i3_pl_sp 3 180 $s $sd
  KAS_POLES=$PLO KAS_SIMPL_TOL=0.003 KAS_SAMPLES=100,50,3 one i3_pl_sp_sh 3 180 $s $sd
done; done;;
esac
echo "PHASEDONE $phase"
