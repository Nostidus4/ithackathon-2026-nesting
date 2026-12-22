#!/bin/bash
# usage: lp_stage1.sh PY SETS_JSON OUTDIR TRAIN LAYOUTS KAS   (sequential, nice)
PY=$1; SETS=$2; OUT=$3; TRAIN=$4; LAY=$5; KAS=$6
mkdir -p $OUT
for s in $($PY -c "import json;print(' '.join(json.load(open('$SETS'))['sets']))"); do
  r=$(nice -n 10 $PY $(dirname $0)/lp_compact.py $TRAIN/$s.json $LAY/$s.json $OUT/${s}_lp.json --time 90)
  v=$($KAS validate --instance $TRAIN/$s.json --output $OUT/${s}_lp.json --json)
  echo "{\"set\":\"$s\",\"lp\":$r,\"validate\":$v}" >> $OUT/lp_stage1.jsonl
done
