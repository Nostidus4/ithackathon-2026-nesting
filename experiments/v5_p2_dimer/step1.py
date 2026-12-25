import json,glob,os,sys
H=1500.
rows=[]
for f in sorted(glob.glob('../../results/bench/v5_p2_dimer/types/*.json')):
    r=json.load(open(f)); A=r['area']
    s_inf=max(l['dens'] for l in r['single']); d_inf=max(l['dens'] for l in r['double']) if r['double'] else 0
    def sd(kind,Wd):
        b=0
        for l in r[kind]:
            n=l['strip'][str(Wd)]['n']; b=max(b,(n if kind=='single' else n)*A/(H*Wd))
        return b
    row=dict(name=r['name'],set=r['set'][4:],t=r['type'],share=r['share'],q=r['q'],A=A,s_inf=s_inf,d_inf=d_inf,g_inf=d_inf/s_inf-1)
    for Wd in (300,600,1200,6000):
        s=sd('single',Wd); d=sd('double',Wd); row[f's{Wd}']=s; row[f'd{Wd}']=d
    rows.append(row)
json.dump(rows,open('../../results/bench/v5_p2_dimer/step1.json','w'),indent=1)
print('set  t share q | inf: single double gain | strip600 s d | strip1200 s d | strip6000 s d')
for r in sorted(rows,key=lambda r:-r['g_inf']):
    print(f"{r['set']} t{r['t']:<2} {r['share']:.3f} q{r['q']} | {r['s_inf']:.3f} {r['d_inf']:.3f} {100*r['g_inf']:+.1f}% | {r['s600']:.3f} {r['d600']:.3f} | {r['s1200']:.3f} {r['d1200']:.3f} | {r['s6000']:.3f} {r['d6000']:.3f}")
