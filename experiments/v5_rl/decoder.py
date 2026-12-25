"""Raster bottom-left-fill decoder for strip nesting (height 1500, gap 1 mm).
Grid cell = C mm. Placed pieces rasterised centre-inside; moving piece mask = polygon buffered by GAP.
"""
import json, math, numpy as np, shapely
from shapely.geometry import Polygon
from shapely import affinity
from scipy.signal import fftconvolve

DATA = '/Users/mac/Documents/ITHackathon/data/official_repo/train/set_%s.json'
H = 1500.0
GAP = 1.0
ANG8 = [0, 45, 90, 135, 180, 225, 270, 315]


class Inst:
    def __init__(self, sid, k=2, C=2.0):
        d = json.load(open(DATA % sid))
        self.sid, self.C, self.k = sid, C, k
        self.types = []   # polygons
        self.items = []   # type index per piece instance
        for i, p in enumerate(d['pieces']):
            poly = Polygon(p['vertices']).buffer(0).simplify(0.15)
            self.types.append(poly)
            self.items += [i] * (p['quantity'] * k)
        self.n = len(self.items)
        self.area = np.array([self.types[t].area for t in self.items])
        self.total_area = self.area.sum()
        self.angles = []
        for poly in self.types:
            mrr = poly.minimum_rotated_rectangle
            xs = list(mrr.exterior.coords)
            e = max(((xs[i], xs[i + 1]) for i in range(4)),
                    key=lambda s: math.dist(s[0], s[1]))
            a = math.degrees(math.atan2(e[1][1] - e[0][1], e[1][0] - e[0][0]))
            self.angles.append(sorted(set(ANG8 + [round((-a) % 360, 3), round((90 - a) % 360, 3)])))
        self._cache = {}

    def raster(self, t, ang):
        key = (t, ang)
        if key in self._cache:
            return self._cache[key]
        C = self.C
        poly = affinity.rotate(self.types[t], ang, origin=(0, 0))
        x0, y0, x1, y1 = poly.bounds
        poly = affinity.translate(poly, -x0, -y0)
        w, h = x1 - x0, y1 - y0
        P = int(math.ceil(GAP / C)) + 1  # padding cells
        nx, ny = int(math.ceil(w / C)) + 2 * P, int(math.ceil(h / C)) + 2 * P
        gx0 = (np.arange(nx) - P) * C
        gy0 = (np.arange(ny) - P) * C
        X0, Y0 = np.meshgrid(gx0, gy0, indexing='ij')
        boxes = shapely.box(X0, Y0, X0 + C, Y0 + C)
        true = shapely.intersects(poly, boxes)
        mask = shapely.intersects(poly.buffer(GAP, 4), boxes)
        r = dict(true=true.astype(np.float32), mask=mask.astype(np.float32), P=P,
                 w=w, h=h, nx=nx, ny=ny, poly0=poly)
        # y-feasible range for offsets: true bbox inside [0,H]
        self._cache[key] = r
        return r


def decode(inst, order, angs, rot_mode='given', Wcap=None):
    """order: list of item idx; angs: dict item-> angle (rot_mode given) or list of candidate angles
    (rot_mode best). Returns width(mm) (max x of true cells), placements list (item, ang, tx, ty) in mm."""
    C = inst.C
    ny = int(math.ceil(H / C))
    if Wcap is None:
        Wcap = 2.2 * inst.total_area / H + 400
    nxg = int(Wcap / C) + 40
    pad = int(math.ceil(GAP / C)) + 2
    O = np.zeros((nxg + 2 * pad, ny + 2 * pad), np.float32)  # [x,y], origin shifted by pad
    ext = 0  # max x cell used (+1)
    places = []
    for it in order:
        t = inst.items[it]
        cands = [angs[it]] if rot_mode == 'given' else angs
        best = None
        for ang in cands:
            r = inst.raster(t, ang)
            mx, my = r['mask'].shape
            P = r['P']
            # offsets ox,oy: mask cell (0,0) at O index (ox,oy) minus... O index = grid cell + pad
            # true piece occupies mask idx [P, P+w/C) so true bbox min cell = ox+P
            # region of O to search
            xhi = min(O.shape[0], ext + pad + mx + 2)
            reg = O[:xhi]
            if reg.shape[0] < mx:
                reg = O[:mx]
            res = fftconvolve(reg, r['mask'][::-1, ::-1], mode='valid')
            # valid offsets: oy such that true bbox within [0,H]: oy+P >= pad, true top <= pad+ny
            # true height cells th = ceil(h/C): oy+P+th <= pad+ny
            th = int(math.ceil(r['h'] / C))
            oy_lo = pad - P
            oy_hi = pad + ny - P - th
            ox_lo = pad - P
            if oy_hi < oy_lo:
                continue
            sub = res[ox_lo:, oy_lo:oy_hi + 1]
            if sub.size == 0:
                continue
            feas = sub < 0.5
            cols = np.where(feas.any(axis=1))[0]
            if len(cols) == 0:
                if reg.shape[0] < O.shape[0]:
                    res = fftconvolve(O, r['mask'][::-1, ::-1], mode='valid')
                    sub = res[ox_lo:, oy_lo:oy_hi + 1]
                    feas = sub < 0.5
                    cols = np.where(feas.any(axis=1))[0]
                if len(cols) == 0:
                    continue
            cx = cols[0]
            cy = np.where(feas[cx])[0][0]
            ox, oy = cx + ox_lo, cy + oy_lo
            right = ox + P + int(math.ceil(r['w'] / C))
            key = (right, ox, oy)
            if best is None or key < best[0]:
                best = (key, ang, ox, oy, r)
        if best is None:
            return None, places
        _, ang, ox, oy, r = best
        mx, my = r['true'].shape
        O[ox:ox + mx, oy:oy + my] = np.maximum(O[ox:ox + mx, oy:oy + my], r['true'])
        ext = max(ext, ox + mx - pad)
        tx = (ox + r['P'] - pad) * C
        ty = (oy + r['P'] - pad) * C
        places.append((it, ang, tx, ty))
    # width: max true x of cells
    occ = np.where(O.any(axis=1))[0]
    width = (occ[-1] + 1 - pad) * C
    return float(width), places


def verify(inst, places):
    """Exact geometry: returns (max_x, min pairwise distance, n_overlap, out_of_strip)."""
    polys = []
    for it, ang, tx, ty in places:
        r = inst.raster(inst.items[it], ang)
        polys.append(affinity.translate(r['poly0'], tx, ty))
    from shapely.strtree import STRtree
    tree = STRtree(polys)
    mind = 1e9
    nov = 0
    for i, p in enumerate(polys):
        for j in tree.query(p.buffer(3 * GAP)):
            if j <= i:
                continue
            d = p.distance(polys[j])
            mind = min(mind, d)
            if d < GAP - 1e-6:
                nov += 1
    mx = max(p.bounds[2] for p in polys)
    out = sum(1 for p in polys if p.bounds[1] < -1e-6 or p.bounds[3] > H + 1e-6)
    return mx, mind, nov, out


if __name__ == '__main__':
    import sys, time
    inst = Inst(sys.argv[1], C=float(sys.argv[2]))
    order = sorted(range(inst.n), key=lambda i: -inst.area[i])
    t = time.time()
    w, pl = decode(inst, order, inst.angles and {i: 0 for i in order}, 'given')
    print(w, time.time() - t, verify(inst, pl))
    t = time.time()
    w, pl = decode(inst, order, {i: inst.angles[inst.items[i]] for i in order}, 'best')
    print(w, time.time() - t, verify(inst, pl))
