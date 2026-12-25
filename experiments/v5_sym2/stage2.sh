#!/usr/bin/env bash
# V5-sym2 stage 2: full solver, default vs KAS_SYM=1, paired, one run at a time.
# usage: stage2.sh OUTDIR TIME THREADS set_a set_b ...   (run from the repo root; outputs stay under results/bench/)
set -u
O=$1; T=$2; TH=$3; shift 3
# Binary: $KAS_BIN if set, else the first that exists (Windows GNU build, Windows MSVC build, macOS/Linux build).
KAS=${KAS_BIN:-}
if [ -z "$KAS" ]; then
  for c in kas/target-gnu/release/kas.exe kas/target/release/kas.exe kas/target/release/kas; do
    [ -x "$c" ] && KAS=$c && break
  done
fi
[ -n "$KAS" ] && [ -x "$KAS" ] || { echo "kas binary not found; build it or set KAS_BIN" >&2; exit 1; }
D=${KAS_TRAIN_DIR:-data/official_repo/train}
[ -d "$D" ] || { echo "instance directory $D not found; set KAS_TRAIN_DIR" >&2; exit 1; }
# milliseconds since epoch; BSD date on macOS has no %N, perl is present on macOS and in Git Bash
now_ms() { perl -MTime::HiRes=time -e 'printf "%d\n", time*1000'; }
mkdir -p "$O"
for s in "$@"; do
  for arm in base sym; do
    out="$O/${s}_${arm}.json"
    [ -f "$O/${s}_${arm}.done" ] && continue
    t0=$(now_ms)
    if [ "$arm" = sym ]; then
      KAS_SYM=1 $KAS --input "$D/$s.json" --output "$out" --time "$T" --threads "$TH" --seed 0 --verbose 2> "$O/${s}_${arm}.log"
    else
      env -u KAS_SYM $KAS --input "$D/$s.json" --output "$out" --time "$T" --threads "$TH" --seed 0 --verbose 2> "$O/${s}_${arm}.log"
    fi
    t1=$(now_ms)
    v=$($KAS validate --instance "$D/$s.json" --output "$out" --json 2>/dev/null)
    echo "{\"set\":\"$s\",\"arm\":\"$arm\",\"wall\":$(( t1 - t0 ))e-3,\"validate\":$v}" >> "$O/results.jsonl"
    touch "$O/${s}_${arm}.done"
  done
done
