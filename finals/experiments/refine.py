"""Keep improving the saved records marker by marker (issue #109).

  python experiments/refine.py run OUT.jsonl MINUTES SEED [--orders A,B] [--mode free|per_set] [--fresh .25] [--turn 225]     # any machine; every shorter marker is one line in OUT
  python experiments/refine.py merge FILE.jsonl ...                              # exact cover again, validate, a record is replaced only if better

A shortened marker (polish.slp) has touching pieces, which the engine takes for overlaps: it then starts 4 % longer. `crack` opens a gap of 0.05 mm
with small linear programs (+0.03 % length) and the engine works on the exact outlines (KAS_SIMPL_TOL), so it goes on from the record itself.
A turn goes on from the best layout of a marker, or (share --fresh) searches the same marker from nothing with 8 threads for 3 x --turn seconds and
continues when it comes within NEAR. Going on is nearly used up after one or two turns per marker; after that only new arrangements help.
Markers are drawn with probability ~ fabric they use: in most orders one to three markers hold over 80 % of it.
"""

import argparse, glob, gzip, json, os, random, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, shapely
from scipy.optimize import linprog
from scipy.sparse import coo_matrix
import pairs as PA
from record import OUT, OUT_PS, efficiency, frame, load, result, save, splits
from server.core import MarkerRun
from server.planner import Column, Planner, borrow_warm
from server.polish import _check, _constraints, _length, _polys, slp
from server.validate import validate

EXACT = "0.00001"
GAP = 0.05
THREADS = 4
TURN = 225.0
NEAR = 1.01


def crack(items, placed, W, g=GAP, rounds=4, tr=2.0):
    """Move all pieces at once so that every two are g mm apart, as short as possible. A slack per row: where outlines interlock without play, less is accepted."""
    P = [list(p) for p in placed]
    polys = _polys(items, placed)
    N = len(polys)
    for _ in range(rounds):
        rows = _constraints(polys, 3 * tr + 1, 12)
        R = len(rows)
        B = np.array([p.bounds for p in polys])
        x0 = B[:, 0].min()
        ri, ci, vv, rhs = [], [], [], []
        for r, (p, q, mx, my, d) in enumerate(rows):
            ri += [r] * 5
            ci += [2 * p, 2 * p + 1, 2 * q, 2 * q + 1, 2 * N + 1 + r]
            vv += [-mx, -my, mx, my, -1.0]
            rhs.append(d - g)
        for k in range(N):
            ri += [R + k] * 2
            ci += [2 * k, 2 * N]
            vv += [1.0, -1.0]
            rhs.append(-(B[k, 2] - x0))
        lo = np.r_[np.full(2 * N, -tr), 0.0, np.zeros(R)]
        hi = np.r_[np.full(2 * N, tr), 1e9, np.full(R, 1e3)]
        for k in range(N):
            lo[2 * k] = max(-tr, x0 - B[k, 0])
            a, b = g / 2 - B[k, 1], W - g / 2 - B[k, 3]
            lo[2 * k + 1], hi[2 * k + 1] = (max(-tr, a), min(tr, b)) if a <= b and a <= tr and b >= -tr else (0.0, 0.0)
        s = linprog(
            np.r_[np.zeros(2 * N), 1.0, np.full(R, 20.0)],
            A_ub=coo_matrix((vv, (ri, ci)), shape=(R + N, 2 * N + 1 + R)).tocsr(),
            b_ub=np.array(rhs),
            bounds=list(zip(lo, hi)),
            method="highs",
        )
        if s.status:
            return None
        polys = [shapely.affinity.translate(p, s.x[2 * k], s.x[2 * k + 1]) for k, p in enumerate(polys)]
        for k in range(N):
            P[k][2] += s.x[2 * k]
            P[k][3] += s.x[2 * k + 1]
        tr /= 2
    return [tuple(p) for p in P], _length(polys)


def _warm(p, n, f, placed, L):
    k = Column(n)
    k.L = L
    k.placed = [tuple(x) for x in placed]
    k.flips = f
    return {"strip_width": L + 0.05, "items": p.shifted(k)}


def further(o, p, n, f, placed, seconds, seed, explore):
    """Go on from a finished layout. Returns (length, placed) after shortening, or None."""
    it = p.items(n, f)
    z = crack(it, placed, o.W)
    r = z and MarkerRun(o, it, seconds, seed, THREADS, explore, _warm(p, n, f, *z)).run()
    if not r:
        return None
    q = slp(it, r[1], o.W, 15)
    return q[1], q[0]


