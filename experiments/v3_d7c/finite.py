"""B: honest finite-size density of one large type (double lattice) in rectangles; angle sweep 1 deg + refinement + offset refinement."""
import sys, json, time
from common import *
WINS = [('6000x1500',6000,1500),('3000x1500',3000,1500),('1500x1500',1500,1500),('6000x750',6000,750),('6000x500',6000,500)]

def best_for(r, Lx, Ly):
    lat = r['lat']
    cand = set(np.round(np.deg2rad(np.arange(0,180,1.0)),9))
    for vv in (lat['v1'], lat['v2'], np.array(lat['v1'])-np.array(lat['v2']), np.array(lat['v1'])+np.array(lat['v2'])):
        a0 = math.atan2(vv[1], vv[0])
        for tg in (0, math.pi/2): cand.add(round((tg-a0) % math.pi, 9))
    sc = sorted(((count(r,p,Lx,Ly,m=10)[0], p) for p in cand), reverse=True)
    best = sc[0]
    for c0, p0 in sc[:4]:
        for q in np.deg2rad(np.arange(-1.0, 1.01, 0.1)):
            c, _ = count(r, p0+q, Lx, Ly, m=10)
            if c > best[0]: best = (c, p0+q)
    c, off = count(r, best[1], Lx, Ly, m=28)
    return c, best[1], off

if __name__ == '__main__':
    shard, nsh = int(sys.argv[1]), int(sys.argv[2])
    out = {}
    types = load_types(0.03)
    fn = f'/Users/mac/Documents/ITHackathon/.claude/worktrees/v3-d7c/results/bench/v3_d7c/finite_{shard}.json'
    import os; os.makedirs(os.path.dirname(fn), exist_ok=True)
    for i, r in enumerate(types):
        if i % nsh != shard: continue
        t = time.time(); A = r['area']; rec = dict(set=r['set'], type=r['type'], share=r['share'], area=A, inf=r['lat']['dens'], cell=r['lat']['cell'])
        rec['d6strip'] = {w: r['lat']['strip'][w]['n']*A/(int(w)*1500) for w in r['lat']['strip']}
        for name, Lx, Ly in WINS:
            c, phi, off = best_for(r, Lx, Ly)
            rec[name] = dict(n=c, dens=c*A/(Lx*Ly), phi=float(phi), off=[float(off[0]), float(off[1])])
        out[f"{r['set']}_t{r['type']}"] = rec
        json.dump(out, open(fn,'w'))
        print(r['set'], r['type'], f"share={r['share']:.3f} inf={rec['inf']:.3f} " + ' '.join(f"{n}={rec[n]['dens']:.3f}" for n,_,_ in WINS), f"{time.time()-t:.0f}s", flush=True)
