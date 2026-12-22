"""Phase 2: composer along x.  usage: phase2.py SET THR [--t 60] [--ks 2,3,4]
Reads results/bench/v3_d10/phase1_1500.jsonl (patterns), builds column regions per type with rho>=THR, remainder strip via blk,
searches largest n with total length <= 6000, writes official output to results/bench/v3_d10/out/<set>_t<THR>.json (+json summary)."""
import json, sys, os, math, itertools, subprocess, time, glob
import numpy as np
import shapely
from shapely.geometry import Polygon
from shapely import affinity
from shapely.ops import unary_union
import pat

R = '/Users/mac/Documents/ITHackathon/'
WT = R + '.claude/worktrees/v3-d10/'
TRAIN = R + 'data/official_repo/train/'
OUTD = WT + 'results/bench/v3_d10/'
L, W = 6000.0, 1500.0
BLK = R + 'kas/target/release/blk'
KAS = R + 'kas/target/release/kas'


def load_inst(s):
    return json.load(open(TRAIN + s + '.json'))


def gen_region(p, info, N, Wb=W):
    """N pieces of the pattern, trimmed at the last column from the top. returns list of polys (minx=0), count per column."""
    th, phi = info['th'], info['phi']
    m = [pat.rot_norm(p, th)] if phi is None else pat.motif_pair(p, th, phi)
    pcs, _ = pat.stack_column(m, Wb)
    cols = []
    if info['kind'] == 'same':
        i = 0
        while sum(len(c) for c in cols) < N:
            cols.append([affinity.translate(q, i * info['d1'], 0) for q in pcs]); i += 1
    else:
        Bp = pat.make_B(pcs, Wb, info['rot'], info['s'])
        per = info['d1'] + info['d2']
        i = 0
        while sum(len(c) for c in cols) < N:
            cols.append([affinity.translate(q, i * per, 0) for q in pcs])
            if sum(len(c) for c in cols) >= N: break
            cols.append([affinity.translate(q, i * per + info['d1'], 0) for q in Bp]); i += 1
    surplus = sum(len(c) for c in cols) - N
    last = sorted(cols[-1], key=lambda q: -q.bounds[3])
    keep = last[surplus:]
    cols[-1] = keep
    polys = [q for c in cols for q in c]
    x0 = min(q.bounds[0] for q in polys)
    return [affinity.translate(q, -x0, 0) for q in polys]


def extent(polys):
    return max(q.bounds[2] for q in polys)


def rot180_region(polys):
    x0 = min(q.bounds[0] for q in polys); x1 = max(q.bounds[2] for q in polys)
    out = [affinity.rotate(q, 180, origin=((x0 + x1) / 2, W / 2)) for q in polys]
    return [affinity.translate(q, -min(q.bounds[0] for q in out), 0) for q in out]


def seam(A, B, win=700.0):
    """shift for region B (its own minx=0) so first-contact with A (nested). returns shift t."""
    ax = max(q.bounds[2] for q in A)
    As = unary_union([q for q in A if q.bounds[2] >= ax - win])
    Bs = unary_union([q for q in B if q.bounds[0] <= win])
    t = pat.nested_pitch(As, Bs, scan_w=min(win, Bs.bounds[2] - Bs.bounds[0]))
    return t


def concat(regions, rots):
    """regions: list of polys lists; rots: bool list; returns combined polys."""
    out = []
    for r, rt in zip(regions, rots):
        r = rot180_region(r) if rt else r
        if not out:
            out = list(r)
            continue
        t = seam(out, r)
        out += [affinity.translate(q, t, 0) for q in r]
    return out


def best_order(regions):
    best = None
    idx = list(range(len(regions)))
    for perm in itertools.permutations(idx):
        for rts in itertools.product([False, True], repeat=len(perm)):
            if rts[0]:
                continue
            c = concat([regions[i] for i in perm], list(rts))
            e = extent(c)
            if best is None or e < best[0]:
                best = (e, c, perm, rts)
        if len(idx) > 3:
            break
    return best


# ---------- remainder via blk
def make_rem_instance(s, rem_idx, tag):
    d = load_inst(s)
    d2 = {k: v for k, v in d.items() if k != 'pieces'}
    d2['pieces'] = [d['pieces'][i] for i in rem_idx]
    name = f'v3d10_{s}_{tag}'
    json.dump(d2, open(TRAIN + name + '.json', 'w'))
    return name


