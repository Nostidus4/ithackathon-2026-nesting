"""Per-instance upper bounds on the number of kits n (V3-R8).

Run from repo root with .venv/bin/python, single thread:
    .venv/bin/python experiments/analysis/upper_bounds.py            # all 1000 sets, writes the csv
    .venv/bin/python experiments/analysis/upper_bounds.py --stats    # prints the report tables (needs the csv)
    .venv/bin/python experiments/analysis/upper_bounds.py --esicup   # hull-density calibration on public benchmark inputs

Reads data/official_repo/train/set_*.json read-only.  Writes only
results/dataset_analysis/upper_bounds.csv (per-instance aggregates, no coordinates).

Validity classes
  VALID : B1 (gap-aware area bound), B1r (same, rounded sheet).
  HEUR  : H1 (pocket dead-area estimate), H2 (hull-density cap).  Estimates, not bounds.
"""
import csv, json, math, os, sys, re
from pathlib import Path
import numpy as np
import shapely as sh
from shapely.geometry import Polygon
from scipy import ndimage as ndi

os.environ.setdefault('OMP_NUM_THREADS', '1')
ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/official_repo/train'
D = ROOT / 'results/dataset_analysis'
OUT = D / 'upper_bounds.csv'
# validator: gap threshold is 1.0 with 1e-6 slack (research/03), border: bbox only (kas-core validate.rs).
R = 0.5 - 5e-7          # buffer radius so that open buffers are disjoint even at the validator slack
QS = 64                 # quad segments for the buffer (arc area error < 1e-3 mm2 per piece)


def load(sid):
    d = json.loads((DATA / f'{sid}.json').read_text())
    polys, q = [], []
    for p in d['pieces']:
        polys.append(Polygon(p['vertices']))
        q.append(int(p.get('quantity', p.get('count', 1))))
    return d['L'], d['W'], polys, q


def min_width(poly):
    """Minimum over all rotations of the extent = min over hull edges of max distance (rotating calipers)."""
    h = np.array(poly.convex_hull.exterior.coords)[:-1]
    best = 1e18
    for i in range(len(h)):
        e = h[(i + 1) % len(h)] - h[i]
        L = np.hypot(*e)
        if L < 1e-12:
            continue
        nrm = np.array([-e[1], e[0]]) / L
        pr = h @ nrm
        best = min(best, float(pr.max() - pr.min()))
    return float(best)


def dead_area(poly, r_open, res=1.0):
    """HEURISTIC: area of hull(P) \\ P that no disc of radius r_open can reach while staying >=1 mm from P
    (morphological opening of the free space).  Cells are res mm."""
    hull = poly.convex_hull
    if hull.area - poly.area < 10 or r_open < 1.5:
        return 0.0
    minx, miny, maxx, maxy = hull.bounds
    pad = r_open + 3
    xs = np.arange(minx - pad, maxx + pad, res) + res / 2
    ys = np.arange(miny - pad, maxy + pad, res) + res / 2
    X, Y = np.meshgrid(xs, ys)
    inP = sh.contains_xy(poly, X.ravel(), Y.ravel()).reshape(X.shape)
    inH = sh.contains_xy(hull, X.ravel(), Y.ravel()).reshape(X.shape)
    dP = ndi.distance_transform_edt(~inP) * res
    F = dP >= 1.0
    er = ndi.distance_transform_edt(F) * res >= r_open
    op = ndi.distance_transform_edt(~er) * res <= r_open
    dead = inH & F & ~op
    return float(dead.sum() * res * res)


