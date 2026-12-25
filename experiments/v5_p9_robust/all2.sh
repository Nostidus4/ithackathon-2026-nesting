#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
for f in results/bench/v5_p9_robust/inst/*.json; do n=$(basename $f .json); experiments/v5_p9_robust/run2.sh $n 20 >/dev/null; done; echo DONE
