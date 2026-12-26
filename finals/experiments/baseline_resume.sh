#!/bin/bash
# Resumable full baseline for issue #49 (run from finals/, one benchmark at a time on the machine, no other heavy work).
#   bash experiments/baseline_resume.sh [BUDGET=120] [TAG=mac]      ~ (30+10+20+8) runs * BUDGET s = about 2.3 h at 120 s
# Each (mode, limits, seed, dataset) is skipped if already present in experiments/results/baseline_$TAG.jsonl, so it can be stopped and restarted.
# Order: dev set seeds 0-3, other six seed 0, free+8000mm seed 0, per_set, one_way seed 0, dev seeds 4.
B=${1:-120}; TAG=${2:-mac}; OUT=experiments/results/baseline_$TAG.jsonl; touch $OUT
DEV=228,Z80252,44720,232161; REST=282626,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE
run(){ mode=$1; seed=$2; lim=$3; shift 3; for ds in $(echo $1 | tr , ' '); do
  python3 - "$OUT" "$mode" "$seed" "$lim" "$ds" <<'PY' && continue
import sys,json
o,m,s,l,d=sys.argv[1:]
for x in open(o):
    r=json.loads(x)
    if r['mode']==m and r['seed']==int(s) and r['dataset']==d and r['limits']==json.loads(l) and r.get('valid') is not None: sys.exit(0)
sys.exit(1)
PY
  python experiments/noise_run.py $OUT $B $mode $seed $ds "$lim" --tag $TAG; done; }
for s in 0 1 2 3; do run free $s '{}' $DEV; done
run free 0 '{}' $REST
ALL=$DEV,$REST
run free 0 '{"max_length":8000}' $ALL
run per_set 0 '{}' $ALL
run one_way 0 '{}' $ALL
run free 4 '{}' $DEV
