"""Paired analysis of dev200 s0 (new vs base). Single-threaded. Writes results/bench/dev200/analysis/{per_set.json,report.txt}."""
import json, sys, math
sys.path.insert(0, "/Users/mac/Documents/ITHackathon/experiments/dev200")
from common import *
import numpy as np
from scipy import stats

summ = load_summary(); feat = json.load(open(f"{OUT}/features.json"))
sets = sorted({s for s, c in summ if (s, "new") in summ and (s, "base") in summ})
L = 6000.0
rows = {}
bad = []
for s in sets:
    r = dict(set=s, **feat[s])
    UB = feat[s]["UB"]; Q = feat[s]["Q"]
    for cfg in ("new", "base"):
        sm = summ[(s, cfg)]; lg = parse_log(f"{BENCH}/{cfg}/{s}.log")
        rv = sm["rust_validate"]
        n_val = rv["n"] if rv.get("valid") else 0
        if sm["rc"] != 0 or not rv.get("valid") or lg["done_n"] != rv["n"]:
            bad.append((s, cfg, sm["rc"], rv.get("valid"), lg["done_n"], rv["n"]))
        d = json.load(open(f"{BENCH}/{cfg}/{s}.json")); pl = d["placements"]
        assert len(pl) == rv["n"] * Q or not rv.get("valid"), (s, cfg, len(pl), rv["n"], Q)
        blocks, ok = infer_blocks(pl, Q)
        bl = []
        for a, b, k in blocks:
            xs = [v[0] for p in pl[a:b] for v in p["vertices"]]
            bl.append(dict(k=k, minx=min(xs), maxx=max(xs), w=max(xs) - min(xs)))
        xmax = max(v[0] for p in pl for v in p["vertices"])
        n = rv["n"]
        cm = lg["commits"]
        nA = max([c[1] for c in cm if not c[2]] + [lg["fallback_n"]])  # n at end of phase A
        r[cfg] = dict(n=n, valid=bool(rv.get("valid")), rc=sm["rc"], wall=lg["wall"], xmax=xmax, blocks=bl, blocks_ok=ok,
                      commits=cm, nA=nA, excess=lg["excess"], fallback=lg["fallback_n"],
                      last_commit_t=cm[-1][0] if cm else None, min_gap=rv.get("min_gap"))
    rows[s] = r
json.dump(rows, open(f"{OUT}/per_set.json", "w"))
S = list(rows)
nn = np.array([rows[s]["new"]["n"] for s in S]); nb = np.array([rows[s]["base"]["n"] for s in S])
UB = np.array([rows[s]["UB"] for s in S])
rn, rb = nn / UB, nb / UB
out = []
P = lambda *a: out.append(" ".join(str(x) for x in a))
P("N sets", len(S), "bad(rc/valid/mismatch):", bad)
P("sum n new/base", nn.sum(), nb.sum(), "sum UB", UB.sum())
P("mean n/UB new %.5f base %.5f" % (rn.mean(), rb.mean()))
d = rn - rb
W = int((nn > nb).sum()); T = int((nn == nb).sum()); Lo = int((nn < nb).sum())
P("W/T/L (new vs base)", W, T, Lo)
rng = np.random.default_rng(12345)
idx = rng.integers(0, len(d), size=(10000, len(d)))
bm = d[idx].mean(1)
P("paired mean diff n/UB (new-base) %.5f  95%% CI [%.5f, %.5f]" % (d.mean(), *np.percentile(bm, [2.5, 97.5])))
dn = (nn - nb).astype(float); bmn = dn[rng.integers(0, len(dn), size=(10000, len(dn)))].mean(1)
P("paired mean diff n (kits) %.4f CI [%.4f, %.4f]" % (dn.mean(), *np.percentile(bmn, [2.5, 97.5])))
P("sign test p (two-sided, ties dropped)", stats.binomtest(W, W + Lo, 0.5).pvalue)
P("wilcoxon p", stats.wilcoxon(d[d != 0]).pvalue)
P("diff n distribution", dict(zip(*np.unique(nn - nb, return_counts=True))))
P("walls new mean/max %.1f/%.1f base %.1f/%.1f" % tuple(f(rows[s][c]["wall"] for s in S) for c in ("new", "base") for f in (lambda g: np.mean(list(g)), lambda g: max(g))))
P("sets at UB: new", int((nn == UB).sum()), "base", int((nb == UB).sum()))

