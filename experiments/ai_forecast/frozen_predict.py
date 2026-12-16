"""numpy-only inference from frozen_model.json"""
import json, numpy as np
def load(path): return json.load(open(path))
def _r(m, X): return ((X-np.array(m["mu"]))/np.array(m["sd"]))@np.array(m["w"])+m["b"]
def cont(J, Xp, Xt, nt):
    UB = Xp[:, 0]; gap = _r(J["pattern_ridge"], Xp)*UB-nt; F = np.hstack([Xt, gap[:, None]])
    Er = _r(J["delta_ridge"], F); lg = J["delta_logit"]; Z = (F-np.array(lg["mu"]))/np.array(lg["sd"]); s = Z@np.array(lg["coef"]).T+np.array(lg["icpt"])
    if s.shape[1] == 1: s = np.hstack([-s, s])
    P = np.exp(s-s.max(1, keepdims=True)); P /= P.sum(1, keepdims=True)
    d = np.clip(0.5*(Er+P@np.array(lg["classes"])), 0, None); return np.minimum(nt+d, UB)
def point(nc, UB): return np.minimum(np.maximum(np.round(nc), 1), UB)
def feat_only(J, Xp): return point(np.clip(_r(J["features_only_ridge"], Xp), 0, 1)*Xp[:, 0], Xp[:, 0])
def const(J, UB): return point(J["constant_baseline_ratio"]*UB, UB)
def safe(J, nc, UB, alpha): return np.minimum(np.maximum(np.round(nc+J["conformal_shift_q"][f"alpha_{alpha}"]), 1), UB)
def pmax(J, Xp, Xt, nt):
    UB = Xp[:, 0]; gap = _r(J["pattern_ridge"], Xp)*UB-nt; F = np.hstack([Xt, gap[:, None]]); lg = J["delta_logit"]
    s = ((F-np.array(lg["mu"]))/np.array(lg["sd"]))@np.array(lg["coef"]).T+np.array(lg["icpt"])
    if s.shape[1] == 1: s = np.hstack([-s, s])
    P = np.exp(s-s.max(1, keepdims=True)); P /= P.sum(1, keepdims=True); return P.max(1)
