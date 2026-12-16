import sys; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from cv2 import *
def gap_feature(Xp_tr, ytr, nt_tr, Xp_te, nt_te, a=100, inner=5):
    """pattern-only ridge prediction of final n (OOF on train), gap = pred - n_t"""
    UBtr, UBte = Xp_tr[:, 0], Xp_te[:, 0]; oof = np.zeros(len(ytr))
    for tr, te in KFold(inner, shuffle=True, random_state=7).split(Xp_tr):
        Ztr, Zte = zs(Xp_tr[tr], Xp_tr[te]); oof[te] = ridge(Ztr, ytr[tr]/UBtr[tr], Zte, a)*UBtr[te]
    Ztr, Zte = zs(Xp_tr, Xp_te); pte = ridge(Ztr, ytr/UBtr, Zte, a)*UBte
    return (oof-nt_tr), (pte-nt_te)
def cv_gap(T, models, reps=4, K=3, with_pat=False):
    ks, Xp, Xt, nt, nf = load_labeled(T); UB = Xp[:, 0]; d = nf-nt; res = {m: [] for m in models}
    for rep in range(reps):
        for tr, te in KFold(5, shuffle=True, random_state=100+rep).split(Xp):
            gtr, gte = gap_feature(Xp[tr], nf[tr], nt[tr], Xp[te], nt[te])
            Ftr = np.hstack([Xt[tr], gtr[:, None]] + ([Xp[tr]] if with_pat else [])); Fte = np.hstack([Xt[te], gte[:, None]] + ([Xp[te]] if with_pat else []))
            for m in models:
                p = run_model(m, Ftr, d[tr], Fte, K); res[m].append(metrics(nt[te]+np.round(p["E"]), nf[te], UB[te]))
                if "arg" in p: res[m+"|argmax"] = res.get(m+"|argmax", []) + [metrics(nt[te]+p["arg"], nf[te], UB[te])]
    return {m: {k: float(np.mean([x[k] for x in v])) for k in v[0]} for m, v in res.items() if v}
if __name__ == "__main__":
    models = ["ridge_10", "ridge_30", "ridge_100", "gbtr_1_200", "logit_0.1", "logit_0.3", "logit_1", "logit_3"]
    for T in [2, 5]:
        for wp in [False, True]:
            r = cv_gap(T, models, with_pat=wp); top = sorted(r.items(), key=lambda kv: -kv[1]["exact"])[:5]
            print(f"T={T} gap+traj{'+pat' if wp else ''}", "  ".join(f"{m}:{v['exact']:.3f}/{v['MAPE']:.2f}" for m, v in top), flush=True)
