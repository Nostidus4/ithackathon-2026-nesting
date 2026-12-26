#!/bin/zsh
# usage: paired_all.sh OUT.jsonl SECONDS SEEDS arm=bin ...   (each lock hold = 5 markers of one seed, < 3 min)
cd ${0:h}/../..; P=/Users/mac/Documents/ITHackathon/.venv/bin/python; out=$1; secs=$2; seeds=$3; shift 3
for s in $(seq 0 $((seeds-1))); do for sl in 0:5 5:10; do MSLICE=$sl $P experiments/with_lock.py $P experiments/speed/paired.py $out $secs $s "$@"; done; done
