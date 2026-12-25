"""V4 interior-void feasibility (offline, single thread, no solver runs).

Modes:  python interior_void.py MODE [args]
  q12 SID... [--cons] [--res R]   Q1+Q2: interior holes of the bundle layouts: anatomy, fillability, causes
  q4  SID...                      Q4: pair / cluster pre-matching ceilings (instances only)
  q3                              Q3: density ceilings per set (needs q4 + upper_bounds + hetero_blocks csv)
  q5                              Q5: mechanism ceilings (needs q12, q4, q3)
Only aggregate numbers are written (no coordinates). Run: nice -n 19 .venv/bin/python (single thread).
"""
import os
for _k in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[_k] = '1'
import sys, json, math, csv, time, collections
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.signal import fftconvolve
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely import affinity

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hetero_blocks as hb

R = hb.R
BUN = hb.BUN
L, W = 6000.0, 1500.0
OUT = R + '/results/dataset_analysis'
SC = hb.SC
DEV = [s.split('_')[1] for s in json.load(open(OUT + '/dev50.json'))['sets']]


# ------------------------------------------------------------------ raster helpers
def raster_polys(polys, x0, y0, h, w, res=1.0):
    """boolean raster (h,w) of the polygons; pixel (i,j) covers x in [x0+j*res, ...)."""
    im = Image.new('1', (w, h), 0)
    d = ImageDraw.Draw(im)
    for g in polys:
        for p in hb.polys_of(g):
            d.polygon([((x - x0) / res - .5, (y - y0) / res - .5) for x, y in p.exterior.coords], fill=1)
            for hh in p.interiors:
                d.polygon([((x - x0) / res - .5, (y - y0) / res - .5) for x, y in hh.coords], fill=0)
    return np.array(im, bool)


def trim(m):
    ys, xs = np.where(m)
    return m[ys.min():ys.max() + 1, xs.min():xs.max() + 1], ys.min(), xs.min()


class PieceBank:
    """rotated, 0.5 mm-buffered raster masks of the instance's piece types (1 mm pixels)."""

    def __init__(self, orig, step=5.0, res=1.0):
        self.res = res
        self.orig = {t: Polygon(v) for t, v in orig.items()}
        self.step = step
        self.cache = {}
        self.rin = {}

    def angles(self):
        return np.arange(0.0, 360.0, self.step)

    def mask(self, t, ang):
        k = (t, round(ang, 3))
        if k in self.cache: return self.cache[k]
        p = affinity.rotate(self.orig[t], ang, origin=self.orig[t].centroid).buffer(0.5, 8)
        b = p.bounds
        w = int(math.ceil(b[2] - b[0])) + 2; h = int(math.ceil(b[3] - b[1])) + 2
        m = raster_polys([p], b[0] - 1, b[1] - 1, h, w, self.res)
        self.cache[k] = m
        return m

    def r_in(self, t):
        if t not in self.rin:
            m = self.mask(t, 0.0)
            self.rin[t] = float(ndimage.distance_transform_edt(np.pad(m, 1)).max())
        return self.rin[t]


def fits(notfree, bank, types, area_px, hole, thr_frac=0.5, angs=None, cons=False):
    """best placement (largest piece area, then largest overlap with hole) of any type/rotation inside free space
    of the crop 'notfree' (True = blocked) overlapping the hole mask by >= thr_frac * min(piece area, hole area).
    Returns (type, ang, (y,x) top-left, overlap_px, mask) or None."""
    free = ~notfree
    edt = ndimage.distance_transform_edt(free)
    hd = ndimage.binary_dilation(hole, iterations=8)
    rmax = edt[hd].max() if hd.any() else 0.0
    nf = notfree.astype(np.float32)
    ho = hole.astype(np.float32)
    ha = float(hole.sum())
    best = None
    for t in sorted(types, key=lambda t: -area_px[t]):
        if best is not None and area_px[t] < best[0]: break       # sorted by area: nothing larger can follow
        if bank.r_in(t) > rmax + 1.0: continue
        if area_px[t] > free.sum(): continue
        for ang in (angs if angs is not None else bank.angles()):
            m = bank.mask(t, ang)
            if m.shape[0] > nf.shape[0] or m.shape[1] > nf.shape[1]: continue
            mf = m.astype(np.float32)[::-1, ::-1]
            bad = fftconvolve(nf, mf, mode='valid')
            ok = bad < 0.5
            if not ok.any(): continue
            ov = fftconvolve(ho, mf, mode='valid')
            need = thr_frac * min(float(m.sum()), ha)
            ok &= ov >= need - 0.5
            if not ok.any(): continue
            cand = np.where(ok, ov, -1)
            idx = np.unravel_index(np.argmax(cand), cand.shape)
            s = (area_px[t], float(ov[idx]))
            if best is None or s > (best[0], best[3]):
                best = (area_px[t], t, ang, float(ov[idx]), idx, m)
    if best is None: return None
    return best[1], best[2], best[4], best[3], best[5]


