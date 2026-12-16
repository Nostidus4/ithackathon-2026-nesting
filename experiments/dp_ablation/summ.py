import json, random, statistics as st
R=[json.loads(l) for l in open("/Users/mac/Documents/ITHackathon/results/bench/dp_ablation/ablation.jsonl")]
V=["naive_k1","naive","alt","greedy","greedy_rot","dp_norot","dp"]
random.seed(0)
def boot(d):
    m=[st.mean(random.choices(d,k=len(d))) for _ in range(10000)]; m.sort(); return m[250],m[9750]
print(len(R),"sets; Σ UB",sum(r["UB"] for r in R))
for v in V:
    x=[r[v]/r["UB"] for r in R]; print(f"{v:11s} Σn={sum(r[v] for r in R)} n/UB={st.mean(x):.4f}")
for v in V[:-1]:
    d=[r["dp"]-r[v] for r in R]; dd=[r["dp"]/r["UB"]-r[v]/r["UB"] for r in R]
    lo,hi=boot(dd)
    print(f"DP vs {v:11s} W/T/L={sum(x>0 for x in d)}/{sum(x==0 for x in d)}/{sum(x<0 for x in d)} dΣn={sum(d)} d n/UB={st.mean(dd):+.4f} CI[{lo:+.4f},{hi:+.4f}]")
d=[r["alt"]-r["naive"] for r in R]; print("alt vs naive W/T/L",sum(x>0 for x in d),sum(x==0 for x in d),sum(x<0 for x in d))
print("best naive block k:", __import__("collections").Counter(r["naive_best"].split("T")[0][:2] if r["naive_best"].startswith("k") else r["naive_best"][:2] for r in R))
print("sets where DP>naive:",[ (r["set"],r["naive"],r["dp"]) for r in R if r["dp"]>r["naive"]])
print("sets where greedy>naive:",[ (r["set"],r["naive"],r["greedy"]) for r in R if r["greedy"]>r["naive"]])
print("dp<=? max(simple)", [r["set"] for r in R if r["dp"]<max(r[v] for v in V[:-2])])
