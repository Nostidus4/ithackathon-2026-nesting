import json, os, sys, random, statistics as st
R = '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d16/results/bench/v3_d16'
GRP = {'large': ['set_000583', 'set_000720', 'set_000888', 'set_000287'], 'medium': ['set_000408', 'set_000278'], 'small': ['set_000445', 'set_000101']}
def rd(path, o):
    if not os.path.exists(path): return
    for l in open(path):
        r = json.loads(l); o[(r['set'], r['k'], r['seed'])] = r['width']
def arm(a):
    o = {}
    rd(f'{R}/screen/{a}/results.jsonl', o)
    for d in ('k2s', 'k2a', 'k2b', 'k3'): rd(f'{R}/grid/{a}/{d}/results.jsonl', o)
    return o
def boot(v, n=4000):
    random.seed(1); m = sorted(st.median(random.choices(v, k=len(v))) for _ in range(n)); return m[int(.025 * n)], m[int(.975 * n)]
def stats(rs):
    if len(rs) < 2: return 'n<2'
    lo, hi = boot(rs); return f'n={len(rs)} med={st.median(rs):.4f} CI[{lo:.4f},{hi:.4f}] mean={st.mean(rs):.4f} W/T/L={sum(r<0.995 for r in rs)}/{sum(0.995<=r<=1.005 for r in rs)}/{sum(r>1.005 for r in rs)}'
b = arm('default')
for a in sys.argv[1:]:
    x = arm(a); keys = [k for k in x if k in b]
    print('==', a)
    print(' all  ', stats([x[k] / b[k] for k in keys]))
    for kk in (2, 3): print(f' k={kk}  ', stats([x[k] / b[k] for k in keys if k[1] == kk]))
    for g, ss in GRP.items(): print(f' {g:6}', stats([x[k] / b[k] for k in keys if k[0] in ss]))
