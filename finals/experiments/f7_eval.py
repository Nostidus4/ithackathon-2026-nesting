"""Polish vs. engine continuation on finished markers.
python experiments/f7_eval.py MARKERDIR OUT.json T procs seeds
For each marker: E = engine warm start for T s per seed; S = SLP only; H = SLP (counted in T) then engine for the rest. Best over seeds."""
import sys, json, glob, os, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from server.core import *
from server import polish
from server.validate import validate
D, OUT, T, PROCS, SEEDS = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
MODE = os.environ.get("POLISH_MODE", "slp")

def warm_of(items, placed, L):
    pl = to_placements(items, placed, shift=False); x0 = min(x for q in pl for x, _ in q["vertices"])
    return {"strip_width": L + .05, "items": [(int(i), r, x - x0 + .01, y) for i, r, x, y in placed]}

def exact(o, items, placed):
    pl = to_placements(items, placed); ov, out = max_overlap(pl, o.W); return length(pl), ov, out, pl

def cont(o, items, placed, L, secs, seed):
    r = MarkerRun(o, items, secs, seed=seed, workers=1, explore_frac=.4, warm=warm_of(items, placed, L)).run()
    return r[1] if r else None

def job(args):
    f, kind, seed = args
    m = json.load(open(f)); o = Order.parse(json.load(open(f"data/{m['name']}.json")), m['name']); items = build_items(o, m['counts'], "free")
    placed = [tuple(x) for x in m['placed']]; L0, *_ = exact(o, items, placed); t0 = time.time()
    if kind == "E": p = cont(o, items, placed, L0, T, seed) or placed
    else:
        p, _, _ = polish.slp(items, placed, o.W, seconds=T / 2)
        ts = time.time() - t0
        if kind == "H": p = cont(o, items, p, exact(o, items, p)[0], max(1.0, T - ts), seed) or p
    L, ov, out, pl = exact(o, items, p)
    if L > L0 or ov > .006 or out > .006: L, p = L0, placed                      # never worse than the input
    return f, kind, seed, L0, L, ov, out, time.time() - t0, [list(x) for x in p]

files = sorted(glob.glob(f"{D}/m*.json")); jobs = [(f, "S", 0) for f in files] + [(f, k, s) for f in files for k in "EH" for s in range(SEEDS)]
with ThreadPoolExecutor(PROCS) as ex: res = list(ex.map(job, jobs))
rows = {}
for f, k, s, L0, L, ov, out, dt, p in res:
    r = rows.setdefault(os.path.basename(f), {"L0": L0}); r.setdefault(k, []).append(L); r.setdefault("t" + k, []).append(round(dt, 1)); r.setdefault("ov" + k, []).append(ov)
json.dump(rows, open(OUT, "w"), indent=1)
print(f"{'marker':28s}{'L0':>9s}{'S':>9s}{'E best':>9s}{'H best':>9s}{'E mean':>9s}{'H mean':>9s}  H-vs-E(best,%)")
sums = {k: 0 for k in "L0 S Eb Hb Em Hm".split()}
for n, r in rows.items():
    Eb, Hb, Em, Hm = min(r["E"]), min(r["H"]), sum(r["E"]) / len(r["E"]), sum(r["H"]) / len(r["H"]); S = r["S"][0]
    for k, v in zip(sums, (r["L0"], S, Eb, Hb, Em, Hm)): sums[k] += v
    print(f"{n:28s}{r['L0']:9.1f}{S:9.1f}{Eb:9.1f}{Hb:9.1f}{Em:9.1f}{Hm:9.1f}  {100*(Eb-Hb)/Eb:+.3f}")
print("TOTAL", {k: round(v, 1) for k, v in sums.items()}, "H vs E best %+.3f%%  mean %+.3f%%  S vs L0 %+.3f%%" % (100*(sums["Eb"]-sums["Hb"])/sums["Eb"], 100*(sums["Em"]-sums["Hm"])/sums["Em"], 100*(sums["L0"]-sums["S"])/sums["L0"]))
