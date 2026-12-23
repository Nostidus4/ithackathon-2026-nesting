#!/bin/bash
# usage: full.sh ARM "ENV=.. ENV=.." "extra kas args" set_000232 set_000438 ...   (call while holding cpu.lock; one batch <= ~30 min)
R=/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d22
BIN=${BIN:-$R/kas/target/release/kas}
TRAIN=/Users/mac/Documents/ITHackathon/data/official_repo/train
arm=$1; envs=$2; extra=$3; shift 3
O=$R/results/bench/v3_d22/full/$arm; mkdir -p $O
for s in "$@"; do
  [ -f $O/$s.val.json ] && continue
  t0=$(date +%s.%N)
  env KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 $envs nice -n 5 $BIN --input $TRAIN/$s.json --output $O/$s.json --time 300 --seed ${SEED:-0} --threads 5 --final-compact --compact-slack 120 --compact-time 20 --compact-method lp --final-recompress $extra 2> $O/$s.log
  t1=$(date +%s.%N)
  $R/kas/target/release/kas validate --instance $TRAIN/$s.json --output $O/$s.json --json > $O/$s.val.json
  python3 - "$O" "$s" "$arm" "$t0" "$t1" <<'PY'
import json,sys,re
O,s,arm,t0,t1=sys.argv[1:]
v=json.load(open(f'{O}/{s}.val.json')); log=open(f'{O}/{s}.log').read()
ex=re.findall(r'next plan excess=([0-9.inf]+) mm',log)
ub=json.load(open(f'/Users/mac/Documents/ITHackathon/data/official_repo/train/{s}.json'))
print(json.dumps({'arm':arm,'set':s,'n':v['n'],'valid':v['valid'],'wall':round(float(t1)-float(t0),1),'excess':ex[-1] if ex else None}))
PY
done
