import json, math, os
from shapely.geometry import Polygon
ROOT = '/Users/mac/Documents/ITHackathon'
TRAIN = ROOT + '/data/official_repo/train'
BASE = ROOT + '/results/bench/dev200/s0/new'
OUT = os.path.dirname(os.path.abspath(__file__)) + '/../../results/bench/v3_d12'
L, W = 6000.0, 1500.0

def load_inst(s):
    d = json.load(open(f'{TRAIN}/{s}.json'))
    return [(p['id'], p['quantity'], Polygon(p['vertices'])) for p in d['pieces']]

def dev50():
    d = json.load(open(ROOT + '/results/dataset_analysis/dev50.json'))
    return d['sets'], {r['set']: r for r in d['baseline']}

def convexity(pcs):
    return sum(q * p.area for _, q, p in pcs) / sum(q * p.convex_hull.area for _, q, p in pcs)

def mrr_dims(poly):
    r = poly.minimum_rotated_rectangle
    c = list(r.exterior.coords)
    a = math.dist(c[0], c[1]); b = math.dist(c[1], c[2])
    return max(a, b), min(a, b)

def load_layout(path):
    return json.load(open(path))['placements']

def layout_polys(path):
    return [(pl['set_id'], pl['piece_id'], Polygon(pl['vertices'])) for pl in load_layout(path)]
