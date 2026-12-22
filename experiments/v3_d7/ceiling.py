"""Band ceiling: for each lattice type, density of an m-row band (lattice vector a along x) in the 1500 height.
rho_band(m) = m*nper*A / (|a| * H(m)),  H(m) = (m-1)*cell/|a| + E  (E = y-extent of the pieces of one row incl. both cell shapes)."""
import sys, json, math, glob
import numpy as np
sys.path.insert(0, '.')
from composer import *
GAPY = 1.0


def band_table(Pv, A, lat, Hmax=H):
    """returns list of dict(m, H, rho, a, phi, nper, row_dy, E)"""
    out = []
    nper = 2 if 't' in lat else 1
    v1, v2 = np.array(lat['v1']), np.array(lat['v2'])
    for name, a in (('v1', v1), ('v2', v2), ('v1-v2', v1 - v2), ('v1+v2', v1 + v2)):
        for flip in (0, math.pi):
            phi = -math.atan2(a[1], a[0]) + flip
            Rm = rotm(phi)
            sh = lat_shapes(Pv, lat, Rm)
            ys = np.concatenate([s[0][:, 1] + (co[1]) * 0 for s, _, co in sh]) if False else None
            # shape-2 vertices already include t (rotated) -> in lat_shapes the vertex array contains the offset
            ymin = min(s[:, 1].min() for s, _, _ in sh); ymax = max(s[:, 1].max() for s, _, _ in sh)
            E = ymax - ymin
            al = np.hypot(*a)
            dy = lat['cell'] / al
            for m in range(1, 60):
                Hm = (m - 1) * dy + E
                if Hm > Hmax: break
                out.append(dict(m=m, H=Hm, rho=m * nper * A / (al * (Hm + GAPY)), rate=m * nper / al, lat=lat, a=name, flip=flip, phi=phi, nper=nper, dy=dy, E=E, alen=al))
    return out


def best_band(Pv, A, lats, Hmax=H):
    best = None
    for lat in lats:
        for r in band_table(Pv, A, lat, Hmax):
            if best is None or r['rho'] > best['rho']: best = dict(r, cell=lat['cell'], dens=lat['dens'])
    return best


if __name__ == '__main__':
    base = {r['set']: r for r in json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))['baseline']}
    SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
    RHO_SMALL = 0.80
    res = []
    for s in SETS:
        inst, d6 = load_types(s); A = inst.A_set
        tot_area_over_rho = 0.0; rows = []
        for t in inst.pieces:
            ak = t.area * t.quantity
            if t.index in d6 and d6[t.index]['double'] and ak / A >= 0.03:
                r = d6[t.index]
                Pv = np.array(r['centered_vertices'])
                lats = [dict(l, cell=l['cell']) for l in r['double']] + [dict(l, cell=l['cell']) for l in r['single']]
                b = best_band(Pv, r['area'], lats)
                rho = b['rho'] if b else 0.0
                rho = max(rho, RHO_SMALL) if False else rho
                rows.append((t.index, round(ak / A, 3), round(b['dens'], 3) if b else None, round(rho, 3), b['m'] if b else None, round(b['H']) if b else None, b['a'] if b else None))
            else:
                rho = RHO_SMALL; rows.append((t.index, round(ak / A, 3), None, rho, None, None, 'small'))
            tot_area_over_rho += ak / rho
        ceil = A / (tot_area_over_rho)    # util ceiling (infinite length, perfect height fill)
        res.append((s, base[s]['util'], ceil))
        print(s, 'base util %.3f' % base[s]['util'], 'ceiling %.3f' % ceil)
        for r in rows: print('    type %d share %.3f lat_inf %s band_rho %s m %s H %s a %s' % r)
    print('mean base %.4f mean ceiling %.4f' % (np.mean([r[1] for r in res]), np.mean([r[2] for r in res])))