def greedy_fill(notfree, hole, bank, types, area_px, max_n=8, cons=False, angs=None):
    """greedy packing of a hole with instance piece types. returns list of (type, area_px, void_px_covered)."""
    nf = notfree.copy(); ho = hole.copy(); out = []
    if cons: nf = ndimage.binary_dilation(nf, iterations=1)
    for _ in range(max_n):
        if ho.sum() < 20: break
        f = fits(nf, bank, types, area_px, ho, angs=angs)
        if f is None: break
        t, ang, (y, x), ov, m = f
        h, w = m.shape
        covered = int((ho[y:y + h, x:x + w] & m).sum())
        out.append((t, int(m.sum()), covered))
        nf[y:y + h, x:x + w] |= m
        ho[y:y + h, x:x + w] &= ~m
    return out


# ------------------------------------------------------------------ layout -> holes
def layout_holes(sid, res=1.0):
    inst, orig, q, area = hb.load_inst(sid)
    pl = json.load(open(f'{BUN}/set_{sid}.json'))['placements']
    P = hb.poses(pl, orig)
    nk = len({p['set_id'] for p in pl})
    units, cov_, lvl = hb.recover_auto(P, nk)
    kit = sum(area[t] * q[t] for t in q)
    polys = [Polygon(p['V']) for p in P]
    xmax = max(p.bounds[2] for p in polys)
    U = unary_union(polys)
    void = box(0, 0, xmax, W).difference(U.buffer(0.5))
    o1 = void.buffer(-5).buffer(5).intersection(void)
    nx, ny = int(math.ceil(xmax / res)), int(round(W / res))
    copies = []
    for ui, u in enumerate(units):
        for c in u['copies']:
            xs = np.concatenate([P[i]['V'][:, 0] for i in c['idx']])
            copies.append((xs.mean(), ui, c))
    copies.sort(key=lambda t: t[0])
    im = Image.new('I', (nx, ny), 0); d = ImageDraw.Draw(im)
    lab_tail = [False]
    for li, (_, ui, c) in enumerate(copies, 1):
        lab_tail.append(bool(units[ui].get('tail')))
        for i in c['idx']:
            d.polygon([(x / res - .5, y / res - .5) for x, y in P[i]['V']], fill=li)
    own = np.array(im, np.int32)
    lab_tail = np.array(lab_tail)
    X = np.arange(nx)[None, :] * np.ones((ny, 1), np.int32)
    lastL = np.maximum.accumulate(np.where(own > 0, X, -1), axis=1)
    firstR = np.minimum.accumulate(np.where(own > 0, X, nx + 10 ** 6)[:, ::-1], axis=1)[:, ::-1]
    rows = np.arange(ny)[:, None]
    Lown = np.where(lastL >= 0, own[rows, np.clip(lastL, 0, nx - 1)], 0)
    Rown = np.where(firstR < nx, own[rows, np.clip(firstR, 0, nx - 1)], 0)
    mw = hb.raster_geom(o1, nx, ny, res) & (own == 0)
    end = (Lown == 0) | (Rown == 0)
    interior = (~end) & (Lown == Rown) & ~lab_tail[np.maximum(Lown, 0)]
    a_exact = o1.area
    npx = mw.sum()
    scale = a_exact / (npx * res * res) if npx else 1.0     # rescale raster area to the exact area
    hole_mask = interior & mw
    # kits in non-tail copies
    per_kit = len(P) / nk
    kits_cop = sum(len(u['copies']) * u['m'] / per_kit for u in units if not u.get('tail'))
    return dict(sid=sid, inst=inst, orig=orig, q=q, area=area, kit=kit, P=P, polys=polys, U=U, xmax=xmax, nx=nx, ny=ny,
                own=own, hole=hole_mask, mw=mw, scale=scale, a_exact=a_exact, units=units, nk=nk, cov=cov_, lvl=lvl,
                kits_cop=kits_cop, Lown=Lown, Rown=Rown, end=end, res=res, o1=o1)


def hole_components(H, min_px=30):
    lab, n = ndimage.label(H['hole'])
    objs = ndimage.find_objects(lab)
    comps = []
    for i, sl in enumerate(objs, 1):
        a = int((lab[sl] == i).sum())
        if a < min_px: continue
        comps.append((i, sl, a))
    return lab, comps


