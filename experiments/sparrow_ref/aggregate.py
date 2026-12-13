"""Aggregate sparrow_ref results into a markdown table + stats (stdout)."""
import json
import os
import sys
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/src")
from nesting.instance import load_instance
import statistics as st

OUT = "/Users/mac/Documents/ITHackathon/results/bench/sparrow_ref"


def load(tag):
    p = f"{OUT}/{tag}_summary.jsonl"
    return {d["set"]: d for d in map(json.loads, open(p))} if os.path.exists(p) else {}


def runs(tag):
    p = f"{OUT}/{tag}.jsonl"
    return [json.loads(l) for l in open(p)] if os.path.exists(p) else []


a, b = load("a120"), load("b600")
ra, rb = runs("a120"), runs("b600")
print("| set | types/pieces per kit | UB | n@120s | n/UB | len(n) mm | density | wall s | valid | tried n (len mm) | n@600s | n/UB | len | density | wall s |")
print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
I = {s: load_instance(f"/Users/mac/Documents/ITHackathon/data/official_repo/train/{s}.json") for s in a}
ratios_a, ratios_b, dens_a, dens_b, ratios_a_sub = [], [], [], [], []
for s, d in a.items():
    br = d["best_res"]
    tr = ", ".join(f"{r['n']}({r['len']:.0f})" for r in ra if r["set"] == s and r["status"] == "ok")
    na = d["best_n"]
    ratios_a.append(na / d["UB"])
    if br:
        dens_a.append(br["density"])
    row = f"| {s} | {len(I[s].pieces)}t/{I[s].pieces_per_set}p | {d['UB']} | {na} | {na/d['UB']:.3f} | " \
          + (f"{br['len']:.0f} | {br['density']:.3f} | {br['wall_s']:.0f} | {br['valid']} | " if br else "- | - | - | - | ") + tr + " | "
    if s in b:
        e = b[s]
        nb = e["best_n"]
        er = e["best_res"]
        ratios_b.append(nb / d["UB"])
        ratios_a_sub.append(na / d["UB"])
        if er:
            dens_b.append(er["density"])
            row += f"{nb} | {nb/d['UB']:.3f} | {er['len']:.0f} | {er['density']:.3f} | {er['wall_s']:.0f} |"
        else:
            row += f"{nb} (=a) | {nb/d['UB']:.3f} | - | - | - |"
    else:
        row += " | | | | |"
    print(row)
print()
print("mean n/UB @120s (all %d): %.4f ; mean best-run density: %.4f" % (len(ratios_a), st.mean(ratios_a), st.mean(dens_a)))
if ratios_b:
    print("subset (%d): mean n/UB @120s %.4f vs @600s %.4f ; mean density 600s %.4f" %
          (len(ratios_b), st.mean(ratios_a_sub), st.mean(ratios_b), st.mean(dens_b) if dens_b else 0))
print("runs a120: %d, invalid(not fits) runs: %d, any validator error other than OUT_OF_SHEET: %d" % (
    len(ra), sum(1 for r in ra if not r.get("fits", True)),
    sum(1 for r in ra for e in r.get("errors", []) if not e.startswith("OUT_OF_SHEET"))))
print("feasible-run min gaps: min %.6f" % min(r["min_gap"] for r in ra + rb if r.get("fits") and r.get("valid")))
print("load_start range (a): %.0f-%.0f median %.0f" % (min(r["load_start"] for r in ra), max(r["load_start"] for r in ra), st.median(r["load_start"] for r in ra)))
