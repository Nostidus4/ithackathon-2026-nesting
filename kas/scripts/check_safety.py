#!/usr/bin/env python3
"""M4 gate: run Rust safety-batch on all python-valid corpus layouts, then verify with Python exact + node oracle.
Also: parallel_risk_pairs (validate-batch --risk) must be >0 for every python-valid/oracle-invalid layout.
Usage (repo root): PYTHONPATH=src .venv/bin/python kas/scripts/check_safety.py"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance
from nesting.validate import validate
from nesting.oracle import oracle_check_many
import numpy as np
FIX = os.path.join(ROOT, "kas", "tests", "fixtures", "parity")
man = json.load(open(os.path.join(FIX, "manifest.json")))
out = os.path.join(tempfile.gettempdir(), "kas_safety_out")
r = subprocess.run([os.path.join(ROOT, "kas/target/release/safety-batch"), os.path.join(FIX, "manifest.json"), out, "--only-valid"],
                   cwd=ROOT, capture_output=True, text=True)
assert r.returncode == 0, r.stderr
res = json.loads(r.stdout)["results"]
byid = {e["id"]: e for e in man}
# risk check on original layouts
rr = subprocess.run([os.path.join(ROOT, "kas/target/release/validate-batch"), os.path.join(FIX, "manifest.json"), "--risk"], cwd=ROOT, capture_output=True, text=True)
risk = {x["id"]: x.get("risk_pairs") for x in json.loads(rr.stdout)["results"]}
fp = [e for e in man if "oracle" in e and e["py"]["valid"] and not e["oracle"]["valid"]]
print("oracle false positives:", len(fp), "risk_pairs>0 for them:", sum(1 for e in fp if (risk[e["id"]] or 0) > 0))
tp = [e for e in man if "oracle" in e and e["py"]["valid"] and e["oracle"]["valid"] and e["group"] == "valid_src"]
print("oracle-valid originals flagged by risk (false alarms):", sum(1 for e in tp if (risk[e["id"]] or 0) > 0), "of", len(tp))
insts, items, ids = {}, [], []
bad = 0; maxdisp = 0.0
for x in res:
    e = byid[x["id"]]
    inst = insts.setdefault(x["instance"], load_instance(x["instance"]))
    o = json.load(open(os.path.join(out, x["id"] + ".json")))
    py = validate(inst, o, method="exact")
    if not py["valid"] or py["n"] != x["n_in"]:
        bad += 1; print("PY INVALID/n changed", x["id"], py["errors"][:2], py["n"], x["n_in"])
    # displacement vs original
    orig = json.load(open(os.path.join(ROOT, e["output"])))
    d = max(np.abs(np.asarray(a["vertices"]) - np.asarray(b["vertices"])).max() for a, b in zip(orig["placements"], o["placements"]) if "vertices" in a)
    maxdisp = max(maxdisp, d)
    items.append((inst, o)); ids.append(x["id"])
orc = []
for s in range(0, len(items), 20):
    orc += oracle_check_many(items[s:s + 20])
obad = [i for i, r_ in zip(ids, orc) if not r_["valid"]]
print(f"layouts {len(res)}  python-invalid-after {bad}  oracle-invalid-after {len(obad)} {obad[:5]}  max vertex displacement {maxdisp:.3g}")
print("risk_before>0:", sum(1 for x in res if x["risk_before"] > 0), " risk_after>0:", sum(1 for x in res if x["risk_after"] > 0),
      " max min_gap loss:", max(1.0 - (x["min_gap"] or 1) for x in res) if res else 0, " max secs", max(x["secs"] for x in res))
sys.exit(1 if bad or obad else 0)