def run_blk(name, ks, t, workers=2, jobs=2, seed=0):
    out = OUTD + 'blk_' + name
    cmd = [BLK, 'batch', '--sets', name, '--k', ','.join(map(str, ks)), '--seeds', str(seed), '--t', str(t), '--workers', str(workers), '--jobs', str(jobs), '--out', out]
    subprocess.run(cmd, check=True, capture_output=True)
    res = {}
    for l in open(out + '/results.jsonl'):
        r = json.loads(l)
        if r['set'] == name and r['seed'] == seed and r['T'] == t:
            res[r['k']] = r
    blocks = {}
    for k, r in res.items():
        key = f"{name}_k{k}_T{t}_s{seed}"
        o = json.load(open(f'{out}/official/{key}.json'))
        polys = [Polygon(pl['vertices']) for pl in o['placements']]
        n_sets = len({pl['set_id'] for pl in o['placements']})
        if n_sets != k or not polys:
            continue
        x0 = min(q.bounds[0] for q in polys)
        blocks[k] = [affinity.translate(q, -x0, 0) for q in polys]
        # remember ids per piece (type)
        blocks[k] = (blocks[k], [pl['piece_id'] for pl in o['placements']])
    return blocks


def compose_blocks(blocks, n):
    """DP: choose multiset of block ks summing to n minimising sum of widths."""
    w = {k: extent(b[0]) for k, b in blocks.items()}
    INF = 1e18
    dp = [0.0] + [INF] * n
    ch = [None] * (n + 1)
    for i in range(1, n + 1):
        for k, wk in w.items():
            if k <= i and dp[i - k] + wk < dp[i]:
                dp[i] = dp[i - k] + wk; ch[i] = k
    if dp[n] >= INF:
        return None
    seq = []
    i = n
    while i > 0:
        seq.append(ch[i]); i -= ch[i]
    return seq


def build_blocks_strip(blocks, seq):
    """returns (polys, ids)"""
    polys, ids = [], []
    for k in seq:
        b, bid = blocks[k]
        if not polys:
            polys, ids = list(b), list(bid); continue
        t = seam(polys, b)
        polys += [affinity.translate(q, t, 0) for q in b]; ids += bid
    return polys, ids


def write_output(inst, items, path):
    """items: list of (piece_id, poly). assign set ids round-robin so each set gets exactly q copies."""
    by = {}
    for pid, q in items:
        by.setdefault(pid, []).append(q)
    qty = {pc['id']: pc['quantity'] for pc in inst['pieces']}
    pls = []
    for pid, lst in by.items():
        q = qty[pid]
        assert len(lst) % q == 0, (pid, len(lst), q)
        for i, poly in enumerate(lst):
            sid = i // q + 1
            pls.append({'set_id': sid, 'piece_id': pid, 'vertices': [list(c) for c in list(poly.exterior.coords)[:-1]]})
    json.dump({'placements': pls}, open(path, 'w'))
    return len(lst) // q if by else 0


