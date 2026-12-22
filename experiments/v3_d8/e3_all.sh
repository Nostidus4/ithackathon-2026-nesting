#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d8
PY=/Users/mac/Documents/ITHackathon/.venv/bin/python
S=set_000278,set_000595,set_000041,set_000408,set_000513,set_000720,set_000196,set_000801
$PY experiments/v3_d8/e3.py th3hull $S 2,4 0,1
$PY experiments/v3_d8/e3.py th8hull $S 2 0,1
$PY experiments/v3_d8/e3.py th3mrr $S 2 0,1
