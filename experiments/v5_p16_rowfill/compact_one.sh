#!/bin/bash
cd /Users/mac/Documents/ITHackathon/.claude/worktrees/probes
R=results/bench/v5_p16_rowfill; K=kas/target/release/kas
b=$(basename $1 .json); s=${b%%_n*}
KAS_RAW_OUT=1 nice -n 5 $K compact --instance data/official_repo/train/$s.json --layout $1 --out $R/compact/$b.json --compact-mode full --compact-time 25 --threads 1 > $R/compact/$b.stat 2>&1
$K validate --instance data/official_repo/train/$s.json --output $R/compact/$b.json --json > $R/compact/$b.val 2>&1
$K validate --instance data/official_repo/train/$s.json --output $1 --json > $R/compact/$b.rawval 2>&1
