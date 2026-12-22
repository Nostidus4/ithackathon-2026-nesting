#!/usr/bin/env python3
"""V3-D15 stage 2: paired full-solver runs, --final-compact vs not (same binary, seed, time), sequential.

usage: stage2.py KAS_BIN SETS_JSON OUT_DIR [--train DIR] [--time 100] [--threads 2] [--slack 120] [--max-load 12]
SETS_JSON = list of set names.  Waits (max 30 min) while `uptime` 1-min load > --max-load before every run.
"""
import json, os, re, subprocess, sys, time, argparse

ap = argparse.ArgumentParser()
ap.add_argument("kas"); ap.add_argument("sets"); ap.add_argument("out")
ap.add_argument("--train", default="data/official_repo/train")
ap.add_argument("--time", type=float, default=100)
ap.add_argument("--threads", type=int, default=2)
ap.add_argument("--slack", type=float, default=120)
ap.add_argument("--compact-time", type=float, default=12)
ap.add_argument("--method", default="lp")
ap.add_argument("--max-load", type=float, default=12)
ap.add_argument("--seed", type=int, default=0)
ap.add_argument("--max-wait", type=int, default=180, help="max number of 10 s load polls per run (then run anyway; the load is recorded)")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)

def load():
    return float(re.search(r"load averages?: ([\d.]+)", subprocess.run(["uptime"], capture_output=True, text=True).stdout).group(1))

def area(v):
    return abs(sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1] for i in range(len(v)))) / 2

def run(s, flag):
    tag = "flag" if flag else "base"
    for _ in range(a.max_wait):
        if load() <= a.max_load: break
        time.sleep(10)
    ld = load()
    inst = f"{a.train}/{s}.json"
    outp = os.path.join(a.out, f"{s}_{tag}.json")
    cmd = [a.kas, "--input", inst, "--output", outp, "--time", str(a.time), "--seed", str(a.seed), "--threads", str(a.threads)]
    if flag:
        cmd += ["--final-compact", "--compact-slack", str(a.slack), "--compact-time", str(a.compact_time), "--compact-method", a.method]
    t0 = time.time()
    p = subprocess.run(cmd, capture_output=True, text=True)
    wall = time.time() - t0
    open(os.path.join(a.out, f"{s}_{tag}.log"), "w").write(p.stderr)
    v = json.loads(subprocess.run([a.kas, "validate", "--instance", inst, "--output", outp, "--json"], capture_output=True, text=True).stdout)
    d = json.load(open(inst))
    aset = sum(q["quantity"] * area(q["vertices"]) if "vertices" in q else q["quantity"] * 3.141592653589793 * q["radius"] ** 2 for q in d["pieces"])
    log = p.stderr
    ex = re.findall(r"excess=(-?[\d.]+)", log)
    comp = re.findall(r"kas: compact n=(\d+) excess (-?[\d.]+) -> (-?[\d.]+) mm .*? ([\d.]+)s", log)
    return {"set": s, "tag": tag, "n": v["n"], "valid": v["valid"], "min_gap": v["min_gap"], "util": v["n"] * aset / (d["L"] * d["W"]),
            "ub": int(re.findall(r"/(\d+)", re.findall(r"done n=\d+/\d+", log)[-1])[0]) if "done n=" in log else None,
            "phaseB_excess": float(ex[-1]) if ex else None, "compacts": [[int(c[0]), float(c[1]), float(c[2]), float(c[3])] for c in comp],
            "compact_secs": sum(float(c[3]) for c in comp), "squeeze_commit": "squeeze committed" in log, "wall": wall, "load": ld}

sets = json.load(open(a.sets))
res = []
done = set()
rp = os.path.join(a.out, "stage2.json")
if os.path.exists(rp):  # resume
    res = json.load(open(rp)); done = {(r["set"], r["tag"]) for r in res}
for i, s in enumerate(sets):
    for flag in ((True, False) if i % 2 == 0 else (False, True)):
        if (s, "flag" if flag else "base") in done:
            continue
        r = run(s, flag)
        res.append(r)
        print(json.dumps(r), flush=True)
        json.dump(res, open(os.path.join(a.out, "stage2.json"), "w"), indent=1)
