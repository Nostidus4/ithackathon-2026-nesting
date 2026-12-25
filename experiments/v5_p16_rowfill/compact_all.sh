#!/bin/bash
# kas compact (full mode, 25 s) + kas validate for every layout
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
mkdir -p results/bench/v5_p16_rowfill/compact
ls results/bench/v5_p16_rowfill/set_*_n*.json | grep -v stats | xargs -P 7 -n 1 experiments/v5_p16_rowfill/compact_one.sh
