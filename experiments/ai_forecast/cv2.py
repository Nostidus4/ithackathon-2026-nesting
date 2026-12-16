import sys, json, warnings; warnings.filterwarnings("ignore"); sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from common2 import *
from sklearn.model_selection import KFold
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import GradientBoostingRegressor, GradientBoostingClassifier
OUT = f"{R}/ai_forecast"
def zs(Xtr, Xte): mu, sd = Xtr.mean(0), Xtr.std(0)+1e-9; return (Xtr-mu)/sd, (Xte-mu)/sd
def ridge(Ztr, y, Zte, a):
    b = y.mean(); w = np.linalg.solve(Ztr.T@Ztr+a*np.eye(Ztr.shape[1]), Ztr.T@(y-b)); return Zte@w+b
def fit_pred(name, Ftr, dtr, Fte, K):
    Ztr, Zte = zs(Ftr, Fte)
    if name.startswith("ridge"): return ridge(Ztr, dtr, Zte, float(name.split("_")[1]))
    if name.startswith("gbtr"): _, d, n = name.split("_"); return GradientBoostingRegressor(max_depth=int(d), n_estimators=int(n), learning_rate=0.05, subsample=0.7, min_samples_leaf=5, random_state=0).fit(Ftr, dtr).predict(Fte)
    cl = np.clip(dtr, 0, K).astype(int)
    if name.startswith("logit"):
        m = LogisticRegression(C=float(name.split("_")[1]), max_iter=2000).fit(Ztr, cl)
    else:
        _, d, n = name.split("_"); m = GradientBoostingClassifier(max_depth=int(d), n_estimators=int(n), learning_rate=0.05, subsample=0.7, min_samples_leaf=5, random_state=0).fit(Ftr, cl)
    P = m.predict_proba(Zte if name.startswith("logit") else Fte); return P@m.classes_ , P, m.classes_   # expected delta, probs
def run_model(name, Ftr, dtr, Fte, K):
    r = fit_pred(name, Ftr, dtr, Fte, K)
    if isinstance(r, tuple): return dict(E=r[0], arg=r[2][r[1].argmax(1)].astype(float))
    return dict(E=r)
def metrics(npred, nf, UB):
    npred = np.minimum(np.maximum(npred, 1), UB); e = np.abs(S/npred-S/nf)/(S/nf)
    return dict(exact=(npred == nf).mean(), within1=(np.abs(npred-nf) <= 1).mean(), fab2=(e <= 0.02).mean(), fab5=(e <= 0.05).mean(), MAPE=e.mean()*100, MAEn=np.abs(npred-nf).mean())
def cv(T, featsel, models, reps=4, K=3):
    ks, Xp, Xt, nt, nf = load_labeled(T); UB = Xp[:, 0]
    F = {"pat+traj": np.hstack([Xp, Xt]), "traj": Xt, "pat+nt": np.hstack([Xp, (nt/UB)[:, None], Xt[:, 3:5]])}[featsel]
    d = nf-nt; res = {m: [] for m in models}; res["raw_nt"] = []; res["const"] = []
    for rep in range(reps):
        for tr, te in KFold(5, shuffle=True, random_state=100+rep).split(F):
            preds = {m: run_model(m, F[tr], d[tr], F[te], K) for m in models}
            res["raw_nt"].append(metrics(nt[te], nf[te], UB[te])); res["const"].append(metrics(np.round((nf[tr]/UB[tr]).mean()*UB[te]), nf[te], UB[te]))
            for m in models:
                p = preds[m]; res[m].append(metrics(nt[te]+np.round(p["E"]), nf[te], UB[te]))
                if "arg" in p: res[m+"|argmax"] = res.get(m+"|argmax", []) + [metrics(nt[te]+p["arg"], nf[te], UB[te])]
            # ensembles of E
            for combo in [("ridge_30", "gbtr_2_150"), ("ridge_30", "logit_0.3"), ("ridge_30", "gbtr_2_150", "logit_0.3")]:
                if all(c in preds for c in combo): res["ens:"+"+".join(combo)] = res.get("ens:"+"+".join(combo), []) + [metrics(nt[te]+np.round(np.mean([preds[c]["E"] for c in combo], 0)), nf[te], UB[te])]
    return {m: {k: float(np.mean([x[k] for x in v])) for k in v[0]} for m, v in res.items() if v}
if __name__ == "__main__":
    models = ["ridge_3", "ridge_10", "ridge_30", "ridge_100", "gbtr_1_200", "gbtr_2_150", "logit_0.03", "logit_0.1", "logit_0.3", "logit_1", "gbtc_2_100"]
    allres = {}
    for T in [1, 2, 3, 5]:
        for fs in ["pat+traj", "traj"]:
            r = cv(T, fs, models); allres[f"T={T}|{fs}"] = r
            top = sorted(r.items(), key=lambda kv: -kv[1]["exact"])[:5]
            print(f"T={T} {fs}", "  ".join(f"{m}:{v['exact']:.3f}/{v['MAPE']:.2f}" for m, v in top), "| raw", round(r["raw_nt"]["exact"], 3), "const", round(r["const"]["exact"], 3), flush=True)
    json.dump(allres, open(f"{OUT}/cv_two_stage_v3.json", "w"), indent=1)
