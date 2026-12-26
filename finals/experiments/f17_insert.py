"""F17 (#74): valid insertion after compression.   Run inside WSL/Linux, from finals/.
  python experiments/f17_insert.py --extract RUNDIR OUTDIR [PER_ORDER=2]   main markers of finished runs -> one file per marker
  python experiments/f17_insert.py --nfp OUTDIR [PROCS=8]                  no-fit polygons of each order, once (time is printed)
  python experiments/f17_insert.py --probe OUTDIR [PROCS=4]                step 0: is there room for relocated pieces?
  python experiments/with_lock.py python experiments/f17_insert.py --pair OUTDIR CACHE T SEEDS PROCS    step 1 (resumable)
  python experiments/f17_insert.py --report CACHE
Arms, same start layout and same T seconds on one core each:  E engine compresses on (T-3 s), then SLP (3 s)
                                                              I insertion with SLP inside (T)      S SLP only"""
import os
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[v] = "1"
import sys, json, glob, time, random, pickle
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0, '.')
from server.core import *
from server import polish, insert
NAMES_DIR = "data"; SLP_S = 3.0


def load(f):
    m = json.load(open(f)); o = Order.parse(json.load(open(f"{NAMES_DIR}/{m['name']}.json")), m["name"])
    return m, o, build_items(o, m["counts"], "free"), [tuple(p) for p in m["placed"]]


def extract(run, out, per=2):
    os.makedirs(out, exist_ok=True)
    for f in sorted(glob.glob(f"{run}/*__free__*.json")):
        name = os.path.basename(f).split("__")[0]; d = json.load(open(f)); o = Order.parse(json.load(open(f"{NAMES_DIR}/{name}.json")), name)
        plies = {m["marker_id"]: sum(s["plies"] if isinstance(s, dict) else s for s in m["spreads"]) for m in d["markers"]}
        by = {}
        for q in d["placements"]: by.setdefault(q["marker_id"], []).append(q)
        for mid in sorted(by, key=lambda m: -plies[m] * length(by[m]))[:per]:          # markers that use the most cloth
            pl = by[mid]; counts = {s: len({q["set_id"] for q in pl if q["size"] == s}) for s in o.sizes}; counts = {s: n for s, n in counts.items() if n}
            it = build_items(o, counts, "free"); idx = {(x.size, x.piece["id"]): k for k, x in enumerate(it)}; placed = []
            for q in pl:
                k = idx[q["size"], q["piece_id"]]; v = rot(it[k].piece["vertices"], q["rotation"])[0]
                placed.append((k, q["rotation"], q["vertices"][0][0] - v[0], q["vertices"][0][1] - v[1]))
            back = to_placements(it, placed); assert len(back) == sum(len(x.slots) for x in it) and abs(length(back) - length(pl)) < 1e-3, (name, mid)
            json.dump({"name": name, "marker": mid, "counts": counts, "plies": plies[mid], "placed": placed}, open(f"{out}/{name}_m{mid}.json", "w"))
            print(f"{name:20s} marker {mid} {counts} plies {plies[mid]} L {length(pl):.1f} pieces {len(placed)}")


def table(f, name):
    p = f"{os.path.dirname(f)}/nfp/{name}.pkl"
    if not os.path.exists(p): sys.exit(f"missing {p}: run --nfp first")
    return pickle.load(open(p, "rb"))                             # written by --nfp on this machine


def nfp(d, procs=8):
    os.makedirs(f"{d}/nfp", exist_ok=True)
    for name in sorted({json.load(open(f))["name"] for f in glob.glob(f"{d}/*.json")}):
        o = Order.parse(json.load(open(f"{NAMES_DIR}/{name}.json")), name); t = time.time()
        x = insert.nfp_table(build_items(o, {s: 1 for s in o.sizes}, "free"), procs); pickle.dump(x, open(f"{d}/nfp/{name}.pkl", "wb"))
        print(f"{name:20s} {len(x)} NFPs, {time.time() - t:.1f} s on {procs} processes", flush=True)


def probe1(f):
    m, o, it, placed = load(f); return os.path.basename(f)[:-5], insert.probe(it, placed, o.W, table=table(f, m["name"]))


def job(a):
    f, seed, arm, T, dst = a
    m, o, it, placed = load(f); L0 = length(to_placements(it, placed)); st = {}; tb = table(f, m['name']) if arm == 'I' else None; t = time.time()
    if arm == "I": P, _, st = insert.insert(it, placed, o.W, T, seed=seed, table=tb)
    else:
        P = placed
        if arm == "E":
            x0 = min(x for q in to_placements(it, placed, shift=False) for x, _ in q["vertices"])
            w = {"strip_width": L0 + .05, "items": [(int(i), float(r), x - x0 + .01, y) for i, r, x, y in placed]}
            r = MarkerRun(o, it, T - SLP_S, seed=seed, workers=1, explore_frac=.4, warm=w).run()
            if r and length(to_placements(it, r[1])) < L0: P = r[1]
        P, _, _ = polish.slp(it, P, o.W, seconds=SLP_S)
    e = to_placements(it, P); ov, out = max_overlap(e, o.W); L = length(e)
    r = {"marker": os.path.basename(f)[:-5], "seed": seed, "arm": arm, "T": T, "L0": L0, "L": L, "ov": max(ov, out), "wall": time.time() - t, "load": os.getloadavg()[0], "st": st}
    json.dump(r, open(dst + ".tmp", "w")); os.replace(dst + ".tmp", dst); return r