def analyse(sid, pocket=True):
    L, W, polys, q = load(sid)
    S = L * W
    Sr = S + 2 * R * (L + W) + math.pi * R * R         # sheet (+) disc of radius R
    A = [p.area for p in polys]
    Ab = [p.buffer(R, quad_segs=QS).area for p in polys]
    Hh = [p.convex_hull.area for p in polys]
    Hb = [p.convex_hull.buffer(R, quad_segs=QS).area for p in polys]
    mw = [min_width(p) for p in polys]
    Akit = sum(a * k for a, k in zip(A, q))
    Abkit = sum(a * k for a, k in zip(Ab, q))
    Hkit = sum(a * k for a, k in zip(Hh, q))
    Hbkit = sum(a * k for a, k in zip(Hb, q))
    nB1 = math.floor(Sr / Abkit)
    row = dict(set=sid, n_types=len(polys), n_pieces=sum(q), A_kit=Akit, A_buf=Abkit, H_kit=Hkit, Hbuf_kit=Hbkit,
               n_B1=nB1, u_B1=nB1 * Akit / S, u_B1_cont=Sr / Abkit * Akit / S,
               n_B1_plain=math.floor(S / Abkit),                       # variant without the border enlargement (for comparison)
               n_B1_noGap=math.floor(S / Akit), u_noGap=math.floor(S / Akit) * Akit / S,
               minw_min=min(mw), minw_max=max(mw), maxminw_over_W=max(mw) / W,
               n_nonconvex=sum(1 for p in polys if p.convex_hull.area - p.area > 1e-6 * p.area + 1e-9 and (p.convex_hull.area / p.area > 1.0005)))
    dead = 0.0
    if pocket:
        r_open = min(mw) / 2
        dead = sum(dead_area(p, r_open) * k for p, k in zip(polys, q))
        # sensitivity only (NOT bounds): pockets unreachable by a disc of radius 10/20/40 mm
        for rr in (10, 20, 40):
            row[f'dead_r{rr}_kit'] = sum(dead_area(p, rr) * k for p, k in zip(polys, q))
    row['dead_kit'] = dead
    row['n_H1'] = math.floor(Sr / (Abkit + dead))
    row['u_H1'] = row['n_H1'] * Akit / S
    return row


def numbers():
    """current n per instance from our own results; returns {set: dict}"""
    cur = {}
    def put(s, key, n):
        cur.setdefault(s, {})[key] = max(n, cur.get(s, {}).get(key, 0))
    for r in csv.DictReader((ROOT / 'results/bench/full1000/partial.csv').open()):
        if r['valid'] == 'True':
            put(r['id'], 'n100', int(r['n']))
    for l in (ROOT / 'results/bench/dev200/s0/summary.jsonl').open():
        try:
            j = json.loads(l)
        except Exception:
            continue
        rv = j.get('rust_validate') or {}
        if rv.get('valid'):
            put(j['set'], 'n100_' + j['cfg'], int(rv['n']))
    for l in (ROOT / 'results/bench/int100_t300/bundle/progress.tsv').open():
        f = l.rstrip('\n').split('\t')
        if len(f) >= 5 and f[0].startswith('set_') and f[2] == 'true':
            put(f[0], 'n300', int(f[1]))
    return cur


def main():
    sids = [f'set_{i:06d}' for i in range(1000)]
    rows = []
    for i, s in enumerate(sids):
        rows.append(analyse(s))
        if i % 50 == 0:
            print(i, flush=True)
    cur = numbers()
    for r in rows:
        c = cur.get(r['set'], {})
        r['n_100s'] = c.get('n100', c.get('n100_new', ''))
        r['n_100s_base'] = c.get('n100_base', '')
        r['n_300s'] = c.get('n300', '')
        have = [v for v in c.values()]
        r['n_best_known'] = max(have) if have else ''
    keys = list(rows[0].keys())
    with OUT.open('w', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=keys)
        w.writeheader()
        for r in rows:
            w.writerow({k: (f'{v:.6f}' if isinstance(v, float) else v) for k, v in r.items()})
    print('wrote', OUT)


