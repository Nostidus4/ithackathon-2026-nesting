"""V3-R6b parallelism-defect diagnostic (offline, 1 thread, no solver).

For 50 dev layouts (int100_t300 bundle) measure how much sub-20 mm channel void lies in thin wedges
between nearly-parallel straight edges of neighbouring pieces. Prints aggregate statistics only;
never writes piece coordinates. Run: .venv/bin/python experiments/analysis/parallelism_defect.py
"""
import json, math, sys
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

R = '/Users/mac/Documents/ITHackathon'
B = R + '/results/bench/int100_t300/bundle'
H = 1500.0
OPEN_R = 10.0          # D20: narrow channel = void not covered by openings of radius 10 (width < 20 mm)
MIN_LEN = 50.0         # straight run length
MIN_OVL = 30.0         # projection overlap
NEAR = 20.0            # neighbour / separation threshold
MAX_ANG = 30.0         # facing pairs considered up to this angle
BINS = [0, 0.1, 0.3, 1, 2, 4, 8, 30.01]
BNAMES = ['<0.1', '0.1-0.3', '0.3-1', '1-2', '2-4', '4-8', '>8']


def load_sets():
    rows = [l.rstrip('\n').split('\t') for l in open(B + '/progress.tsv')][1:51]
    return [(r[0], float(r[3])) for r in rows]


def straight_runs(ring):
    """Greedy merge of near-collinear consecutive edges (all intermediate vertices within 0.3 mm of chord).
    Returns list of (p0, p1) chords with length >= MIN_LEN. Ring is CCW, no repeated endpoint."""
    P = np.asarray(ring, float)
    n = len(P)
    d = P[(np.arange(n) + 1) % n] - P
    ang = np.arctan2(d[:, 1], d[:, 0])
    turn = np.abs((ang - np.roll(ang, 1) + math.pi) % (2 * math.pi) - math.pi)
    P = np.roll(P, -int(np.argmax(turn)), axis=0)
    P = np.vstack([P, P[:1]])
    runs = []
    i = 0
    n = len(P) - 1
    while i < n:
        j = i + 1
        while j < n:
            a, b = P[i], P[j + 1]
            ch = b - a
            L = np.hypot(*ch)
            if L < 1e-9:
                break
            mid = P[i + 1:j + 1]
            dev = np.abs(ch[0] * (mid[:, 1] - a[1]) - ch[1] * (mid[:, 0] - a[0])) / L
            if dev.max() > 0.3:
                break
            j += 1
        L = np.hypot(*(P[j] - P[i]))
        if L >= MIN_LEN:
            runs.append((P[i].copy(), P[j].copy()))
        i = j
    return runs


def facing(e, f):
    """e,f = (p0,p1) CCW-edge chords of different pieces. Returns record dict or None."""
    p0, p1 = e
    d = p1 - p0
    L = np.hypot(*d)
    u = d / L
    nrm = np.array([u[1], -u[0]])  # outward for CCW
    q = np.array([f[0], f[1]]) - p0
    s = q @ u
    t = q @ nrm
    df = f[1] - f[0]
    Lf = np.hypot(*df)
    uf = df / Lf
    nf = np.array([uf[1], -uf[0]])
    if nf @ nrm > -math.cos(math.radians(MAX_ANG)):
        return None
    if abs(s[1] - s[0]) < 1e-6:
        return None
    lo, hi = max(0.0, min(s)), min(L, max(s))
    if hi - lo < MIN_OVL:
        return None
    tt = lambda x: t[0] + (t[1] - t[0]) * (x - s[0]) / (s[1] - s[0])
    ga, gb = tt(lo), tt(hi)
    if min(ga, gb) < -0.05:
        return None
    gmin, gmax = min(ga, gb), max(ga, gb)
    if gmin >= NEAR:
        return None
    ang = math.degrees(math.acos(max(-1.0, min(1.0, -(nf @ nrm)))))
    return dict(u=u, n=nrm, p0=p0, lo=lo, hi=hi, ga=ga, gb=gb, ang=ang, ovl=hi - lo,
                gmin=gmin, gmax=gmax, Le=L, Lf=Lf)


