"""Resumable paired engine test for a shared machine: python experiments/e3_hold.py SPEC.json STATE.json [HOLD_SECONDS=170]
Each call takes the machine lock, runs pending jobs (8 in parallel) until HOLD_SECONDS are used up, saves STATE, releases the lock.
SPEC: {"conds":{name:{"env":{},"efw":.4,"kinds":["fresh"|"merge"]}}, "datasets", "mixes":[[n*4,T]], "merges":[[na*4,nb*4,Tprep,T]], "seeds", "mode"}
Conds list is [default, variant...]; a pair is only summarised when all its conds finished. Load average is recorded per job."""
import sys, json, os, fcntl, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from e3_engine import *  # noqa  (run, summarize helpers use server.core)
sys.path.insert(0, 'experiments')

spec = json.load(open(sys.argv[1])); sp = sys.argv[2]; HOLD = float(sys.argv[3]) if len(sys.argv) > 3 else 170
conds = spec["conds"]; names = list(conds); mode = spec.get("mode", "free")
st = json.load(open(sp)) if os.path.exists(sp) else {"res": {}, "warm": {}}
data = {d: Order.parse(json.load(open(f"data/{d}.json")), d) for d in spec["datasets"]}
f = open("/tmp/finals_bench.lock", "w"); print("waiting for lock", file=sys.stderr, flush=True); fcntl.flock(f, fcntl.LOCK_EX)
t0 = time.time(); left = lambda: HOLD - (time.time() - t0)

def prep(m):
    d, na, nb, Tp, T, sd = m; o = data[d]; cols = []
    for n in (na, nb):
        L, placed, _ = run(o, build_items(o, dict(zip(o.sizes, n)), mode), Tp, sd, .5, None, {})
        c = Column(tuple(n)); c.L, c.placed = L, placed; cols.append(c)
    if not all(c.L for c in cols): return m, False
    return m, Planner(o, mode, budget=100).concat(*cols)[1]
merges = [(d, tuple(m[:4]), tuple(m[4:8]), m[8], m[9], sd) for d in spec["datasets"] for m in spec.get("merges", []) for sd in spec["seeds"]]
wk = lambda m: f"{m[0]}|{m[1]}|{m[2]}|{m[3]}|{m[5]}"
todo = [m for m in merges if wk(m) not in st["warm"] and left() > 2 * m[3] + 5]
with ThreadPoolExecutor(8) as ex:
    for m, w in ex.map(prep, todo): st["warm"][wk(m)] = w

jobs = []   # (key, fn args)
for d in spec["datasets"]:
    for s in spec["seeds"]:
        for *n, T in spec.get("mixes", []):
            for c in names:
                if "fresh" in conds[c].get("kinds", ["fresh", "merge"]): jobs.append((f"fresh|{d}|{n}|{T}|{s}|{c}", d, tuple(n), T, s, c, None))
        for m in spec.get("merges", []):
            mm = (d, tuple(m[:4]), tuple(m[4:8]), m[8], m[9], s); w = st["warm"].get(wk(mm))
            if w:
                for c in names:
                    if "merge" in conds[c].get("kinds", ["fresh", "merge"]): jobs.append((f"merge|{d}|{list(mm[1])}+{list(mm[2])}|{m[9]}|{s}|{c}", d, tuple(x + y for x, y in zip(mm[1], mm[2])), m[9], s, c, w))
jobs = [j for j in jobs if j[0] not in st["res"]]
def go(j):
    key, d, n, T, s, c, w = j
    if left() < T + 6: return key, None
    o = data[d]; cd = conds[c]; la = os.getloadavg()[0]
    L, _, _ = run(o, build_items(o, dict(zip(o.sizes, n)), mode), T, s, cd.get("ef", .5) if w is None else cd.get("efw", .4), None, cd.get("env", {}), w)
    return key, {"L": L, "load": round(la)}
with ThreadPoolExecutor(8) as ex:
    for key, r in ex.map(go, jobs):
        if r: st["res"][key] = r
json.dump(st, open(sp, "w"))
print(f"hold done {time.time()-t0:.0f}s, pending {len([j for j in jobs if j[0] not in st['res']])} jobs, load {os.getloadavg()[0]:.0f}", flush=True)

import statistics as S
by = {}
for k, r in st["res"].items():
    kind, d, n, T, s, c = k.split("|"); by.setdefault((kind, d, n, T, s), {})[c] = r["L"]
for c in names[1:]:
    for kind in ("fresh", "merge"):
        dd = [100 * (v[c] / v[names[0]] - 1) for k, v in by.items() if k[0] == kind and v.get(c) and v.get(names[0])]
        if dd: print(f"{c:10s} {kind:5s} n={len(dd)} dL% {S.mean(dd):+.3f} se {S.pstdev(dd)/len(dd)**.5:.3f} win {sum(x<0 for x in dd)} loss {sum(x>0 for x in dd)}")
