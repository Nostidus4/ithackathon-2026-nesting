import sys, json, math, time, random, os, copy
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/experiments/v3_d30')
from d30lib import *
import chainlib

def cluster_angles(inst, items, pid, own, rng, nmax=8, dense=0.0):
    ths = [it['th'] % (2 * math.pi) for it in items if it['pid'] == pid]
    out = []   # (theta, count)
    for t in ths:
        for o in out:
            d = abs((o[0] - t + math.pi) % (2 * math.pi) - math.pi)
            if d < math.radians(1.0): o[1] += 1; break
        else: out.append([t, 1])
    out.sort(key=lambda o: -o[1])
    angs = [o[0] for o in out[:nmax]]
    for t in own:
        angs += [t % (2 * math.pi), (t + math.pi) % (2 * math.pi)]
    res = []
    for t in angs:
        if all(abs((r - t + math.pi) % (2 * math.pi) - math.pi) > math.radians(0.5) for r in res): res.append(t)
    res = res[:12]
    if dense > 0 and pid not in inst.small:
        t = rng.uniform(0, dense)
        while t < 2 * math.pi:
            res.append(t); t += dense
    return res

def d30_step(inst, items, X, xc, k, delta, rng, tlim, workers, log, extra_rounds=1, kcap=4, tag='', dense=0.0, gmode='slab', nfar=0):
    rec = dict(xc=xc, k=k, delta=delta)
    t0 = time.time()
    grp, right = (make_group_slab if gmode == 'slab' else make_group)(inst, items, xc, k)
    Xn = X - delta
    def shifted(i):
        return Polygon(items[i]['V'] - np.array([delta, 0.0])) if i in right else Polygon(items[i]['V'])
    polys = {i: shifted(i) for i in range(len(items)) if i not in grp}
    # add colliding right pieces to group
    left = [i for i in polys if i not in right]
    while True:
        lt = STRtree([polys[i] for i in left]) if left else None
        add = set()
        for i in right:
            if i in grp: continue
            if lt is not None and len(lt.query(polys[i], predicate='dwithin', distance=1.0005)) > 0: add.add(i)
        if not add: break
        grp |= add
        for i in add: polys.pop(i)
        if len(grp) > k + kcap:
            rec.update(status='GROUP_TOO_BIG', gsize=len(grp)); return None, rec
    right = {i for i in right if i not in grp}
    rec['gsize'] = len(grp); rec['nsmall_grp'] = sum(items[i]['pid'] in inst.small for i in grp)
    fixed_polys = [polys[i] for i in polys]
    gx0 = min(items[i]['V'][:, 0].min() for i in grp); gx1 = max(items[i]['V'][:, 0].max() for i in grp)
    win = (max(0.0, gx0 - 100), min(Xn, gx1 - delta + 100))
    need = {}
    for i in grp: need[items[i]['pid']] = need.get(items[i]['pid'], 0) + 1
    angles = {pid: cluster_angles(inst, items, pid, [items[i]['th'] for i in grp if items[i]['pid'] == pid], rng, dense=dense) for pid in need}
    cands = gen_candidates(inst, items, grp, fixed_polys, win, Xn, angles, rng, delta_hint=max(min(delta, 8.0), 0.25))
    # own original poses of group members: shifted-right members would need shifting; originals only valid if feasible
    rec['gen_secs'] = round(time.time() - t0, 1)
    rec['ncand'] = {p: len(v) for p, v in cands.items()}
    orig = {pid: [(items[i]['cx'], items[i]['cy'], items[i]['th']) for i in grp if items[i]['pid'] == pid] for pid in need}
    rec['nfar_req'] = nfar
    st, chosen, stats = solve_cpsat(cands, need, tlim, workers, orig=orig, nfar=nfar)
    rounds = [(st, stats)]
    r = 0
    while st not in ('OPTIMAL', 'FEASIBLE') and r < extra_rounds:
        r += 1
        st2, ch2, stats2 = solve_cpsat(cands, need, min(tlim, 20), workers, maximize_cover=True, obj_x=False)
        placed = [(pid, c) for pid in ch2 for c in ch2[pid]]
        rounds.append((f'COVER{len(placed)}/{len(grp)}', stats2))
        unplaced = {pid: need[pid] - len(ch2[pid]) for pid in need if need[pid] > len(ch2[pid])}
        if not unplaced: break
        # column generation: new candidates for unplaced types around the partial assignment
        extra_fixed = fixed_polys + [c[3] for _, c in placed]
        angs2 = {}
        for pid in unplaced:
            base = angles[pid]; angs2[pid] = base + [rng.uniform(0, 2 * math.pi) for _ in range(6)]
        fake = {i for i in grp if items[i]['pid'] in unplaced}
        newc = gen_candidates(inst, items, fake, extra_fixed, win, Xn, angs2, rng, nseed=60, rand_extra=40)
        # for equality model need candidates for all types: keep old pool; add new for unplaced (will be rechecked by conflicts)
        for pid, l in newc.items(): cands[pid] = cands[pid] + l
        rec.setdefault('cg', []).append({p: len(v) for p, v in newc.items()})
        st, chosen, stats = solve_cpsat(cands, need, tlim, workers, orig=orig, nfar=nfar)
        rounds.append((st, stats))
    rec['rounds'] = [(a, b) for a, b in rounds]
    rec['status'] = st; rec['total_secs'] = round(time.time() - t0, 1)
    if st not in ('OPTIMAL', 'FEASIBLE'): return None, rec
    new = []
    cnt = {p: 0 for p in need}
    for i, it in enumerate(items):
        if i in grp:
            pid = it['pid']; c = chosen[pid][cnt[pid]]; cnt[pid] += 1
            V = inst.pose(pid, c[0], c[1], c[2])
            new.append(dict(set_id=it['set_id'], pid=pid, V=V, cx=c[0], cy=c[1], th=c[2]))
        elif i in right:
            new.append(dict(it, V=it['V'] - np.array([delta, 0.0]), cx=it['cx'] - delta))
        else: new.append(it)
    rec['grp'] = sorted(grp); rec['right'] = sorted(right)
    rec['grp'] = sorted(grp); rec['right'] = sorted(right)
    return new, rec

