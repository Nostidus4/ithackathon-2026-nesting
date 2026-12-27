"""Efficiency against table length. python experiments/table_curve.py BUDGET OUT.json [names]   (takes the machine lock, needs ENGINE_BIN)
curve : one run without a limit; for every table length B keep only markers with L <= B and re-solve the integer programme (achievable, no nesting)
direct: separate runs with max_length = B, same budget and seed"""

import fcntl, json, os, sys

sys.path.insert(0, ".")
from server.core import ROOT, Order
from server.planner import Infeasible, Planner

B, out = float(sys.argv[1]), sys.argv[2]
names = sys.argv[3].split(",") if len(sys.argv) > 3 else ["228", "Z80252", "44720", "232161"]
GRID = [750, 1000, 1250, 1500, 2000, 2500, 3000, 4000, 5000, 6000, 8000, 10000, 15000]
DIRECT = [1500, 2500, 5000]
seed = int(os.environ.get("SEED", "0"))
lock = open("/tmp/finals_bench.lock", "w")
fcntl.flock(lock, fcntl.LOCK_EX)
res = {}


def solve(p, cap=None):
    us = {n: c for n, c in p.usable().items() if cap is None or c.L <= cap}
    if not us:
        return None
    y = p.ilp(us)
    return (
        None
        if not y
        else [
            round(100 * p.total_area / (p.o.W * sum(us[n].L * v for n, v in y.items())), 3),
            round(max(us[n].L for n in y)),
        ]
    )


for nm in names:
    raw = json.load(open(ROOT / "data" / f"{nm}.json"))
    r = res[nm] = {"curve": {}, "direct": {}}
    p = Planner(Order.parse(raw, nm), "free", {}, budget=B, seed=seed)
    p.run()
    r["free"] = solve(p)
    r["markers"] = sorted([list(map(int, n)), round(c.L, 1)] for n, c in p.usable().items())
    for b in GRID:
        r["curve"][b] = solve(p, b)
    print(nm, "free", r["free"], "curve", {b: v and v[0] for b, v in r["curve"].items()}, flush=True)
    for b in DIRECT:
        q = Planner(Order.parse(raw, nm), "free", {"max_length": b}, budget=B, seed=seed)
        try:
            q.run()
            r["direct"][b] = solve(q)
        except Infeasible as e:
            r["direct"][b] = None
            print(nm, b, e)
    print(nm, "direct", r["direct"], flush=True)
    json.dump(res, open(out, "w"))
