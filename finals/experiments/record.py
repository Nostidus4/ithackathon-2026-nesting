"""Record runs: several planner runs and many small markers go into one pool, then merging, endgame, final shortening (issues #79, #90, #92).

  python experiments/record.py run ORDER [--work DIR] [--runs 4 --budget 140] [--seeds 40 --brick 25] [--merge 240 --end 240]
  python experiments/record.py turn ORDER [--turn 60] [--budget 140] [--seeds 1]   # free record -> one direction per set (issue F33)
  python experiments/record.py check            # validate every saved layout (results/records as free, results/records_per_set as per_set), print the tables

About 26 minutes per order with four sizes on 8 cores. Free rotation, no table or layer limits. Steps already in DIR are not repeated.

`turn` needs the free record of the order (about 26 minutes) and then takes about --turn x 2 + --budget + 30 seconds: it turns the pieces that face the
wrong way, lets the engine repair them, and starts the per_set planner with these markers in its pool. It is not an equal-time comparison with the plain planner.
"""

import argparse, glob, gzip, itertools, json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from server.core import Order, MarkerRun, area, build_items, rot, to_placements
from server.planner import CFG, PROCS, Planner, borrow_warm
from server.polish import _check, _polys, polish_columns, slp
from server.validate import validate

OUT = os.path.join(ROOT, "results", "records")
OUT_PS = os.path.join(ROOT, "results", "records_per_set")
SPREADS = (
    1.0,
    1.03,
    1.06,
    1.1,
    1.15,
)  # an overlapping start the engine cannot separate: stretch it along the length and try again


def load(name):
    raw = json.load(open(os.path.join(ROOT, "data", name + ".json")))
    return raw, Order.parse(raw, name)


def pool(o, budget, seed):
    """One planner run; keeps every usable marker with its layout."""
    p = Planner(o, "free", {}, budget=budget, seed=seed).run()
    return [dict(n=list(n), L=c.L, placed=c.placed) for n, c in p.usable().items()]


def bricks(o, seeds, T, k=3, keep=2):
    """Many short runs of k sets of a single size; the best layouts of each size, shortened."""
    I = {s: build_items(o, {s: k}, "free") for s in o.sizes if o.order[s] >= k}

    def run(a):
        s, seed = a
        return s, MarkerRun(o, I[s], T, seed=seed, workers=1, explore_frac=0.5).run()

    with ThreadPoolExecutor(PROCS) as ex:
        R = [r for r in ex.map(run, [(s, 9000 + j) for j in range(seeds) for s in I]) if r[1]]

    def finish(t):
        s, (L, pl) = t
        q, L2, _ = slp(I[s], pl, o.W, 12)
        ok = L2 < L and max(_check(_polys(I[s], q), o.W)) <= 0.004
        return dict(n=[k if z == s else 0 for z in o.sizes], L=L2 if ok else L, placed=q if ok else pl)

    with ThreadPoolExecutor(PROCS) as ex:
        return list(
            ex.map(finish, [(s, r) for s in I for r in sorted((r for z, r in R if z == s), key=lambda r: r[0])[:keep]])
        )


def final(raw, o, cols, merge, end, workers=4):
    p = Planner(o, "free", {}, budget=60)
    lanes = max(1, PROCS // workers)
    steps = {}
    for c in cols:
        n = tuple(c["n"])
        k = p.cols.get(n)
        if k is None or not k.placed or c["L"] < k.L - 1e-6:
            p.accept(n, (), [tuple(x) for x in c["placed"]])

    def plan(tag):
        y = p.ilp(p.usable(), limit=20.0)
        steps[tag] = round(100 * p.total_area / (sum(p.cols[n].L * v for n, v in y.items()) * o.W), 3)
        return y

    y = plan("pool")
    if merge:  # merges and continuations only: no fresh markers from here on
        old = CFG["fresh_end"]
        CFG["fresh_end"] = 0.0
        p.budget = merge / 0.65
        p.t0 = time.time() - 0.35 * p.budget
        th = [threading.Thread(target=p.worker, daemon=True) for _ in range(p.procs)]
        for t in th:
            t.start()
        for t in th:
            t.join()
        CFG["fresh_end"] = old
    y = plan("merge")
    stop = time.time() + end
    w = {n: (p.cols[n].L * v) ** 0.7 for n, v in y.items()}
    done = set()

    def squeeze(n):  # several engine threads on one marker, time by fabric used
        left = stop - time.time()
        T = max(2.0, min(left * lanes * w[n] / sum(v for m, v in w.items() if m not in done), left))
        c = p.cols[n]
        r = MarkerRun(
            o, p.items(n, c.flips), T, 77 + len(done), workers, 0.2, {"strip_width": c.L + 0.05, "items": p.shifted(c)}
        ).run()
        done.add(n)
        if r:
            p.accept(n, c.flips, r[1])

    if end:
        with ThreadPoolExecutor(lanes) as ex:
            list(ex.map(squeeze, sorted(y, key=lambda n: -w[n])))
    y = plan("endgame")
    polish_columns(p, list(y), 15.0)
    y = plan("final")
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]})
        res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    return res, steps


