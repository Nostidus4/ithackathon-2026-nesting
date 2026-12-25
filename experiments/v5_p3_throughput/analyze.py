import json,glob,numpy as np,random
R="results/bench/v5_p3_throughput"
CON="000339 000043 000890 000450 000444 000832".split(); CVX="000882 000589 000874 000266".split()
def load(T):
    d={}
    for l in open(f"{R}/T{T}/results.jsonl"):
        r=json.loads(l); d[(r["set"][4:],r["seed"])]=r
    return d
a,b=load(40),load(160)
def meanv(s):
    p=json.load(open(f"data/official_repo/train/set_{s}.json"))["pieces"]
    n=sum(x["quantity"] for x in p); return sum(len(x["vertices"])*x["quantity"] for x in p)/n
print("set grp meanV seed w40 w160 gain% evals40/s evals160/s moves40/s iters40/s nfeas40 nfeas160 tlast160")
gain={"con":[],"cvx":[]}; rows=[]
for g,L in (("con",CON),("cvx",CVX)):
  for s in L:
    for sd in (0,1):
      if (s,sd) not in a or (s,sd) not in b: continue
      x,y=a[(s,sd)],b[(s,sd)]; gn=100*(1-y["width"]/x["width"]); gain[g].append(gn)
      print(s,g,round(meanv(s),1),sd,round(x["width"],1),round(y["width"],1),round(gn,2),round(x["evals"]/x["wall"]),round(y["evals"]/y["wall"]),round(x["moves"]/x["wall"]),round(x["iters"]/x["wall"]),x["n_feas"],y["n_feas"],round(y["t_last_improve"],1))
      rows.append((meanv(s),x["evals"]/x["wall"]))
for g,v in gain.items(): print(g,len(v),"median",np.median(v),"mean",np.mean(v))
if gain["con"] and gain["cvx"]:
    rnd=random.Random(0);c,v=gain["con"],gain["cvx"];ds=[]
    for _ in range(10000): ds.append(np.median(rnd.choices(c,k=len(c)))-np.median(rnd.choices(v,k=len(v))))
    print("diff of medians",np.median(c)-np.median(v),"CI95",np.percentile(ds,[2.5,97.5]))
if len(rows)>3:
    r=np.array(rows);print("corr(meanV, evals/s)",np.corrcoef(r[:,0],r[:,1])[0,1])
