#!/bin/bash
# usage: run2.sh THR set...
thr=$1; shift
for s in "$@"; do /Users/mac/Documents/ITHackathon/.venv/bin/python /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d10/experiments/v3_d10/phase2.py $s $thr --t 60 --ks 2,3,4 ; done