def frame(o, res):
    """Exam result in free mode -> {mix n: dict(L, v, placed)} in the engine frame: placed = (item index, 0 or 180, tx, ty) of build_items(n, "free").
    L = length, v = layers (spreads) of the mix; if a mix is used by several markers, the shortest layout stands for all of them."""
    out = {}
    for m in res["markers"]:
        q = [z for z in res["placements"] if z["marker_id"] == m["marker_id"]]
        n = tuple(len({z["set_id"] for z in q if z["size"] == s}) for s in o.sizes)
        items = build_items(o, dict(zip(o.sizes, n)), "free")
        idx = {(it.size, it.piece["id"]): i for i, it in enumerate(items)}
        placed = []
        for z in q:
            i = idx[z["size"], z["piece_id"]]
            V = z["vertices"]
            P = items[i].piece["vertices"]
            e, d, tx, ty = min(
                (
                    max(
                        abs(a + V[0][0] - R[0][0] - u) + abs(b + V[0][1] - R[0][1] - v) for (a, b), (u, v) in zip(R, V)
                    ),
                    d,
                    V[0][0] - R[0][0],
                    V[0][1] - R[0][1],
                )
                for d in (0, 180)
                for R in [rot(P, d)]
            )
            if e > 0.01:
                raise ValueError(
                    f"marker {m['marker_id']} piece {z['piece_id']}: vertices do not match the piece (error {e:.3f} mm)"
                )
            placed.append((i, float(d), tx, ty))
        L = max(x for z in q for x, _ in z["vertices"])
        v = sum(m["spreads"])
        old = out.get(n)
        out[n] = dict(
            L=min(L, old["L"]) if old else L,
            v=v + (old["v"] if old else 0),
            placed=placed if not old or L < old["L"] else old["placed"],
        )
    return out


def splits(o, n, placed, top):
    """The `top` choices of how many sets of each size to turn, best first: the least piece area to turn over, as borrow_flips counts it."""
    turned = {}
    for i, d, *_ in placed:
        turned[i] = turned.get(i, 0) + (int(round(d)) % 360 == 180)
    free = build_items(o, dict(zip(o.sizes, n)), "free")
    cost = [
        {
            f: sum(
                area(it.piece["vertices"]) * abs(turned.get(i, 0) - f * int(it.piece["quantity"]))
                for i, it in enumerate(free)
                if it.size == s
            )
            for f in range(v + 1)
        }
        for s, v in zip(o.sizes, n)
    ]
    return sorted(
        itertools.product(*[range(v + 1) for v in n]), key=lambda f: sum(cost[i][x] for i, x in enumerate(f))
    )[:top]


def turn_attempt(o, p, n, L, placed, flips, seconds, seed):
    """One engine thread: the free layout with the pieces turned, then repaired and compressed with fixed angles. Returns the length found or None."""
    warm = borrow_warm(o, o.sizes, n, flips, placed)
    end = time.time() + seconds
    for k in SPREADS:
        left = end - time.time()
        if left < 1:
            return None
        r = MarkerRun(
            o,
            p.items(n, flips),
            left,
            seed,
            1,
            0.4,
            {"strip_width": L * k * 1.01 + 0.05, "items": [(i, d, x * k + 0.01, y) for i, d, x, y in warm]},
        ).run()
        if r:
            p.accept(n, flips, r[1])
            return r[0]
    return None


def turn(o, fr, seconds, procs=PROCS):
    """Every marker of the free record, several attempts each (different splits and seeds, one engine thread per attempt, `procs` at a time; more
    attempts for the markers with the most fabric): one attempt can get stuck (order 44720: +5.9 % on one marker where 8 retries gave +2.1 to +2.9 %).
    Returns (planner holding the turned markers, log)."""
    p = Planner(o, "per_set", {}, budget=60, procs=procs)
    w = {n: (c["L"] * c["v"]) ** 0.7 for n, c in fr.items()}
    total = max(2 * procs, len(fr))
    jobs = []
    for n, c in sorted(fr.items(), key=lambda t: -w[t[0]]):
        k = max(1, round(total * w[n] / sum(w.values())))
        sp = splits(o, n, c["placed"], max(1, min(k, 4)))
        jobs += [(n, sp[j % len(sp)], 1 + j) for j in range(k)]
    log = {}

    def run(job):
        n, f, seed = job
        L = turn_attempt(o, p, n, fr[n]["L"], fr[n]["placed"], f, seconds, seed)
        log.setdefault(n, []).append(None if L is None else round(100 * (L / fr[n]["L"] - 1), 2))

    with ThreadPoolExecutor(procs) as ex:
        list(ex.map(run, jobs))
    return p, log


def result(p, y):
    res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]})
        res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    return res


