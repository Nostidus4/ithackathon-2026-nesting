"""Paired time-to-target and quality from local worktree logs. Run at repo root."""
import csv
import json
import math
from pathlib import Path
from statistics import median, mean

root = Path('.claude/worktrees')
out = Path('results/dataset_analysis')


def read(d, folders):
    base = root/f'v3-d{d}/results/bench/v3_d{d}'
    rows = {}
    for f in folders:
        for line in (base/f/'results.jsonl').read_text().splitlines():
            r = json.loads(line)
            key = (r['set'], r['k'], r['seed'], r['T'])
            assert r["trace"]  # Last record wins, matching D17 for repeated keys.
            rows[key] = r
    return rows


def width(r,t):
    return min(w for s,w in r['trace'] if s <= t)


def grid(arm):
    return read(16,[f'screen/{arm}']+[f'grid/{arm}/{sub}' for sub in ('k2a','k2b','k3')])


def compare(label, a, b):
    assert a.keys() == b.keys()
    rows = []
    for key in sorted(a):
        s,k,seed,T = key
        x,y = a[key], b[key]
        target = 1.01*x['sp_width']
        def hit(r):
            return next((t for t,w in r['trace'] if w<=target and t<=T),None)
        rows.append(dict(arm=label,name=s,k=k,seed=seed,T=T,
                         start=y['trace'][0][1]/x['trace'][0][1],
                         sec2=width(y,2)/width(x,2),sec10=width(y,10)/width(x,10),
                         half=width(y,T/2)/width(x,T/2),end=y['width']/x['width'],
                         base_hit=hit(x),arm_hit=hit(y)))
    for k in sorted({r['k'] for r in rows}):
        sub = [r for r in rows if r['k']==k]
        print(label,k,len(sub), 'median ratios',*[round(median(r[j] for r in sub),4)
              for j in ('start','sec2','sec10','half','end')])
        for j in ['base_hit','arm_hit']:
            print(j,sum(r[j] is not None for r in sub),round(median(
                r[j] if r[j] is not None else r['T'] for r in sub),2))
        print('strictly narrower at 10s and end',*[sum(r[j]<1 for r in sub) for j in ('sec10','end')])
    return rows


if __name__ == '__main__':
    base = grid('default')
    rows = compare('S3',base,grid('S3'))
    rows += compare('rot8',read(17,['default','confirm/default']),read(17,['rot8','confirm/rot8']))
    rows += compare('poles',read(9,['i2_default','default_s23']),read(9,['i2_pl','poles_lo_s23']))
    with (out/'seed_structure.csv').open('w',newline='') as fp:
        w = csv.DictWriter(fp,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    ratios = []
    for p in map(json.loads,(out/'seed_tree_probe.jsonl').read_text().splitlines()):
        if p['valid']:
            r = base[p['name'],2,0,60]
            ratios.append([p['width']/w for w in [r['trace'][0][1],width(r,2),r['width']]])
            print(p['name'],*[round(x,4) for x in ratios[-1]])
    print('tree ratios (bbox/initial or 2s strip; bbox/bbox at end)',len(ratios),list(map(median,zip(*ratios))))
    with (out/'sets.csv').open() as fp:
        meta = list(csv.DictReader(fp))
    for rho in (1,.99,.98,.97,.96,.95):
        scores = [math.floor(6001*1501*rho/float(r['buf_area']))*float(r['set_area'])/9e6 for r in meta]
        print(len(scores),'buffer occupancy cap',rho,mean(scores),sum(u>=.95 for u in scores))
    s3 = grid('S3')
    for k in [2,3]:
        keys = [x for x in base if x[1] == k]
        for sec in [10,20,30]:
            print('S3 beats final default (strip)',k,sec,
                  sum(width(s3[x],sec)<=base[x]['sp_width'] for x in keys),len(keys))
    two = read(16,['two/S3_stage2'])
    names = sorted({key[0] for key in two})
    for labels in ('FF','SS','TT','FS','FT','ST'):
        scores = []
        for s in names:
            def get(arm,seed):
                if arm == 'T':
                    return two[s,2,seed,18]['width']
                return (base if arm=='F' else s3)[s,2,seed,60]['width']
            denom = min(get('F',0),get('F',1))
            scores.append(mean(min(get(labels[0],i),get(labels[1],1-i)) for i in (0,1))/denom)
        print('2 runs, ratio vs FF',labels,len(scores),median(scores),mean(scores))
    tree = [p for p in map(json.loads,(out/'seed_tree_probe.jsonl').read_text().splitlines()) if p['valid']]
    for arm in (base,s3):
        rr = [p['width']/width(arm[p['name'],2,0,60],2) for p in tree]
        print('tree vs 2s (approx)',len(rr),median(rr),sum(v<1 for v in rr))
