"""Keep improving the free records marker by marker (issue F35).

  python experiments/refine.py run OUT.jsonl MINUTES SEED [ORDER,ORDER,...]     # any machine; every shorter marker is one line in OUT
  python experiments/refine.py merge FILE.jsonl ...                              # exact cover again, validate, a record is replaced only if better

A shortened marker (polish.slp) has touching pieces, which the engine takes for overlaps: it then starts 4 % longer. `crack` opens a gap of 0.05 mm
with small linear programs (+0.03 % length) and the engine works on the exact outlines (KAS_SIMPL_TOL), so it goes on from the record itself.
Turns: 3 of 4 go on from the best layout of a marker, 1 of 4 searches the same marker from nothing and continues when it comes within NEAR.
Markers are drawn with probability ~ fabric they use: in most orders one to three markers hold over 80 % of it.
"""
import glob, gzip, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, shapely
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
from record import OUT, efficiency, frame, load, result, save
from server.core import MarkerRun
from server.planner import Column, Planner
from server.polish import _check, _constraints, _length, _polys, slp
from server.validate import validate
EXACT = "0.00001"; GAP = .05; THREADS = 4; TURN = 225.; NEAR = 1.01


def crack(items, placed, W, g=GAP, rounds=4, tr=2.0):
    """Move all pieces at once so that every two are g mm apart, as short as possible. A slack per row: where outlines interlock without play, less is accepted."""
    P = [list(p) for p in placed]; polys = _polys(items, placed); N = len(polys)
    for _ in range(rounds):
        rows = _constraints(polys, 3 * tr + 1, 12); R = len(rows); B = np.array([p.bounds for p in polys]); x0 = B[:, 0].min(); ri, ci, vv, rhs = [], [], [], []
        for r, (p, q, mx, my, d) in enumerate(rows): ri += [r] * 5; ci += [2 * p, 2 * p + 1, 2 * q, 2 * q + 1, 2 * N + 1 + r]; vv += [-mx, -my, mx, my, -1.]; rhs.append(d - g)
        for k in range(N): ri += [R + k] * 2; ci += [2 * k, 2 * N]; vv += [1., -1.]; rhs.append(-(B[k, 2] - x0))
        lo = np.r_[np.full(2 * N, -tr), 0., np.zeros(R)]; hi = np.r_[np.full(2 * N, tr), 1e9, np.full(R, 1e3)]
        for k in range(N):
            lo[2 * k] = max(-tr, x0 - B[k, 0]); a, b = g / 2 - B[k, 1], W - g / 2 - B[k, 3]
            lo[2 * k + 1], hi[2 * k + 1] = (max(-tr, a), min(tr, b)) if a <= b and a <= tr and b >= -tr else (0., 0.)
        s = linprog(np.r_[np.zeros(2 * N), 1., np.full(R, 20.)], A_ub=coo_matrix((vv, (ri, ci)), shape=(R + N, 2 * N + 1 + R)).tocsr(), b_ub=np.array(rhs), bounds=list(zip(lo, hi)), method="highs")
        if s.status: return None
        polys = [shapely.affinity.translate(p, s.x[2 * k], s.x[2 * k + 1]) for k, p in enumerate(polys)]
        for k in range(N): P[k][2] += s.x[2 * k]; P[k][3] += s.x[2 * k + 1]
        tr /= 2
    return [tuple(p) for p in P], _length(polys)


def _warm(p, n, placed, L):
    k = Column(n); k.L = L; k.placed = [tuple(x) for x in placed]; k.flips = (); return {"strip_width": L + .05, "items": p.shifted(k)}


def further(o, p, n, placed, seconds, seed, explore):
    """Go on from a finished layout. Returns (length, placed) after shortening, or None."""
    it = p.items(n, ()); z = crack(it, placed, o.W); r = z and MarkerRun(o, it, seconds, seed, THREADS, explore, _warm(p, n, *z)).run()
    if not r: return None
    q = slp(it, r[1], o.W, 15); return q[1], q[0]


