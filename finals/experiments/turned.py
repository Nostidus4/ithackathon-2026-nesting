"""The strip problem turned by a quarter: x and y of all outlines are swapped, the engine gets the wanted marker length H as its fixed width and shortens
the other side until it fits the cloth. The search moves through other half-finished layouts (always short enough, still too wide) than the usual one.
  python experiments/turned.py run OUT.jsonl MINUTES SEED [--orders A,B] [--secs 60]      # paired: same marker, same engine seconds, one thread
  python experiments/turned.py report OUT.jsonl
From nothing:  plain = usual search, T s;  turned = T/2 turned with H = 1.01 x the record length, then T/2 usual from that layout.
From one layout (T/2 usual search):  cont = T/2 more as usual;  seesaw = T/4 turned with H 0.5 % below its length, then T/4 usual."""
import copy, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np
from server.core import MarkerRun, build_items, max_overlap, to_placements
from record import frame, load
WEAK = "9968,228,V3207-BLUE,232161,PPJ-QJM-002-100CT,44720"


def box(v, d): s = -1 if int(round(d)) % 360 == 180 else 1; X = [s * a for a, _ in v]; Y = [s * b for _, b in v]; return min(X), max(X), min(Y), max(Y)


def clamp(items, placed, W, sx=1., sy=1., L=None):
    """Scale the box centres, then push every piece inside 0..W (and 0..L)."""
    out = []
    for i, d, x, y in placed:
        a, b, c, e = box(items[int(i)].piece["vertices"], d); X = (x + (a + b) / 2) * sx - (a + b) / 2; Y = (y + (c + e) / 2) * sy - (c + e) / 2
        Y += max(0, .01 - c - Y) - max(0, Y + e - W + .01); X += max(0, .01 - a - X)
        if L: X -= max(0, X + b - L + .01)
        out.append((i, d, X, Y))
    return out


def turned_order(o, H):
    t = copy.deepcopy(o); t.W = H
    for ps in t.by_size.values():
        for p in ps: p["vertices"] = [[b, a] for a, b in p["vertices"]]
    return t


swap_xy = lambda P: [(i, d, y, x) for i, d, x, y in P]


def usual(o, n, T, seed, warm=None, ex=.5, grow=(1.0, 1.02, 1.05, 1.1)):
    """(length, placed) or None. warm = (length, placed), may overlap; stretched until the engine can start from it."""
    it = build_items(o, dict(zip(o.sizes, n)), "free")
    if not warm: return MarkerRun(o, it, T, seed, 1, ex).run()
    for s in grow:
        r = MarkerRun(o, it, T, seed, 1, ex, {"strip_width": warm[0] * s, "items": clamp(it, warm[1], o.W, sx=s, L=warm[0] * s)}).run()
        if r: return r


def turned(o, n, H, T, seed, warm=None):
    """Layout of length H and some width; returns (width, placed in the usual axes)."""
    t = turned_order(o, H); it = build_items(t, dict(zip(o.sizes, n)), "free"); r = None
    if warm:
        for s in (1.01, 1.03, 1.06):
            r = MarkerRun(t, it, T, seed, 1, .7, {"strip_width": o.W * s, "items": clamp(it, swap_xy(warm), H, sx=s, L=o.W * s)}).run()
            if r: break
    else: r = MarkerRun(t, it, T, seed, 1, .8).run()
    return r and (r[0], swap_xy(r[1]))


def check(o, n, r):
    it = build_items(o, dict(zip(o.sizes, n)), "free"); pl = to_placements(it, r[1]); w, out = max_overlap(pl, o.W); return max(x for q in pl for x, _ in q["vertices"]), w <= .01 and out <= .01 and len(pl) == sum(len(t.slots) for t in it)


def one(a):
    name, o, n, rec, T, seed = a; t = {}; W = o.W; tm = {}
    def go(k, f): s = time.time(); t[k] = f(); tm[k] = round(time.time() - s, 1)
    def back(k, wide, H, T): return usual(o, n, T, seed + 3, (H, clamp(build_items(o, dict(zip(o.sizes, n)), "free"), wide[1], W, sy=min(1., W / wide[0]), L=H)), .5, (1.0, 1.02, 1.05, 1.1) if wide[0] < 1.005 * W else (1.05, 1.1)) if wide else None
    go("plain", lambda: usual(o, n, T, seed)); H = 1.01 * rec; wide = []
    go("turned", lambda: (wide.append(turned(o, n, H, T / 2, seed + 1)), back("turned", wide[0], H, T / 2))[1])
    b = usual(o, n, T / 2, seed + 2)
    go("cont", lambda: usual(o, n, T / 2, seed + 4, b, .2)); h = .995 * b[0]; w2 = []
    go("seesaw", lambda: (w2.append(turned(o, n, h, T / 4, seed + 5, b[1])), back("seesaw", w2[0], h, T / 4))[1])
    R = {}
    for k, r in t.items():
        if r: L, ok = check(o, n, r); R[k] = dict(L=L, ok=bool(ok), placed=r[1])
    return dict(dataset=name, mode="free", n=n, seed=seed, T=T, record=rec, start=b[0], width_turned=wide[0] and wide[0][0] / W, width_seesaw=w2[0] and w2[0][0] / W, arms=R, secs=tm)


