"""Module density experiment: kit area / block area for m = 1..4 (periodic pitch P vs one-shot extent P0).
usage: PYTHONPATH=src:baselines python -m module_tiling.exp_density OUT.csv T_per_m [sets...]"""
import csv, json, math, os, random, sys, time
from nesting import load_instance
from module_tiling import solver as S
from module_tiling.engine import Engine, SC

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def main():
    out, T = sys.argv[1], float(sys.argv[2])
    sets = sys.argv[3:] or json.load(open(os.path.join(ROOT, "results/dataset_analysis/split.json")))["mini_30"]
    rows = []
    for name in sets:
        inst = load_instance(os.path.join(ROOT, "data/official_repo/train", name + ".json"))
        eng = Engine(inst)
        items = [eng.single_item(t.index) for t in inst.pieces for _ in range(t.quantity)]
        items.sort(key=lambda i: -i.area)
        for m in (1, 2, 3, 4):
            rng = random.Random(1)
            t0 = time.time()
            mod = S.search_module(eng, items, m, int(inst.W * SC), S.ANGLES4, T, rng, 0.35)
            if mod is None:
                continue
            A = inst.A_set * m
            r = dict(set=name, m=m, P0=mod["P0"] / SC, P=mod["P"] / SC,
                     dens0=A / (mod["P0"] / SC * inst.W), dens=A / (mod["P"] / SC * inst.W),
                     att=mod.get("att"), succ=mod.get("succ"), t=round(time.time() - t0, 1))
            rows.append(r)
            print(r, flush=True)
            with open(out, "w", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
                w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
