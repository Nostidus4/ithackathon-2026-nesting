"""Leave-one-order-out quality of the prior on whatever records exist: python experiments/prior_loo.py DATA... """
import sys, json, os, numpy as np
sys.path.insert(0, os.path.dirname(__file__)); sys.argv_backup = sys.argv
import importlib.util
spec = importlib.util.spec_from_file_location("tp", os.path.join(os.path.dirname(__file__), "train_prior.py")); src = open(spec.origin).read().replace("\nmain()\n", "\n")
tp = type(sys)("tp"); tp.__file__ = spec.origin; exec(compile(src, spec.origin, "exec"), tp.__dict__)
from server.prior import NAMES
recs, X, y, st = tp.load(sys.argv[1:], "/tmp/none", json.load(open(os.path.join(os.path.dirname(__file__), "prior_sources.json"))))
orders = sorted({r["inst"] for r in recs}); g = np.array([r["inst"] for r in recs])
geom = [i for i, n in enumerate(NAMES) if n in tp.__dict__.get("PER_SIZE", []) or n in ("convex", "fill", "hmean", "hmax", "elong", "compact", "psize", "small", "wl", "sqrt_wl", "ntypes", "inv_k_wl")]
variants = {"const": None, "mix-only ridge": [i for i in range(len(NAMES)) if i not in geom], "ridge all": list(range(len(NAMES))), "gbm all": "gbm"}
print(len(recs), "records,", len(orders), "orders; sd of util", round(y.std(), 4))
for nm, cols in variants.items():
    P = np.zeros(len(y)); sp = []
    for o in orders:
        te, tr = g == o, g != o
        if cols is None: P[te] = y[tr].mean()
        elif cols == "gbm": P[te] = tp.predict(tp.fit(X[tr], y[tr], "gbm"), X[te])
        else:
            m = tp.fit_ridge(X[tr][:, cols], y[tr], .02); P[te] = ((X[te][:, cols] - m["mu"]) / m["sd"]) @ m["w"] + m["b"]
        if cols is not None: sp.append(tp.spearman(P[te], y[te]))
    print(f"{nm:15s} RMSE {np.sqrt(np.mean((P-y)**2)):.4f}  mean within-order Spearman {np.nanmean(sp) if sp else float('nan'):.3f}")
