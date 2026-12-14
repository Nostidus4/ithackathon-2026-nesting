"""usage: run_set.py <set> <k> <tag> [--budget 60] [--tit 5]   (one set; periodic search + composition at 20 s / 60 s snapshots)"""
import sys, json, argparse, subprocess, time
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/periodic")
from periodic import run
from compose import *
ap = argparse.ArgumentParser(); ap.add_argument("set"); ap.add_argument("k", type=int); ap.add_argument("tag")
ap.add_argument("--budget", type=float, default=60); ap.add_argument("--tit", type=float, default=5)
a = ap.parse_args()
inst = load_instance(inst_path(a.set))
up0 = subprocess.run("uptime", capture_output=True, text=True).stdout.strip()
lg, snaps = run(a.set, a.k, a.budget, a.tit, 300, a.tag)
row = dict(set=a.set, k=a.k, UB=inst.UB_area, w=lg["w"], P_rigid=lg["P_rigid"], uptime_start=up0,
           uptime_end=subprocess.run("uptime", capture_output=True, text=True).stdout.strip(), search_time=lg["time"])
R = load()
for tag, sn in snaps.items():
    r = compose_and_check(inst, a.set, sn["B"], sn["P"], sn["w"], a.k, R)
    row[tag] = dict(P=sn["P"], P_over_w=sn["P"] / lg["w"], **r)
row["n_acc2"] = None
for l in open(f"{ROOT}/results/bench/kas_gate2/acc2/summary.jsonl"):
    try: d = json.loads(l)
    except Exception: continue
    if d["set"] == a.set: row["n_acc2"] = d["rust_validate"]["n"]
print("ROW", json.dumps(row), flush=True)
with open(f"{ROOT}/results/bench/periodic/{a.tag}.jsonl", "a") as f: f.write(json.dumps(row) + "\n")
