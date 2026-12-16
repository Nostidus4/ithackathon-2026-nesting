"""Frozen two-stage forecaster: n_final ~ n_t (kas early-stop at T s) + pattern features.
Pipeline: pattern-only ridge -> gap = pred_final - n_t (out-of-fold on train);
  ridge(delta) and multinomial-logit(delta classes) on [trajectory feats, gap]; delta_hat = mean(E_ridge, E_logit)."""
import sys; sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
import warnings; warnings.filterwarnings("ignore")
import numpy as np
from sklearn.model_selection import KFold
from sklearn.linear_model import LogisticRegression
T_STOP = 5.0; A_PAT = 100.0; A_RIDGE = 30.0; C_LOGIT = 0.3; K = 3
def _ridge_fit(X, y, a):
    mu, sd = X.mean(0), X.std(0)+1e-9; Z = (X-mu)/sd; b = float(y.mean()); w = np.linalg.solve(Z.T@Z+a*np.eye(Z.shape[1]), Z.T@(y-b)); return dict(mu=mu, sd=sd, w=w, b=b)
def _ridge_pred(m, X): return ((X-m["mu"])/m["sd"])@m["w"]+m["b"]
class TwoStage:
    def fit(self, Xp, Xt, nt, nf):
        UB = Xp[:, 0]; oof = np.zeros(len(nf))
        for tr, te in KFold(5, shuffle=True, random_state=7).split(Xp):
            m = _ridge_fit(Xp[tr], nf[tr]/UB[tr], A_PAT); oof[te] = _ridge_pred(m, Xp[te])*UB[te]
        self.pat = _ridge_fit(Xp, nf/UB, A_PAT)
        F = np.hstack([Xt, (oof-nt)[:, None]]); d = nf-nt
        self.rg = _ridge_fit(F, d, A_RIDGE)
        mu, sd = F.mean(0), F.std(0)+1e-9
        lg = LogisticRegression(C=C_LOGIT, max_iter=5000).fit((F-mu)/sd, np.clip(d, 0, K).astype(int))
        self.lg = dict(mu=mu, sd=sd, coef=lg.coef_, icpt=lg.intercept_, classes=lg.classes_.astype(float)); return self
    def delta(self, Xp, Xt, nt):
        UB = Xp[:, 0]; gap = _ridge_pred(self.pat, Xp)*UB-nt; F = np.hstack([Xt, gap[:, None]])
        Er = _ridge_pred(self.rg, F); Z = (F-self.lg["mu"])/self.lg["sd"]; s = Z@self.lg["coef"].T+self.lg["icpt"]
        if s.shape[1] == 1: s = np.hstack([-s, s])
        P = np.exp(s-s.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
        return np.clip(0.5*(Er+P@self.lg["classes"]), 0, None)
    def cont(self, Xp, Xt, nt): return np.minimum(nt+self.delta(Xp, Xt, nt), Xp[:, 0])
def point(nc, UB): return np.minimum(np.maximum(np.round(nc), 1), UB)
class FeatOnly:
    def fit(self, Xp, nf): self.m = _ridge_fit(Xp, nf/Xp[:, 0], A_PAT); return self
    def cont(self, Xp): return np.clip(_ridge_pred(self.m, Xp), 0, 1)*Xp[:, 0]
def oof_cont(Xp, Xt, nt, nf, reps=3, seed=0):
    """out-of-fold continuous forecasts (cross-conformal calibration set), reps x len(nf) items"""
    out = []
    for r in range(reps):
        nc = np.zeros(len(nf))
        for tr, te in KFold(5, shuffle=True, random_state=seed+r).split(Xp):
            nc[te] = TwoStage().fit(Xp[tr], Xt[tr], nt[tr], nf[tr]).cont(Xp[te], Xt[te], nt[te])
        out.append(nc)
    return np.concatenate(out), np.tile(nf, reps)
QGRID = np.round(np.arange(-1.5, 0.5001, 0.025), 4)
def conf_quantile(nc_oof, nf_oof, alpha):
    """Largest shift q such that the calibration miss rate mean(nf < round(nc+q)) <= alpha.
    Purchase size n_safe = round(nc+q); a 'miss' (shortfall) means the actual kits/sheet is below the assumed n."""
    ok = [q for q in QGRID if np.mean(nf_oof < np.round(nc_oof+q)) <= alpha]
    return float(max(ok)) if ok else float(QGRID[0])
def n_safe(nc, q, UB): return np.minimum(np.maximum(np.round(nc+q), 1), UB)

def _parts(self, Xp, Xt, nt):
    """(E_ridge, class probs P, classes) - used for confidence gating; does not change delta()/cont()"""
    UB = Xp[:, 0]; gap = _ridge_pred(self.pat, Xp)*UB-nt; F = np.hstack([Xt, gap[:, None]])
    Er = _ridge_pred(self.rg, F); Z = (F-self.lg["mu"])/self.lg["sd"]; s = Z@self.lg["coef"].T+self.lg["icpt"]
    if s.shape[1] == 1: s = np.hstack([-s, s])
    P = np.exp(s-s.max(1, keepdims=True)); P /= P.sum(1, keepdims=True); return Er, P, self.lg["classes"]
TwoStage.parts = _parts
def confidences(Er, P, classes, nt, nc):
    """confidence scores in [0,1]-ish. pred_delta = round(nc) - nt (clipped 0..K)"""
    pd_ = np.clip(np.round(nc)-nt, 0, K); El = P@classes
    pmax = P.max(1)
    pcls = np.array([P[i, np.argmin(np.abs(classes-pd_[i]))] for i in range(len(nt))])   # prob of the class equal to the point prediction
    agree = -np.abs(Er-El)                                                                 # higher = more agreement
    return dict(pmax=pmax, pcls=pcls, agree=agree, pcls_agree=pcls-np.abs(Er-El))