def ls_share(inst, items, grp, op):
    xs0 = min(items[i]['V'][:, 0].min() for i in grp); xs1 = max(items[i]['V'][:, 0].max() for i in grp)
    w = op.intersection(box(xs0 - 5, 0, xs1 + 5, H))
    tot = sm = 0.0
    for i, it in enumerate(items):
        if it['V'][:, 0].max() < xs0 - 20 or it['V'][:, 0].min() > xs1 + 20: continue
        a = Polygon(it['V']).buffer(12).intersection(w).area
        tot += a
        if it['pid'] in inst.small: sm += a
    return (sm / tot if tot > 0 else None), w.area

def run_arm(sid, start, mode, configs, deltas, seed, outprefix, tlim=15, workers=2, log=print):
    """configs: list of (k, dense_deg). mode A: loss-targeted regions (top-void, non-overlapping); B: random centre."""
    inst = Inst(sid, start)
    rng = random.Random(seed); items = inst.items
    instp = f'{R}/data/official_repo/train/set_{sid}.json'
    t0 = time.time(); X = extent_of(items); X0 = X
    recs = []; tried = []
    for r, (k, dense) in enumerate(configs):
        xs, sc, op, polys = void_scores(inst, items, X)
        if mode == 'A':
            regs = [rg for rg in pick_regions(xs, sc, 8, X=X) if all(abs(rg[0] - t) > 400 for t in tried)]
            if not regs: break
            xc, vs = regs[0]
        else:
            xc = rng.uniform(600, X - 600); vs = float(np.interp(xc, xs, sc))
        tried.append(xc)
        grp0, _ = make_group_slab(inst, items, xc, k)
        lsh, wa = ls_share(inst, items, grp0, op)
        best = None
        for d in deltas:
            new, rec = d30_step(inst, items, X, xc, k, d, rng, tlim, workers, log, dense=math.radians(dense))
            rec.update(region_void=vs, mode=mode, ls_share=lsh, win_void=wa, dense=dense)
            recs.append(rec)
            ok = False
            if new is not None:
                tmp = f'{outprefix}_r{r}_d{d}.json'; write_layout(new, tmp)
                v = chainlib.validate(instp, tmp)
                codes = set((v.get('codes') or {}).keys())
                ok = bool(codes <= {'OUT_OF_SHEET'} and (v.get('min_gap') or 0) >= 1.0 and 'raw' not in v and len(new) == len(items))
                rec['valid'] = ok; rec['min_gap'] = v.get('min_gap'); rec['extent'] = extent_of(new)
            log(json.dumps({kk: vv for kk, vv in rec.items() if kk not in ('rounds', 'cg')}, default=str) + ' ' + str([a for a, b in rec.get('rounds', [])]))
            if not ok:
                continue
            best = (new, d, tmp)
        if best:
            items = best[0]; X = extent_of(items); inst.items = items; log(f'  config {r} accepted delta={best[1]} X={X:.2f}')
    write_layout(items, f'{outprefix}_final.json')
    return f'{outprefix}_final.json', recs, X0, X, time.time() - t0
