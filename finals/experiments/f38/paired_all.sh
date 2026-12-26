#!/bin/zsh
# usage: paired_all.sh OUT.jsonl SECONDS NSEEDS SEED0 'arm=bin;K=V' ...   (lock held for 4 markers x all arms at a time)
cd ${0:h}/../..; P=${PY:-/Users/mac/Documents/ITHackathon/.venv/bin/python}; out=$1; secs=$2; ns=$3; s0=$4; shift 4
for s in $(seq $s0 $((s0+ns-1))); do for sl in 0:4 4:8 8:12; do MSLICE=$sl $P experiments/with_lock.py $P experiments/f38/paired.py $out $secs 1 $s "$@"; done; done
