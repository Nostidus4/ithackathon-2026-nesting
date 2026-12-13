#!/usr/bin/env python3
"""Dataset analysis for the fabric nesting hackathon. Run:
   .venv/bin/python experiments/dataset_analysis/analyze_dataset.py
Outputs to results/dataset_analysis/. Deterministic (seed 42)."""
import json, re, glob, os, sys, math, collections
import numpy as np, pandas as pd
import shapely
from shapely.geometry import Polygon
from shapely import affinity
from shapely.geometry.polygon import orient
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DATA = os.path.join(ROOT, "data/official_repo/train")
OUT = os.path.join(ROOT, "results/dataset_analysis")
os.makedirs(OUT, exist_ok=True)
L, W = 6000.0, 1500.0
SEED = 42
NS = 256  # resample points

def resample(poly, n=NS):
    p = np.array(orient(poly, 1.0).exterior.coords)
    seg = np.hypot(*np.diff(p, axis=0).T)
    cum = np.concatenate([[0], np.cumsum(seg)])
    t = np.linspace(0, cum[-1], n, endpoint=False)
    return np.c_[np.interp(t, cum, p[:, 0]), np.interp(t, cum, p[:, 1])]

def kabsch(A, B):  # rotation R (det+1) s.t. B@R.T ~ A ; both centered
    H = B.T @ A
    U, S, Vt = np.linalg.svd(H)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    D = np.diag([1, d])
    return Vt.T @ D @ U.T

def iou(P, Q):
    u = P.union(Q).area
    return P.intersection(Q).area / u if u > 0 else 0

def best_rot_match(PA, PB, topk=3):
    """best IoU of PB rotated/translated onto PA (no reflection)."""
    A = resample(PA); B = resample(PB)
    ca, cb = PA.centroid, PB.centroid
    A0 = A - [ca.x, ca.y]; B0 = B - [cb.x, cb.y]
    da = np.hypot(*A0.T); db = np.hypot(*B0.T)
    c = np.fft.irfft(np.fft.rfft(da).conj() * np.fft.rfft(db), n=NS)  # corr
    err = (da**2).sum() + (db**2).sum() - 2 * c  # err[s] = |da - roll(db,-s)|^2
    best = 0
    A_poly = affinity.translate(PA, -ca.x, -ca.y)
    for s in np.argsort(err)[:topk]:
        Bs = np.roll(B0, -s, axis=0)
        R = kabsch(A0, Bs)
        ang = math.degrees(math.atan2(R[1, 0], R[0, 0]))
        Bp = affinity.rotate(affinity.translate(PB, -cb.x, -cb.y), ang, origin=(0, 0))
        # R from kabsch maps B->A as B@R.T i.e. rotation by ang CCW
        best = max(best, iou(A_poly, Bp))
    return best

def mirror(P):
    return orient(affinity.scale(P, yfact=-1, origin=(0, 0)), 1.0)

def rot_sym_order(P):
    """largest k in (6,4,3,2) with IoU>0.98 under rotation by 360/k about centroid; else 1."""
    c = P.centroid
    for k in (6, 4, 3, 2):
        if iou(P, affinity.rotate(P, 360 / k, origin=c)) > 0.98:
            return k
    return 1

def hull_metrics(hull):
    pts = np.array(hull.exterior.coords)[:-1]
    best = (1e18, 0)
    for i in range(len(pts)):
        e = pts[(i + 1) % len(pts)] - pts[i]
        n = np.hypot(*e)
        if n == 0: continue
        u = e / n; v = np.array([-u[1], u[0]])
        w = (pts - pts[i]) @ v
        l = (pts - pts[i]) @ u
        width = w.max() - w.min(); length = l.max() - l.min()
        if width < best[0]: best = (width, length)
    d = 0
    for i in range(len(pts)):
        d = max(d, np.hypot(*(pts - pts[i]).T).max())
    return best[0], best[1], d

def load():
    files = sorted(glob.glob(os.path.join(DATA, "set_*.json")))
    return files

