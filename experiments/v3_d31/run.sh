#!/bin/bash
# V3-D31 collision-log measurement. Two configs per (set,seed): P = D22 orientation schedule (comparable to D32),
# Q = plain rot8+poles (more failures). k=2, 60 s, 2 workers, one process at a time, timed runs under the shared lock.
# Start (from this worktree root):  nohup experiments/v3_d31/run.sh > results/bench/v3_d31/main.log 2>&1 &
cd "$(dirname "$0")/../.."
LOCK=${LOCK:-/private/tmp/claude-501/s/553273331523/scratchpad/timed.lock}
BLK=${BLK:-kas/target/release/blk}
OUT=${OUT:-results/bench/v3_d31/main}
T=${T:-60}
SETS=${SETS:-"227 596 441 232 021 847 295 101"}
SEEDS=${SEEDS:-"0 1 2"}
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9
mkdir -p "$OUT"
held=0
release() { if [ $held -eq 1 ]; then rmdir "$LOCK" 2>/dev/null; held=0; fi; }
trap release EXIT
nrun=0
for sd in $SEEDS; do for s in $SETS; do for cfg in P Q; do
  f="$OUT/collog_${cfg}_set${s}_seed${sd}.jsonl"
  [ -s "$f" ] && continue                    # resumable
  if [ $held -eq 0 ]; then until mkdir "$LOCK" 2>/dev/null; do sleep 5; done; held=1; fi
  rm -f "$f"
  extra=(); [ $cfg = P ] && extra=(--orient "0.7:0,0.3:free")
  echo "== $(date +%T) cfg=$cfg set=$s seed=$sd"
  KAS_COLLOG="$f" "$BLK" batch --sets set_000$s --k 2 --seeds $sd --t $T --workers 2 --jobs 1 "${extra[@]}" --out "$OUT/$cfg" >/dev/null 2>&1
  nrun=$((nrun+1)); if [ $((nrun % 2)) -eq 0 ]; then release; fi
done; done; done
release
echo "done $(date +%T)"