def cause_tests(H, notfree_full, bank, comp_mask, sl, lab_id, lab, types, area_px, large_types, ids_map):
    """Q2 for one hole: bounding piece types, class LL/LS/SS, pocket test, single-piece move tests."""
    res = H['res']
    ny, nx = H['ny'], H['nx']
    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
    pad = 6
    ya, yb, xa, xb = max(0, y0 - pad), min(ny, y1 + pad), max(0, x0 - pad), min(nx, x1 + pad)
    hm = (lab[ya:yb, xa:xb] == lab_id)
    ring = ndimage.binary_dilation(hm, iterations=4) & ~hm
    ids = ids_map[ya:yb, xa:xb][ring]
    ids = ids[ids > 0]
    out = dict(n_nb=0)
    if len(ids) == 0: return out
    cnt = collections.Counter(ids.tolist())
    tot = sum(cnt.values())
    P = H['P']
    kset = [(i - 1, c / tot) for i, c in cnt.most_common() if c / tot >= 0.10]
    lg = sum(c for i, c in kset if P[i]['t'] in large_types) / max(1e-9, sum(c for i, c in kset))
    out.update(n_nb=len(kset), large_share=lg, cls=('LL' if lg >= 0.8 else ('SS' if lg <= 0.2 else 'LS')),
               nb_types=sorted({P[i]['t'] for i, _ in kset}), nb_idx=[i for i, _ in kset])
    # pocket test: share of hole area lying in the convex deficiency hull(piece) \ piece of one bounding piece
    ha = float(hm.sum()); best_pocket = 0.0
    for i, _ in kset:
        pg = H['polys'][i]
        hull = pg.convex_hull.difference(pg)
        pm = raster_polys([hull], xa * res, ya * res, yb - ya, xb - xa, res)
        best_pocket = max(best_pocket, float((pm & hm).sum()) / ha)
    out['pocket_frac'] = best_pocket
    return out


# ------------------------------------------------------------------ move test (Q2)
def move_test(H, hole_lab, lab_id, sl, bank, kset, deltas=(0, -2.5, 2.5, -5, 5, -7.5, 7.5, -10, 10), ncand=24):
    """For each bounding piece B (<=3 largest contact): rotate B by delta about its centroid, allow it any
    collision-free translation inside a window (others fixed), measure the medium-void core (EDT>=5 px) of the window.
    Returns dict(core0, core_best_slide, core_best_rot) for the best single-piece move."""
    res = H['res']; P = H['P']; polys = H['polys']
    y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
    red_slide = 0; red_rot = 0; core0 = None
    for bi in kset[:3]:
        bs = None; br = None
        Bp = polys[bi]
        bb = Bp.bounds
        marg = 80
        xa = int(max(0, min(x0 - 50, bb[0] / res - marg)))
        xb = int(min(H['nx'], max(x1 + 50, bb[2] / res + marg)))
        ya = int(max(0, min(y0 - 50, bb[1] / res - marg)))
        yb = int(min(H['ny'], max(y1 + 50, bb[3] / res + marg)))
        h, w = yb - ya, xb - xa
        win = box(xa * res, ya * res, xb * res, yb * res)
        others = [p.buffer(0.5, 8) for j, p in enumerate(polys) if j != bi and p.bounds[2] >= win.bounds[0] and p.bounds[0] <= win.bounds[2]
                  and p.bounds[3] >= win.bounds[1] and p.bounds[1] <= win.bounds[3]]
        nf_wo = raster_polys(others, xa * res, ya * res, h, w, res)
        # outside the sheet is blocked (window is inside the sheet by construction), beyond xmax is free
        # metric window: hole bbox +- 40 px
        wy0, wy1, wx0, wx1 = max(0, y0 - 40 - ya), min(h, y1 + 40 - ya), max(0, x0 - 40 - xa), min(w, x1 + 40 - xa)
        cen = Bp.centroid
        bm = raster_polys([Bp.buffer(0.5, 8)], xa * res, ya * res, h, w, res)
        sub0 = ~(nf_wo | bm)[wy0:wy1, wx0:wx1]
        c0 = int((ndimage.distance_transform_edt(np.pad(sub0, 1, constant_values=False)) >= 5).sum())
        for dlt in deltas:
            Bg = affinity.rotate(Bp, dlt, origin=cen).buffer(0.5, 8)
            bb2 = Bg.bounds
            mw_ = int(math.ceil(bb2[2] - bb2[0])) + 2; mh_ = int(math.ceil(bb2[3] - bb2[1])) + 2
            mk = raster_polys([Bg], bb2[0] - 1, bb2[1] - 1, mh_, mw_, res)
            if mk.shape[0] > h or mk.shape[1] > w: continue
            bad = fftconvolve(nf_wo.astype(np.float32), mk.astype(np.float32)[::-1, ::-1], mode='valid')
            ok = bad <= 12.0
            if not ok.any(): continue
            # original position (top-left of mask in window coords)
            oy = int(round(bb2[1] - 1 - ya * res)); ox = int(round(bb2[0] - 1 - xa * res))
            ys, xs = np.where(ok)
            if len(ys) > ncand:
                # prefer boundary points of the feasible set + the original position
                er = ndimage.binary_erosion(ok)
                by, bx = np.where(ok & ~er)
                if len(by) == 0: by, bx = ys, xs
                sel = np.linspace(0, len(by) - 1, ncand).astype(int)
                ys, xs = by[sel], bx[sel]
            cands = list(zip(ys, xs))
            if 0 <= oy < ok.shape[0] and 0 <= ox < ok.shape[1] and ok[oy, ox]: cands.append((oy, ox))
            for (cy, cx) in cands:
                nf = nf_wo.copy()
                nf[cy:cy + mh_, cx:cx + mw_] |= mk
                sub = ~nf[wy0:wy1, wx0:wx1]
                e = ndimage.distance_transform_edt(np.pad(sub, 1, constant_values=False))
                core = int((e >= 5).sum())
                if abs(dlt) < 1e-9:
                    if bs is None or core < bs: bs = core
                if br is None or core < br: br = core
        if bs is not None: red_slide = max(red_slide, c0 - bs)
        if br is not None: red_rot = max(red_rot, c0 - br)
        core0 = c0 if core0 is None else core0
    return dict(core0=core0, red_slide=red_slide, red_rot=red_rot)


