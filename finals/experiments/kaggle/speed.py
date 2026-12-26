"""Fixed engine workload to compare machines: python experiments/kaggle/speed.py [THREADS] -> mean utilisation over 8 fixed jobs of 8 s.
Same code and seeds everywhere; a faster CPU gives a higher mean (the engine is time-boxed)."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items, to_placements
D = os.path.join(os.path.dirname(__file__), "../../data")
JOBS = [("228", (1, 1, 1, 0)), ("54304", (0, 1, 1, 1)), ("IN51", (1, 1, 0, 0)), ("Z80252", (2, 1, 0, 0)), ("V3207-BLUE", (0, 1, 1, 0)), ("9968", (1, 0, 1, 0)), ("44720", (1, 1, 1, 1)), ("232161", (0, 2, 1, 0))]
def job(j):
    o = Order.parse(json.load(open(f"{D}/{j[0]}.json")), j[0]); n = dict(zip(o.sizes, j[1])); it = build_items(o, n, "free")
    r = MarkerRun(o, it, 8.0, 11, 1, .5).run(); L = max(x for q in to_placements(it, r[1]) for p in [q] for x, _ in p["vertices"])
    return sum(o.kit_area[s] * n[s] for s in n) / (L * o.W)
th = int(sys.argv[1]) if len(sys.argv) > 1 else 4; t = time.time()
with ThreadPoolExecutor(th) as ex: u = list(ex.map(job, JOBS))
print("threads", th, "mean util %.4f" % (sum(u) / len(u)), "per job", [round(x, 4) for x in u], "wall %.0f s" % (time.time() - t))
