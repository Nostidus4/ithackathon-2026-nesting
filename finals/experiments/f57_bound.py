"""F57: can a rigorous upper bound on efficiency tell which orders have room?
Step 0a: slice relaxation (sum of vertical chords <= W at every x). We construct a FEASIBLE
point of the relaxation (fractional/greedy positions, no 2-D disjointness) for the piece set of
every stored record marker; its length L_rel >= L* (relaxation optimum), so eff_bound >= A/(W L_rel).
Run:  OMP_NUM_THREADS=1 taskpolicy -b python experiments/f57_bound.py slice
"""
import json, gzip, glob, sys, os
import numpy as np
from shapely.geometry import Polygon
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
STEP = 2.0  # mm

def chord_profile(verts, step=STEP):
    """h[k] = total chord length of polygon at x = x0 + (k+.5)*step (cell-mean of exact chord)."""
    v = np.asarray(verts, float)
    if Polygon(v).exterior.is_ccw is False: v = v[::-1]
    x0, x1 = v[:, 0].min(), v[:, 0].max()
    n = int(np.ceil((x1 - x0) / step)); xs = x0 + (np.arange(n) + .5) * step
    h = np.zeros(n)
    a = v; b = np.roll(v, -1, 0)
    for (ax, ay), (bx, by) in zip(a, b):
        if ax == bx: continue
        lo, hi = min(ax, bx), max(ax, bx)
        m = (xs >= lo) & (xs < hi)
        y = ay + (by - ay) * (xs[m] - ax) / (bx - ax)
        h[m] += -np.sign(bx - ax) * y
    return h

def load_order(name):
    d = json.load(open(f'{ROOT}/data/{name}.json')); r = json.load(gzip.open(f'{ROOT}/results/records/{name}.json.gz'))
    return d, r

def markers(name):
    d, r = load_order(name); mk = {}
    for pl in r['placements']:
        mk.setdefault(pl['marker_id'], []).append(pl['vertices'])
    lay = {m['marker_id']: sum(m['spreads']) for m in r['markers']}
    return d['W'], mk, lay

def greedy_relax(W, polys, step=STEP):
    profs = [chord_profile(p, step) for p in polys]
    profs.sort(key=lambda h: -h.sum())
    area = sum(h.sum() * step for h in profs)
    Lest = int(area / W / step * 1.2) + 2000
    load = np.zeros(Lest); end = 0; lo_start = 0
    for h in profs:
        n = len(h); pos = 0
        # leftmost position with load+h <= W
        while True:
            seg = load[pos:pos + n]
            bad = np.nonzero(seg + h[:len(seg)] > W + 1e-9)[0]
            if len(bad) == 0 and pos + n <= len(load): break
            pos = pos + (bad.max() + 1 if len(bad) else 1)
            if pos + n > len(load):
                load = np.concatenate([load, np.zeros(n + 1000)])
        load[pos:pos + n] += h; end = max(end, pos + n)
    return end * step, area

