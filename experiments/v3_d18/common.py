"""D18 common: instance loading, large-type selection, temp large-only instances."""
import json, math, os
import numpy as np
from shapely.geometry import Polygon
TRAIN = '/Users/mac/Documents/ITHackathon/data/official_repo/train'
H = 1500.0
SETS = "000583 000720 000888 000287 000408 000278 000445 000101".split()

def load(s):
    return json.load(open(f'{TRAIN}/set_{s}.json'))

MINLONG = float(os.environ.get('D18_MINLONG', '0'))   # >0: "panel" mode, also treat types with long side >= MINLONG as large

def long_side(g):
    mr = g.minimum_rotated_rectangle.exterior.coords
    return max(math.dist(mr[0], mr[1]), math.dist(mr[1], mr[2]))

def large_types(inst, thr=0.05):
    P = [Polygon(p['vertices']) for p in inst['pieces']]
    A = sum(p['quantity'] * g.area for p, g in zip(inst['pieces'], P))
    return [i for i, g in enumerate(P) if g.area / A >= thr or (MINLONG > 0 and long_side(g) >= MINLONG and g.area / A >= 0.01)], A

def write_large_instance(s):
    inst = load(s)
    lt, _ = large_types(inst)
    d = dict(L=inst['L'], W=inst['W'], pieces=[inst['pieces'][i] for i in lt])
    name = f'd18lg_{s}'
    json.dump(d, open(f'{TRAIN}/{name}.json', 'w'))
    return name, lt
