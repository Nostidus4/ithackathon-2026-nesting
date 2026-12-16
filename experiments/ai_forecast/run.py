import json, time, math, numpy as np, itertools
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import KFold
OUT = "/Users/mac/Documents/ITHackathon/results/bench/ai_forecast"
D = json.load(open(f"{OUT}/features_all.json")); NAMES = D["names"]
def mk(split):
    ks = sorted(D["data"][split]); X = np.array([D["data"][split][k]["x"] for k in ks]); n = np.array([D["data"][split][k]["n"] for k in ks], float)
    return ks, X, n
kd, Xd, nd = mk("dev"); ke, Xe, ne = mk("eval")
UBi = NAMES.index("UB"); UBd, UBe = Xd[:, UBi], Xe[:, UBi]
yd, ye = nd/UBd, ne/UBe
S = 6000*1500
print("n<=UB dev/eval:", (nd <= UBd).all(), (ne <= UBe).all(), "ratio mean dev %.4f eval %.4f; n range dev %d-%d eval %d-%d" % (yd.mean(), ye.mean(), nd.min(), nd.max(), ne.min(), ne.max()))
print("UB range dev", UBd.min(), UBd.max(), "eval", UBe.min(), UBe.max())

class Ridge:
    def __init__(s, alpha): s.a = alpha
    def fit(s, X, y):
        s.mu, s.sd = X.mean(0), X.std(0)+1e-12; Z = (X-s.mu)/s.sd; s.b = y.mean()
        s.w = np.linalg.solve(Z.T@Z + s.a*np.eye(Z.shape[1]), Z.T@(y-s.b)); return s
    def predict(s, X): return ((X-s.mu)/s.sd)@s.w + s.b
class Mean:
    def fit(s, X, y): s.m = y.mean(); return s
    def predict(s, X): return np.full(len(X), s.m)
class GBT:
    def __init__(s, **kw): s.kw = kw
    def fit(s, X, y): s.m = GradientBoostingRegressor(random_state=0, **s.kw).fit(X, y); return s
    def predict(s, X): return s.m.predict(X)
cands = {"mean": lambda: Mean()}
for a in [0.1, 1, 3, 10, 30, 100, 300, 1000]: cands[f"ridge_a{a}"] = (lambda a=a: Ridge(a))
for d, ne_, lr, ss in itertools.product([1, 2, 3], [100, 300], [0.03, 0.1], [0.7]):
    cands[f"gbt_d{d}_n{ne_}_lr{lr}"] = (lambda d=d, ne_=ne_, lr=lr, ss=ss: GBT(max_depth=d, n_estimators=ne_, learning_rate=lr, subsample=ss, min_samples_leaf=5))
# CV on dev only (5-fold x 3 repeats); metric = MAE of n/UB
cv = {}
for name, f in cands.items():
    m = []
    for rep in range(3):
        for tr, te in KFold(5, shuffle=True, random_state=rep).split(Xd):
            m.append(np.abs(f().fit(Xd[tr], yd[tr]).predict(Xd[te]) - yd[te]).mean())
    cv[name] = float(np.mean(m))
best_ridge = min([k for k in cv if k.startswith("ridge")], key=cv.get); best_gbt = min([k for k in cv if k.startswith("gbt")], key=cv.get)
print("CV MAE n/UB: mean %.4f; best ridge %s %.4f; best gbt %s %.4f" % (cv["mean"], best_ridge, cv[best_ridge], best_gbt, cv[best_gbt]))
chosen = min([best_ridge, best_gbt], key=cv.get); print("chosen by dev CV:", chosen)
models = {"baseline_mean": cands["mean"]().fit(Xd, yd), best_ridge: cands[best_ridge]().fit(Xd, yd), best_gbt: cands[best_gbt]().fit(Xd, yd)}