def validate(s, path):
    inst = TRAIN + s + '.json'
    r = subprocess.run([KAS, 'validate', '--instance', inst, '--output', path, '--json'], capture_output=True, text=True)
    try:
        kj = json.loads(r.stdout)
    except Exception:
        kj = {'raw': r.stdout[:200] + r.stderr[:200]}
    r2 = subprocess.run([R + '.venv/bin/python', '-c',
                         f"import sys,json;sys.path.insert(0,'{R}src');from nesting.instance import load_instance;from nesting.validate import validate;"
                         f"i=load_instance('{inst}');r=validate(i,'{path}');print(json.dumps({{'valid':bool(r['valid']),'n':int(r['n'])}}))"],
                        capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': R + 'src'})
    return kj, r2.stdout.strip() or r2.stderr[-300:]


TAG = 'x'


def main():
    s = sys.argv[1]; thr = float(sys.argv[2])
    global TAG
    TAG = ('g%d' % round(-thr * 100)) if thr < 0 else 't%d' % round(thr * 100)
    t = int(sys.argv[sys.argv.index('--t') + 1]) if '--t' in sys.argv else 60
    ks = [int(x) for x in (sys.argv[sys.argv.index('--ks') + 1] if '--ks' in sys.argv else '2,3,4').split(',')]
    inst = load_inst(s)
    pieces = [(pc['id'], pc['quantity'], Polygon(pc['vertices'])) for pc in inst['pieces']]
    ph = {}
    for l in open(OUTD + 'phase1_1500.jsonl'):
        r = json.loads(l)
        if r['set'] == s and r.get('info') and r.get('verified'):
            ph[r['idx']] = r
    base0 = {b['set']: b for b in json.load(open(R + 'results/dataset_analysis/dev50.json'))['baseline']}[s]
    if thr < 0:   # gain mode: type becomes a column region only if its region is shorter than N*A/(rho_rem*W) by > 20 mm at n_base+1
        col_idx = []
        for i, r in ph.items():
            N = (base0['n'] + 1) * pieces[i][1]
            reg = gen_region(pieces[i][2], r['info'], N)
            g = N * pieces[i][2].area / (-thr * W) - extent(reg)
            print('gain', pieces[i][0], round(r['rho'], 3), round(g), flush=True)
            if g > 20:
                col_idx.append(i)
    else:
        col_idx = [i for i, r in ph.items() if r['rho'] >= thr]
    rem_idx = [i for i in range(len(pieces)) if i not in col_idx]
    base = {b['set']: b for b in json.load(open(R + 'results/dataset_analysis/dev50.json'))['baseline']}[s]
    print(s, 'col types', [(pieces[i][0], round(ph[i]['rho'], 3)) for i in col_idx], 'rem', len(rem_idx), flush=True)
    blocks = {}
    name = None
    if rem_idx:
        name = make_rem_instance(s, rem_idx, TAG)
        try:
            blocks = run_blk(name, ks, t)
        finally:
            for f in glob.glob(TRAIN + 'v3d10_*.json'):
                os.remove(f)
    best = None
    ub = base['ub']
    for n in range(ub, 0, -1):
        regions = [gen_region(pieces[i][2], ph[i]['info'], n * pieces[i][1]) for i in col_idx]
        lens = sum(extent(r) for r in regions)
        seq = compose_blocks(blocks, n) if rem_idx else []
        if rem_idx and seq is None:
            continue
        if rem_idx:
            remw = sum(extent(blocks[k][0]) for k in seq)
        else:
            remw = 0
        if lens + remw > L + 300:
            continue   # crude pre-filter; real seams shrink length by up to a few hundred mm
        if regions:
            e, comp, perm, rts = best_order(regions)
        else:
            e, comp, perm, rts = 0, [], (), ()
        items = []
        # piece ids for column regions
        cp = []
        for pos, i in enumerate(perm):
            pass
        # rebuild with ids: concat order = perm; recompute using same ops
        polys_ids = []
        regs = []
        for i in perm:
            regs.append((pieces[i][0], None))
        # polys of comp in order of concatenation: region j has len N_j pieces
        off = 0
        for j, pj in enumerate(perm):
            i = col_idx[pj]
            Nj = n * pieces[i][1]
            for q in comp[off:off + Nj]:
                items.append((pieces[i][0], q))
            off += Nj
        if rem_idx:
            bp, bid = build_blocks_strip(blocks, seq)
            if comp:
                tseam = seam(comp, bp)
                bp = [affinity.translate(q, tseam, 0) for q in bp]
            items += list(zip(bid, bp))
        total = max(q.bounds[2] for _, q in items)
        if total <= L - 1e-6:
            best = (n, total, items, perm, rts, seq)
            break
    if best is None:
        print('no feasible n'); return
    n, total, items, perm, rts, seq = best
    os.makedirs(OUTD + 'out', exist_ok=True)
    path = OUTD + f'out/{s}_{TAG}.json'
    write_output(inst, items, path)
    kj, pj = validate(s, path)
    res = dict(set=s, thr=thr, n_new=n, n_base=base['n'], ub=ub, length=total, col=[pieces[col_idx[j]][0] for j in perm], rots=list(rts), blocks=seq,
               kas=kj, py=pj, A=base['A'], util_new=n * base['A'] / (L * W), util_base=base['util'])
    print(json.dumps(res), flush=True)
    open(OUTD + 'phase2.jsonl', 'a').write(json.dumps(res) + '\n')


if __name__ == '__main__':
    main()
