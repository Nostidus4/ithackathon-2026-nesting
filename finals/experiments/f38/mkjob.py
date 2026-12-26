"""python experiments/f38/mkjob.py ORDER c1,c2,c3,c4 SECONDS SEED EXPLORE_FRAC OUT.json  -> engine job JSON (as MarkerRun builds it)."""
import json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items
D = os.path.join(os.path.dirname(__file__), "../../data")
name, cnt, secs, seed, fr, out = sys.argv[1], [int(x) for x in sys.argv[2].split(",")], float(sys.argv[3]), int(sys.argv[4]), float(sys.argv[5]), sys.argv[6]
o = Order.parse(json.load(open(f"{D}/{name}.json")), name); n = dict(zip(o.sizes, cnt)); it = build_items(o, n, "free")
json.dump(MarkerRun(o, it, secs, seed, int(os.environ.get("WORKERS", 1)), fr).job, open(out, "w"))
print(name, o.sizes, len(it), "item types", sum(cnt), "sets")
