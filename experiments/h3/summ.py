import json,sys
tag=sys.argv[1]
plain={}
for l in open('/Users/mac/Documents/ITHackathon/results/bench/sparrow_ref/a120_summary.jsonl'):
    d=json.loads(l); plain[d['set']]=d
tot=[0,0,0];cnt=0
for l in open(f'/Users/mac/Documents/ITHackathon/results/bench/h3/{tag}.jsonl'):
    d=json.loads(l); s=d['set']; p=plain[s]; UB=d['UB']
    a=d['H3a']; na=a['n'] if a['valid'] and a['fits'] else 0
    hb=d.get('H3b',{})
    print(s,'UB',UB,'plain',p['best_n'],'H3a',na,'H3b',(hb.get('n') if hb.get('valid') and hb.get('fits') else ('fail' if hb else '-')),'final',d['final_n'],'wall',round(d['wall']),'seq',a.get('seq') and ''.join(x[1] for x in a['seq']),'gap',round(d.get('final',{}).get('min_gap',0) or 0,4))
    tot[0]+=p['best_n']/UB; tot[1]+=na/UB; tot[2]+=d['final_n']/UB; cnt+=1
print('mean n/UB plain %.4f H3a %.4f final %.4f over %d'%(tot[0]/cnt,tot[1]/cnt,tot[2]/cnt,cnt))