# ------------------------------------------------------------------ main per-set
def analyse_set(sid, cons=False, res=1.0, do_move=True, dlist=(0, 5, 10, 20), verbose=True):
    t0 = time.time()
    H = layout_holes(sid, res)
    inst, orig, q, area = H['inst'], H['orig'], H['q'], H['area']
    bank = PieceBank(orig, step=5.0, res=res)
    types = sorted(orig)
    area_px = {t: int(bank.mask(t, 0.0).sum()) for t in types}
    kitA = H['kit']
    large_types = {t for t in types if q[t] * area[t] >= 0.08 * kitA}
    nx, ny = H['nx'], H['ny']
    # full blocked raster (pieces buffered by 0.5) and piece-id raster
    nf_full = hb.raster_geom(H['U'].buffer(0.5, 8), nx, ny, res)
    im = Image.new('I', (nx, ny), 0); dd = ImageDraw.Draw(im)
    for i, pg in enumerate(H['polys'], 1):
        dd.polygon([(x / res - .5, y / res - .5) for x, y in pg.exterior.coords], fill=i)
    ids_map = np.array(im, np.int32)
    lab, comps = hole_components(H)
    sc = H['scale'] * res * res / (L * W) * 100.0       # px -> pp of sheet
    tot_hole_px = sum(a for _, _, a in comps)
    tot_all = int(H['hole'].sum())
    kits = max(1.0, H['kits_cop'])
    # signature dedupe
    sigs = collections.OrderedDict()
    for cid, sl, a in comps:
        sig = (int(round(math.log(a) / 0.2)), (sl[0].stop - sl[0].start) // 10, (sl[1].stop - sl[1].start) // 10)
        sigs.setdefault(sig, []).append((cid, sl, a))
    holes = []
    PAD = 90
    ranked = sorted(sigs, key=lambda g: -sum(m[2] for m in sigs[g]))
    move_set = set(ranked[:6])
    for sig, members in sigs.items():
        cid, sl, a = members[0]
        cnt = len(members)
        y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
        ya, yb, xa, xb = max(0, y0 - PAD), min(ny, y1 + PAD), max(0, x0 - PAD), min(nx, x1 + PAD)
        hm = lab[ya:yb, xa:xb] == cid
        crop_nf = nf_full[ya:yb, xa:xb].copy()
        # pixels outside the sheet (above/below) are never in crop; crop edges at ya=0/yb=ny are the sheet border (ok)
        # crop edges inside the sheet: outside-of-crop is unknown -> treat as blocked (conservative)
        crop_nf = np.pad(crop_nf, 1, constant_values=True)[1:-1, 1:-1]
        edt_h = ndimage.distance_transform_edt(np.pad(hm, 1))
        rh = float(edt_h.max())
        row = dict(count=cnt, area_px=a, area_mm2=a * res * res * H['scale'], r_in=rh * res,
                   bw=(y1 - y0) * res, bl=(x1 - x0) * res)
        # perimeter-based mean width
        er = ndimage.binary_erosion(hm)
        perim = float((hm & ~er).sum())
        row['eqwidth'] = 2.0 * a / max(1.0, perim) * res
        frag = rh < 3.0
        row['frag'] = int(frag)
        dt = ndimage.distance_transform_edt(crop_nf) if not frag else None
        fills = {}
        prev_cov = 0.0; prev_d = 0
        for d in dlist:
            nfd = crop_nf if (d == 0 or frag) else (dt > d)
            g = [] if frag else greedy_fill(nfd, hm, bank, types, area_px, cons=cons and d == 0)
            fills[d] = g
            if d > 0 and sum(c for _, _, c in g) / a < prev_cov:
                g = fills[prev_d]; fills[d] = g
            prev_cov = sum(c for _, _, c in g) / a; prev_d = d
            row[f'cov_d{d}'] = sum(c for _, _, c in g) / a
            row[f'pieces_d{d}'] = len(g)
            row[f'parea_d{d}'] = sum(p for _, p, _ in g)
            row[f'types_d{d}'] = ','.join(str(t) for t, _, _ in g)
        # why too thin: relation hole width vs smallest piece inscribed diameter
        row['rin_min_piece'] = min(bank.r_in(t) for t in types) * res
        # Q2
        ct = cause_tests(H, nf_full, bank, hm, sl, cid, lab, types, area_px, large_types, ids_map)
        row.update({k: v for k, v in ct.items() if k not in ('nb_idx',)})
        row['nb_types'] = ','.join(map(str, ct.get('nb_types', [])))
        row['moved'] = 0
        if do_move and not frag and sig in move_set and ct.get('n_nb', 0) > 0:
            row['moved'] = 1
            row['hole_core'] = int((edt_h >= 5).sum())
            mt = move_test(H, lab, cid, sl, bank, ct['nb_idx'])
            row.update(mt)
        row['pocket_frac'] = ct.get('pocket_frac', float('nan'))
        row['fill_types_d0'] = row['types_d0']
        holes.append(row)
        if verbose:
            print(f"  hole a={row['area_mm2']:.0f}mm2 x{cnt} r={row['r_in']:.1f} cov0={row['cov_d0']:.2f} cov5={row['cov_d5']:.2f} cov10={row['cov_d10']:.2f} cov20={row['cov_d20']:.2f} cls={row.get('cls')} pocket={row['pocket_frac']:.2f} hc={row.get('hole_core')} red={row.get('red_slide')}/{row.get('red_rot')} t={time.time()-t0:.0f}s", flush=True)
    # per-set aggregates (pp of sheet)
    def wsum(fn):
        return sum(fn(r) * r['count'] for r in holes)
    out = dict(set=sid, n=H['nk'], xmax=H['xmax'], kit_area=kitA, util=H['nk'] * kitA / (L * W), mw_exact_pp=H['a_exact'] / (L * W) * 100,
               interior_pp=tot_all * sc, interior_comp_pp=tot_hole_px * sc, n_holes=sum(r['count'] for r in holes),
               n_sigs=len(holes), kits_cop=H['kits_cop'], holes_per_kit=sum(r['count'] for r in holes) / kits,
               recov_level=H['lvl'], recov_cov=H['cov'], cons=int(cons))
    for d in dlist:
        out[f'fill_d{d}_pp'] = wsum(lambda r: r[f'cov_d{d}'] * r['area_px']) * sc
        out[f'fillpiece_d{d}_pp'] = wsum(lambda r: r[f'parea_d{d}']) * sc
    out['thin_pp'] = out['interior_comp_pp'] - out[f'fill_d{dlist[-1]}_pp']
    # hole size distribution
    for lo, hi, nm in ((0, 5, 'r<5'), (5, 8, 'r5-8'), (8, 12, 'r8-12'), (12, 1e9, 'r>12')):
        out[f'area_{nm}_pp'] = wsum(lambda r: r['area_px'] if lo <= r['r_in'] < hi else 0) * sc
    out['hole_area_mean_mm2'] = (sum(r['area_mm2'] * r['count'] for r in holes) / max(1, out['n_holes']))
    out['r_in_mean'] = (sum(r['r_in'] * r['count'] for r in holes) / max(1, out['n_holes']))
    # Q2 shares
    for cl in ('LL', 'LS', 'SS'):
        out[f'cls_{cl}_pp'] = wsum(lambda r: r['area_px'] if r.get('cls') == cl else 0) * sc
    out['pocket_pp'] = wsum(lambda r: r['area_px'] if r.get('pocket_frac', 0) >= 0.6 else 0) * sc
    if do_move:
        def closed(r, key):
            hc = r.get('hole_core')
            if r.get(key) is None or not hc: return False
            return r[key] >= 0.5 * hc
        out['move_tested_pp'] = wsum(lambda r: r['area_px'] if r.get('moved') else 0) * sc
        out['move_slide_pp'] = wsum(lambda r: r['area_px'] if closed(r, 'red_slide') else 0) * sc
        out['move_rot_only_pp'] = wsum(lambda r: r['area_px'] if closed(r, 'red_rot') and not closed(r, 'red_slide') else 0) * sc
        out['move_none_pp'] = wsum(lambda r: r['area_px'] if r.get('moved') and not closed(r, 'red_rot') else 0) * sc
    # slots per type from d=0 and d=10 greedy fills (count over all copies)
    for d in (0, 10):
        S = collections.Counter()
        for r in holes:
            for t in [x for x in r[f'types_d{d}'].split(',') if x != '']:
                S[t] += r['count']
        out[f'slots_d{d}'] = json.dumps({str(k): int(v) for k, v in sorted(S.items())})
    out['q_types'] = json.dumps({str(k): int(v) for k, v in sorted(q.items())})
    out['areas_types'] = json.dumps({str(k): round(float(v), 1) for k, v in sorted(area.items())})
    out['secs'] = time.time() - t0
    return out, holes


def main_q12(args):
    cons = '--cons' in args
    args = [a for a in args if not a.startswith('--')]
    for sid in args:
        out, holes = analyse_set(sid, cons=cons)
        with open(SC + f'/iv_q12_{"cons_" if cons else ""}{sid}.json', 'w') as f:
            json.dump(dict(out=out, holes=holes), f, default=float)
        print(sid, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in out.items() if k.endswith('_pp') or k in ('n_holes', 'secs')}, flush=True)



