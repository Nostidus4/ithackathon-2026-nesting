"""Pretrained prior for the planner's online utilisation model (issue #47).

predict(n, spp) gives the expected utilisation of a marker with n sets per size, nested with spp seconds per piece, from pattern geometry only.
Features: per-size kit statistics (convexity, bounding-box fill, piece height / cloth width, elongation, compactness, piece size) pooled over the
mix by area share, plus mix size, run length and mode. The model is a ridge regression (optionally plus a small tree ensemble) stored in
server/prior_model.json; it is trained by experiments/train_prior.py on markers nested with our own engine. No file names are used.
"""
from __future__ import annotations
import json, math, os
from pathlib import Path
import numpy as np
from .core import area

MODEL_PATH = Path(os.environ.get("PRIOR_MODEL", Path(__file__).with_name("prior_model.json")))
PER_SIZE = ["convex", "fill", "hmean", "hmax", "elong", "compact", "psize", "small"]
NAMES = PER_SIZE + ["log_k", "inv_k", "log_pieces", "wl", "sqrt_wl", "ntypes", "nsizes", "maxshare", "log_spp", "per_set", "one_way", "inv_k_wl"]


def _hull(pts):
    pts = sorted(set(map(tuple, pts)))
    if len(pts) < 3: return pts
    def cross(o, a, b): return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, up = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(up) >= 2 and cross(up[-2], up[-1], p) <= 0: up.pop()
        up.append(p)
    return lo[:-1] + up[:-1]


def _perimeter(v): return sum(math.dist(v[i], v[(i + 1) % len(v)]) for i in range(len(v)))


def size_stats(pieces, W):
    """Area-weighted kit statistics of one size (pieces: raw dicts with vertices, quantity)."""
    a, hu, bw, bh, q, per = [], [], [], [], [], []
    for p in pieces:
        v = p["vertices"]; xs = [x for x, _ in v]; ys = [y for _, y in v]
        a.append(area(v)); hu.append(max(area(_hull(v)), 1e-9)); bw.append(max(xs) - min(xs)); bh.append(max(ys) - min(ys)); q.append(int(p["quantity"])); per.append(_perimeter(v))
    a, hu, bw, bh, q, per = map(np.array, (a, hu, bw, bh, q, per)); A = float((a * q).sum()); w = a * q / A
    return {"A": A, "P": int(q.sum()), "T": len(a), "convex": float((w * a / hu).sum()), "fill": float((a * q).sum() / (bw * bh * q).sum()),
            "hmean": float((w * bh).sum() / W), "hmax": float(bh.max() / W), "elong": float((w * np.log(np.maximum(bw, 1) / np.maximum(bh, 1))).sum()),
            "compact": float((w * per / np.sqrt(a)).sum()), "psize": float((w * np.sqrt(a)).sum() / W), "small": float((q * (a < .005 * A)).sum() / q.sum())}


def order_stats(o):
    return {"W": o.W, "sizes": o.sizes, "by": {s: size_stats(o.by_size[s], o.W) for s in o.sizes}}


def features(st, mode, ns, spp):
    """ns: list of per-size set counts (order of st['sizes']); returns an (len(ns), len(NAMES)) array."""
    ns = np.array(ns, float); S = st["sizes"]; W = st["W"]; by = [st["by"][s] for s in S]
    A = np.array([b["A"] for b in by]); P = np.array([b["P"] for b in by]); Ty = np.array([b["T"] for b in by])
    k = ns.sum(1); am = ns * A; tot = am.sum(1); w = am / tot[:, None]
    cols = [w @ np.array([b[f] for b in by]) for f in PER_SIZE]
    pieces = ns @ P; wl = W * W / tot
    cols += [np.log(k), 1 / k, np.log(pieces), wl, np.sqrt(wl), (ns > 0).astype(float) @ Ty / np.maximum((ns > 0).sum(1), 1), (ns > 0).sum(1), w.max(1),
             np.full(len(ns), math.log(max(spp, .01) / .3)), np.full(len(ns), float(mode == "per_set")), np.full(len(ns), float(mode == "one_way")), wl / k]
    return np.stack(cols, 1)


class Prior:
    """Ridge on standardised features (+ optional boosted stumps/trees stored as arrays)."""
    def __init__(self, d): self.d = d; self.mu = np.array(d["mu"]); self.sd = np.array(d["sd"]); self.w = np.array(d["w"]); self.b = d["b"]; self.trees = d.get("trees", [])

    @staticmethod
    def load(path=MODEL_PATH):
        try: return Prior(json.load(open(path)))
        except (OSError, ValueError, KeyError): return None

    def raw(self, X):
        Z = (X - self.mu) / self.sd; y = Z @ self.w + self.b
        for t in self.trees: y = y + self.d.get("lr", 1.0) * self._tree(t, Z)
        return y

    @staticmethod
    def _tree(t, Z):
        f, thr, l, r, v = (np.array(t[k]) for k in ("f", "thr", "l", "r", "v")); node = np.zeros(len(Z), int)
        while True:
            leaf = f[node] < 0
            if leaf.all(): return v[node]
            nxt = np.where(Z[np.arange(len(Z)), np.maximum(f[node], 0)] <= thr[node], l[node], r[node]); node = np.where(leaf, node, nxt)

    def for_order(self, o, mode):
        st = order_stats(o); lo, hi = self.d.get("clip", [.3, .97])
        return lambda ns, spp: np.clip(self.raw(features(st, mode, ns, spp)), lo, hi)
