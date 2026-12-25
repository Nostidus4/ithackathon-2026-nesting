import sys,re,json,glob,os
tag=sys.argv[1]; arms=sys.argv[2].split(',')
D=f'/Users/mac/Documents/ITHackathon/results/bench/weak_arms/{tag}'
sets=sorted({os.path.basename(f).rsplit('_A',1)[0] for f in glob.glob(D+'/*.res')})
tot={a:0 for a in arms}
print('set | '+' | '.join(arms)+'   (n [valid wall; slots; n+1 excess mm])')
for s in sets:
    row=[]
    for a in arms:
        p=f'{D}/{s}_{a}.res'
        if not os.path.exists(p): row.append('-');continue
        t=open(p).read().split(' ',3)
        j=json.loads(t[3]); n=j['n'] if j['valid'] else 0; tot[a]+=n
        L=open(f'{D}/{s}_{a}.log').read()
        sl=re.search(r'plan w=(\d+) slots=(\d+)',L)
        ex=re.findall(r'next plan excess=([\d.]+)',L)
        ex2=re.findall(r'no n=\d+ plan within',L)
        jobs=len(re.findall(r'job k\d+s\d+ try\d+ done',L))
        row.append(f"{n} [{'ok' if j['valid'] else 'INVALID'} {t[2]}s; w{sl.group(1)}x{sl.group(2)} jobs{jobs}; ex={ex[-1] if ex else ('nogo' if ex2 else '?')}]")
    print(s+' | '+' | '.join(row))
print('TOTAL',tot)