def metrics(pred_ratio, idx=None):
    idx = np.arange(len(ye)) if idx is None else idx
    p = np.clip(pred_ratio[idx], 0, 1)*UBe[idx]; npred = np.maximum(1, np.round(p)); a = ne[idx]
    return dict(MAE_ratio=np.abs(pred_ratio[idx]-ye[idx]).mean(), RMSE_ratio=np.sqrt(((pred_ratio[idx]-ye[idx])**2).mean()),
                exact_n=(np.minimum(npred, UBe[idx]) == a).mean(), MAE_n=np.abs(np.minimum(npred, UBe[idx])-a).mean(),
                MAPE_fabric=(np.abs(S/np.minimum(npred, UBe[idx]) - S/a)/(S/a)).mean()*100)
rng = np.random.default_rng(0); B = 2000; boots = rng.integers(0, len(ye), (B, len(ye)))
res = {}; preds = {}
for name, m in models.items():
    t0 = time.perf_counter(); p = np.array([m.predict(Xe[i:i+1])[0] for i in range(len(Xe))]); dt = (time.perf_counter()-t0)/len(Xe)
    preds[name] = p; pt = metrics(p); bs = [metrics(p, b) for b in boots]
    res[name] = {k: dict(v=float(pt[k]), lo=float(np.percentile([b[k] for b in bs], 2.5)), hi=float(np.percentile([b[k] for b in bs], 97.5))) for k in pt}
    res[name]["infer_ms_per_instance"] = dt*1e3
# paired diff vs baseline
for name in models:
    if name == "baseline_mean": continue
    for k in ["MAE_ratio", "MAE_n", "MAPE_fabric", "exact_n"]:
        d = [metrics(preds[name], b)[k]-metrics(preds["baseline_mean"], b)[k] for b in boots[:1000]]
        res[name][f"diff_vs_baseline_{k}"] = dict(v=float(res[name][k]["v"]-res["baseline_mean"][k]["v"]), lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5)))
# extra baselines: always predict n=UB (naive upper bound)
pu = np.ones(len(ye)); res["naive_n_eq_UB"] = {k: float(v) for k, v in metrics(pu).items()}
# Also feature-time (feature extraction) cost
import sys; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast"); from feats import features, TRAIN
t0 = time.perf_counter(); [features(f"{TRAIN}/{k}.json") for k in ke[:50]]; res["feature_extraction_ms_per_instance"] = (time.perf_counter()-t0)/50*1e3
# permutation importance on eval for chosen model & both
imp = {}
for name in [best_ridge, best_gbt]:
    m = models[name]; base = np.abs(m.predict(Xe)-ye).mean(); r = {}
    for j, fn in enumerate(NAMES):
        v = []
        for rep in range(30):
            Xp = Xe.copy(); Xp[:, j] = rng.permutation(Xp[:, j]); v.append(np.abs(m.predict(Xp)-ye).mean()-base)
        r[fn] = (float(np.mean(v)), float(np.std(v)))
    imp[name] = r
# association: univariate Spearman on dev+eval and ridge coefs, GBT PD
from scipy.stats import spearmanr
assoc = {}
Xall = np.vstack([Xd, Xe]); yall = np.concatenate([yd, ye])
for j, fn in enumerate(NAMES):
    if Xall[:, j].std() < 1e-12:
        assoc[fn] = dict(constant=True); continue
    rho = spearmanr(Xall[:, j], yall)[0]; rd = spearmanr(Xd[:, j], yd)[0]; re_ = spearmanr(Xe[:, j], ye)[0]
    sl = np.polyfit(Xall[:, j], yall, 1)[0]
    bs = [np.polyfit(Xall[b, j], yall[b], 1)[0] for b in rng.integers(0, len(yall), (500, len(yall)))]
    assoc[fn] = dict(rho_all=float(rho), rho_dev=float(rd), rho_eval=float(re_), slope=float(sl), slope_lo=float(np.percentile(bs, 2.5)), slope_hi=float(np.percentile(bs, 97.5)), sd=float(Xall[:, j].std()))
