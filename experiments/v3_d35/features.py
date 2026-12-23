"""D35: cheap pre-compaction structural features of each raw plan. Single thread."""
import os
os.environ.setdefault('OMP_NUM_THREADS', '1'); os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
import json, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
from shapely.geometry import Polygon
from shapely.strtree import STRtree
R = '/Users/mac/Documents/ITHackathon'; OUT = R + '/results/bench/v3_d35'
RES = 2.0; W = 1500.0

def feats(path, ex):
    pl = json.load(open(path))['placements']
    polys = [Polygon(p['vertices']) for p in pl]
    X = max(p.bounds[2] for p in polys)
    # contact pairs
    tree = STRtree(polys); c15 = c3 = 0; gaps = []
    for i, p in enumerate(polys):
        for j in tree.query(p.buffer(3.0)):
            if j <= i: continue
            d = p.distance(polys[j])
            if d <= 1.5: c15 += 1
            if d <= 3.0: c3 += 1
    # raster
    nx, ny = int(np.ceil(X / RES)) + 1, int(W / RES)
    occ = np.zeros((ny, nx), bool)
    for p in polys:
        im = Image.new('1', (nx, ny), 0)
        ImageDraw.Draw(im).polygon([(x / RES - .5, y / RES - .5) for x, y in p.exterior.coords], fill=1)
        occ |= np.array(im, bool)
    free = ~occ
    # void share by inscribed-disc width (0.5 mm gap band ignored), classes as in D28 loss decomposition
    dt = ndimage.distance_transform_edt(np.pad(free, 1, constant_values=False))[1:-1, 1:-1] * RES
    def opened(d):  # union of discs of diameter d inside free space
        core = dt >= d / 2
        return ndimage.distance_transform_edt(~core) * RES < d / 2 if core.any() else np.zeros_like(free)
    wide = opened(40.0) & free; med = opened(10.0) & free & ~wide
    A = free.sum()
    # column void profile -> seams
    v = free.mean(axis=0)
    sm = ndimage.uniform_filter1d(v, size=int(25 / RES))
    from scipy.signal import find_peaks
    pk, _ = find_peaks(sm, prominence=0.10, distance=int(50 / RES))
    keep = [int(i) for i in pk if 100 / RES < i < nx - 100 / RES]
    seam_gap = float(sum(sm[i] * W for i in keep))  # mm of void length across seam lines
    # horizontal free runs between pieces (exclude run touching left wall or the right edge)
    runs = []
    for r in range(ny):
        row = free[r]; d = np.diff(np.concatenate([[0], row.astype(np.int8), [0]]))
        s = np.where(d == 1)[0]; e = np.where(d == -1)[0]
        for a, b in zip(s, e):
            if a == 0 or b >= nx: continue
            runs.append((b - a) * RES)
    runs = np.array(runs) if runs else np.zeros(1)
    touch = sum(1 for p in polys if p.bounds[2] >= X - 1.5)
    return dict(n_pieces=len(polys), X=float(X), contacts_1_5=c15, contacts_3=c3,
                void_share=float(A / (nx * ny)), med_share=float(med.sum() / A), wide_share=float(wide.sum() / A),
                n_seams=len(keep), seam_gap_mm=seam_gap, mean_run_mm=float(runs.mean()), mean_run_lt20=float(runs[runs < 20].mean()) if (runs < 20).any() else 0.0,
                touch_right=touch)

if __name__ == '__main__':
    P = json.load(open(OUT + '/plans.json')); res = {}
    for p in P:
        res[p['tag']] = feats(p['path'], p['ex']); print(p['tag'], res[p['tag']], flush=True)
    json.dump(res, open(OUT + '/features.json', 'w'), indent=1)
