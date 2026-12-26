"""F54 (#126), second test: every arm keeps the start layout when its own is worse. Same wall seconds, one thread, from the layout after 240 s.
cont = go on compressing; fill = holes filled at once (d = 1 %); fresh = a new nest from nothing; shake = the start again with much exploration.
  python experiments/f54_keep.py run OUT ORDER SEED [SECS] [PRE]     the three markers of 4-10 sets with the most fabric, side by side
  python experiments/f54_keep.py report OUT"""
import gzip, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np
from server.core import build_items
from record import frame, load
from turned import check, usual
from f54_fill import fill_arm, split, area
def one(a):
    name, o, n, rec, seed, T, pre = a; it = build_items(o, dict(zip(o.sizes, n)), "free"); small = split(it); A = sum(area([list(p) for p in t.piece["vertices"]]) * len(t.slots) for t in it)
    s = usual(o, n, pre / 4, seed); st = usual(o, n, pre * 3 / 4, seed + 1, s, .2) or s; L0, ok0 = check(o, n, st); out = {}; raw = {}; secs = {}
    for k, f in (("cont", lambda: usual(o, n, T, seed + 7, st, .2)), ("fill", lambda: fill_arm(o, n, it, small, st, 1., T, seed + 11)[0]), ("fresh", lambda: usual(o, n, T, seed + 13)), ("shake", lambda: usual(o, n, T, seed + 17, st, .7))):
        t = time.time(); r = f(); secs[k] = round(time.time() - t, 1); L, ok = check(o, n, r) if r else (9e9, True); raw[k] = [L, bool(ok)]; out[k] = min(L0, L) if ok else L0
    return dict(dataset=name, n=n, seed=seed, record=rec, start=L0, start_ok=bool(ok0), density=100 * A / (o.W * L0), arms=out, raw=raw, secs=secs)
def report(f):
    R = [json.loads(l) for l in open(f)]; rng = np.random.default_rng(0); g = {}
    for r in R: g.setdefault((r["dataset"], r["seed"] // 1000), []).append(r)
    loose = [min(v, key=lambda r: r["density"]) for v in g.values()]; print("runs", len(R), "invalid", sum(not x[1] for r in R for x in r["raw"].values()), "secs", {k: round(np.mean([r["secs"][k] for r in R]), 1) for k in R[0]["secs"]})
    for nm, Q in (("all", R), ("loosest marker", loose)):
        for a, b in (("fill", "cont"), ("fill", "fresh"), ("fill", "shake"), ("fresh", "cont"), ("shake", "cont")):
            D = {}
            for r in Q: D.setdefault(r["dataset"], []).append(100 * (r["arms"][b] / r["arms"][a] - 1))
            v = np.array([np.mean(x) for x in D.values()]); q = np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5)); s = [x for y in D.values() for x in y]
            print(f"{nm:15s} {a} - {b}: {v.mean():+.3f} % [{q[0]:+.3f}, {q[1]:+.3f}] better {sum(x > 1e-3 for x in s)} worse {sum(x < -1e-3 for x in s)} of {len(s)}", {k: round(float(np.mean(x)), 2) for k, x in D.items()})
if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2]); sys.exit()
    out, name, seed = sys.argv[2], sys.argv[3], int(sys.argv[4]); T = float(sys.argv[5]) if len(sys.argv) > 5 else 120.; pre = float(sys.argv[6]) if len(sys.argv) > 6 else 240.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); _, o = load(name); fr = frame(o, json.loads(gzip.open(os.path.join(root, "results/records", name + ".json.gz")).read()))
    J = [(name, o, n, c["L"], seed * 1000 + 10 * k, T, pre) for k, (n, c) in enumerate([x for x in sorted(fr.items(), key=lambda t: -t[1]["L"] * t[1]["v"]) if 4 <= sum(x[0]) <= 10][:3])]
    with ThreadPoolExecutor(3) as ex: R = list(ex.map(one, J))
    open(out, "a").write("".join(json.dumps(r, default=float) + "\n" for r in R))
