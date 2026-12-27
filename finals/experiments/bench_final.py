"""Whole orders exactly as the app computes them: search, final shortening, whole layers, independent validator.
    python experiments/bench_final.py OUT.jsonl [BUDGET=120] [SEED=0] [MODE=free] [names|all] ['{"max_length": 8000}']
Run from finals/ (ENGINE_BIN optional). Appends one line per order, prints a table and the pooled efficiency of exam section 7."""

import glob, json, os, sys, time

sys.path.insert(0, ".")
from server.core import Order, to_placements
from server.planner import PROCS, Planner
from server.polish import polish_columns
from server.validate import validate

out, budget, seed, mode, names = sys.argv[1], *([*sys.argv[2:6], *("120", "0", "free", "all")[len(sys.argv[2:6]) :]])
budget, seed = float(budget), int(seed)
limits = json.loads(sys.argv[6]) if len(sys.argv) > 6 else {}
names = sorted(os.path.basename(f)[:-5] for f in glob.glob("data/*.json")) if names == "all" else names.split(",")
rows = []
for name in names:
    raw = json.load(open(f"data/{name}.json"))
    o = Order.parse(raw, name)
    t0 = time.time()
    p = Planner(o, mode, limits, budget=max(3.0, budget - min(12, 0.08 * budget)), seed=seed)
    p.run()
    fabric = lambda y: sum(p.cols[n].L * v for n, v in y.items())
    y = p.ilp(p.usable())
    before = fabric(y)
    polish_columns(p, list(y), min(8.0, max(2.0, budget - (time.time() - t0) - 2)))
    y = p.ilp(p.usable())
    after = fabric(y)
    cap = limits.get("max_layers") or 100
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(cap, v - j) for j in range(0, v, cap)]})
        res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    wall = time.time() - t0
    check = validate(raw, res, mode, limits)
    eff = lambda L: p.total_area / (L * o.W)
    row = dict(
        dataset=name,
        mode=mode,
        limits=limits,
        seed=seed,
        budget=budget,
        cores=PROCS,
        machine="bench_final",
        kit_area=p.total_area,
        fabric_area=after * o.W,
        width=o.W,
        eff=eff(after),
        eff_before=eff(before),
        valid=bool(check["ok"]),
        stats=p.stats,
        max_overlap_mm=check["max_overlap_mm"],
        wall_s=round(wall, 1),
        markers=[
            dict(n_sets=int(sum(n)), layers=int(v), length=p.cols[n].L, eff=p.util(n, p.cols[n].L))
            for n, v in y.items()
        ],
    )
    if os.environ.get("BENCH_KEEP"):
        row["result"] = res
    rows.append(row)
    open(out, "a").write(json.dumps(row) + "\n")
    print(
        f"{name:20s} {100 * row['eff_before']:.2f} -> {100 * row['eff']:.2f} %  {after / 1000:8.2f} m  {len(y)} markers  {wall:.0f} s  {'valid' if row['valid'] else 'INVALID'}",
        flush=True,
    )
print(
    f"pooled {100 * sum(r['kit_area'] for r in rows) / sum(r['fabric_area'] for r in rows):.2f} %, {len(rows)} orders, {sum(not r['valid'] for r in rows)} invalid"
)
