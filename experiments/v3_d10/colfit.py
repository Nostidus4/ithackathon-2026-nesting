"""Wall-fitted column patterns: for one piece type, columns of m stacked copies exactly inside height W,
alternating column A (angle th) and column B (angle th+180, y-shift s). Density = 2*m*area/((d1+d2)*W).
Usage: colfit.py set_id [min_share]"""
import json, math, sys
from shapely.geometry import Polygon
from shapely import affinity
from shapely.ops import unary_union

W = 1500.0
GAP = 1.002


def first_contact(a, b, lo_dir, step=4.0):
    """smallest shift t>=0 along lo_dir (unit vec) such that dist(a, b+t*dir) >= GAP, approached from far."""
    ax0, ay0, ax1, ay1 = a.bounds
    bx0, by0, bx1, by1 = b.bounds
    if lo_dir == 'x':
        far = ax1 - bx0 + GAP + 1
        mk = lambda t: affinity.translate(b, t, 0)
    else:
        far = ay1 - by0 + GAP + 1
        mk = lambda t: affinity.translate(b, 0, t)
    t = far
    while t - step > -1e9:
        if a.distance(mk(t - step)) >= GAP:
            t -= step
            if t < far - 3000:
                break
        else:
            break
    lo, hi = t - step, t
    for _ in range(12):
        mid = (lo + hi) / 2
        if a.distance(mk(mid)) >= GAP:
            hi = mid
        else:
            lo = mid
    return hi


def column(p, th):
    q = affinity.rotate(p, th, origin='centroid')
    x0, y0, x1, y1 = q.bounds
    q = affinity.translate(q, -x0, -y0)
    h = y1 - y0
    if h > W:
        return None
    py = first_contact(q, q, 'y')  # vertical pitch
    m = int((W - h) // py) + 1
    col = unary_union([affinity.translate(q, 0, i * py) for i in range(m)])
    return col, m, h + (m - 1) * py


def best_for_piece(p, angles, nshift=7):
    A = p.area
    best = (0, None)
    for th in angles:
        ca = column(p, th)
        if ca is None:
            continue
        colA, m, HA = ca
        # single orientation
        d = first_contact(colA, colA, 'x')
        rho = m * A / (d * W)
        if rho > best[0]:
            best = (rho, dict(th=th, m=m, kind='single', pitch=d, H=HA))
        cb = column(p, th + 180)
        colB, mB, HB = cb
        for k in range(nshift):
            sA = (W - HA) * 0.0
            sB = (W - HB) * k / max(1, nshift - 1)
            B = affinity.translate(colB, 0, sB)
            d1 = first_contact(colA, B, 'x')
            d2 = first_contact(B, colA, 'x')
            rho = (m + mB) * A / ((d1 + d2) * W)
            if rho > best[0]:
                best = (rho, dict(th=th, m=m, kind='pair', pitch=d1 + d2, H=HA, sB=round(sB, 1)))
    return best


def main():
    sid = sys.argv[1]
    min_share = float(sys.argv[2]) if len(sys.argv) > 2 else 0.03
    d = json.load(open(f'/Users/mac/Documents/ITHackathon/data/official_repo/train/{sid}.json'))
    polys = [(pc['id'], pc['quantity'], Polygon(pc['vertices'])) for pc in d['pieces']]
    Akit = sum(q * p.area for _, q, p in polys)
    tot = 0
    acc = 0
    for pid, q, p in polys:
        share = q * p.area / Akit
        if share < min_share:
            continue
        # coarse angles + min-bbox aligned angles
        mrr = p.minimum_rotated_rectangle
        xs, ys = mrr.exterior.coords.xy
        base = math.degrees(math.atan2(ys[1] - ys[0], xs[1] - xs[0]))
        angles = sorted({round((-base + k * 90 + dth) % 180, 2) for k in range(2) for dth in (-6, -4, -2, -1, 0, 1, 2, 4, 6)} | {float(a) for a in range(0, 180, 15)})
        rho, info = best_for_piece(p, angles)
        x0, y0, x1, y1 = p.bounds
        print(f'{sid} {pid} q={q} share={share:.3f} bbox={x1-x0:.0f}x{y1-y0:.0f} rho_col={rho:.3f} {info}', flush=True)
        tot += share
        acc += share / rho
    rem = 1 - tot
    for r in (0.80, 0.836):
        print(f'{sid} big_share={tot:.3f} rho_big={tot/acc:.3f}  overall(rem@{r})={1/(acc+rem/r):.3f}', flush=True)


main()
