import json, re, numpy as np
R = "/Users/mac/Documents/ITHackathon/results/bench"; S = 9e6
FT = json.load(open(f"{R}/ai_forecast/features_all.json")); NAMES = FT["names"]
TGRID = [0.1, 0.25, 0.5, 1, 2, 3, 5]
def parse(path):
    fb = None; com = []; done = None
    for l in open(path):
        m = re.search(r"fallback n=(\d+)/", l)
        if m: fb = int(m[1])
        m = re.search(r"\[\s*([\d.]+)s\] commit n=(\d+)/", l)
        if m: com.append((float(m[1]), int(m[2])))
        m = re.search(r"done n=(\d+)/", l)
        if m: done = int(m[1])
    return fb, com, done
TRAJ_NAMES = ["fb/UB", "n_t/UB", "UB-n_t", "ncommit_t", "t_first", "t_last", "gain_since_first/UB"] + [f"n@{g}/UB" for g in TGRID if g]
def traj(fb, com, UB, T):
    c = [(t, n) for t, n in com if t <= T]
    nt = max([fb] + [n for _, n in c])
    f = [fb/UB, nt/UB, UB-nt, len(c), com[0][0] if com else 100.0, c[-1][0] if c else 0.0, (nt - (c[0][1] if c else fb))/UB]
    for g in TGRID:
        if g <= T: f.append(max([fb] + [n for t, n in com if t <= g])/UB)
        else: f.append(nt/UB)
    return f, nt
def load_split(split, T, logfn, sets=None, feats=None):
    """returns dict with X_pat, X_traj, UB, n_final (if labelled), n_t"""
    ks = sorted(feats) if sets is None else sets
    Xp, Xt, nt, nf = [], [], [], []
    for k in ks:
        d = feats[k]; fb, com, done = parse(logfn(k)); x = d["x"]; f, n_t = traj(fb, com, x[0], T)
        Xp.append(x); Xt.append(f); nt.append(n_t); nf.append(d.get("n", np.nan))
    return ks, np.array(Xp), np.array(Xt), np.array(nt, float), np.array(nf, float)
def dev_log(k): return f"{R}/dev200/s0/new/{k}.log"
def eval_log(k): return f"{R}/eval200/s0/{k}.log"
def load_labeled(T):
    out = []
    for split, fn in [("dev", dev_log), ("eval", eval_log)]:
        out.append(load_split(split, T, fn, feats=FT["data"][split]))
    ks = [f"{s}:{k}" for s, o in zip(["dev", "eval"], out) for k in o[0]]
    return ks, *[np.vstack([o[i] for o in out]) if i < 3 else np.concatenate([o[i] for o in out]) for i in (1, 2, 3, 4)]
