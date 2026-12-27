"""Benchmark: python experiments/bench.py BUDGET MODE [names] ['{"max_length":6000}']   (env SEED=0,1,2.. to measure noise)"""

import sys, json, glob, time, os

sys.path.insert(0, ".")
from server.core import *
from server.planner import *
from server.validate import validate
import fcntl

_lock = open("/tmp/finals_bench.lock", "w")
print("waiting for the machine lock", file=sys.stderr)
fcntl.flock(_lock, fcntl.LOCK_EX)  # one benchmark at a time on this machine
B = float(sys.argv[1])
mode = sys.argv[2]
names = (
    sys.argv[3].split(",")
    if len(sys.argv) > 3 and sys.argv[3]
    else sorted(os.path.basename(f)[:-5] for f in glob.glob("data/*.json"))
)
lim = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
ta = tf = 0
for nm in names:
    raw = json.load(open(f"data/{nm}.json"))
    o = Order.parse(raw, nm)
    p = Planner(o, mode, lim, budget=B, seed=int(os.environ.get("SEED", "0")))
    try:
        p.run()
    except Infeasible as e:
        print(nm, "INFEASIBLE", e)
        continue
    us = p.usable()
    y = p.ilp(us)
    fab = sum(us[n].L * v for n, v in y.items())
    ta += p.total_area
    tf += fab * o.W
    cap = lim.get("max_layers") or 100
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items()):
        res["markers"].append({"marker_id": i + 1, "spreads": [min(cap, v - j) for j in range(0, v, cap)]})
        res["placements"] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
    v = validate(raw, res, mode, lim)
    print(
        f"{nm:20s} util {p.total_area / (fab * o.W):.4f} lp {p.best_u:.4f} valid {v['ok']} ovl {v['max_overlap_mm']:.4f} jobs {p.jobs} {p.stats} t {p.elapsed():.0f} {p.last_err[:80]}",
        flush=True,
    )
    for n, k in y.items():
        print("     ", n, "x", k, "L %.1f u %.4f runs %d" % (us[n].L, p.util(n, us[n].L), us[n].runs))
    if not v["ok"]:
        print(v["errors"][:3])
print("TOTAL %.4f" % (ta / tf) if tf else "")
