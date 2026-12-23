"""P0 replay of logs already on disk: does a per-file selector / portfolio have headroom
over the single best configuration and over re-running the same configuration with
another seed?  Offline, stdlib only, single thread.  No solver is run and no piece
geometry is read (only per-set aggregates from results/dataset_analysis/*.csv).

Run from the repo root:
    python3 experiments/analysis/portfolio_replay.py [--out PATH_TO_MARKDOWN_BODY]

Definitions (see research/27_algorithm_portfolio.md section 3):
    u(i,s,r) = n * A_i / (6000*1500)   (0 if invalid), U(i,s) = mean_r u
    SBS = max_s mean_i U ; VBS = mean_i max_s U ; headroom = VBS - SBS
    seed oracle(s) = mean_i max_r u(i,s,r) - mean_i mean_r u(i,s,r)
Block level uses score = -log(width) (higher is better) so the same machinery applies.
"""
import argparse
import csv
import itertools
import json
import math
import random
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parents[2]
BENCH = ROOT / 'results/bench'
DA = ROOT / 'results/dataset_analysis'
WT = ROOT / '.claude/worktrees'
SHEET = 6000 * 1500
B_BOOT = 4000
RNG = random.Random(12345)
OUT = []


def P(*a):
    OUT.append(' '.join(str(x) for x in a))


# ----------------------------------------------------------------------------- stats
def boot_ci(vals, stat=mean, B=B_BOOT, rng=None):
    rng = rng or random.Random(12345)
    n = len(vals)
    if n == 0:
        return (float('nan'),) * 2
    res = []
    for _ in range(B):
        res.append(stat([vals[rng.randrange(n)] for _ in range(n)]))
    res.sort()
    return res[int(0.025 * B)], res[int(0.975 * B) - 1]


