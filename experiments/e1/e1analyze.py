import json, statistics as st, collections, math, random
OUT = "/Users/mac/Documents/ITHackathon/results/bench/e1"
R = [json.loads(l) for l in open(f"{OUT}/e1.jsonl")]
# complete (set,k,rep) triples only
cnt = collections.Counter((r["set"], r["k"], r["rep"]) for r in R)
ok = {key for key, c in cnt.items() if c == 3}
R = [r for r in R if (r["set"], r["k"], r["rep"]) in ok]
ref = collections.defaultdict(list)
for r in R:
    for j in r["jobs"]:
        if j["ok"]: ref[(r["set"], r["k"])].append(j["width"] / r["k"])
ref = {k: st.mean(v) for k, v in ref.items()}
UBsmall = ["set_000096", "set_000033", "set_000537"]
rows = collections.defaultdict(list)
for r in R:
    ws = [j["width"] / r["k"] / ref[(r["set"], r["k"])] for j in r["jobs"] if j["ok"]]
    ev = [j["evals"] for j in r["jobs"] if j["ok"] and j["evals"]]
    rows[(r["k"], r["J"])].append(dict(best=min(ws), med=st.median(ws), mean=st.mean(ws), ev=sum(ev) / r["wall"] / 1e6 if ev else None,
                                       grp="small" if r["set"] in UBsmall else "large", set=r["set"], rep=r["rep"],
                                       load=float(r["uptime"].split("averages:")[1].split()[0].strip(","))))
print("k  JxW   n  best-of-group  median-job  mean-job  Mevals/s(total)  load  | small-UB best | large-UB best")
for (k, J), v in sorted(rows.items(), key=lambda kv: (kv[0][0], -kv[0][1])):
    f = lambda key, sub=None: st.mean(x[key] for x in v if (sub is None or x["grp"] == sub))
    evs = [x["ev"] for x in v if x["ev"]]
    print(f"{k}  {J}x{8//J}  {len(v):2d}  {f('best'):.4f}      {f('med'):.4f}    {f('mean'):.4f}   {st.mean(evs) if evs else float('nan'):6.2f}   {f('load'):.1f} | {f('best','small'):.4f} | {f('best','large'):.4f}")
# paired best-of-group vs 4x2 per (set,k,rep), bootstrap
def paired(J1, J2):
    d = []
    A = {(x["set"], k, x["rep"]): x["best"] for (k, J), v in rows.items() if J == J1 for x in v}
    B = {(x["set"], k, x["rep"]): x["best"] for (k, J), v in rows.items() if J == J2 for x in v}
    for key in A:
        if key in B: d.append(A[key] - B[key])
    rnd = random.Random(1); bs = sorted(st.mean(rnd.choices(d, k=len(d))) for _ in range(5000))
    return st.mean(d), bs[125], bs[4875], len(d), sum(x < 0 for x in d)
for J1, J2 in ((8, 4), (2, 4), (8, 2)):
    m, lo, hi, n, w = paired(J1, J2)
    print(f"best-of-group width ratio {J1}x{8//J1} minus {J2}x{8//J2}: mean {m:+.4f} CI95[{lo:+.4f},{hi:+.4f}] n={n}, {J1}-config better in {w}/{n}")
