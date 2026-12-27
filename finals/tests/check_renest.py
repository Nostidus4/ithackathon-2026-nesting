"""Re-nest around locked pieces with the real engine: python experiments/with_lock.py python tests/check_renest.py   (from finals/)
Checks for several lock patterns: job done, plan valid, locked pieces unmoved, engine really improved or kept the layout."""

import copy, json, random, sys

sys.path.insert(0, ".")
from server.runner import run_job
from server.core import ROOT, area, rot

f = json.load(open("tests/fixtures/renest_228_free.json"))
inp = json.load(open(ROOT / "data" / (f["sample"] + ".json")))
base = f["placements"]
n = len(base)
bad = 0


def shifted(pl, i, dx, dy):
    pl = copy.deepcopy(pl)
    pl[i]["vertices"] = [[x + dx, y + dy] for x, y in pl[i]["vertices"]]
    return pl


big = max(range(n), key=lambda i: area(base[i]["vertices"]))
cases = [
    ("none", base, []),
    ("first 40", base, range(40)),
    ("every second", base, range(0, n, 2)),
    ("all but 0", base, range(1, n)),
    ("all", base, range(n)),
    ("dragged big piece, 1/3 locked", shifted(base, big, 60, 0), [i for i in range(0, n, 3) if i != big]),
    ("one deleted", base[1:], range(0, n - 1, 2)),
]
for name, pl, locked in cases:
    pl = copy.deepcopy(pl)
    before = copy.deepcopy(pl)
    locked = list(locked)
    j = run_job(
        {
            "kind": "renest",
            "input": inp,
            "name": "t",
            "mode": f["mode"],
            "limits": {"max_layers": None, "max_sets": None, "max_length": None},
            "time_budget_s": 8,
            "placements": pl,
            "locked": locked,
        }
    )
    if not j.plans:
        print(f"{name:32s} {j.status} {j.error}")
        bad += 1
        continue
    p = j.plans[0]
    q = p["markers"][0]["placements"]
    mv = 0.0
    for i in locked:
        a = before[i]
        mv = max(
            mv,
            min(
                max(max(abs(x - X), abs(y - Y)) for (x, y), (X, Y) in zip(a["vertices"], b["vertices"]))
                for b in q
                if (b["size"], b["piece_id"], b["set_id"]) == (a["size"], a["piece_id"], a["set_id"])
            ),
        )
    L0 = max(x for a in before for x, _ in a["vertices"])
    ok = p["validation"]["ok"] and mv < 0.001
    bad += not ok
    print(
        f"{name:32s} {j.status} valid {p['validation']['ok']} L {L0:.1f} -> {p['markers'][0]['length_mm']:.1f} locked moved {mv:.6f} improvements {len(j.trace)}"
    )
for mode in ("per_set", "one_way"):
    m = run_job(
        {
            "kind": "marker",
            "input": inp,
            "name": "t",
            "mode": mode,
            "limits": {"max_layers": None, "max_sets": None, "max_length": None},
            "time_budget_s": 12,
            "counts": {"S": 2, "M": 1, "L": 1},
        }
    )
    pl = m.plans[0]["markers"][0]["placements"]
    locked = list(range(0, len(pl), 2))
    before = copy.deepcopy(pl)
    j = run_job(
        {
            "kind": "renest",
            "input": inp,
            "name": "t",
            "mode": mode,
            "limits": {"max_layers": None, "max_sets": None, "max_length": None},
            "time_budget_s": 8,
            "placements": pl,
            "locked": locked,
        }
    )
    ok = bool(j.plans) and j.plans[0]["validation"]["ok"]
    q = j.plans[0]["markers"][0]["placements"] if j.plans else []
    same = all(any(b["vertices"] == before[i]["vertices"] for b in q) for i in locked)
    bad += not (ok and same)
    print(
        f"{mode:32s} {j.status} {j.error or ''} valid {ok} locked exact {same} L {m.plans[0]['markers'][0]['length_mm']:.1f} -> {j.plans[0]['markers'][0]['length_mm'] if j.plans else 0:.1f}"
    )
sys.exit(bad > 0)
