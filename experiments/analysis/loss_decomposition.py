"""Exact loss decomposition of the sheet area for our nesting layouts.

Sheet L x W = 6000 x 1500.  For each layout in results/bench/int100_t300/bundle
the sheet area is split into disjoint parts that sum to exactly 1:
  pieces | integer tail | gap band | void(LL/LS/border x narrow/medium/wide)
Method (see research/exp_V3_L1_loss_decomposition.md):
  * exact areas by shapely (pieces, tail, 0.5 mm gap band, void beyond the band,
    width classes via morphological opening of the void polygon);
  * neighbour kind (LL / LS / border) by a 2 mm raster + Euclidean distance
    transforms; raster fractions are rescaled to the exact class areas.
Single thread; run with nice -n 19.  Writes only aggregate numbers.
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json, sys, csv, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.stats import spearmanr
from shapely.geometry import Polygon, MultiPolygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

R = '/Users/mac/Documents/ITHackathon'
BUN = R + '/results/bench/int100_t300/bundle'
L, W = 6000.0, 1500.0
SHEET = L * W
RES = 2.0            # raster mm / pixel
HALF = 0.5           # half of the 1 mm gap rule
NARROW_D, WIDE_D = 10.0, 40.0   # inscribed-disc diameters beyond gap band
LARGE_SHARE = 0.08
WEAK10 = ['227', '441', '596', '621', '232', '438', '021', '422', '513', '847']


def polys_of(g):
    if g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    return [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon)]


def raster_geom(g, nx, ny):
    """Rasterise a (multi)polygon (holes respected) into bool[ny,nx]; pixel (i,j) covers [j*RES,(j+1)*RES)."""
    out = np.zeros((ny, nx), bool)
    for p in polys_of(g):
        im = Image.new('1', (nx, ny), 0); d = ImageDraw.Draw(im)
        d.polygon([(x / RES - .5, y / RES - .5) for x, y in p.exterior.coords], fill=1)
        for h in p.interiors:
            d.polygon([(x / RES - .5, y / RES - .5) for x, y in h.coords], fill=0)
        out |= np.array(im, bool)
    return out


def analyse(sid, n_prog, util_prog):
    inst = json.load(open(f'{R}/data/official_repo/train/set_{sid}.json'))
    pl = json.load(open(f'{BUN}/set_{sid}.json'))['placements']
    polys = [Polygon(p['vertices']) for p in pl]
    types = [p['piece_id'] for p in pl]
    n = len({p['set_id'] for p in pl})
    tarea, thull = {}, {}
    kit = 0.0
    for pc in inst['pieces']:
        P = Polygon(pc['vertices']); tarea[pc['id']] = P.area; thull[pc['id']] = P.convex_hull.area
        kit += P.area * pc['quantity']
    large = {pc['id'] for pc in inst['pieces'] if tarea[pc['id']] * pc['quantity'] / kit >= LARGE_SHARE}
    lshare = sum(tarea[t] * next(q['quantity'] for q in inst['pieces'] if q['id'] == t) for t in large) / kit
    lfill = (sum(tarea[t] for t in large) / sum(thull[t] for t in large)) if large else float('nan')
    # area-weighted by quantity*area
    if large:
        qa = {t: tarea[t] * next(q['quantity'] for q in inst['pieces'] if q['id'] == t) for t in large}
        lfill = sum(qa[t] * tarea[t] / thull[t] for t in large) / sum(qa.values())
    U = unary_union(polys)
    xmax = max(p.bounds[2] for p in polys)
    Rr = box(0, 0, xmax, W)
    A_pieces = sum(p.area for p in polys)
    util = A_pieces / SHEET
    tail = (L - xmax) * W / SHEET
    Uc = U.buffer(HALF)
    band = Rr.intersection(Uc).difference(U)
    A_band = band.area
    void = Rr.difference(Uc)
    A_void = void.area
    resid = 1 - (A_pieces + (L - xmax) * W + A_band + A_void) / SHEET
    perim = sum(p.length for p in polys)
    band_closed = (perim * HALF + len(polys) * math.pi * HALF * HALF) / SHEET
    # width classes (exact, by opening); diameters measured within the void beyond the band
    r1, r2 = NARROW_D / 2, WIDE_D / 2
    o1 = void.buffer(-r1).buffer(r1).intersection(void)
    o2 = void.buffer(-r2).buffer(r2).intersection(void)
    wide = o2; med = o1.difference(o2); nar = void.difference(o1)
    cls_geom = {'narrow': nar, 'medium': med, 'wide': wide}
    cls_area = {k: g.area for k, g in cls_geom.items()}
    # --- raster for neighbour kind
    nx, ny = int(math.ceil(xmax / RES)), int(round(W / RES))
    lab = np.zeros((ny, nx), np.int32)
    import shapely
    for i, p in enumerate(polys):
        x0, y0, x1, y1 = p.bounds
        j0, j1 = max(int(x0 // RES), 0), min(int(x1 // RES) + 1, nx)
        i0, i1 = max(int(y0 // RES), 0), min(int(y1 // RES) + 1, ny)
        gx, gy = np.meshgrid((np.arange(j0, j1) + .5) * RES, (np.arange(i0, i1) + .5) * RES)
        m = shapely.contains_xy(p, gx, gy)
        sub = lab[i0:i1, j0:j1]; sub[m & (sub == 0)] = i + 1   # pixel centre inside piece
    area_ras = (lab > 0).sum() * RES * RES / SHEET
    isL = np.array([False] + [t in large for t in types])
    # proximity colouring so that a piece's neighbours get other colours
    tree = STRtree(polys); col = np.full(len(polys), -1)
    for i, p in enumerate(polys):
        used = {col[j] for j in tree.query(p.buffer(80)) if j != i and col[j] >= 0}
        c = 0
        while c in used: c += 1
        col[i] = c
    K = col.max() + 1
    colx = np.concatenate([[-1], col])
    d1, idx = ndimage.distance_transform_edt(lab == 0, sampling=RES, return_indices=True)
    A = lab[idx[0], idx[1]]
    d2 = np.full(lab.shape, 1e9); B = np.zeros(lab.shape, np.int32)
    cA = colx[A]
    for k in range(K):
        m = (lab > 0) & (colx[lab] != k)
        if not m.any(): continue
        dk, ik = ndimage.distance_transform_edt(~m, sampling=RES, return_indices=True)
        sel = cA == k
        d2[sel] = dk[sel]; B[sel] = lab[ik[0], ik[1]][sel]
    yy = (np.arange(ny) + .5) * RES; xx = (np.arange(nx) + .5) * RES
    dB = np.minimum(np.minimum(yy[:, None], W - yy[:, None]), xx[None, :]) * np.ones((ny, nx))
    # kind: two nearest of {A, B, border}
    border = (dB <= d1) & (dB <= d2) | ((dB <= np.maximum(d1, d2)))  # border within the two nearest
    both_large = isL[A] & isL[B]
    kind = np.where(border, 2, np.where(both_large, 0, 1))  # 0 LL, 1 LS, 2 border
    out = {}
    for ck, g in cls_geom.items():
        m = raster_geom(g, nx, ny)
        tot = m.sum()
        for ki, kn in enumerate(['LL', 'LS', 'border']):
            fr = ((kind == ki) & m).sum() / tot if tot else 0.0
            out[f'void_{kn}_{ck}'] = cls_area[ck] * fr / SHEET
    return dict(
        set=sid, n=n, n_prog=n_prog, util_prog=util_prog, xmax=xmax, kit_area=kit, util=util,
        n_large=len(large), large_share=lshare, large_hull_fill=lfill,
        mean_kit_len=xmax / n, tail=tail, tail_kits=(L - xmax) / (xmax / n),
        gap_band=A_band / SHEET, gap_closed=band_closed,
        void_total=A_void / SHEET, residual=resid, raster_area_err=area_ras - util,
        **out, mm_per_pp=L * 0.01)


def main():
    prog = {}
    for ln in open(BUN + '/progress.tsv').read().split('\n')[1:]:
        f = ln.split('\t')
        if len(f) > 3: prog[f[0]] = (int(f[1]), float(f[3]))
    only = sys.argv[1:]
    rows = []
    for s in sorted(prog):
        sid = s.split('_')[1]
        if only and sid[-3:] not in only: continue
        n_p, u_p = prog[s]
        r = analyse(sid, n_p, u_p); rows.append(r)
        print(sid, 'util %.4f prog %.4f ras_err %.1e resid %.1e n %d/%d tail %.3f gap %.3f' % (
            r['util'], u_p, r['raster_area_err'], r['residual'], r['n'], n_p, r['tail'], r['gap_band']), flush=True)
    if only: return
    cols = list(rows[0].keys())
    with open(R + '/results/dataset_analysis/loss_decomposition.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    summarise(rows)


COMP = ['util', 'tail', 'gap_band'] + [f'void_{k}_{c}' for k in ('LL', 'LS', 'border') for c in ('narrow', 'medium', 'wide')]


def summarise(rows):
    dev = set(json.load(open(R + '/results/dataset_analysis/dev50.json'))['sets'])
    byu = sorted(rows, key=lambda r: r['util'])
    groups = {'dev50': [r for r in rows if 'set_' + r['set'] in dev],
              'weak10': [r for r in rows if r['set'][-3:] in WEAK10],
              'strong5': byu[-5:], 'all': rows}
    print('strong5', [r['set'] for r in byu[-5:]])
    M = {}
    for g, rs in groups.items():
        M[g] = {c: float(np.mean([r[c] for r in rs])) for c in COMP}
        M[g]['n_sets'] = len(rs)
        print(g, len(rs), ' '.join('%s=%.4f' % (c, M[g][c]) for c in COMP), 'sum=%.6f' % sum(M[g][c] for c in COMP))
    print('weak-strong', ' '.join('%s=%+.4f' % (c, M['weak10'][c] - M['strong5'][c]) for c in COMP))
    # correlations on all 62 and dev50
    for g in ('all', 'dev50'):
        rs = groups[g]; u = [r['util'] for r in rs]
        for c in COMP[1:] + ['large_hull_fill', 'large_share', 'n_large', 'tail_kits', 'mean_kit_len']:
            print('spearman', g, c, '%.3f' % spearmanr(u, [r[c] for r in rs])[0])
    # counterfactual on dev50
    rs = groups['dev50']; N = len(rs)
    base = np.mean([r['util'] for r in rs])
    def agg(f): return float(np.mean([f(r) for r in rs]))
    wide_ll = lambda r: r['void_LL_wide']
    nar = lambda r: sum(r[f'void_{k}_narrow'] for k in ('LL', 'LS', 'border'))
    bor = lambda r: sum(r[f'void_border_{c}'] for c in ('narrow', 'medium', 'wide'))
    print('CF base', base)
    print('CF i  tail=0 (util/(1-tail))', agg(lambda r: r['util'] / (1 - r['tail'])), ' 1:1', agg(lambda r: r['util'] + r['tail']))
    print('CF ii wide LL halved 1:1', agg(lambda r: r['util'] + .5 * wide_ll(r)))
    print('CF iii narrow halved 1:1', agg(lambda r: r['util'] + .5 * nar(r)))
    print('CF iv border halved 1:1', agg(lambda r: r['util'] + .5 * bor(r)))
    print('CF all four', agg(lambda r: r['util'] / (1 - r['tail']) + .5 * (wide_ll(r) + nar(r) + bor(r))))
    json.dump({'means': M}, open('/private/tmp/claude-501/s/553273331523/scratchpad/L1_means.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