def ranks(x):
    idx = sorted(range(len(x)), key=lambda i: x[i])
    r = [0.0] * len(x)
    i = 0
    while i < len(idx):
        j = i
        while j + 1 < len(idx) and x[idx[j + 1]] == x[idx[i]]:
            j += 1
        for k in range(i, j + 1):
            r[idx[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(x, y):
    mx, my = mean(x), mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    if sx == 0 or sy == 0:
        return float('nan')
    return sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy)


def spearman(x, y):
    return pearson(ranks(x), ranks(y))


def f(x, d=4):
    return 'nan' if x is None or (isinstance(x, float) and math.isnan(x)) else f'{x:.{d}f}'


# ----------------------------------------------------------------------------- data: sets
def load_sets():
    kit = {}
    feats = {}
    with (DA / 'sets.csv').open() as fp:
        for r in csv.DictReader(fp):
            s = r['set']
            kit[s] = float(r['set_area'])
            feats[s] = dict(
                kit_area=float(r['set_area']), n_types=float(r['n_types']),
                n_pieces=float(r['n_pieces']), ub_kits=float(r['ub_area']),
                mean_convexity=float(r['mean_convexity']), max_dim=float(r['max_dim']),
                max_dim_over_1500=float(r['max_dim']) / 1500, max_min_width=float(r['max_min_width']),
                mean_nverts=float(r['mean_nverts']),
                hull_ratio=float(r['hull_area_sum']) / float(r['set_area']),
                buf_ratio=float(r['buf_area']) / float(r['set_area']),
                frac_convex_types=float(r['n_convex_types']) / float(r['n_types']),
                frac_mirror_sym=float(r['frac_mirror_sym_types']))
    area = {}
    big = {}
    with (DA / 'pieces.csv').open() as fp:
        for r in csv.DictReader(fp):
            a = float(r['area']) * float(r['qty'])
            area.setdefault(r['set'], []).append((a, float(r['area'])))
    for s, lst in area.items():
        tot = sum(a for a, _ in lst)
        lst.sort(reverse=True)
        feats[s]['top3_area_share'] = sum(a for a, _ in lst[:3]) / tot
        feats[s]['largest_piece_share'] = max(b for _, b in lst) / tot
    return kit, feats


KIT, FEATS = load_sets()
FEAT_NAMES = ['kit_area', 'n_types', 'n_pieces', 'ub_kits', 'top3_area_share', 'largest_piece_share',
              'max_dim', 'max_dim_over_1500', 'max_min_width', 'mean_convexity', 'hull_ratio',
              'buf_ratio', 'mean_nverts', 'frac_convex_types', 'frac_mirror_sym']


# ----------------------------------------------------------------------------- data: full layout
def kas_summary(path):
    r = {}
    p = Path(path)
    if not p.exists():
        return r
    for line in p.read_text().splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        d = json.loads(line)
        if 'set' in d and 'rust_validate' in d:
            rv = d['rust_validate']
            r[d['set']] = rv['n'] if rv.get('valid') else 0
    return r


def runs_file(path, solver, T=100):
    r = {}
    for line in Path(path).read_text().splitlines():
        d = json.loads(line)
        if d['solver'] == solver and d['T'] == T:
            r[d['set']] = d['n'] if d.get('py_valid') else 0
    return r


def to_u(nmap):
    return {s: n * KIT[s] / SHEET for s, n in nmap.items()}


# ----------------------------------------------------------------------------- generic analysis
def common_files(S):
    fs = None
    for a in S:
        for r in S[a]:
            k = set(S[a][r])
            fs = k if fs is None else fs & k
    return sorted(fs)


def best_of_two_val(S, A, B, i):
    """mean over run pairs of max(score).  Same arm: distinct unordered seed pairs.
    Different arms: all ordered seed pairs (r for A, r' for B) with r != r'."""
    sA, sB = sorted(S[A]), sorted(S[B])
    vals = []
    if A == B:
        for r, r2 in itertools.combinations(sA, 2):
            vals.append(max(S[A][r][i], S[A][r2][i]))
    else:
        for r in sA:
            for r2 in sB:
                if r != r2:
                    vals.append(max(S[A][r][i], S[B][r2][i]))
    return mean(vals)


def crossfit(S, files, arms):
    """Select the arm per file from seed r, evaluate on seed r' != r.  Baseline = fixed SBS arm
    chosen from seed r (mean over files).  Returns per-file diffs averaged over ordered seed pairs."""
    seeds = sorted(set.intersection(*[set(S[a]) for a in arms]))
    diffs = {i: [] for i in files}
    sel_vals, fix_vals, changed = [], [], []
    for r in seeds:
        for r2 in seeds:
            if r == r2:
                continue
            sbs = max(arms, key=lambda a: mean(S[a][r][i] for i in files))
            ch = 0
            sel_l, fix_l = [], []
            for i in files:
                best = max(S[a][r][i] for a in arms)
                top = [a for a in arms if S[a][r][i] == best]
                pick = sbs if sbs in top else top[0]
                if pick != sbs:
                    ch += 1
                diffs[i].append(S[pick][r2][i] - S[sbs][r2][i])
                sel_l.append(S[pick][r2][i])
                fix_l.append(S[sbs][r2][i])
            sel_vals.append(mean(sel_l))
            fix_vals.append(mean(fix_l))
            changed.append(ch)
    pf = [mean(diffs[i]) for i in files]
    return dict(sel=mean(sel_vals), fix=mean(fix_vals), diff=mean(pf), ci=boot_ci(pf),
                changed=mean(changed), pairs=len(sel_vals), perfile=pf)


def winner_agreement(S, files, arms, rng=None):
    """Strict (untied) per-file winner among `arms` per seed; agreement between seed pairs vs
    chance (analytic from marginals, and file-shuffle permutation)."""
    rng = rng or random.Random(777)
    seeds = sorted(set.intersection(*[set(S[a]) for a in arms]))
    rows = []
    for r, r2 in itertools.combinations(seeds, 2):
        def win(rr, i):
            vals = [S[a][rr][i] for a in arms]
            m = max(vals)
            t = [a for a, v in zip(arms, vals) if v == m]
            return t[0] if len(t) == 1 else None
        w1 = {i: win(r, i) for i in files}
        w2 = {i: win(r2, i) for i in files}
        ok = [i for i in files if w1[i] is not None and w2[i] is not None]
        if len(ok) < 3:
            continue
        agree = sum(w1[i] == w2[i] for i in ok) / len(ok)
        a1 = [w1[i] for i in ok]
        a2 = [w2[i] for i in ok]
        exp = sum((a1.count(a) / len(ok)) * (a2.count(a) / len(ok)) for a in arms)
        cnt, B = 0, 3000
        for _ in range(B):
            sh = a2[:]
            rng.shuffle(sh)
            if sum(x == y for x, y in zip(a1, sh)) / len(ok) >= agree - 1e-12:
                cnt += 1
        rows.append((r, r2, len(ok), agree, exp, (cnt + 1) / (B + 1)))
    return rows


def diff_reproducibility(S, files, A, B):
    """d_r(i) = score(A) - score(B) at seed r.  Spearman between seeds of d over files and the
    covariance estimate of the file-specific preference variance."""
    seeds = sorted(set(S[A]) & set(S[B]))
    sp, cv, nv, sg = [], [], [], []
    for r, r2 in itertools.combinations(seeds, 2):
        d1 = [S[A][r][i] - S[B][r][i] for i in files]
        d2 = [S[A][r2][i] - S[B][r2][i] for i in files]
        sp.append(spearman(d1, d2))
        m1, m2 = mean(d1), mean(d2)
        cv.append(sum((a - m1) * (b - m2) for a, b in zip(d1, d2)) / (len(files) - 1))
        v1 = sum((a - m1) ** 2 for a in d1) / (len(files) - 1)
        v2 = sum((b - m2) ** 2 for b in d2) / (len(files) - 1)
        nv.append((v1 + v2) / 2)
        # sign agreement among files where both nonzero
        ok = [(a, b) for a, b in zip(d1, d2) if a != 0 and b != 0]
        sg.append(sum((a > 0) == (b > 0) for a, b in ok) / len(ok) if ok else float('nan'))
    return dict(spearman=mean(sp) if sp else float('nan'), cov=mean(cv) if cv else float('nan'),
                var_total=mean(nv) if nv else float('nan'), sign_agree=mean(sg) if sg else float('nan'),
                n_seed_pairs=len(sp))


# ----------------------------------------------------------------------------- full-layout report
def full_layout(title, S, notes, sec_unit='util'):
    """S[cfg][seed][set] = u.  Restrict to common seeds across configs and common files."""
    cfgs = list(S)
    seeds = sorted(set.intersection(*[set(S[c]) for c in cfgs]))
    S2 = {c: {r: S[c][r] for r in seeds} for c in cfgs}
    files = common_files(S2)
    P(f'### {title}')
    P('')
    for n in notes:
        P(f'- {n}')
    P(f'- files used: {len(files)}; configs: {", ".join(cfgs)}; seeds: {seeds}')
    P('')
    Um = {c: {i: mean(S2[c][r][i] for r in seeds) for i in files} for c in cfgs}
    P('| config | mean U (seed-mean) | per-seed means | seed oracle gain (best of R seeds - mean) | invalid(u=0) runs |')
    P('|---|---:|---|---:|---:|')
    for c in cfgs:
        per = [mean(S2[c][r][i] for i in files) for r in seeds]
        so = mean(max(S2[c][r][i] for r in seeds) for i in files) - mean(Um[c][i] for i in files)
        inv = sum(S2[c][r][i] == 0 for r in seeds for i in files)
        P(f'| {c} | {f(mean(Um[c].values()),5)} | {", ".join(f(x,5) for x in per)} | {f(so,5) if len(seeds)>1 else "n/a"} | {inv} |')
    sbs = max(cfgs, key=lambda c: mean(Um[c].values()))
    sbs_v = mean(Um[sbs].values())
    vbs_i = {i: max(Um[c][i] for c in cfgs) for i in files}
    vbs = mean(vbs_i.values())
    P('')
    P(f'SBS = {sbs} {f(sbs_v,5)}; VBS = {f(vbs,5)}; headroom VBS-SBS = {f(vbs-sbs_v,5)} util '
      f'({100*(vbs-sbs_v):.3f} pts)')
    if len(seeds) == 1:
        P('(single seed: VBS is optimistic because it selects on the same noisy run)')
    # marginal contributions
    P('')
    P('Marginal contribution dVBS(b | all other configs):')
    for b in cfgs:
        others = [c for c in cfgs if c != b]
        dv = mean(max(0.0, Um[b][i] - max(Um[c][i] for c in others)) for i in files)
        wins = sum(Um[b][i] > max(Um[c][i] for c in others) for i in files)
        P(f'- {b}: dVBS = {f(dv,5)} util ({100*dv:.3f} pts), strictly better on {wins}/{len(files)} files (by seed-mean U)')
    # n differences
    P('')
    P('Files where configs differ in n (by seed, and by seed-mean u):')
    for c1, c2 in itertools.combinations(cfgs, 2):
        per = [sum(abs(S2[c1][r][i] - S2[c2][r][i]) > 1e-12 for i in files) for r in seeds]
        P(f'- {c1} vs {c2}: per seed {per} of {len(files)}; by seed-mean: '
          f'{sum(abs(Um[c1][i]-Um[c2][i]) > 1e-12 for i in files)}')
    if len(seeds) > 1:
        for c in cfgs:
            for r, r2 in itertools.combinations(seeds, 2):
                P(f'- same config {c}, seed {r} vs {r2}: n differs on '
                  f'{sum(abs(S2[c][r][i]-S2[c][r2][i]) > 1e-12 for i in files)} of {len(files)} files')
    # best of two, equal budget
    if len(seeds) >= 2:
        P('')
        P('Best-of-two with equal budget (2 runs), mean util over files; mixed = average over all (seed,seed\') pairs with different seeds:')
        P('')
        P('| pair | mean best-of-two util | vs best same-config pair: diff (95% CI over files) | files mixed>same / <same |')
        P('|---|---:|---|---:|')
        same = {c: {i: best_of_two_val(S2, c, c, i) for i in files} for c in cfgs}
        P(f'| (single run, SBS {sbs}) | {f(sbs_v,5)} | | |')
        for c in cfgs:
            P(f'| {c}+{c} | {f(mean(same[c].values()),5)} | | |')
        bs = max(cfgs, key=lambda c: mean(same[c].values()))
        for c1, c2 in itertools.combinations(cfgs, 2):
            mix = {i: best_of_two_val(S2, c1, c2, i) for i in files}
            dfl = [mix[i] - same[bs][i] for i in files]
            lo, hi = boot_ci(dfl)
            P(f'| {c1}+{c2} | {f(mean(mix.values()),5)} | {f(mean(dfl),5)} [{f(lo,5)}, {f(hi,5)}] vs {bs}+{bs} | '
              f'{sum(x>1e-12 for x in dfl)} / {sum(x<-1e-12 for x in dfl)} |')
    # cross-fit selector and stability
    if len(seeds) >= 2:
        cf = crossfit(S2, files, cfgs)
        P('')
        P(f'Cross-fit per-file selector (pick best config per file on seed r, evaluate on seed r\'; '
          f'fixed baseline = SBS config chosen on seed r; averaged over {cf["pairs"]} ordered seed pairs):')
        lo, hi = cf['ci']
        P(f'- selector {f(cf["sel"],5)}, fixed {f(cf["fix"],5)}, difference {f(cf["diff"],5)} util '
          f'[95% CI {f(lo,5)}, {f(hi,5)}]; selector deviates from fixed config on {cf["changed"]:.1f} files on average')
        P('')
        P('Winner stability across seeds (untied files only; chance = from marginals, p = file-shuffle permutation):')
        wa = winner_agreement(S2, files, cfgs)
        if not wa:
            P('- fewer than 3 files with a strict (untied) winner in both seeds: not computable')
        for r, r2, n, ag, ex, pv in wa:
            P(f'- seeds {r},{r2}: n_untied={n}, agreement {ag:.3f}, expected by chance {ex:.3f}, perm p={pv:.3f}')
        P('')
        P('Reproducibility of the file-level preference d = u(A)-u(B) between seeds:')
        for c1, c2 in itertools.combinations(cfgs, 2):
            rp = diff_reproducibility(S2, files, c1, c2)
            sd_pref = math.sqrt(rp['cov']) if rp['cov'] > 0 else 0.0
            P(f'- {c1} - {c2}: Spearman(d_seed_a, d_seed_b) = {f(rp["spearman"],3)}; sign agreement of nonzero d = '
              f'{f(rp["sign_agree"],3)}; sd of d (total) {f(math.sqrt(rp["var_total"]),5)}; '
              f'cov(d_a,d_b) = {f(rp["cov"],7)} -> file-specific preference sd ~ {f(sd_pref,5)} '
              f'(0 if cov<=0), mean d = {f(mean(Um[c1][i]-Um[c2][i] for i in files),5)}')
    P('')
    return dict(S=S2, files=files, Um=Um, seeds=seeds, cfgs=cfgs)


def feature_corr_full(title, S, files, A, B, seeds):
    P(f'#### {title}: Spearman(feature, d = u({A}) - u({B})), files = {len(files)}')
    P('')
    P('| feature | rho (seed-mean d) | ' + ' | '.join(f'rho seed {r}' for r in seeds) + ' |')
    P('|---|---:|' + '---:|' * len(seeds))
    dm = [mean(S[A][r][i] - S[B][r][i] for r in seeds) for i in files]
    for fe in FEAT_NAMES:
        x = [FEATS[i][fe] for i in files]
        row = [spearman(x, dm)] + [spearman(x, [S[A][r][i] - S[B][r][i] for i in files]) for r in seeds]
        P(f'| {fe} | ' + ' | '.join(f(v, 3) for v in row) + ' |')
    P('')


# ----------------------------------------------------------------------------- block level
def read_rows(path, tmap=None):
    rows = {}
    p = Path(path)
    if not p.exists():
        return rows
    for line in p.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        T = r['T']
        if tmap:
            T = tmap.get(T, T)
        rows[(r['set'], r['k'], r['seed'], T)] = r['width']
    return rows


D16 = WT / 'v3-d16/results/bench/v3_d16'
D17 = WT / 'v3-d17/results/bench/v3_d17'
D9 = WT / 'v3-d9/results/bench/v3_d9'


def arm_from(base, folders, tmap=None):
    rows = {}
    for fo in folders:
        rows.update(read_rows(base / fo / 'results.jsonl', tmap))
    return rows


def d16_arm(arm, k):
    if k == 2:
        fo = [f'screen/{arm}', f'grid/{arm}/k2a', f'grid/{arm}/k2b']
    else:
        fo = [f'grid/{arm}/k3']
    return arm_from(D16, fo)


BLOCK_GROUPS = []   # (name, k, T, {arm: rows}, ref_arm, key_arms, notes)


def add_group(name, k, T, arms, ref, key, notes):
    BLOCK_GROUPS.append(dict(name=name, k=k, T=T, arms=arms, ref=ref, key=key, notes=notes))


def build_groups():
    # D16 (strategies): k=2 T=60, 8 files, seeds 0,1 ; k=3 T=120
    a2 = {a: d16_arm(a, 2) for a in ('default', 'S1', 'S3', 'S6')}
    a2['S3_t3'] = arm_from(D16, ['grid/S3_t3/k2a', 'grid/S3_t3/k2b', 'grid/S3_t3/k2s'])
    a2['two(S3 42s+free 18s)'] = arm_from(D16, ['two/S3_stage2'], tmap={18: 60})
    add_group('D16-k2', 2, 60, a2, 'default', ['default', 'S3', 'S1', 'S6', 'S3_t3', 'two(S3 42s+free 18s)'],
              'D16 orientation strategies, 8 files x seeds 0,1, T=60 (screen+grid logs; two-stage = 42 s S3 + 18 s free, total 60 s). '
              'D16 arms ran sequentially on a shared machine (not interleaved).')
    a3 = {a: d16_arm(a, 3) for a in ('default', 'S1', 'S3', 'S6')}
    add_group('D16-k3', 3, 120, a3, 'default', ['default', 'S3', 'S1', 'S6'],
              'D16, k=3, T=120, same 8 files, seeds 0,1.')
    # D17
    names17 = ['default', 'clone8', 'm6_10', 'm6_25', 'm6_50', 'm6_75', 'rot4', 'rot4_clone8', 'rot8', 'swapsim2']
    a17 = {a: arm_from(D17, [a]) for a in names17}
    add_group('D17-k2', 2, 60, a17, 'default', ['default', 'rot8', 'rot4', 'clone8', 'swapsim2', 'm6_50'],
              'D17 search modifications, 6 files x seeds 0,1,2, k=2 T=60.')
    c17 = {'default': arm_from(D17, ['confirm/default']), 'rot8': arm_from(D17, ['confirm/rot8'])}
    add_group('D17-k3', 3, 180, c17, 'default', ['default', 'rot8'], 'D17 confirm, k=3 T=180, 6 files x seeds 0,1.')
    q17 = {a: arm_from(D17, [f'quick/{a}']) for a in ('default', 'void25', 'm6_50_void25', 'rot8_m6_50_void25')}
    add_group('D17-quick', 2, 60, q17, 'default', ['default', 'void25', 'm6_50_void25', 'rot8_m6_50_void25'],
              'D17 quick round, k=2 T=60, 6 files (287 in place of 278) x seeds 0,1.')
    # D9 (engine flags)
    namesA = ['default', 'ctrl_old', 'ef0.2', 'ef0.35', 'ef0.7', 'poles_lo', 'samples_hi', 'samples_lo', 'simd', 'simpl003']
    aA = {a: arm_from(D9, [a]) for a in namesA}
    add_group('D9-A', 2, 120, aA, 'default', ['default', 'ctrl_old', 'poles_lo', 'samples_hi', 'simpl003'],
              'D9 engine flags, sequential (default ran first under heavy load: evals/s about half of later runs), 6 files x seeds 0,1, k=2 T=120. '
              'default vs ctrl_old are the same config (old binary), so their difference is a noise floor.')
    aB = {'default_s23': arm_from(D9, ['default_s23']), 'poles_lo_s23': arm_from(D9, ['poles_lo_s23']),
          'poles_vlo_s23': arm_from(D9, ['poles_vlo_s23'])}
    add_group('D9-B', 2, 120, aB, 'default_s23', ['default_s23', 'poles_lo_s23', 'poles_vlo_s23'],
              'D9 poles replicate, interleaved, 6 files x seeds 2,3, k=2 T=120.')
    aC = {a: arm_from(D9, [a]) for a in ('i2_default', 'i2_pl', 'i2_pl_sp', 'i2_pl_sp_sh')}
    add_group('D9-C', 2, 120, aC, 'i2_default', ['i2_default', 'i2_pl', 'i2_pl_sp', 'i2_pl_sp_sh'],
              'D9 combos, interleaved, 6 files x seeds 0,1, k=2 T=120.')


def group_scores(g):
    """S[arm][seed][set] = -log(width) restricted to (k,T) of the group."""
    S = {}
    for a, rows in g['arms'].items():
        S[a] = {}
        for (s, k, seed, T), w in rows.items():
            if k == g['k'] and T == g['T']:
                S[a].setdefault(seed, {})[s] = -math.log(w)
    return S


def block_group_report(g):
    S = group_scores(g)
    S = {a: v for a, v in S.items() if v}
    arms = list(S)
    seeds = sorted(set.intersection(*[set(S[a]) for a in arms]))
    S = {a: {r: S[a][r] for r in seeds} for a in arms}
    files = common_files(S)
    ref = g['ref']
    P(f'### {g["name"]} (k={g["k"]}, T={g["T"]} s)')
    P('')
    P(f'- {g["notes"]}')
    P(f'- files: {len(files)} ({", ".join(x[-3:] for x in files)}), seeds {seeds}, arms {len(arms)}: {", ".join(arms)}')
    P('')
    # arm-level effect vs ref
    P('Per-arm mean width ratio vs reference arm `' + ref + '` (paired by file and seed; <1 narrower = better); '
      'median over files of the seed-mean log ratio, bootstrap 95% CI over files, narrower/tie/wider by file:')
    P('')
    P('| arm | median ratio | mean ratio | 95% CI (median) | files narrower / tie / wider |')
    P('|---|---:|---:|---|---:|')
    eff = {}
    for a in arms:
        lr = [mean(S[ref][r][i] - S[a][r][i] for r in seeds) for i in files]  # log(w_a/w_ref) = s_ref - s_a
        eff[a] = dict(zip(files, lr))
        if a == ref:
            continue
        rat = [math.exp(x) for x in lr]
        lo, hi = boot_ci(rat, stat=median)
        P(f'| {a} | {f(median(rat))} | {f(mean(rat))} | [{f(lo)}, {f(hi)}] | '
          f'{sum(x<-1e-9 for x in lr)} / {sum(abs(x)<=1e-9 for x in lr)} / {sum(x>1e-9 for x in lr)} |')
    P('')
    P(f'Same-arm replicate noise: median over files of |log width ratio| between seeds, per arm: '
      + ', '.join(f'{a}: {median([abs(S[a][seeds[0]][i]-S[a][seeds[1]][i]) for i in files]):.4f}' for a in arms[:6]))
    P('')
    # cross-fit selector over key arms
    keys = [a for a in g['key'] if a in S]
    if len(seeds) >= 2 and len(keys) >= 2:
        cf = crossfit(S, files, keys)
        lo, hi = cf['ci']
        P(f'Cross-fit selector over key arms ({", ".join(keys)}): pick per file on seed r, evaluate on seed r\'. '
          f'Mean change of log-width vs the fixed best arm (chosen on seed r): {-cf["diff"]:+.4f} (width ratio '
          f'selector/fixed {math.exp(-cf["diff"]):.4f}; below 1 = selector narrower), 95% CI of the log change [{-hi:+.4f}, {-lo:+.4f}]; '
          f'selector deviates from the fixed arm on {cf["changed"]:.1f}/{len(files)} files; ordered seed pairs {cf["pairs"]}.')
        P('')
        P('Winner stability across seeds (strict winner among key arms per seed; chance from marginals and file-shuffle permutation):')
        for r, r2, n, ag, ex, pv in winner_agreement(S, files, keys):
            P(f'- seeds {r},{r2}: n_untied={n}, agreement {ag:.3f}, expected by chance {ex:.3f}, perm p={pv:.3f}')
        P('')
        P('Two-arm contrasts, reproducibility of per-file preference across seeds (Spearman of d = s(A)-s(B); positive d = A narrower):')
        for A_, B_ in itertools.combinations(keys, 2):
            rp = diff_reproducibility(S, files, A_, B_)
            P(f'- {A_} vs {B_}: Spearman {f(rp["spearman"],3)}, sign agreement {f(rp["sign_agree"],3)}, '
              f'cov(d_a,d_b) = {f(rp["cov"],6)}, var(d) = {f(rp["var_total"],6)}')
        P('')
    # best of two
    if len(seeds) >= 2 and len(keys) >= 2:
        # reference denominator: same-arm pair of the reference arm
        refval = {i: best_of_two_val(S, ref, ref, i) for i in files}
        P(f'Best-of-two (2 runs, widths): ratio vs `{ref}`+`{ref}` (best of two seeds); median over files, bootstrap 95% CI over files; '
          'W/T/L = files narrower/tie/wider than ref pair:')
        P('')
        P('| pair | median ratio | mean ratio | 95% CI (median) | W/T/L |')
        P('|---|---:|---:|---|---:|')
        pairval = {}
        for A_, B_ in itertools.combinations_with_replacement(keys, 2):
            val = {i: best_of_two_val(S, A_, B_, i) for i in files}
            pairval[(A_, B_)] = val
            rat = [math.exp(refval[i] - val[i]) for i in files]  # width ratio
            lo, hi = boot_ci(rat, stat=median)
            lab = f'{A_}+{B_}' + (' (same)' if A_ == B_ else ' (mixed)')
            P(f'| {lab} | {f(median(rat))} | {f(mean(rat))} | [{f(lo)}, {f(hi)}] | '
              f'{sum(x<1-1e-9 for x in rat)}/{sum(abs(x-1)<=1e-9 for x in rat)}/{sum(x>1+1e-9 for x in rat)} |')
        P('')
        P('Mixed pair vs each of its same-arm pairs (paired by file; width ratio mixed/same, <1 = mixed narrower):')
        P('')
        P('| mixed | vs | median ratio | 95% CI | W/T/L |')
        P('|---|---|---:|---|---:|')
        for A_, B_ in itertools.combinations(keys, 2):
            for X in (A_, B_):
                rat = [math.exp(pairval[(X, X)][i] - pairval[(A_, B_)][i]) for i in files]
                lo, hi = boot_ci(rat, stat=median)
                P(f'| {A_}+{B_} | {X}+{X} | {f(median(rat))} | [{f(lo)}, {f(hi)}] | '
                  f'{sum(x<1-1e-9 for x in rat)}/{sum(abs(x-1)<=1e-9 for x in rat)}/{sum(x>1+1e-9 for x in rat)} |')
        P('')
    return dict(S=S, files=files, seeds=seeds, eff=eff, arms=arms,
                pairval=pairval if (len(seeds) >= 2 and len(keys) >= 2) else {}, keys=keys)


def block_feature_corr(reports):
    """Spearman of per-file arm effect (mean log width ratio vs ref) with instance features."""
    targets = []
    for name, arm in [('D16-k2', 'S3'), ('D16-k2', 'S1'), ('D16-k2', 'S6'), ('D16-k2', 'two(S3 42s+free 18s)'),
                      ('D16-k3', 'S3'), ('D16-k3', 'S1'), ('D16-k3', 'S6'),
                      ('D17-k2', 'rot8'), ('D17-k2', 'rot4'), ('D17-k2', 'clone8'), ('D17-k3', 'rot8'),
                      ('D9-A', 'poles_lo'), ('D9-A', 'simpl003')]:
        if name in reports and arm in reports[name]['eff']:
            targets.append((f'{name}:{arm}', reports[name]['eff'][arm]))
    # pooled S3 across k2 and k3 (same 8 files)
    if 'D16-k2' in reports and 'D16-k3' in reports:
        e2, e3 = reports['D16-k2']['eff']['S3'], reports['D16-k3']['eff']['S3']
        targets.append(('D16-pooled(k2,k3):S3', {i: (e2[i] + e3[i]) / 2 for i in e2 if i in e3}))
    P('### Features vs per-file strategy effect (rank correlations only)')
    P('')
    P('Effect = mean over seeds of log(width_arm / width_ref) per file (negative = arm better). Spearman rho with each feature; '
      'n = number of files in the group (6 or 8). With n=8 |rho| >= 0.74 and with n=6 |rho| >= 0.89 are needed for a two-sided '
      'p<0.05, and 15 features x 14 targets were examined, so a few such values are expected by chance (null count below).')
    P('')
    hdr = '| feature | ' + ' | '.join(t for t, _ in targets) + ' |'
    P(hdr)
    P('|---|' + '---:|' * len(targets))
    tab = {}
    for fe in FEAT_NAMES:
        row = []
        for t, e in targets:
            fl = sorted(e)
            row.append(spearman([FEATS[i][fe] for i in fl], [e[i] for i in fl]))
        tab[fe] = row
        P(f'| {fe} | ' + ' | '.join(f(v, 2) for v in row) + ' |')
    P('')
    # null count: shuffle effects across files within each target and count |rho| >= 0.74(n=8)/0.89(n=6)
    rng = random.Random(4242)
    counts = []
    for _ in range(300):
        c = 0
        for t, e in targets:
            fl = sorted(e)
            thr = 0.74 if len(fl) >= 8 else 0.89
            vals = [e[i] for i in fl]
            rng.shuffle(vals)
            for fe in FEAT_NAMES:
                if abs(spearman([FEATS[i][fe] for i in fl], vals)) >= thr:
                    c += 1
        counts.append(c)
    obs = sum(1 for fe in FEAT_NAMES for (t, e), v in zip(targets, tab[fe])
              if abs(v) >= (0.74 if len(e) >= 8 else 0.89))
    P(f'Cells with |rho| >= threshold (0.74 for n=8, 0.89 for n=6): observed {obs} of {len(FEAT_NAMES)*len(targets)}; '
      f'under file-label shuffling the mean count is {mean(counts):.1f} (95th percentile {sorted(counts)[int(0.95*len(counts))]}). '
      '(The shuffle treats features of different files as independent, so it is only a rough guide: several features are correlated.)')
    P('')


# ----------------------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=None)
    args = ap.parse_args()
    P('## 1. Full-layout level (n kits per file; u = n*A/(6000*1500))')
    P('')

    # ---- 1a fresh150 : kas vs sparrow, 2 seeds, 100 s, 8 threads
    S = {'kas(M9)': {0: to_u(runs_file(BENCH / 'compare_fresh150/runs.jsonl', 'kas')),
                     1: to_u(runs_file(BENCH / 'compare_fresh150_s1/runs.jsonl', 'kas'))},
         'sparrow': {0: to_u(runs_file(BENCH / 'compare_fresh150/runs.jsonl', 'sparrow')),
                     1: to_u(runs_file(BENCH / 'compare_fresh150_s1/runs.jsonl', 'sparrow'))}}
    rep = full_layout('F1. fresh150, kas vs sparrow, T=100 s, 8 threads, seeds 0,1 (equal conditions)', S, [
        'sources: results/bench/compare_fresh150/runs.jsonl (seed 0), compare_fresh150_s1/runs.jsonl (seed 1); '
        'kas n cross-checked equal to results/bench/fresh150/s0|s1/summary.jsonl rust_validate.n on 150/150 files.',
        'sparrow had 3 no_feasible runs in seed 0 (u=0, counted as 0 as in the definition).',
        'which kas binary: the M9-era "new" configuration (fresh150 was run before V3 work); not re-verified here.'])
    feature_corr_full('F1', rep['S'], rep['files'], 'kas(M9)', 'sparrow', rep['seeds'])
    # also on files where sparrow valid in both seeds
    good = [i for i in rep['files'] if all(rep['S']['sparrow'][r][i] > 0 for r in rep['seeds'])]
    P(f'(sparrow valid in both seeds on {len(good)}/{len(rep["files"])} files; the 3 invalid files contribute to headroom as u=0 for sparrow.)')
    P('')
    rep2 = full_layout('F1b. fresh150 restricted to files where sparrow is valid in both seeds', {
        c: {r: {i: rep['S'][c][r][i] for i in good} for r in rep['seeds']} for c in rep['S']},
        ['same data as F1, files with a sparrow no_feasible run removed.'])

    # ---- 1b mini30: M9 new vs base, seeds 0,1, T=100, 8 threads
    mini = {'M9-new': {0: to_u(kas_summary(BENCH / 'kas_m9/mini_new_s0/summary.jsonl')),
                       1: to_u(kas_summary(BENCH / 'kas_m9/mini_new_s1/summary.jsonl'))},
            'M9-base': {0: to_u(kas_summary(BENCH / 'kas_m9/mini_base_s0/summary.jsonl')),
                        1: to_u(kas_summary(BENCH / 'kas_m9/mini_base_s1/summary.jsonl'))}}
    rep3 = full_layout('F2. mini30, M9 new vs base, T=100 s, 8 threads, seeds 0,1 (equal conditions except wall: new 97 s, base 80 s)', mini, [
        'sources: results/bench/kas_m9/mini_{new,base}_s{0,1}/summary.jsonl (32 rows each incl. non-mini; common files kept).',
        'base stops at about 80 s wall, new at about 97 s (they are not equal in used time).'])
    feature_corr_full('F2', rep3['S'], rep3['files'], 'M9-new', 'M9-base', rep3['seeds'])

    # ---- 1c extras on mini30: runs and longer budgets of M9-new
    P('### F2b. mini30 M9-new: extra seeds / replicates / longer time (same files)')
    P('')
    runs = {'s0 (mini_new_s0)': kas_summary(BENCH / 'kas_m9/mini_new_s0/summary.jsonl'),
            's1 (mini_new_s1)': kas_summary(BENCH / 'kas_m9/mini_new_s1/summary.jsonl'),
            's1 rerun (quality/t100_s1)': kas_summary(BENCH / 'quality/t100_s1/summary.jsonl'),
            's2 (quality/t100_s2)': kas_summary(BENCH / 'quality/t100_s2/summary.jsonl')}
    long = {'t300 s0': kas_summary(BENCH / 'quality/t300_s0/summary.jsonl'),
            't600 s0': kas_summary(BENCH / 'quality/t600_s0/summary.jsonl')}
    fs = sorted(set.intersection(*[set(v) for v in list(runs.values()) + list(long.values())]))
    U = {k: to_u({i: v[i] for i in fs}) for k, v in {**runs, **long}.items()}
    P(f'files common to all of these: {len(fs)}; M9-new at 100 s unless stated; sources results/bench/kas_m9/mini_new_s{{0,1}}, results/bench/quality/t100_s{{1,2}}, t300_s0, t600_s0 '
      '(quality/t300_s1 has only 5 files and is not used).')
    P('')
    P('| run | mean util | files differing from s0 (n) |')
    P('|---|---:|---:|')
    for k in U:
        P(f'| {k} | {f(mean(U[k].values()),5)} | {sum(abs(U[k][i]-U["s0 (mini_new_s0)"][i])>1e-12 for i in fs)} |')
    r100 = list(runs)
    ave = mean(mean(U[k][i] for k in r100) for i in fs)
    P('')
    P(f'- mean of the 4 100-s runs: {f(ave,5)}')
    for m in (2, 3):
        vs = []
        for comb in itertools.combinations(r100, m):
            vs.append(mean(max(U[k][i] for k in comb) for i in fs))
        P(f'- best-of-{m} over 100-s runs (mean over all {len(vs)} combinations): {f(mean(vs),5)} '
          f'(gain over mean single run {f(mean(vs)-ave,5)})')
    P(f'- single 300-s run: {f(mean(U["t300 s0"].values()),5)} (gain over mean 100-s run {f(mean(U["t300 s0"].values())-ave,5)}); '
      f'single 600-s run: {f(mean(U["t600 s0"].values()),5)} (gain {f(mean(U["t600 s0"].values())-ave,5)}).')
    # replicate: same seed rerun
    a, b = U['s1 (mini_new_s1)'], U['s1 rerun (quality/t100_s1)']
    P(f'- same seed 1 run twice: n differs on {sum(abs(a[i]-b[i])>1e-12 for i in fs)}/{len(fs)} files, mean util {f(mean(a.values()),5)} vs {f(mean(b.values()),5)} '
      '(solver is not bit-deterministic, so a "same seed" rerun is another independent draw).')
    P('- confounds: 300 s / 600 s runs use 3x / 6x the time of one 100-s run, the same 8 threads; best-of-k over 100-s runs uses k x 100 s serially.')
    P('')

    # ---- 1d dev200: kas new/base/sparrow, seed 0, single seed
    new = to_u(kas_summary(BENCH / 'dev200/s0/summary.jsonl'.replace('summary.jsonl', 'summary.jsonl')))
    # dev200 summary has cfg per row
    cfg = {'new': {}, 'base': {}}
    for line in (BENCH / 'dev200/s0/summary.jsonl').read_text().splitlines():
        line = line.strip()
        if not line.startswith('{'):
            continue
        d = json.loads(line)
        if 'cfg' in d and 'rust_validate' in d:
            cfg[d['cfg']][d['set']] = d['rust_validate']['n'] if d['rust_validate']['valid'] else 0
    Sd = {'M9-new': {0: to_u(cfg['new'])}, 'M9-base': {0: to_u(cfg['base'])}}
    rep4 = full_layout('F3. dev200, M9 new vs base, seed 0, T=100 s, 8 threads (one seed)', Sd, [
        'source: results/bench/dev200/s0/summary.jsonl (cfg field; ALLDONE row ignored). Wall: new 97 s, base 80 s.',
        'one seed: no seed oracle, no cross-fit, VBS is optimistic.'])
    Sd3 = dict(Sd)
    Sd3['sparrow'] = {0: to_u(runs_file(BENCH / 'compare/runs.jsonl', 'sparrow'))}
    Sd3['kas(compare)'] = {0: to_u(runs_file(BENCH / 'compare/runs.jsonl', 'kas'))}
    rep5 = full_layout('F3b. dev200 subset (113 files), M9 new / base / kas(compare) / sparrow, seed 0, T=100 s, 8 threads (one seed)', Sd3, [
        'sources: dev200/s0/summary.jsonl and results/bench/compare/runs.jsonl (T=100 rows, 113 files for both solvers). '
        'compare/ "kas" rows are a separate kas run (not identical to dev200 "new" n); sparrow 1 no_feasible run counted as 0.',
        'one seed per config.'])
    feature_corr_full('F3b', rep5['S'], rep5['files'], 'kas(compare)', 'sparrow', rep5['seeds'])
    feature_corr_full('F3', rep4['S'], rep4['files'], 'M9-new', 'M9-base', rep4['seeds'])

    # ---- 1e V3-INT 300s vs M9 100s : confounded
    vi, m9 = {}, {}
    with (BENCH / 'int100_t300/bundle/progress.tsv').open() as fp:
        for r in csv.DictReader(fp, delimiter='\t'):
            if not r['set'].startswith('set_'):
                continue
            vi[r['set']] = int(r['n']) if r['valid'] == 'true' else 0
            m9[r['set']] = int(r['base_n_100s'])
    Si = {'V3-INT 300s/5thr': {0: to_u(vi)}, 'M9 100s/8thr (base_n_100s)': {0: to_u(m9)}}
    rep6 = full_layout('F4 (CONFOUNDED). 62 sets, V3-INT 300 s/5 threads vs M9 100 s/8 threads, one run each', Si, [
        'source: results/bench/int100_t300/bundle/progress.tsv (62 rows; column base_n_100s is the M9 100-s n recorded there).',
        'time budget and thread count differ, so this is NOT an equal-condition comparison; it shows how much the two runs differ, not a portfolio value.'])

    # ---- block-level
    P('## 2. Block level (width of k-kit blocks; lower is better)')
    P('')
    P('Data: results.jsonl of worktrees v3-d16, v3-d17, v3-d9 (under .claude/worktrees/*/results/bench/v3_d{16,17,9}); width = the `width` field '
      '(final block width). Widths are only compared inside one group (same files, k, T). Score = -log(width).')
    P('')
    build_groups()
    reports = {}
    for g in BLOCK_GROUPS:
        try:
            reports[g['name']] = block_group_report(g)
        except ValueError as e:
            P(f'### {g["name"]}: not analysable ({e})')
    block_feature_corr(reports)

    body = '\n'.join(OUT) + '\n'
    if args.out:
        Path(args.out).write_text(body)
    print(body)


if __name__ == '__main__':
    main()
