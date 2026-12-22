"""Band layout: sections along x, each section = stack of row bands (lattice rows, one type per band) from the knap.py LP."""
import sys, json, math, time, os
import numpy as np
import shapely
sys.path.insert(0, '.')
from composer import *
from knap import lp_length, items_for

SW = lambda g: shapely.transform(g, lambda c: c[:, ::-1])   # swap x<->y


def band_pieces(Pv, b, inst, t):
    """All pieces of band pattern b (type t) as list of dict(xmin,xmax,ymin,ymax,t,th,cx,cy,poly) for a long strip, left edge at x=0,
    bottom at y=0.  Rows use c' = c - round(c_x/a_x)*a to minimise stagger."""
    lat, phi = b['lat'], b['phi']; m = b['m']
    Rm = rotm(phi)
    v1 = Rm @ np.array(lat['v1']); v2 = Rm @ np.array(lat['v2'])
    nm = b['a']
    a, c = {'v1': (v1, v2), 'v2': (v2, v1), 'v1-v2': (v1 - v2, v1), 'v1+v2': (v1 + v2, v1)}[nm]
    if c[1] < 0: c = -c
    c = c - round(c[0] / a[0]) * a if abs(a[0]) > 1e-9 else c
    if a[0] < 0: a = -a
    shapes = lat_shapes(Pv, lat, Rm)
    pts = []
    for j in range(m):
        for i in range(-3, int(7000 / abs(a[0])) + 6):
            pts.append(j * c + i * a)
    pts = np.array(pts)
    out = []
    for (s, dth, co) in shapes:
        bb = (s[:, 0].min(), s[:, 1].min(), s[:, 0].max(), s[:, 1].max())
        for x in pts:
            out.append(dict(xmin=x[0] + bb[0], xmax=x[0] + bb[2], ymin=x[1] + bb[1], ymax=x[1] + bb[3], t=t, th=phi + dth, cx=x[0] + co[0], cy=x[1] + co[1]))
    return out, a, c


class Band:
    def __init__(self, inst, d6, t, b):
        self.t, self.b = t, b
        Pv = np.array(d6[t]['centered_vertices'])
        pcs, a, c = band_pieces(Pv, b, inst, t)
        y0 = min(p['ymin'] for p in pcs)
        # pieces fully inside the strip: need the whole band set; mark first-complete region by x-origin = min xmin over pieces with xmin>=0 in ALL rows
        pcs = [p for p in pcs if p['xmin'] >= 0]
        x0 = min(p['xmin'] for p in pcs)
        for p in pcs: p['cx'] -= x0; p['xmin'] -= x0; p['xmax'] -= x0; p['cy'] -= y0; p['ymin'] -= y0; p['ymax'] -= y0
        # drop pieces not in the genuine band rows: pts generated rows 0..m-1 already
        pcs.sort(key=lambda p: p['xmax'])
        self.pcs = pcs
        self.H = max(p['ymax'] for p in pcs)
        self.rate = b['rate']
        self.inst = inst

    def cut(self, length):
        return [p for p in self.pcs if p['xmax'] <= length]


def solve_sections(inst, d6, ltypes, n, kappa=1.0):
    q = {t: inst.pieces[t].quantity for t in ltypes}
    Ls = 1500.0
    for _ in range(2):
        Ll, cfg = lp_length(inst, d6, ltypes, q, 0, Lsec=Ls, kappa=kappa)
        Ls = max(500.0, sum(x * x for x, _ in cfg) / sum(x for x, _ in cfg) * n)
    secs = []
    for x, sel in cfg:
        bands = [Band(inst, d6, t, b) for (t, h, rate, b) in sel]
        secs.append(dict(len=x * n, bands=bands))
    need = {t: n * q[t] for t in ltypes}
    for it in range(60):
        cnt = {t: 0 for t in ltypes}
        for s in secs:
            for bd in s['bands']: cnt[bd.t] += len(bd.cut(s['len']))
        defi = {t: need[t] - cnt[t] for t in ltypes if cnt[t] < need[t]}
        if not defi: break
        t = max(defi, key=lambda u: defi[u])
        # extend the section with highest rate for t
        best = max(secs, key=lambda s: sum(bd.rate for bd in s['bands'] if bd.t == t))
        r = sum(bd.rate for bd in best['bands'] if bd.t == t)
        best['len'] += max(30.0, defi[t] / r * 0.6)
    return secs, need