def fresh(o, p, n, seconds, seed):
    """THREADS searches from nothing with one thread each, then the shortest one with all threads."""
    it = p.items(n, ())
    with ThreadPoolExecutor(THREADS) as x: R = [r for r in x.map(lambda i: MarkerRun(o, it, .65 * seconds, 1000 * seed + i, 1, .4).run(), range(THREADS)) if r]
    if not R: return None
    b = min(R, key=lambda r: r[0]); r = MarkerRun(o, it, .35 * seconds, seed, THREADS, .2, _warm(p, n, b[1], b[0])).run() or b; q = slp(it, r[1], o.W, 15); return q[1], q[0]


def run(out, minutes, seed, names=None):
    os.environ["KAS_SIMPL_TOL"] = EXACT; end = time.time() + 60 * minutes; rng = random.Random(seed); jobs = {}; turn = 0
    for g in sorted(glob.glob(os.path.join(OUT, "*.json.gz"))):
        name = os.path.basename(g)[:-8]
        if names and name not in names: continue
        raw, o = load(name); p = Planner(o, "free", {}, budget=60); fr = frame(o, json.loads(gzip.open(g).read())); F = sum(c["L"] * c["v"] for c in fr.values())
        for n, c in fr.items():
            if c["L"] * c["v"] > .03 * F: jobs[name, n] = dict(o=o, p=p, w=c["L"] * c["v"] / F, rec=c["L"], best=(c["L"], c["placed"]))
    while time.time() + TURN + 60 < end:
        turn += 1; (name, n), j = rng.choices(list(jobs.items()), [j["w"] for j in jobs.values()])[0]; o, p = j["o"], j["p"]; new = rng.random() < .25; sd = 100000 * seed + turn
        try:
            r = fresh(o, p, n, 2 * TURN, sd) if new else further(o, p, n, j["best"][1], TURN, sd, rng.choice((.1, .2, .4)))
            if new and r and j["best"][0] < r[0] < NEAR * j["best"][0]: r = min(r, further(o, p, n, r[1], TURN, sd, .2) or r, key=lambda t: t[0])
        except Exception as e:                               # one bad turn must not end a run of hours
            print(name, n, "failed:", repr(e)[:200], flush=True); continue
        ok = bool(r) and r[0] < j["best"][0] - 1e-3 and max(_check(_polys(p.items(n, ()), r[1]), o.W)) <= .006
        print(time.strftime("%H:%M"), name, n, "fresh" if new else "further", f"{100 * (r[0] / j['rec'] - 1):+.3f} % of the record" if r else None, "*" if ok else "", flush=True)
        if ok:
            j["best"] = r
            with open(out, "a") as f: f.write(json.dumps(dict(dataset=name, n=n, rec=j["rec"], L=r[0], fresh=new, seed=seed, turn=turn, placed=r[1])) + "\n")


def merge(files):
    new = {}; A = F0 = F1 = 0; e0 = []; e1 = []
    for f in files:
        for r in map(json.loads, open(f)): new.setdefault(r["dataset"], []).append(r)
    for g in sorted(glob.glob(os.path.join(OUT, "*.json.gz"))):
        name = os.path.basename(g)[:-8]; raw, o = load(name); old = json.loads(gzip.open(g).read()); a, b0 = efficiency(o, old); b = b0
        if name in new:
            p = Planner(o, "free", {}, budget=60)
            for n, c in frame(o, old).items(): p.accept(n, (), c["placed"])
            for r in new[name]: p.accept(tuple(r["n"]), (), [tuple(x) for x in r["placed"]])
            res = result(p, p.ilp(p.usable())); b1 = efficiency(o, res)[1]
            if not validate(raw, res, "free", {})["ok"]: print(name, "INVALID, the old record stays")
            elif b1 < b0 - 1e-3: save(name, res); b = b1
        A += a; F0 += b0; F1 += b; e0.append(100 * a / b0); e1.append(100 * a / b); print(f"{name:20s} {e0[-1]:.2f} -> {e1[-1]:.2f}  {e1[-1] - e0[-1]:+.2f}", flush=True)
    print(f"{'pooled':20s} {100 * A / F0:.2f} -> {100 * A / F1:.2f}\n{'plain mean':20s} {sum(e0) / len(e0):.2f} -> {sum(e1) / len(e1):.2f}")


if __name__ == "__main__":
    if sys.argv[1] == "run": run(sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), sys.argv[5].split(",") if len(sys.argv) > 5 else None)
    else: merge(sys.argv[2:])