def main():
    files = load()
    keys_top = collections.Counter(); keys_piece = collections.Counter()
    LW = collections.Counter(); prec_hist = collections.Counter()
    rows = []; srows = []; polys = {}
    for f in files:
        name = os.path.basename(f)[:-5]
        raw = open(f).read()
        d = json.loads(raw)
        keys_top.update(d.keys()); LW[(d["L"], d["W"])] += 1
        mp = max([len(x) for x in re.findall(r"\d+\.(\d+)", raw)] or [0]); prec_hist[mp] += 1
        for pc in d["pieces"]:
            keys_piece.update(pc.keys())
            v = np.array(pc["vertices"], float)
            n = len(v)
            closed = bool(np.allclose(v[0], v[-1])) if n > 1 else False
            vv = v[:-1] if closed else v
            m = len(vv)
            edges = np.roll(vv, -1, axis=0) - vv
            el = np.hypot(*edges.T)
            consec_dup = int((el == 0).sum())
            poly = Polygon(vv)
            valid = poly.is_valid
            sa = 0.5 * (vv[:, 0] * np.roll(vv[:, 1], -1) - np.roll(vv[:, 0], -1) * vv[:, 1]).sum()
            pol = orient(poly, 1.0) if valid else poly
            vo = np.array(pol.exterior.coords)[:-1]
            a_ = vo - np.roll(vo, 1, axis=0); b_ = np.roll(vo, -1, axis=0) - vo
            cross = a_[:, 0] * b_[:, 1] - a_[:, 1] * b_[:, 0]
            la = np.hypot(*a_.T); lb = np.hypot(*b_.T)
            with np.errstate(all="ignore"):
                sinang = cross / (la * lb); dot = (a_ * b_).sum(1)
                turn = np.degrees(np.arctan2(cross, dot))  # signed turn, CCW polygon: +convex
            collinear = int((np.abs(turn) < 0.5).sum())
            reflex = int((turn < -0.5).sum())
            spike = int((np.abs(turn) > 175).sum())  # interior angle <5deg (or >355)
            hull = pol.convex_hull
            mw, ml, diam = hull_metrics(hull)
            mrr = pol.minimum_rotated_rectangle
            mc = np.array(mrr.exterior.coords)
            s1 = np.hypot(*(mc[1] - mc[0])); s2 = np.hypot(*(mc[2] - mc[1]))
            rw, rl = sorted([s1, s2])
            minx, miny = vv.min(0); maxx, maxy = vv.max(0)
            dec = max([len(x) for x in re.findall(r"\d+\.(\d+)", json.dumps(pc["vertices"]))] or [0])
            area = pol.area if valid else abs(sa)
            row = dict(set=name, id=pc["id"], qty=pc["quantity"], nverts=m, closed_repeat=closed,
                valid=valid, ccw_input=sa > 0, consec_dup=consec_dup, collinear=collinear, reflex=reflex,
                spike=spike, min_edge=el.min(), max_edge=el.max(), area=area, perimeter=pol.length,
                bbox_w=maxx - minx, bbox_h=maxy - miny, min_x=minx, min_y=miny,
                mrr_short=rw, mrr_long=rl, aspect=rl / max(rw, 1e-9), hull_area=hull.area,
                convexity=area / hull.area, min_width=mw, len_at_minw=ml, diameter=diam,
                is_convex=reflex == 0, decimals=dec, is_hole=len(pol.interiors) > 0)
            rows.append(row); polys[(name, pc["id"])] = pol
    P = pd.DataFrame(rows)
    # ---- set-level
    FA = L * W
    for name, g in P.groupby("set", sort=True):
        q = g.qty.values
        sa_ = (g.area * q).sum(); ha = (g.hull_area * q).sum()
        buf = sum(polys[(name, r.id)].buffer(0.5).area * r.qty for r in g.itertuples())
        srows.append(dict(set=name, n_types=len(g), n_pieces=int(q.sum()), set_area=sa_, hull_area_sum=ha,
            buf_area=buf, ub_area=math.floor(FA / sa_), ub_buf=math.floor(FA / buf), ub_hull=math.floor(FA / ha),
            mean_convexity=(g.convexity * g.qty).sum() / q.sum(), max_dim=g.diameter.max(),
            max_min_width=g.min_width.max(), mean_nverts=g.nverts.mean(), max_nverts=g.nverts.max(),
            sum_nverts=int((g.nverts * q).sum())))
    S = pd.DataFrame(srows)
    # ---- symmetry & congruence
    sym = []
    for r in P.itertuples():
        pol = orient(polys[(r.set, r.id)], 1.0)
        msym = best_rot_match(pol, mirror(pol), 4) if r.area > 0 else 0
        k = rot_sym_order(pol)
        sym.append((msym, k))
    P["mirror_iou"] = [s[0] for s in sym]; P["mirror_sym"] = P.mirror_iou > 0.98
    P["rot_order"] = [s[1] for s in sym]
    cong = []
    for name, g in P.groupby("set", sort=True):
        ids = list(g.id); nrot = nmir = 0; pairs = []
        for i in range(len(ids)):
            for j in range(i + 1, len(ids)):
                a = g[g.id == ids[i]].iloc[0]; b = g[g.id == ids[j]].iloc[0]
                if abs(a.area - b.area) / max(a.area, 1e-9) > 0.01 or abs(a.perimeter - b.perimeter) / a.perimeter > 0.01: continue
                pa = orient(polys[(name, ids[i])], 1.0); pb = orient(polys[(name, ids[j])], 1.0)
                r_ = best_rot_match(pa, pb); m_ = best_rot_match(pa, mirror(pb))
                if r_ > 0.98: nrot += 1; pairs.append((ids[i], ids[j], "rot", r_))
                elif m_ > 0.98: nmir += 1; pairs.append((ids[i], ids[j], "mirror", m_))
        cong.append(dict(set=name, rot_congruent_pairs=nrot, mirror_only_pairs=nmir, pairs=json.dumps(pairs)))
    C = pd.DataFrame(cong)
    S = S.merge(C, on="set")
    sg = P.groupby("set")
    S["frac_mirror_sym_types"] = sg.mirror_sym.mean().values
    S["n_convex_types"] = sg.is_convex.sum().values
    # ---- cross-set fingerprints (template detection)
    P["fp"] = list(zip(P.nverts, P.area.round(0)))
    fpc = P.fp.value_counts()
    P["fp_rep"] = P.fp.map(fpc)
    P.drop(columns="fp").to_csv(f"{OUT}/pieces.csv", index=False)
    S.to_csv(f"{OUT}/sets.csv", index=False)
    # ---- split
    rng = np.random.default_rng(SEED)
    S["a_bin"] = pd.qcut(S.set_area, 4, labels=False); S["n_bin"] = pd.qcut(S.n_pieces, 3, labels=False, duplicates="drop")
    dev, ev = [], []
    for _, g in S.groupby(["a_bin", "n_bin"]):
        names = list(g.set); rng.shuffle(names)
        k = max(1, round(0.2 * len(names))); dev += names[:k]; ev += names[k:]
    dev = sorted(dev); ev = sorted(ev)
    mini = sorted(rng.choice(dev, 30, replace=False).tolist())
    json.dump(dict(seed=SEED, stratify="set_area quartile x n_pieces tercile", mini_30=mini, dev=dev, eval=ev,
        note="dev (~20%) for tuning, eval (~80%) held for final reporting; mini_30 subset of dev for quick loops"),
        open(f"{OUT}/split.json", "w"), indent=1)
    S.drop(columns=["a_bin", "n_bin"]).to_csv(f"{OUT}/sets.csv", index=False)
    # ---- summary printout
    def q(s): return dict(min=float(s.min()), p25=float(s.quantile(.25)), median=float(s.median()), p75=float(s.quantile(.75)), max=float(s.max()), mean=float(s.mean()))
    summ = dict(files=len(files), keys_top=dict(keys_top), keys_piece=dict(keys_piece), LW={str(k): v for k, v in LW.items()},
        max_decimals_per_file=dict(prec_hist), piece_types=len(P), pieces_total=int(P.qty.sum()),
        qty_dist=P.qty.value_counts().sort_index().to_dict(), types_per_set=S.n_types.value_counts().sort_index().to_dict(),
        n_pieces=q(S.n_pieces), nverts=q(P.nverts), nverts_hist=P.nverts.value_counts().sort_index().to_dict(),
        valid_all=bool(P.valid.all()), n_invalid=int((~P.valid).sum()), holes=int(P.is_hole.sum()),
        closed_repeat=int(P.closed_repeat.sum()), ccw_input=int(P.ccw_input.sum()), cw_input=int((~P.ccw_input).sum()),
        consec_dup=int((P.consec_dup > 0).sum()), collinear_types=int((P.collinear > 0).sum()), collinear_verts=int(P.collinear.sum()),
        spike_types=int((P.spike > 0).sum()), min_edge=q(P.min_edge), min_edge_lt1=int((P.min_edge < 1).sum()),
        min_edge_lt0_1=int((P.min_edge < 0.1).sum()), min_x_zero=int((P.min_x.abs() < 1e-9).sum()), min_y_zero=int((P.min_y.abs() < 1e-9).sum()),
        decimals=P.decimals.value_counts().sort_index().to_dict(),
        area=q(P.area), perimeter=q(P.perimeter), bbox_w=q(P.bbox_w), bbox_h=q(P.bbox_h), mrr_long=q(P.mrr_long), mrr_short=q(P.mrr_short),
        aspect=q(P.aspect), convexity=q(P.convexity), frac_convex=float(P.is_convex.mean()), reflex=q(P.reflex),
        min_width=q(P.min_width), diameter=q(P.diameter),
        minw_gt1500=int((P.min_width > W).sum()), diam_gt_1500=int((P.diameter > W).sum()), len_at_minw_gt6000=int((P.len_at_minw > L).sum()),
        minw_lt5=int((P.min_width < 5).sum()), minw_lt10=int((P.min_width < 10).sum()), convexity_lt_0_5=int((P.convexity < .5).sum()),
        convexity_lt_0_7=int((P.convexity < .7).sum()), aspect_gt_10=int((P.aspect > 10).sum()), aspect_gt_20=int((P.aspect > 20).sum()),
        set_area=q(S.set_area), ub_area=q(S.ub_area), ub_buf=q(S.ub_buf), ub_hull=q(S.ub_hull),
        ub_buf_lt_ub_area=int((S.ub_buf < S.ub_area).sum()),
        mirror_sym_types=int(P.mirror_sym.sum()), rot_order=P.rot_order.value_counts().sort_index().to_dict(),
        sets_with_rot_congruent=int((S.rot_congruent_pairs > 0).sum()), sets_with_mirror_pairs=int((S.mirror_only_pairs > 0).sum()),
        total_rot_pairs=int(S.rot_congruent_pairs.sum()), total_mirror_pairs=int(S.mirror_only_pairs.sum()),
        fp_unique=int((fpc == 1).sum()), fp_total=len(fpc), types_with_fp_repeat=int((P.fp_rep > 1).sum()),
        corr=S[["n_pieces", "n_types", "set_area", "mean_nverts", "mean_convexity", "ub_area"]].corr().round(3).to_dict(),
        split=dict(dev=len(dev), eval=len(ev), mini=len(mini)))
    json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1, default=str)
    print(json.dumps(summ, indent=1, default=str))
    # ---- plots
    def hist(ax, x, title, bins=40, **kw):
        ax.hist(x, bins=bins, color="#3b6ea5", **kw); ax.set_title(title, fontsize=10)
    fig, ax = plt.subplots(2, 3, figsize=(15, 8))
    hist(ax[0, 0], P.nverts, "vertices per piece type", bins=range(0, 100, 2))
    hist(ax[0, 1], S.n_pieces, "pieces per set", bins=range(8, 42))
    hist(ax[0, 2], P.convexity, "convexity = area/hull area (per type)")
    hist(ax[1, 0], S.set_area / 1e6, "set area (m^2)")
    hist(ax[1, 1], S.ub_area, "UB #sets (area / set area)", bins=30)
    hist(ax[1, 2], S.ub_hull, "UB #sets (hull-sum, pessimistic)", bins=30)
    fig.tight_layout(); fig.savefig(f"{OUT}/histograms.png", dpi=110); plt.close(fig)
    fig, ax = plt.subplots(1, 3, figsize=(15, 4))
    hist(ax[0], np.log10(P.area), "log10 piece area (mm^2)"); hist(ax[1], np.log10(P.aspect), "log10 aspect (MRR)")
    hist(ax[2], np.log10(P.min_edge.clip(1e-3)), "log10 min edge (mm)")
    fig.tight_layout(); fig.savefig(f"{OUT}/histograms2.png", dpi=110); plt.close(fig)
    # examples
    pick = [S.loc[S.set_area.idxmin(), "set"], S.loc[S.set_area.idxmax(), "set"], S.loc[S.n_pieces.idxmin(), "set"],
            S.loc[S.n_pieces.idxmax(), "set"]] + list(S.set.iloc[rng.choice(len(S), 2, replace=False)])
    for k, name in enumerate(pick):
        g = P[P.set == name]
        fig, ax = plt.subplots(figsize=(14, 7)); x = y = rowh = 0; maxw = 2200
        for r in g.itertuples():
            pol = polys[(name, r.id)]
            pol = affinity.translate(pol, -pol.bounds[0], -pol.bounds[1]); b = pol.bounds
            w, h = b[2], b[3]
            if x + w > maxw: x = 0; y -= rowh + 40; rowh = 0
            xs, ys = pol.exterior.xy
            ax.fill(np.array(xs) + x, np.array(ys) + y - h, alpha=.6, ec="k", lw=.5)
            ax.text(x, y - h - 12, f"{r.id} x{r.qty}", fontsize=6)
            x += w + 40; rowh = max(rowh, h + 20)
        ax.set_aspect("equal"); ax.set_title(f"{name}: {len(g)} types, {int(g.qty.sum())} pieces, set area {S[S.set==name].set_area.iloc[0]/1e6:.3f} m^2")
        fig.tight_layout(); fig.savefig(f"{OUT}/example_{k}_{name}.png", dpi=90); plt.close(fig)
    print("examples:", pick)

if __name__ == "__main__":
    main()
