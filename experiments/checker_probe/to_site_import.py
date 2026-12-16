"""Make a kas output importable by the BTC demo site (it-hackathon-2026.vercel.app).

The site's "Nạp bố trí" recovers a placement from `vertices` only for rotations 0/90/180/270
(index.js `rs`, tolerance 1e-5); otherwise it falls back to the fields `rotation`, `x`, `y`
(degrees CCW about the area centroid; x, y = lower-left of the 2R square around the centroid).
kas uses free rotation, so we add those three fields (same recovery as src/nesting/oracle.py)
and keep `set_id`, `piece_id`, `vertices` unchanged.

Usage: PYTHONPATH=src .venv/bin/python experiments/checker_probe/to_site_import.py INPUT.json OUTPUT.json DEST.json
"""
import json
import sys

from nesting.instance import load_instance
from nesting.oracle import oracle_check, to_oracle_job

inp, outp, dest = sys.argv[1:4]
inst = load_instance(inp)
out = json.load(open(outp))
job = to_oracle_job(inst, out)
assert "skip" not in job, job
assert len(job["placements"]) == len(out["placements"])
res = []
for pl, j in zip(out["placements"], job["placements"]):
    assert pl["piece_id"] == j["piece"]
    res.append({**pl, "rotation": j["rot"], "x": j["x"], "y": j["y"]})
json.dump({"placements": res}, open(dest, "w"))
r = oracle_check(inst, out)
print(dest, "placements", len(res), "sets", len({p["set_id"] for p in res}),
      "demo-checker valid", r.get("valid"), r.get("codes"))
