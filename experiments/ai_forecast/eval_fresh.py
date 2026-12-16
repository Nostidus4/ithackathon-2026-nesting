"""ONE-SHOT evaluation of the frozen model on fresh150.  Run once, after results/bench/fresh150/s0/summary.jsonl contains ALLDONE.
usage: PYTHONPATH=src .venv/bin/python experiments/ai_forecast/eval_fresh.py            (real test)
       PYTHONPATH=src .venv/bin/python experiments/ai_forecast/eval_fresh.py --smoke    (code-path test on eval-200: IN-SAMPLE, numbers meaningless)"""
import sys, json, hashlib, re, numpy as np
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/ai_forecast")
import frozen_predict as FP
from feats import features, TRAIN
from common2 import parse, traj, R
ROOT = "/Users/mac/Documents/ITHackathon"; OUT = f"{R}/ai_forecast"; S = 9e6
smoke = "--smoke" in sys.argv
h1 = hashlib.sha256(open(f"{OUT}/frozen_model.json", "rb").read()).hexdigest()
assert h1 == open(f"{OUT}/frozen_model.sha256").read().split()[0], "frozen_model.json (v1) was modified!"
J = FP.load(f"{OUT}/frozen_model_v2.json"); h = hashlib.sha256(open(f"{OUT}/frozen_model_v2.json", "rb").read()).hexdigest()
assert h == open(f"{OUT}/frozen_model_v2.sha256").read().split()[0], "frozen_model_v2.json was modified!"
assert J["v1_sha256"] == h1
if smoke: sets = sorted(json.load(open(f"{OUT}/features_all.json"))["data"]["eval"]); sdir = f"{R}/eval200/s0"; sumf = f"{sdir}/summary.jsonl"
else:
    sets = json.load(open(f"{ROOT}/results/dataset_analysis/fresh150.json"))["sets"]; sdir = f"{R}/fresh150/s0"; sumf = f"{sdir}/summary.jsonl"
lines = [l.strip() for l in open(sumf)]
if not smoke: assert any("ALLDONE" in l for l in lines), "fresh150 not finished (no ALLDONE) - do not evaluate yet"
lab = {}
for l in lines:
    if l.startswith("{"):
        r = json.loads(l)
        if "set" in r and r.get("cfg", "new") == "new": lab[r["set"]] = r
bad = [s for s in sets if s not in lab or lab[s]["rc"] != 0 or not lab[s]["rust_validate"]["valid"]]
print("sets", len(sets), "missing/invalid:", bad)
sets = [s for s in sets if s not in bad]
Xp, Xt, nt, nf = [], [], [], []
for s in sets:
    x, _ = features(f"{TRAIN}/{s}.json"); fb, com, done = parse(f"{sdir}/{s}.log"); f, n_t = traj(fb, com, x[0], J["T_STOP"])
    assert done == lab[s]["rust_validate"]["n"], (s, done)
    Xp.append(x); Xt.append(f); nt.append(n_t); nf.append(lab[s]["rust_validate"]["n"])
Xp, Xt, nt, nf = map(lambda a: np.array(a, float), (Xp, Xt, nt, nf)); UB = Xp[:, 0]; N = len(nf)
nc = FP.cont(J, Xp, Xt, nt)
P = {"two_stage": FP.point(nc, UB), "feat_only": FP.feat_only(J, Xp), "const": FP.const(J, UB), "raw_nt": np.minimum(nt, UB)}
def fe(p, a): return np.abs(S/p-S/a)/(S/a)
def met(p, a, idx):
    p, a = p[idx], a[idx]; e = fe(p, a); sp, sa = np.ceil(1000/p), np.ceil(1000/a)
    return dict(exact=(p == a).mean(), within1=(np.abs(p-a) <= 1).mean(), fab2=(e <= .02).mean(), fab5=(e <= .05).mean(), MAPE=e.mean()*100, MAEn=np.abs(p-a).mean(), plan1000_exact=(sp == sa).mean(), plan1000_abs_m=np.abs(sp-sa).sum()*6)
rng = np.random.default_rng(0); boots = rng.integers(0, N, (2000, N)); allidx = np.arange(N); res = {}
base = {k: [met(v, nf, b) for b in boots] for k, v in P.items()}
for k, v in P.items():
    pt = met(v, nf, allidx); res[k] = {m: dict(v=float(pt[m]), lo=float(np.percentile([b[m] for b in base[k]], 2.5)), hi=float(np.percentile([b[m] for b in base[k]], 97.5))) for m in pt}
