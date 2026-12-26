"""F8 step 1: pure seam gain of finished markers.
  python experiments/f8_seam.py gen  OUT_DIR BUDGET NAMES          # nest columns with the planner, store them
  python experiments/f8_seam.py seam OUT_DIR NAMES SECONDS [PROCS] # seam gain: concat vs seam-opt vs full recompression
"""
import sys, os, json, time, itertools
sys.path.insert(0, "."); from multiprocessing import Pool
from server.core import Order
from server.planner import Planner, Column
from server import chain as C


def load(name, outdir):
    o = Order.parse(json.load(open(f"data/{name}.json")), name)
    P = Planner(o, "free", {}, budget=1, procs=1)
    for d in json.load(open(f"{outdir}/{name}.cols.json")):
        P.cols[tuple(d["n"])] = Column(tuple(d["n"]), d["L"], tuple(d["flips"]), [tuple(x) for x in d["placed"]])
    return o, P


def gen(outdir, budget, names, procs=4):
    os.makedirs(outdir, exist_ok=True)
    for nm in names:
        o = Order.parse(json.load(open(f"data/{nm}.json")), nm); P = Planner(o, "free", {}, budget=budget, procs=procs, seed=0); P.run()
        us = P.usable()
        json.dump([{"n": list(n), "L": c.L, "flips": list(c.flips), "placed": c.placed, "u": P.util(n, c.L)} for n, c in us.items()], open(f"{outdir}/{nm}.cols.json", "w"))
        print(nm, "best_u %.4f" % P.best_u, "cols", len(us), flush=True)


def job(args):
    outdir, nm, kind, T, margin, seed = args
    o, P = load(nm, outdir)
    us = {n: c for n, c in P.cols.items() if 2 <= sum(n) <= 4} or P.cols
    order = sorted(us, key=lambda n: -P.util(n, us[n].L)); a, bn = order[0], next((n for n in order[1:] if n != order[0]), order[0])
    ca, cb = us[a], us[bn]
    turns = {"aa": (False, False), "aA": (False, True), "Aa": (True, False)}
    if kind == "ab": A, B = C.Block(P, ca), C.Block(P, cb)
    else: t = turns[kind]; A, B = C.Block(P, ca, t[0]), C.Block(P, ca, t[1])
    pair = C.pair_up(P, A, B); base = A.L + B.L; rec = {"name": nm, "kind": kind, "a": a, "b": bn, "La": A.L, "Lb": B.L, "base": base, "concat": pair.tot, "T": T, "margin": margin, "seed": seed}
    for mode in ("seam", "full"):
        run = C.run_engine(P, pair, T, mode, seed, margin)
        if not run.best: rec[mode] = None; rec[mode + "_err"] = run.err[-200:]; continue
        w, placed = run.best
        try:
            sm = C.make_seam(P, pair, placed, w)
            rec[mode] = sm.L; rec[mode + "_ov"] = sm.overlap
            if mode == "seam": ssm = sm; rec["pitch"] = sm.pitch; rec["chA"] = len(sm.chA); rec["chB"] = len(sm.chB); rec["na"] = pair.na
        except Exception as e: rec[mode] = None; rec[mode + "_err"] = repr(e)
    if kind == "aa" and rec.get("seam"):                       # real chain of 4 from the seam
        try:
            _, _, _, _, L4, ov = C.chain_check(P, [A] * 4, [ssm] * 3)
        except Exception as e: L4, ov = None, repr(e)
        rec["chain4"] = L4; rec["chain4_ov"] = ov
    return rec


def jobs_seam(outdir, names, T, procs, margin=300.0, kinds=("aa", "aA", "Aa", "ab"), seed=0):
    with Pool(procs) as p:
        for r in p.imap_unordered(job, [(outdir, nm, k, T, margin, seed) for nm in names for k in kinds]):
            print(json.dumps(r), flush=True)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "gen": gen(sys.argv[2], float(sys.argv[3]), sys.argv[4].split(","))
    else: jobs_seam(sys.argv[2], sys.argv[3].split(","), float(sys.argv[4]), int(sys.argv[5]) if len(sys.argv) > 5 else 4)
