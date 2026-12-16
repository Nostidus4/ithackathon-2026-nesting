import json, re, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, shutil, os
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import KFold
R = "/Users/mac/Documents/ITHackathon/results/bench"; OUT = f"{R}/ai_forecast"
D = json.load(open(f"{OUT}/features_all.json")); NAMES = D["names"]; S = 9e6
TS = [0.5, 1, 2, 5, 10]
def logpath(split, s): return f"{R}/dev200/s0/new/{s}.log" if split == "dev" else f"{R}/eval200/s0/{s}.log"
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
def build(split):
    ks = sorted(D["data"][split]); X = np.array([D["data"][split][k]["x"] for k in ks]); n = np.array([D["data"][split][k]["n"] for k in ks], float)
    NT = np.zeros((len(ks), len(TS))); t1 = np.zeros(len(ks)); mism = 0
    for i, k in enumerate(ks):
        fb, com, done = parse(logpath(split, k)); mism += (done != n[i])
        t1[i] = com[0][0] if com else 100.0
        for j, T in enumerate(TS): NT[i, j] = max([fb] + [c for t, c in com if t <= T])
    return ks, X, n, NT, t1, mism
kd, Xd, nd, NTd, t1d, m1 = build("dev"); ke, Xe, ne, NTe, t1e, m2 = build("eval")
print("log-vs-summary final n mismatches", m1, m2)
UBd, UBe = Xd[:, 0], Xe[:, 0]; yd, ye = nd/UBd, ne/UBe
print("first-commit time dev median %.2f p90 %.2f max %.2f; eval median %.2f p90 %.2f" % (np.median(t1d), np.percentile(t1d, 90), t1d.max(), np.median(t1e), np.percentile(t1e, 90)))
class Ridge:
    def __init__(s, a): s.a = a
    def fit(s, X, y):
        s.mu, s.sd = X.mean(0), X.std(0)+1e-12; Z = (X-s.mu)/s.sd; s.b = y.mean(); s.w = np.linalg.solve(Z.T@Z+s.a*np.eye(Z.shape[1]), Z.T@(y-s.b)); return s
    def predict(s, X): return ((X-s.mu)/s.sd)@s.w+s.b
def feat(X, NT, t1, j): return np.column_stack([X, NT[:, j]/X[:, 0], np.minimum(t1, 20)])
def post(p, UB): return np.minimum(np.maximum(1, np.round(np.clip(p, 0, 1)*UB)), UB)
def metr(npred, idx):
    a = ne[idx]; p = npred[idx]; res = dict(exact=(p == a).mean(), MAE_n=np.abs(p-a).mean(), MAPE=(np.abs(S/p-S/a)/(S/a)).mean()*100)
    sp, sa = np.ceil(1000/p), np.ceil(1000/a); res["plan_exact"] = (sp == sa).mean(); res["plan_m"] = np.abs(sp-sa).sum()*6
    return res
rng = np.random.default_rng(0); B = 2000; boots = rng.integers(0, len(ne), (B, len(ne)))
def evalpred(npred):
    pt = metr(npred, np.arange(len(ne))); bs = [metr(npred, b) for b in boots]; return pt, bs
def summ(pt, bs, k): return dict(v=float(pt[k]), lo=float(np.percentile([b[k] for b in bs], 2.5)), hi=float(np.percentile([b[k] for b in bs], 97.5)))
def diff(bs, bs0, k): d = [a[k]-b[k] for a, b in zip(bs, bs0)]; return dict(lo=float(np.percentile(d, 2.5)), hi=float(np.percentile(d, 97.5)))
# references
const = post(np.full(len(ne), yd.mean()), UBe)
alphas = [1, 3, 10, 30, 100, 300, 1000]
def cv_ridge(F, y):
    out = {}
    for a in alphas:
        m = []
        for rep in range(3):
            for tr, te in KFold(5, shuffle=True, random_state=rep).split(F): m.append(np.abs(Ridge(a).fit(F[tr], y[tr]).predict(F[te])-y[te]).mean())
        out[a] = np.mean(m)
    return out
