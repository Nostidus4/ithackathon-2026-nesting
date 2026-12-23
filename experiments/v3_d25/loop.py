#!/usr/bin/env python3
"""V3-D25 offline closed loop: compaction -> bottleneck analysis -> targeted sparrow window -> compaction.
usage: loop.py KAS D28KAS SET PLAN OUTDIR MODE(chain|void|alt|random) SEED [rounds] [win_secs] [threads]
Run with .venv/bin/python (needs shapely). Writes only under OUTDIR (gitignored results/)."""
import json, subprocess, sys, os, time, random
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
R = '/Users/mac/Documents/ITHackathon'; H = 1500.0; L = 6000.0
kas, d28, setid, plan, out, mode, seed = sys.argv[1:8]
rounds = int(sys.argv[8]) if len(sys.argv) > 8 else 12
wsecs = float(sys.argv[9]) if len(sys.argv) > 9 else 45
thr = sys.argv[10] if len(sys.argv) > 10 else '4'
seed = int(seed); rnd = random.Random(seed)
inst = f'{R}/data/official_repo/train/set_{setid}.json'
os.makedirs(out, exist_ok=True)
log = open(f'{out}/loop.log', 'a')
def P(*a):
    s = ' '.join(str(x) for x in a); print(s, flush=True); log.write(s + '\n'); log.flush()
def run(cmd, env=None):
    e = dict(os.environ); e.update(env or {})
    t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True, env=e)
    return r, time.time() - t
def jl(r):
    for l in r.stdout.strip().splitlines()[::-1]:
        if l.startswith('{'):
            return json.loads(l)
    return {}
def polys(f):
    d = json.load(open(f)); return [Polygon(p['vertices']) for p in d['placements']]
def vstats(f):
    ps = polys(f); X = max(p.bounds[2] for p in ps)
    U = unary_union(ps); rect = box(0, 0, X, H); V = rect.difference(U)
    O = V.buffer(-20).buffer(20)
    comps = sorted(getattr(O, 'geoms', [O]), key=lambda g: -g.area)
    return X, O.area / rect.area, comps, ps, U
def compact(inp, outp):
    """up to 3 passes of lp+slp-rot with a 1e-4 mm left-wall margin (D25 fix for the rejected-steps stall), raw output"""
    t = time.time(); cur = inp; last = None; j = {}
    for k in range(3):
        o = f'{outp}.p{k}'
        r, _ = run([kas, 'compact', '--instance', inst, '--layout', cur, '--out', o, '--compact-mode', 'lp+slp-rot', '--compact-time', '90', '--threads', thr], env={'KAS_RAW_OUT': '1', 'KAS_LP_WALL': '1e-4'})
        j = jl(r)
        if not os.path.exists(o): break
        e = j.get('extent_after')
        cur = o
        if last is not None and last - e < 0.05: break
        last = e
    if cur != inp: subprocess.run(['cp', cur, outp])
    return j, time.time() - t
def extent(f):
    return max(p.bounds[2] for p in polys(f))
def chain(f):
    """critical pieces from LP duals (D28 lpx --dump-duals). returns list of (piece index in layout, weight)"""
    dj = f'{out}/duals.json'
    r, t = run([d28, 'lpx', '--instance', inst, '--layout', f, '--out', f'{out}/lpx.json', '--dump-duals', dj, '--time', '60'])
    d = json.load(open(dj)); dumps = d['dumps']
    dd = [x for x in dumps if x['gain'] == x['gain']]  # skip NaN
    dd = dd[-1] if dd else dumps[-1]
    orig = d['orig']; w = {}
    for a, b, nx, ny, z, s, d0 in dd['pairs']:
        if z > 1e-6:
            w[orig[a]] = w.get(orig[a], 0) + z; w[orig[b]] = w.get(orig[b], 0) + z
    for i, e in enumerate(dd['piece']):
        if e[0] > 1e-6:
            w[orig[i]] = w.get(orig[i], 0) + e[0] * 5
    return w, dd['z_ext_sum'], len(w)