# ------------------------------------------------------------------ Q4: pair / cluster pre-matching
from scipy.spatial import ConvexHull


def hull_pts(poly):
    c = np.array(poly.convex_hull.exterior.coords)[:-1]
    return c


def minrect_ratio(H2, area):
    """min-area enclosing rectangle of a convex polygon (rows = ccw vertices): returns (area_rect, w, h)."""
    e = np.roll(H2, -1, axis=0) - H2
    ln = np.hypot(e[:, 0], e[:, 1]); ln[ln == 0] = 1
    u = e / ln[:, None]; v = np.c_[-u[:, 1], u[:, 0]]
    pu = H2 @ u.T; pv = H2 @ v.T
    w = pu.max(0) - pu.min(0); h = pv.max(0) - pv.min(0)
    a = w * h
    k = int(np.argmin(a))
    return float(a[k]), float(w[k]), float(h[k])


def hull_of(pts):
    h = ConvexHull(pts)
    return pts[h.vertices], h.volume


def pair_search(A, B, rots, res=1.0, ncand=160, want_180=True):
    """best two-piece cluster of A (fixed) with B (rotated by r about its centroid), over r in rots and
    contact translations (raster no-fit map at 1 mm, outer boundary of the forbidden region, <= ncand samples).
    returns dict(hull_best, rect_best, hull_180, rect_180, rect_dims_at_best, ...) with ratios = (aA+aB)/hull or rect."""
    aA, aB = A.area, B.area
    bufA = A.buffer(0.5, 8)
    bA = bufA.bounds
    wA = int(math.ceil(bA[2] - bA[0])) + 2; hA = int(math.ceil(bA[3] - bA[1])) + 2
    oAx, oAy = bA[0] - 1, bA[1] - 1
    mA = raster_polys([bufA], oAx, oAy, hA, wA, res).astype(np.float32)
    ptsA = hull_pts(A)
    best = dict(hull=0.0, rect=0.0, rect_at_hull=0.0, hull_at_rect=0.0, rect_w=0.0, rect_h=0.0, r_hull=None, r_rect=None)
    r180 = dict(hull=0.0, rect=0.0)
    rng = np.random.default_rng(0)
    for r in rots:
        Br = affinity.rotate(B, r, origin=B.centroid)
        bufB = Br.buffer(0.5, 8)
        bB = bufB.bounds
        wB = int(math.ceil(bB[2] - bB[0])) + 2; hB = int(math.ceil(bB[3] - bB[1])) + 2
        oBx, oBy = bB[0] - 1, bB[1] - 1
        mB = raster_polys([bufB], oBx, oBy, hB, wB, res).astype(np.float32)
        ov = fftconvolve(mA, mB[::-1, ::-1], mode='full')       # shape (hA+hB-1, wA+wB-1); index (i,j): B top-left at A top-left + (i-(hB-1), j-(wB-1))
        forb = ov > 0.5
        forb = np.pad(forb, 2, constant_values=False)
        feas = ~forb
        lab, n = ndimage.label(feas)
        outer = lab == lab[0, 0]
        contact = outer & ndimage.binary_dilation(forb, iterations=1)
        ys, xs = np.where(contact)
        if len(ys) == 0: continue
        if len(ys) > ncand:
            # stratify by angle around the centre of the forbidden region
            cy, cx = ys.mean(), xs.mean()
            ang = np.arctan2(ys - cy, xs - cx)
            order = np.argsort(ang)
            sel = order[np.linspace(0, len(order) - 1, ncand).astype(int)]
            ys, xs = ys[sel], xs[sel]
        ty = (ys - 2) - (hB - 1); tx = (xs - 2) - (wB - 1)     # px offset of B mask top-left rel. A mask top-left
        dx = (oAx - oBx) + tx * res; dy = (oAy - oBy) + ty * res   # mm shift to apply to the rotated polygon Br
        ptsB = hull_pts(Br)
        hmax = 0.0; rmax = 0.0
        for k in range(len(dx)):
            pts = np.vstack([ptsA, ptsB + np.array([dx[k], dy[k]])])
            hp, ha = hull_of(pts)
            ar, w_, h_ = minrect_ratio(hp, ha)
            rh = (aA + aB) / ha; rr = (aA + aB) / ar
            if rh > best['hull']: best.update(hull=rh, rect_at_hull=rr, r_hull=r)
            if rr > best['rect']: best.update(rect=rr, hull_at_rect=rh, rect_w=w_, rect_h=h_, r_rect=r)
            hmax = max(hmax, rh); rmax = max(rmax, rr)
        if want_180 and abs(r - 180.0) < 1e-6:
            r180 = dict(hull=hmax, rect=rmax)
    best['hull180'] = r180['hull']; best['rect180'] = r180['rect']
    return best


