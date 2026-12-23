"""D16: per-type rotation maps. usage: strat.py OUTDIR  -> OUTDIR/<strategy>.json  ({set:{piece_id: [angles]|'free'}})"""
import json, math, sys, os
import numpy as np
from shapely.geometry import Polygon
from shapely import affinity
TRAIN = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
SETS = ['set_000583','set_000720','set_000888','set_000287','set_000408','set_000278','set_000445','set_000101']
H = 1500.0

def load(s):
    d = json.load(open(f'{TRAIN}/{s}.json'))
    types = []
    for p in d['pieces']:
        poly = Polygon(p['vertices'])
        types.append(dict(id=p['id'], q=p['quantity'], poly=poly, area=poly.area))
    a_set = sum(t['q'] * t['area'] for t in types)
    for t in types: t['share'] = t['q'] * t['area'] / a_set
    return types

def long_axis(poly):
    """angle (deg, [0,180)) of the long side of the min-rotated rectangle, in the input frame."""
    r = poly.minimum_rotated_rectangle
    c = list(r.exterior.coords)[:4]
    e = [(c[(i+1)%4][0]-c[i][0], c[(i+1)%4][1]-c[i][1]) for i in range(2)]
    v = max(e, key=lambda x: math.hypot(*x))
    return math.degrees(math.atan2(v[1], v[0])) % 180

def height_at(poly, a):
    r = affinity.rotate(poly, a, origin='centroid')
    b = r.bounds
    return b[3] - b[1]

def norm(x): return round(x % 360.0, 3)

def tilt_pick(poly, a0, sign_set):
    best = None
    for t in sign_set:
        h = height_at(poly, a0 + t)
        m = int(H // h)
        if m < 1: continue
        waste = (H - m * h) / H
        key = (round(waste, 4), abs(t))
        if best is None or key < best[0]: best = (key, t, h, m)
    return best

def build(types, strat, thr):
    m = {}
    for t in types:
        if t['share'] < thr: continue
        a = long_axis(t['poly'])
        v = 90 - a           # long axis -> +y
        if strat == 'S1': ang = [v, v + 180]
        elif strat == 'S2': ang = [v + 90, v + 270]
        elif strat == 'S3': ang = [v + 90 * i for i in range(4)]
        elif strat == 'S5': ang = [v + d + o for d in (-10, -5, 0, 5, 10) for o in (0, 180)]
        elif strat in ('S4', 'S4m'):
            b = tilt_pick(t['poly'], v, list(range(-30, 31)))
            if b is None: ang = [v, v + 180]
            else:
                tt = b[1]
                ang = [v + tt, v + tt + 180]
                if strat == 'S4m': ang += [v - tt, v - tt + 180]
        elif strat == 'S6':   # 3 upright rows (longest types, L>=400 upright, +-5 tilt) + shorter large types lying
            r = t['poly'].minimum_rotated_rectangle.exterior.coords
            L = max(math.dist(r[0], r[1]), math.dist(r[1], r[2]))
            if L >= 400: ang = [v + d + o for d in (-5, 0, 5) for o in (0, 180)]
            else: ang = [v + 90, v + 270]
        elif strat == 'S7':   # 4 upright rows: every large type upright, per-type tilt from S4 height-fit but |t|<=8
            b = tilt_pick(t['poly'], v, list(range(-8, 9)))
            tt = b[1] if b else 0
            ang = [v + tt, v + tt + 180, v - tt, v - tt + 180]
        else: raise ValueError(strat)
        m[t['id']] = sorted({norm(x) for x in ang})
    return m

if __name__ == '__main__':
    out = sys.argv[1]; os.makedirs(out, exist_ok=True)
    allt = {s: load(s) for s in SETS}
    for strat in ['S1', 'S2', 'S3', 'S4', 'S4m', 'S5', 'S6', 'S7']:
        for thr, tag in ((0.05, ''), (0.03, '_t3')):
            mp = {s: build(allt[s], strat, thr) for s in SETS}
            json.dump(mp, open(f'{out}/{strat}{tag}.json', 'w'))
    for s in SETS:
        ts = allt[s]
        big = [(t['id'], round(t['share'], 3), round(long_axis(t['poly']), 1), round(t['poly'].area)) for t in ts if t['share'] >= 0.03]
        print(s, len(ts), 'types', 'large(>=3%):', big)
