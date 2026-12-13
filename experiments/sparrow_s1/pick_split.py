import json, collections
R="/Users/mac/Documents/ITHackathon/results/bench/sparrow_s1"
tot=collections.defaultdict(lambda:[0.0,0.0,0])
for e,c in [(96,24),(60,60),(36,84)]:
    # 96/24 split for S4 sets is taken from the b_s3 run (identical setup) if present
    p=f"{R}/s4_{e}_{c}.jsonl"
    for l in open(p):
        d=json.loads(l)
        if d.get("status")!="ok": continue
        n=d["peel_n"] if d.get("peel_valid") else 0
        t=tot[(e,c)]; t[0]+=n/d["UB"]; t[1]+=d["sp_density"]; t[2]+=1
for k,v in tot.items(): print(k,v[2],"sum n/UB %.4f"%v[0],"mean sp_density %.4f"%(v[1]/v[2]))
best=max(tot,key=lambda k:(round(tot[k][0],6),tot[k][1]))
json.dump(dict(expl=best[0],cmpr=best[1]),open(f"{R}/best_split.json","w")); print("best",best)
