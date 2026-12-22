#!/usr/bin/env python3
"""V3-D15: compare compaction methods on assembled (not compacted) n+1 plans dumped by a solver run
(KAS_DUMP_PLAN=DIR, written by compose_squeeze_until).  Success = extent <= 6000 and `kas validate` valid with n kits.

usage: dumps_eval.py KAS DUMP_DIR OUT_JSON [--train DIR] [--modes xpush,full,lp,slp,slp-rot] [--time 100] [--sets a,b,c]
"""
import json, os, re, subprocess, sys, argparse, glob
ap = argparse.ArgumentParser()
ap.add_argument("kas"); ap.add_argument("dumps"); ap.add_argument("out")
ap.add_argument("--train", default="data/official_repo/train")
ap.add_argument("--modes", default="xpush,full,lp,slp,slp-rot")
ap.add_argument("--time", type=float, default=100)
ap.add_argument("--sets", default="")
ap.add_argument("--best-only", action="store_true", help="only the dump with the smallest excess per set")
a = ap.parse_args()
want = set(a.sets.split(",")) if a.sets else None
files = sorted(glob.glob(os.path.join(a.dumps, "*.json")))
items = []
for f in files:
    m = re.match(r"(set_\d+)_n(\d+)_ex(-?[\d.]+)_\d+\.json", os.path.basename(f))
    if m and (want is None or m.group(1) in want):
        items.append((m.group(1), int(m.group(2)), float(m.group(3)), f))
if a.best_only:
    best = {}
    for it in items:
        k = it[0]
        # highest n first, then smallest excess
        if k not in best or (it[1], -it[2]) > (best[k][1], -best[k][2]):
            best[k] = it
    items = list(best.values())
rows = []
for s, n, ex, f in items:
    inst = f"{a.train}/{s}.json"
    r = {"set": s, "n": n, "excess": ex, "file": os.path.basename(f)}
    for mode in a.modes.split(","):
        o = f + f".{mode.replace('+','_')}.out"
        p = subprocess.run([a.kas, "compact", "--instance", inst, "--layout", f, "--out", o, "--compact-mode", mode, "--compact-time", str(a.time)], capture_output=True, text=True)
        try:
            j = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            j = {"error": p.stderr[-200:]}
        j["fits"] = j.get("extent_after", 1e9) <= 6000 - 0.01
        v = subprocess.run([a.kas, "validate", "--instance", inst, "--output", o, "--json"], capture_output=True, text=True)
        try: vj = json.loads(v.stdout)
        except Exception: vj = {}
        j["validate"] = {k: vj.get(k) for k in ("valid", "n", "min_gap")}
        j["rescued"] = bool(j["fits"] and vj.get("valid") and vj.get("n") == n)
        r[mode] = j
        os.remove(o) if os.path.exists(o) else None
    rows.append(r)
    print(s, n, ex, {m: (round(r[m].get("gain_mm", -1), 1), round(r[m].get("secs", -1), 1), r[m]["rescued"]) for m in a.modes.split(",")}, flush=True)
json.dump(rows, open(a.out, "w"), indent=1)