# ---- per-config block stats
def kit_stats(c):
    kk = {}
    for s in S:
        for b in rows[s][c]["blocks"]:
            kk.setdefault(b["k"], []).append(b["w"] / b["k"])
    return kk
for c in ("new", "base"):
    P("blocks", c, {k: (len(v), "%.1f" % np.mean(v)) for k, v in sorted(kit_stats(c).items())})

def ubar(bl, cond=None, repl=None):
    """kit-weighted mean per-kit width, optionally replacing widths of blocks matched by cond with repl."""
    tot = 0.0; kits = 0
    for b in bl:
        u = b["w"] / b["k"]
        if cond and cond(b) and repl is not None: u = repl
        tot += u * b["k"]; kits += b["k"]
    return tot / kits if kits else float("nan")
def wmean(bl, cond):
    ks = [(b["w"], b["k"]) for b in bl if cond(b)]
    return sum(w for w, k in ks) / sum(k for w, k in ks) if ks else None

cls = {"new_loses": {}, "new_wins": {}}
detail = {}
for s in S:
    r = rows[s]; N, B = r["new"], r["base"]
    if N["n"] == B["n"]: continue
    is34 = lambda b: b["k"] >= 3
    is12 = lambda b: b["k"] <= 2
    kits34 = sum(b["k"] for b in N["blocks"] if is34(b)); kitsN = sum(b["k"] for b in N["blocks"])
    uN12 = wmean(N["blocks"], is12); uN34 = wmean(N["blocks"], is34); uB12 = wmean(B["blocks"], is12)
    uNbar = ubar(N["blocks"])
    # counterfactual n via n ∝ 1/ubar
    def ncf(repl_cond, repl):
        return N["n"] * uNbar / ubar(N["blocks"], repl_cond, repl)
    cf_b = ncf(is34, uN12) if (kits34 and uN12) else None            # k3/k4 blocks as wide as new's own k1/k2
    cf_a = ncf(is12, uB12) if (uB12 and uN12) else None             # new's k1/k2 blocks as wide as base's k1/k2
    cf_ab = None
    if uB12 and uN12:
        t = 0; kk = 0
        for b in N["blocks"]:
            u = uB12 if is12(b) else (uB12 if is34(b) else b["w"]/b["k"])
            t += u * b["k"]; kk += b["k"]
        cf_ab = N["n"] * uNbar / (t / kk)
    gapB = N["n"] - N["nA"]  # phase B gain in new
    detail[s] = dict(dn=N["n"] - B["n"], kits34=kits34, kitsN=kitsN, uN12=uN12, uN34=uN34, uB12=uB12, cf_b=cf_b, cf_a=cf_a, cf_ab=cf_ab, phaseB_gain=gapB,
                     nA=N["nA"], n_new=N["n"], n_base=B["n"])
    if N["n"] < B["n"]:
        tgt = B["n"]
        ok = lambda v: v is not None and round(v) >= tgt
        if ok(cf_b) and not ok(cf_a): c = "b_k34_displacement"
        elif ok(cf_a) and not ok(cf_b): c = "a_seed_noise_k12"
        elif ok(cf_a) and ok(cf_b): c = "a_or_b_either_closes"
        elif ok(cf_ab): c = "a+b_both_needed"
        else: c = "d_other"
        cls["new_loses"][s] = c
    else:
        tgt = B["n"]
        if N["nA"] <= tgt: c = "c_tail_phaseB"
        else:
            # new wins already after phase A: due to k3/k4 or seed noise
            # counterfactual: k34 blocks as wide as base-like k12 (uB12); if new loses its edge -> k34 is the cause
            if kits34:
                t = sum((uB12 if is34(b) else b["w"]/b["k"]) * b["k"] for b in N["blocks"]) / kitsN if uB12 else None
                n34 = N["n"] * uNbar / t if t else None
            else: n34 = None
            if kits34 and n34 is not None and round(n34) <= tgt: c = "b_k34_gain"
            else: c = "a_seed_noise_or_other"
        cls["new_wins"][s] = c
