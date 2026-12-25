"""Regime features for all 1000 sets + granularity analysis vs the 110 solver results. Local outputs only.
Run: .venv/bin/python experiments/analysis/regime_features.py [results_csv]
"""
import csv, json, math, sys
from pathlib import Path
import numpy as np, pandas as pd
from shapely.geometry import Polygon
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / 'data/official_repo/train'
OUTD = ROOT / 'results/dataset_analysis'
RES = Path(sys.argv[1] if len(sys.argv) > 1 else '/Users/mac/Downloads/progress_clean.csv')
S = 6000 * 1500.0


def feats(sid):
    d = json.loads((DATA / f'{sid}.json').read_text())
    A, H, bb, q = [], [], [], []
    for p in d['pieces']:
        P = Polygon(p['vertices']); q.append(int(p.get('quantity', 1)))
        A.append(P.area); H.append(P.convex_hull.area)
        r = np.array(P.minimum_rotated_rectangle.exterior.coords)
        s = sorted([np.hypot(*(r[1] - r[0])), np.hypot(*(r[2] - r[1]))])
        bb.append((s[0], s[1]))
    A, H, bb, q = map(np.array, (A, H, bb, q))
    Ak = float((A * q).sum()); sh = A * q / Ak
    return dict(set=sid, A_kit=Ak, n_pieces=int(q.sum()), n_types=len(A), C=S / Ak,
                maxdim=float(bb[:, 1].max()), maxshort=float(bb[:, 0].max()),
                maxdim_frac=float(bb[:, 1].max() / 1500), big_share=float(sh.max()),
                convexity=float((A * q).sum() / (H * q).sum()),
                share_gt200k=float(sh[A > 2e5].sum()),
                share_long_gt600=float(sh[bb[:, 1] > 600].sum()),
                mean_piece_area_frac=float(Ak / q.sum() / Ak * 1.0))