# ------------------------------------------------------------------------------------------ calibration
def esicup():
    """piece/hull ratios of public benchmark inputs (sparrow data/input, simple_polygon items only)."""
    base = ROOT / 'external/sparrow/data/input'
    rep = {'trousers': (91.73, 92.62), 'shirts': (89.66, 90.92), 'swim': (78.26, 79.83), 'dagli': (89.26, None),
           'mao': (86.14, None), 'albano': (89.47, None), 'marques': (90.93, None)}
    pts = []
    for name, (avg, best) in rep.items():
        d = json.loads((base / f'{name}.json').read_text())
        A = H = 0
        for it in d['items']:
            sp = it['shape']
            if sp['type'] != 'simple_polygon':
                continue
            p = Polygon(sp['data'])
            A += p.area * it['demand']
            H += p.convex_hull.area * it['demand']
        pts.append((A / H, avg / 100))
        print(f'{name:9s} piece/hull={A / H:.4f} E(rho)={avg} hull-density={avg / 100 * H / A:.4f}'
              + (f' best={best} hull-density_best={best / 100 * H / A:.4f}' if best else ''))
    x = np.array([p[0] for p in pts]); y = np.array([p[1] for p in pts])
    b, a0 = np.polyfit(x, y, 1)
    print(f'crude linear fit E(rho) = {a0:.3f} + {b:.3f}*piece/hull (7 points, zero gap): at 0.884 -> {a0 + b * 0.884:.4f}; at 0.909 -> {a0 + b * 0.909:.4f}')

# ------------------------------------------------------------------------------------------ report tables
def pct(v, qs=(0, 5, 25, 50, 75, 95, 100)):
    v = np.asarray(v, float)
    return [float(np.percentile(v, x)) for x in qs]


