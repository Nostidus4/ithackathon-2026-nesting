"""V3-M1: chain of mathematical arguments for the 10 weakest dev instances (analysis only).

Run from repo root (single thread, low priority):
    OMP_NUM_THREADS=1 nice -n 19 .venv/bin/python experiments/analysis/weak10_math.py

Reads (read-only): data/official_repo/train/set_*.json, results/bench/int100_t300/bundle/{set_*.json,set_*.log,progress.tsv},
results/dataset_analysis/upper_bounds.csv (R8, cited for the B1 cross-check).
Writes: results/dataset_analysis/weak10_math.csv (aggregates per instance, no coordinates).
Prints the tables used in research/exp_V3_M1_weak10_math.md.

Links
  L1  rigorous gap-aware area bound B1 (recomputed, cross-checked against R8 csv)
  L2  rigorous projection (vertical-line) bound, 750 mm cross-section test, heuristic pocket H1 (from R8, NOT a bound)
  L3  required density / mean length per kit for n+1, n+2, ... up to n_B1
  L4  empirical envelope: sliding window densities, ends, wall bands, void spectrum (D20 definitions)
  L5  integer conversion from the logged excess of the best n+1 plan
  L6  verdict
"""
import csv, json, math, os, re, sys
from pathlib import Path
os.environ.setdefault('OMP_NUM_THREADS', '1')
import numpy as np
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
sys.path.insert(0, str(Path(__file__).resolve().parent))
from upper_bounds import load, min_width, R as RBUF, QS   # reuse, do not duplicate

ROOT = Path(__file__).resolve().parents[2]
BUND = ROOT / 'results/bench/int100_t300/bundle'
OUT = ROOT / 'results/dataset_analysis/weak10_math.csv'
SETS = ['set_000227', 'set_000441', 'set_000596', 'set_000621', 'set_000232',
        'set_000438', 'set_000021', 'set_000422', 'set_000513', 'set_000847']
H = 1500.0
LEN = 6000.0
BIN = 5.0
# D20 / doc-26 top-10 reference (dev-50 top ten by util), used only to rank which loss is in excess
REF = dict(narrow20=8.9, mid=4.3, wide40=0.9, wall=0.20, ends=0.03)   # pp of used rectangle
REF_TAIL = 0.09                                                       # pp of sheet (doc 26)
TOP10_U = 0.8701
OPT_GAIN_PCT = 2.5
LIT_CEIL = 0.907   # 0.92 zero-gap literature/our lattice figure minus 1.3 pp mandatory-gap penalty (upper end of the 0.86-0.92 range)


def E_PCT_OPT_OK(e):
    return e == e and e <= OPT_GAIN_PCT


def log_excess(sid, n):
    """smallest logged excess (mm) for the best n+1 plan: compact n+1 results, recompress LP result, phase B."""
    txt = (BUND / f'{sid}.log').read_text(errors='replace')
    vals = []
    for m in re.finditer(r'compact n=(\d+) excess [-\d.]+ -> ([-\d.]+) mm', txt):
        if int(m.group(1)) == n + 1:
            vals.append((float(m.group(2)), 'compact'))
    for m in re.finditer(r'recompress: LP excess [-\d.]+ -> ([-\d.]+) mm', txt):
        vals.append((float(m.group(1)), 'LP'))
    for m in re.finditer(r'phase B: n=(\d+) next plan excess=([-\d.]+) mm', txt):
        if int(m.group(1)) == n:
            vals.append((float(m.group(2)), 'phaseB'))
    # compact lines at n+1 can be pre-commit plans of the final n only when they equal n; we filtered on n+1
    return min(vals) if vals else (float('nan'), 'none')


