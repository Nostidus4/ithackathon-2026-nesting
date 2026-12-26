"""Paired engine A/B: python experiments/e3_engine.py SPEC.json OUT.json
SPEC = {"conds": {name: {"bin":path|null, "env":{..}, "ef":0.5, "efw":0.4}}, "datasets":[..], "mixes":[[n..,T]..],
        "seeds":[..], "kinds":["fresh","cont"], "mode":"free"}
Runs every (dataset, mix, seed, kind) task under every condition, 8 jobs in parallel (as in production), under the
machine lock. Layout lengths are exact (f64, core.to_placements) and refused when overlap > 0.006 mm.
'cont' = warm start from the first condition's fresh layout of the same task (needs 'fresh' in kinds)."""
import sys, json, os, subprocess, fcntl, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from server.core import *
from server.planner import Planner, Column
PAR = int(os.environ.get("KR_CPUS", 8))   # Kaggle: 4 cores, no lock needed (KR_CPUS set)
BASE = ENGINE


def run(o, items, T, seed, ef, binp, env, warm=None):
    job = {"instance": engine_instance(o, items), "seed": seed, "workers": 1, "explore": T * ef, "compress": T * (1 - ef),
           "warm": warm, "pinned": []}
    e = dict(os.environ); e.update({k: str(v) for k, v in env.items()})
    p = subprocess.Popen(["nice", "-n", "5", binp or BASE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=e)
    out, _ = p.communicate(json.dumps(job)); best = None; trace = []
    for line in out.splitlines():
        try: d = json.loads(line)
        except ValueError: continue
        best = d; trace.append((d["t"], d["w"]))
    if not best: return None, None, trace
    placed = [tuple(x) for x in best["items"]]
    pl = to_placements(items, placed); L = length(pl); ov, outside = max_overlap(pl, o.W)
    return (L if ov <= 0.006 and outside <= 0.006 else None), placed, trace


def main():
    spec = json.load(open(sys.argv[1])); conds = spec["conds"]; names = list(conds)
    data = {d: Order.parse(json.load(open(f"data/{d}.json")), d) for d in spec["datasets"]}
    tasks = []
    for d in spec["datasets"]:
        for *n, T in spec.get("mixes", []):
            for s in spec["seeds"]:
                for k in spec["kinds"]: tasks.append((d, tuple(n), T, s, k))
    if "KR_CPUS" not in os.environ:
        f = open("/tmp/finals_bench.lock", "w"); print("waiting for lock", file=sys.stderr); fcntl.flock(f, fcntl.LOCK_EX)
    res = {}
    warms = {}
    def prep(m):                      # warm start from the baseline engine's two fresh layouts, identical for all conditions
        d, na, nb, Tp, T, sd = m; o = data[d]; cols = []
        for n in (na, nb):
            it = build_items(o, dict(zip(o.sizes, n)), spec.get("mode", "free"))
            L, placed, _ = run(o, it, Tp, sd, .5, None, {})
            c = Column(tuple(n)); c.L, c.placed = L, placed; cols.append(c)
        if not all(c.L for c in cols): return m, None
        P = Planner(o, spec.get("mode", "free"), budget=100); fl, warm = P.concat(*cols)
        return m, warm
    merges = [(d, tuple(m[:4]), tuple(m[4:8]), m[8], m[9], sd) for d in spec["datasets"] for m in spec.get("merges", []) for sd in spec["seeds"]]
    t0 = time.time()
    if merges:
        with ThreadPoolExecutor(PAR) as ex:
            for m, w in ex.map(prep, merges): warms[(m[0], tuple(x + y for x, y in zip(m[1], m[2])), m[4], m[5])] = w
        print("prep done", round(time.time() - t0), "s", file=sys.stderr, flush=True)
        tasks += list(warms)
        tasks = [t for t in tasks if len(t) == 5] + [(d, n, T, sd, "merge") for (d, n, T, sd) in warms if warms[(d, n, T, sd)]]
    def job(a):
        (d, n, T, s, k), c = a; o = data[d]; cd = conds[c]
        items = build_items(o, dict(zip(o.sizes, n)), spec.get("mode", "free"))
        if k == "fresh":
            L, placed, tr = run(o, items, T, s, cd.get("ef", .5), cd.get("bin"), cd.get("env", {}))
            return a, L, placed, tr
        if k == "merge":
            L, placed, tr = run(o, items, T, s, cd.get("efw", .4), cd.get("bin"), cd.get("env", {}), warms[(d, n, T, s)])
            return a, L, placed, tr
        base = res[((d, n, T, s, "fresh"), names[0])]
        if not base[1]: return a, None, None, []
        Lb, pb = base[1], base[2]
        sh = min(x for q in to_placements(items, pb, shift=False) for x, _ in q["vertices"])
        warm = {"strip_width": Lb + .05, "items": [(int(i), r, x - sh + .01, y) for i, r, x, y in pb]}
        L, placed, tr = run(o, items, T, s + 1000, cd.get("efw", .4), cd.get("bin"), cd.get("env", {}), warm)
        return a, L, placed, tr
    for k in spec["kinds"] + (["merge"] if merges else []):                       # fresh before cont
        batch = [(t, c) for t in tasks if t[4] == k for c in names]
        with ThreadPoolExecutor(PAR) as ex:
            for a, L, placed, tr in ex.map(job, batch): res[(a[0], a[1])] = (a, L, placed, tr)
        print(k, "done", round(time.time() - t0), "s", file=sys.stderr, flush=True)
    out = [{"task": list(t), "cond": c, "L": v[1], "trace": v[3]} for (t, c), v in res.items()]
    json.dump(out, open(sys.argv[2], "w"))
    summarize(out, names)


def summarize(out, names):
    import statistics as st
    by = {}
    for r in out: by.setdefault(json.dumps(r["task"]), {})[r["cond"]] = r["L"]
    base = names[0]
    for c in names[1:]:
        for kind in sorted({json.loads(t)[4] for t in by}):
            for grp in ("all",) + tuple(sorted({sum(json.loads(t)[1]) for t in by})):
                d = [100 * (v[c] / v[base] - 1) for t, v in by.items() if json.loads(t)[4] == kind and (grp == "all" or sum(json.loads(t)[1]) == grp)
                     and v.get(c) and v.get(base)]
                if d: print(f"{c:22s} {kind:5s} sets={grp!s:4s} n={len(d):2d} dL% mean {st.mean(d):+.3f} sd {st.pstdev(d):.3f} win {sum(x<-1e-9 for x in d)} loss {sum(x>1e-9 for x in d)} invalid {sum(1 for v in by.values() if v.get(c) is None)}")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "x": pass
    else: main()