def main():
    df = pd.DataFrame([feats(f'set_{i:06d}') for i in range(1000)])
    df['fracC'] = df.C - np.floor(df.C); df['UB_area'] = np.floor(df.C).astype(int)
    ub = pd.read_csv(OUTD / 'upper_bounds.csv')[['set', 'n_B1', 'n_H1', 'u_B1', 'n_best_known']]
    df = df.merge(ub, on='set')   # n_B1 = gap-aware (1 mm buffered area) UB from upper_bounds.py
    df.to_csv(OUTD / 'regime_features.csv', index=False)
    r = pd.read_csv(RES); r = r[r.valid.astype(str) == 'True']
    m = df.merge(r[['set', 'n', 'util']], on='set')
    m['lost_B1'] = m.n_B1 - m.n; m['n_over_UB'] = m.n / m.n_B1
    out = []
    P = lambda *a: out.append(' '.join(str(x) for x in a))
    P(f'N results joined: {len(m)}; mean util {m.util.mean():.4f}, var {m.util.var():.5f}')
    # (a) correlations
    fc = ['C', 'fracC', 'n_pieces', 'n_types', 'maxdim', 'maxdim_frac', 'big_share', 'convexity', 'share_gt200k', 'share_long_gt600', 'A_kit', 'n_B1', 'u_B1']
    P('\n(a) Spearman/Pearson of util with features'); 
    for c in fc:
        P(f'  {c:18s} spearman {m[c].corr(m.util, method="spearman"):+.3f} pearson {m[c].corr(m.util):+.3f}')
    X = m[['C', 'maxdim_frac', 'big_share', 'convexity', 'n_pieces']].copy(); X = (X - X.mean()) / X.std()
    Xb = np.c_[np.ones(len(X)), X.values]; beta, *_ = np.linalg.lstsq(Xb, m.util.values, rcond=None)
    res = m.util.values - Xb @ beta
    P('  OLS util~C+maxdim_frac+big_share+convexity+n_pieces (standardised) R2 =', round(1 - res.var() / m.util.var(), 3), 'beta', dict(zip(['b0'] + list(X.columns), np.round(beta, 4))))
    # (b) granularity
    Ak = m.A_kit.values; C = m.C.values
    best = None
    for rho in np.arange(0.80, 0.95, 0.0005):
        pred = np.floor(rho * C) * Ak / S
        sse = ((pred - m.util.values) ** 2).sum()
        if best is None or sse < best[0]: best = (sse, rho)
    rho = best[1]; m['pred'] = np.floor(rho * C) * Ak / S
    r2_gran = 1 - ((m.util - m.pred) ** 2).sum() / ((m.util - m.util.mean()) ** 2).sum()
    # optimistic: one global rho vs a flat rho (no granularity) -> flat explains 0 by def
    P(f'\n(b) best single rho (LSQ) = {rho:.4f}; R2 of util by floor(rho*C)*A/S = {r2_gran:.3f} (share of variance)')
    for rr in (0.86, 0.88, 0.90):
        pr = np.floor(rr * C) * Ak / S
        P(f'   fixed rho={rr}: mean pred {pr.mean():.4f}, std pred {pr.std():.4f}, corr with util {np.corrcoef(pr, m.util)[0,1]:.3f}')
    # a pure-rounding pred: floor(C_eff)/C_eff ceiling, where C_eff is gap-aware
    ceil = m.n_B1 * Ak / S
    P(f'   mean util ceiling n_B1*A/S = {ceil.mean():.4f}; mean util = {m.util.mean():.4f}; n/n_B1 mean {m.n_over_UB.mean():.4f}')
    P(f'   corr(util, n/UB)={m.util.corr(m.n_over_UB):.3f}; corr(util, UB-n)={m.util.corr(m.lost_B1):+.3f}; corr(util,u_B1)={m.util.corr(m.u_B1):+.3f}')
    P(f'   util variance: total {m.util.var():.5f}; var of ceiling u_B1 {m.u_B1.var():.5f}; var of n/UB*... residual after ceiling regression:')
    b = np.polyfit(m.u_B1, m.util, 1); rs = m.util - np.polyval(b, m.u_B1)
    P(f'      util ~ u_B1 slope {b[0]:.3f}, R2 {1 - rs.var() / m.util.var():.3f}')
    # density of effective packing relative to continuous capacity
    m['rho_eff'] = m.n * Ak / S  # = util
    m['kits_lost_vs_rho'] = np.floor(rho * C) - m.n
    m['resid'] = m.util - m.pred
    P('   resid (util - granular pred): mean %.4f std %.4f' % (m.resid.mean(), m.resid.std()))
    inv = 1 / m.C; bb_ = np.polyfit(inv, m.util, 1); rr_ = m.util - np.polyval(bb_, inv)
    P(f'   util ~ a + b/C: a={bb_[1]:.4f} b={bb_[0]:.4f} R2={1 - rr_.var() / m.util.var():.3f}  (=> n = a*C + b kits: proportional loss + ~{-bb_[0]:.2f} fixed kits)')
    P(f'   kits lost vs gap-aware UB: mean {m.lost_B1.mean():.2f}, dist {m.lost_B1.value_counts().sort_index().to_dict()}, corr(lost,C)={m.lost_B1.corr(m.C):+.2f}')
    P('   by C-bin: ' + m.groupby(pd.cut(m.C, [0, 12, 16, 20, 25, 30, 45]), observed=True).agg(util=('util', 'mean'), lost=('lost_B1', 'mean'), nUB=('n_over_UB', 'mean')).round(3).to_string().replace(chr(10), ' | '))
    P('   partial: resid of util~1/C vs convexity spearman', round(rr_.corr(m.convexity, method='spearman'), 3), '; R2 of util~1/C+convexity:', '%s')
    Xc = np.c_[np.ones(len(m)), inv, m.convexity]; bc, *_ = np.linalg.lstsq(Xc, m.util, rcond=None); out[-1] = out[-1] % round(1 - (m.util - Xc @ bc).var() / m.util.var(), 3)
    # (c) classify
    m['cls'] = np.where(m.resid < -0.02, 'below_curve(bad packing)', np.where(m.resid > 0.02, 'above_curve', 'on_curve'))
    P('\n(c) classification vs granularity curve (+-0.02 util):'); P(m.cls.value_counts().to_string())
    P(m.groupby('cls')[['util', 'C', 'maxdim_frac', 'big_share', 'convexity', 'n_pieces']].mean().round(3).to_string())
    lo = m.nsmallest(15, 'util')[['set', 'n', 'n_B1', 'C', 'util', 'pred', 'resid', 'maxdim_frac', 'convexity', 'cls']]
    P('\n15 weakest sets:'); P(lo.round(3).to_string(index=False))
    # 3. regimes on all 1000
    def reg(r):
        if r.C < 12: return 'R1 C<12'
        if r.C < 20: return 'R2 C 12-20'
        if r.C < 30: return 'R3 C 20-30'
        return 'R4 C 30-45'
    df['regime'] = df.apply(reg, axis=1); m['regime'] = m.set.map(df.set_index('set').regime)
    TARGET = 0.89
    g = df.groupby('regime').agg(n_all=('set', 'count'), C_mean=('C', 'mean'), maxdim_frac=('maxdim_frac', 'mean'), UBu=('u_B1', 'mean'))
    g2 = m.groupby('regime').agg(n110=('set', 'count'), util=('util', 'mean'), umin=('util', 'min'), gap=('util', lambda s: (TARGET - s).clip(lower=0).sum()))
    g = g.join(g2); g['gap_share_%'] = 100 * g.gap / g.gap.sum()
    g['loss_per_set_to_target'] = g.gap / g.n110
    g['weighted_loss_pts(all1000 weights)'] = 100 * g.n_all / 1000 * g.loss_per_set_to_target
    P('\n3. Regimes (gap = sum max(0, 0.89-util) over 110 sets)'); P(g.round(3).to_string())
    df.to_csv(OUTD / 'regime_features.csv', index=False); m.to_csv(OUTD / 'regime_joined110.csv', index=False)
    # plots
    fig, ax = plt.subplots(figsize=(9, 5.5))
    cols = {k: c for k, c in zip(sorted(m.regime.unique()), ['#d62728', '#ff7f0e', '#9467bd', '#2ca02c', '#1f77b4'])}
    for k, gg in m.groupby('regime'): ax.scatter(gg.C, gg.util, s=22, c=cols[k], label=k)
    cc = np.linspace(4, m.C.max() + 2, 3000); Am = m.A_kit.mean()
    for rr, ls in ((0.84, ':'), (rho, '-'), (0.89, '--')):
        ax.plot(cc, np.floor(rr * cc) / cc * rr / rr * (rr * 0 + 1) * (np.floor(rr * cc) * 0 + 1) * (np.floor(rr * cc) / cc), alpha=0) if False else ax.step(cc, np.floor(rr * cc) / cc, where='post', ls=ls, c='k', lw=1, label=f'floor({rr:.3f}*C)/C')
    ax.set_xscale('log'); ax.set_xlabel('continuous capacity C = 9e6 / A_kit'); ax.set_ylabel('util (solver, 300 s)'); ax.set_ylim(0.72, 0.95)
    ax.legend(fontsize=7); ax.set_title('util vs C with granularity curves floor(rho*C)/C'); fig.tight_layout(); fig.savefig(OUTD / 'regime_util_vs_C.png', dpi=130)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    for k, gg in df.groupby('regime'): ax.scatter(gg.C, gg.maxdim_frac, s=8, c=cols.get(k, 'gray'), label=f'{k} (n={len(gg)})')
    ax.set_xscale('log'); ax.set_xlabel('C'); ax.set_ylabel('max piece long side / 1500 (min-area rect)'); ax.legend(fontsize=7); ax.set_title('regime map, all 1000 sets'); fig.tight_layout(); fig.savefig(OUTD / 'regime_map.png', dpi=130)
    P('\nC quantiles all1000:', df.C.quantile([0, .05, .25, .5, .75, .95, 1]).round(1).tolist())
    P('maxdim_frac quantiles:', df.maxdim_frac.quantile([0, .05, .25, .5, .75, .95, 1]).round(2).tolist())
    (OUTD / 'regime_summary.txt').write_text('\n'.join(out)); print('\n'.join(out))

main()
