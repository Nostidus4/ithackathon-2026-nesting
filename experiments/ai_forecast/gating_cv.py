import sys, json; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from final_model import *; from common2 import *
OUT = f"{R}/ai_forecast"
ks, Xp, Xt, nt, nf = load_labeled(T_STOP); UB = Xp[:, 0]; N = len(nf)
reps = 5; rec = {k: [] for k in ["idx", "ok", "pmax", "pcls", "agree", "pcls_agree", "nc"]}
for r in range(reps):
    for tr, te in KFold(5, shuffle=True, random_state=3000+r).split(Xp):
        m = TwoStage().fit(Xp[tr], Xt[tr], nt[tr], nf[tr]); nc = m.cont(Xp[te], Xt[te], nt[te]); Er, P, cl = m.parts(Xp[te], Xt[te], nt[te])
        c = confidences(Er, P, cl, nt[te], nc); pt = point(nc, UB[te])
        rec["idx"].append(te); rec["ok"].append((pt == nf[te]).astype(float)); rec["nc"].append(nc)
        for k in c: rec[k].append(c[k])
R_ = {k: np.concatenate(v) for k, v in rec.items()}
print("pooled OOF exact", R_["ok"].mean(), len(R_["ok"]))
def curve(score, ok, target):
    o = np.argsort(-score); sc = score[o]; cum = np.cumsum(ok[o])/np.arange(1, len(ok)+1)
    # largest coverage with accuracy >= target (use thresholds at distinct score values)
    best = None
    for i in range(len(sc)-1, -1, -1):
        if i == len(sc)-1 or sc[i] != sc[i+1]:
            if cum[i] >= target: best = (sc[i], (i+1)/len(sc), cum[i]); break
    return best
out = {}
rng = np.random.default_rng(1)
for key in ["pmax", "pcls", "agree", "pcls_agree"]:
    out[key] = {}
    for tg in (0.90, 0.85):
        b = curve(R_[key], R_["ok"], tg)
        # split-half validation by instance: threshold from half A, evaluated on half B (and vice versa)
        halves = []
        for rep in range(20):
            perm = rng.permutation(N); A = np.isin(R_["idx"], perm[:N//2]); Bm = ~A
            bb = curve(R_[key][A], R_["ok"][A], tg)
            if bb: acc = R_["ok"][Bm][R_[key][Bm] >= bb[0]]; halves.append((len(acc)/Bm.sum(), acc.mean() if len(acc) else np.nan))
        out[key][str(tg)] = dict(threshold=None if b is None else float(b[0]), coverage=None if b is None else float(b[1]), acc=None if b is None else float(b[2]),
            splithalf_cov=float(np.nanmean([h[0] for h in halves])) if halves else None, splithalf_acc=float(np.nanmean([h[1] for h in halves])) if halves else None, splithalf_acc_min=float(np.nanmin([h[1] for h in halves])) if halves else None)
    print(key, {tg: {a: (round(b, 3) if b is not None else None) for a, b in v.items()} for tg, v in out[key].items()})
json.dump(out, open(f"{OUT}/gating_cv.json", "w"), indent=1)