def build_band_part(inst, d6, ltypes, n, order='desc', kappa=1.0):
    secs, need = solve_sections(inst, d6, ltypes, n, kappa)
    secs = [s for s in secs if s['len'] > 1]
    # realise pieces, delete surplus (rightmost pieces of surplus types)
    allp = []   # (sec idx, band idx, piece)
    for si, s in enumerate(secs):
        for bi, bd in enumerate(s['bands']):
            for p in bd.cut(s['len']): allp.append((si, bi, p))
    drop = set()
    for t in ltypes:
        pl = [(si, bi, p) for (si, bi, p) in allp if p['t'] == t]
        ex = len(pl) - need[t]
        if ex > 0:
            pl.sort(key=lambda z: -z[2]['xmax'])   # within-section x; prefer deleting from the band end
            for z in pl[:ex]: drop.add(id(z[2]))
    placed, polys, info = [], [], []
    x_end = 0.0
    secs.sort(key=lambda s: -s['len'])
    for si0, s in enumerate(secs):
        si = si0
        # stack bands: sort bands by height descending (big first at bottom)
        stack_polys, stack_pcs = [], []
        ytop = 0.0
        for bd in sorted(s['bands'], key=lambda b: -b.H):
            pcs = [dict(p) for p in bd.cut(s['len']) if id(p) not in drop]
            # NOTE ids differ from copies: recompute drop by identity before copying
            if not pcs: continue
            bp = [poly_of(inst, p) for p in pcs]
            if stack_polys:
                # place bottom of band above current top, then slide down
                dy0 = ytop + 1.5 - min(q.bounds[1] for q in bp)
                bp = [shapely.affinity.translate(q, 0, dy0) for q in bp]
                for p in pcs: p['cy'] += dy0
                d = slide_left([SW(q) for q in stack_polys], [SW(q) for q in bp])
                bp = [shapely.affinity.translate(q, 0, d) for q in bp]
                for p in pcs: p['cy'] += d
            stack_polys += bp; stack_pcs += pcs
            ytop = max(q.bounds[3] for q in stack_polys)
        if not stack_polys: continue
        s['height'] = ytop
        dx = slide_left(polys, stack_polys)
        for p in stack_pcs: p['cx'] += dx
        stack_polys = [shapely.affinity.translate(q, dx, 0) for q in stack_polys]
        lo = min(q.bounds[0] for q in stack_polys); hi = max(q.bounds[2] for q in stack_polys)
        info.append(dict(len=s['len'], x0=lo, x1=hi, height=ytop, bands=[(bd.t, bd.b['m'], round(bd.H)) for bd in s['bands']],
                         seam_gain=(x_end - lo) if x_end else 0.0, area=sum(inst.pieces[p['t']].area for p in stack_pcs)))
        placed += stack_pcs; polys += stack_polys; x_end = max(x_end, hi)
    return placed, polys, x_end, info, need


def compose_band(sname, n, T=60, share_min=0.03, ltypes=None, outdir=None, blk_cache_dir=None, write=None, kappa=1.0):
    outdir = outdir or ROOT + '/.claude/worktrees/v3-d7/results/bench/v3_d7/blk'
    inst, d6 = load_types(sname); A = inst.A_set
    if ltypes is None:
        ltypes = [t.index for t in inst.pieces if t.index in d6 and d6[t.index]['double'] and t.area * t.quantity / A >= share_min]
    small = [t.index for t in inst.pieces if t.index not in ltypes]
    placed, polys, x_end, info, need = build_band_part(inst, d6, ltypes, n, kappa=kappa)
    ws = 0.0
    if small:
        sp = blk_strip(inst, sname, small, n, T, outdir)
        sp_polys = [poly_of(inst, p) for p in sp]
        dx = slide_left(polys, sp_polys)
        for p in sp: p['cx'] += dx
        sp_polys = [shapely.affinity.translate(q, dx, 0) for q in sp_polys]
        ws = max(q.bounds[2] for q in sp_polys) - min(q.bounds[0] for q in sp_polys)
        placed += sp; polys += sp_polys
    length = max(q.bounds[2] for q in polys); ymax = max(q.bounds[3] for q in polys); ymin = min(q.bounds[1] for q in polys)
    a_small = sum(inst.pieces[t].area * n * inst.pieces[t].quantity for t in small)
    stats = dict(n=n, length=length, x_band=x_end, w_strip=ws, strip_dens=(a_small / (ws * H) if ws else None), ymax=ymax, ymin=ymin, sections=info)
    sol = to_solution(inst, placed, n)
    res = None
    if write and length <= 6000 and ymax <= 1500 and ymin >= 0:
        res = write_and_validate(inst, sol, write)
    return inst, sol, stats, res
