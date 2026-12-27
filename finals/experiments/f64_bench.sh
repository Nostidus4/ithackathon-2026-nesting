#!/bin/bash
# Usual search (base) against the skeleton flow (new), whole orders, alternating, one job at a time with all threads (issue #134).
#   bash experiments/f64_bench.sh OUT_DIR "9968,V3207-BLUE" "0 1" [BUDGET=60] ['{"sk_sets": 4}']      extra PLANNER_CFG for new only
# Run from finals/ on an idle machine, with the venv active and ENGINE_BIN set. Finished rows are kept: the same command resumes; another budget
# or other settings need another OUT_DIR. SOLVER_PROCS and MODE (free) can be set outside. TABLE=1 prints the table only.
set -u
out=$1; orders=${2//,/ }; seeds=$3; budget=${4:-60}; extra=${5:-"{}"}; mode=${MODE:-free}
mkdir -p "$out"
if [ -z "${TABLE:-}" ]; then
new=$(python -c 'import json,sys; print(json.dumps({"skeleton": 1, **json.loads(sys.argv[1])}, sort_keys=True))' "$extra") || exit 1
echo "budget $budget mode $mode new $new procs ${SOLVER_PROCS:-all}" > "$out/settings.new"
if [ -f "$out/settings" ] && ! cmp -s "$out/settings" "$out/settings.new"; then echo "$out holds rows of other settings: $(cat "$out/settings")"; rm "$out/settings.new"; exit 1; fi
mv "$out/settings.new" "$out/settings"
fi
one() { # name cfg order seed
  python - "$out/$1.jsonl" "$3" "$4" <<'P' && return
import json, os, sys
f, o, s = sys.argv[1:]
rows = [json.loads(x) for x in open(f)] if os.path.exists(f) else []
sys.exit(0 if any(r["dataset"] == o and r["seed"] == int(s) for r in rows) else 1)
P
  echo "$(date +%T) $1 $3 seed $4"
  PLANNER_CFG="$2" BENCH_KEEP=1 python experiments/bench_final.py "$out/$1.jsonl" "$budget" "$4" "$mode" "$3" '{}' 2>>"$out/errors.log" | head -1
}
i=0
if [ -z "${TABLE:-}" ]; then
  for s in $seeds; do for o in $orders; do   # the order of the two changes from pair to pair
    if [ $((i++ % 2)) = 0 ]; then one base '{}' "$o" "$s"; one new "$new" "$o" "$s"; else one new "$new" "$o" "$s"; one base '{}' "$o" "$s"; fi
  done; done
fi
python - "$out" <<'P'
import json, os, statistics as st, sys
def rows(k):
    f = f"{sys.argv[1]}/{k}.jsonl"
    return {(r["dataset"], r["seed"]): r for r in map(json.loads, open(f))} if os.path.exists(f) else {}
a, b = rows("base"), rows("new")
keys = sorted(a.keys() & b.keys())
print(f"\n{'order':20s} seed    base     new    diff  markers  valid       wall s")
d = []
for k in keys:
    x, y = a[k], b[k]
    d.append(100 * (y["eff"] - x["eff"]))
    note = "" if "sk_race" in y["stats"] else "  usual search used"
    note += "  SKELETON FAILED" if "skeleton_failed" in y["stats"] else ""
    print(f"{k[0]:20s} {k[1]:4d}  {100*x['eff']:6.2f}  {100*y['eff']:6.2f}  {d[-1]:+6.2f}  {len(x['markers'])} -> {len(y['markers'])}   {'ok' if x['valid'] else 'BAD'} {'ok' if y['valid'] else 'BAD'}  {x['wall_s']:6.1f} {y['wall_s']:6.1f}{note}")
if d:
    pool = lambda t: 100 * sum(t[k]["kit_area"] for k in keys) / sum(t[k]["fabric_area"] for k in keys)
    print(f"\n{len(d)} pairs: mean {st.mean(d):+.2f} points, range {min(d):+.2f} to {max(d):+.2f}, better in {sum(v > 0 for v in d)}; pooled {pool(a):.2f} -> {pool(b):.2f}")
    print(f"invalid: base {sum(not a[k]['valid'] for k in keys)}, new {sum(not b[k]['valid'] for k in keys)}; longest wall time: base {max(a[k]['wall_s'] for k in keys)}, new {max(b[k]['wall_s'] for k in keys)} s")
if a.keys() ^ b.keys():
    print("without a partner:", sorted(a.keys() ^ b.keys()))
P
