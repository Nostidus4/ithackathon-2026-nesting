"""D35: run the compaction portfolio (5 wall margins x <=3 lp+slp-rot passes each) on every distinct raw plan.
Offline compaction only (kas compact, single-threaded per job), 2 parallel jobs, nice -n 19 applied by caller."""
import glob, hashlib, json, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
R = '/Users/mac/Documents/ITHackathon'
KAS = R + '/results/bench/int3_t300/bin/kas'
OUT = R + '/results/bench/v3_d35'
MARGINS = ['5e-5', '1e-4', '5e-4', '7e-4', '1e-3']
PAT = re.compile(r'set_(\d+)_n(\d+)_ex([\d.]+)_(rc)?(\d+)\.json$')

def plans():
    seen = {}
    for f in sorted(glob.glob(R + '/results/bench/**/set_*_n*_ex*.json', recursive=True)):
        m = PAT.search(f)
        if not m or re.search(r'_(cur|lp|lpslp|stage1|stageit)\.json$', f): continue
        h = hashlib.sha1(open(f, 'rb').read()).hexdigest()
        if h in seen: continue
        seen[h] = dict(path=f, sid=m.group(1), n=int(m.group(2)), ex=float(m.group(3)), rc=bool(m.group(4)),
                       tag=f'{m.group(1)}_n{m.group(2)}_ex{m.group(3)}_{"rc" if m.group(4) else "p"}{m.group(5)}')
    return list(seen.values())

def job(a):
    p, m = a
    res_path = f'{OUT}/{p["tag"]}_m{m}.res.json'
    if os.path.exists(res_path): return json.load(open(res_path))
    inst = f'{R}/data/official_repo/train/set_{p["sid"]}.json'
    cur = p['path']; passes = []; best = None
    for k in range(1, 4):
        out = f'{OUT}/{p["tag"]}_m{m}_p{k}.json'
        env = dict(os.environ, KAS_RAW_OUT='1', KAS_LP_WALL=m)
        t = time.time()
        r = subprocess.run([KAS, 'compact', '--instance', inst, '--layout', cur, '--out', out,
                            '--compact-mode', 'lp+slp-rot', '--compact-time', '120'], env=env, capture_output=True, text=True)
        try: j = json.loads(r.stdout.strip().splitlines()[-1])
        except Exception: passes.append(dict(k=k, err=r.stderr[-200:])); break
        ea, eb = j['extent_after'], j['extent_before']
        passes.append(dict(k=k, before=eb - 6000, after=ea - 6000, secs=time.time() - t, valid=j.get('valid'), min_gap=j.get('min_gap'),
                           timed_out=bool(j.get('lp') and j['lp'].get('timed_out')), rej=j.get('lp') and j['lp'].get('rejected_steps')))
        if best is None or ea < best[0]: best = (ea, out)
        cur = out
        if eb - ea < 0.05: break
    rec = dict(tag=p['tag'], sid=p['sid'], n=p['n'], ex=p['ex'], margin=m, passes=passes,
               residual=None if best is None else best[0] - 6000, best_file=None if best is None else best[1],
               secs=sum(x.get('secs', 0) for x in passes))
    json.dump(rec, open(res_path, 'w'))
    print(rec['tag'], m, rec['residual'], round(rec['secs']), flush=True)
    return rec

if __name__ == '__main__':
    P = plans()
    if len(sys.argv) > 1: P = [p for p in P if p['sid'] in sys.argv[1:]]
    json.dump(P, open(OUT + '/plans.json', 'w'), indent=1)
    jobs = [(p, m) for p in P for m in MARGINS]
    with ThreadPoolExecutor(2) as ex: list(ex.map(job, jobs))