for k, v in cls.items():
    cnt = {}
    for c in v.values(): cnt[c] = cnt.get(c, 0) + 1
    P(k, len(v), cnt)
# phase B stats
gB = np.array([rows[s]["new"]["n"] - rows[s]["new"]["nA"] for s in S])
P("new: phase B gain kits: mean %.3f, sets with gain>0: %d, sum %d" % (gB.mean(), (gB > 0).sum(), gB.sum()))
P("new: n at end of phase A  sum", sum(rows[s]["new"]["nA"] for s in S), " mean n/UB %.5f" % np.mean([rows[s]["new"]["nA"]/rows[s]["UB"] for s in S]))
P("base: sum n", nb.sum(), "(base has no phase B; its nA==n:", all(rows[s]["base"]["nA"] == rows[s]["base"]["n"] for s in S), ")")
# k34 usage
for k in (1, 2, 3, 4):
    P("new sets using k=%d blocks" % k, sum(any(b["k"] == k for b in rows[s]["new"]["blocks"]) for s in S),
      " kit share %.3f" % (sum(b["k"] for s in S for b in rows[s]["new"]["blocks"] if b["k"] == k) / nn.sum()))
for k in (1, 2, 3, 4):
    P("base sets using k=%d blocks" % k, sum(any(b["k"] == k for b in rows[s]["base"]["blocks"]) for s in S))
use34 = np.array([any(b["k"] >= 3 for b in rows[s]["new"]["blocks"]) for s in S])
P("diff n by new uses k3/k4: with %d sets mean dn %.3f ; without %d sets mean dn %.3f" % (use34.sum(), (nn-nb)[use34].mean(), (~use34).sum(), (nn-nb)[~use34].mean()))
for lo, hi in ((0,15),(15,25),(25,40),(40,1000)):
    m = (UB >= lo) & (UB < hi)
    if m.any(): P("UB[%d,%d) n=%d mean new %.4f base %.4f diff %.4f W/T/L %d/%d/%d" % (lo, hi, m.sum(), rn[m].mean(), rb[m].mean(), d[m].mean(), (nn>nb)[m].sum(), (nn==nb)[m].sum(), (nn<nb)[m].sum()))
# time of last commit
P("last commit time new: mean %.1f ; base mean %.1f" % (np.mean([rows[s]["new"]["last_commit_t"] for s in S]), np.mean([rows[s]["base"]["last_commit_t"] for s in S])))
# per-kit width: ubar both
ub_n = np.array([ubar(rows[s]["new"]["blocks"]) for s in S]); ub_b = np.array([ubar(rows[s]["base"]["blocks"]) for s in S])
P("mean per-kit width (blocks) new %.2f base %.2f ; ratio mean %.4f ; corr(dn, rel width diff)=%.3f" % (ub_n.mean(), ub_b.mean(), (ub_n/ub_b).mean(), np.corrcoef(nn-nb, ub_n/ub_b-1)[0,1]))
json.dump(dict(cls=cls, detail=detail), open(f"{OUT}/classes.json", "w"), default=float)

# ---- Q3 feature correlations
fn = ["UB", "Q", "types", "kitA", "kit_frac", "maxdim_rel", "minside_max_rel", "concav", "big_share", "maxpiece_area_share"]
best = np.maximum(nn, nb); rbest = best / UB
def tailgap(c):
    g = []
    for s in S:
        x = rows[s][c]; n = x["n"]; g.append((x["xmax"] * (n + 1) / n - L) / L)
    return np.array(g)
