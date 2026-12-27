#!/usr/bin/env bash
# Issue #132: main's behaviour (auto_sets 0, periodic 0) against the new one, paired by order and seed. Both arms use the same code and the same
# engine binary, and the two runs of a pair start together, so they see the same machine load. Run it again to go on: finished rows are kept.
#
#   ENGINE_BIN=~/f62-target/release/marker bash experiments/f62_bench.sh
#   ORDERS=228,Z80252 SEEDS="0 1" THREADS=8 PARALLEL=4 BUDGET=570 MODE=free LIMITS='{"max_length":8000}' ENGINE_BIN=... bash experiments/f62_bench.sh
#
# ORDERS: names in data/, by comma. PARALLEL: runs at the same time (two per pair). THREADS: engine processes per run. THREADS x PARALLEL should
# not exceed the number of cores. BASE_ENGINE: another binary for the base arm. NEW_CFG: other switches for the new arm, e.g. '{"periodic":0}' to
# see the free number of sets alone. BASE_CFG='{}' BASE_ENGINE=<main's engine> OUT=runs/f62/wrap: same planner with and without interlocking copies,
# because a block that is only repeated and compressed can win too. SUMMARY=1: only print the table. Output: runs/f62/<settings>/<arm>/<order>_s<seed>.jsonl
set -u
cd "$(dirname "$0")/.."
ORDERS=${ORDERS:-228,Z80252,44720,232161}; SEEDS=${SEEDS:-0}; THREADS=${THREADS:-8}; PARALLEL=${PARALLEL:-4}; BUDGET=${BUDGET:-570}; MODE=${MODE:-free}
LIMITS=${LIMITS:-"{}"}; NEW_CFG=${NEW_CFG:-"{}"}; BASE_CFG=${BASE_CFG:-'{"auto_sets":0,"periodic":0}'}; PY=${PY:-python}
ENGINE_BIN=${ENGINE_BIN:-$HOME/f62-target/release/marker}; BASE_ENGINE=${BASE_ENGINE:-$ENGINE_BIN}
tag=$(printf '%s' "$LIMITS$NEW_CFG" | tr -dc 'A-Za-z0-9.'); OUT=${OUT:-runs/f62/${MODE}_${BUDGET}s_${THREADS}t${tag:+_$tag}}
for e in "$ENGINE_BIN" "$BASE_ENGINE"; do [ -x "$e" ] || { echo "engine not found: $e" >&2; exit 1; }; done
mkdir -p "$OUT/base" "$OUT/new"

one() {   # arm order seed
  local f="$OUT/$1/$2_s$3.jsonl" cfg=$NEW_CFG eng=$ENGINE_BIN
  [ -s "$f" ] && { echo "have  $1 $2 seed $3"; return; }
  [ "$1" = base ] && { cfg=$BASE_CFG; eng=$BASE_ENGINE; }
  PLANNER_CFG=$cfg ENGINE_BIN=$eng SOLVER_PROCS=$THREADS "$PY" experiments/bench_final.py "$f.part" "$BUDGET" "$3" "$MODE" "$2" "$LIMITS" > "${f%.jsonl}.log" 2>&1 \
    && mv "$f.part" "$f" || { rm -f "$f.part"; echo "FAILED $1 $2 seed $3, see ${f%.jsonl}.log"; return; }
  echo "$1 seed $3  $(head -1 "${f%.jsonl}.log")"
}

if [ -z "${SUMMARY:-}" ]; then
  pairs=$(( PARALLEL / 2 )); [ "$pairs" -lt 1 ] && pairs=1
  for s in $SEEDS; do for o in ${ORDERS//,/ }; do
    while [ "$(jobs -rp | wc -l)" -ge "$pairs" ]; do wait -n; done
    if [ "$PARALLEL" -lt 2 ]; then ( one base "$o" "$s"; one new "$o" "$s" ) & else ( one base "$o" "$s" & one new "$o" "$s" & wait ) & fi
  done; done
  wait
fi

"$PY" - "$OUT" <<'EOF'
import glob, json, os, sys
out = sys.argv[1]; R = {a: {os.path.basename(f)[:-6]: json.loads(open(f).readline()) for f in glob.glob(f"{out}/{a}/*.jsonl")} for a in ("base", "new")}
both = sorted(set(R["base"]) & set(R["new"])); pooled = lambda a: 100 * sum(R[a][k]["kit_area"] for k in both) / sum(R[a][k]["fabric_area"] for k in both)
print(f"\n{'order_seed':28s} {'base':>7s} {'new':>7s} {'diff':>7s}  sets base/new  periodic: blocks interlocking repeats won, cloth in plan   large: made, cloth in plan")
for k in both:
    b, n = R["base"][k], R["new"][k]; s = n["stats"]; g = lambda x: s.get(x, 0)
    print(f"{k:28s} {100 * b['eff']:7.2f} {100 * n['eff']:7.2f} {100 * (n['eff'] - b['eff']):+7.2f}  {b['stats']['plan_max_sets']:5d}/{n['stats']['plan_max_sets']:<5d}  {g('block'):7d} {g('blocks_interlock'):7d} {g('repeat'):7d} {g('repeat_won'):3d} "
          f"{100 * g('plan_periodic_cloth'):6.1f} %  {s.get('periodic_end', ''):22s} {g('large'):4d} {100 * g('plan_large_cloth'):6.1f} %{'' if b['valid'] and n['valid'] else '  INVALID'}")
if both: print(f"{'pooled':28s} {pooled('base'):7.2f} {pooled('new'):7.2f} {pooled('new') - pooled('base'):+7.2f}   {len(both)} pairs, better in {sum(R['new'][k]['eff'] > R['base'][k]['eff'] for k in both)}, invalid {sum(not R[a][k]['valid'] for a in R for k in both)}")
print(out)
EOF
