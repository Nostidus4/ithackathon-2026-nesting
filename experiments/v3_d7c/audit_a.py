import sys, json, random, numpy as np, shapely
from shapely.geometry import Polygon
from shapely import affinity
from common import *
sel = [('set_000408',3),('set_000408',1),('set_000278',10),('set_000513',6),('set_000595',2)]
types = {(r['set'],r['type']): r for r in load_types(0.0)}
for key in sel:
    r = types[key]; lat = r['lat']; A = r['area']; Pv = np.array(r['centered_vertices'])
    # (i) density in a big window, best offset, phi=0 (any phi ok); also several windows
    for L in (6000, 12000):
        n, off = count(r, 0.0, L, L, m=8)
        print(key, 'window', L, 'n', n, 'dens', round(n*A/(L*L),4), 'inf', round(lat['dens'],4), 'cell', round(lat['cell'],1), 'A', round(A,1))
    # (ii) validity with original polygons, around the origin
    P = Polygon(Pv); Q = affinity.translate(affinity.rotate(P, 180, origin=(0,0)), *lat['t'])
    v1, v2 = np.array(lat['v1']), np.array(lat['v2'])
    pcs = []
    for i in range(-6, 7):
        for j in range(-6, 7):
            o = i*v1 + j*v2
            pcs += [affinity.translate(P, *o), affinity.translate(Q, *o)]
    tree = shapely.STRtree(pcs); md = 1e9; cnt = 0; pairs = 0
    # centre region only (avoid truncated-edge irrelevance: min over all pairs is fine, pairs exist regardless)
    for a, g in enumerate(pcs):
        for b in tree.query(g.buffer(3)):
            if b > a:
                d = g.distance(pcs[b]); md = min(md, d); pairs += 1
    # also area of cell check: |v1 x v2| vs 2A/dens
    cell = abs(v1[0]*v2[1]-v1[1]*v2[0])
    print('   validity: pairs', pairs, 'min_dist', round(md,4), 'cell_cross', round(cell,1), 'dens_from_cross', round(2*A/cell,4), 'pieces', len(pcs))