def cmd_q4(sids, step=5.0):
    rows = []
    rots = np.arange(0.0, 360.0, step)
    for sid in sids:
        t0 = time.time()
        inst, orig, q, area = hb.load_inst(sid)
        poly = {t: Polygon(v) for t, v in orig.items()}
        kit = sum(area[t] * q[t] for t in q)
        large = sorted([t for t in q if q[t] * area[t] >= 0.08 * kit], key=lambda t: -q[t] * area[t])
        top3 = large[:3]
        rec = dict(set=sid, kit_area=kit, n_types=len(q), n_large=len(large), large_share=sum(q[t] * area[t] for t in large) / kit)
        single = {}
        for t in q:
            hp = hull_pts(poly[t]); hh = ConvexHull(hp).volume
            ar, w_, h_ = minrect_ratio(hp, hh)
            single[t] = dict(hull=area[t] / hh, rect=area[t] / ar)
        rec['single_hull_large_wavg'] = sum(single[t]['hull'] * q[t] * area[t] for t in large) / max(1e-9, sum(q[t] * area[t] for t in large))
        rec['single_rect_large_wavg'] = sum(single[t]['rect'] * q[t] * area[t] for t in large) / max(1e-9, sum(q[t] * area[t] for t in large))
        pairs = {}
        for t in large:
            if q[t] >= 2 or True:
                pairs[(t, t)] = pair_search(poly[t], poly[t], rots)
        for i in range(len(top3)):
            for j in range(i + 1, len(top3)):
                pairs[(top3[i], top3[j])] = pair_search(poly[top3[i]], poly[top3[j]], rots)
        # per-type best cluster of type t: AA or best AB containing t
        rec['pairs'] = {f'{a}|{b}': dict(**{k: (float(v) if v is not None else None) for k, v in r.items()}) for (a, b), r in pairs.items()}
        rec['single'] = {t: single[t] for t in q}
        rec['q'] = q; rec['area'] = area; rec['large'] = large
        rec['secs'] = time.time() - t0
        rows.append(rec)
        json.dump(rec, open(SC + f'/iv_q4_{sid}.json', 'w'), default=float)
        pr = {k: (round(v['hull'], 3), round(v['rect'], 3), round(v['rect180'], 3)) for k, v in rec['pairs'].items()}
        print(sid, 'nL', len(large), 'single hull/rect', round(rec['single_hull_large_wavg'], 3), round(rec['single_rect_large_wavg'], 3), pr, f"{rec['secs']:.0f}s", flush=True)
    return rows



