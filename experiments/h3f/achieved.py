import sys; sys.path.insert(0,'/Users/mac/Documents/ITHackathon/experiments/h3f')
from lib import *
T=json.load(open(f"{OUT}/targets.json")); R=load()
tb=collections.defaultdict(list)
for l in open(f"{OUT}/tblocks.jsonl"):
    d=json.loads(l)
    if d["ok"]: tb[d["set"]].append(d)
print("set  dom  need%  | old best-of-2/4 | warm30s % | fresh seeds % (vs best old T80)  | reached?")
for s,v in tb.items():
    t=T[s]; k=t["dom_k"]; old=t["dom_w"]
    w=[d for d in v if d["kind"]=="warm"]; f=[d for d in v if d["kind"]=="fresh"]
    wp=[ (d["width"]/old-1)*100 for d in w]; fp=[(d["width"]/old-1)*100 for d in f]
    best=min(wp+fp+[0])
    print(s,f"k{k}",f"{t['need_pct']:.2f}",f"warm {['%.2f'%x for x in wp]}",f"fresh {['%.2f'%x for x in fp]}","reached" if -best>=t["need_pct"] else "no")
