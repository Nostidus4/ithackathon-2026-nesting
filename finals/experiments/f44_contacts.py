"""F44 step A analysis: contacts of large pieces in many short runs, recurrence, held-out prediction of the length.
  python experiments/f44_contacts.py RUNSDIR ORDER [--gap 5] [--tol 20]"""
import argparse, gzip, json, os, sys
import numpy as np
from scipy.stats import spearmanr, mannwhitneyu
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [ROOT, ROOT + "/experiments"]
from shapely.geometry import Polygon
from shapely.strtree import STRtree
from server.core import rot, area

def contacts(o, items, placed, gap=5., big=.25):
    """list of (ta, tb, rel, dx, dy, sa, sb): one entry per ordered pair (a->b) of large pieces closer than gap mm; offset of centres in the frame of a."""
    P = []; cnt = {}
    for i, d, tx, ty in placed:
        i = int(i); d = int(round(d)) % 360; v = rot(items[i].piece["vertices"], d); g = Polygon([(x + tx, y + ty) for x, y in v]).buffer(0)
        k = cnt.get(i, 0); cnt[i] = k + 1; P.append((i, d, g, items[i].slots[k], items[i].size))
    top = max(area(it.piece["vertices"]) for it in items); isbig = [area(it.piece["vertices"]) >= big * top for it in items]
    B = [p for p in P if isbig[p[0]]]; tree = STRtree([p[2] for p in B]); out = []
    for a, pa in enumerate(B):
        for b in tree.query(pa[2].buffer(gap)):
            if b == a: continue
            pb = B[b]
            if pa[2].distance(pb[2]) > gap: continue
            c = np.array(pb[2].centroid.coords[0]) - np.array(pa[2].centroid.coords[0])
            if pa[1] == 180: c = -c
            out.append((pa[0], pb[0], (pb[1] - pa[1]) % 360, c[0], c[1], pa[3], pb[3]))
    return out

def cluster_offsets(C, tol):
    """leader clustering of (ta,tb,rel,dx,dy) -> list of leaders; returns assign(c) -> cluster id."""
    leaders = []; byk = {}
    for c in C:
        k = c[:3]; L = byk.setdefault(k, [])
        for j, (x, y, _) in enumerate(L):
            if (x - c[3]) ** 2 + (y - c[4]) ** 2 <= tol ** 2: break
        else: L.append((c[3], c[4], len(leaders))); leaders.append(k + (c[3], c[4]))
    def assign(c):
        L = byk.get(c[:3], []); best = None
        for x, y, j in L:
            d = (x - c[3]) ** 2 + (y - c[4]) ** 2
            if d <= tol ** 2 and (best is None or d < best[0]): best = (d, j)
        return None if best is None else best[1]
    return leaders, assign

