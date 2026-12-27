"""Score runs the way the exam ranks (section 7): failed datasets first, then pooled utilisation.

    python experiments/report.py runs/base                 # one folder
    python experiments/report.py runs/base runs/new        # A/B: same datasets, modes, seeds, limits

Pooled utilisation = sum of piece area / sum of fabric area over the valid datasets. A dataset fails when the result is
invalid, infeasible or crashed. With several seeds the table shows mean and spread (min..max) of the pooled value.
"""

import json, statistics, sys
from collections import defaultdict
from pathlib import Path

DEV = ["228", "Z80252", "44720", "232161"]


def load(folder):
    rows = [json.loads(l) for l in open(Path(folder) / "results.jsonl")]
    return list({r["key"]: r for r in rows}.values())  # last line wins


def group(r):
    return (
        r["mode"],
        json.dumps(r["limits"], sort_keys=True),
        r["budget"],
        r["procs"],
        json.dumps(r["cfg"], sort_keys=True),
    )


def pooled(rows):
    ok = [r for r in rows if r["valid"]]
    a = sum(r["area_mm2"] for r in ok)
    f = sum(r["fabric_mm"] * r["W"] for r in ok)
    return (
        (a / f if f else 0.0),
        len(rows) - len(ok),
        sum(r["fabric_mm"] for r in ok) / 1000,
        sum(r.get("seconds", 0) for r in rows),
    )


def summary(rows, title):
    print(f"\n## {title}")
    for g, rs in sorted(
        defaultdict(list, {g: [r for r in rows if group(r) == g] for g in {group(r) for r in rows}}).items()
    ):
        mode, lim, budget, procs, cfg = g
        seeds = sorted({r["seed"] for r in rs})
        names = sorted({r["name"] for r in rs})
        print(
            f"\nmode {mode}  limits {lim}  budget {budget:g} s  procs {procs}  cfg {cfg}  commits {sorted({r.get('commit', '?') for r in rs})}"
        )
        print(f"{'dataset':20s} " + " ".join(f"{'seed ' + str(s):>9s}" for s in seeds) + f" {'mean':>8s} {'range':>7s}")
        for n in names:
            v = {r["seed"]: r for r in rs if r["name"] == n}
            cells = [
                (
                    f"{100 * v[s]['util']:8.2f}%"
                    if v[s]["valid"]
                    else f"{v[s]['status'] if v[s]['status'] != 'ok' else 'INVALID':>9s}"
                )
                if s in v
                else f"{'-':>9s}"
                for s in seeds
            ]
            u = [100 * v[s]["util"] for s in seeds if s in v and v[s]["valid"]]
            print(f"{n:20s} " + " ".join(cells) + (f" {statistics.mean(u):7.2f}% {max(u) - min(u):6.2f}" if u else ""))
        for label, pick in (
            ("POOLED all", names),
            ("POOLED dev", [n for n in names if n in DEV]),
            ("POOLED val", [n for n in names if n not in DEV]),
        ):
            if not pick or (label != "POOLED all" and len(pick) == len(names)):
                continue
            p = {s: pooled([r for r in rs if r["seed"] == s and r["name"] in pick]) for s in seeds}
            u = [100 * p[s][0] for s in seeds]
            print(
                f"{label:20s} "
                + " ".join(f"{x:8.2f}%" for x in u)
                + f" {statistics.mean(u):7.2f}% {max(u) - min(u):6.2f}"
            )
        p = {s: pooled([r for r in rs if r["seed"] == s]) for s in seeds}
        print(f"{'failed datasets':20s} " + " ".join(f"{p[s][1]:9d}" for s in seeds))
        print(f"{'fabric (m)':20s} " + " ".join(f"{p[s][2]:9.2f}" for s in seeds))
        print(f"{'time (min)':20s} " + " ".join(f"{p[s][3] / 60:9.1f}" for s in seeds))


def ab(A, B, fa, fb):
    """Paired comparison on runs present in both folders (same dataset, mode, seed, limits). cfg, budget and commit may differ."""
    pk = lambda r: (r["name"], r["mode"], r["seed"], json.dumps(r["limits"], sort_keys=True))
    a = {pk(r): r for r in A}
    b = {pk(r): r for r in B}
    common = sorted(set(a) & set(b))
    print(f"\n## A/B  A = {fa}  B = {fb}  ({len(common)} paired runs)")
    if not common:
        print("no runs in common")
        return
    print(f"{'dataset':20s} {'mode':8s} seed {'A':>8s} {'B':>8s} {'B-A':>7s}")
    for k in common:
        ra, rb = a[k], b[k]
        ua = 100 * ra.get("util", 0) * ra["valid"]
        ub = 100 * rb.get("util", 0) * rb["valid"]
        print(
            f"{k[0]:20s} {k[1]:8s} {k[2]:4d} {ua:7.2f}% {ub:7.2f}% {ub - ua:+7.2f}"
            + ("" if ra["valid"] and rb["valid"] else "   <- failed run")
        )
    for label, pick in (("all", None), ("dev", True), ("val", False)):
        ks = [k for k in common if pick is None or (k[0] in DEV) == pick]
        if not ks:
            continue
        pa, pb = pooled([a[k] for k in ks]), pooled([b[k] for k in ks])
        d = 100 * (pb[0] - pa[0])
        print(
            f"POOLED {label:4s} A {100 * pa[0]:.2f}% (failed {pa[1]})  B {100 * pb[0]:.2f}% (failed {pb[1]})  B-A {d:+.2f} pts  fabric {pb[2] - pa[2]:+.2f} m"
        )
    print(
        "Team rule: GO when pooled dev rises by >= 0.20 pts and val does not drop, same budget and machine. Check the seed range above before trusting a small gain."
    )


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    data = [load(f) for f in sys.argv[1:]]
    for f, rows in zip(sys.argv[1:], data):
        summary(rows, f)
    if len(data) == 2:
        ab(data[0], data[1], sys.argv[1], sys.argv[2])
