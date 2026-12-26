"""Record runs: several planner runs and many small markers go into one pool, then merging, endgame, final shortening (issues #79, #90, #92).

  python experiments/record.py run ORDER [--work DIR] [--runs 4 --budget 140] [--seeds 40 --brick 25] [--merge 240 --end 240]
  python experiments/record.py check            # validate every saved layout in results/records and print the table

About 26 minutes per order with four sizes on 8 cores. Free rotation, no table or layer limits. Steps already in DIR are not repeated.
"""
import argparse, glob, gzip, json, os, sys, threading, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, ROOT)
from server.core import Order, MarkerRun, build_items, to_placements
from server.planner import CFG, PROCS, Planner
from server.polish import _check, _polys, polish_columns, slp
from server.validate import validate
OUT = os.path.join(ROOT, "results", "records")


def load(name):
    raw = json.load(open(os.path.join(ROOT, "data", name + ".json"))); return raw, Order.parse(raw, name)


def pool(o, budget, seed):
    """One planner run; keeps every usable marker with its layout."""
    p = Planner(o, "free", {}, budget=budget, seed=seed).run()
    return [dict(n=list(n), L=c.L, placed=c.placed) for n, c in p.usable().items()]


def bricks(o, seeds, T, k=3, keep=2):
    """Many short runs of k sets of a single size; the best layouts of each size, shortened."""
    I = {s: build_items(o, {s: k}, "free") for s in o.sizes if o.order[s] >= k}
    def run(a): s, seed = a; return s, MarkerRun(o, I[s], T, seed=seed, workers=1, explore_frac=.5).run()
    with ThreadPoolExecutor(PROCS) as ex: R = [r for r in ex.map(run, [(s, 9000 + j) for j in range(seeds) for s in I]) if r[1]]
    def finish(t):
        s, (L, pl) = t; q, L2, _ = slp(I[s], pl, o.W, 12); ok = L2 < L and max(_check(_polys(I[s], q), o.W)) <= .004
        return dict(n=[k if z == s else 0 for z in o.sizes], L=L2 if ok else L, placed=q if ok else pl)
    with ThreadPoolExecutor(PROCS) as ex: return list(ex.map(finish, [(s, r) for s in I for r in sorted((r for z, r in R if z == s), key=lambda r: r[0])[:keep]]))


def final(raw, o, cols, merge, end, workers=4):
    p = Planner(o, "free", {}, budget=60); lanes = max(1, PROCS // workers); steps = {}
    for c in cols:
        n = tuple(c["n"]); k = p.cols.get(n)
        if k is None or not k.placed or c["L"] < k.L - 1e-6: p.accept(n, (), [tuple(x) for x in c["placed"]])
    def plan(tag):
        y = p.ilp(p.usable(), limit=20.); steps[tag] = round(100 * p.total_area / (sum(p.cols[n].L * v for n, v in y.items()) * o.W), 3); return y
    y = plan("pool")
    if merge:                                               # merges and continuations only: no fresh markers from here on
        old = CFG["fresh_end"]; CFG["fresh_end"] = 0.; p.budget = merge / .65; p.t0 = time.time() - .35 * p.budget
        th = [threading.Thread(target=p.worker, daemon=True) for _ in range(p.procs)]
        for t in th: t.start()
        for t in th: t.join()
        CFG["fresh_end"] = old
    y = plan("merge"); stop = time.time() + end; w = {n: (p.cols[n].L * v) ** .7 for n, v in y.items()}; done = set()
    def squeeze(n):                                         # several engine threads on one marker, time by fabric used
        left = stop - time.time(); T = max(2., min(left * lanes * w[n] / sum(v for m, v in w.items() if m not in done), left)); c = p.cols[n]
        r = MarkerRun(o, p.items(n, c.flips), T, 77 + len(done), workers, .2, {"strip_width": c.L + .05, "items": p.shifted(c)}).run(); done.add(n)
        if r: p.accept(n, c.flips, r[1])
    if end:
        with ThreadPoolExecutor(lanes) as ex: list(ex.map(squeeze, sorted(y, key=lambda n: -w[n])))
    y = plan("endgame"); polish_columns(p, list(y), 15.); y = plan("final"); res = {"markers": [], "placements": []}
    for i, (n, v) in enumerate(y.items(), 1):
        res["markers"].append({"marker_id": i, "spreads": [min(100, v - j) for j in range(0, v, 100)]}); res["placements"] += to_placements(p.items(n, p.cols[n].flips), p.cols[n].placed, i)
    return res, steps


def efficiency(o, res):
    """Section 7 of the exam, from the submitted vertices only."""
    fab = sum(sum(m["spreads"]) * (max(xs) - min(xs)) for m in res["markers"] for xs in [[x for q in res["placements"] if q["marker_id"] == m["marker_id"] for x, _ in q["vertices"]]]) * o.W
    area = sum(o.kit_area[s] * o.order[s] for s in o.sizes); return area, fab


def save(name, res):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".json.gz"), "wb") as f: f.write(gzip.compress(json.dumps(res, separators=(",", ":")).encode(), mtime=0))


def check():
    A = F = 0; bad = 0
    for f in sorted(glob.glob(os.path.join(OUT, "*.json.gz"))):
        name = os.path.basename(f)[:-8]; raw, o = load(name); res = json.loads(gzip.open(f).read()); ck = validate(raw, res, "free", {}); a, b = efficiency(o, res); A += a; F += b; bad += not ck["ok"]
        print(f"{name:20s} {100 * a / b:6.2f}  valid {ck['ok']}  overlap {ck['max_overlap_mm']:.4f} mm  markers {len(res['markers'])}")
    print(f"{'pooled':20s} {100 * A / F:6.2f}"); return bad


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = a.add_subparsers(dest="cmd", required=True); sub.add_parser("check"); r = sub.add_parser("run"); r.add_argument("order"); r.add_argument("--work", default=os.path.join(ROOT, "runs", "record"))
    for k, v in dict(runs=4, budget=140., seeds=40, brick=25., merge=240., end=240.).items(): r.add_argument("--" + k, type=type(v), default=v)
    a = a.parse_args()
    if a.cmd == "check": sys.exit(1 if check() else 0)
    raw, o = load(a.order); os.makedirs(a.work, exist_ok=True); cols = []
    for tag, make in [(f"pool{s}_{a.budget:g}", lambda s=s: pool(o, a.budget, s)) for s in range(a.runs)] + ([(f"brick_{a.seeds}x{a.brick:g}", lambda: bricks(o, a.seeds, a.brick))] if a.seeds else []):
        f = os.path.join(a.work, f"{a.order}_{tag}.json")
        if not os.path.exists(f): t = time.time(); got = make(); json.dump(got, open(f + ".tmp", "w")); os.replace(f + ".tmp", f); print(f"{tag}: {len(got)} markers, {time.time() - t:.0f} s", flush=True)
        cols += json.load(open(f))
    res, steps = final(raw, o, cols, a.merge, a.end); ck = validate(raw, res, "free", {}); x, y = efficiency(o, res); print(steps, f"efficiency {100 * x / y:.2f} valid {ck['ok']}")
    if not ck["ok"]: sys.exit("invalid result, not saved")
    f = os.path.join(OUT, a.order + ".json.gz")
    if os.path.exists(f) and efficiency(o, json.loads(gzip.open(f).read()))[1] <= y: print("the saved record is better, kept"); return
    save(a.order, res); print("new record saved")


if __name__ == "__main__": main()