cvr = cv_ridge(Xd, yd); a0 = min(cvr, key=cvr.get); r0 = Ridge(a0).fit(Xd, yd); ridge0 = post(r0.predict(Xe), UBe)
pc, bc = evalpred(const); pr, br = evalpred(ridge0)
res = {"const": {k: summ(pc, bc, k) for k in pc}, "ridge_features_only": {k: summ(pr, br, k) for k in pr}}
rows = {}
for j, T in enumerate(TS):
    raw = np.minimum(NTe[:, j], UBe); praw, braw = evalpred(raw)
    # raw + mean increment
    inc = ((nd-NTd[:, j])/UBd).mean(); ri = post(NTe[:, j]/UBe+inc, UBe); pi, bi = evalpred(ri)
    Fd, Fe = feat(Xd, NTd, t1d, j), feat(Xe, NTe, t1e, j)
    # target: residual over n_t/UB
    base_d = NTd[:, j]/UBd; cvj = cv_ridge(Fd, yd-base_d); aj = min(cvj, key=cvj.get); cvv = cvj[aj]
    mdl = Ridge(aj).fit(Fd, yd-base_d); pm = post(mdl.predict(Fe)+NTe[:, j]/UBe, UBe)
    # a GBT variant selected by CV (small grid)
    best = None
    for d_, ne_ in [(1, 200), (2, 200)]:
        m = []
        for tr, te in KFold(5, shuffle=True, random_state=0).split(Fd):
            g = GradientBoostingRegressor(max_depth=d_, n_estimators=ne_, learning_rate=0.03, subsample=0.7, min_samples_leaf=5, random_state=0).fit(Fd[tr], (yd-base_d)[tr]); m.append(np.abs(g.predict(Fd[te])-(yd-base_d)[te]).mean())
        if best is None or np.mean(m) < best[0]: best = (np.mean(m), d_, ne_)
    g = GradientBoostingRegressor(max_depth=best[1], n_estimators=best[2], learning_rate=0.03, subsample=0.7, min_samples_leaf=5, random_state=0).fit(Fd, yd-base_d)
    pg_, bg_ = evalpred(post(g.predict(Fe)+NTe[:, j]/UBe, UBe))
    pm_, bm_ = evalpred(pm)
    cvdirect = np.abs(yd-base_d).mean()
    # selection by dev CV between ridge-residual and gbt-residual
    use = "ridge" if cvv <= best[0] else "gbt"
    rows[T] = {"alpha": aj, "cv_ridge_res": cvv, "cv_gbt_res": best[0], "cv_raw_mean_inc": float(np.abs(yd-base_d-inc).mean()), "chosen": use,
               "raw_nt": {k: summ(praw, braw, k) for k in praw}, "raw_plus_inc": {k: summ(pi, bi, k) for k in pi},
               "ridge_hybrid": {k: summ(pm_, bm_, k) for k in pm_}, "gbt_hybrid": {k: summ(pg_, bg_, k) for k in pg_},
               "diff_ridge_hybrid_vs_const": {k: diff(bm_, bc, k) for k in pm_}, "diff_ridge_hybrid_vs_ridge0": {k: diff(bm_, br, k) for k in pm_},
               "diff_ridge_hybrid_vs_raw": {k: diff(bm_, braw, k) for k in pm_}}
    if T == 5: save = (mdl, aj, T)
    print(T, "alpha", aj, "exact raw %.3f raw+inc %.3f ridge-hyb %.3f gbt-hyb %.3f | MAPE raw %.2f hyb %.2f | plan_exact hyb %.3f" % (praw["exact"], pi["exact"], pm_["exact"], pg_["exact"], praw["MAPE"], pm_["MAPE"], pm_["plan_exact"]), "cv", round(cvv, 4), round(best[0], 4), "chosen", use)
