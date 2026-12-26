"""F44 step A: many short fresh one-thread runs of the heaviest marker mix of an order; layouts saved for contact analysis.
  python experiments/f44_runs.py ORDER OUTDIR [--runs 48] [--T 25] [--threads 6]"""
import argparse, gzip, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, ROOT + "/experiments"]
from record import load, frame
from server.core import MarkerRun
from server.planner import Planner

def setup(name):
    raw, o = load(name); fr = frame(o, json.loads(gzip.open(f"{ROOT}/results/records/{name}.json.gz").read()))
    n, c = max(fr.items(), key=lambda t: t[1]["L"] * t[1]["v"]); p = Planner(o, "free", {}, budget=60)
    return o, n, c, p.items(n, ())

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("name"); ap.add_argument("out"); ap.add_argument("--runs", type=int, default=48); ap.add_argument("--T", type=float, default=25); ap.add_argument("--threads", type=int, default=6)
    a = ap.parse_args(); o, n, c, items = setup(a.name); os.makedirs(a.out, exist_ok=True)
    def go(s):
        r = MarkerRun(o, items, a.T, 7000 + s, 1, .5).run(); return dict(seed=7000 + s, L=r[0], placed=r[1]) if r else None
    t0 = time.time()
    with ThreadPoolExecutor(a.threads) as ex: R = [r for r in ex.map(go, range(a.runs)) if r]
    json.dump(dict(name=a.name, n=n, recL=c["L"], runs=R), gzip.open(f"{a.out}/{a.name}.json.gz", "wt"))
    print(a.name, n, "record", round(c["L"], 1), "runs", len(R), "L min/med/max", *[round(x, 1) for x in (min(r["L"] for r in R), sorted(r["L"] for r in R)[len(R)//2], max(r["L"] for r in R))], "wall", round(time.time() - t0))
