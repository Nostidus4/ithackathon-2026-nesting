"""Make finished markers for the polish test: python experiments/f7_gen.py OUTDIR SECONDS [procs]  (one engine core each)"""
import sys, json, os
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, '.')
from server.core import *
SPECS = [("228",(1,1,1,1)),("228",(2,2,2,2)),("Z80252",(1,1,1,1)),("Z80252",(3,3,3,3)),("44720",(1,2,1,0)),("232161",(2,2,1,1)),
         ("282626",(1,1,1,1)),("54304",(3,2,2,1)),("9968",(2,2,2,2)),("IN51",(1,1,1,1)),("PPJ-QJM-002-100CT",(3,3,3,3)),("V3207-BLUE",(2,3,3,2))]
def one(k):
    nm, c = SPECS[k]; o = Order.parse(json.load(open(f"data/{nm}.json")), nm)
    counts = dict(zip(SIZES, c)); counts = {s: n for s, n in counts.items() if n and s in o.order}
    it = build_items(o, counts, "free"); T = float(sys.argv[2])
    r = MarkerRun(o, it, T, seed=k + 1, workers=1, explore_frac=.5).run()
    json.dump({"name": nm, "counts": counts, "L": r[0], "placed": r[1]}, open(f"{sys.argv[1]}/m{k:02d}_{nm}.json", "w"))
    print(k, nm, counts, r[0], flush=True)
os.makedirs(sys.argv[1], exist_ok=True)
with ThreadPoolExecutor(int(sys.argv[3]) if len(sys.argv) > 3 else 3) as ex: list(ex.map(one, range(len(SPECS))))
