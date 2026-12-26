#!/bin/zsh
# usage: ab.sh BUDGET NAMES label json label json ...
cd ${0:h}/..; B=$1; N=$2; shift 2
while (( $# )); do echo "== $1 $2"; PLANNER_CFG=$2 ../.venv/bin/python experiments/bench.py $B free $N; shift 2; done
