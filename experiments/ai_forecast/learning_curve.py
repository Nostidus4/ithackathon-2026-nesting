import sys, json; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from final_model import *; from common2 import *
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt, shutil
from scipy.optimize import curve_fit
OUT = f"{R}/ai_forecast"
ks, Xp, Xt, nt, nf = load_labeled(5); UB = Xp[:, 0]; N = len(nf)
sizes = [25, 50, 100, 200, 300, 360]; rng = np.random.default_rng(0)
# per instance accumulators: correct / abs fabric err, per model per size
acc = {(mn, s): [[] for _ in range(N)] for mn in ("two_stage", "feat_only") for s in sizes}
fab = {(mn, s): [[] for _ in range(N)] for mn in ("two_stage", "feat_only") for s in sizes}
for rep in range(3):
    for tr, te in KFold(10, shuffle=True, random_state=200+rep).split(Xp):
        for s in sizes:
            for dr in range(2 if s < 360 else 1):
                sub = tr if s >= len(tr) else rng.choice(tr, s, replace=False)
                for mn in acc and ("two_stage", "feat_only"):
                    if mn == "two_stage": p = point(TwoStage().fit(Xp[sub], Xt[sub], nt[sub], nf[sub]).cont(Xp[te], Xt[te], nt[te]), UB[te])
                    else: p = point(FeatOnly().fit(Xp[sub], nf[sub]).cont(Xp[te]), UB[te])
                    e = np.abs(S/p-S/nf[te])/(S/nf[te])*100
                    for i, j in enumerate(te): acc[(mn, s)][j].append(float(p[i] == nf[j])); fab[(mn, s)][j].append(float(e[i]))
def agg(d, key):
    per = np.array([np.mean(d[key][j]) for j in range(N)]); b = [per[rng.integers(0, N, N)].mean() for _ in range(1000)]
    return per.mean(), np.percentile(b, 2.5), np.percentile(b, 97.5)
res = {}
for mn in ("two_stage", "feat_only"):
    res[mn] = {str(s): dict(exact=agg(acc, (mn, s)), mape=agg(fab, (mn, s))) for s in sizes}
    print(mn, {s: (round(res[mn][str(s)]["exact"][0], 3), round(res[mn][str(s)]["mape"][0], 2)) for s in sizes})
# extrapolation: error=1-exact ~ a + b*m^-c  (a>=0) and pure power law; labelled extrapolation
ext = {}
for mn in res:
    m = np.array(sizes, float); e = np.array([1-res[mn][str(s)]["exact"][0] for s in sizes]); r = {}
    try:
        po, _ = curve_fit(lambda x, b, c: b*x**(-c), m, e, p0=[1, 0.2], maxfev=20000); r["pure_power"] = dict(b=po[0], c=po[1], err1000=po[0]*1000**-po[1], err5000=po[0]*5000**-po[1])
    except Exception as ex: r["pure_power"] = str(ex)
    try:
        po, _ = curve_fit(lambda x, a, b, c: a+b*x**(-c), m, e, p0=[0.2, 1, 0.5], bounds=([0, 0, 0.01], [1, 50, 3]), maxfev=20000); r["floor_power"] = dict(a=po[0], b=po[1], c=po[2], err1000=po[0]+po[1]*1000**-po[2], err5000=po[0]+po[1]*5000**-po[2])
    except Exception as ex: r["floor_power"] = str(ex)
    ext[mn] = r; print(mn, r)
json.dump(dict(curve=res, extrapolation=ext, sizes=sizes), open(f"{OUT}/learning_curve.json", "w"), indent=1, default=float)
fig, ax = plt.subplots(1, 2, figsize=(10, 4)); lab = {"two_stage": "Hai giai đoạn (n_5s + đặc trưng)", "feat_only": "Chỉ đặc trưng rập"}; col = {"two_stage": "#1f77b4", "feat_only": "#2ca02c"}
for a, key, mult, yl in [(ax[0], "exact", 100, "Đúng chính xác số kit/tấm (%)"), (ax[1], "mape", 1, "Sai số vải/kit trung bình (%)")]:
    for mn in res:
        v = np.array([res[mn][str(s)][key] for s in sizes])*mult; a.plot(sizes, v[:, 0], "-o", color=col[mn], label=lab[mn]); a.fill_between(sizes, v[:, 1], v[:, 2], color=col[mn], alpha=0.15)
    a.set_xscale("log"); a.set_xticks(sizes); a.set_xticklabels([str(s) for s in sizes]); a.set_xlabel("Số bộ rập dùng để huấn luyện"); a.set_ylabel(yl); a.grid(alpha=0.3)
ax[0].legend(fontsize=8); ax[0].set_title("Đường cong học (CV 10-fold, 400 bộ rập)"); ax[1].set_title("Sai số vải/kit theo kích thước train")
plt.tight_layout(); plt.savefig(f"{OUT}/fig_learning_curve.png", dpi=150); shutil.copy(f"{OUT}/fig_learning_curve.png", "/Users/mac/Documents/ITHackathon/docs/proposal/fig_v2/fig_learning_curve.png")