_PAIRS = {}


def pair_list(o, p, n):
    """Pairs of big pieces with a positive hull gain (cached per order and mix); [] when the order has none."""
    k = (id(o), n)
    if k not in _PAIRS:
        _PAIRS[k] = [z for z in PA.pairs(o, p.items(n, ())) if z[0] > 0]
    return _PAIRS[k]


CORES = int(os.environ.get("REFINE_CORES") or os.cpu_count() or 8)
SHARES = (0.6, 0.6, 0.6, 0.6, 0.6, 0.3, 0.3, 0) if CORES >= 8 else (0.6, 0.6, 0.3, 0)


def fresh(o, p, n, f, seconds, seed, use_pairs=True):
    """8 searches from nothing with one thread each, then the best two with 4 threads each; the time is split 1.8 : 1.2.
    With positive pairs most of the 8 start from pairs (share of the big pieces 0.6, some 0.3, one plain): half of the one-thread time with the pairs as items,
    then split and compressed freely for the other half."""
    it = p.items(n, f)
    PR = pair_list(o, p, n) if use_pairs and not f else []
    t1 = 0.6 * seconds

    def one(i):
        sh = SHARES[i % len(SHARES)] if PR else 0
        sd = 1000 * seed + i
        if not sh:
            return MarkerRun(o, it, t1, sd, 1, 0.4).run()
        its, back, m = PA.cluster(o, it, PR, random.Random(sd), sh, 0.0)
        if not m:
            return MarkerRun(o, it, t1, sd, 1, 0.4).run()
        r = MarkerRun(o, its, 0.5 * t1, sd, 1, 0.4).run()
        if not r:
            return None
        k = Column(n)
        k.L = r[0]
        k.placed = PA.open_up(r[1], back)
        k.flips = f
        z = MarkerRun(o, it, 0.5 * t1, sd, 1, 0.2, {"strip_width": r[0] + 0.3, "items": p.shifted(k)}).run()
        return z if z and z[0] <= r[0] else (r[0], k.placed)

    with ThreadPoolExecutor(CORES) as x:
        R = sorted((r for r in x.map(one, range(CORES)) if r), key=lambda r: r[0])
    K = max(1, CORES // 4)
    with ThreadPoolExecutor(K) as x:
        R = [
            r
            for r in x.map(
                lambda t: (
                    MarkerRun(
                        o, it, 0.4 * seconds, 1000 * seed + 50 + t[0], 4, 0.2, _warm(p, n, f, t[1][1], t[1][0])
                    ).run()
                    or t[1]
                ),
                enumerate(R[:K]),
            )
        ]
    return min((slp(it, r[1], o.W, 15)[1::-1] for r in R), key=lambda q: q[0], default=None)


def stored(o, res, mode):
    """Exam result -> {mix: (length, layers, flips, placed)} in the engine frame of `mode`."""
    out = {}
    for n, c in frame(o, res).items():
        f = splits(o, n, c["placed"], 1)[0] if mode == "per_set" else ()
        out[n] = (c["L"], c["v"], f, borrow_warm(o, o.sizes, n, f, c["placed"]) if f else c["placed"])
    return out


def run(out, minutes, seed, names=None, mode="free", share=0.25, turn_s=225.0, pair_half=False):
    os.environ["KAS_SIMPL_TOL"] = EXACT
    end = time.time() + 60 * minutes
    rng = random.Random(seed)
    jobs = {}
    turn = 0
    for g in sorted(glob.glob(os.path.join(OUT if mode == "free" else OUT_PS, "*.json.gz"))):
        name = os.path.basename(g)[:-8]
        if names and name not in names:
            continue
        raw, o = load(name)
        p = Planner(o, mode, {}, budget=60)
        fr = stored(o, json.loads(gzip.open(g).read()), mode)
        F = sum(c[0] * c[1] for c in fr.values())
        for n, (L, v, f, placed) in fr.items():
            if L * v > 0.03 * F and not (share == 1 and len(o.sizes) == 1):
                jobs[name, n] = dict(o=o, p=p, f=f, w=L * v / F, rec=L, best=(L, placed))
    if pair_half:  # the orders with pairs get half of the draws
        hp = {k for k, j in jobs.items() if not j["f"] and pair_list(j["o"], j["p"], k[1])}
        print("orders with pairs:", sorted({k[0] for k in hp}), flush=True)
        a = sum(j["w"] for k, j in jobs.items() if k in hp)
        b = sum(j["w"] for k, j in jobs.items() if k not in hp)
        if hp and b:
            for k, j in jobs.items():
                j["w"] *= 0.5 / a if k in hp else 0.5 / b
    while True:
        turn += 1
        (name, n), j = rng.choices(list(jobs.items()), [j["w"] for j in jobs.values()])[0]
        o, p, f = j["o"], j["p"], j["f"]
        new = rng.random() < share
        sd = 100000 * seed + turn
        if time.time() + turn_s * (4 if new else 1) + 90 > end:
            break
        try:
            r = (
                fresh(o, p, n, f, 3 * turn_s, sd)
                if new
                else further(o, p, n, f, j["best"][1], turn_s, sd, rng.choice((0.1, 0.2, 0.4)))
            )
            first = r and r[0]
            if new and r and r[0] < NEAR * j["best"][0]:
                r = min(r, further(o, p, n, f, r[1], turn_s, sd, 0.2) or r, key=lambda t: t[0])
        except Exception as e:  # one bad turn must not end a run of hours
            print(name, n, "failed:", repr(e)[:200], flush=True)
            continue
        ok = bool(r) and r[0] < j["best"][0] - 1e-3 and max(_check(_polys(p.items(n, f), r[1]), o.W)) <= 0.006
        print(
            time.strftime("%H:%M"),
            name,
            n,
            "fresh" if new else "further",
            f"{100 * (first / j['rec'] - 1):+.3f} {100 * (r[0] / j['rec'] - 1):+.3f} % of the record" if r else None,
            "*" if ok else "",
            flush=True,
        )
        if ok:
            j["best"] = r
            with open(out, "a") as h:
                h.write(
                    json.dumps(
                        dict(
                            dataset=name,
                            mode=mode,
                            n=n,
                            flips=f,
                            rec=j["rec"],
                            L=r[0],
                            fresh=new,
                            seed=seed,
                            turn=turn,
                            placed=r[1],
                        )
                    )
                    + "\n"
                )


def merge(files):
    new = {}
    for f in files:
        for r in map(json.loads, open(f)):
            new.setdefault((r.get("mode", "free"), r["dataset"]), []).append(r)
    for mode, folder in (("free", OUT), ("per_set", OUT_PS)):
        if not any(m == mode for m, _ in new):
            continue
        A = F0 = F1 = 0
        e0 = []
        e1 = []
        print(mode)
        for g in sorted(glob.glob(os.path.join(folder, "*.json.gz"))):
            name = os.path.basename(g)[:-8]
            raw, o = load(name)
            old = json.loads(gzip.open(g).read())
            a, b0 = efficiency(o, old)
            b = b0
            if (mode, name) in new:
                p = Planner(o, mode, {}, budget=60)
                for n, (L, v, f, placed) in stored(o, old, mode).items():
                    p.accept(n, f, placed)
                for r in new[mode, name]:
                    p.accept(tuple(r["n"]), tuple(r.get("flips", ())), [tuple(x) for x in r["placed"]])
                res = result(p, p.ilp(p.usable()))
                b1 = efficiency(o, res)[1]
                if not validate(raw, res, mode, {})["ok"]:
                    print(name, "INVALID, the old record stays")
                elif b1 < b0 - 1e-3:
                    save(name, res, folder)
                    b = b1
            A += a
            F0 += b0
            F1 += b
            e0.append(100 * a / b0)
            e1.append(100 * a / b)
            print(f"{name:20s} {e0[-1]:.2f} -> {e1[-1]:.2f}  {e1[-1] - e0[-1]:+.2f}", flush=True)
        print(
            f"{'pooled':20s} {100 * A / F0:.2f} -> {100 * A / F1:.2f}\n{'plain mean':20s} {sum(e0) / len(e0):.2f} -> {sum(e1) / len(e1):.2f}"
        )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = a.add_subparsers(dest="cmd", required=True)
    m = s.add_parser("merge")
    m.add_argument("files", nargs="+")
    q = s.add_parser("run")
    q.add_argument("out")
    q.add_argument("minutes", type=float)
    q.add_argument("seed", type=int)
    q.add_argument("--orders")
    q.add_argument("--mode", default="free", choices=("free", "per_set"))
    q.add_argument("--fresh", type=float, default=0.25)
    q.add_argument("--turn", type=float, default=225.0)
    q.add_argument("--pair-half", action="store_true")
    a = a.parse_args()
    if a.cmd == "merge":
        merge(a.files)
    else:
        run(a.out, a.minutes, a.seed, a.orders and a.orders.split(","), a.mode, a.fresh, a.turn, a.pair_half)
