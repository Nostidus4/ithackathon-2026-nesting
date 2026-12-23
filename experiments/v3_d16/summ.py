import json,sys,glob,os
d=sys.argv[1]; base={}
def rd(a):
    o={}
    for l in open(f'{d}/{a}/results.jsonl'):
        r=json.loads(l); o[(r['set'],r['k'],r['seed'])]=r['width']
    return o
b=rd('default')
for a in sorted(os.listdir(d)):
    if not os.path.isdir(f'{d}/{a}') or a=='default': continue
    x=rd(a); rs={k:x[k]/b[k] for k in x if k in b}
    print(a,len(rs),' '.join(f'{k[0][-3:]}k{k[1]}s{k[2]}:{v:.3f}' for k,v in sorted(rs.items())),'mean',round(sum(rs.values())/max(1,len(rs)),4))
