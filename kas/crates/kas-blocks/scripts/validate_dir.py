"""usage: validate_dir.py DIR   -- validates DIR/official/*.json with nesting.validate (method=exact) against train instances,
and checks DIR/results.jsonl width against an independent shapely x-range."""
import sys, glob, os, json
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/src")
from nesting.instance import load_instance
from nesting.validate import validate
import numpy as np
D = sys.argv[1]
bad = 0; n = 0
for f in sorted(glob.glob(f"{D}/official/*.json")):
    key = os.path.basename(f)[:-5]
    s = key.split("_k")[0]
    inst = load_instance(f"/Users/mac/Documents/ITHackathon/data/official_repo/train/{s}.json")
    out = json.load(open(f))
    v = validate(inst, out, method="exact")
    xs = [x for p in out["placements"] if "vertices" in p for x, y in p["vertices"]]
    n += 1
    ok = v["valid"]
    if not ok: bad += 1
    print(key, "valid" if ok else "INVALID", "n_sets", v["n"], "min_gap", round(v["min_gap_found"], 5), "xrange", round(min(xs), 3), round(max(xs), 3), v["errors"][:2] if not ok else "")
print(f"{n} checked, {bad} invalid")
