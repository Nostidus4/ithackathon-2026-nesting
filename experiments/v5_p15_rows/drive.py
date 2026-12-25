import json,sys,os
sys.path.insert(0,'experiments/v5_p15_rows')
os.environ['VAL']='1'
import rows
from shapely.geometry import Polygon
from multiprocessing import Pool
S="set_000507,set_000751,set_000011,set_000033,set_000819,set_000557,set_000004,set_000007,set_000149,set_000689,set_000001,set_000003,set_000228,set_000760,set_000000,set_000002".split(',')
def f(a):
    try: r=rows.main(a[0],a[1],15,None)
    except Exception as e: r=dict(set=a[0],type=a[1],err=repr(e))
    r['share']=a[2]; print(r,flush=True); return r
if __name__=='__main__':
    tasks=[]
    for s in S:
        d=json.load(open(rows.D+s+'.json')); A=[Polygon(p['vertices']).area*p['quantity'] for p in d['pieces']]
        for i,a in enumerate(A):
            if a/sum(A)>=0.05: tasks.append((s,i,a/sum(A)))
    import ast,re
    prev=[]
    for l in open('results/bench/v5_p15_rows/drive_part1.log'):
        if l.startswith('{'):
            l=re.sub(r'np\.\w+\(([^)]*)\)',r'\1',l); prev.append(ast.literal_eval(l))
    done={(r['set'],r['type']) for r in prev}
    tasks=[t for t in tasks if (t[0],t[1]) not in done]
    print(len(tasks),'tasks remaining',len(prev),'done',flush=True)
    with Pool(7) as p: res=prev+p.map(f,tasks,chunksize=1)
    json.dump(res,open('results/bench/v5_p15_rows/rows.json','w'),default=float)
