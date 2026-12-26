"""Paired engine A/B for F24: python experiments/speed/paired.py OUT.jsonl SECONDS SEED ARM=BIN [ARM=BIN ...]
10 fixed markers (5 orders x 2 size mixes), 1 engine worker each, 4 processes at a time, then server.polish.slp on the result.
Appends one line per (arm, marker, seed): raw length, polished length, engine counters. Wrap in with_lock.py (one seed ~ 2-3 min).
Analyse with experiments/speed/paired_stats.py."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items, to_placements
from server.polish import slp
D = os.path.join(os.path.dirname(__file__), "../../data")
MARKERS = [("228", (1, 1, 1, 0)), ("228", (2, 1, 0, 0)), ("9968", (1, 0, 1, 0)), ("9968", (1, 1, 1, 0)), ("44720", (1, 1, 1, 1)), ("44720", (2, 1, 1, 0)),
           ("IN51", (1, 1, 0, 0)), ("IN51", (1, 1, 1, 1)), ("Z80252", (2, 1, 0, 0)), ("Z80252", (1, 1, 1, 0))]
out, secs, seed = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]); arms = [a.split("=", 1) for a in sys.argv[4:]]
os.environ["MARKER_STATS"] = "1"
def run(a):
    arm, binp, mi = a; name, cnt = MARKERS[mi]
    o = Order.parse(json.load(open(f"{D}/{name}.json")), name); n = dict(zip(o.sizes, cnt)); it = build_items(o, n, "free")
    m = MarkerRun(o, it, secs, seed * 100 + mi, 1, .5)
    r = subprocess.run(["nice", "-n", "5", binp], input=json.dumps(m.job), capture_output=True, text=True)
    last = json.loads([l for l in r.stdout.splitlines() if l.strip()][-1]); m.best = (last["w"], [tuple(x) for x in last["items"]])
    st = json.loads(r.stderr.strip().splitlines()[-1])
    pl = to_placements(it, m.best[1]); L0 = max(x for q in pl for x, _ in q["vertices"])
    return arm, mi, m, o, it, st, L0
t0 = time.time(); lo, hi = map(int, os.environ.get("MSLICE", f"0:{len(MARKERS)}").split(":")); jobs = [(a, b, mi) for mi in range(lo, hi) for a, b in arms]
with ThreadPoolExecutor(4) as ex: R = list(ex.map(run, jobs))
def pol(r):
    arm, mi, m, o, it, st, L0 = r
    try: placed, L1, _ = slp(it, m.best[1], o.W, 8.0); L1 = max(x for q in to_placements(it, placed) for x, _ in q["vertices"])
    except Exception as e: L1 = L0
    return dict(arm=arm, marker=mi, seed=seed, secs=secs, len_raw=L0, len_pol=min(L0, L1), evals=st["evals"], cpu_s=st["cpu_s"])
with ThreadPoolExecutor(4) as ex: rows = list(ex.map(pol, R))
with open(out, "a") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
print(f"seed {seed} done in {time.time()-t0:.0f}s")