def cell_max_profile(verts, step, sub=1.0):
    """Upper envelope of the chord function on cells of width `step` anchored at the piece's min x
    (chord sampled every `sub` mm, then max over each cell)."""
    fine = chord_profile(verts, sub)
    k = int(round(step / sub)); n = -(-len(fine) // k)
    pad = np.zeros(n * k); pad[:len(fine)] = fine
    return pad.reshape(n, k).mean(1) if MEAN else pad.reshape(n, k).max(1)
MEAN = True  # search on cell means; the final certificate is verified on the 1 mm fine profiles

def flatten(W, polys, eps, step=4.0, margin=0.03, seed=0, max_sweeps=60, tlimit=200):
    """Search positions (multiples of `step`) so that sum of cell-max chords <= W(1-margin) on [0, L],
    L=(1+eps)*A/W.  Returns (found, overflow_mm2, L). A FEASIBLE point of the slice relaxation
    certifies L*_slice <= L  (hence bound >= A/(W L))."""
    import time
    rng = np.random.default_rng(seed); t0 = time.time()
    A = sum(Polygon(p).area for p in polys); L = (1 + eps) * A / W
    T = int(L // step); Wc = W * (1 - margin)
    profs = [cell_max_profile(p, step) for p in polys]
    profs = [h for h in profs if len(h) <= T]
    if len(profs) < len(polys): return False, np.inf, L
    load = np.zeros(T); pos = []
    order = np.argsort([-h.sum() for h in profs])
    for i in order:  # greedy init: least-overflow position
        h = profs[i]; load_ = load
        win = np.lib.stride_tricks.sliding_window_view(np.pad(load_, (0, 0)), len(h))
        cost = np.maximum(win + h - Wc, 0).sum(1) + 1e-6 * win.sum(1)
        p = int(np.argmin(cost)); load[p:p + len(h)] += h; pos.append((i, p))
    pos = dict(pos)
    fine = [chord_profile(p, 1.0) for p in polys if len(cell_max_profile(p, step)) <= T]
    def over(): return np.maximum(load - Wc, 0).sum() * step
    def verify():
        F = np.zeros(int(T * step) + 2000)
        for i, h in enumerate(fine):
            o = int(pos[i] * step); F[o:o + len(h)] += h
        return F.max() <= W
    best = over()
    for sweep in range(max_sweeps):
        if over() <= 0 and verify(): return True, 0.0, L
        if time.time() - t0 > tlimit: break
        idx = list(profs.__len__() and rng.permutation(len(profs)))
        for i in idx:
            h = profs[i]; p0 = pos[i]; load[p0:p0 + len(h)] -= h
            win = np.lib.stride_tricks.sliding_window_view(load, len(h))
            cost = np.maximum(win + h - Wc, 0).sum(1)
            m = cost.min(); cand = np.nonzero(cost <= m + 1e-9)[0]
            p = int(rng.choice(cand)); load[p:p + len(h)] += h; pos[i] = p
        best = over()
    return bool(over() <= 0 and verify()), best, L

if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'flat':
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(f'{ROOT}/data/*.json'))
        if len(sys.argv) > 2: names = sys.argv[2].split(',')
        for name in names:
            W, mk, lay = markers(name)
            mid = max(mk, key=lambda m: len(mk[m])); polys = mk[mid]
            A = sum(Polygon(p).area for p in polys); Lrec = max(max(v[0] for v in p) for p in polys)
            out = []
            for eps in (0.08, 0.05):
                ok, ov, L = flatten(W, polys, eps, step=4.0, max_sweeps=400, tlimit=40)
                out.append(f'eps={eps}: ok={ok} ov={ov/A*100:.3f}%')
                if not ok: break
            print(name, f'marker {mid} n={len(polys)} rec={100*A/W/Lrec:.1f}', ' | '.join(out), flush=True)
    if mode == 'slice':
        names = sorted(os.path.basename(f)[:-5] for f in glob.glob(f'{ROOT}/data/*.json'))
        for name in names:
            W, mk, lay = markers(name); res = []
            for mid, polys in sorted(mk.items()):
                A = sum(Polygon(p).area for p in polys)
                Lrec = max(max(v[0] for v in p) for p in polys)
                Lrel, Ach = greedy_relax(W, polys)
                res.append((mid, len(polys), A / W / Lrec, A / W / Lrel, Lrec, Lrel))
            print(name, ' '.join(f'm{m}:n={n} rec={100*e:.1f} slice>={100*b:.1f}' for m, n, e, b, _, _ in res), flush=True)

def pocket_share(name):
    """Diagnostic (not a bound): share of the waste of the biggest record marker that lies inside the
    convex hull of some piece, i.e. in that piece's concavities."""
    from shapely.ops import unary_union
    W, mk, lay = markers(name); mid = max(mk, key=lambda m: len(mk[m]))
    P = [Polygon(p).buffer(0) for p in mk[mid]]; L = max(max(v[0] for v in p) for p in mk[mid])
    from shapely.geometry import box
    cloth = box(0, 0, L, W); used = unary_union(P); waste = cloth.difference(used)
    hulls = unary_union([p.convex_hull for p in P])
    inside = waste.intersection(hulls).area
    pock = sum(p.convex_hull.area - p.area for p in P)
    return waste.area / cloth.area, inside / waste.area, pock / sum(p.area for p in P)

if __name__ == '__main__' and sys.argv[1] == 'pocket':
    for f in sorted(glob.glob(f'{ROOT}/data/*.json')):
        n = os.path.basename(f)[:-5]; w, s, k = pocket_share(n)
        print(f'{n}: waste {100*w:.1f}% of cloth, {100*s:.0f}% of it inside some piece hull; sum(hull-piece)/area = {100*k:.1f}%', flush=True)

def raster(poly, res, x0, y0, nx, ny):
    from shapely import contains_xy
    xs = x0 + (np.arange(nx) + .5) * res; ys = y0 + (np.arange(ny) + .5) * res
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    return contains_xy(poly, X, Y)

def unreachable_pockets(name, res=4.0, only=None):
    """Diagnostic for the 'clearance' idea. For piece P: pocket = hull(P) \\ P. A pocket cell is
    UNREACHABLE if no kit piece Q (0 or 180 deg, any size) can be placed rigidly, interior-disjoint from P,
    so that it covers the cell. Such a cell is waste in every layout (ignoring other pieces only makes
    reachability easier, so this is conservative). Raster resolution `res` mm (approximate, not rigorous)."""
    from scipy.signal import fftconvolve
    d = json.load(open(f'{ROOT}/data/{name}.json'))
    polys = {}
    for p in d['pieces']:
        polys[(p['size'], p['id'])] = (Polygon(p['vertices']).buffer(0), p['quantity'])
    Qs = []
    for k, (P, q) in polys.items():
        for rot in (0, 180):
            from shapely import affinity
            Q = affinity.rotate(P, rot, origin='centroid') if rot else P
            Qs.append(Q)
    # rasterise each Q at origin (own bbox)
    qm = []
    for Q in Qs:
        x0, y0, x1, y1 = Q.bounds; nx = int(np.ceil((x1 - x0) / res)); ny = int(np.ceil((y1 - y0) / res))
        qm.append((raster(Q, res, x0, y0, nx, ny).astype(float), x0, y0))
    qmax = max(max(m.shape) for m, _, _ in qm)
    tot_area = 0; tot_unreach = 0; tot_pocket = 0; rows = []
    for k, (P, qty) in polys.items():
        if only and k not in only: continue
        x0, y0, x1, y1 = P.bounds
        pad = qmax + 2
        nx = int(np.ceil((x1 - x0) / res)) + 2 * pad; ny = int(np.ceil((y1 - y0) / res)) + 2 * pad
        ox, oy = x0 - pad * res, y0 - pad * res
        Pm = raster(P, res, ox, oy, nx, ny).astype(float)
        Hm = raster(P.convex_hull, res, ox, oy, nx, ny)
        pocket = Hm & (Pm == 0)
        reach = np.zeros_like(pocket)
        # simpler explicit: correlation via fftconvolve with flipped kernel
        for m, _, _ in qm:
            h, w = m.shape
            corr = fftconvolve(Pm, m[::-1, ::-1], mode='valid')  # (nx-h+1, ny-w+1): overlap of q at offset t
            E = (corr < 0.5).astype(float)                       # Q+t disjoint from P (cell-wise)
            R = fftconvolve(E, m, mode='full') > 0.5            # union of placed Q
            reach[:R.shape[0], :R.shape[1]] |= R[:nx, :ny]
        unr = pocket & ~reach
        rows.append((k, qty, pocket.sum() * res * res, unr.sum() * res * res, P.area))
        tot_area += P.area * qty; tot_pocket += pocket.sum() * res * res * qty; tot_unreach += unr.sum() * res * res * qty
    return tot_area, tot_pocket, tot_unreach, rows

if __name__ == '__main__' and sys.argv[1] == 'unreach':
    for n in sys.argv[2].split(','):
        A, pk, un, rows = unreachable_pockets(n, res=float(sys.argv[3]) if len(sys.argv) > 3 else 4.0)
        print(f'{n}: pocket {100*pk/A:.2f}% of kit area, unreachable {100*un/A:.3f}% -> bound eff <= {100/(1+un/A):.2f}% (raster estimate, ignoring double-count)', flush=True)

def estimate():
    """STEP 1 (an ESTIMATE, not a bound): gain per doubling of search time from stored runs."""
    import collections, statistics as st
    W = '/private/tmp/claude-501/s/290663003661/scratchpad/modal/w'
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for f in glob.glob(W + '/*.jsonl'):
        for l in open(f):
            try: r = json.loads(l)
            except Exception: continue
            if isinstance(r, dict) and r.get('valid') and 'budget' in r and 'eff' in r and r.get('mode') == 'free' and not r.get('limits'):
                by[r['dataset']][r['budget']].append(100 * r['eff'])
    rec = {'dev3-105-pcs': 95.15, 'Z80252': 92.08, '44720': 91.71, '282626': 91.60, 'IN51': 91.47, '54304': 90.44,
           'PPJ-QJM-002-100CT': 89.58, '232161': 89.26, 'V3207-BLUE': 87.81, '228': 87.63, '9968': 86.28}
    import math
    print('order  n140 mean140  n600 mean600  rec  | g/doubling(140->600) | asymptote range (decay rho .5..0.8 from 600)')
    tot = [0, 0, 0]
    for ds, r0 in rec.items():
        a, b = by[ds].get(140.0, []), by[ds].get(600.0, [])
        if not a or not b: print(ds, 'no data'); continue
        m1, m2 = st.mean(a), st.mean(b); g = (m2 - m1) / math.log2(600 / 140)
        # records come from much longer runs: estimate doublings used = (rec - m2)/g
        lo = rec[ds]; hi = [m2 + g * rho / (1 - rho) for rho in (0.5, 0.8)]
        print(f'{ds:20s} {len(a):3d} {m1:6.2f} {len(b):3d} {m2:6.2f} {lo:6.2f} | g={g:5.2f} | best-of-600={max(b):.2f} | m600+g*rho/(1-rho): {hi[0]:.2f}..{hi[1]:.2f}')
if __name__ == '__main__' and sys.argv[1] == 'estimate': estimate()
