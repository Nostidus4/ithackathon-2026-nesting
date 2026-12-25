"""V4 three offline checks (single thread). B: void vs normalised position inside block copies; C: score-definition audit.
Only aggregate numbers are written. usage: python three_checks.py [B|C|all]"""
import os, sys, json, csv, math, glob
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import hetero_blocks as H
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

R, L, W = H.R, H.L, H.W
BUN = H.BUN
OUT = R + '/results/dataset_analysis/'
DEV50 = ('190 549 583 598 720 173 232 261 278 287 295 408 422 438 459 565 595 648 795 809 863 883 888 '
         '021 026 041 084 101 106 110 128 159 196 227 260 268 400 425 441 445 468 513 596 602 621 681 705 801 847 892').split()


def progress(fn='progress.tsv'):
    d = {}
    for ln in open(f'{BUN}/{fn}').read().split('\n')[1:]:
        f = ln.split('\t')
        if len(f) > 3: d[f[0].split('_')[1]] = (int(f[1]), f[2] == 'true', float(f[3]))
    return d


def band_set(sid, nb=10):
    inst, orig, q, area = H.load_inst(sid)
    pl = json.load(open(f'{BUN}/set_{sid}.json'))['placements']
    P = H.poses(pl, orig)
    nk = len({p['set_id'] for p in pl})
    units, cov, lvl = H.recover_auto(P, nk)
    bad, tot = H.check_copies(P, units, q, nk)
    polys = [Polygon(p['V']) for p in P]
    xmax = max(p.bounds[2] for p in polys)
    void = box(0, 0, xmax, W).difference(unary_union(polys).buffer(0.5))
    mw = void.buffer(-5).buffer(5).intersection(void)
    exact = (lvl == 0 and cov >= 0.95 and bad == 0)
    vb = np.zeros(nb); ab = np.zeros(nb); nc = 0
    for u in units:
        if u.get('tail'): continue
        for c in u['copies']:
            xs = np.concatenate([P[i]['V'][:, 0] for i in c['idx']])
            x0, x1 = xs.min(), xs.max(); w = (x1 - x0) / nb
            nc += 1
            for k in range(nb):
                b = box(x0 + k * w, 0, x0 + (k + 1) * w, W)
                vb[k] += mw.intersection(b).area; ab[k] += b.area
    return dict(sid=sid, n=nk, exact=exact, lvl=lvl, cov=cov, bad=bad, ncopies=nc, vb=vb, ab=ab)


def cmd_B():
    prog = progress(); rows = []
    for sid in sorted(prog):
        if not prog[sid][1]: continue
        r = band_set(sid); rows.append(r)
        print(sid, 'exact' if r['exact'] else 'NOT', r['ncopies'], flush=True)
    rng = np.random.default_rng(0)
    out = []
    for name, sel in (('all_exact', lambda r: r['exact']), ('dev50_exact', lambda r: r['exact'] and r['sid'][-3:] in DEV50)):
        S = [r for r in rows if sel(r) and r['ncopies'] > 0]
        V = np.array([r['vb'] for r in S]); A = np.array([r['ab'] for r in S])

        def stat(idx):
            v = V[idx].sum(0); a = A[idx].sum(0); d = v / a
            end = (v[0] + v[-1]) / (a[0] + a[-1]); inte = v[1:-1].sum() / a[1:-1].sum()
            # ceiling per set (pp of sheet) averaged over sets
            ex = (V[idx][:, 0] + V[idx][:, -1]) - inte * (A[idx][:, 0] + A[idx][:, -1])
            return d, end, inte, ex.mean() / (L * W) * 100
        d, end, inte, ceil = stat(np.arange(len(S)))
        bs = [stat(rng.integers(0, len(S), len(S))) for _ in range(2000)]
        ratio = np.array([b[1] / b[2] for b in bs]); cl = np.array([b[3] for b in bs])
        res = dict(group=name, n_sets=len(S), n_copies=sum(r['ncopies'] for r in S), end_density=end, interior_density=inte,
                   ratio=end / inte, ratio_lo=np.percentile(ratio, 2.5), ratio_hi=np.percentile(ratio, 97.5),
                   ceiling_pp=ceil, ceil_lo=np.percentile(cl, 2.5), ceil_hi=np.percentile(cl, 97.5),
                   **{f'band{k}': d[k] for k in range(10)})
        out.append(res); print(res)
    nex = sum(r['exact'] for r in rows)
    with open(OUT + 'three_checks_B_bands.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(out[0].keys())); w.writeheader(); w.writerows(out)
    with open(OUT + 'three_checks_B_sets.csv', 'w', newline='') as f:
        w = csv.writer(f); w.writerow(['set', 'n', 'exact', 'level', 'cov', 'bad', 'ncopies'] + [f'void_b{k}' for k in range(10)] + [f'area_b{k}' for k in range(10)])
        for r in rows: w.writerow([r['sid'], r['n'], int(r['exact']), r['lvl'], round(r['cov'], 3), r['bad'], r['ncopies']] + list(np.round(r['vb'], 1)) + list(np.round(r['ab'], 1)))
    print('valid sets', len(rows), 'exact', nex)


def cmd_C():
    prog = progress(); prog_old = progress('slept/progress_before_fix.tsv')
    rows = []
    for sid in sorted(prog):
        n, ok, u = prog[sid]
        if not ok: continue
        inst, orig, q, area = H.load_inst(sid)
        pl = json.load(open(f'{BUN}/set_{sid}.json'))['placements']
        polys = {}
        akit = sum(area[t] * q[t] for t in q)
        akit_i = sum(Polygon(orig[t]).buffer(0.5).area * q[t] for t in q)
        xmax = max(np.array(p['vertices'])[:, 0].max() for p in pl)
        nk = len({p['set_id'] for p in pl})
        placed = sum(Polygon(p['vertices']).area for p in pl)
        npieces_kit = sum(q.values())
        s1 = nk * akit / (L * W)
        s2 = nk * akit / (xmax * W)
        s3 = nk * akit_i / (L * W)
        s4 = placed / (L * W)
        s5 = nk * akit_i / (xmax * W)
        u_old = prog_old.get(sid, (0, False, 0))
        s6 = max(u, u_old[2] if u_old[1] else 0)
        rows.append(dict(set=sid, dev50=int(sid[-3:] in DEV50), n=nk, n_pl=len(pl), kit_pieces=npieces_kit, xmax=xmax,
                         s1=s1, s2=s2, s3=s3, s4=s4, s5=s5, s6=s6, prog_util=u))
    keys = ['s1', 's2', 's3', 's4', 's5', 's6']
    summ = []
    for g, sel in (('dev50', lambda r: r['dev50']), ('all62', lambda r: True)):
        S = [r for r in rows if sel(r)]
        summ.append(dict(group=g, n_sets=len(S), **{k: float(np.mean([r[k] for r in S])) for k in keys}))
        print(summ[-1])
    with open(OUT + 'three_checks_C_sets.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    with open(OUT + 'three_checks_C_means.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, list(summ[0].keys())); w.writeheader(); w.writerows(summ)
    print('placed!=complete kits sets:', sum(1 for r in rows if r['n_pl'] != r['n'] * r['kit_pieces']))


if __name__ == '__main__':
    m = sys.argv[1] if len(sys.argv) > 1 else 'all'
    if m in ('C', 'all'): cmd_C()
    if m in ('B', 'all'): cmd_B()
