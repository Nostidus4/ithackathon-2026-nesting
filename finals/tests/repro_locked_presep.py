"""Repro: kind=renest with locked pieces fails in the engine ("presep: could not separate the warm start").
Run from finals/:  ../.venv/bin/python experiments/with_lock.py ../.venv/bin/python tests/repro_locked_presep.py
Layout = a valid free-mode marker of sample 228 (counts S2 M1 L1, 88 pieces). Locking pieces 0..39 works, locking
every second piece (0,2,4,...) or all but piece 0 makes every engine run exit with the presep error, so the job is "infeasible"."""

import json, sys

sys.path.insert(0, ".")
from server.runner import run_job
from server.core import ROOT

f = json.load(open("tests/fixtures/renest_228_free.json"))
inp = json.load(open(ROOT / "data" / (f["sample"] + ".json")))
for name, locked in [
    ("first 40", list(range(40))),
    ("every second", list(range(0, 88, 2))),
    ("all but 0", list(range(1, 88))),
]:
    j = run_job(
        {
            "kind": "renest",
            "input": inp,
            "name": f["sample"],
            "mode": f["mode"],
            "limits": {"max_layers": None, "max_sets": None, "max_length": None},
            "time_budget_s": 6,
            "placements": f["placements"],
            "locked": locked,
        }
    )
    print(f"{name:14s} -> {j.status} {j.error or ''}")
