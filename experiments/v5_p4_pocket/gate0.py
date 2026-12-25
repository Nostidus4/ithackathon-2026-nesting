import json, sys, time, os
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(__file__))
import pocket
OUT = f"{pocket.ROOT}/.claude/worktrees/probes/results/bench/v5_p4_pocket"
CTRL = "000339,000043,000890,000450,000444,000832,000547,000768,000902,000422,000290,000200,000882,000589,000874,000266".split(",")
def sets():
    s = ["set_" + c for c in CTRL]
    for i in range(0, 1000, 12):
        n = f"set_{i:06d}"
        if n not in s: s.append(n)
    return s
def one(s):
    t0 = time.time()
    x, ps, ak = pocket.load(s)
    r = dict(set=s, n_types=len(ps))
    for mode in ("large", "all"):
        plans, pk = pocket.plan_set(ps, ak, mode)
        r[mode] = dict(pocket_share=pk, absorbed=sum(p["absorbed"] for p in plans), n_hosts=len(plans),
                       n_guest_types=len({j for p in plans for j, _, _ in p["guests"]}))
    r["small_share"] = sum(p["q"] * p["area"] for p in ps if p["copy"] < 0.03) / ak
    r["sec"] = time.time() - t0
    print(json.dumps(r), flush=True); return r
if __name__ == "__main__":
    ss = sets(); print(len(ss), flush=True)
    with Pool(2) as p: rs = p.map(one, ss, chunksize=1)
    json.dump(rs, open(f"{OUT}/gate0.json", "w"), indent=1)
