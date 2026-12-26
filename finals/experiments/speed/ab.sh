#!/bin/zsh
# usage: ab.sh PROCS SECS SEEDS ROUNDS bin1 bin2 ...   (interleaved rounds; each run holds the machine lock < 3 min)
cd ${0:h}/../..; P=../.venv/bin/python; [ -x $P ] || P=/Users/mac/Documents/ITHackathon/.venv/bin/python
pr=$1; sc=$2; sd=$3; rd=$4; shift 4
for r in $(seq $rd); do for b in "$@"; do echo "== round $r ${b:t}"; ENGINE_BIN=$b $P experiments/with_lock.py $P experiments/speed/speed.py $pr $sc $sd | head -1; done; done
