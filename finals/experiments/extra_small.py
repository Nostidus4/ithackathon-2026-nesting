"""More small pieces than ordered while the large ones are being arranged: T/2 usual search with every small piece at 1 + share times its number, then the
surplus copies leave (those that lie least inside the hulls of large pieces go first), then T/2 usual search from there with the right numbers.
  python experiments/extra_small.py run OUT.jsonl MINUTES SEED [--orders A,B] [--secs 120]     # paired with the usual search of T s, one thread
  python experiments/extra_small.py report OUT.jsonl"""
import copy, gzip, json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np
from shapely import STRtree
from shapely.geometry import Polygon
from server.core import MarkerRun, build_items, rot
from record import frame, load
from turned import check, usual
WEAK = "9968,228,V3207-BLUE,232161,PPJ-QJM-002-100CT,44720"; SMALL = .15; ARMS = {"extra20": .2, "extra50": .5}
area = lambda v: abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(v, v[1:] + v[:1]))) / 2


def one(name, o, n, rec, T, seed):
    it = build_items(o, dict(zip(o.sizes, n)), "free"); A = [area([list(p) for p in t.piece["vertices"]]) for t in it]; small = [a < SMALL * max(A) for a in A]; R = {}; tm = {}; info = {}
    t0 = time.time(); r = usual(o, n, T, seed); tm["plain"] = time.time() - t0; res = {"plain": r}
    for k, (arm, share) in enumerate(ARMS.items()):
        t0 = time.time(); big = copy.deepcopy(it)
        for t, s in zip(big, small):
            if s: t.slots = list(t.slots) + [t.slots[-1]] * math.ceil(share * len(t.slots))
        q = MarkerRun(o, big, T / 2, seed + 1 + k, 1, .7).run(); r = None
        if q:
            P = [Polygon([(x + a, y + b) for x, y in rot(it[int(i)].piece["vertices"], int(round(d)) % 360)]) for i, d, a, b in q[1]]; H = [p.convex_hull for p, (i, *_) in zip(P, q[1]) if not small[int(i)]]; tree = STRtree(H); keep = []
            for i in range(len(it)):
                C = [j for j, t in enumerate(q[1]) if int(t[0]) == i]; C.sort(key=lambda j: -max([P[j].intersection(H[h]).area for h in tree.query(P[j])] or [0])); keep += C[:len(it[i].slots)]
            pl = [q[1][j] for j in sorted(keep)]; r = usual(o, n, T / 2, seed + 5 + k, (q[0], pl), .5); info[arm] = q[0]
        res[arm] = r; tm[arm] = time.time() - t0
    for k, r in res.items():
        if r: L, ok = check(o, n, r); R[k] = dict(L=L, ok=bool(ok), placed=r[1])
    return dict(dataset=name, mode="free", n=n, seed=seed, T=T, record=rec, small=sum(len(t.slots) for t, s in zip(it, small) if s), pieces=sum(len(t.slots) for t in it), with_extra=info, arms=R, secs={k: round(v, 1) for k, v in tm.items()})


def report(f):
    R = [json.loads(l) for l in open(f)]; rng = np.random.default_rng(0); print("markers", len(R), "invalid", sum(not a["ok"] for r in R for a in r["arms"].values()), "no result", {k: sum(k not in r["arms"] for r in R) for k in ("plain", *ARMS)}, "small pieces %.0f %%" % (100 * np.mean([r["small"] / r["pieces"] for r in R])))
    for a in ARMS:
        D = {}
        for r in R:
            if a in r["arms"] and "plain" in r["arms"]: D.setdefault(r["dataset"], []).append(100 * (r["arms"]["plain"]["L"] / r["arms"][a]["L"] - 1))
        v = np.array([np.mean(x) for x in D.values()]); s = [x for q in D.values() for x in q]; q = np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5)); print(f"{a} against plain: density {v.mean():+.2f} % [{q[0]:+.2f}, {q[1]:+.2f}], wins {sum(x > 0 for x in s)}/{len(s)}", {k: round(float(np.mean(x)), 2) for k, x in D.items()})
    print("secs", {k: round(float(np.mean([r["secs"][k] for r in R])), 1) for k in R[0]["secs"]})


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2]); sys.exit()
    out, mins, seed = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); opt = dict(zip(sys.argv[5::2], sys.argv[6::2])); T = float(opt.get("--secs", 120)); end = time.time() + 60 * mins; J = []; root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for name in opt.get("--orders", WEAK).split(","):
        raw, o = load(name); fr = frame(o, json.loads(gzip.open(os.path.join(root, "results/records", name + ".json.gz")).read())); J.append([(name, o, n, c["L"]) for n, c in sorted(fr.items(), key=lambda t: -t[1]["L"] * t[1]["v"]) if 4 <= sum(n) <= 10][:4])
    jobs = [j[k % len(j)] for k in range(400) for j in J if j]
    def work(t):
        k, a = t
        if time.time() + 3.1 * T > end: return
        try: r = one(*a, T, seed * 1000 + 10 * k)
        except Exception as e: print("error", a[0], a[2], repr(e), flush=True); return
        open(out, "a").write(json.dumps(r, default=float) + "\n"); print(a[0], a[2], {x: round(v["L"]) for x, v in r["arms"].items()}, r["with_extra"], flush=True)
    with ThreadPoolExecutor(int(os.environ.get("CORES", 4))) as ex: list(ex.map(work, enumerate(jobs)))
    report(out)