tg_n, tg_b = tailgap("new"), tailgap("base")
for name, rr in (("new", rn), ("base", rb), ("best", rbest)):
    P("-- Spearman corr of n/UB(%s) with features:" % name)
    for f in fn + ["tailgap_new"]:
        x = tg_n if f == "tailgap_new" else np.array([rows[s][f] for s in S], float)
        if np.ptp(x) == 0: P('   %-20s constant' % f); continue
        rho, p = stats.spearmanr(x, rr)
        P("   %-20s rho=%+.3f p=%.3g" % (f, rho, p))
P("n/UB distribution new: quantiles", np.round(np.quantile(rn, [0, .05, .1, .25, .5, .75, .9, 1]), 4))
P("n/UB distribution base: quantiles", np.round(np.quantile(rb, [0, .05, .1, .25, .5, .75, .9, 1]), 4))
# rounding-loss ceiling: n/UB lost per kit = 1/UB
P("mean 1/UB (one-kit granularity) %.4f ; mean (UB-n)/UB new %.4f" % ((1/UB).mean(), (1-rn).mean()))
# bottom 20 by best n/UB (tie-break new)
order = np.argsort(rbest + 1e-6 * rn)
hdr = "set UB n_new n_base best/UB Q types kitA% maxdim concav bigshare tailgap%"
P("-- bottom 20 by best-of-two n/UB:\n" + hdr)
for i in order[:20]:
    s = S[i]; r = rows[s]
    P("%s %3d %3d %3d %.3f %3d %3d %.2f %.2f %.3f %.2f %.2f" % (s, r["UB"], nn[i], nb[i], rbest[i], r["Q"], r["types"], 100*r["kit_frac"], r["maxdim_rel"], r["concav"], r["big_share"], 100*min(tg_n[i], tg_b[i])))
P("bottom20 mean features vs all: " + "; ".join("%s %.3f/%.3f" % (f, np.mean([rows[S[i]][f] for i in order[:20]]), np.mean([rows[s][f] for s in S])) for f in fn))
# bottom-quartile vs rest simple OLS of n/UB on features (standardized)
X = np.array([[rows[s][f] for f in ["UB","Q","types","maxdim_rel","concav","big_share","kit_frac"]] for s in S], float)
X[:, 0] = 1 / X[:, 0]  # 1/UB
sd = X.std(0); sd[sd==0] = 1; Xz = (X - X.mean(0)) / sd; A = np.c_[np.ones(len(S)), Xz]
coef, res, *_ = np.linalg.lstsq(A, rbest, rcond=None)
pred = A @ coef; r2 = 1 - ((rbest - pred) ** 2).sum() / ((rbest - rbest.mean()) ** 2).sum()
P("OLS best n/UB ~ [1/UB,Q,types,maxdim,concav,big_share,kit_frac] standardized coef:", dict(zip(["const","1/UB","Q","types","maxdim_rel","concav","big_share","kit_frac"], np.round(coef, 4))), "R2=%.3f" % r2)

# ---- Q4 portfolio and near misses
P("portfolio best-of-two: Sum n", best.sum(), "mean n/UB %.5f (new %.5f base %.5f) gain over new %+.5f, over base %+.5f" % (rbest.mean(), rn.mean(), rb.mean(), rbest.mean()-rn.mean(), rbest.mean()-rb.mean()))
P("portfolio sets where new wins/base wins/tie:", W, Lo, T)
def addkits(c, sh):
    add = []
    for i, s in enumerate(S):
        x = rows[s][c]; n = x["n"]; n2 = min(UB[i], int(math.floor(n * L / (x["xmax"] * (1 - sh)) + 1e-9)))
        add.append(n2 - n)
    return np.array(add)
