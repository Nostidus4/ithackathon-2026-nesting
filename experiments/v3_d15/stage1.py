#!/usr/bin/env python3
"""V3-D15 stage 1: offline compaction (x-push vs full) of the baseline layouts.

usage: stage1.py KAS_BIN DEV50_JSON OUT_DIR [--layouts DIR] [--train DIR] [--time S]
Writes OUT_DIR/stage1.json (per set) and prints a markdown table.  Needs data/official_repo (not in the repo).
"""
import json, subprocess, sys, os, argparse, statistics as st

ap = argparse.ArgumentParser()
ap.add_argument("kas"); ap.add_argument("dev50"); ap.add_argument("out")
ap.add_argument("--layouts", default="results/bench/dev200/s0/new")
ap.add_argument("--train", default="data/official_repo/train")
ap.add_argument("--time", type=float, default=120.0)
ap.add_argument("--modes", default="xpush,full,lp,lp+full")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
MODES = a.modes.split(',')
sets = json.load(open(a.dev50))["sets"]
rows = []
for s in sets:
    r = {"set": s}
    for mode in MODES:
        o = os.path.join(a.out, f"{s}_{mode.replace('+','_')}.json")
        cmd = [a.kas, "compact", "--instance", f"{a.train}/{s}.json", "--layout", f"{a.layouts}/{s}.json",
               "--out", o, "--compact-mode", mode, "--compact-time", str(a.time)]
        p = subprocess.run(cmd, capture_output=True, text=True)
        try:
            j = json.loads(p.stdout.strip().splitlines()[-1])
        except Exception:
            j = {"error": p.stderr[-300:]}
        v = subprocess.run([a.kas, "validate", "--instance", f"{a.train}/{s}.json", "--output", o, "--json"], capture_output=True, text=True)
        try:
            vj = json.loads(v.stdout)
        except Exception:
            vj = {"valid": False}
        j["validate"] = {k: vj.get(k) for k in ("valid", "n", "min_gap", "n_errors")}
        r[mode] = j
    rows.append(r)
    print(s, {m: (round(r[m].get("gain_mm", -1), 2), round(r[m].get("secs", -1), 1), r[m]["validate"]["valid"]) for m in MODES}, flush=True)
json.dump(rows, open(os.path.join(a.out, "stage1.json"), "w"), indent=1)
for m in MODES:
    g = [r[m]["gain_mm"] for r in rows if "gain_mm" in r[m]]
    t = [r[m]["secs"] for r in rows if "secs" in r[m]]
    ok = sum(1 for r in rows if r[m]["validate"]["valid"] and r[m]["validate"]["n"] == r[m].get("n_in"))
    print(f"{m}: n={len(g)} mean={st.mean(g):.2f} median={st.median(g):.2f} max={max(g):.2f} min={min(g):.2f} mean_secs={st.mean(t):.2f} max_secs={max(t):.2f} valid_same_n={ok}/{len(rows)}")
