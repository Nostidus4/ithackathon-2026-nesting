"""Audit first 62 completed bundle rows. Run from repo root with .venv/bin/python."""
import csv
import json
import math
import re
from pathlib import Path
from statistics import mean, median
import shapely as sh

B = Path('results/bench/int100_t300/bundle')
D = Path('results/dataset_analysis')
dev = set(json.loads((D/'dev50.json').read_text())['sets'])
meta = {r['set']:r for r in csv.DictReader((D/'sets.csv').open())}
S = 9_000_000


def gap(log,n):
    # Match only attempts at the successor of the final incumbent.
    attempts = []
    target = None
    for line in log.splitlines():
        m = re.search(r'phase B: n=(\d+) next plan excess=([\d.]+)',line)
        if m and int(m[1])==n:
            attempts.append((float(m[2]),'phaseB'))
        m = re.search(r'recompress: n=(\d+) plan excess~[\d.]+ mm \(assembled ([\d.]+)',line)
        if m:
            target = int(m[1])
            if target == n+1:
                attempts.append((float(m[2]),'assembled'))
        m = re.search(r'recompress: (LP|sparrow) excess [\d.-]+ -> ([\d.-]+)',line)
        if m and target==n+1:
            attempts.append((float(m[2]),m[1]))
        m = re.search(r'compact n=(\d+) excess [\d.]+ -> ([\d.-]+)',line)
        if m and int(m[1])==n+1:
            attempts.append((float(m[2]),'timeout' if 'TIMEOUT' in line else 'compact'))
    return min(attempts) if attempts else (None,'unknown')


def measure(r):
    s = r['set']
    m = meta[s]
    a = float(m['set_area'])/S
    n = int(r['n'])
    u = n*a
    v = json.loads((B/f'{s}.val.json').read_text())
    assert v['valid'] and v['n']==n and abs(float(r['util'])-u)<1e-6
    log = (B/f'{s}.log').read_text()
    e,source = gap(log,n)
    p = [sh.Polygon(x['vertices']) for x in json.loads((B/f'{s}.json').read_text())['placements']]
    x = sh.total_bounds(p)[2]
    hull = sh.union_all(sh.convex_hull(p)).area/S
    assert abs(sum(sh.area(p))/S-u)<1e-7
    void = sh.box(0,0,x,1500).difference(sh.union_all(p))
    wide = void.buffer(-20,quad_segs=8).buffer(20,quad_segs=8).intersection(void).area/S
    return dict(id=s, dev50=int(s in dev),n=n,base=int(r['base_n_100s']),util=u,unit=a,
                next=u+a,more90=math.ceil(.90/a)-n,area_cap=int(m['ub_area'])*a,
                xmax=x,density=u*6000/x,tail=1-x/6000,inner=hull-u,outer=x/6000-hull,
                wide40=wide,narrow40=x/6000-u-wide,excess_mm=e,source=source,
                shrink=e/(6000+e) if e is not None else None,types=int(m['n_types']),
                pieces=int(m['n_pieces']),wall=float(r['wall_s']))


def report(rows):
    rows = sorted(rows,key=lambda r:r['util'])
    def avg(key,part=rows):
        return mean(r[key] for r in part)
    print('N, min, mean, median, max',len(rows),rows[0]['util'],avg('util'),median(r['util'] for r in rows),rows[-1]['util'])
    for q in [rows[:10],rows[10:-10],rows[-10:]]:
        print('util,unit,dens,tail,inner,outer,wide,narrow,n,pcs',*[round(avg(j,q),5) for j in 'util unit density tail inner outer wide40 narrow40 n pieces'.split()])
    for k in (5,10,20):
        def lift(f):
            return avg('util')+sum(f(r)-r['util'] for r in rows[:k])/len(rows)
        print(k,'one, top avg, cap',lift(lambda r:min(r['next'],r['area_cap'])),lift(lambda r:avg('util',rows[-10:])),lift(lambda r:r['area_cap']))
    for d in [10,30,50,100]:
        near=[r for r in rows if r['excess_mm'] is not None and 0<r['excess_mm']<=d]
        print(d,'mm',len(near),avg('util')+sum(r['unit'] for r in near)/len(rows),[r['id'][-3:] for r in near])
    old=sorted(rows,key=lambda r:r['base']*r['unit'])[:10]
    gain=lambda q:sum((r['n']-r['base'])*r['unit'] for r in q)/len(rows)
    print('old bottom10',[(r['id'][-3:],r['n']-r['base']) for r in old],gain(old),gain(rows))
    print('new bottom')
    for r in rows[:14]:
        print(r['id'][-3:],*[round(r[j]*100,2) for j in 'util next density tail inner outer wide40'.split()],r['excess_mm'],r['source'],r['more90'])


if __name__=='__main__':
    seq=list(csv.DictReader((B/'progress.tsv').open(),delimiter='\t'))[:62]
    rows=sorted(map(measure,seq),key=lambda r:r['util'])
    assert len({r['id'] for r in rows})==62 and sum(r['dev50'] for r in rows)==50
    with (D/'weak_sets62.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    report(rows)
    report([r for r in rows if r['dev50']])
    dev_rows = [r for r in rows if r['dev50']]
    for k in [10,20]:
        selected = dev_rows[:k]
        for key in ['area_cap','buffer','peak']:
            def ceiling(r):
                if key=='buffer':
                    return math.floor(6001*1501/float(meta[r['id']]['buf_area']))*r['unit']
                if key=='peak':
                    return dev_rows[-1]['util']
                return r[key]
            print(k,key,mean([ceiling(r) for r in selected]+[r['util'] for r in dev_rows[k:]]))
    early=sorted(list(csv.DictReader(Path('results/bench/full1000/partial.csv').open()))[:556],
                 key=lambda x:float(x['util_sheet_pct']))
    print('M9 records',len(early))
    for part in [early[:111],early[-111:]]:
        print('M9 group sheet,used,n,one in points',*[mean(float(r[j]) for r in part)
              for j in ('util_sheet_pct','util_used_pct','n')],mean(float(r['kit_mm2'])/90000 for r in part))
