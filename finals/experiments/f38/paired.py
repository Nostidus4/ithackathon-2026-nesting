"""F38 paired A/B at equal wall time: python experiments/f38/paired.py OUT.jsonl SECONDS SEEDS SEED0 'name=BIN;KEY=VAL;KEY=VAL' ...
Markers: 10 fixed (6 orders, 6-12 sets, 'free' mode), engine 1 worker. For each (seed, marker) all arms run at the same time (one process
per arm, <= 4 at once) so they see the same machine load. Appends one line per (arm, marker, seed): length of the engine's last layout (mm),
exact overlap check (server.polish._check), engine counters. Hold the machine lock around one invocation per (seed): experiments/with_lock.py.
Analyse: experiments/f38/stats.py OUT.jsonl BASE_ARM."""
import json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))
from server.core import Order, MarkerRun, build_items, to_placements, solid
from server.polish import _check
D = os.path.join(os.path.dirname(__file__), "../../data")
MARKERS = [("228", (2, 2, 1, 1)), ("228", (1, 1, 1, 0)), ("9968", (3, 3, 3, 3)), ("9968", (2, 2, 1, 1)), ("44720", (2, 2, 2, 2)), ("44720", (1, 2, 1, 0)),
           ("Z80252", (3, 3, 2, 2)), ("Z80252", (2, 1, 0, 0)), ("232161", (2, 2, 1, 1)), ("IN51", (2, 2, 1, 1)), ("IN51", (3, 3, 3, 3)), ("232161", (0, 2, 1, 0))]
out, secs, nseeds, seed0 = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4])
arms = []
for a in sys.argv[5:]:
    p = a.split(";"); name, binp = p[0].split("=", 1); arms.append((name, binp, dict(x.split("=", 1) for x in p[1:])))
only = os.environ.get("MSLICE"); lo, hi = map(int, only.split(":")) if only else (0, len(MARKERS))
def run(a):
    (name, binp, env), mi, seed = a; mk, cnt = MARKERS[mi]
    o = Order.parse(json.load(open(f"{D}/{mk}.json")), mk); n = dict(zip(o.sizes, cnt)); it = build_items(o, n, "free")
    m = MarkerRun(o, it, secs, seed * 100 + mi, int(os.environ.get("WORKERS", 1)), .5)
    e = dict(os.environ, MARKER_STATS="1", **env)
    t = time.time(); r = subprocess.run(["nice", "-n", "5", binp], input=json.dumps(m.job), capture_output=True, text=True, env=e); wall = time.time() - t
    last = json.loads([l for l in r.stdout.splitlines() if l.strip()][-1]); placed = [tuple(x) for x in last["items"]]
    st = json.loads(r.stderr.strip().splitlines()[-1]); pl = to_placements(it, m.best[1] if m.best else placed) if False else to_placements(it, __import__("server.core", fromlist=["_move"])._move(m.shapes, placed, o.W, back=True))
    L = max(x for q in pl for x, _ in q["vertices"]); worst, outside = _check([solid(q["vertices"]) for q in pl], o.W)
    return dict(arm=name, marker=mi, seed=seed, secs=secs, len_raw=L, overlap=worst, outside=outside, evals=st["evals"], moves=st["moves"], cpu_s=st["cpu_s"], wall=wall,
                util=sum(o.kit_area[s] * n[s] for s in n) / (L * o.W))
t0 = time.time()
for seed in range(seed0, seed0 + nseeds):
    for mi in range(lo, hi):
        with ThreadPoolExecutor(4) as ex: rows = list(ex.map(run, [(a, mi, seed) for a in arms]))
        with open(out, "a") as f:
            for r in rows: f.write(json.dumps(r) + "\n")
print(f"done in {time.time()-t0:.0f}s")
