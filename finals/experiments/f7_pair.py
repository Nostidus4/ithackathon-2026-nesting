"""Paired test P, resumable: engine continuation T s (1 core) then SLP on its result, per (marker, seed).
python experiments/with_lock.py python experiments/f7_pair.py MARKERDIR CACHEDIR T SEEDS HOLD_SECONDS PROCS [MAXMARKERS] ; python experiments/f7_pair.py --report CACHEDIR
Each finished job is a file in CACHEDIR; a hold starts no job that cannot finish inside HOLD_SECONDS."""
import sys, json, glob, os, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from server.core import *
from server import polish
if sys.argv[1] == "--report":
    rs = [json.load(open(f)) for f in sorted(glob.glob(sys.argv[2] + "/*.json"))]; by = {}
    for r in rs: by.setdefault(r["marker"], []).append(r)
    print(f"{'marker':28s}{'n':>3s}{'engine L (mean)':>17s}{'+SLP L (mean)':>15s}{'gain %':>8s}{'SLP s':>7s}{'max ovl':>9s}{'load':>7s}"); tot = []
    for m, v in by.items():
        a = sum(r["Le"] for r in v) / len(v); b = sum(r["Lp"] for r in v) / len(v); g = [100 * (r["Le"] - r["Lp"]) / r["Le"] for r in v]; tot += g
        print(f"{m:28s}{len(v):3d}{a:17.1f}{b:15.1f}{sum(g)/len(g):8.3f}{sum(r['ts'] for r in v)/len(v):7.1f}{max(r['ov'] for r in v):9.4f}{sum(r['load'] for r in v)/len(v):7.0f}")
    print(f"ALL {len(tot)} paired runs: mean gain {sum(tot)/len(tot):.3f}%  min {min(tot):.3f}  max {max(tot):.3f}  invalid {sum(r['ov']>.006 for r in rs)}"); sys.exit()
D, C, T, SEEDS, HOLD, PROCS = sys.argv[1], sys.argv[2], float(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6])
files = sorted(glob.glob(f"{D}/m*.json"))[:int(sys.argv[7]) if len(sys.argv) > 7 else 99]; os.makedirs(C, exist_ok=True); t_end = time.time() + HOLD
todo = [(f, s) for s in range(SEEDS) for f in files if not os.path.exists(f"{C}/{os.path.basename(f)[:-5]}_s{s}.json")]
def job(a):
    f, s = a
    if time.time() + T + 15 > t_end: return
    m = json.load(open(f)); o = Order.parse(json.load(open(f"data/{m['name']}.json")), m['name']); it = build_items(o, m['counts'], "free")
    placed = [tuple(x) for x in m['placed']]
    pl = to_placements(it, placed, shift=False); x0 = min(x for q in pl for x, _ in q["vertices"]); L0 = length(to_placements(it, placed))
    w = {"strip_width": L0 + .05, "items": [(int(i), r, x - x0 + .01, y) for i, r, x, y in placed]}
    ld = os.getloadavg()[0]; r = MarkerRun(o, it, T, seed=s, workers=1, explore_frac=.4, warm=w).run(); p = r[1] if r else placed
    pe = to_placements(it, p); Le = length(pe); t1 = time.time(); p2, _, _ = polish.slp(it, p, o.W, seconds=30); ts = time.time() - t1
    p2e = to_placements(it, p2); ov, out = max_overlap(p2e, o.W); Lp = length(p2e)
    json.dump({"marker": os.path.basename(f), "seed": s, "L0": L0, "Le": Le, "Lp": Lp, "ts": ts, "ov": max(ov, out), "load": ld}, open(f"{C}/{os.path.basename(f)[:-5]}_s{s}.json", "w"))
with ThreadPoolExecutor(PROCS) as ex: list(ex.map(job, todo))
print("remaining", len([1 for f, s in todo if not os.path.exists(f"{C}/{os.path.basename(f)[:-5]}_s{s}.json")]))
