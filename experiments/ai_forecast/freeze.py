import sys, json, hashlib; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
from final_model import *; from common2 import *
OUT = f"{R}/ai_forecast"
ks, Xp, Xt, nt, nf = load_labeled(T_STOP); UB = Xp[:, 0]
m = TwoStage().fit(Xp, Xt, nt, nf)
nco, nfo = oof_cont(Xp, Xt, nt, nf, reps=5, seed=1000)
q = {str(a): conf_quantile(nco, nfo, a) for a in (0.05, 0.10)}
fo = FeatOnly().fit(Xp, nf)
L = lambda d: {k: (v.tolist() if hasattr(v, "tolist") else v) for k, v in d.items()}
J = dict(version=1, description="Two-stage fabric forecaster: kas run early-stopped at T_STOP s + pattern features -> kits/sheet",
    trained_on="dev-200 + eval-200 (400 labelled sets; kas default, --time 100, seed 0)", n_train=len(nf), T_STOP=T_STOP, sheet=[6000, 1500],
    pattern_feature_names=NAMES, traj_feature_names=TRAJ_NAMES, tgrid=TGRID, K=K,
    hyper=dict(A_PAT=A_PAT, A_RIDGE=A_RIDGE, C_LOGIT=C_LOGIT),
    pattern_ridge=L(m.pat), delta_ridge=L(m.rg), delta_logit=L(m.lg),
    post="n_pred=min(UB,max(1,round(min(UB, n_t+delta_hat)))); delta_hat=max(0,0.5*(E_ridge+E_logit)); gap=pattern_ridge(x)*UB-n_t is appended to traj features",
    conformal_shift_q={"alpha_0.05": q["0.05"], "alpha_0.1": q["0.1"]}, conformal_rule="n_safe=min(UB,max(1,round(n_cont+q))); calibrated on 5x repeated out-of-fold forecasts of the 400 training sets: largest q with calibration miss-rate mean(n_final < n_safe) <= alpha",
    features_only_ridge=L(fo.m), constant_baseline_ratio=float((nf/UB).mean()))
p = f"{OUT}/frozen_model.json"; json.dump(J, open(p, "w"), indent=1, sort_keys=True)
h = hashlib.sha256(open(p, "rb").read()).hexdigest(); open(f"{OUT}/frozen_model.sha256", "w").write(f"{h}  frozen_model.json\n"); print(h, q)
