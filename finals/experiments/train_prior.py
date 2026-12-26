"""Train / evaluate the utilisation prior.
  python experiments/train_prior.py eval  DATA_DIR_OR_JSONL... --instances DIR [--sources prior_sources.json]
  python experiments/train_prior.py fit   DATA... --instances DIR [--exclude ORDER] --out server/prior_model.json [--kind ridge|gbm]
Records come from gen_data.py. Hold-out unit = real order: synthetic instances derived from it (prior_sources.json) are dropped as well."""
import argparse, glob, json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from server.core import Order
from server.prior import features, order_stats, NAMES
from server.planner import Model

HERE = os.path.dirname(os.path.abspath(__file__))


def load(paths, inst_dir, sources):
    recs = []
    for p in paths:
        for f in ([p] if os.path.isfile(p) else glob.glob(p + "/**/*.jsonl", recursive=True)):
            recs += [json.loads(l) for l in open(f) if l.strip()]
    recs = [r for r in recs if r.get("util") and r["ovl"] < .01 and r["out"] < .01]
    files = {os.path.basename(f)[:-5]: f for d in (HERE + "/../data", inst_dir) for f in glob.glob(d + "/*.json")}
    st, X = {}, []
    for r in recs:
        n = r["inst"]
        if n not in st: st[n] = order_stats(Order.parse(json.load(open(files[n])), n))
        r["_real"] = n if os.path.exists(f"{HERE}/../data/{n}.json") else sources.get(n)
        X.append(features(st[n], r["mode"], [r["n"]], r["spp"])[0])
    return recs, np.array(X), np.array([r["util"] for r in recs]), st


def fit_ridge(X, y, alpha):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = (X - mu) / sd; b = y.mean()
    w = np.linalg.solve(Z.T @ Z + alpha * len(y) * np.eye(Z.shape[1]), Z.T @ (y - b)); return {"mu": mu, "sd": sd, "w": w, "b": b, "trees": []}


def tree_arrays(t):
    t = t.tree_; return {"f": [int(x) if l != -1 else -1 for x, l in zip(t.feature, t.children_left)], "thr": t.threshold.tolist(), "l": t.children_left.tolist(), "r": t.children_right.tolist(), "v": t.value[:, 0, 0].tolist()}


def fit(X, y, kind, alpha=.002, trees=120, depth=3, lr=.08):
    m = fit_ridge(X, y, alpha)
    if kind == "gbm":
        from sklearn.ensemble import GradientBoostingRegressor
        Z = (X - m["mu"]) / m["sd"]; res = y - (Z @ m["w"] + m["b"])
        g = GradientBoostingRegressor(n_estimators=trees, max_depth=depth, learning_rate=lr, subsample=.8, min_samples_leaf=15, random_state=0).fit(Z, res)
        m["trees"] = [tree_arrays(t[0]) for t in g.estimators_]; m["lr"] = lr; m["b"] = m["b"] + float(g.init_.constant_[0][0]) if hasattr(g.init_, "constant_") else m["b"]
    return m


def to_json(m): return {k: (v.tolist() if isinstance(v, np.ndarray) else (float(v) if k == "b" else v)) for k, v in m.items()} | {"names": NAMES, "clip": [.3, .97]}


def predict(m, X):
    from server.prior import Prior
    return Prior(to_json(m)).raw(X)


def spearman(a, b):
    ra, rb = np.argsort(np.argsort(a)), np.argsort(np.argsort(b)); return float(np.corrcoef(ra, rb)[0, 1]) if len(a) > 2 and np.std(a) > 0 and np.std(b) > 0 else float("nan")


