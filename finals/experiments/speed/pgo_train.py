"""PGO training workload: ENGINE_BIN=<instrumented marker> python experiments/speed/pgo_train.py SECONDS
Uses sets that speed.py does NOT measure (282626, PPJ-QJM-002-100CT, dev3) plus a few from it with other size mixes and seeds."""
import json, os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items
D = os.path.join(os.path.dirname(__file__), "../../data")
secs = float(sys.argv[1])
JOBS = [("282626", 0, 1), ("PPJ-QJM-002-100CT", 1, 1), ("dev3-105-pcs", 0, 1), ("228", 0, 3), ("Z80252", 0, 2), ("44720", 0, 2), ("IN51", 1, 2), ("9968", 0, 2)]
def run(a):
    name, k, seed = a
    o = Order.parse(json.load(open(f"{D}/{name}.json")), name)
    cnt = [1 if i < 3 else 0 for i in range(len(o.sizes))] if k == 0 else [2 if i == 0 else 1 if i == 1 else 0 for i in range(len(o.sizes))]
    n = dict(zip(o.sizes, cnt)); it = build_items(o, n, "free")
    MarkerRun(o, it, secs, seed + 100, 1, .5).run()
with ThreadPoolExecutor(4) as ex: list(ex.map(run, JOBS))
