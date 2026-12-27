"""A/B benchmark under user limits: python experiments/limits_bench.py BUDGET MODE NAMES LIMITS_JSON  (run from the finals/ dir of the code under test)
Prints utilisation of the planner's fabric plan, validator verdict, ILP status, integrality loss vs. the LP over the same markers, and max marker length."""

import sys, json, os, math, fcntl

sys.path.insert(0, ".")
from server.core import Order, to_placements
from server.planner import Planner, Infeasible
from server.validate import validate

lk = open("/tmp/finals_bench.lock", "w")
print("waiting for the machine lock", file=sys.stderr)
fcntl.flock(lk, fcntl.LOCK_EX)
B = float(sys.argv[1])
mode = sys.argv[2]
names = sys.argv[3].split(",")
lim = json.loads(sys.argv[4]) if len(sys.argv) > 4 else {}
ta = tf = 0
for nm in names:
    raw = json.load(open(f"data/{nm}.json"))
    o = Order.parse(raw, nm)
    p = Planner(o, mode, lim, budget=B)
    try:
        p.run()
    except Infeasible as e:
        print(nm, "INFEASIBLE", e, flush=True)
        continue
    us = p.usable()
    y = p.ilp(us)
    st = getattr(p, "ilp_status", None)
    if y is None:
        print(nm, "ILP NONE", flush=True)
        continue
    fab = sum(us[n].L * v for n, v in y.items())
    lpv = p.lp(list(us), [c.L for c in us.values()])[0]
    ta += p.total_area
    tf += fab * o.W
    cap = lim.get("max_layers") or 100
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items()):
        res["markers"].append({"marker_id": i + 1, "spreads": [min(cap, v - j) for j in range(0, v, cap)]})
        res["placements"] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
    v = validate(raw, res, mode, lim)
    print(
        f"{nm:20s} util {p.total_area / (fab * o.W):.4f} lp-bound {p.total_area / (lpv * o.W):.4f} valid {v['ok']} ilp_status {st} markers {len(y)} cols {len(us)} maxL {max(us[n].L for n in y):.0f} jobs {p.jobs} {p.stats}",
        flush=True,
    )
    print(
        "     "
        + " | ".join(
            f"{'+'.join(f'{a}{s}' for a, s in zip(n, p.S) if a)}x{k} L{us[n].L:.0f} u{p.util(n, us[n].L):.3f}"
            for n, k in y.items()
        ),
        flush=True,
    )
    if not v["ok"]:
        print(v["errors"][:3])
print("TOTAL %.4f" % (ta / tf) if tf else "")
