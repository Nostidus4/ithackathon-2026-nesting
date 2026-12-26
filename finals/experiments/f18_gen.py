"""F18 (#78): mature start layouts. Each marker: fresh engine run T0 s, warm continuation T1 s (one worker each), then the LP shift of #51.
  python experiments/f18_gen.py OUT.jsonl --k 5 --seed 0 --T0 100 --T1 300 --procs 4"""
import sys, os, json, math, time, argparse, threading
sys.path.insert(0, '.')
from concurrent.futures import ThreadPoolExecutor
from server.core import Order, MarkerRun, Item, build_items
from server.polish import _polys, _check, _length, slp

NAMES = "228,232161,282626,44720,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE,Z80252"


def mix_for(o, k):
    S = o.sizes; tot = sum(o.order[s] for s in S); raw = [k * o.order[s] / tot for s in S]; n = [int(math.floor(v)) for v in raw]
    for i in sorted(range(len(S)), key=lambda i: -(raw[i] - n[i]))[: k - sum(n)]: n[i] += 1
    return tuple(n)


def per_piece(items, placed):
    """one engine item per piece, so single pieces can be pinned"""
    cnt = {}; pp = []; P = []
    for i, deg, tx, ty in placed:
        i = int(i); j = cnt.get(i, 0); cnt[i] = j + 1; it = items[i]
        pp.append(Item(it.size, it.piece, it.angles, [it.slots[j]])); P.append((len(P), float(round(deg) % 360), tx, ty))
    return pp, P


def norm(pp, P, dx=.01):
    x0 = min(p.bounds[0] for p in _polys(pp, P)); return [(int(k), r, tx - x0 + dx, ty) for k, r, tx, ty in P]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("--names", default=NAMES); ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--seed", type=int, default=0); ap.add_argument("--T0", type=float, default=100); ap.add_argument("--T1", type=float, default=300); ap.add_argument("--procs", type=int, default=4)
    a = ap.parse_args(); lock = threading.Lock()
    def go(nm):
        o = Order.parse(json.load(open(f"data/{nm}.json")), nm); n = mix_for(o, a.k); items = build_items(o, dict(zip(o.sizes, n)), "free"); t = time.time()
        r = MarkerRun(o, items, a.T0, 7000 + a.seed, 1, .5).run(); L0 = r[0]
        r = MarkerRun(o, items, a.T1, 8000 + a.seed, 1, .4, {"strip_width": r[0], "items": [list(x) for x in r[1]]}).run() or r; L1 = r[0]
        pp, P = per_piece(items, r[1]); P2, L2, _ = slp(pp, norm(pp, P), o.W, 20); ov = _check(_polys(pp, P2), o.W)
        rec = {"name": nm, "k": a.k, "n": n, "seed": a.seed, "L_fresh": L0, "L_engine": L1, "L": L2, "ov": ov, "wall": time.time() - t, "T": a.T0 + a.T1,
               "P": [[i, d, x, y] for i, d, x, y in P2], "pieces": [[it.size, it.piece["id"], it.slots[0]] for it in pp]}
        with lock, open(a.out, "a") as f: f.write(json.dumps(rec) + "\n")
        print(nm, a.k, len(pp), round(L0, 1), round(L1, 1), round(L2, 1), [round(v, 4) for v in ov], flush=True)
    with ThreadPoolExecutor(a.procs) as ex: list(ex.map(go, a.names.split(",")))


if __name__ == "__main__": main()
