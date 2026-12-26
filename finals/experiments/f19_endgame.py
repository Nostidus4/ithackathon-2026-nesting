"""F19 follow-up (#79): does the planner pay for an endgame (markers one after another, all cores as engine workers)? Same total time per arm.
  python experiments/f19_endgame.py OUT.jsonl --seeds 0 --budget 300 --cores 4 --orders ...   arms: plain planner, endgame 25 %, endgame 40 %
Adapted from the Modal script endg.py (8 cores) for `cores` cores: planner gets budget - polish - endgame, endgame runs markers sequentially with W=cores workers
(time share ~ (layers x length)^0.7), then polish_columns; plan fabric = sum(layers x length), validated by server/validate.py. Arm order is rotated per (order, seed)."""
import sys, json, time, os, argparse
sys.path.insert(0, '.')
from server.core import Order, MarkerRun, to_placements
from server.planner import Planner
from server.polish import polish_columns
from server.validate import validate


def one(name, budget, seed, frac, cores):
    raw = json.load(open(f"data/{name}.json")); o = Order.parse(raw, name); t0 = time.time(); pol = min(12, .08 * budget); E = frac * budget
    p = Planner(o, "free", {}, budget=budget - pol - E, seed=seed, procs=cores); p.run()
    fab = lambda y: sum(p.cols[n].L * v for n, v in y.items()); y = p.ilp(p.usable()); f0 = fab(y); gains = []
    if frac:
        end = t0 + budget - pol; todo = sorted(y, key=lambda n: -p.cols[n].L * y[n]); wt = {n: (p.cols[n].L * y[n]) ** .7 for n in todo}
        for k, n in enumerate(todo):
            rest = sum(wt[m] for m in todo[k:]); T = max(2., min((end - time.time()) * wt[n] / rest, end - time.time() - .3)); c = p.cols[n]; L0 = c.L
            r = MarkerRun(o, p.items(n, c.flips), T, seed * 31 + 5 + k, cores, .2, {"strip_width": c.L + .05, "items": p.shifted(c)}).run()
            if r: p.accept(n, c.flips, r[1])
            gains.append((list(n), y[n], round(T, 1), round(100 * (1 - p.cols[n].L / L0), 3)))
        y = p.ilp(p.usable())
    f1 = fab(y); polish_columns(p, list(y), min(8., max(2., budget - (time.time() - t0) - 2))); y = p.ilp(p.usable()); f2 = fab(y); res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]}); res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    wall = time.time() - t0; ck = validate(raw, res, "free", {}); e = lambda f: p.total_area / (f * o.W)
    return dict(dataset=name, seed=seed, budget=budget, frac=frac, cores=cores, eff_plan=e(f0), eff_end=e(f1), eff=e(f2), fabric=f2, valid=bool(ck["ok"]), wall_s=round(wall, 1), gains=gains, machine=os.uname().nodename)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--seeds", default="0"); ap.add_argument("--budget", type=float, default=300); ap.add_argument("--cores", type=int, default=4)
    ap.add_argument("--orders", default="228,Z80252,44720,232161,282626,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE"); ap.add_argument("--fracs", default="0,.25,.4"); a = ap.parse_args()
    fr = [float(x) for x in a.fracs.split(",")]; done = set()
    if os.path.exists(a.out): done = {(d["dataset"], d["seed"], d["frac"]) for d in map(json.loads, open(a.out))}
    for sd in [int(x) for x in a.seeds.split(",")]:
        for i, nm in enumerate(a.orders.split(",")):
            k = (i + sd) % len(fr)
            for f in fr[k:] + fr[:k]:
                if (nm, sd, f) in done: continue
                r = one(nm, a.budget, sd, f, a.cores); open(a.out, "a").write(json.dumps(r) + "\n"); print(nm, sd, f, round(r["eff"], 4), r["valid"], r["wall_s"], flush=True)


def analyze(path):
    import numpy as np
    rows = [json.loads(l) for l in open(path)]; by = {}
    for r in rows: by.setdefault((r["dataset"], r["seed"]), {})[r["frac"]] = r
    print("runs", len(rows), "valid", sum(r["valid"] for r in rows))
    rng = np.random.RandomState(0)
    for f in (.25, .4):
        d = {}
        for (nm, sd), v in by.items():
            if 0 in v and f in v: d.setdefault(nm, []).append((v[0]["fabric"] - v[f]["fabric"]) / v[0]["fabric"] * 100)   # positive = endgame saves fabric
        m = np.array([np.mean(x) for x in d.values()]); bs = [rng.choice(m, len(m)).mean() for _ in range(10000)]
        print(f"endgame {f}: fabric saved vs plain {m.mean():+.3f}% CI95 [{np.percentile(bs, 2.5):+.3f}, {np.percentile(bs, 97.5):+.3f}] wins {(m > 1e-4).sum()} losses {(m < -1e-4).sum()} n={len(m)}")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "analyze": analyze(sys.argv[2])
    else: main()
