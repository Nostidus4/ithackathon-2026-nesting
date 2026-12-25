"""V4 feasibility study: heterogeneous / interlocking blocks (offline, single thread, no solver runs).

Modes (python hetero_blocks.py MODE ...):
  recover SID...   : block-copy recovery report on the given bundle sets (validation)
  q1               : Q1/Q2 zone split of medium+wide void on all bundle layouts -> csv
  lib              : build block library (all kas layouts of the same sets) + pair seam gains (Q3)
  q4               : log parsing for the upper bound (Q4)
Only aggregate numbers are written (no coordinates).
"""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json, sys, csv, math, re, glob, itertools, collections, pickle
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

R = '/Users/mac/Documents/ITHackathon'
BUN = R + '/results/bench/int100_t300/bundle'
L, W = 6000.0, 1500.0
SC = '/private/tmp/claude-501/s/553273331523/scratchpad'


# ---------------------------------------------------------------- loading / poses
def load_inst(sid):
    inst = json.load(open(f'{R}/data/official_repo/train/set_{sid}.json'))
    orig = {p['id']: np.array(p['vertices'], float) for p in inst['pieces']}
    q = {p['id']: p['quantity'] for p in inst['pieces']}
    area = {k: Polygon(v).area for k, v in orig.items()}
    return inst, orig, q, area