def turn_order(raw, o, free_res, seconds, budget, seeds):
    """Free record -> best per_set result of `seeds` planner runs seeded with the turned markers, or None."""
    fr = frame(o, free_res)
    p0, log = turn(o, fr, seconds)
    best = None
    print("turned, % longer than the free marker, per attempt:", {str(n): v for n, v in log.items()}, flush=True)
    for sd in range(seeds):
        p = Planner(o, "per_set", {}, budget=budget, seed=sd)
        for n, c in p0.cols.items():
            if c.placed:
                p.accept(n, c.flips, c.placed)
        p.run()
        y = p.ilp(p.usable())
        polish_columns(p, list(y), 8.0)
        y = p.ilp(p.usable())
        res = result(p, y)
        ck = validate(raw, res, "per_set", {})
        a, b = efficiency(o, res)
        print(f"seed {sd}: efficiency {100 * a / b:.2f} valid {ck['ok']}", flush=True)
        if ck["ok"] and (best is None or b < best[0]):
            best = (b, res)
    return best and best[1]


def efficiency(o, res):
    """Section 7 of the exam, from the submitted vertices only."""
    fab = (
        sum(
            sum(m["spreads"]) * (max(xs) - min(xs))
            for m in res["markers"]
            for xs in [[x for q in res["placements"] if q["marker_id"] == m["marker_id"] for x, _ in q["vertices"]]]
        )
        * o.W
    )
    area = sum(o.kit_area[s] * o.order[s] for s in o.sizes)
    return area, fab


def save(name, res, out=None):
    out = out or OUT
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, name + ".json.gz"), "wb") as f:
        f.write(gzip.compress(json.dumps(res, separators=(",", ":")).encode(), mtime=0))


def check():
    """Validate every saved layout of both folders, each in its own mode; returns the number of failures."""
    bad = 0
    for folder, mode in ((OUT, "free"), (OUT_PS, "per_set")):
        A = F = 0
        files = sorted(glob.glob(os.path.join(folder, "*.json.gz")))
        if not files:
            continue
        print(f"{os.path.relpath(folder, ROOT)} ({mode})")
        for f in files:
            name = os.path.basename(f)[:-8]
            raw, o = load(name)
            res = json.loads(gzip.open(f).read())
            ck = validate(raw, res, mode, {})
            a, b = efficiency(o, res)
            A += a
            F += b
            bad += not ck["ok"]
            print(
                f"{name:20s} {100 * a / b:6.2f}  valid {ck['ok']}  overlap {ck['max_overlap_mm']:.4f} mm  markers {len(res['markers'])}"
            )
        print(f"{'pooled':20s} {100 * A / F:6.2f}")
    return bad


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = a.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    t = sub.add_parser("turn")
    t.add_argument("order")
    t.add_argument("--turn", type=float, default=60.0)
    t.add_argument("--budget", type=float, default=140.0)
    t.add_argument("--seeds", type=int, default=1)
    r = sub.add_parser("run")
    r.add_argument("order")
    r.add_argument("--work", default=os.path.join(ROOT, "runs", "record"))
    for k, v in dict(runs=4, budget=140.0, seeds=40, brick=25.0, merge=240.0, end=240.0).items():
        r.add_argument("--" + k, type=type(v), default=v)
    a = a.parse_args()
    if a.cmd == "check":
        sys.exit(1 if check() else 0)
    if a.cmd == "turn":
        raw, o = load(a.order)
        f = os.path.join(OUT, a.order + ".json.gz")
        if not os.path.exists(f):
            sys.exit(f"no free record {f}: run `record.py run {a.order}` first")
        res = turn_order(raw, o, json.loads(gzip.open(f).read()), a.turn, a.budget, a.seeds)
        if res is None:
            sys.exit("no valid per_set result, not saved")
        x, y = efficiency(o, res)
        g = os.path.join(OUT_PS, a.order + ".json.gz")
        if os.path.exists(g) and efficiency(o, json.loads(gzip.open(g).read()))[1] <= y:
            print(f"efficiency {100 * x / y:.2f}: the saved record is better, kept")
            return
        save(a.order, res, OUT_PS)
        print(f"efficiency {100 * x / y:.2f}: new record saved")
        return
    raw, o = load(a.order)
    os.makedirs(a.work, exist_ok=True)
    cols = []
    for tag, make in [(f"pool{s}_{a.budget:g}", lambda s=s: pool(o, a.budget, s)) for s in range(a.runs)] + (
        [(f"brick_{a.seeds}x{a.brick:g}", lambda: bricks(o, a.seeds, a.brick))] if a.seeds else []
    ):
        f = os.path.join(a.work, f"{a.order}_{tag}.json")
        if not os.path.exists(f):
            t = time.time()
            got = make()
            json.dump(got, open(f + ".tmp", "w"))
            os.replace(f + ".tmp", f)
            print(f"{tag}: {len(got)} markers, {time.time() - t:.0f} s", flush=True)
        cols += json.load(open(f))
    res, steps = final(raw, o, cols, a.merge, a.end)
    ck = validate(raw, res, "free", {})
    x, y = efficiency(o, res)
    print(steps, f"efficiency {100 * x / y:.2f} valid {ck['ok']}")
    if not ck["ok"]:
        sys.exit("invalid result, not saved")
    f = os.path.join(OUT, a.order + ".json.gz")
    if os.path.exists(f) and efficiency(o, json.loads(gzip.open(f).read()))[1] <= y:
        print("the saved record is better, kept")
        return
    save(a.order, res)
    print("new record saved")


if __name__ == "__main__":
    main()
