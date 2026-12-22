import json, glob, math, numpy as np
D6 = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6/results/bench/v3_d6/types/'
SETS = ['set_000041','set_000159','set_000278','set_000408','set_000513','set_000595','set_000621','set_000705','set_000720','set_000883']
H = 1500.0

def load_types(minshare=0.03):
    out = []
    for s in SETS:
        for f in sorted(glob.glob(D6 + f'v3d1_{s}_t*.json')):
            r = json.load(open(f))
            if r['share'] >= minshare and r['double']:
                r['lat'] = max(r['double'], key=lambda l: l['dens'])
                out.append(r)
    return out

def rot(phi):
    c, s = math.cos(phi), math.sin(phi)
    return np.array([[c, -s], [s, c]])

def shapes(r, phi):
    """rotated pieces: list of (vertex arrays) for P and Q (180 partner, offset t); lattice vectors rotated."""
    lat = r['lat']; Pv = np.array(r['centered_vertices']); R = rot(phi)
    v1 = R @ np.array(lat['v1']); v2 = R @ np.array(lat['v2'])
    sh = [Pv @ R.T, (-Pv + np.array(lat['t'])) @ R.T]
    return v1, v2, sh

def count(r, phi, Lx, Ly, m=12, offs=None, ret_pts=False, v=None):
    """best offset count of whole pieces in [0,Lx]x[0,Ly] for pattern rotated by phi. Exact (axis-aligned rect => bbox)."""
    v1, v2, sh = shapes(r, phi)
    bb = [(s[:,0].min(), s[:,1].min(), s[:,0].max(), s[:,1].max()) for s in sh]
    M = np.array([v1, v2]).T; Mi = np.linalg.inv(M)
    xl = min(-b[0] for b in bb); xh = max(Lx-b[2] for b in bb); yl = min(-b[1] for b in bb); yh = max(Ly-b[3] for b in bb)
    if xh < xl or yh < yl: pass
    cs = np.array([[xl-1,yl-1],[xl-1,yh+1],[xh+1,yl-1],[xh+1,yh+1]]) @ Mi.T
    i0,i1 = int(np.floor(cs[:,0].min()))-1, int(np.ceil(cs[:,0].max()))+1
    j0,j1 = int(np.floor(cs[:,1].min()))-1, int(np.ceil(cs[:,1].max()))+1
    I,J = np.meshgrid(np.arange(i0,i1+1), np.arange(j0,j1+1))
    pts = I.ravel()[:,None]*v1 + J.ravel()[:,None]*v2
    if offs is None:
        g = (np.arange(m)+0.5)/m
        al,be = np.meshgrid(g,g)
        offs = al.ravel()[:,None]*v1 + be.ravel()[:,None]*v2
    X = pts[None] + offs[:,None]
    tot = np.zeros(len(offs), int)
    for b in bb:
        ok = (X[...,0]+b[0]>=0)&(X[...,1]+b[1]>=0)&(X[...,0]+b[2]<=Lx)&(X[...,1]+b[3]<=Ly)
        tot += ok.sum(1)
    k = int(np.argmax(tot))
    if ret_pts: return int(tot[k]), offs[k], pts
    return int(tot[k]), offs[k]
