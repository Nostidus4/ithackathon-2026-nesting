import sys, json; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from final_model import *; from common2 import *; from cv2 import metrics
OUT = f"{R}/ai_forecast"
def plan(nbuy, nf, Q=1000):
    sb, sn = np.ceil(Q/nbuy), np.ceil(Q/nf); return dict(short=(sb < sn).mean(), kit_short=(nbuy > nf).mean(), overbuy_pct=(sb.sum()-sn.sum())/sn.sum()*100, plan_exact=(sb == sn).mean(), net_m=(sb-sn).sum()*6)
if __name__ == "__main__":
    ks, Xp, Xt, nt, nf = load_labeled(5); UB = Xp[:, 0]
    rows = {k: [] for k in ["two_stage", "feat_only", "raw_nt", "const"]}; cons = {a: [] for a in [0.05, 0.1]}; pl = {}
    reps = 4
    for rep in range(reps):
        for tr, te in KFold(5, shuffle=True, random_state=100+rep).split(Xp):
            m = TwoStage().fit(Xp[tr], Xt[tr], nt[tr], nf[tr]); nc = m.cont(Xp[te], Xt[te], nt[te]); npt = point(nc, UB[te])
            fo = point(FeatOnly().fit(Xp[tr], nf[tr]).cont(Xp[te]), UB[te])
            cst = point(np.round((nf[tr]/UB[tr]).mean()*UB[te]), UB[te])
            for k, p in [("two_stage", npt), ("feat_only", fo), ("raw_nt", nt[te]), ("const", cst)]: rows[k].append(metrics(p, nf[te], UB[te]))
            nco, nfo = oof_cont(Xp[tr], Xt[tr], nt[tr], nf[tr], reps=2, seed=50+rep)
            for name, nb in [("point", npt), ("n-1", np.maximum(npt-1, 1))] + [(f"conf{int(a*100)}", n_safe(nc, conf_quantile(nco, nfo, a), UB[te])) for a in (0.05, 0.1)]:
                pl.setdefault(name, []).append(plan(nb, nf[te]))
    summ = {k: {m: float(np.mean([x[m] for x in v])) for m in v[0]} for k, v in rows.items()}
    psum = {k: {m: float(np.mean([x[m] for x in v])) for m in v[0]} for k, v in pl.items()}
    for k, v in summ.items(): print(k, {a: round(b, 3) for a, b in v.items()})
    for k, v in psum.items(): print("plan", k, {a: round(b, 3) for a, b in v.items()})
    json.dump(dict(metrics=summ, purchase=psum), open(f"{OUT}/cv_final.json", "w"), indent=1)
