#!/bin/bash
# waits for e3_all.sh (pid given), then runs E5 (k=2) and E4
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
while kill -0 $1 2>/dev/null; do sleep 20; done
S=set_000278,set_000595,set_000041,set_000408,set_000513,set_000720,set_000196,set_000801
for a in e5a_s3 e5b e5a_s8; do $PY experiments/v3_d8/e5.py $a $S 2 0,1; done
$PY experiments/v3_d8/e4.py set_000468:4,set_000173:4,set_000101:5 0,1
