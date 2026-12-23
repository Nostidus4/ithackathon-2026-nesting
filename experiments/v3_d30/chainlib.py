"""Offline compaction chain (control arm): repeated lp+slp-rot passes over wall margins. Single-threaded (kas compact)."""
import json, os, subprocess, sys, time
R = '/Users/mac/Documents/ITHackathon'
KAS = R + '/results/bench/int3_t300/bin/kas'
MARGINS = ['1e-4', '5e-4', '1e-3', '7e-4', '5e-5']

def compact(inst, layout, out, margin, ctime=120):
    env = dict(os.environ, KAS_RAW_OUT='1', KAS_LP_WALL=margin)
    t = time.time()
    r = subprocess.run([KAS, 'compact', '--instance', inst, '--layout', layout, '--out', out,
                        '--compact-mode', 'lp+slp-rot', '--compact-time', str(ctime)],
                       env=env, capture_output=True, text=True)
    try:
        j = json.loads(r.stdout)
        return j['extent_after'], j['extent_before'], time.time() - t
    except Exception:
        return None, None, time.time() - t

def extent(path):
    j = json.load(open(path))
    return max(v[0] for p in j['placements'] for v in p['vertices'])

def validate(inst, layout):
    r = subprocess.run([KAS, 'validate', '--instance', inst, '--output', layout, '--json'], capture_output=True, text=True)
    try:
        return json.loads(r.stdout)
    except Exception:
        return {'raw': r.stdout[-300:], 'err': r.stderr[-300:]}

def chain(inst, start, prefix, margins=MARGINS, passes=1, log=None):
    """sequential: each pass starts from the previous output; returns (best_path, best_extent, secs)."""
    cur = start; t0 = time.time(); best = (extent(start), start); trace = []
    k = 0
    for m in margins:
        for p in range(passes):
            k += 1; out = f'{prefix}_{k}.json'
            ea, eb, dt = compact(inst, cur, out, m)
            trace.append((m, ea, round(dt, 1)))
            if ea is None or not os.path.exists(out): break
            cur = out
            if ea < best[0] - 1e-9: best = (ea, out)
            if eb is not None and eb - ea < 0.05: break
    if log: log(f'chain {prefix}: ' + ' '.join(f'{m}:{ea if ea is None else round(ea,2)}' for m, ea, _ in trace) + f' best={best[0]:.3f} secs={time.time()-t0:.0f}')
    return best[1], best[0], time.time() - t0, trace

if __name__ == '__main__':
    inst, start, prefix = sys.argv[1:4]
    p, e, s, tr = chain(inst, start, prefix, log=print)
    print(p, e, s)
