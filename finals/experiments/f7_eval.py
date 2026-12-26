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
    elif kind == "P":                                                            # engine, then SLP on its result (paired)
        p = cont(o, items, placed, L0, T, seed) or placed; Le = exact(o, items, p)[0]; t1 = time.time()
        p, _, _ = polish.slp(items, p, o.W, seconds=T / 2); L, ov, out, pl = exact(o, items, p)
        return f, "P", seed, Le, L, ov, out, time.time() - t1, [list(x) for x in p]
    elif kind == "N":                                                            # SLP then ruin-and-recreate
        p, _, _ = polish.slp(items, placed, o.W, seconds=T / 4); ts = time.time() - t0
        items2, p2, L2, *_ = polish.lns(o, items, p, max(1.0, T - ts), seed=seed, shrink=.002)
        if p2 and exact(o, items2, p2)[0] < exact(o, items, p)[0]: items, p = items2, p2
    else:
        p, _, _ = polish.slp(items, placed, o.W, seconds=T / 2)
        ts = time.time() - t0
        if kind == "H": p = cont(o, items, p, exact(o, items, p)[0], max(1.0, T - ts), seed) or p
    L, ov, out, pl = exact(o, items, p)
    if L > L0 or ov > .006 or out > .006: L, p = L0, placed                      # never worse than the input
    return f, kind, seed, L0, L, ov, out, time.time() - t0, [list(x) for x in p]

files = sorted(glob.glob(f"{D}/m*.json")); jobs = [(f, k, s) for f in files for k in "EPN" for s in range(SEEDS)]
with ThreadPoolExecutor(PROCS) as ex: res = list(ex.map(job, jobs))
rows = {}
for f, k, s, L0, L, ov, out, dt, p in res:
    r = rows.setdefault(os.path.basename(f), {"L0": L0}); r.setdefault(k, []).append(L); r.setdefault("t" + k, []).append(round(dt, 1)); r.setdefault("ov" + k, []).append(max(ov, out))
    if k == "P": r.setdefault("Pre", []).append(L0)
json.dump(rows, open(OUT, "w"), indent=1)
print(f"{'marker':28s}{'E best':>9s}{'P best':>9s}{'N best':>9s}{'E mean':>9s}{'P mean':>9s}{'N mean':>9s} {'P-vs-E':>8s}{'N-vs-E':>8s}{'SLP gain on E (mean,%)':>24s}")
sm = {k: 0 for k in ("Eb Pb Nb Em Pm Nm".split())}; g = []
for n, r in rows.items():
    v = {"Eb": min(r["E"]), "Pb": min(r["P"]), "Nb": min(r["N"]), "Em": sum(r["E"]) / len(r["E"]), "Pm": sum(r["P"]) / len(r["P"]), "Nm": sum(r["N"]) / len(r["N"])}
    for k in sm: sm[k] += v[k]
    gg = 100 * sum((a - b) / a for a, b in zip(r["Pre"], r["P"])) / len(r["P"]); g.append(gg)
    print(f"{n:28s}{v['Eb']:9.1f}{v['Pb']:9.1f}{v['Nb']:9.1f}{v['Em']:9.1f}{v['Pm']:9.1f}{v['Nm']:9.1f} {100*(v['Eb']-v['Pb'])/v['Eb']:+8.3f}{100*(v['Eb']-v['Nb'])/v['Eb']:+8.3f}{gg:24.3f}")
print("TOTAL", {k: round(v, 1) for k, v in sm.items()}, "P vs E best %+.3f%%  mean %+.3f%% | N vs E best %+.3f%% mean %+.3f%% | mean paired SLP gain after engine %.3f%%" % (
    100*(sm["Eb"]-sm["Pb"])/sm["Eb"], 100*(sm["Em"]-sm["Pm"])/sm["Em"], 100*(sm["Eb"]-sm["Nb"])/sm["Eb"], 100*(sm["Em"]-sm["Nm"])/sm["Em"], sum(g)/len(g)))
