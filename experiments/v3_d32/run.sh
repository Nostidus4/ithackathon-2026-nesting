#!/usr/bin/env bash
# V3-D32: exploration kick, five arms, interleaved per (set, seed). ~120 runs x 60 s, ONE job at a time.
# Start (from the worktree root):   nohup nice -n 19 experiments/v3_d32/run.sh > results/bench/v3_d32/main.log 2>&1 &
# Resumable: finished (arm,set,seed) cells (present in <arm>/results.jsonl) are skipped.
set -u
cd "$(dirname "$0")/../.."
BLK=${BLK:-kas/target/release/blk}
OUT=${OUT:-results/bench/v3_d32/main}
T=${T:-60}
SETS=${SETS:-"set_000227 set_000596 set_000441 set_000232 set_000021 set_000847 set_000295 set_000101"}
SEEDS=${SEEDS:-"0 1 2"}
ARMS=${ARMS:-"A B C D E"}
# common to all arms (rot8 bias, poles, D22 orientation schedule)
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_KICK_LOG=1
mkdir -p "$OUT"
for sd in $SEEDS; do for s in $SETS; do for arm in $ARMS; do
  d="$OUT/$arm"; mkdir -p "$d"
  if grep -q "\"set\":\"$s\".*\"seed\":$sd[,}]" "$d/results.jsonl" 2>/dev/null; then continue; fi
  case $arm in
    A) unset KAS_KICK ;;
    B) export KAS_KICK=relax ;;
    C) export KAS_KICK=swap3 ;;
    D) export KAS_KICK=kick ;;
    E) export KAS_KICK=restart ;;
  esac
  echo "== $(date +%T) arm=$arm set=$s seed=$sd"
  "$BLK" batch --sets "$s" --k 2 --seeds "$sd" --t "$T" --workers 2 --jobs 1 --orient "0.7:0,0.3:free" --out "$d" 2> "$d/${s}_s${sd}.kicklog" > /dev/null
done; done; done
echo "done $(date +%T)"