def stats():
    rows = list(csv.DictReader(OUT.open()))
    f = lambda k: np.array([float(r[k]) if r[k] != '' else np.nan for r in rows])
    S = 9e6
    sets_meta = {r['set']: r for r in csv.DictReader((D / 'sets.csv').open())}
    dev50 = json.loads((D / 'dev50.json').read_text())['sets']
    print('N instances', len(rows))
    print('--- bound tables (u = n*A/S): mean, p0,p5,p25,p50,p75,p95,p100')
    for k in ('u_noGap', 'u_B1', 'u_B1_cont', 'u_H1'):
        v = f(k)
        print(f'{k:10s} mean={v.mean():.4f} ' + ' '.join(f'{x:.4f}' for x in pct(v)), f'| <0.90: {(v < 0.90).sum()}  <0.89: {(v < 0.89).sum()}  <0.88: {(v < 0.88).sum()}')
    print('n_B1 == sets.csv ub_buf:', sum(int(r['n_B1']) == int(sets_meta[r['set']]['ub_buf']) for r in rows), '/ 1000')
    print('n_B1_plain (S instead of enlarged) differs in', sum(int(r['n_B1']) != int(r['n_B1_plain']) for r in rows))
    print('max min-width / W:', f('maxminw_over_W').max(), ' instances with a piece min-width > W/6:', int((f('maxminw_over_W') > 1 / 6).sum()))
    print('dead_kit/A_buf mean', (f('dead_kit') / f('A_buf')).mean(), ' r10', (f('dead_r10_kit') / f('A_buf')).mean(),
          ' r20', (f('dead_r20_kit') / f('A_buf')).mean(), ' r40', (f('dead_r40_kit') / f('A_buf')).mean(), 'max r40', (f('dead_r40_kit') / f('A_buf')).max())
    print('n_H1 < n_B1 in', int((f('n_H1') < f('n_B1')).sum()))
    A, Ab, H, Hb, nB = f('A_kit'), f('A_buf'), f('H_kit'), f('Hbuf_kit'), f('n_B1')
    print('A_buf/A mean', (Ab / A).mean(), ' A/H mean', (A / H).mean(), 'median', np.median(A / H), ' Hbuf/A mean', (Hb / A).mean())
    Sr = S + 7500 + 0.785
    for u in (0.84, 0.89, 0.90):
        d = u * Ab / A * S / Sr
        h = u * Hb / A * S / Sr
        print(f'target u={u}: buffered-piece density mean={d.mean():.4f} p5={np.percentile(d,5):.4f} p95={np.percentile(d,95):.4f} | hull-density mean={h.mean():.4f} p5={np.percentile(h,5):.4f} p50={np.median(h):.4f} p95={np.percentile(h,95):.4f}'
              f' | frac hull-density>1: {(h > 1).mean():.3f} >0.973: {(h > 0.973).mean():.3f} >0.95: {(h > 0.95).mean():.3f}')
    # current n
    nb = f('n_best_known'); n100 = f('n_100s'); n300 = f('n_300s')
    nref = np.where(np.isfinite(n300), n300, n100)    # reference: 300 s where we have it, else 100 s
    known = np.isfinite(nref)
    print('instances with a known n:', int(known.sum()), ' mean u (ref n)', float((nref * A / S)[known].mean()))
    ids = [r['set'][-3:] for r in rows]
    for label, nn in (('ref (300s if any else 100s)', nref), ('best known over all runs', nb)):
        kn = np.isfinite(nn)
        gap = (nB - nn)[kn]
        print(f'== room vs {label}; known={int(kn.sum())}; mean u now={float((nn*A/S)[kn].mean()):.4f}; mean u_B1 on same={float((nB*A/S)[kn].mean()):.4f}')
        for name, m in (('0 (no room)', gap == 0), ('+1', gap == 1), ('+2', gap == 2), ('>=+3', gap >= 3), ('<0 (n above bound!)', gap < 0)):
            idx = [ids[i] for i in np.where(kn)[0][m]]
            print(f'  room {name}: {len(idx)}  ids: {" ".join(idx)}')
        up1 = np.where(nB > nn, nn + 1, nn)
        print('  mean u if +1 kit wherever bound allows:', float((up1 * A / S)[kn].mean()),
              ' | mean u if every instance reaches n_B1:', float((nB * A / S)[kn].mean()))
    h0 = lambda u: u * H / A
    print('zero-gap hull density needed (u*Hsum/A): u=0.84 %.4f, 0.89 %.4f, 0.90 %.4f (mean); current dev50 mean %.4f' % (
        h0(0.84).mean(), h0(0.89).mean(), h0(0.90).mean(), float(((n300 * A / S) * H / A)[[i for i, r in enumerate(rows) if r['set'] in set(dev50) and np.isfinite(n300[i])]].mean())))
    dv = np.array([r['set'] in set(dev50) and np.isfinite(n300[i]) for i, r in enumerate(rows)])
    g = (nB - n300)[dv]
    print('dev50 room vs 300s n: ' + ', '.join(f'{k}: {int((g == k).sum())}' for k in range(0, 8)) + f' >=8: {int((g >= 8).sum())}')
    for k in (1, 2, 3):
        print(f'   dev50 ids with room == {k}' if k < 3 else '   dev50 ids with room >= 3', ' '.join(ids[i] for i in np.where(dv)[0] if (nB[i] - n300[i] == k if k < 3 else nB[i] - n300[i] >= 3)))
    # dev50 kits needed
    idx = [i for i, r in enumerate(rows) if r['set'] in set(dev50) and np.isfinite(n300[i])]
    a = (A / S)[idx]; n = n300[idx]; nbd = nB[idx]
    cur = float((a * n).mean()); print('dev50: count', len(idx), 'mean u (300s)', cur, ' mean u_B1', float((a * nbd).mean()))
    for tgt in (0.89, 0.90):
        deficit = (tgt - cur) * len(idx)          # in units of "a*kits"
        order = np.argsort(-a)
        # lower bound on number of added kits: add to biggest-a files first, up to the bound B1
        acc = 0.0; kits = 0
        for j in order:
            head = int(nbd[j] - n[j])
            take = min(head, int(math.ceil((deficit - acc) / a[j]))) if deficit > acc else 0
            acc += take * a[j]; kits += take
            if acc >= deficit: break
        # uniform: add the same number x of kits per file (continuous) : x = deficit / sum(a)
        print(f'  target {tgt}: deficit(sum a*dn)={deficit:.4f}; uniform kits/file = {deficit / a.sum():.3f};'
              f' min total kits (greedy biggest kit, capped by B1) = {kits if acc >= deficit else "infeasible under B1"} (reached {acc:.4f});'
              f' files needing +>=1 individually (ceil(tgt/a) - n): {int((np.ceil(tgt / a - 1e-12) - n > 0).sum())}; sum of individual shortfalls: {int(np.clip(np.ceil(tgt / a - 1e-12) - n, 0, None).sum())}')
        # fraction of dev50 files whose B1 bound is itself < tgt
        print(f'  dev50 files with u_B1 < {tgt}: {int(((a * nbd) < tgt).sum())}')
    hd = (n300[idx] * Hb[idx] / Sr)
    print('dev50 achieved hull-density mean', float(hd.mean()), 'median', float(np.median(hd)), ' buffered-piece density', float((n300[idx] * Ab[idx] / Sr).mean()))
    # regression
    meta = lambda k: np.array([float(sets_meta[r['set']][k]) for r in rows])
    feats = {'a=A/S': A / S, 'frac(S/Abuf)': Sr / Ab - np.floor(Sr / Ab), 'piece/hull': A / H, 'Abuf/A': Ab / A,
             'n_types': f('n_types'), 'n_pieces': f('n_pieces'), 'mean_convexity': meta('mean_convexity'),
             'max_dim/W': meta('max_dim') / 1500, 'mean_nverts': meta('mean_nverts'), 'minw_min': f('minw_min'),
             'frac_nonconvex_types': f('n_nonconvex') / f('n_types'), 'dead_r20/A': f('dead_r20_kit') / A}
    def rank(x): return np.argsort(np.argsort(x)).astype(float)
    dens = lambda nn: nn * Ab / Sr          # buffered-piece density over the (enlarged) sheet
    for label, nn, tgt in (('100 s, all known (new cfg)', n100, 'u'), ('100 s, all known (new cfg)', n100, 'dens'), ('300 s dev50', np.where(dv, n300, np.nan), 'u')):
        kn = np.isfinite(nn)
        y = (nn * A / S)[kn] if tgt == 'u' else dens(nn)[kn]
        print(f'-- regression target: achieved {tgt}, {label}, N={int(kn.sum())}, mean {y.mean():.4f}')
        names = list(feats)
        X = np.column_stack([feats[k][kn] for k in names])
        for k, j in zip(names, range(X.shape[1])):
            pr = np.corrcoef(X[:, j], y)[0, 1]; sr = np.corrcoef(rank(X[:, j]), rank(y))[0, 1]
            print(f'   {k:22s} pearson={pr:+.3f} spearman={sr:+.3f}')
        for sub in (['a=A/S', 'frac(S/Abuf)', 'piece/hull'], ['a=A/S', 'frac(S/Abuf)', 'piece/hull', 'mean_convexity', 'max_dim/W', 'n_pieces', 'dead_r20/A'], names):
            js = [names.index(k) for k in sub]
            Z = X[:, js]; mu, sd = Z.mean(0), Z.std(0) + 1e-12
            Z = (Z - mu) / sd; Z1 = np.column_stack([np.ones(len(Z)), Z])
            beta, *_ = np.linalg.lstsq(Z1, y, rcond=None)
            res = y - Z1 @ beta; r2 = 1 - (res ** 2).sum() / ((y - y.mean()) ** 2).sum()
            Hh = Z1 @ np.linalg.pinv(Z1.T @ Z1) @ Z1.T
            loo = res / (1 - np.diag(Hh)); r2loo = 1 - (loo ** 2).sum() / ((y - y.mean()) ** 2).sum()
            print(f'   OLS {len(sub)} features: R2={r2:.3f} LOO-R2={r2loo:.3f}  std-coefs:', ', '.join(f'{k}={b:+.4f}' for k, b in zip(sub, beta[1:])))


if __name__ == '__main__':
    if '--esicup' in sys.argv:
        esicup()
    elif '--stats' in sys.argv:
        stats()
    else:
        main()