def poses(placements, orig):
    out = []
    for p in placements:
        V = np.array(p['vertices'], float); O = orig[p['piece_id']]
        if len(V) != len(O):
            return None
        a = O - O.mean(0); b = V - V.mean(0)
        th = math.atan2((a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum(), (a * b).sum())
        out.append(dict(t=p['piece_id'], th=math.degrees(th) % 360, c=V.mean(0), V=V, set_id=p['set_id']))
    return out


def angdiff(a, b):
    d = (a - b + 180) % 360 - 180
    return np.abs(d)


# ---------------------------------------------------------------- block-copy recovery
def recover(P, n_kits, tol_c=1.5, tol_th=0.6, minfrac=0.85):
    """Partition pieces into block copies related by x-translation or 180-degree rotation.
    Returns units=[dict(copies=[dict(idx=[...], rot=bool, off=(ox,oy))], m=#pieces)], leftover idx list."""
    N = len(P)
    types = sorted({p['t'] for p in P}); tid = {t: i for i, t in enumerate(types)}
    T = np.array([tid[p['t']] for p in P]); TH = np.array([p['th'] for p in P]); C = np.array([p['c'] for p in P])
    per_kit = max(1, round(N / n_kits))
    free = np.ones(N, bool)
    units = []
    # KD-tree on (x, y, type*1e4) for all pieces; filter by free mask afterwards
    tree = cKDTree(np.c_[C, T * 1e4])

    def find_copies(seed, free_now):
        """seed = array of piece idx (in x order). returns list of (rot, off, matched idx list) incl. identity."""
        S = np.array(seed)
        a = S[np.argmin([ (T == T[i]).sum() for i in S ])]  # anchor of the rarest type
        cands = np.where(free_now & (T == T[a]))[0]
        claimed = np.zeros(N, bool); claimed[S] = True
        copies = [(False, np.zeros(2), list(S))]
        cand_order = sorted(cands, key=lambda i: C[i, 0])
        for q in cand_order:
            if claimed[q]: continue
            if angdiff(TH[q], TH[a]) < tol_th:
                rot = False; off = C[q] - C[a]
                if abs(off[1]) > 3.0 or abs(off[0]) < 20: continue
                tc = C[S] + off; tth = TH[S]
            elif angdiff(TH[q], TH[a] + 180) < tol_th:
                rot = True; off = C[q] + C[a]           # p -> off - p
                tc = off - C[S]; tth = (TH[S] + 180) % 360
            else:
                continue
            d, j = tree.query(np.c_[tc, T[S] * 1e4], k=1, distance_upper_bound=tol_c)
            ok = np.isfinite(d)
            jj = np.where(ok, j, 0)
            ok &= free_now[jj] & ~claimed[jj] & (angdiff(TH[jj], tth) < tol_th)
            if ok.sum() >= minfrac * len(S):
                mj = list(jj[ok])
                if len(set(mj)) != len(mj): continue
                claimed[mj] = True
                copies.append((rot, off, mj))
        return copies

    while free.any():
        fi = np.where(free)[0]
        order = fi[np.argsort(C[fi, 0])]
        best = None
        if len(order) >= per_kit:
            ms = sorted(set(list(range(per_kit, min(len(order), 4 * per_kit + 6) + 1, 1))))
            for m in ms:
                cp = find_copies(order[:m], free)
                if len(cp) >= 2:
                    score = sum(len(c[2]) for c in cp)
                    if best is None or score > best[0] + 1e-9:
                        best = (score, m, cp)
        if best is None:
            # singleton leftover unit: take the rest as one tail unit
            units.append(dict(copies=[dict(idx=list(order), rot=False, off=(0, 0))], m=len(order), tail=True))
            free[:] = False
            break
        _, m, cp = best
        units.append(dict(copies=[dict(idx=[int(i) for i in c[2]], rot=bool(c[0]), off=tuple(c[1])) for c in cp], m=m, tail=False))
        for c in cp: free[c[2]] = False
    return units


LADDER = [(1.5, 0.6, 0.85), (4.0, 1.5, 0.8), (8.0, 3.0, 0.8), (15.0, 6.0, 0.8)]


def coverage(P, units):
    return sum(len(c['idx']) for u in units if not u.get('tail') for c in u['copies']) / len(P)


def recover_auto(P, n_kits):
    best = None
    for lv, (tc, tt, mf) in enumerate(LADDER):
        u = recover(P, n_kits, tol_c=tc, tol_th=tt, minfrac=mf)
        cv = coverage(P, u)
        if best is None or cv > best[1] + 1e-9: best = (u, cv, lv)
        if cv >= 0.95: break
    return best


def describe(P, units, n_kits):
    per_kit = len(P) / n_kits
    rows = []
    for u in units:
        k = u['m'] / per_kit
        rows.append((u['m'], round(k, 2), len(u['copies']), sum(c['rot'] for c in u['copies']), u.get('tail', False)))
    return rows


def get_xmax(P):
    return max(p['V'][:, 0].max() for p in P)


# ---------------------------------------------------------------- Q1 / Q2: void zones
RES = 1.0
WEAK10 = ['227', '441', '596', '621', '232', '438', '021', '422', '513', '847']


def polys_of(g):
    if g.is_empty: return []
    if isinstance(g, Polygon): return [g]
    return [p for p in getattr(g, 'geoms', []) if isinstance(p, Polygon)]


def raster_geom(g, nx, ny, res):
    out = np.zeros((ny, nx), bool)
    for p in polys_of(g):
        im = Image.new('1', (nx, ny), 0); d = ImageDraw.Draw(im)
        d.polygon([(x / res - .5, y / res - .5) for x, y in p.exterior.coords], fill=1)
        for h in p.interiors:
            d.polygon([(x / res - .5, y / res - .5) for x, y in h.coords], fill=0)
        out |= np.array(im, bool)
    return out


def check_copies(P, units, q, n_kits):
    """every non-tail copy must contain k x kit composition (k = m / per_kit)"""
    bad = 0; tot = 0
    for u in units:
        if u.get('tail'): continue
        k = round(u['m'] / (len(P) / n_kits))
        for c in u['copies']:
            tot += 1
            cnt = collections.Counter(P[i]['t'] for i in c['idx'])
            if any(cnt.get(t, 0) != k * qq for t, qq in q.items()) or len(cnt) != len(q): bad += 1
    return bad, tot


def zone_analysis(sid, path, res=RES, margin=20.0, with_q2=True):
    inst, orig, q, area = load_inst(sid)
    pl = json.load(open(path))['placements']
    P = poses(pl, orig)
    if P is None: return None
    nk = len({p['set_id'] for p in pl})
    units, cov_, lvl = recover_auto(P, nk)
    bad, tot = check_copies(P, units, q, nk)
    kit = sum(area[t] * q[t] for t in q)
    polys = [Polygon(p['V']) for p in P]
    xmax = max(p.bounds[2] for p in polys)
    U = unary_union(polys)
    Rr = box(0, 0, xmax, W)
    void = Rr.difference(U.buffer(0.5))
    o1 = void.buffer(-5).buffer(5).intersection(void)       # medium + wide (diameter >= 10 mm)
    o2 = void.buffer(-20).buffer(20).intersection(void)     # wide (>= 40 mm)
    nx, ny = int(math.ceil(xmax / res)), int(round(W / res))
    # copy labels
    copies = []
    for ui, u in enumerate(units):
        for c in u['copies']:
            xs = np.concatenate([P[i]['V'][:, 0] for i in c['idx']])
            copies.append((xs.mean(), ui, c))
    copies.sort(key=lambda t: t[0])
    own = np.zeros((ny, nx), np.int32)
    im = Image.new('I', (nx, ny), 0); d = ImageDraw.Draw(im)
    lab_unit = [0]; lab_tail = [False]
    for li, (_, ui, c) in enumerate(copies, 1):
        lab_unit.append(ui); lab_tail.append(bool(units[ui].get('tail')))
        for i in c['idx']:
            d.polygon([(x / res - .5, y / res - .5) for x, y in P[i]['V']], fill=li)
        c['label'] = li
    own = np.array(im, np.int32)
    lab_unit = np.array(lab_unit); lab_tail = np.array(lab_tail)
    X = np.arange(nx)[None, :] * np.ones((ny, 1), np.int32)
    idx = np.where(own > 0, X, -1)
    lastL = np.maximum.accumulate(idx, axis=1)
    idxR = np.where(own > 0, X, nx + 10 ** 6)
    firstR = np.minimum.accumulate(idxR[:, ::-1], axis=1)[:, ::-1]
    rows = np.arange(ny)[:, None]
    Lown = np.where(lastL >= 0, own[rows, np.clip(lastL, 0, nx - 1)], 0)
    Rown = np.where(firstR < nx, own[rows, np.clip(firstR, 0, nx - 1)], 0)
    out = dict(set=sid, n=nk, util=nk * kit / (L * W), xmax=xmax, n_units=len(units),
               n_copies=len(copies), recov_level=lvl, recov_cov=cov_, n_tail_units=sum(1 for u in units if u.get('tail')),
               tail_pieces=sum(u['m'] for u in units if u.get('tail')), n_pieces=len(P),
               bad_copies=bad, tot_copies=tot,
               kmix=';'.join(f"k{round(u['m'] / (len(P) / nk))}x{len(u['copies'])}{'t' if u.get('tail') else ''}" for u in units),
               tail_share=(L - xmax) / L)
    # margin window (pixels)
    Mpx = int(round(margin / res))
    # margin zone: interior pixels of copy j within `margin` mm (along the row) of j's own left/right envelope
    near = np.zeros((ny, nx), bool)
    Xg = np.arange(nx)[None, :]
    for li in range(1, len(lab_unit)):
        mk = own == li
        has = mk.any(axis=1)
        xl = np.where(has, mk.argmax(axis=1), nx)
        xr = np.where(has, nx - 1 - mk[:, ::-1].argmax(axis=1), -1)
        sel = (Lown == li) & (Rown == li)
        near |= sel & ((Xg < (xl[:, None] + Mpx)) | (Xg > (xr[:, None] - Mpx)))
    multi = near
    res_out = {}
    for name, g in (('mw', o1), ('wide', o2)):
        m = raster_geom(g, nx, ny, res) & (own == 0)
        a_exact = g.area / (L * W)
        npx = m.sum()
        frac = (lambda z: (z & m).sum() / npx) if npx else (lambda z: 0.0)
        end = (Lown == 0) | (Rown == 0)
        seam = (~end) & (Lown != Rown)
        interior = (~end) & (Lown == Rown)
        tailz = interior & lab_tail[np.maximum(Lown, 0)]
        interior_nt = interior & ~tailz
        cross_unit = seam & (lab_unit[Lown] != lab_unit[Rown])
        seamM = seam | (interior_nt & multi)
        intM = interior_nt & ~multi
        res_out[name] = dict(total=a_exact, raster_err=(npx * res * res / (L * W) - a_exact) / a_exact if a_exact else 0.0,
                             end=a_exact * frac(end), tailz=a_exact * frac(tailz), seam0=a_exact * frac(seam),
                             int0=a_exact * frac(interior_nt), seamM=a_exact * frac(seamM), intM=a_exact * frac(intM),
                             cross=a_exact * frac(cross_unit))
        if name == 'mw': mw_mask = m; zones = dict(interior=interior_nt, seam=seam, end=end, intM=intM)
    for name, r in res_out.items():
        for k, v in r.items(): out[f'{name}_{k}'] = v
    out['n_seams'] = len(copies) - 1
    # ---- Q2 repetition: persistence of interior MW void across copies of the same unit
    rep_num = 0.0; rep_den = 0.0; pair_num = 0.0; pair_den = 0.0
    if with_q2:
        for ui, u in enumerate(units):
            if u.get('tail') or len(u['copies']) < 3: continue
            cps = [c for c in u['copies']]
            # local frame = seed copy (identity transform); local bbox x-range from seed pieces
            s = cps[0]
            xs = np.concatenate([P[i]['V'][:, 0] for i in s['idx']])
            x0, x1 = int(xs.min() / res) - 20, int(xs.max() / res) + 20
            lx = np.arange(x0, x1)[None, :] * np.ones((ny, 1))
            ly = np.arange(ny)[:, None] * np.ones((1, x1 - x0))
            masks = []
            for c in cps:
                lab = c['label']
                inter = zones['intM'] & mw_mask & (Lown == lab) & (Rown == lab)
                off = np.array(c['off']) / res
                if c['rot']:
                    gx = off[0] - lx - 1; gy = off[1] - ly - 1   # pixel-centre point reflection p -> off - p (indices)
                else:
                    gx = lx + off[0]; gy = ly + off[1]
                gx = np.rint(gx).astype(int); gy = np.rint(gy).astype(int)
                okp = (gx >= 0) & (gx < nx) & (gy >= 0) & (gy < ny)
                mloc = np.zeros(lx.shape, bool)
                mloc[okp] = inter[gy[okp], gx[okp]]
                masks.append(mloc)
            cnt = np.sum(masks, axis=0)
            a = np.mean([m.sum() for m in masks])
            if a < 50: continue
            thr = math.ceil(0.8 * len(masks))
            persist = (cnt >= thr).sum()
            rep_num += persist * res * res; rep_den += a * res * res
            M0 = ndimage.binary_dilation(masks[0], iterations=2)
            for m in masks[1:]:
                pair_num += (m & M0).sum() * res * res; pair_den += m.sum() * res * res
    out['q2_persist_share'] = rep_num / rep_den if rep_den else float('nan')
    out['q2_pair_overlap'] = pair_num / pair_den if pair_den else float('nan')
    out['q2_interior_area_used'] = rep_den / (L * W)
    return out


def cmd_q1(only=None, res=RES):
    prog = {}
    for ln in open(BUN + '/progress.tsv').read().split('\n')[1:]:
        f = ln.split('\t')
        if len(f) > 3: prog[f[0]] = (int(f[1]), float(f[3]))
    rows = []
    for s in sorted(prog):
        sid = s.split('_')[1]
        if only and sid[-3:] not in only: continue
        r = zone_analysis(sid, f'{BUN}/set_{sid}.json', res=res)
        if r is None: print('FAIL', sid); continue
        rows.append(r)
        print(sid, r['kmix'], 'bad %d/%d' % (r['bad_copies'], r['tot_copies']), 'mw %.4f int %.4f seam %.4f seamM %.4f end %.4f tail %.4f perr %.3f' % (
            r['mw_total'], r['mw_int0'], r['mw_seam0'], r['mw_seamM'], r['mw_end'], r['mw_tailz'], r['mw_raster_err']),
              'q2 %.2f' % r['q2_persist_share'], flush=True)
    if only: return rows
    cols = list(rows[0].keys())
    with open(R + '/results/dataset_analysis/hetero_blocks_q1.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    return rows


# ---------------------------------------------------------------- Q3: block library and seam interlock
YS = np.arange(0.25, W, 0.5)       # 0.5 mm rows (sampling error stated in the report)
CLR = 1.0                           # required clearance between pieces (mm)


def profile(polys, side, dil):
    """max (side='R') or min (side='L') x of the (dil-buffered) union at each row; +-inf if none."""
    best = np.full(len(YS), -np.inf if side == 'R' else np.inf)
    for p in polys:
        g = p.buffer(dil, 8) if dil > 0 else p
        for poly in polys_of(g):
            c = np.array(poly.exterior.coords)
            x1, y1, x2, y2 = c[:-1, 0], c[:-1, 1], c[1:, 0], c[1:, 1]
            dy = y2 - y1
            ok = dy != 0
            x1, y1, x2, y2, dy = x1[ok], y1[ok], x2[ok], y2[ok], dy[ok]
            lo = np.minimum(y1, y2); hi = np.maximum(y1, y2)
            m = (YS[None, :] >= lo[:, None]) & (YS[None, :] < hi[:, None])
            xx = x1[:, None] + (YS[None, :] - y1[:, None]) * ((x2 - x1) / dy)[:, None]
            if side == 'R':
                v = np.where(m, xx, -np.inf).max(axis=0); best = np.maximum(best, v)
            else:
                v = np.where(m, xx, np.inf).min(axis=0); best = np.minimum(best, v)
    return best


def rot180(polys):
    from shapely import affinity
    return [affinity.scale(p, xfact=-1, yfact=-1, origin=(0, W / 2)) for p in polys]


class Blk:
    def __init__(self, name, polys, k):
        self.name = name; self.k = k; self.polys = polys
        self.xmin = min(p.bounds[0] for p in polys); self.xmax = max(p.bounds[2] for p in polys)
        self.w = self.xmax - self.xmin
        self.R = profile(polys, 'R', CLR); self.L = profile(polys, 'L', 0)
        self.sig = (k, round(self.w, 0), len(polys))


def seam_shift(A, B):
    """smallest s (translation of B in x, in B's frame relative to A's frame) with B+s clear of A (>=1 mm)."""
    m = np.isfinite(A.R) & np.isfinite(B.L)
    if not m.any(): return A.xmax - B.xmin + CLR
    return float((A.R[m] - B.L[m]).max())


def rot_blk(B):
    return Blk('r' + B.name, rot180(B.polys), B.k)


def cycles(nodes):
    """all simple directed cycles (as index tuples, canonical rotation) over node indices, incl. self loops, len<=4"""
    out = set()
    for ln in range(1, 5):
        for c in itertools.product(range(len(nodes)), repeat=ln):
            if len(set(c)) != ln: continue
            m = min(range(ln), key=lambda i: c[i])
            out.add(c[m:] + c[:m])
    return out


def best_cycle(nodes, S, allowed):
    best = (np.inf, None)
    for c in cycles(nodes):
        if not allowed(c): continue
        tot = sum(S[c[i]][c[(i + 1) % len(c)]] for i in range(len(c)))
        kk = sum(nodes[i].k for i in c)
        v = tot / kk
        if v < best[0]: best = (v, c)
    return best


def set_layouts(sid):
    paths = []
    for p in glob.glob(f'{R}/results/bench/**/set_{sid}*.json', recursive=True):
        b = os.path.basename(p)
        if '.val' in b or 'sparrow' in p or '/v3_d35/' in p or 'official' in p or '/blocks/' in p: continue
        if not re.fullmatch(rf'set_{sid}(_[^/]*)?\.json', b): continue
        paths.append(p)
    return sorted(paths)


def lib_for_set(sid, max_layouts=40):
    inst, orig, q, area = load_inst(sid)
    out = []; stats = dict(layouts=0, recovered=0, failed=0)
    seen = set()
    for pth in set_layouts(sid)[:max_layouts]:
        try:
            d = json.load(open(pth))
            pl = d['placements'] if isinstance(d, dict) else d
            if not pl or 'vertices' not in pl[0]: continue
            P = poses(pl, orig)
            if P is None: continue
        except Exception:
            continue
        stats['layouts'] += 1
        nk = len({p['set_id'] for p in pl})
        if nk < 3: continue
        units, cov, lvl = recover_auto(P, nk)
        bad, tot = check_copies(P, units, q, nk)
        if cov < 0.8 or bad:
            stats['failed'] += 1; continue
        stats['recovered'] += 1
        for ui, u in enumerate(units):
            if u.get('tail') or len(u['copies']) < 2: continue
            c0 = u['copies'][0]
            polys = [Polygon(P[i]['V']) for i in c0['idx']]
            k = round(u['m'] / (len(P) / nk))
            # actual translation pitch between copies (non-rotated neighbours), if any
            pit = [c['off'][0] for c in u['copies'][1:] if not c['rot']]
            sig = (k, tuple(sorted(round(p.centroid.x - polys[0].centroid.x) for p in polys[:6])), round(c0['off'][0]))
            h = (k, round(min(p.bounds[0] for p in polys) - min(p.bounds[0] for p in polys)),
                 round(sum(p.area for p in polys)), round(max(p.bounds[2] for p in polys) - min(p.bounds[0] for p in polys), 1))
            if h in seen: continue
            seen.add(h)
            ext = max(P[i]['V'][:, 0].max() for c in u['copies'] for i in c['idx']) - min(P[i]['V'][:, 0].min() for c in u['copies'] for i in c['idx'])
            out.append(dict(path=os.path.relpath(pth, R + '/results/bench'), k=k, polys=polys, ncopies=len(u['copies']), extent=ext, lvl=lvl,
                            nrot=sum(c['rot'] for c in u['copies']), pitch=min(pit) if pit else None))
    return out, stats


def pair_analysis(sid, lib):
    """for every pair of distinct blocks: seam gain statistics"""
    blks = []
    for i, e in enumerate(lib):
        b = Blk(f'b{i}', e['polys'], e['k']); b.rb = rot_blk(b); b.src = e; blks.append(b)
    res = []
    # self-consistency: A|A tight pitch vs actual translation pitch
    selfc = []
    for b in blks:
        nodes = [b, b.rb]
        S = [[seam_shift(x, y) for y in nodes] for x in nodes]
        ppk = best_cycle(nodes, S, lambda c: True)[0]
        m = b.src['ncopies']
        pred = m * b.k * ppk + (b.w - b.k * ppk)
        selfc.append((b.k, pred, b.src['extent'], pred - b.src['extent']))
    for a, b in itertools.combinations(blks, 2):
        nodes = [a, a.rb, b, b.rb]
        S = [[seam_shift(x, y) for y in nodes] for x in nodes]
        homoA = best_cycle(nodes, S, lambda c: all(i in (0, 1) for i in c))
        homoB = best_cycle(nodes, S, lambda c: all(i in (2, 3) for i in c))
        mixed = best_cycle(nodes, S, lambda c: any(i in (0, 1) for i in c) and any(i in (2, 3) for i in c))
        # width-difference-aware: ratio of k
        res.append(dict(set=sid, kA=a.k, kB=b.k, wA=a.w, wB=b.w, homoA=homoA[0], homoB=homoB[0], mixed=mixed[0],
                        gain=min(homoA[0], homoB[0]) - mixed[0], mixed_cycle=mixed[1],
                        srcA=a.src['path'], srcB=b.src['path']))
    return res, selfc, blks


def cmd_lib(only=None):
    prog = [l.split('\t')[0] for l in open(BUN + '/progress.tsv').read().split('\n')[1:] if l.strip()]
    allrows = []; selfrows = []; setrows = []
    for s in prog:
        sid = s.split('_')[1]
        if only and sid[-3:] not in only: continue
        lib, st = lib_for_set(sid)
        pr, sc, _ = pair_analysis(sid, lib)
        # per-set: also homogeneous per kit for each block (best of X, rX)
        allrows += pr; selfrows += [dict(set=sid, k=a, sAA=b, actual=c, excess=d) for a, b, c, d in sc]
        ks = collections.Counter(e['k'] for e in lib)
        g = [r['gain'] for r in pr]
        setrows.append(dict(set=sid, layouts=st['layouts'], recovered=st['recovered'], failed=st['failed'], n_blocks=len(lib),
                            k_hist=';'.join(f'k{k}:{v}' for k, v in sorted(ks.items())), n_pairs=len(pr),
                            max_gain=max(g) if g else float('nan'), n_gain_pos=sum(1 for x in g if x > 0.5)))
        print(sid, setrows[-1]['layouts'], 'rec', st['recovered'], 'blocks', len(lib), 'pairs', len(pr),
              'maxgain %.1f' % (max(g) if g else float('nan')), 'self excess', [round(x[3], 1) for x in sc][:4], flush=True)
    if only: return
    cols = list(allrows[0].keys())
    with open(R + '/results/dataset_analysis/hetero_blocks_pairs.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader()
        for r in allrows:
            r = dict(r); r['mixed_cycle'] = str(r['mixed_cycle']); w.writerow(r)
    with open(R + '/results/dataset_analysis/hetero_blocks_lib.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(setrows[0].keys())); w.writeheader(); w.writerows(setrows)
    with open(R + '/results/dataset_analysis/hetero_blocks_selfcheck.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(selfrows[0].keys())); w.writeheader(); w.writerows(selfrows)


# ---------------------------------------------------------------- Q4 + merge / summary
def parse_log(sid):
    txt = open(f'{BUN}/set_{sid}.log').read()
    m = re.findall(r'done n=(\d+)/', txt); nf = int(m[-1]) if m else None
    calls = [(int(a), float(b), float(c)) for a, b, c in re.findall(r'compact n=(\d+) excess (-?[\d.]+) -> (-?[\d.]+) mm', txt)]
    skips = [(int(a), float(b)) for a, b in re.findall(r'compact skip n=(\d+) excess~(-?[\d.]+)', txt)]
    recs = [(int(a), float(b)) for a, b in re.findall(r'recompress: n=(\d+) plan excess~(-?[\d.]+)', txt)]
    N = nf + 1
    pb = [float(b) for a, b in re.findall(r'phase B: n=(\d+) next plan excess=([\d.]+)', txt) if int(a) == nf]
    none100 = bool(re.search(r'no n=%d plan within 100 mm' % N, txt))
    raws = pb + [a for n, a, b in calls if n == N] + [a for n, a in skips if n == N] + [a for n, a in recs if n == N]
    cs = [(a, b) for n, a, b in calls if n == N]
    sq = [(a, b) for n, a, b in calls if n == nf and b <= 0]
    return dict(n_final=nf, raw_min=min(raws) if raws else float('nan'), n_calls=len(cs), none_within_100=int(none100), sq_gain=max(a - b for a, b in sq) if sq else float('nan'), sq_a=max(a for a, b in sq) if sq else float('nan'), phaseB_min=min(pb) if pb else float('nan'),
                b_min=min(b for a, b in cs) if cs else float('nan'),
                gain_max=max(a - b for a, b in cs) if cs else float('nan'),
                gain_frac_mean=float(np.mean([(a - b) / a for a, b in cs])) if cs else float('nan'),
                a_of_best=min(cs, key=lambda t: t[1])[0] if cs else float('nan'))


def cmd_merge():
    q1 = {r['set']: r for r in csv.DictReader(open(R + '/results/dataset_analysis/hetero_blocks_q1.csv'))}
    lib = {r['set']: r for r in csv.DictReader(open(R + '/results/dataset_analysis/hetero_blocks_lib.csv'))}
    dev = set(s[-6:] for s in json.load(open(R + '/results/dataset_analysis/dev50.json'))['sets'])
    rows = []
    for sid, r in q1.items():
        def cv(k, v):
            if k in ('set', 'kmix'): return v
            try: return float(v)
            except Exception: return v
        d = {k: cv(k, v) for k, v in r.items()}
        lg = parse_log(sid); d.update(lg)
        lb = lib.get(sid, {})
        d['n_blocks_lib'] = float(lb.get('n_blocks', 'nan')); d['lib_max_gain_per_kit'] = float(lb.get('max_gain', 'nan'))
        d['lib_failed'] = lb.get('failed'); d['lib_layouts'] = lb.get('layouts')
        d['seam_len_mm'] = d['mw_seam0'] * L          # 1 pp of the sheet = 60 mm of length
        d['seamM_len_mm'] = d['mw_seamM'] * L
        d['per_seam_mm'] = d['seam_len_mm'] / max(d['n_seams'], 1)
        d['need_mm'] = d['b_min']                       # excess left after the existing compaction at n+1
        d['phi_needed'] = d['b_min'] / d['seam_len_mm'] if d['seam_len_mm'] > 0 else float('nan')
        d['phi_needed_raw'] = d['raw_min'] / d['seam_len_mm'] if d['seam_len_mm'] > 0 else float('nan')
        d['util_per_kit'] = d['util'] / d['n']
        d['dev50'] = int(sid in dev)
        rows.append(d)
    cols = list(rows[0].keys())
    with open(R + '/results/dataset_analysis/hetero_blocks.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)
    return rows


def cmd_summary():
    rows = cmd_merge()
    byu = sorted(rows, key=lambda r: r['util'])
    grp = {'exact_recov': [r for r in rows if r['recov_level'] == 0 and r['recov_cov'] >= 0.95], 'all': rows, 'dev50': [r for r in rows if r['dev50']], 'weak10': [r for r in rows if r['set'][-3:] in WEAK10],
           'strong5': byu[-5:]}
    print('n sets', len(rows), 'strong5', [r['set'] for r in byu[-5:]])
    keys = ['util', 'mw_total', 'mw_int0', 'mw_seam0', 'mw_seamM', 'mw_end', 'mw_tailz', 'wide_total', 'wide_int0', 'wide_seam0', 'wide_end', 'wide_tailz', 'mw_cross', 'n_seams',
            'q2_persist_share', 'q2_pair_overlap', 'tail_share']
    for g, rs in grp.items():
        print('==', g, len(rs))
        for k in keys:
            v = [r[k] for r in rs if not (isinstance(r[k], float) and math.isnan(r[k]))]
            sc = 100 if k not in ('n_seams', 'q2_persist_share', 'q2_pair_overlap') else 1
            print('  %-18s mean %8.3f  (n=%d)' % (k, np.mean(v) * sc, len(v)))
    return rows


def cmd_stats():
    rows = cmd_merge()
    D = R + '/results/dataset_analysis/'
    pairs = list(csv.DictReader(open(D + 'hetero_blocks_pairs.csv')))
    lib = list(csv.DictReader(open(D + 'hetero_blocks_lib.csv')))
    selfc = list(csv.DictReader(open(D + 'hetero_blocks_selfcheck.csv')))
    print('--- recovery (Q1 layouts): level counts', collections.Counter(int(r['recov_level']) for r in rows),
          'cov<0.95:', sum(1 for r in rows if r['recov_cov'] < 0.95), 'bad copies total', sum(r['bad_copies'] for r in rows),
          'mean cov %.3f' % np.mean([r['recov_cov'] for r in rows]))
    print('kmix patterns', collections.Counter(re.sub(r'x\d+', '', r['kmix']) for r in rows))
    print('raster err of MW area (rel): mean %.4f max %.4f' % (np.mean([abs(r['mw_raster_err']) for r in rows]), max(abs(r['mw_raster_err']) for r in rows)))
    # ---- Q3
    g = np.array([float(p['gain']) for p in pairs])
    print('--- Q3: sets with >=1 pair: %d; pairs %d; layouts/set mean %.1f; blocks/set mean %.1f; sets with >=2 blocks %d' % (
        sum(1 for l in lib if int(l['n_pairs']) > 0), len(pairs), np.mean([int(l['layouts']) for l in lib]),
        np.mean([int(l['n_blocks']) for l in lib]), sum(1 for l in lib if int(l['n_blocks']) >= 2)))
    print('layouts total %d recovered %d failed %d' % (sum(int(l['layouts']) for l in lib), sum(int(l['recovered']) for l in lib), sum(int(l['failed']) for l in lib)))
    print('gain per kit (mm; >0 means mixed beats both homogeneous): max %.2f  q99 %.2f  q90 %.2f median %.2f min %.2f' % (
        g.max(), np.quantile(g, .99), np.quantile(g, .9), np.median(g), g.min()))
    for th in (0.01, 0.5, 1, 2, 5): print('  pairs with gain > %.2f mm/kit: %d (%.1f%%)' % (th, (g > th).sum(), 100 * (g > th).mean()))
    top = sorted(pairs, key=lambda p: -float(p['gain']))[:8]
    for p in top: print('   top', p['set'], 'kA', p['kA'], 'kB', p['kB'], 'wA %.0f wB %.0f' % (float(p['wA']), float(p['wB'])), 'homoA %.1f homoB %.1f mixed %.1f gain %.2f' % (float(p['homoA']), float(p['homoB']), float(p['mixed']), float(p['gain'])), p['mixed_cycle'])
    # same-k vs different-k
    for lab, sel in (('same k', [p for p in pairs if p['kA'] == p['kB']]), ('different k', [p for p in pairs if p['kA'] != p['kB']])):
        gg = np.array([float(p['gain']) for p in sel]) if sel else np.array([0.0])
        print('  %s: pairs %d max gain %.2f, >0.5: %d' % (lab, len(sel), gg.max(), (gg > 0.5).sum()))
    # pairs: is the mixed best below the homogeneous mean?
    ppk = np.array([[float(p['homoA']), float(p['homoB']), float(p['mixed'])] for p in pairs])
    print('  per-kit pitch (mm): homogeneous best mean %.1f; mixed best mean %.1f' % (np.minimum(ppk[:, 0], ppk[:, 1]).mean(), ppk[:, 2].mean()))
    # self check
    ex = np.array([float(r['excess']) for r in selfc])
    print('selfcheck (predicted - actual extent, mm): n %d median %.2f p10 %.2f p90 %.2f  |x|<=3mm: %.0f%%' % (
        len(ex), np.median(ex), np.quantile(ex, .1), np.quantile(ex, .9), 100 * (np.abs(ex) <= 3).mean()))
    # ---- Q4
    dev = [r for r in rows if r['dev50']]
    gmax_obs = np.nanmax([r['gain_max'] for r in rows])
    for r in rows:
        r['resid_est'] = r['b_min'] if not math.isnan(r['b_min']) else (max(r['raw_min'] - gmax_obs, 0.0) if not math.isnan(r['raw_min']) else float('nan'))
        r['resid_src'] = 'compacted' if not math.isnan(r['b_min']) else ('rawminusmaxgain' if not math.isnan(r['raw_min']) else 'none_within_100')
    print('max compaction gain observed on any n+1 plan: %.1f mm; sets: compacted %d, raw-only %d, no plan within 100 mm %d' % (
        gmax_obs, sum(1 for r in rows if r['resid_src'] == 'compacted'), sum(1 for r in rows if r['resid_src'] == 'rawminusmaxgain'), sum(1 for r in rows if r['resid_src'] == 'none_within_100')))
    print('none_within_100 flag sets', sum(r['none_within_100'] for r in rows), ' raw_min (all sets) quantiles', np.round(np.nanquantile([r['raw_min'] for r in rows], [0, .1, .25, .5, .75, .9, 1]), 1), 'nan', sum(1 for r in rows if math.isnan(r['raw_min'])))
    print('--- Q4: n+1 attempts: sets with compaction call at n+1: %d / %d ; with raw at n+1: %d' % (
        sum(1 for r in rows if r['n_calls'] > 0), len(rows), sum(1 for r in rows if not math.isnan(r['raw_min']))))
    for lab, rs in (('all', rows), ('dev50', dev)):
        rm = np.array([r['raw_min'] for r in rs]); bm = np.array([r['b_min'] for r in rs]); gm = np.array([r['gain_max'] for r in rs])
        ok = ~np.isnan(bm)
        print(' ', lab, 'raw_min median %.1f mean %.1f | after compaction b_min median %.1f mean %.1f (n=%d) | max gain median %.1f | mean gain frac %.2f' % (
            np.nanmedian(rm), np.nanmean(rm), np.nanmedian(bm), np.nanmean(bm), ok.sum(), np.nanmedian(gm), np.nanmean([r['gain_frac_mean'] for r in rs])))
        print('    b_min quantiles', np.round(np.nanquantile(bm, [0, .1, .25, .5, .75, .9]), 1), ' raw_min quantiles', np.round(np.nanquantile(rm, [0, .1, .25, .5, .75, .9]), 1))
        sl = np.array([r['seam_len_mm'] for r in rs])
        print('    seam MW void as length (mm): mean %.0f median %.0f; per seam mean %.1f mm' % (sl.mean(), np.median(sl), np.mean([r['per_seam_mm'] for r in rs])))
        for phi in (0.05, 0.1, 0.2, 0.3, 0.5, 1.0):
            cl = [r for r in rs if not math.isnan(r['resid_est']) and r['resid_est'] <= phi * r['seam_len_mm']]
            clr = [r for r in rs if not math.isnan(r['raw_min']) and r['raw_min'] <= phi * r['seam_len_mm']]
            gain_pp = sum(r['util_per_kit'] for r in cl) / len(rs) * 100
            print('    capture %.0f%% of seam MW void: closes n+1 (after compaction residual) in %d/%d sets -> +%.3f pp mean util ; (if no compaction, raw) %d sets' % (
                phi * 100, len(cl), len(rs), gain_pp, len(clr)))
    # benchmark capture: every set achieves the 25th-percentile per-seam void length (mm per seam) of the whole sample
    ps = np.array([r['per_seam_mm'] for r in rows]); q25 = np.quantile(ps, .25)
    for lab, rs in (('all', rows), ('dev50', dev)):
        cap = [max(0.0, r['per_seam_mm'] - q25) * r['n_seams'] for r in rs]
        cl = [r for r, c in zip(rs, cap) if not math.isnan(r['resid_est']) and r['resid_est'] <= c]
        cl2 = [r for r, c in zip(rs, cap) if r['resid_src'] == 'compacted' and r['resid_est'] <= c]
        print('  benchmark capture (per-seam void -> sample q25 %.1f mm): %s mean capturable %.1f mm; closes %d/%d (+%.3f pp); of which with real compaction data %d' % (
            q25, lab, np.mean(cap), len(cl), len(rs), sum(r['util_per_kit'] for r in cl) / len(rs) * 100, len(cl2)))
    comp = [r for r in rows if r['resid_src'] == 'compacted']
    for phi in (0.1, 0.2, 0.3, 0.5, 1.0):
        cl = [r for r in comp if r['b_min'] <= phi * r['seam_len_mm']]
        print('  compacted-only (%d sets): capture %.0f%% of seam MW void closes %d' % (len(comp), phi * 100, len(cl)))
    print('  phi needed (resid / seam MW length) over compacted sets: quantiles', np.round(np.quantile([r['b_min'] / r['seam_len_mm'] for r in comp if r['seam_len_mm'] > 0], [0, .25, .5, .75, 1]), 2))
    byl = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        byl[int(r['recov_level'])][0] += r['bad_copies']; byl[int(r['recov_level'])][1] += r['tot_copies']
    print('  composition check by tolerance level (bad/total copies):', dict(byl))
    comp2 = sorted([r for r in rows if r['resid_src'] == 'compacted'], key=lambda r: r['b_min'] / r['n'])
    print('  needed gain per kit (b_min / n, mm/kit) for the %d compacted sets:' % len(comp2), [(r['set'][-3:], round(r['b_min'] / r['n'], 2), int(r['n']), round(r['seam_len_mm'])) for r in comp2])
    print('  compacted sets with need <= 1.0 mm/kit: %d ; <= 2.0: %d ; <=3.0: %d ; observed max library gain 0.96 mm/kit' % tuple(sum(1 for r in comp2 if r['b_min'] / r['n'] <= t) for t in (1.0, 2.0, 3.0)))
    S5 = [r for r in comp2 if r['b_min'] / r['n'] <= 1.0]
    print('  subgroup S (need <=1 mm/kit): sets %s ; in dev50: %d ; if all closed: +%.3f pp dev50 mean (each +%.2f pp on its own set)' % (
        [r['set'][-3:] for r in S5], sum(r['dev50'] for r in S5), sum(r['util_per_kit'] for r in S5 if r['dev50']) / 50 * 100, 100 * np.mean([r['util_per_kit'] for r in S5])))
    sq = [r for r in rows if not math.isnan(r['sq_gain'])]
    print('  compaction successes at the final n (squeeze): %d sets; gain (raw excess a -> <=0) quantiles %s mm; a quantiles %s; gain / seam MW void length: median %.2f' % (
        len(sq), np.round(np.quantile([r['sq_gain'] for r in sq], [0, .25, .5, .75, 1]), 1), np.round(np.quantile([r['sq_a'] for r in sq], [0, .25, .5, .75, 1]), 1),
        np.median([r['sq_gain'] / r['seam_len_mm'] for r in sq if r['seam_len_mm'] > 0])))
    # absolute mm bounds (not relative to seam void)
    for lab, rs in (('dev50', dev),):
        for mm in (2, 5, 10, 20, 40):
            cl = [r for r in rs if not math.isnan(r['resid_est']) and r['resid_est'] <= mm]
            print('    saving of %d mm total (any source) closes %d/%d dev50 sets -> +%.3f pp' % (mm, len(cl), len(rs), sum(r['util_per_kit'] for r in cl) / len(rs) * 100))
    # empirical library gain converted to mm per sheet = gain_per_kit * n
    emp = [max(0.0, r['lib_max_gain_per_kit'] if not math.isnan(r['lib_max_gain_per_kit']) else 0.0) * r['n'] for r in dev]
    print('empirical library hetero gain (mm over whole sheet = gain/kit * n): dev50 mean %.2f max %.2f; sets that would close (resid<=gain): %d' % (
        np.mean(emp), max(emp), sum(1 for r, e in zip(dev, emp) if not math.isnan(r['resid_est']) and r['resid_est'] <= e)))
    # what compaction already recovers relative to seam void
    pos = [r for r in rows if r['n_calls'] > 0 and r['seam_len_mm'] > 0]
    print('compaction recovered (max gain over calls) / seam MW void length: mean %.2f median %.2f (n=%d)' % (
        np.mean([r['gain_max'] / r['seam_len_mm'] for r in pos]), np.median([r['gain_max'] / r['seam_len_mm'] for r in pos]), len(pos)))
    print('gain_max / raw_min (fraction of excess removed): mean %.2f' % np.mean([r['gain_max'] / r['a_of_best'] for r in pos if r['a_of_best'] > 0]))
    # sets whose final layout came from squeeze (already compacted) -> n+1 attempts compaction gain
    sq = sum(1 for r in rows if r['recov_level'] > 0)
    print('final layouts needing tolerance>1.5mm (compaction-blurred) :', sq)
    # per-group closure table for weak10/strong5
    byu = sorted(rows, key=lambda r: r['util'])
    for lab, rs in (('weak10', [r for r in rows if r['set'][-3:] in WEAK10]), ('strong5', byu[-5:])):
        print(lab, 'b_min', [round(r['b_min'], 1) for r in rs], 'seam_len', [round(r['seam_len_mm']) for r in rs], 'n_seams', [int(r['n_seams']) for r in rs])


def cmd_res(sids):
    for sid in sids:
        a = zone_analysis(sid, f'{BUN}/set_{sid}.json', res=1.0, with_q2=False)
        b = zone_analysis(sid, f'{BUN}/set_{sid}.json', res=0.5, with_q2=False)
        print(sid, ' '.join('%s %.4f/%.4f' % (k, a[k] * 100, b[k] * 100) for k in ('mw_total', 'mw_int0', 'mw_seam0', 'mw_end', 'mw_tailz')))


# ---------------------------------------------------------------- main CLI (recover)
def cmd_recover(sids):
    for sid in sids:
        inst, orig, q, area = load_inst(sid)
        pl = json.load(open(f'{BUN}/set_{sid}.json'))['placements']
        P = poses(pl, orig); nk = len({p['set_id'] for p in pl})
        units = recover(P, nk)
        print(sid, 'n', nk, 'pieces', len(P), 'per_kit', len(P) / nk)
        for r in describe(P, units, nk): print('   unit m=%d k=%.2f copies=%d rot=%d tail=%s' % r)


if __name__ == '__main__':
    mode = sys.argv[1]
    if mode == 'recover': cmd_recover(sys.argv[2:])
    if mode == 'lib': cmd_lib(sys.argv[2:] or None)
    if mode == 'summary': cmd_summary()
    if mode == 'stats': cmd_stats()
    if mode == 'res': cmd_res(sys.argv[2:])
    if mode == 'q1': cmd_q1(sys.argv[2:] or None)