def online_eval(o, st, grid, spp, preds=None, nobs=14, reps=8):
    """grid: {n: mean util} for k<=3 at one spp. Feed the first nobs (k<=2) mixes to the planner Model (optionally with prior base), rank the k=3 mixes."""
    S = len(o.sizes); order = [n for k in (1, 2) for n in __import__("itertools").product(range(k + 1), repeat=S) if sum(n) == k and n in grid]
    test = [n for n in grid if sum(n) == 3]; out = []
    for rep in range(reps):
        base = None
        if preds is not None: base = lambda ns, s, _p=preds: np.array([_p[tuple(n)] for n in ns])
        mdl = Model(S, base); rng = np.random.default_rng(rep)
        for n in order[:nobs]: mdl.add(n, spp, grid[n] + rng.normal(0, .004))
        C = np.linalg.inv(mdl.P); th = C @ mdl.b
        out.append(np.array([mdl.x(n, spp) @ th for n in test]) + (base(test, spp) if base else 0))
    p = np.mean(out, 0); t = np.array([grid[n] for n in test]); return spearman(p, t), float(np.sqrt(np.mean((p - t) ** 2))), float(t[np.argmax(p)] - t.max())


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("op"); ap.add_argument("data", nargs="+"); ap.add_argument("--instances", default="/tmp/f4inst"); ap.add_argument("--sources", default=HERE + "/prior_sources.json")
    ap.add_argument("--exclude"); ap.add_argument("--out"); ap.add_argument("--kind", default="ridge"); ap.add_argument("--alpha", type=float, default=.002)
    a = ap.parse_args(); sources = json.load(open(a.sources)); recs, X, y, st = load(a.data, a.instances, sources)
    real = sorted({r["_real"] for r in recs if r["_real"]}); print(f"{len(recs)} records, {len({r['inst'] for r in recs})} instances, real orders {len(real)}; util mean {y.mean():.3f} sd {y.std():.3f}")
    if a.op == "fit":
        keep = np.array([r["_real"] != a.exclude or not a.exclude for r in recs]) if a.exclude else np.ones(len(recs), bool)
        m = fit(X[keep], y[keep], a.kind, a.alpha); json.dump(to_json(m), open(a.out, "w")); print("saved", a.out, keep.sum(), "records"); return
    rows = []
    for kind, alpha in [("ridge", .002), ("ridge", .02), ("gbm", .002)] if a.kind == "all" else [(a.kind, a.alpha)]:
        P = np.zeros(len(y)); NA = np.zeros(len(y), bool); per = {}
        for ro in real:
            te = np.array([r["_real"] == ro and os.path.exists(f"{HERE}/../data/{ro}.json") and r["inst"] == ro for r in recs]); tr = np.array([r["_real"] != ro for r in recs])
            if not te.any(): continue
            m = fit(X[tr], y[tr], kind, alpha); P[te] = predict(m, X[te]); NA[te] = True
        res = P[NA] - y[NA]; print(f"[{kind} a={alpha}] leave-one-order-out on real-order records: n={NA.sum()} RMSE {np.sqrt((res**2).mean()):.4f} MAE {np.abs(res).mean():.4f}  (constant-mean baseline RMSE {np.sqrt(((y[NA]-y[~NA].mean())**2).mean()):.4f})")
        rows.append((kind, alpha, P, NA))
    # ranking within order: grid records (free, k<=3, spp .15/.4), truth = mean over seeds
    kind, alpha, P, NA = rows[-1] if a.kind != "all" else rows[0]
    for kind, alpha, P, NA in rows:
        sp = {k: [] for k in ("prior", "online0", "online+prior")}; rm = {k: [] for k in sp}; reg = {k: [] for k in sp}
        for ro in real:
            if not os.path.exists(f"{HERE}/../data/{ro}.json"): continue
            o = Order.parse(json.load(open(f"{HERE}/../data/{ro}.json")), ro)
            for spp in (.15, .4):
                idx = [i for i, r in enumerate(recs) if r["inst"] == ro and r["mode"] == "free" and abs(r["spp"] - spp) < 1e-9 and sum(r["n"]) <= 3]
                g, pg = {}, {}
                for i in idx: g.setdefault(tuple(recs[i]["n"]), []).append(y[i]); pg.setdefault(tuple(recs[i]["n"]), []).append(P[i])
                if len(g) < 30: continue
                g = {n: np.mean(v) for n, v in g.items()}; pg = {n: np.mean(v) for n, v in pg.items()}; k3 = [n for n in g if sum(n) == 3]
                s = spearman([pg[n] for n in k3], [g[n] for n in k3]); sp["prior"].append(s); rm["prior"].append(np.sqrt(np.mean([(pg[n] - g[n]) ** 2 for n in k3]))); reg["prior"].append(max(g[n] for n in k3) - g[max(k3, key=lambda n: pg[n])])
                for nm, pr in (("online0", None), ("online+prior", pg)):
                    s, r_, rg = online_eval(o, st, g, spp, pr); sp[nm].append(s); rm[nm].append(r_); reg[nm].append(-rg)
        print(f"  ranking of the 3-set mixes inside each real order [{kind} a={alpha}] ({len(sp['prior'])} order x spp cells): mean Spearman / RMSE / regret(best-vs-picked util)")
        for k in sp: print(f"    {k:13s} spearman {np.nanmean(sp[k]):.3f}  rmse {np.mean(rm[k]):.4f}  regret {np.mean(reg[k]):.4f}")


main()
