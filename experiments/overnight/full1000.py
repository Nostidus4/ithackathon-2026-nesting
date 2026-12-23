"""Resume KAS seed 0 across train, revalidating stored solutions. Run from any directory."""
import csv, fcntl, hashlib, json, re, statistics, subprocess, sys
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[2]
bench = root/'results/bench'
data = root/'results/dataset_analysis'
train = root/'data/official_repo/train'
out = bench/'full1000'
out.mkdir(exist_ok=True)
binary = bench/'compare/bin/kas'
digest = hashlib.sha256(binary.read_bytes()).hexdigest()
assert digest.startswith('ee7b10a3074e8c5f')
lock = (out/'run.lock').open('a')
fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
areas = {r['set']:float(r['set_area']) for r in csv.DictReader((data/'sets.csv').open())}
assert set(areas) == {f'set_{i:06}' for i in range(1000)} == {p.stem for p in train.glob('set_*.json')}
groups = {'dev200':json.loads((data/'split.json').read_text())['dev']}
for g in ['eval200','fresh150']:
    groups[g] = json.loads((data/(g+'.json')).read_text())['sets']
used = {s for ids in groups.values() for s in ids}
assert len(used) == sum(map(len,groups.values())) == 550 and used <= areas.keys()
groups['remaining450'] = sorted(areas.keys()-used)
rows = []

def save():
    done = len(rows)==1000
    name = 'BTC_1000' if done else 'partial'
    temp = out/'tmp.csv'
    with temp.open('w',newline='') as fp:
        w = csv.writer(fp)
        w.writerow(['id','group','valid','n','kit_mm2','xmax_mm','util_used_pct','util_sheet_pct','output'])
        w.writerows(rows)
    temp.replace(out/(name+'.csv'))
    lines = [datetime.now().astimezone().isoformat(),f'Validated {len(rows)}/1000 | seed 0 | 100 s | 8 threads',
             'New runs and validator SHA256 '+digest,
             'Arithmetic mean per file: 100*n*kit_mm2/(1500*length_mm). Used length=xmax, full sheet length=6000.']
    for group in [*groups,'ALL']:
        rs = [r for r in rows if group=='ALL' or r[1]==group]
        if rs:
            lines.append(f'{group} N={len(rs)} used={statistics.mean(r[6] for r in rs):.6f}% sheet={statistics.mean(r[7] for r in rs):.6f}%')
    tmp = out/'status.tmp'
    tmp.write_text('\n'.join(lines)+'\n')
    tmp.replace(out/'status.txt')
    print(lines[0],lines[-1],flush=True)

for group, ids in groups.items():
    new = group=='remaining450'
    folder = out if new else bench/group/'s0'
    if group=='dev200':
        folder = folder/'new'
    for s in ids:
        instance = train/(s+'.json')
        solution = folder/(s+'.json')
        log = folder/(s+'.log')
        pending = new and not solution.exists()
        path = solution
        if pending:
            if '--audit' in sys.argv:
                break
            print(datetime.now(), 'Running',s,flush=True)
            path = out/(s+'.tmp.json')
            with log.open('w') as fp:
                subprocess.run([binary,'--input',instance,'--output',path,'--time','100','--seed','0','--threads','8'],stderr=fp,check=True,timeout=180)
        assert 'threads=8 budget=100s' in log.read_text(), s
        v = json.loads(subprocess.check_output([binary,'validate','--instance',instance,'--output',path,'--json']))
        assert v['valid'] and v['n_errors']==0, s
        xmax = max(x for p in json.loads(path.read_text())['placements'] for x,y in p['vertices'])
        if pending:
            path.replace(solution)
        a = areas[s]
        b = v['n']*a/15
        rows.append([s,group,True,v['n'],a,xmax,b/xmax,b/6000,str(solution.relative_to(root))])
        if new or len(rows)%50==0:
            save()
    save()