def pair(d, cache, T, seeds, procs):
    os.makedirs(cache, exist_ok=True); todo = []
    for s in range(seeds):
        for f in sorted(glob.glob(f"{d}/*.json")):
            for arm in "EIS" if s == 0 else "EI":                                     # S does not depend on the seed
                dst = f"{cache}/{os.path.basename(f)[:-5]}_{arm}_s{s}.json"
                if not os.path.exists(dst): todo.append((f, s, arm, T, dst))
    print(f"{len(todo)} jobs, about {sum(3 if j[2] == 'S' else T for j in todo) / procs / 60:.0f} min", flush=True)
    with ProcessPoolExecutor(procs) as ex:
        for r in ex.map(job, todo): print(f"{r['marker']:26s} {r['arm']} s{r['seed']} {r['L0']:.1f} -> {r['L']:.1f} ({100*(1-r['L']/r['L0']):+.3f}%) ov {r['ov']:.4f}", flush=True)


def report(cache):
    rs = [json.load(open(f)) for f in sorted(glob.glob(f"{cache}/*.json"))]
    if len({r["T"] for r in rs}) != 1: sys.exit("runs with different T (or none) in this directory")
    k = {(r["marker"], r["seed"], r["arm"]): r for r in rs}; mean = lambda v: sum(v) / len(v); g = lambda r: 100 * (1 - r["L"] / r["L0"]); d = {}
    print(f"shortening in % of the start length\n{'marker':26s}{'L0':>9s}{'S':>8s}{'E':>8s}{'I':>8s}{'I-E':>8s}{'pairs':>6s}")
    for m in sorted({r["marker"] for r in rs}):
        ss = [s for (a, s, b) in k if a == m and b == "I" and (m, s, "E") in k]; S = k.get((m, 0, "S"))
        if not ss: continue
        E = [g(k[m, s, "E"]) for s in ss]; I = [g(k[m, s, "I"]) for s in ss]; d[m] = [i - e for i, e in zip(I, E)]
        print(f"{m:26s}{k[m, ss[0], 'I']['L0']:9.1f}{(g(S) if S else float('nan')):8.3f}{mean(E):8.3f}{mean(I):8.3f}{mean(d[m]):8.3f}{len(ss):6d}")
    if not d: sys.exit("no complete E/I pair yet")
    rnd = random.Random(0); ms = list(d); bs = sorted(mean([mean(d[rnd.choice(ms)]) for _ in ms]) for _ in range(5000))
    gain = mean([mean(v) for v in d.values()]); lo, hi = bs[125], bs[4874]; bad = [r for r in rs if r["ov"] > .006 or r["L"] > r["L0"] + 1e-3]
    st = [r["st"] for r in rs if r["arm"] == "I"]; tot = lambda key, j: sum(s[key][j] for s in st)
    print(f"\nI shorter than E by {gain:+.3f}% of length, 95% CI [{lo:+.3f}, {hi:+.3f}] (bootstrap over {len(ms)} markers); bad layouts {len(bad)}")
    print("accepted/tried: " + ", ".join(f"{n} {tot(n, 1)}/{tot(n, 0)}" for n in ("shorten", "shuffle", "slp")) +
          f"; mm gained per run: insertion {mean([s['gain_insert'] for s in st]):.2f}, SLP {mean([s['gain_slp'] for s in st]):.2f}; NFP {mean([s['nfp_s'] for s in st]):.1f} s per run")
    print("GO (then test whole orders)" if gain >= .2 and lo > 0 and not bad else "not GO")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "--extract": extract(a[1], a[2], int(a[3]) if len(a) > 3 else 2)
    elif a[0] == "--nfp": nfp(a[1], int(a[2]) if len(a) > 2 else 8)
    elif a[0] == "--probe":
        t = {}
        with ProcessPoolExecutor(int(a[2]) if len(a) > 2 else 4) as ex:
            for m, r in ex.map(probe1, sorted(glob.glob(a[1] + "/*.json"))):
                print(f"{m:26s} pieces {r['n']:4d} | at the right end {r['edge']:2d}, can end >=1/5/10 mm earlier: {r['in1']}/{r['in5']}/{r['in10']} | other place exists {r['other']:3d} | NFP {r['nfp_s']:.1f}s", flush=True)
                for x in r: t[x] = t.get(x, 0) + r[x]
        print(f"ALL pieces {t['n']} | right end {t['edge']}, earlier {t['in1']}/{t['in5']}/{t['in10']} | other place {t['other']}")
    elif a[0] == "--pair": pair(a[1], a[2], float(a[3]), int(a[4]), int(a[5]))
    elif a[0] == "--report": report(a[1])