res["by_t"] = {str(k): v for k, v in rows.items()}; res["ridge_features_only_alpha"] = a0
res["mean_nt_over_n_final"] = {str(T): float((NTe[:, j]/ne).mean()) for j, T in enumerate(TS)}
res["frac_nt_equals_final_eval"] = {str(T): float((NTe[:, j] == ne).mean()) for j, T in enumerate(TS)}
json.dump(res, open(f"{OUT}/results_two_stage.json", "w"), indent=1, default=float)
# save params for ridge hybrid for all t
P = {}
for j, T in enumerate(TS):
    Fd = feat(Xd, NTd, t1d, j); mdl = Ridge(rows[T]["alpha"]).fit(Fd, yd-NTd[:, j]/UBd)
    P[str(T)] = dict(alpha=rows[T]["alpha"], mu=mdl.mu.tolist(), sd=mdl.sd.tolist(), w=mdl.w.tolist(), b=float(mdl.b))
mp = json.load(open(f"{OUT}/model_params.json")); mp["two_stage_ridge"] = dict(features=NAMES+["n_t/UB", "min(t_first_commit,20)"], target="n/UB - n_t/UB", post=mp["post"], by_t_seconds=P, note="n_t = best committed n (incl. fallback) at t s of the same 100s run (early stopping)")
json.dump(mp, open(f"{OUT}/model_params.json", "w"))
# figure
fig, ax = plt.subplots(1, 2, figsize=(10, 4)); x = TS
def ln(a, key, k): return [rows[T][key][k]["v"] for T in TS]
def band(a, key, k, c, lab, ls="-"):
    v = np.array(ln(a, key, k)); lo = [rows[T][key][k]["lo"] for T in TS]; hi = [rows[T][key][k]["hi"] for T in TS]
    a.plot(x, v, ls, marker="o", color=c, label=lab); a.fill_between(x, lo, hi, color=c, alpha=0.12)
for a, k, yl, mult in [(ax[0], "exact", "Tỉ lệ đúng chính xác số kit/tấm (%)", 100), (ax[1], "MAPE", "Sai số vải/kit trung bình (%)", 1)]:
    for key, c, lab in [("raw_nt", "#999999", "Dùng thẳng n_t"), ("ridge_hybrid", "#1f77b4", "Ridge lai (n_t + đặc trưng)")]:
        v = np.array(ln(a, key, k))*mult; lo = np.array([rows[T][key][k]["lo"] for T in TS])*mult; hi = np.array([rows[T][key][k]["hi"] for T in TS])*mult
        a.plot(x, v, "-o", color=c, label=lab); a.fill_between(x, lo, hi, color=c, alpha=0.12)
    a.axhline(res["const"][k]["v"]*mult, color="#d62728", ls=":", label="Baseline hằng số 0.84·UB")
    a.axhline(res["ridge_features_only"][k]["v"]*mult, color="#2ca02c", ls="--", label="Ridge chỉ đặc trưng (t=0)")
    a.set_xscale("log"); a.set_xticks(x); a.set_xticklabels([str(t) for t in x]); a.set_xlabel("Thời gian dừng sớm t (giây, trên lượt chạy 100 s)"); a.set_ylabel(yl); a.grid(alpha=0.3)
ax[0].legend(fontsize=8); ax[0].set_title("Độ chính xác dự báo vs thời gian chạy"); ax[1].set_title("Sai số vải/kit vs thời gian chạy")
plt.tight_layout(); plt.savefig(f"{OUT}/fig_forecast_vs_time.png", dpi=150)
os.makedirs("/Users/mac/Documents/ITHackathon/docs/proposal/fig_v2", exist_ok=True)
shutil.copy(f"{OUT}/fig_forecast_vs_time.png", "/Users/mac/Documents/ITHackathon/docs/proposal/fig_v2/fig_forecast_vs_time.png")