for sh in (0.005, 0.01, 0.02, 0.03, 0.05):
    an, ab = addkits("new", sh), addkits("base", sh)
    # for the portfolio use the better config per set
    ap = []
    for i, s in enumerate(S):
        c = "new" if nn[i] >= nb[i] else "base"; x = rows[s][c]; n = x["n"]
        ap.append(min(UB[i], int(math.floor(n * L / (x["xmax"] * (1 - sh)) + 1e-9))) - n)
    ap = np.array(ap)
    P("shrink %.1f%%: new +%d kits in %d sets (n/UB +%.4f); base +%d in %d sets (+%.4f); portfolio-best +%d in %d sets (+%.4f)" % (100*sh, an.sum(), (an>0).sum(), (an/UB).mean(), ab.sum(), (ab>0).sum(), (ab/UB).mean(), ap.sum(), (ap>0).sum(), (ap/UB).mean()))
needed = np.array([min(tg_n[i], tg_b[i]) for i in range(len(S))]); belowUB = best < UB
P("tailgap (shrink needed for +1 kit, best config) quantiles over sets with n<UB:", np.round(np.quantile(needed[belowUB], [0, .1, .25, .5, .75, .9, 1]) * 100, 2), "%")
# phase B excess cross-check
ex = [(rows[s]["new"]["excess"]) for s in S if rows[s]["new"]["excess"] is not None]
P("new phase-B 'excess mm' (logged): n=%d median %.1f mm = %.2f%% of 6000" % (len(ex), np.median(ex), 100*np.median(ex)/L))
# seeds noise in same-k widths between configs: per-kit width ratio on k1/k2 blocks
r12 = []
for s in S:
    a = wmean(rows[s]["new"]["blocks"], lambda b: b["k"] <= 2); b_ = wmean(rows[s]["base"]["blocks"], lambda b: b["k"] <= 2)
    if a and b_: r12.append(a / b_ - 1)
r12 = np.array(r12); P("k1/k2 per-kit width new/base-1 over sets: mean %+.3f%% sd %.2f%% (n=%d)" % (100*r12.mean(), 100*r12.std(), len(r12)))

# ---- extra: logged phase-B excess (mm over 6000 needed for the n+1 plan; new config only) and near misses
exa = np.array([rows[s]["new"]["excess"] if rows[s]["new"]["excess"] is not None else np.nan for s in S])
ex_ok = ~np.isnan(exa) & (rows_nA := np.array([rows[s]["new"]["nA"] for s in S]) < UB)
P("logged excess mm (new, n<UB): quantiles 0/10/25/50/75/90/100:", np.round(np.quantile(exa[ex_ok], [0, .1, .25, .5, .75, .9, 1]), 1), "n=", int(ex_ok.sum()))
for mm in (30, 60, 90, 120, 180):
    m = ex_ok & (exa <= mm)
    P("sets with excess <= %d mm (%.1f%% of 6000): %d  -> n/UB +%.4f if all converted" % (mm, 100*mm/L, m.sum(), (1/UB[m]).sum()/len(S)))
P("sd of paired diff n/UB %.5f -> se %.5f ; minimal detectable |diff| (2se*1.96-ish, 80%% power ~2.8se) %.5f" % (d.std(ddof=1), d.std(ddof=1)/math.sqrt(len(d)), 2.8*d.std(ddof=1)/math.sqrt(len(d))))
P("-- discordant sets (new-base): set UB n_new n_base kits34/kitsN uN12 uN34 uB12 cf_b cf_a phaseB_gain nA class")
for s_, dd in detail.items():
    c = cls["new_loses"].get(s_) or cls["new_wins"].get(s_)
    f = lambda v: "-" if v is None else "%.1f" % v
    P(s_, rows[s_]["UB"], dd["n_new"], dd["n_base"], "%d/%d" % (dd["kits34"], dd["kitsN"]), f(dd["uN12"]), f(dd["uN34"]), f(dd["uB12"]), f(dd["cf_b"]), f(dd["cf_a"]), dd["phaseB_gain"], dd["nA"], c)
open(f"{OUT}/report.txt", "w").write("\n".join(out))
print("\n".join(out))