def quads(r):
    w = lambda s_, t_: r['p0'] + r['u'] * s_ + r['n'] * t_
    ga, gb = max(r['ga'], 1.0), max(r['gb'], 1.0)
    full = Polygon([w(r['lo'], 0), w(r['hi'], 0), w(r['hi'], max(r['gb'], 0)), w(r['lo'], max(r['ga'], 0))])
    exc = Polygon([w(r['lo'], 1), w(r['hi'], 1), w(r['hi'], gb), w(r['lo'], ga)])
    return full, exc


def analyse(s):
    pl = json.load(open(f'{B}/{s}.json'))['placements']
    polys = []
    for p in pl:
        pg = Polygon(p['vertices'])
        if not pg.exterior.is_ccw:
            pg = Polygon(list(pg.exterior.coords)[::-1])
        polys.append(pg)
    X = max(p.bounds[2] for p in polys)
    rect = box(0, 0, X, H)
    A = rect.area
    U = unary_union(polys)
    V = rect.difference(U)
    opening = V.buffer(-OPEN_R, quad_segs=8).buffer(OPEN_R, quad_segs=8)
    N = V.difference(opening)
    out = dict(set=s, A=A, void_pp=V.area / A * 100, narrow_pp=N.area / A * 100,
               gap_pp=sum(p.length for p in polys) * 0.5 / A * 100)
    runs = [straight_runs(list(p.exterior.coords)[:-1]) for p in polys]
    tree = STRtree(polys)
    recs = []
    for i, pi in enumerate(polys):
        for j in tree.query(pi.buffer(NEAR)):
            if j <= i or pi.distance(polys[j]) >= NEAR:
                continue
            for e in runs[i]:
                for f in runs[j]:
                    r = facing(e, f)
                    if r is None:
                        continue
                    r['Lmin'] = min(r['Le'], r['Lf'])
                    recs.append(r)
    recs.sort(key=lambda r: -r['ovl'])
    acc = Polygon()
    kept = []
    n_occ = n_dup = 0
    for r in recs:
        full, exc = quads(r)
        if full.area < 1e-6:
            continue
        if full.intersection(V).area / full.area < 0.9:
            n_occ += 1
            continue
        if not acc.is_empty and full.intersection(acc).area > 0.3 * full.area:
            n_dup += 1
            continue
        r['exc_an'] = max(0.0, (max(r['ga'] - 1, 0) + max(r['gb'] - 1, 0)) / 2 * r['ovl'])
        r['full_an'] = (max(r['ga'], 0) + max(r['gb'], 0)) / 2 * r['ovl']
        r['ang_an'] = abs(r['ga'] - r['gb']) / 2 * r['ovl']          # area above the min gap (angular part)
        r['trans_an'] = max(r['exc_an'] - r['ang_an'], 0.0)          # (gmin-1)*len part
        reg = exc.intersection(N)
        if not acc.is_empty:
            reg = reg.difference(acc)
        r['exc_N'] = reg.area
        r['full_V'] = full.intersection(V).area
        acc = acc.union(full)
        kept.append(r)
    out['n_rec_raw'] = len(recs); out['n_occluded'] = n_occ; out['n_dup'] = n_dup; out['n_kept'] = len(kept)
    # classes (disjoint areas inside N)
    def cls(r):
        if r['ang'] < 0.3:
            return 'A_par_loose' if r['gmin'] > 2 else 'T_par_tight'
        return 'R_0.3-4' if r['ang'] < 4 else 'L_gt4'
    pp = lambda a: a / A * 100
    for c in ['A_par_loose', 'T_par_tight', 'R_0.3-4', 'L_gt4']:
        out[c + '_pp'] = pp(sum(r['exc_N'] for r in kept if cls(r) == c))
    for L, tag in [(50, ''), (100, '_ge100')]:
        ks = [r for r in kept if r['Lmin'] >= L and 0.3 <= r['ang'] < 4]
        out['Rtot_an_pp' + tag] = pp(sum(r['exc_an'] for r in ks))
        out['Rang_an_pp' + tag] = pp(sum(r['ang_an'] for r in ks))
        out['Rtrans_an_pp' + tag] = pp(sum(r['trans_an'] for r in ks))
    out['R_N_ge100_pp'] = pp(sum(r['exc_N'] for r in kept if r['Lmin'] >= 100 and 0.3 <= r['ang'] < 4))
    # complement
    NQ = N.intersection(acc)
    rem = N.difference(acc)
    strip = rect.difference(rect.buffer(-NEAR))
    out['accepted_union_in_N_pp'] = pp(NQ.area)
    out['band_of_accepted_pp'] = pp(NQ.area) - sum(out[c + '_pp'] for c in ['A_par_loose', 'T_par_tight', 'R_0.3-4', 'L_gt4'])
    out['border_pp'] = pp(rem.intersection(strip).area)
    out['other_pp'] = pp(rem.difference(strip).area)
    # sanity: analytic quad area (incl. band) vs raster void in same quads
    out['san_an'] = sum(r['full_an'] for r in kept) / A * 100
    out['san_ras'] = sum(r['full_V'] for r in kept) / A * 100
    # histogram records (kept): overlap length, analytic wedge excess
    hist = {}
    for L in (50, 100):
        h = {b: [0, 0.0, 0.0, 0.0, 0.0] for b in BNAMES}
        for r in kept:
            if r['Lmin'] < L:
                continue
            k = int(np.searchsorted(BINS, r['ang'], side='right') - 1)
            k = min(max(k, 0), 6)
            v = h[BNAMES[k]]
            v[0] += 1; v[1] += r['ovl']; v[2] += r['exc_an']; v[3] += r['exc_N']; v[4] += r['exc_an'] / A * 100
        hist[L] = h
    out['hist'] = hist
    return out


