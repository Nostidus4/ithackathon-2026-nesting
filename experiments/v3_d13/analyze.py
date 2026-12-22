import json,re,sys,glob,os
out=sys.argv[1]
dev={b['set']:b for b in json.load(open('results/dataset_analysis/dev50.json'))['baseline']}
base0={}
for l in open('results/dataset_analysis/dev50.json'): pass
meta={}
for l in open(f'{out}/runs.txt'):
    m=re.match(r'(\S+) (\S+) load="([^"]*)" wall=(\d+)',l); meta[(m[1],m[2])]=(m[3],int(m[4]))
sets=sorted({k[0] for k in meta})
L,W=6000,1500
rows=[];gain=loss=0;du=0
print("set | ub | n_base300 | n_flag300 | dn | util_b | util_f | exA(n+1) mm | exB(n_fin+1) mm | nA | valid | wall b/f | load@start b/f")
for s in sets:
    r={}
    for v in('base','flag'):
        val=json.load(open(f'{out}/{s}_{v}.val')); log=open(f'{out}/{s}_{v}.log').read()
        r[v]=(val['n'],val['valid'],log)
    A=dev[s]['A']; ub=dev[s]['ub']
    ub_=dev[s]['ub']
    ub=ub_
    nb,nf=r['base'][0],r['flag'][0]
    ua=re.search(r'phase A end .* n=(\d+) excess\(n\+1\)=([\d.inf]+) mm',r['flag'][2])
    sm=re.search(r'excess\(n_final\+1\)=([\d.inf]+) mm',r['flag'][2])
    exA=ua[2] if ua else '-'; nA=ua[1] if ua else '-'; exB=sm[1] if sm else '-'
    ok=r['base'][1] and r['flag'][1]
    d=nf-nb; gain+=d>0; loss+=d<0; du+=d*A/(L*W)
    print(f"{s} | {ub} | {nb} | {nf} | {d:+d} | {nb*A/(L*W):.4f} | {nf*A/(L*W):.4f} | {exA} | {exB} | {nA} | {ok} | {meta[(s,'base')][1]}/{meta[(s,'flag')][1]} | {meta[(s,'base')][0].split()[0]}/{meta[(s,'flag')][0].split()[0]}")
print(f"sets gained {gain}, lost {loss}, sum dn={sum(1 for _ in [0])*0}; mean d_util={du/len(sets):.5f}")