g = models[best_gbt]; pd_ = {}
for fn in ["concav", "bbox_fill", "maxdim_rel", "small_frac", "vert_mean", "kit_frac", "types", "asp_w", "UB", "Q"]:
    j = NAMES.index(fn); grid = np.percentile(Xall[:, j], [10, 25, 50, 75, 90]); v = []
    for gv in grid:
        Xp = Xall.copy(); Xp[:, j] = gv; v.append(float(g.predict(Xp).mean()))
    pd_[fn] = dict(grid=[float(x) for x in grid], pd=v)
# ridge coefs in original units
mr = models[best_ridge]; ridge_coef = {fn: float(mr.w[j]/mr.sd[j]) for j, fn in enumerate(NAMES)}
# planning demo
plan = {}
for name in [best_ridge, best_gbt, "baseline_mean"]:
    p = np.minimum(np.maximum(1, np.round(np.clip(preds[name], 0, 1)*UBe)), UBe)
    for Qk in [100, 1000]:
        sp = np.ceil(Qk/p); sa = np.ceil(Qk/ne); d = sp-sa
        plan[f"{name}|Q={Qk}"] = dict(exact=float((d == 0).mean()), off1=float((np.abs(d) == 1).mean()), off_gt1=float((np.abs(d) > 1).mean()),
            short=float((d < 0).mean()), over=float((d > 0).mean()), mean_abs_sheets=float(np.abs(d).mean()), total_actual_sheets=int(sa.sum()), total_pred_sheets=int(sp.sum()),
            total_abs_err_m=float(np.abs(d).sum()*6), net_err_m=float(d.sum()*6), net_err_pct=float(d.sum()/sa.sum()*100), mean_abs_pct_per_order=float((np.abs(d)/sa).mean()*100))
        pc = np.maximum(1, p-1); sc = np.ceil(Qk/pc); dc = sc-sa  # conservative: assume 1 kit/sheet fewer
        plan[f"{name}|Q={Qk}|cons(n_pred-1)"] = dict(exact=float((dc == 0).mean()), short=float((dc < 0).mean()), over=float((dc > 0).mean()), net_err_pct=float(dc.sum()/sa.sum()*100), total_abs_err_m=float(np.abs(dc).sum()*6))
json.dump(dict(cv=cv, chosen=chosen, best_ridge=best_ridge, best_gbt=best_gbt, eval=res, importance=imp, assoc=assoc, pd=pd_, ridge_coef=ridge_coef, plan=plan), open(f"{OUT}/results.json", "w"), indent=1)
# save model params
def tree(t): return dict(left=t.children_left.tolist(), right=t.children_right.tolist(), feat=t.feature.tolist(), thr=t.threshold.tolist(), val=t.value[:, 0, 0].tolist())
gm = models[best_gbt].m
params = dict(feature_names=NAMES, sheet=[6000, 1500], target="n/UB (kits per sheet divided by area upper bound)", post="n_pred=max(1,min(UB,round(clip(pred,0,1)*UB)))",
    baseline_mean_ratio=float(yd.mean()),
    ridge=dict(name=best_ridge, mu=mr.mu.tolist(), sd=mr.sd.tolist(), w=mr.w.tolist(), b=float(mr.b)),
    gbt=dict(name=best_gbt, init=float(gm.init_.constant_.ravel()[0]), lr=float(gm.learning_rate), trees=[tree(e[0].tree_) for e in gm.estimators_]),
    chosen=chosen, trained_on="dev-200 (kas results, cfg new, time 100, seed 0)")
json.dump(params, open(f"{OUT}/model_params.json", "w"))
# verify numpy-only reproduction
def gbt_pred(x):
    s = params["gbt"]["init"]
    for t in params["gbt"]["trees"]:
        i = 0
        while t["left"][i] != -1: i = t["left"][i] if x[t["feat"][i]] <= t["thr"][i] else t["right"][i]
        s += params["gbt"]["lr"]*t["val"][i]
    return s
print("json GBT repro max diff", max(abs(gbt_pred(x)-g.predict(x[None])[0]) for x in Xe))
print(json.dumps({k: res[k] for k in res if k != "naive_n_eq_UB"}, indent=1)[:6000]); print(res["naive_n_eq_UB"])