cur = f'{out}/cur.json'
subprocess.run(['cp', plan, cur])
X0 = extent(cur); P(f'# start {setid} mode={mode} seed={seed} extent={X0:.1f} excess={X0 - L:.1f}')
hist = [X0 - L]; nogain = 0; t_all = time.time(); best = X0
for rd in range(rounds):
    t_round = time.time()
    # (1) compaction
    j, t = compact(cur, f'{out}/c.json')
    if os.path.exists(f'{out}/c.json'):
        e1 = extent(f'{out}/c.json')
        if e1 < best: subprocess.run(['cp', f'{out}/c.json', cur]); best = e1
    X, v40, comps, ps, U = vstats(cur)
    P(f'r{rd} compact -> excess {X - L:.2f} mm ({t:.0f}s) void>=40mm {v40 * 100:.2f}pp')
    if X <= L:
        subprocess.run(['cp', cur, f'{out}/fit.json']); P(f'FIT after {time.time() - t_all:.0f}s'); break
    # (2) analysis
    tgt = mode if mode != 'alt' else ('chain' if rd % 2 == 0 else 'void')
    cx = None; info = ''
    if tgt == 'chain':
        w, zs, nn = chain(cur)
        # chain piece with the largest adjacent void (opened void within 60 mm of the piece), weighted
        bestsc = -1
        for i, wt in w.items():
            if i >= len(ps): continue
            ring = ps[i].buffer(60)
            va = sum(g.intersection(ring).area for g in comps[:40])
            sc = va * (1 + wt)
            if sc > bestsc: bestsc = sc; cx = ps[i].centroid.x; info = f'chain n_crit={nn} z_ext={zs:.2f} piece={i} adjvoid={va:.0f}'
        if cx is None: tgt = 'void'
    if tgt == 'void':
        # random pick among top-3 widest voids (round-robin by round for determinism)
        k = rd // 2 if mode == 'alt' else rd
        g = comps[k % min(3, len(comps))]; cx = g.centroid.x; info = f'void area={g.area:.0f} bbox x[{g.bounds[0]:.0f},{g.bounds[2]:.0f}]'
    if tgt == 'random':
        cx = rnd.uniform(200, X - 200); info = 'random'
    # window width: 4..12 pieces by bbox-centre in slab
    cs = [p.centroid.x for p in ps]
    wd = 150.0
    while wd < 900 and sum(1 for c in cs if abs(c - cx) <= wd / 2) < 10: wd += 25
    wd = max(wd, 150.0)
    npc = sum(1 for c in cs if abs(c - cx) <= wd / 2)
    a = max(0.0, min(cx - wd / 2, X - wd))
    P(f'r{rd} target={tgt} {info} cx={cx:.0f} win=[{a:.0f},{a + wd:.0f}] pieces={npc}')
    # (3) sparrow window
    r, t = run([kas, 'recompress', '--instance', inst, '--layout', cur, '--out', f'{out}/w.json', '--time', str(wsecs), '--threads', thr, '--win-width', str(wd), '--win-pitch', '1e7', '--rc-offset', str(a), '--attempt', '6', '--step0', '4', '--widen', '3', '--sep', '1.0015', '--seed', str(seed + rd)], env={'KAS_SIMPL_TOL': '1e-4'})
    j = jl(r); ew = j.get('excess_after'); 
    P(f'r{rd} window: init_ok={j.get("init_ok")} attempts={j.get("attempts")} succ={j.get("successes")} excess_after={ew} valid={j.get("valid")} ({t:.0f}s)')
    if j.get('init_ok') and ew is not None and (ew + L) < best + 0.01 and os.path.exists(f'{out}/w.json'):
        subprocess.run(['cp', f'{out}/w.json', f'{out}/w_in.json'])
        # (4) compact right away
        j2, t2 = compact(f'{out}/w_in.json', f'{out}/c2.json')
        if os.path.exists(f'{out}/c2.json'):
            e2 = extent(f'{out}/c2.json')
            P(f'r{rd} window+compact -> excess {e2 - L:.2f} ({t2:.0f}s)')
            if e2 < best:
                best = e2; subprocess.run(['cp', f'{out}/c2.json', cur])
    gain = hist[-1] - (best - L); hist.append(best - L)
    P(f'r{rd} round gain {gain:.2f} mm, excess now {best - L:.2f}, round {time.time() - t_round:.0f}s total {time.time() - t_all:.0f}s')
    nogain = nogain + 1 if gain < 1 else 0
    if best <= L: subprocess.run(['cp', cur, f'{out}/fit.json']); P('FIT'); break
    if nogain >= 3: P('stop: 3 rounds < 1 mm'); break
P('# curve', [round(x, 1) for x in hist])