def area_profile(polys, X):
    nb = int(math.ceil(X / BIN))
    prof = np.zeros(nb)
    for p in polys:
        x0, _, x1, _ = p.bounds
        for b in range(max(0, int(x0 // BIN)), min(nb, int(x1 // BIN) + 1)):
            prof[b] += p.intersection(box(b * BIN, -1, (b + 1) * BIN, H + 1)).area
    return prof


def windows(prof, w):
    k = int(round(w / BIN))
    if k >= len(prof):
        return None
    c = np.concatenate([[0], np.cumsum(prof)])
    return (c[k:] - c[:-k]) / (k * BIN * H)


def analyse(sid, cur, csvrow):
    L, W, ps, q = load(sid)
    S = L * W
    n, util_rep = cur[sid]
    A = [p.area for p in ps]
    Akit = sum(a * k for a, k in zip(A, q))
    Ab = [p.buffer(RBUF, quad_segs=QS).area for p in ps]
    Abkit = sum(a * k for a, k in zip(Ab, q))
    Sr = S + 2 * RBUF * (L + W) + math.pi * RBUF ** 2
    n_B1 = math.floor(Sr / Abkit)
    mw = [min_width(p) for p in ps]
    row = dict(set=sid, n=n, util_reported=util_rep, util_from_area=n * Akit / S,
               A_kit=Akit, A_buf=Abkit, Sr=Sr, n_B1=n_B1, u_B1=n_B1 * Akit / S,
               n_B1_csv=int(csvrow['n_B1']), n_pieces=sum(q), n_types=len(ps),
               minw_min=min(mw), minw_max=max(mw),
               sum_q_wmin=sum(w * k for w, k in zip(mw, q)))
    # L2 projection (vertical-line) bound: sum over x of (chords + 1 mm gaps) <= W.
    # x-projection of each piece >= its min width over rotations, so  int k(x)dx >= n*sum q w_min,
    # covered x-set has length <= L  =>  extra gap area >= max(0, n sum q w - L)*1 mm   (1 mm between different pieces on a line)
    def n_proj(nn):
        return nn * Akit + max(0.0, nn * row['sum_q_wmin'] - L) * 1.0 <= S
    n_proj_max = max(nn for nn in range(1, 200) if n_proj(nn))
    row['n_proj'] = n_proj_max
    row['n_cross750'] = 'vacuous' if max(mw) < W / 2 else 'binding'
    row['n_rig'] = min(n_B1, n_proj_max)
    row['u_rig'] = row['n_rig'] * Akit / S
    row['dead_kit_H1'] = float(csvrow['dead_kit'])
    row['n_H1'] = int(csvrow['n_H1'])
    hull_kit = float(csvrow['Hbuf_kit'])
    row['n_hull_nooverlap'] = math.floor(Sr / hull_kit)       # NOT a bound: hulls may overlap (interlocking)
    # layout
    pl = json.loads((BUND / f'{sid}.json').read_text())['placements']
    polys = [Polygon(p['vertices']) for p in pl]
    nk = len({p['set_id'] for p in pl})
    assert nk == n, (sid, nk, n)
    areaP = sum(p.area for p in polys)
    row['area_check'] = areaP / (n * Akit)
    X = max(p.bounds[2] for p in polys)
    row['X_used'] = X
    row['len_per_kit'] = X / n
    row['density_used'] = areaP / (X * H)
    # L3
    for k in (1, 2, 3):
        if n + k <= n_B1:
            row[f'u_target_p{k}'] = (n + k) * Akit / S
            row[f'dens_buf_p{k}'] = (n + k) * Abkit / Sr
            row[f'len_per_kit_p{k}'] = LEN / (n + k)
            row[f'red_len_pct_p{k}'] = 100 * (1 - (LEN / (n + k)) / (X / n))
    # L4 profile
    prof = area_profile(polys, X)
    row['prof_total_check'] = prof.sum() / areaP
    for tag, w in (('kit', LEN / n), ('1000', 1000.0)):
        d = windows(prof, w)
        row[f'w{tag}_len'] = w
        row[f'w{tag}_max'] = float(d.max()); row[f'w{tag}_p90'] = float(np.percentile(d, 90))
        row[f'w{tag}_med'] = float(np.median(d)); row[f'w{tag}_min'] = float(d.min())
    d150 = lambda a, b: prof[int(a // BIN):int(b // BIN)].sum() / ((int(b // BIN) - int(a // BIN)) * BIN * H)
    mid = d150(150, X - 150)
    row['dens_left150'] = d150(0, 150); row['dens_right150'] = d150(X - 150, X - X % BIN); row['dens_mid'] = mid
    # union, y bands, void spectrum (D20 definitions)
    U = unary_union(polys); rect = box(0, 0, X, H)
    yb = lambda a, b: U.intersection(box(0, a, X, b)).area / (X * (b - a))
    bulk = yb(300, 1200)
    outer = U.intersection(box(0, 0, X, 150)).area + U.intersection(box(0, H - 150, X, H)).area
    row['dens_wall75'] = (U.intersection(box(0, 0, X, 75)).area + U.intersection(box(0, H - 75, X, H)).area) / (2 * 75 * X)
    row['dens_bulk_y300_1200'] = bulk
    row['dens_wall150'] = outer / (2 * 150 * X)
    V = rect.difference(U); va = V.area
    surv = {r: V.buffer(-r).buffer(r).area / va for r in (2, 5, 10, 20, 40)}
    Au = X * H
    sh = X / LEN                                   # converts pp of used rect -> pp of sheet
    void_used = (Au - areaP) / Au * 100
    row['void_used_pp_rect'] = void_used
    row['narrow20_pp_rect'] = void_used * (1 - surv[10])
    row['mid20_40_pp_rect'] = void_used * (surv[10] - surv[20])
    row['wide40_pp_rect'] = void_used * surv[20]
    row['wide80_pp_rect'] = void_used * surv[40]
    row['wall_excess_pp_rect'] = max(0.0, (bulk - row['dens_wall150']) * 2 * 150 / H * 100)
    row['ends_excess_pp_rect'] = max(0.0, (mid - row['dens_left150']) * 150 / X * 100) + max(0.0, (mid - row['dens_right150']) * 150 / X * 100)
    row['tail_pp_sheet'] = (LEN - X) / LEN * 100
    row['gap_loss_pp_rect'] = sum(p.length for p in polys) * 0.5 / Au * 100
    # excess over top-10 reference, in pp of sheet
    exc = {
        'narrow<20mm': (row['narrow20_pp_rect'] - REF['narrow20']) * sh,
        'channels20-40mm': (row['mid20_40_pp_rect'] - REF['mid']) * sh,
        'wide voids>=40mm': (row['wide40_pp_rect'] - REF['wide40']) * sh,
        'border bands': (row['wall_excess_pp_rect'] - REF['wall']) * sh,
        'ends': (row['ends_excess_pp_rect'] - REF['ends']) * sh,
        'tail/rounding': row['tail_pp_sheet'] - REF_TAIL,
    }
    row.update({'exc_' + k: v for k, v in exc.items()})
    row['dominant_excess'] = max(exc, key=exc.get)
    # L5
    E, src = log_excess(sid, n)
    row['E_mm'] = E; row['E_src'] = src
    row['E_pct_of_plan'] = 100 * E / (LEN + E) if E == E else float('nan')
    # n+2 by scaling: length needed for n+2 kits ~ (n+2)/(n+1) * (6000+E)  (kit length of the n+1 plan held fixed)
    row['E_mm_n2_scaled'] = (LEN + E) * (n + 2) / (n + 1) - LEN if E == E else float('nan')
    row['E_pct_n2_scaled'] = 100 * row['E_mm_n2_scaled'] / (LEN + row['E_mm_n2_scaled']) if E == E else float('nan')
    if n + 1 > row['n_rig']:
        cls = 'n+1 impossible (L1/L2)'
    elif E < 30:
        cls = 'n+1 within compaction reach (<30 mm)'
    elif E <= 150:
        cls = 'n+1 needs denser blocks (30-150 mm)'
    else:
        cls = 'n+1 needs structural change (>150 mm)'
    row['class'] = cls
    # L6 estimates (labelled ESTIMATES, none is a bound)
    #  local   : n implied by the best 1000 mm window density of the layout itself (what the engine already does locally)
    #  point   : n+1 iff the n+1 plan is within compaction reach (E < 30 mm), else n
    #  optimistic: n+1 iff E/(6000+E) <= OPT_GAIN_PCT, the sum of the measured width effects (rot8/S3 -1.3 %, 600 s vs 100 s ~0.7 %, best-of-3 ~0.4 %)
    #  top10   : n at the density of the dev-50 top-10 mean u (0.870, doc 26)     lit: n at 0.907 (zero-gap 0.92 minus 1.3 pp)
    end_pp = row['ends_excess_pp_rect'] / 100 * sh
    row['rho_local_max'] = row['w1000_max'] - end_pp
    row['n_local'] = max(n, min(row['n_rig'], math.floor(row['rho_local_max'] * S / Akit)))
    row['n_est_pt'] = n + (1 if E < 30 and n + 1 <= row['n_rig'] else 0)
    row['n_est_opt'] = n + (1 if E_PCT_OPT_OK(row['E_pct_of_plan']) and n + 1 <= row['n_rig'] else 0)
    row['n_top10'] = max(n, min(row['n_rig'], math.floor(TOP10_U * S / Akit)))
    row['n_lit'] = max(n, min(row['n_rig'], math.floor(LIT_CEIL * S / Akit)))
    for t in ('local', 'est_pt', 'est_opt', 'top10', 'lit'):
        key = 'n_' + t
        row['u_' + t] = row[key] * Akit / S
    return row


def main():
    cur = {}
    for l in (BUND / 'progress.tsv').open():
        f = l.rstrip('\n').split('\t')
        if f[0] in SETS and f[2] == 'true':
            cur[f[0]] = (int(f[1]), float(f[3]))
    cs = {r['set']: r for r in csv.DictReader((ROOT / 'results/dataset_analysis/upper_bounds.csv').open())}
    rows = [analyse(s, cur, cs[s]) for s in SETS]
    keys = list(rows[0].keys())
    for r in rows:
        for k in keys:
            r.setdefault(k, '')
    with OUT.open('w', newline='') as fp:
        w = csv.DictWriter(fp, fieldnames=keys); w.writeheader(); w.writerows(rows)
    # print
    pr = lambda *a: print(*a, flush=True)
    pr('SANITY n<=n_B1, n_B1==csv, area sum vs reported u')
    for r in rows:
        pr(r['set'], r['n'], r['n_B1'], r['n_B1_csv'], f"u_area={r['util_from_area']:.6f} u_rep={r['util_reported']:.6f} areaP/(nA)={r['area_check']:.9f} prof={r['prof_total_check']:.6f}")
    def mean(k): return float(np.mean([r[k] for r in rows]))
    pr('AGG', {k: round(mean(k), 5) for k in ('util_reported', 'u_B1', 'u_rig', 'u_local', 'u_est_pt', 'u_est_opt', 'u_top10', 'u_lit')})
    for r in rows:
        pr(r['set'], {k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()
                      if k not in ('set',)})


if __name__ == '__main__':
    main()
