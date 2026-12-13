import json,sys
R='/Users/mac/Documents/ITHackathon/'
tag=sys.argv[1]
h={json.loads(l)['set']:json.loads(l) for l in open(R+'results/bench/h3/p3.jsonl')}
for l in open(R+f'results/bench/h3d_{tag}.jsonl'):
    d=json.loads(l); s=d['set']
    bl=[b for b in d['blocks'] if 'rigid_inc' in b and not b.get('rejected')]
    g=[b['rigid_inc']-b['inc'] for b in bl]
    print(s,'UB',d['UB'],'H3a',h[s]['final_n'],'H3d',d['final_n'],'valid',d['final']['valid'],'k',d['k'],'blocks',len(bl),'gain/interface',round(sum(g)/max(1,len(g)),1),'xmax',round(d['final']['xmax']),'wall',round(d['wall'],1))
