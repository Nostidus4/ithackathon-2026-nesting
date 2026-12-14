#!/usr/bin/env python3
"""Fixtures for kas-core io tests: expected instance numbers (1000 train sets) and Python-formatted outputs.
Run from repo root:  PYTHONPATH=src .venv/bin/python kas/scripts/gen_io_fixtures.py"""
import glob, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance
from nesting.solution import Solution, format_output
FIX = os.path.join(ROOT, "kas", "tests", "fixtures", "io")
os.makedirs(FIX, exist_ok=True)
exp = {}
for p in sorted(glob.glob(os.path.join(ROOT, "data/official_repo/train/set_*.json"))):
    i = load_instance(p)
    exp[i.name] = dict(L=i.L, W=i.W, A_set=i.A_set, ub=i.UB_area,
                       pieces=[dict(id=t.id, q=t.quantity, area=t.area, g=[float(t.centroid[0]), float(t.centroid[1])],
                                    rmax=t.rmax, bbox=[float(b) for b in t.bbox]) for t in i.pieces])
json.dump(exp, open(os.path.join(FIX, "instances_expected.json"), "w"))
print("instances", len(exp))
cases = []
for name in ["set_000033", "set_000037", "set_000041"]:
    i = load_instance(os.path.join(ROOT, f"data/official_repo/train/{name}.json"))
    sol = Solution.read_json(i, os.path.join(ROOT, f"results/bench/h3e/final_S2/{name}.json"))
    lay = [[p.set_id, p.type_index, p.theta, p.tx, p.ty] for p in sol.placements]
    # shuffle set ids to check renumbering
    lay = [[100 - r[0] if r[0] < 100 else r[0]] + r[1:] for r in lay]
    sol2 = Solution([type(sol.placements[0])(*r) for r in lay])
    exp_text = format_output(sol2.to_json_dict(i))
    json.dump(dict(instance=name, layout=lay), open(os.path.join(FIX, f"{name}.layout.json"), "w"))
    open(os.path.join(FIX, f"{name}.expected.json"), "w").write(exp_text)
    cases.append(name)
print(cases)
