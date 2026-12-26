"""F39 marker test: plain engine start against the rows constructor + engine (same total wall time, one thread each).
  python experiments/pair_f39.py ORDERS T SEEDS OUT.jsonl [THREADS]"""
import sys, os, json, gzip, time
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, ROOT + "/experiments"]
from concurrent.futures import ThreadPoolExecutor
import record, rows
from server.core import MarkerRun, build_items
from server.polish import _check, _polys
from server.planner import Planner, Column


def one(a):
    name, arm, sd, T, n, items, o, L0 = a; t0 = time.time(); extra = {}
    if arm in (0, 2): r = MarkerRun(o, items, T, sd, 1, .5 if arm == 0 else .3).run(); Q = r and r[1]     # arm 2: plain start with the same explore share as arm 1
    else:
        out, nc, tc = rows.construct(items, o.W, 4., sd); pl = out[0]; x0 = min(min(p[2] + 0 for p in pl), 0)
        # shift so the layout starts at x = 0.01 (placements are in the engine frame: translate by -(min x of the outlines))
        from server.core import to_placements
        pls = to_placements(items, pl, 1, shift=False); mx = min(x for q in pls for x, _ in q["vertices"]); Ls = max(x for q in pls for x, _ in q["vertices"]) - mx
        pl = [(i, d, x - mx + .01, y) for i, d, x, y in pl]; ov0 = max(_check(_polys(items, pl), o.W))
        extra = dict(start_L=Ls, start_overlap=ov0, construct_s=time.time() - t0, cands=nc)
        r = MarkerRun(o, items, max(5., T - (time.time() - t0)), sd, 1, .3, {"strip_width": Ls + .06, "items": pl}).run(); Q = r and r[1]
    ov = max(_check(_polys(items, Q), o.W)) if r else None
    return dict(order=name, arm=arm, seed=sd, T=T, L=r and r[0], L0=L0, overlap=ov, wall=time.time() - t0, **extra)


if __name__ == "__main__":
    names, T, seeds, out = sys.argv[1].split(","), float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; th = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    jobs = []
    for nm in names:
        raw, o = record.load(nm); fr = record.frame(o, json.loads(gzip.open(f"{ROOT}/results/records/{nm}.json.gz").read()))
        n, c = max(fr.items(), key=lambda t: t[1]["L"] * t[1]["v"]); items = build_items(o, dict(zip(o.sizes, n)), "free")
        jobs += [(nm, arm, sd, T, n, items, o, c["L"]) for sd in range(seeds) for arm in map(int, os.environ.get('ARMS', '0,1').split(','))]
    with ThreadPoolExecutor(th) as ex:
        for r in ex.map(one, jobs):
            open(out, "a").write(json.dumps(r) + "\n"); print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
