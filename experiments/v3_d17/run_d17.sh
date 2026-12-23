#!/bin/bash
# D17: paired block runs, interleaved over configs so load drift hits all configs equally.
# usage: caffeinate -i nohup experiments/v3_d17/run_d17.sh STAGE > results/bench/v3_d17/run_STAGE.log 2>&1 &
#   stage1: 6 sets x seeds 0,1,2, k=2 T=60 ; confirm: 6 sets x seeds 0,1, k=3 T=180 for CONF_CFGS
# Config = name:ENV1=v,ENV2=v ; resumable (skips (set,seed) already present in <cfg>/results.jsonl).
W=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d17
BIN=${BIN:-$W/kas/target/release/blk}
OUT=${OUT:-$W/results/bench/v3_d17}
SETS=(${SETS_OVERRIDE:-set_000583 set_000720 set_000888 set_000408 set_000278 set_000445})
stage=${1:-stage1}
if [ $stage = quick ]; then
  K=2; T=60; SEEDS="0 1"; OUT=$OUT/quick
  SETS=(set_000583 set_000720 set_000888 set_000287 set_000408 set_000445)
  CFGS=${CFGS:-"default:A=1 void25:KAS_VOID_FRAC=0.25 m6_50_void25:KAS_CONTACT_FRAC=0.5,KAS_VOID_FRAC=0.25 rot8_m6_50_void25:KAS_ROTBIAS=8,KAS_CONTACT_FRAC=0.5,KAS_VOID_FRAC=0.25"}
elif [ $stage = stage1 ]; then
  K=2; T=60; SEEDS="0 1 2"
  CFGS=${CFGS:-"default:A=1 clone8:KAS_CLONE=8 rot4:KAS_ROTBIAS=4 ord_large:KAS_ORDER=large pen0.4:KAS_PEN_EXP=0.4 jam:KAS_JAM=1 adapt:KAS_ADAPT=1 swapsim2:KAS_SWAPSIM=1,KAS_DISRUPT_N=2 ord_small:KAS_ORDER=small pen0.1:KAS_PEN_EXP=0.1"}
else
  K=3; T=180; SEEDS="0 1"; OUT=$OUT/confirm
  CFGS=${CFGS:-"default:A=1"}
fi
mkdir -p $OUT
for sd in $SEEDS; do for s in "${SETS[@]}"; do for c in $CFGS; do
  name=${c%%:*}; envs=${c#*:}; d=$OUT/$name
  if [ -f $d/results.jsonl ] && grep -q "\"seed\":$sd,\"set\":\"$s\"" $d/results.jsonl 2>/dev/null; then continue; fi
  :
  echo "$(date +%T) $name $s s$sd load=$(uptime | sed 's/.*averages*: *//')"
  env ${envs//,/ } nice -n 5 $BIN batch --sets $s --k $K --seeds $sd --t $T --workers 2 --jobs 1 --out $d >/dev/null 2>&1
done; done; done
echo ALLDONE
