#!/usr/bin/env python3
"""Stand-in for the Rust nesting engine, so API tests run in seconds. Same protocol: a job as JSON on stdin; improving layouts as JSON
lines on stdout {"w", "t", "items": [[item_id, degrees, tx, ty], ...]}.

It never optimises: pieces are laid in one row (valid, just long). A warm start is echoed back unchanged, so pinned pieces keep their place.
FAKE_ENGINE_PERIODIC: 1 = periodic blocks of parallelograms, fail = an error for such jobs, otherwise the field is ignored like in an engine without it.
FAKE_ENGINE_SECONDS: how long it stays alive (default 0.3 s; capped by the job's own time) - set it high to test stopping.
"""
import json, os, sys, time

job = json.load(sys.stdin)
items = job["instance"]["items"]


def row_layout():
    cursor, placed = 0.0, []
    for it in items:
        deg = it["orientation"]["rotation"]["angles"][0]
        v = [[-x, -y] for x, y in it["shape"]["data"]] if deg == 180 else it["shape"]["data"]
        x0, y0 = min(x for x, _ in v), min(y for _, y in v)
        width = max(x for x, _ in v) - x0
        for _ in range(it["demand"]):
            placed.append([it["id"], deg, cursor - x0, -y0]); cursor += width + 1.0
    return cursor, placed


def periodic_layout():
    """Only for parallelograms of one height and one slant: they stand side by side along the slant, and so does the next copy of the block."""
    cursor, placed = 0.0, []
    for it in items:
        deg = it["orientation"]["rotation"]["angles"][0]
        v = [[-x, -y] for x, y in it["shape"]["data"]] if deg == 180 else it["shape"]["data"]
        y0 = min(y for _, y in v); foot = [x for x, y in v if y == y0]
        for _ in range(it["demand"]): placed.append([it["id"], deg, cursor - min(foot), -y0]); cursor += max(foot) - min(foot) + .01
    return cursor, placed


if job.get("periodic") and os.environ.get("FAKE_ENGINE_PERIODIC") == "fail": sys.exit("periodic: unknown")
if job.get("periodic") and os.environ.get("FAKE_ENGINE_PERIODIC") == "1": w, placed = periodic_layout()
elif job.get("warm"):
    w, placed = job["warm"]["strip_width"], [list(t) for t in job["warm"]["items"]]
else:
    w, placed = row_layout()
print(json.dumps({"w": w, "t": 0.0, "items": placed}), flush=True)
stay = float(os.environ.get("FAKE_ENGINE_SECONDS", "0.3"))
time.sleep(min(stay, job["explore"] + job["compress"]))
