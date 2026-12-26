"""F48 paired test of the endgame: both endgames start from the same saved state (all columns at the start of the endgame) and get the same seconds.

  python experiments/endswap_ab.py state ORDER SEED SEARCH_S OUTDIR          # search phase only (no endgame), columns pickled
  python experiments/endswap_ab.py arm ORDER SEED ARM ENDGAME_S OUTDIR LOG   # ARM = base | swap ; one JSON line appended to LOG
Threads: PROCS (default 6) engine threads in both arms, endgame.WORKERS threads per marker (default 3, so two lanes).
"""
import json, os, pickle, sys, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from server import endgame, endgame_swap
from server.core import to_placements, max_overlap
from server.planner import CFG, Column, Planner
from record import load

PROCS = int(os.environ.get("E_PROCS", 6)); CFG.update(end_swap_a=float(os.environ.get("E_A", .35)), end_swap_c=float(os.environ.get("E_C", .25)), end_swap_rounds=int(os.environ.get("E_ROUNDS", 2))); endgame.WORKERS = int(os.environ.get("E_WORKERS", 3))


def plan_of(p, limit=10.):
    y = p.ilp(p.usable(), limit=limit, retry=False) or p.ilp(p.usable(), limit=30.); F = sum(v * p.cols[n].L for n, v in y.items())
    return y, 100 * p.total_area / (F * p.o.W)


def state(name, seed, search_s, out):
    raw, o = load(name); p = Planner(o, "free", {}, budget=search_s, procs=PROCS, seed=seed, end_share=0.0); t = time.time(); p.run()
    y, eff = plan_of(p); os.makedirs(out, exist_ok=True)
    pickle.dump({n: (c.L, c.flips, c.placed, c.runs, c.seconds) for n, c in p.cols.items() if c.placed}, open(f"{out}/{name}_{seed}.pkl", "wb"))
    print(json.dumps(dict(state=name, seed=seed, eff=round(eff, 3), cols=len(p.usable()), wall=round(time.time() - t, 1), stats=p.stats)), flush=True)


def arm(name, seed, kind, secs, out, log):
    raw, o = load(name); p = Planner(o, "free", {}, budget=secs, procs=PROCS, seed=seed, end_share=0.0)
    for n, (L, fl, placed, runs, sec) in pickle.load(open(f"{out}/{name}_{seed}.pkl", "rb")).items(): p.cols[n] = Column(n, L, fl, placed, runs, sec)
    p.ending = True; p.t0 = time.time(); p.jobs = 1000 * seed; _, eff0 = plan_of(p); t = time.time(); info = None
    if kind == "swap": CFG["end_swap"] = 1; info = endgame_swap.run(p, secs)
    else: endgame.run(p, secs)
    wall = time.time() - t; y, eff = plan_of(p); ok = True; worst = 0.0
    for n in y:
        c = p.cols[n]; pl = to_placements(p.items(n, c.flips), c.placed); ov, outside = max_overlap(pl, o.W); worst = max(worst, ov, outside)
        ok &= ov <= .01 and outside <= .01
    for i, s in enumerate(p.S): ok &= sum(n[i] * v for n, v in y.items()) == o.order[s]
    org = (info or {}).get("origin", {}); inplan = {str(n): org[n] for n in y if n in org}
    row = dict(order=name, seed=seed, arm=kind, eff0=round(eff0, 3), eff=round(eff, 3), wall=round(wall, 1), secs=secs, valid=bool(ok), worst_mm=round(worst, 5), plan=len(y), inplan_new=inplan,
               info={k: v for k, v in (info or {}).items() if k != "origin"}, err=p.last_err[:100])
    open(log, "a").write(json.dumps(row) + "\n"); print(json.dumps(row), flush=True)


if __name__ == "__main__":
    c = sys.argv[1]
    if c == "state": state(sys.argv[2], int(sys.argv[3]), float(sys.argv[4]), sys.argv[5])
    else: arm(sys.argv[2], int(sys.argv[3]), sys.argv[4], float(sys.argv[5]), sys.argv[6], sys.argv[7])