def agg(rs, label):
    m = lambda k: float(np.mean([r[k] for r in rs]))
    o = {'label': label, 'n': len(rs)}
    for k in ['void_pp', 'narrow_pp', 'gap_pp', 'A_par_loose_pp', 'T_par_tight_pp', 'R_0.3-4_pp', 'L_gt4_pp',
              'Rtot_an_pp', 'Rang_an_pp', 'Rtrans_an_pp', 'Rtot_an_pp_ge100', 'Rang_an_pp_ge100', 'R_N_ge100_pp',
              'band_of_accepted_pp', 'border_pp', 'other_pp', 'accepted_union_in_N_pp', 'san_an', 'san_ras',
              'n_kept', 'n_occluded', 'n_dup']:
        o[k] = m(k)
    o['R_frac_of_narrow'] = o['R_0.3-4_pp'] / o['narrow_pp']
    o['Rtot_an_frac'] = o['Rtot_an_pp'] / o['narrow_pp']
    o['Rang_an_frac'] = o['Rang_an_pp'] / o['narrow_pp']
    for L in (50, 100):
        h = {}
        for b in BNAMES:
            h[b] = [float(np.mean([r['hist'][L][b][i] for r in rs])) for i in range(5)]
        tot_o = sum(v[1] for v in h.values()) or 1
        tot_a = sum(v[2] for v in h.values()) or 1
        o[f'hist{L}'] = {b: dict(n=round(v[0], 2), ovl_mm=round(v[1], 1), ovl_share=round(v[1] / tot_o, 3),
                                 wedge_mm2=round(v[2]), wedge_share=round(v[2] / tot_a, 3),
                                 wedge_pp=round(v[4], 3)) for b, v in h.items()}
    return o


if __name__ == '__main__':
    sets = load_sets()
    res = []
    for s, u in sets:
        r = analyse(s)
        r['util'] = u
        res.append(r)
        print(s, round(r['narrow_pp'], 2), r['n_kept'], file=sys.stderr, flush=True)
    order = sorted(res, key=lambda r: r['util'])
    out = {'all50': agg(res, 'all50'), 'bottom10': agg(order[:10], 'bottom10'), 'top10': agg(order[-10:], 'top10')}
    # per-set sanity for 3 layouts (aggregate numbers only)
    out['sanity_3'] = [{k: round(r[k], 3) for k in ['narrow_pp', 'san_an', 'san_ras', 'accepted_union_in_N_pp', 'void_pp']} | {'set': r['set']}
                       for r in order[:1] + order[25:26] + order[-1:]]
    print(json.dumps(out, indent=1))
