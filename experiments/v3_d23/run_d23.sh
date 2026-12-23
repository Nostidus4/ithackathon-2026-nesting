#!/bin/bash
# D23: paired block runs, arms interleaved. usage: run_d23.sh STAGE   (stage: k2 | k3)
# arms = name:ENV,ENV ; base arm "default" carries the baseline env (ROTBIAS=8, POLES) ; treatment = baseline + flag.
# Resumable. Each run's stderr (KAS_STRUCT_LOG counters) goes to $OUT/<arm>/logs/.
W=$(cd "$(dirname "$0")/../.." && pwd)
BIN=${BIN:-$W/kas/target/release/blk}
OUT=${OUT:-$W/results/bench/v3_d23}
BASE="KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_STRUCT_LOG=1"
SETS=(${SETS_OVERRIDE:-set_000232 set_000438 set_000422 set_000441 set_000227 set_000621 set_000468 set_000173})
stage=${1:-k2}
if [ $stage = k2 ]; then K=2; T=60; SEEDS="0 1"; OUT=$OUT/k2; else K=3; T=180; SEEDS="0 1"; OUT=$OUT/k3; fi
CFGS=${CFGS:-"default:A=1 lns:KAS_LNS=3"}
mkdir -p $OUT
for sd in $SEEDS; do for s in "${SETS[@]}"; do for c in $CFGS; do
  name=${c%%:*}; envs=${c#*:}; d=$OUT/$name
  if [ -f $d/results.jsonl ] && grep -q "\"seed\":$sd,\"set\":\"$s\"" $d/results.jsonl 2>/dev/null; then continue; fi
  mkdir -p $d/logs
  echo "$(date +%T) $name $s s$sd"
  env $BASE ${envs//,/ } nice -n 5 $BIN batch --sets $s --k $K --seeds $sd --t $T --workers 2 --jobs 1 --out $d >/dev/null 2>$d/logs/${s}_s$sd.log
done; done; done
echo ALLDONE
