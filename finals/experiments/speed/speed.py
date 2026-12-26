"""Engine speed benchmark. ENGINE_BIN=... python experiments/speed/speed.py PROCS SECONDS SEEDS [JOBS_N]
Runs JOBS x SEEDS engine processes (1 worker each), PROCS at a time. Prints evals per CPU second (engine counter,
MARKER_STATS=1) and final utilisation. Wrap in experiments/with_lock.py."""
import json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items, to_placements
D = os.path.join(os.path.dirname(__file__), "../../data")
JOBS = [("228", (1, 1, 1, 0)), ("54304", (0, 1, 1, 1)), ("IN51", (1, 1, 0, 0)), ("Z80252", (2, 1, 0, 0)), ("V3207-BLUE", (0, 1, 1, 0)), ("9968", (1, 0, 1, 0)), ("44720", (1, 1, 1, 1)), ("232161", (0, 2, 1, 0))]
procs, secs, seeds = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
JOBS = JOBS[:int(sys.argv[4])] if len(sys.argv) > 4 else JOBS
os.environ["MARKER_STATS"] = "1"
def run(a):
    (name, cnt), seed = a
    o = Order.parse(json.load(open(f"{D}/{name}.json")), name); n = dict(zip(o.sizes, cnt)); it = build_items(o, n, "free")
    m = MarkerRun(o, it, secs, seed, 1, .5); t = time.time(); r = m.run(); wall = time.time() - t
    L = max(x for q in to_placements(it, r[1]) for p in [q] for x, _ in p["vertices"])
    st = json.loads(m.err.strip().splitlines()[-1])
    return name, seed, sum(o.kit_area[s] * n[s] for s in n) / (L * o.W), st["evals"] / st["cpu_s"], st["evals"] / wall
t = time.time()
with ThreadPoolExecutor(procs) as ex: R = list(ex.map(run, [(j, s) for s in range(seeds) for j in JOBS]))
ev = sum(r[3] for r in R) / len(R); u = sum(r[2] for r in R) / len(R)
per = {}
for r in R: per.setdefault(r[0], []).append(r[3])
print(f"procs {procs} secs {secs} runs {len(R)}  evals/cpu-s mean {ev:.0f}  evals/wall-s {sum(r[4] for r in R)/len(R):.0f}  util mean {u:.4f}  wall {time.time()-t:.0f}s")
print("per job evals/cpu-s", {k: round(sum(v) / len(v)) for k, v in per.items()})