for k in ("const", "feat_only", "raw_nt"):
    res["diff_two_stage_minus_"+k] = {m: dict(v=res["two_stage"][m]["v"]-res[k][m]["v"], lo=float(np.percentile([a[m]-b[m] for a, b in zip(base["two_stage"], base[k])], 2.5)), hi=float(np.percentile([a[m]-b[m] for a, b in zip(base["two_stage"], base[k])], 97.5))) for m in res["two_stage"]}
def plan(nb, a, Q=1000):
    sb, sn = np.ceil(Q/nb), np.ceil(Q/a); return dict(shortfall=(sb < sn).mean(), overbuy_pct=(sb.sum()-sn.sum())/sn.sum()*100)
buy = {"point": P["two_stage"], "n-1": np.maximum(P["two_stage"]-1, 1), "safe_alpha5": FP.safe(J, nc, UB, 0.05), "safe_alpha10": FP.safe(J, nc, UB, 0.1)}
res["purchase_Q1000"] = {}
for k, nb in buy.items():
    bs = [plan(nb[b], nf[b]) for b in boots]; pt = plan(nb, nf)
    res["purchase_Q1000"][k] = {m: dict(v=float(pt[m]), lo=float(np.percentile([x[m] for x in bs], 2.5)), hi=float(np.percentile([x[m] for x in bs], 97.5))) for m in pt}
# --- pre-registered reporting rules (v2) ---
pm = FP.pmax(J, Xp, Xt, nt); okv = (P["two_stage"] == nf).astype(float); res["gating"] = {}
for tg, thr in J["gating"]["pre_registered_targets"].items():
    acc = pm >= thr; vals = []
    for b in boots:
        a = acc[b]; vals.append((a.mean(), okv[b][a].mean() if a.any() else np.nan))
    cov = acc.mean(); ac = okv[acc].mean() if acc.any() else float("nan")
    res["gating"][tg] = dict(threshold=thr, n_accepted=int(acc.sum()), coverage=dict(v=float(cov), lo=float(np.percentile([v[0] for v in vals], 2.5)), hi=float(np.percentile([v[0] for v in vals], 97.5))),
        accuracy_accepted=dict(v=float(ac), lo=float(np.nanpercentile([v[1] for v in vals], 2.5)), hi=float(np.nanpercentile([v[1] for v in vals], 97.5))), accuracy_rejected=float(okv[~acc].mean()) if (~acc).any() else None)
res["headline_no_shortfall"] = {}
for k in ("safe_alpha5", "safe_alpha10"):
    v = res["purchase_Q1000"][k]; res["headline_no_shortfall"][k] = dict(no_shortfall=dict(v=1-v["shortfall"]["v"], lo=1-v["shortfall"]["hi"], hi=1-v["shortfall"]["lo"]), overbuy_pct=v["overbuy_pct"])
res["meta"] = dict(smoke_in_sample=smoke, n=N, sha256_v2=h, sha256_v1=h1, T_STOP=J["T_STOP"], infer_note="numpy only")
json.dump(res, open(f"{OUT}/{'smoke_' if smoke else ''}fresh150_result.json", "w"), indent=1)
f = lambda d: f"{d['v']:.3f} [{d['lo']:.3f},{d['hi']:.3f}]"
print(("SMOKE (IN-SAMPLE, meaningless) " if smoke else "FRESH150 ")+f"N={N} sha_v2={h[:12]}")
for k in P: print(f"{k:10s} exact {f(res[k]['exact'])} within1 {f(res[k]['within1'])} fab<=2% {f(res[k]['fab2'])} fab<=5% {f(res[k]['fab5'])} MAPE% {f(res[k]['MAPE'])} MAEn {f(res[k]['MAEn'])} plan1000 {f(res[k]['plan1000_exact'])}")
for k in ("const", "feat_only", "raw_nt"): print("diff vs", k, "exact", f(res["diff_two_stage_minus_"+k]["exact"]), "MAPE", f(res["diff_two_stage_minus_"+k]["MAPE"]))
for tg, g in res["gating"].items(): print("gating target", tg, "thr %.3f" % g["threshold"], "coverage", f(g["coverage"]), "accuracy accepted", f(g["accuracy_accepted"]), "n_acc", g["n_accepted"])
for k, v in res["headline_no_shortfall"].items(): print("NO-SHORTFALL", k, f(v["no_shortfall"]), "overbuy%", f(v["overbuy_pct"]))
for k, v in res["purchase_Q1000"].items(): print("purchase", k, "shortfall", f(v["shortfall"]), "overbuy%", f(v["overbuy_pct"]))
