#!/bin/bash
# V3-D31 real measurement: 8 sets x 3 seeds, k=2, 60 s, 2 workers, one job at a time (~24 min + startup).
# Usage: bash experiments/v3_d31/run.sh   (from the worktree/repo root that holds the build)
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
export PATH=$HOME/.rustup/toolchains/stable-aarch64-apple-darwin/bin:$PATH
(cd "$ROOT/kas" && nice -n 19 cargo build --release -j 2)
BLK="$ROOT/kas/target/release/blk"
OUT="$ROOT/results/bench/v3_d31"; mkdir -p "$OUT"
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
for s in 227 596 441 232 021 847 295 101; do
  for seed in 0 1 2; do
    export KAS_COLLOG="$OUT/collog_set_${s}_seed${seed}.jsonl"
    rm -f "$KAS_COLLOG"
    "$BLK" batch --sets set_000$s --k 2 --seeds $seed --t 60 --workers 2 --jobs 1 --out "$OUT/set_${s}_seed${seed}"
  done
done
"$ROOT/../../../.venv/bin/python" "$ROOT/experiments/v3_d31/collog.py" "$OUT"/collog_*.jsonl --json "$OUT/summary.json" 2>/dev/null \
  || python3 "$ROOT/experiments/v3_d31/collog.py" "$OUT"/collog_*.jsonl --json "$OUT/summary.json"
