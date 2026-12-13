import json, collections
R="/Users/mac/Documents/ITHackathon/results/bench/sparrow_s1"
tot=collections.defaultdict(lambda:[0.0,0.0,0])
for e,c in [(96,24),(60,60),(36,84)]:
    # 96/24 split for S4 sets is taken from the b_s3 run (identical setup) if present
    p=f"{R}/s4_{e}_{c}.jsonl"
    for l in open(p):
        d=json.loads(l)
        if d.get("status")!="ok": continue
        okp=d.get("peel_valid") and (d.get("oracle_peel") or d.get("repair_peel_ok"))
        okr=d["fits"] and d["raw_valid"] and (d.get("oracle_raw") or d.get("repair_raw_ok"))
        n=d["n_target"] if okr else (d["peel_n"] if okp else 0)
        t=tot[(e,c)]; t[0]+=n/d["UB"]; t[1]+=d["sp_density"]; t[2]+=1
for k,v in tot.items(): print(k,v[2],"sum n/UB %.4f"%v[0],"mean sp_density %.4f"%(v[1]/v[2]))
best=max(tot,key=lambda k:(round(tot[k][0],6),tot[k][1]))
json.dump(dict(expl=best[0],cmpr=best[1]),open(f"{R}/best_split.json","w")); print("best",best)
