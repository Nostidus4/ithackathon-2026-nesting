"""D8: compute D6 double lattices (reusing experiments/v3_d6/lattice.py from the v3-d6 worktree, read-only) for the
large types of the two extra sets (UB >= 35) that D6 did not cover."""
import sys, json, os, time
sys.path.insert(0, '/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d6/experiments/v3_d6')
import lattice as L
OUT = os.path.join(os.path.dirname(__file__), '../../results/bench/v3_d8/types')
TR = L.D
def area(v):
    return abs(sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v))))/2
for s in sys.argv[1].split(','):
    inst = json.load(open(f'{TR}{s}.json'))
    A = sum(area(p['vertices'])*p['quantity'] for p in inst['pieces'])
    for i, p in enumerate(inst['pieces']):
        a = area(p['vertices']); sh = a*p['quantity']/A
        if sh < 0.03: continue
        name = f'{s}_t{i}'; fn = f'{OUT}/{name}.json'
        if os.path.exists(fn): continue
        t = time.time()
        r = L.run_type(dict(set=s, type=i, name=name, share=sh, q=p['quantity']))
        json.dump(r, open(fn, 'w'))
        print(name, f"share={sh:.3f} double={max([l['dens'] for l in r['double']] or [0]):.3f} {time.time()-t:.0f}s", flush=True)
