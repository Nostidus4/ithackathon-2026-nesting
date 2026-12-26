"""#123: old and new endgame from the same state. The search runs once per order and seed; every arm then gets a copy of its markers and the same time
for its endgame, one after the other on the same cores. So the luck of the search cancels out, unlike in two whole runs.
  python experiments/f48_fork.py OUT.jsonl --orders 9968,228 --seeds 0 --budget 600 [--arms '{"base":0,"swap":0.4}'] [--limits JSON] [--procs 16]
  python experiments/f48_fork.py report OUT.jsonl [MORE.jsonl]
Arms: 0 = the endgame of main, a number = end_swap.py with that share (mqngyn), "ours" = endgame_swap.py, "look" = 40 % endgame, then lookahead.py (#120).
Resumable: finished (order, seed) pairs are skipped. eff: fabric efficiency of the best plan with whole layers, before the final shortening."""
import argparse, copy, json, os, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
from server import end_swap, endgame, endgame_swap, lookahead, planner as PL
from server.core import Order, max_overlap, to_placements

DATA = Path(__file__).resolve().parents[1] / "data"; ARMS = {"base": 0, "swap": .4}


def result(p):
    """Efficiency of the plan; quantities, overlap, width, turns and limits are checked again."""
    y = p.ilp(p.usable()); F = sum(v * p.cols[n].L for n, v in y.items()); ok = bool((sum(np.array(n) * v for n, v in y.items()) == p.q).all()); worst = 0.0
    for n in y:
        c = p.cols[n]; it = p.items(n, c.flips); pl = to_placements(it, c.placed); worst = max(worst, *max_overlap(pl, p.o.W)); L = max(x for q in pl for x, _ in q["vertices"])
        ok &= len(pl) == sum(len(t.slots) for t in it) and abs(L - c.L) < 1e-6 and all(int(round(r)) % 360 in [int(round(a)) % 360 for a in it[int(i)].angles] for i, r, *_ in c.placed) and c.L <= (p.lim["max_length"] or 1e18) + 1e-6
    return {"eff": 100 * p.total_area / (F * p.o.W), "fabric": F, "valid": bool(ok and worst <= .01), "overlap": worst, "plan": [[list(map(int, n)), int(v), round(p.cols[n].L, 2)] for n, v in y.items()]}


def one(name, seed, a):
    o = Order.parse(json.loads((DATA / f"{name}.json").read_text(encoding="utf-8")), name); p = PL.Planner(o, a.mode, a.limits, budget=a.budget, seed=seed, procs=a.procs); real = endgame.run; rows = {}
    def fork(p, seconds):
        endgame.run = real; start = result(p); cols = p.cols; keep = {k: getattr(p, k) for k in ("jobs", "best_u")}; stats = dict(p.stats); names = list(a.arms); k = (seed + a.orders.index(name)) % len(names)
        for arm in names[k:] + names[:k]:
            p.cols = {n: copy.copy(c) for n, c in cols.items()}; p.stats = dict(stats); p.last_err = ""; p.end_new = set(); [setattr(p, *kv) for kv in keep.items()]
            t = time.time(); p.t0 = t - (p.budget - seconds); share = a.arms[arm]
            if share == "ours": p.cfg = {"end_swap_a": .35, "end_swap_c": .25, "end_swap_rounds": 2}; endgame_swap.run(p, seconds)
            elif share == "fill": PL.CFG["end_fill"] = 1; real(p, seconds); PL.CFG["end_fill"] = 0
            elif share == "look": real(p, seconds * .4); lookahead.run(p, p.left())
            elif share: end_swap.run(p, seconds, share)
            else: real(p, seconds)
            wall = time.time() - t; res = result(p)
            if os.environ.get("FORK_MARKERS"):                   # every marker of every arm, for the records (refine.py merge)
                with open(os.environ["FORK_MARKERS"], "a") as f: [f.write(json.dumps(dict(dataset=name, mode="free", n=n, flips=(), L=c.L, placed=c.placed), default=float) + "\n") for n, c in p.usable().items() if p.mode == "free" and not any(c.flips)]
            p.stats["end_new_used"] = sum(tuple(n) in p.end_new for n, *_ in res["plan"]); rows[arm] = {**res, "wall": round(wall, 2), "err": p.last_err, "stats": {k: v for k, v in p.stats.items() if k.startswith(("end", "look"))}}
        rows["start"] = start; rows["seconds"] = round(seconds, 2)
    endgame.run = fork
    try: p.run()
    finally: endgame.run = real
    return rows


def report(files):
    R = {}
    for f in files:
        for l in open(f, encoding="utf-8"): r = json.loads(l); R[r["order"], r["seed"]] = r
    arms = [k for k in next(iter(R.values()))["arms"] if k != "base"]; O = sorted({k[0] for k in R}); rng = np.random.default_rng(0)
    print("order              seed  start   base   " + "   ".join(arms))
    for k in sorted(R): r = R[k]; print(f"{k[0]:18s} {k[1]:4d} {r['start']['eff']:6.2f} {r['base']['eff']:6.2f}  " + "  ".join(f"{r[m]['eff']:6.2f} ({r[m]['eff'] - r['base']['eff']:+.2f}) new {r[m]['stats'].get('end_new', 0)}, in plan {r[m]['stats'].get('end_new_used', 0)}" for m in arms))
    for m in arms:
        d = {o: np.mean([r[m]["eff"] - r["base"]["eff"] for k, r in R.items() if k[0] == o]) for o in O}; v = np.array(list(d.values())); b = rng.choice(v, (20000, len(v))).mean(1); x = [r[m]["eff"] - r["base"]["eff"] for r in R.values()]
        print(f"{m} - base: {v.mean():+.3f} points, 95 % interval of the orders [{np.percentile(b, 2.5):+.3f}, {np.percentile(b, 97.5):+.3f}], better in {sum(t > .005 for t in x)}, worse in {sum(t < -.005 for t in x)} of {len(x)}; invalid {sum(not r[q]['valid'] for r in R.values() for q in (m, 'base'))}, late {sum(r[q]['wall'] > r['seconds'] for r in R.values() for q in (m, 'base'))}; errors {sorted({r[m]['err'][:80] for r in R.values() if r[m]['err']})}")


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2:]); sys.exit()
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); q.add_argument("out"); q.add_argument("--orders", type=lambda s: s.split(","), required=True); q.add_argument("--seeds", default="0"); q.add_argument("--budget", type=float, default=600)
    q.add_argument("--arms", type=json.loads, default=ARMS); q.add_argument("--limits", type=json.loads, default={}); q.add_argument("--mode", default="free"); q.add_argument("--procs", type=int, default=int(os.environ.get("SOLVER_PROCS", 8))); a = q.parse_args()
    done = {(r["order"], r["seed"]) for l in (open(a.out, encoding="utf-8") if os.path.exists(a.out) else []) for r in [json.loads(l)]}; os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    for s in map(int, a.seeds.split(",")):
        for n in a.orders:
            if (n, s) in done: continue
            r = {"order": n, "seed": s, "budget": a.budget, "limits": a.limits, "mode": a.mode, "procs": a.procs, "arms": a.arms, **one(n, s, a)}
            with open(a.out, "a", encoding="utf-8") as f: f.write(json.dumps(r) + "\n")
            print(time.strftime("%H:%M:%S"), n, s, {k: (round(v["eff"], 3), v["valid"], v.get("wall")) for k, v in r.items() if isinstance(v, dict) and "eff" in v}, flush=True)