# ------------------------------------------------------------------ validation (independent of the raster zone logic)
def cmd_validate(sids):
    """interior medium+wide void area three ways: (a) 1 mm raster zones, (b) 0.5 mm raster zones,
    (c) exact row scan with shapely (rows every 2 mm, owners from copy labels), plus hetero_blocks.csv (mw_int0)."""
    import pandas as pd
    from shapely.geometry import LineString
    from shapely.strtree import STRtree
    hc = pd.read_csv(OUT + '/hetero_blocks.csv', dtype={'set': str}).set_index('set')
    rows = []
    for sid in sids:
        r = dict(set=sid)
        H = layout_holes(sid, 1.0)
        r['raster1_pp'] = float(H['hole'].sum() * H['scale'] / (L * W) * 100)
        r['csv_pp'] = float(hc.loc[sid, 'mw_int0'] * 100)
        H5 = layout_holes(sid, 0.5)
        r['raster05_pp'] = float(H5['hole'].sum() * H5['scale'] * 0.25 / (L * W) * 100)
        del H5
        # row scan
        P = H['P']; polys = H['polys']; units = H['units']
        owner = {}; tail = {}
        li = 0
        cps = []
        for ui, u in enumerate(units):
            for c in u['copies']:
                xs = np.concatenate([P[i]['V'][:, 0] for i in c['idx']]); cps.append((xs.mean(), ui, c))
        cps.sort(key=lambda t: t[0])
        for li, (_, ui, c) in enumerate(cps, 1):
            for i in c['idx']: owner[i] = li; tail[li] = bool(units[ui].get('tail'))
        tree = STRtree(polys)
        o1 = H['o1']
        tot = 0.0; step = 2.0
        for y in np.arange(1.0, W, step):
            line = LineString([(0, y), (H['xmax'] + 1, y)])
            ivs = []
            for j in tree.query(line):
                g = polys[j].buffer(0.5, 8).intersection(line)
                for seg in (g.geoms if hasattr(g, 'geoms') else [g]):
                    if seg.is_empty or seg.length == 0: continue
                    xs_ = [c[0] for c in seg.coords]
                    ivs.append((min(xs_), max(xs_), owner[j]))
            if not ivs: continue
            ivs.sort()
            og = o1.intersection(line)
            osegs = []
            for seg in (og.geoms if hasattr(og, 'geoms') else [og]):
                if seg.is_empty or seg.length == 0: continue
                xs_ = [c[0] for c in seg.coords]; osegs.append((min(xs_), max(xs_)))
            cur_r, cur_o = ivs[0][1], ivs[0][2]
            for (l_, r_, o_) in ivs[1:]:
                if l_ > cur_r:
                    if o_ == cur_o and not tail[o_]:
                        ov = sum(max(0.0, min(b, l_) - max(a, cur_r)) for a, b in osegs)
                        tot += ov * step
                if r_ >= cur_r: cur_r, cur_o = r_, o_
        r['rowscan_pp'] = float(tot / (L * W) * 100)
        r['err_raster1_vs_rowscan'] = r['raster1_pp'] / r['rowscan_pp'] - 1 if r['rowscan_pp'] else float('nan')
        r['err_raster05_vs_rowscan'] = r['raster05_pp'] / r['rowscan_pp'] - 1 if r['rowscan_pp'] else float('nan')
        r['err_csv_vs_rowscan'] = r['csv_pp'] / r['rowscan_pp'] - 1 if r['rowscan_pp'] else float('nan')
        rows.append(r)
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()}, flush=True)
    with open(OUT + '/interior_void_validation.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0].keys())); w.writeheader(); w.writerows(rows)


def collate_q12(sids):
    outs = []; hrows = []
    for sid in sids:
        f = SC + f'/iv_q12_{sid}.json'
        if not os.path.exists(f): print('missing', sid); continue
        d = json.load(open(f)); outs.append(d['out'])
        for h in d['holes']:
            hr = {k: v for k, v in h.items() if k not in ('nb_types',) and not isinstance(v, (list, dict))}
            hr['set'] = sid
            hrows.append(hr)
    cols = []
    for o in outs:
        for k in o:
            if k not in cols: cols.append(k)
    with open(OUT + '/interior_void_q12.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(outs)
    hc = []
    for o in hrows:
        for k in o:
            if k not in hc: hc.append(k)
    with open(OUT + '/interior_void_holes.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, hc); w.writeheader(); w.writerows(hrows)
    print(len(outs), 'sets', len(hrows), 'hole signatures')



# ------------------------------------------------------------------ Q3 / Q5: combine
def load_q4(sid):
    f = SC + f'/iv_q4_{sid}.json'
    return json.load(open(f)) if os.path.exists(f) else None


def cluster_summary(d, thr=0.92):
    """per set: best cluster values of large types, coverage of kit area by near-rectangular clusters, strip estimate."""
    q = d['q']; area = d['area']; kit = d['kit_area']; large = d['large']
    pairs = d['pairs']
    # candidate clusters (rect ratio at best cluster rotation)
    cands = []
    for k, v in pairs.items():
        a, b = k.split('|')
        cands.append((v['rect'], a, b, v))
    cands.sort(key=lambda t: -t[0])
    rem = {t: q[t] for t in q}
    cov = 0.0; clusters = []
    for r, a, b, v in cands:
        if r < thr: break
        if a == b:
            m = rem[a] // 2
            if m <= 0: continue
            rem[a] -= 2 * m; cov += 2 * m * area[a]
            clusters.append((m, 2 * area[a], v['rect_w'], v['rect_h'], r))
        else:
            m = min(rem[a], rem[b])
            if m <= 0: continue
            rem[a] -= m; rem[b] -= m; cov += m * (area[a] + area[b])
            clusters.append((m, area[a] + area[b], v['rect_w'], v['rect_h'], r))
    return cov / kit, clusters


def strip_estimate(d, rho_rest, thr=0.92, colfill=True):
    """length per kit (mm) of a cluster-first strip: clusters as rectangles in 1500-high columns + rest at rho_rest."""
    kit = d['kit_area']
    cov, clusters = cluster_summary(d, thr)
    Lcl = 0.0
    for m, a, w_, h_, r in clusters:
        w1, h1 = w_ + 1.0, h_ + 1.0
        best = None
        for s_, o_ in ((h1, w1), (w1, h1)):         # s_ along y (column), o_ = column width
            if s_ > W: continue
            nper = math.floor(W / s_)
            fill = (nper * s_ / W) if colfill else 1.0
            cost = m * (w1 * h1) / (W * fill)       # mm of strip for m clusters of this kind per kit
            if best is None or cost < best: best = cost
        if best is None: best = m * (w1 * h1) / W * 10
        Lcl += best
    rest = kit * (1 - cov)
    Lrest = rest / (W * rho_rest)
    return cov, Lcl, Lrest


def cmd_q3q4(sids):
    import pandas as pd
    hc = pd.read_csv(OUT + '/hetero_blocks.csv', dtype={'set': str}).set_index('set')
    ub = pd.read_csv(OUT + '/upper_bounds.csv').set_index('set')
    lc = pd.read_csv(OUT + '/large_density_constructive.csv')
    rows = []
    # ---- calibration of lattice density on the 18 solved large types (5 sets) vs pair / single measures
    cal = []
    for inst in (596, 227, 232, 441, 295):
        d = load_q4('%06d' % inst)
        if d is None: continue
        for _, r in lc[(lc.row == 'type') & (lc.inst == inst)].iterrows():
            t = 'piece%d' % int(r['type'])
            if t not in d['single']: continue
            aa = d['pairs'].get(f'{t}|{t}')
            if aa is None: continue
            cal.append(dict(inst=inst, t=t, strip=r['strip_best'], hullfill=r['hullfill'], single_hull=d['single'][t]['hull'], single_rect=d['single'][t]['rect'],
                            aa_hull=aa['hull'], aa_rect=aa['rect'], aa180_hull=aa['hull180'], aa180_rect=aa['rect180']))
    cal = pd.DataFrame(cal)
    return cal
if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'q12': main_q12(sys.argv[2:])
    elif mode == 'q4': cmd_q4(sys.argv[2:])
    elif mode == 'validate': cmd_validate(sys.argv[2:])
    elif mode == 'collate': collate_q12(DEV)
    elif mode == 'cal': print(cmd_q3q4(DEV).to_string())