def gate(a):
    """cont against gate: T/4 turned; when the layout fits the cloth go on from it, else the rest of the time goes to the usual compression of the start."""
    name, o, n, rec, T, seed = a; W = o.W; tm = {}; b = usual(o, n, T, seed + 2); it = build_items(o, dict(zip(o.sizes, n)), "free"); s = time.time(); c = usual(o, n, T / 2, seed + 4, b, .2); tm["cont"] = round(time.time() - s, 1); s = time.time()
    w = turned(o, n, .995 * b[0], T / 4, seed + 5, b[1]); fit = bool(w and w[0] <= W); left = max(5., T / 2 - (time.time() - s))
    g = usual(o, n, left, seed + 4, (.995 * b[0], clamp(it, w[1], W, L=.995 * b[0])) if fit else b, .2) or b; g = min(g, b, key=lambda r: r[0]); c = min(c or b, b, key=lambda r: r[0]); tm["gate"] = round(time.time() - s, 1); A = {}
    for k, r in (("cont", c), ("gate", g)): L, ok = check(o, n, r); A[k] = dict(L=L, ok=bool(ok), placed=r[1])
    return dict(dataset=name, mode="free", n=n, seed=seed, T=T, record=rec, start=b[0], width_turned=None, width_seesaw=w and w[0] / W, fit=fit, arms=A, secs=tm)


def report_gate(f):
    R = [json.loads(l) for l in open(f)]; D = {}; rng = np.random.default_rng(0); g = lambda r: 100 * (r["arms"]["cont"]["L"] / r["arms"]["gate"]["L"] - 1)
    for r in R: D.setdefault(r["dataset"], []).append(g(r))
    v = np.array([np.mean(x) for x in D.values()]); q = np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5)); s = [g(r) for r in R]; F = [g(r) for r in R if r["fit"]]
    print(f"markers {len(R)}, invalid {sum(not a['ok'] for r in R for a in r['arms'].values())}; gate against cont: density {v.mean():+.3f} % [{q[0]:+.3f}, {q[1]:+.3f}], wins {sum(x > 0 for x in s)}, losses {sum(x < 0 for x in s)}; fits {len(F)}: {np.mean(F or [0]):+.2f} %, wins {sum(x > 0 for x in F)}", {k: (round(float(np.mean(x)), 2), len(x)) for k, x in D.items()}, "secs", {k: round(float(np.mean([r["secs"][k] for r in R])), 1) for k in ("cont", "gate")})


def report(f):
    R = [json.loads(l) for l in open(f)]; rng = np.random.default_rng(0); print("markers", len(R), "invalid", sum(not a["ok"] for r in R for a in r["arms"].values()), "no result", {k: sum(k not in r["arms"] for r in R) for k in ("plain", "turned", "cont", "seesaw")})
    print("width after the turned search / cloth width: from nothing %.4f, seesaw %.4f (fits: %d)" % (np.mean([r["width_turned"] for r in R if r["width_turned"]]), np.mean([r["width_seesaw"] for r in R if r["width_seesaw"]]), sum((r["width_seesaw"] or 9) <= 1 for r in R)))
    for a, b in (("turned", "plain"), ("seesaw", "cont")):
        D = {}
        for r in R:
            A = r["arms"]
            if b in A: D.setdefault(r["dataset"], []).append(100 * (A[b]["L"] / (A[a]["L"] if a in A and A[a]["ok"] else max(A[b]["L"], r["start"])) - 1))
        v = np.array([np.mean(x) for x in D.values()]); s = [x for q in D.values() for x in q]; q = np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5))
        print(f"{a} against {b}: density {v.mean():+.2f} % [{q[0]:+.2f}, {q[1]:+.2f}], wins {sum(x > 0 for x in s)}/{len(s)}", {k: round(float(np.mean(x)), 2) for k, x in D.items()})
    print("secs", {k: round(float(np.mean([r["secs"][k] for r in R])), 1) for k in R[0]["secs"]})


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2]); sys.exit()
    if sys.argv[1] == "report_gate": report_gate(sys.argv[2]); sys.exit()
    out, mins, seed = sys.argv[2], float(sys.argv[3]), int(sys.argv[4]); opt = dict(zip(sys.argv[5::2], sys.argv[6::2])); T = float(opt.get("--secs", 60)); end = time.time() + 60 * mins; J = []
    for name in opt.get("--orders", WEAK).split(","):
        raw, o = load(name); fr = frame(o, json.loads(__import__("gzip").open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "results/records", name + ".json.gz")).read()))
        J.append([(name, o, n, c["L"]) for n, c in sorted(fr.items(), key=lambda t: -t[1]["L"] * t[1]["v"]) if 4 <= sum(n) <= 10][:4])
    jobs = [j[k % len(j)] for k in range(400) for j in J if j]
    def work(t):
        k, (name, o, n, L) = t
        if time.time() + 2.2 * T > end: return
        try: r = (gate if sys.argv[1] == "gate" else one)((name, o, n, L, T, seed * 1000 + 10 * k))
        except Exception as e: print("error", name, n, repr(e), flush=True); return
        open(out, "a").write(json.dumps(r, default=float) + "\n"); m = os.environ.get("FORK_MARKERS")
        if m: open(m, "a").write("".join(json.dumps(dict(dataset=name, mode="free", n=n, flips=(), L=a["L"], placed=a["placed"]), default=float) + "\n" for a in r["arms"].values() if a["ok"]))
        print(name, n, {a: round(v["L"]) for a, v in r["arms"].items()}, r["width_turned"], r["width_seesaw"], flush=True)
    with ThreadPoolExecutor(int(os.environ.get("CORES", 8))) as ex: list(ex.map(work, enumerate(jobs)))
