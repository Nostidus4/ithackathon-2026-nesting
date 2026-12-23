#!/usr/bin/env bash
# V3-D32: exploration kick, five arms, interleaved per (set, seed); seed-major order so partial results stay balanced.
# 2 workers, one process at a time, NO nice. Each (set,seed) cell (all 5 arms) runs inside ONE hold of the shared timed-run lock.
# Start (worktree root):  nohup experiments/v3_d32/run.sh > results/bench/v3_d32/main.log 2>&1 &
# Resumable: finished (arm,set,seed) cells are skipped. Kicks use KAS_KICK_FAILS=1 (default 4 never fires).
set -u
cd "$(dirname "$0")/../.."
LOCK=${LOCK:-/private/tmp/claude-501/s/553273331523/scratchpad/timed.lock}
BLK=${BLK:-kas/target/release/blk}
OUT=${OUT:-results/bench/v3_d32/main}
T=${T:-60}
SETS=${SETS:-"set_000227 set_000596 set_000441 set_000232 set_000021 set_000847 set_000295 set_000101"}
SEEDS=${SEEDS:-"0 1 2"}
ARMS=${ARMS:-"A B C D E"}
DEADLINE=${DEADLINE:-}   # optional epoch seconds: do not start a new cell after this
export KAS_ROTBIAS=8 KAS_POLES=32:0,8:0.8,4:0.9 KAS_KICK_LOG=1 KAS_KICK_FAILS=${KAS_KICK_FAILS:-1}
mkdir -p "$OUT"
done_cell() { grep -q "\"set\":\"$2\".*\"seed\":$3[,}]" "$OUT/$1/results.jsonl" 2>/dev/null; }
for sd in $SEEDS; do for s in $SETS; do
  todo=0; for arm in $ARMS; do done_cell $arm $s $sd || todo=1; done
  [ $todo = 0 ] && continue
  [ -n "$DEADLINE" ] && [ "$(date +%s)" -ge "$DEADLINE" ] && { echo "deadline reached"; exit 0; }
  until mkdir "$LOCK" 2>/dev/null; do sleep 0.3; done
  trap 'rmdir "$LOCK" 2>/dev/null' EXIT
  for arm in $ARMS; do
    done_cell $arm $s $sd && continue
    d="$OUT/$arm"; mkdir -p "$d"
    case $arm in
      A) unset KAS_KICK ;;
      B) export KAS_KICK=relax ;;
      C) export KAS_KICK=swap3 ;;
      D) export KAS_KICK=kick ;;
      E) export KAS_KICK=restart ;;
    esac
    echo "== $(date +%T) arm=$arm set=$s seed=$sd"
    w0=$(date +%s.%N)
    /usr/bin/time -p -o "$d/${s}_s${sd}.time" "$BLK" batch --sets "$s" --k 2 --seeds "$sd" --t "$T" --workers 2 --jobs 1 --orient "0.7:0,0.3:free" --out "$d" 2> "$d/${s}_s${sd}.kicklog" > /dev/null
    w1=$(date +%s.%N)
    python3 - "$d/${s}_s${sd}.time" "$w0" "$w1" "$arm" "$s" "$sd" "$d/results.jsonl" >> "$OUT/cpu.log" <<'PY'
import sys, json
tf, w0, w1, arm, s, sd, rj = sys.argv[1:]
cpu = sum(float(l.split()[1]) for l in open(tf) if l.split()[0] in ("user", "sys"))
wall = float(w1) - float(w0)
ev = None
for l in open(rj):
    r = json.loads(l)
    if r["set"] == s and r["seed"] == int(sd): ev = r["evals"]
share = cpu / (2 * wall)
print(f"arm={arm} set={s} seed={sd} wall={wall:.1f} cpu={cpu:.1f} share={share:.2f} evals={ev}" + ("  LOW_CPU_SHARE" if share < 0.7 else ""))
PY
  done
  rmdir "$LOCK"; trap - EXIT
done; done
echo "done $(date +%T)"
