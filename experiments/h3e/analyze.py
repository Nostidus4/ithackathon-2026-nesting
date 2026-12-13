"""Offline analysis: width/kit tables (best of S seeds) and DP n per config.  usage: analyze.py table | dp"""
import sys, os, json, collections, statistics
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/h3")
from h3lib import *
import h3
OUT = f"{ROOT}/results/bench/h3e"
SETS = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"]


def load():
    R = collections.defaultdict(dict)   # (set,k,T) -> {seed: width}
    for l in open(f"{OUT}/blocks.jsonl"):
        d = json.loads(l)
        if d["ok"]:
            R[(d["set"], d["k"], d["T"])][d["seed"]] = d["width"]
    return R


def best(R, s, k, T, S):
    w = [v for sd, v in R.get((s, k, T), {}).items() if sd < S]
    return min(w) if len(w) == S else None


def block(s, k, T, S, R):
    """best block (solution, width) among seeds 0..S-1"""
    c = [(v, sd) for sd, v in R[(s, k, T)].items() if sd < S]
    if len(c) < S: raise KeyError((s, k, T, S))
    sd = min(c)[1]
    pl = json.load(open(f"{OUT}/blocks/{s}_k{k}_T{T}_s{sd}.json"))
    return Solution([Placement(*p) for p in pl]), R[(s, k, T)][sd]


def table(R):
    p3 = {}
    for l in open(f"{ROOT}/results/bench/h3/p3.jsonl"):
        d = json.loads(l); p3[d["set"]] = {st["k"]: st["width"] for st in d["stages"]}
    print("k  T  S  n_inst  mean width/kit  (rel. to k=1 T=20 S=1)")
    base = {s: best(R, s, 1, 20, 1) for s in SETS}
    for k in (1, 2):
        for T in (10, 20, 40, 80):
            for S in (1, 2, 4):
                v = [(best(R, s, k, T, S) / k, base[s]) for s in SETS if best(R, s, k, T, S) and base[s]]
                if len(v) < 3: continue
                print(f"{k} {T:3d} {S}  {len(v):2d}  {statistics.mean(a for a, _ in v):7.1f}  {statistics.mean(a / b for a, b in v):.4f}")
    print("H3a p3 (sparrow_h3, 20s,2w): k=1 mean", statistics.mean(p3[s][1] for s in SETS if s in p3), "k=2/kit", statistics.mean(p3[s][2] / 2 for s in SETS if s in p3))


def n_for(inst, s, cfg, R, full=False):
    """cfg: list of (k,T,S). DP compose; returns (n, seq, lib)"""
    lib = {}
    for (k, T, S) in cfg:
        blk, w = block(s, k, T, S, R)
        x1 = xrange_(inst, blk)[1]
        lib[f"b{k}"] = (blk, k, x1)
    seq = h3.compose(inst, lib)
    nk = sum(lib[b][1] for b in seq)
    return nk, seq, lib


if __name__ == "__main__":
    R = load()
    if sys.argv[1] == "table":
        table(R)
    elif sys.argv[1] == "dp":
        p3 = {}
        for l in open(f"{ROOT}/results/bench/h3/p3.jsonl"):
            d = json.loads(l); p3[d["set"]] = d
        cfgs = []
        for T in (10, 20, 40, 80):
            for S in (1, 2, 4):
                cfgs.append([(1, T, S)])
        for T in (20, 40, 80):
            for S in (1, 2):
                for T1, S1 in ((T, S), (80, 4)):
                    cfgs.append([(1, T1, S1), (2, T, S)])
        res = {}
        for cfg in cfgs:
            tot = 0.0; m = 0; ns = {}
            for s in SETS:
                try:
                    inst = load_instance(inst_path(s))
                    n, seq, _ = n_for(inst, s, cfg, R)
                except KeyError:
                    continue
                ns[s] = n; tot += n / inst.UB_area; m += 1
            if m:
                print(cfg, m, "mean n/UB %.4f" % (tot / m), "H3a same sets %.4f" % (sum(p3[s]["H3a"]["n"] / p3[s]["UB"] for s in ns) / m),
                      "p3final %.4f" % (sum(p3[s]["final_n"] / p3[s]["UB"] for s in ns) / m), flush=True)
                res[json.dumps(cfg)] = ns
        json.dump(res, open(f"{OUT}/dp_results.json", "w"))
