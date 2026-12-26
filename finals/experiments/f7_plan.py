"""Order level: Planner with and without final SLP, equal total time.
python experiments/f7_plan.py OUT.jsonl TOTAL_SECONDS POLISH_SECONDS names seeds     (variants: base = TOTAL s; pol = TOTAL-POLISH s search + POLISH s SLP)"""
import sys, json, time
sys.path.insert(0, '.')
from server.core import *
from server.planner import *
from server import polish
from server.validate import validate
OUT, TOT, POL, names, seeds = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4].split(','), [int(s) for s in sys.argv[5].split(',')]
for seed in seeds:
    for nm in names:
        for var in ("base", "pol"):
            raw = json.load(open(f"data/{nm}.json")); o = Order.parse(raw, nm); t0 = time.time()
            p = Planner(o, "free", {}, budget=TOT - (POL if var == "pol" else 0), seed=seed); p.run(); rec = {"name": nm, "seed": seed, "var": var}
            if var == "pol": b, a, y = polish.polish_plan(p, POL); rec.update(before=b, after=a)
            us = p.usable(); y = p.ilp(us); fab = sum(us[n].L * v for n, v in y.items())
            res = {"markers": [], "placements": []}
            for i, (n, v) in enumerate(y.items()):
                res["markers"].append({"marker_id": i + 1, "spreads": [min(100, v - j) for j in range(0, v, 100)]}); res["placements"] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
            v = validate(raw, res, "free", {})
            rec.update(fabric=fab, util=p.total_area / (fab * o.W), area=p.total_area, W=o.W, valid=v["ok"], ovl=v["max_overlap_mm"], t=time.time() - t0)
            print(json.dumps(rec), flush=True); open(OUT, "a").write(json.dumps(rec) + "\n")
