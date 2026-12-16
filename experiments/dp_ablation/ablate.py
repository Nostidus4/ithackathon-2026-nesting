"""DP-composition ablation (offline, single-threaded). Library = Q4 '+all_rot' (H3e k1,k2 T80 seeds0,1 + Q4 fresh k3,k4, hier k2, + rot180 of each).
Computes per set: n for naive tiling, rot-alternation tiling, greedy (largest-k-first), full DP. Offsets cached in pickle."""
import sys, os, json, pickle, time
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/q4")
from q4eval import *
L = 6000.0
CACHE = "/Users/mac/Documents/ITHackathon/results/bench/dp_ablation"; os.makedirs(CACHE, exist_ok=True)

def fit_n(lib, off, seq):
    """kits of the longest feasible prefix of seq; extent via offsets"""
    x = 0.0; kits = 0
    for i, b in enumerate(seq):
        if i: x += off[(seq[i-1], b)]
        if x + lib[b][2] > L: break
        kits += lib[b][1]
    return kits

def tile(lib, off, pattern, nmax=400):
    seq = []
    while len(seq) < nmax:
        seq += pattern
        if fit_n(lib, off, seq) < sum(lib[b][1] for b in seq): break   # overflow
    return fit_n(lib, off, seq)

def greedy(lib, off, names_by_k, rot):
    """append blocks of largest k while they fit; then next k; each step picks the allowed block minimising new extent."""
    seq = []; x = 0.0; kits = 0
    for k in (4, 3, 2, 1):
        cands = [n for n in names_by_k[k] if rot or not n.endswith("R")]
        if not cands: continue
        while True:
            best = None
            for b in cands:
                nx = 0.0 if not seq else x + off[(seq[-1], b)]
                if nx + lib[b][2] <= L and (best is None or nx + lib[b][2] < best[0]): best = (nx + lib[b][2], nx, b)
            if best is None: break
            _, x, b = best; seq.append(b); kits += k
    return kits, seq

def run_set(s):
    inst = load_instance(inst_path(s))
    lib = get_lib(s, inst, "+all_rot")
    cf = f"{CACHE}/off_{s}.pkl"
    if os.path.exists(cf): off = pickle.load(open(cf, "rb"))
    else:
        off = offsets(inst, lib); pickle.dump(off, open(cf, "wb"))
    names = list(lib); base = [n for n in names if not n.endswith("R")]
    byk = {k: [n for n in names if lib[n][1] == k] for k in (1,2,3,4)}
    row = dict(set=s, UB=inst.UB_area, widths={n: round(lib[n][2], 2) for n in names}, nblocks=len(base))
    # (1) naive: best single non-rot block repeated, no alternation
    row["naive"] = max(tile(lib, off, [b]) for b in base)
    row["naive_best"] = max(base, key=lambda b: tile(lib, off, [b]))
    # (1b) naive restricted to k=1 block (pure per-kit step-and-repeat)
    row["naive_k1"] = max(tile(lib, off, [b]) for b in base if lib[b][1] == 1)
    # (2) alternation b, bR, b, bR ... (either start)
    alt = []
    for b in base:
        for a, c in ((b, b + "R"), (b + "R", b)): alt.append((tile(lib, off, [a, c]), b))
    row["alt"] = max(alt)[0]; row["alt_best"] = max(alt)[1]
    # (3) greedy largest-k first; no rot / with rot
    row["greedy"] = greedy(lib, off, byk, False)[0]
    row["greedy_rot"] = greedy(lib, off, byk, True)[0]
    # (4) full DP, and DP without rot180
    r = min_extent(lib, off, inst.UB_area + 2)
    row["dp"] = max(K for K, (e, _) in r.items() if e <= L)
    nr = {n: lib[n] for n in base}; offn = {(a, b): off[(a, b)] for a in base for b in base}
    r2 = min_extent(nr, offn, inst.UB_area + 2)
    row["dp_norot"] = max(K for K, (e, _) in r2.items() if e <= L)
    return row

if __name__ == "__main__":
    out = open(f"{CACHE}/ablation.jsonl", "a")
    done = {json.loads(l)["set"] for l in open(f"{CACHE}/ablation.jsonl")} if os.path.getsize(f"{CACHE}/ablation.jsonl") else set()
    for s in SETS:
        if s in done: continue
        t = time.time(); row = run_set(s); row["t"] = round(time.time() - t, 1)
        out.write(json.dumps(row) + "\n"); out.flush(); print(s, {k: row[k] for k in ("UB","naive","naive_k1","alt","greedy","greedy_rot","dp_norot","dp")}, row["t"], flush=True)
