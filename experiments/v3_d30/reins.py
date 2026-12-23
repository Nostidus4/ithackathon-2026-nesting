"""Remove small set S, optionally LP-compact remainder, re-insert S anywhere (CP-SAT over candidate poses), then chain."""
import sys, json, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30run import *
import chainlib
O = R + '/results/bench/v3_d30'

def reinsert(inst, items0, S, base_path, Xlim, rng, tlim=40, forbid_orig=False, nang=10, res=2.0):
    b = json.load(open(base_path))['placements']
    assert len(b) == len(items0) - len(S)
    fixed = [Polygon(p['vertices']) for p in b]
    need = {}
    for i in S: need[items0[i]['pid']] = need.get(items0[i]['pid'], 0) + 1
    angs = {pid: cluster_angles(inst, items0, pid, [items0[i]['th'] for i in S if items0[i]['pid'] == pid], rng)[:nang] for pid in need}
    t0 = time.time()
    cands = gen_candidates(inst, items0, set(S), fixed, (0.0, Xlim), Xlim, angs, rng, res=res, nseed=70, rand_extra=20, cap=250, nrep=0, cellseeds=True, local=False)
    gen = time.time() - t0
    if forbid_orig:
        for pid in cands:
            ors = [(items0[i]['cx'], items0[i]['cy']) for i in S if items0[i]['pid'] == pid]
            cands[pid] = [c for c in cands[pid] if all(math.hypot(c[0] - o[0], c[1] - o[1]) > 30 for o in ors)]
    st, ch, stats = solve_cpsat(cands, need, tlim, 2, obj_x=True)
    info = dict(S=list(S), status=st, ncand_by_type={p: len(v) for p, v in cands.items()}, gen=round(gen, 1), **stats)
    if st not in ('OPTIMAL', 'FEASIBLE'): return None, info
    new = []; cnt = {p: 0 for p in need}; bp = iter(b); where = []
    for j, it in enumerate(items0):
        if j in S:
            c = ch[it['pid']][cnt[it['pid']]]; cnt[it['pid']] += 1
            new.append(dict(set_id=it['set_id'], pid=it['pid'], V=inst.pose(it['pid'], c[0], c[1], c[2]), cx=c[0], cy=c[1], th=c[2]))
            where.append(dict(pid=it['pid'], from_x=round(it['cx']), to_x=round(c[0]), dx=round(c[0] - it['cx'])))
        else:
            p = next(bp); new.append(dict(set_id=p['set_id'], pid=p['piece_id'], V=np.array(p['vertices']), cx=it['cx'], cy=it['cy'], th=it['th']))
    info['where'] = where
    return new, info

def trial(inst, items, S, tag, mode, rng, instp, margins=('1e-4', '5e-4', '1e-3', '7e-4')):
    X = extent_of(items)
    rest = [it for j, it in enumerate(items) if j not in S]
    p0 = f'{O}/runs/rs_{tag}.json'; write_layout(rest, p0)
    rec = dict(tag=tag, S=list(S), mode=mode, pids=[items[i]['pid'] for i in S], X0=X)
    if mode == 'a':
        ea, eb, dt = chainlib.compact(instp, p0, p0 + '.c.json', '5e-4', ctime=60)
        rec['G_potential'] = X - ea if ea else None; base = p0 + '.c.json'; Xlim = 6000.0
    else:
        base = p0; Xlim = X
    new, info = reinsert(inst, items, S, base, Xlim, rng, forbid_orig=(mode == 'b'))
    rec['cp'] = info
    if new is None: return rec
    fp = f'{O}/runs/rs_{tag}_new.json'; write_layout(new, fp)
    v = chainlib.validate(instp, fp); codes = set((v.get('codes') or {}).keys())
    rec['valid_pre'] = bool(codes <= {'OUT_OF_SHEET'} and (v.get('min_gap') or 0) >= 1.0); rec['extent_pre'] = extent_of(new)
    if not rec['valid_pre']: return rec
    best, e, secs, _ = chainlib.chain(instp, fp, f'{O}/runs/rs_{tag}_ch', margins=list(margins), log=print)
    v = chainlib.validate(instp, best); codes = set((v.get('codes') or {}).keys())
    rec['final_extent'] = e; rec['final_codes'] = sorted(codes); rec['final_minGap'] = v.get('min_gap'); rec['final_path'] = best
    return rec

if __name__ == '__main__':
    sid, start, mode, Sarg = sys.argv[1:5]
    instp = f'{R}/data/official_repo/train/set_{sid}.json'
    inst = Inst(sid, start); items = inst.items
    S = [int(x) for x in Sarg.split(',')]
    rec = trial(inst, items, S, f'{sid}_{mode}_' + '-'.join(map(str, S)), mode, random.Random(5), instp)
    print('REC', json.dumps(rec, default=str), flush=True)
    open(f'{O}/reins.jsonl', 'a').write(json.dumps(rec, default=str) + '\n')