def ridge_cv(X, y, folds=6, lam=None, seed=0):
    n = len(y); idx = np.random.RandomState(seed).permutation(n); pred = np.zeros(n)
    for f in range(folds):
        te = idx[f::folds]; tr = np.setdiff1d(idx, te); mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-9; A = (X[tr] - mu) / sd; B = (X[te] - mu) / sd
        yy = y[tr] - y[tr].mean(); best = None
        for l in ([lam] if lam else [1, 10, 100, 1000]):       # inner choice of lambda by leave-out within train
            m = len(tr); h = np.arange(m) % 4; e = 0
            for q in range(4):
                a, b = h != q, h == q; w = np.linalg.solve(A[a].T @ A[a] + l * np.eye(A.shape[1]), A[a].T @ (yy[a] - yy[a].mean())); e += ((A[b] @ w + yy[a].mean() - yy[b]) ** 2).sum()
            if best is None or e < best[0]: best = (e, l)
        w = np.linalg.solve(A.T @ A + best[1] * np.eye(A.shape[1]), A.T @ yy); pred[te] = B @ w + y[tr].mean()
    r2 = 1 - ((y - pred) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return r2, spearmanr(pred, y)[0]

def analyse(name, runsdir, gap, tol, rng=np.random.RandomState(1)):
    from f44_runs import setup
    D = json.load(gzip.open(f"{runsdir}/{name}.json.gz", "rt")); o, n, c, items = setup(name); R = D["runs"]; L = np.array([r["L"] for r in R])
    CT = [contacts(o, items, r["placed"], gap) for r in R]; rec = contacts(o, items, c["placed"], gap)
    print(f"== {name} mix {n} record {c['L']:.0f}  runs {len(R)}  L min/med/max {L.min():.0f}/{np.median(L):.0f}/{L.max():.0f}  (record is a longer, polished run)")
    print(f"contacts per layout {np.mean([len(x) for x in CT]):.1f}  (record {len(rec)}); large item types {sorted({x[0] for t in CT for x in t})}")
    # recurrence of type pairs and of clusters
    allc = [x for t in CT for x in t]; leaders, assign = cluster_offsets(allc, tol)
    ids = [[assign(x) for x in t] for t in CT]; K = len(leaders)
    inrun = np.zeros(K); within = []
    M = np.zeros((len(R), K))
    for r, t in enumerate(ids):
        for j in t: M[r, j] += 1
    inrun = (M > 0).mean(0); tot = M.sum(0)
    print(f"offset clusters (tol {tol}): {K}; contacts {len(allc)}; share of contacts in clusters seen in >=25% of runs {tot[inrun >= .25].sum() / tot.sum():.2f}, >=50%: {tot[inrun >= .5].sum() / tot.sum():.2f}; mean runs-share of a contact's cluster {(tot * inrun).sum() / tot.sum():.2f}")
    # within one layout: multiple sets repeat the same contact
    multi = [(M[r] >= 2).sum() / max(1, (M[r] > 0).sum()) for r in range(len(R))]
    print(f"within a layout: share of its contact clusters occurring >=2 times {np.mean(multi):.2f}")
    # the same, type-pair only
    tp = {}
    for t in CT:
        for x in t: tp.setdefault(x[:3], set())
    # random baseline: same pair types but offsets shifted randomly by +-300 mm
    shuf = [(x[0], x[1], x[2], x[3] + rng.uniform(-300, 300), x[4] + rng.uniform(-300, 300)) for x in allc]; l2, a2 = cluster_offsets(shuf, tol)
    print(f"  baseline with offsets scattered randomly: {len(l2)} clusters (vs {K})")
    # which pair of types
    import collections; cc = collections.Counter(x[:3] for x in allc); print("  top type-pairs (a,b,turn):count", cc.most_common(4))
    # records: contacts of the record that fall in a cluster found in the runs
    ra = [assign(x) for x in rec]; hit = [j for j in ra if j is not None]
    print(f"record: {len(hit)}/{len(rec)} contacts fall into a cluster of the runs; those clusters seen in {np.mean([inrun[j] for j in hit]) if hit else 0:.2f} of runs on average (all contacts: {(tot * inrun).sum() / tot.sum():.2f})")
    # held-out prediction. clusters rebuilt inside each fold from train runs only
    folds = 6; idx = np.random.RandomState(0).permutation(len(R)); pred_s = []; pred_t = np.zeros(len(R)); pred_n = np.zeros(len(R))
    def feats(tr, te):
        lead, asg = cluster_offsets([x for r in tr for x in CT[r]], tol); ids_ = {r: [asg(x) for x in CT[r]] for r in list(tr) + list(te)}
        pres = np.zeros(len(lead))
        for r in tr:
            for j in set(ids_[r]):
                if j is not None: pres[j] += 1
        keep = [j for j in range(len(lead)) if pres[j] >= max(3, .1 * len(tr))]; pos = {j: q for q, j in enumerate(keep)}
        def F(r):
            v = np.zeros(len(keep))
            for j in ids_[r]:
                if j in pos: v[pos[j]] += 1
            return v
        return np.array([F(r) for r in tr]), np.array([F(r) for r in te]), len(keep)
    # custom CV with fold-specific features
    pred = np.zeros(len(R)); nk = []
    for f in range(folds):
        te = idx[f::folds]; tr = np.setdiff1d(idx, te); A, B, k = feats(tr, te); nk.append(k)
        if k == 0: pred[te] = L[tr].mean(); continue
        mu, sd = A.mean(0), A.std(0) + 1e-9; A = (A - mu) / sd; B = (B - mu) / sd; yy = L[tr] - L[tr].mean(); best = None
        for l in (1, 10, 100, 1000):
            e = 0; m = len(tr); h = np.arange(m) % 4
            for q in range(4):
                a, b = h != q, h == q; w = np.linalg.solve(A[a].T @ A[a] + l * np.eye(k), A[a].T @ (yy[a] - yy[a].mean())); e += ((A[b] @ w + yy[a].mean() - yy[b]) ** 2).sum()
            if best is None or e < best[0]: best = (e, l)
        w = np.linalg.solve(A.T @ A + best[1] * np.eye(k), A.T @ yy); pred[te] = B @ w + L[tr].mean()
    r2 = 1 - ((L - pred) ** 2).sum() / ((L - L.mean()) ** 2).sum(); rho = spearmanr(pred, L)[0]
    nc = np.array([len(t) for t in CT]); rho_n = spearmanr(nc, L)[0]
    perm = [spearmanr(rng.permutation(pred), L)[0] for _ in range(300)]
    print(f"held-out ridge on cluster counts ({np.mean(nk):.0f} features/fold): CV R2 {r2:+.3f}, Spearman(pred, L) {rho:+.3f} (permutation 95% {np.percentile(perm, 2.5):+.2f}..{np.percentile(perm, 97.5):+.2f}); total contacts vs L: {rho_n:+.3f}")
    # enrichment: pick clusters on a random half, test on the other half
    res = []
    for rep in range(20):
        p = np.random.RandomState(rep).permutation(len(R)); A_, B_ = p[:len(R) // 2], p[len(R) // 2:]
        lead, asg = cluster_offsets([x for r in A_ for x in CT[r]], tol)
        def vec(r):
            v = np.zeros(len(lead))
            for j in [asg(x) for x in CT[r]]:
                if j is not None: v[j] += 1
            return v
        XA = np.array([vec(r) for r in A_]); XB = np.array([vec(r) for r in B_]); ok = (XA > 0).mean(0) >= .15
        if ok.sum() < 3: continue
        sc = np.array([spearmanr(XA[:, j], L[A_])[0] if XA[:, j].std() > 0 else 0 for j in range(len(lead))]); sel = np.where(ok)[0]; sel = sel[np.argsort(sc[sel])]
        good, bad = sel[:5], sel[-5:]     # most negative correlation with L = good
        s = XB[:, good].sum(1) - XB[:, bad].sum(1); res.append(spearmanr(s, -L[B_])[0])
    print(f"enrichment, clusters chosen on half A, score tested on half B: mean Spearman(score, -L) {np.nanmean(res):+.3f} over {len(res)} splits")
    q = np.argsort(L); best, worst = q[:len(L) // 4], q[-len(L) // 4:]
    print(f"best quarter L {L[best].mean():.0f}, worst quarter {L[worst].mean():.0f}; contacts per layout best {nc[best].mean():.1f} worst {nc[worst].mean():.1f}")
    return dict(name=name, K=K, r2=r2, rho=rho, enrich=float(np.nanmean(res)) if res else None, rec_hit=len(hit) / max(1, len(rec)))

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("runs"); ap.add_argument("names", nargs="+"); ap.add_argument("--gap", type=float, default=5); ap.add_argument("--tol", type=float, default=20)
    a = ap.parse_args()
    for nm in a.names: analyse(nm, a.runs, a.gap, a.tol)
