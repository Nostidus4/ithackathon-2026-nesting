"""python experiments/f38/stats.py OUT.jsonl BASE_ARM: relative engine-length change per marker (mean over seeds, negative = shorter), bootstrap CI95 over
markers; also per ORDER (markers of the same order are one cluster), evals/cpu-s, max overlap seen."""
import json, sys, random, collections
rows = [json.loads(l) for l in open(sys.argv[1])]; base = sys.argv[2]
d = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows:
    k = (r["arm"], r["marker"]); d[k]["len"].append(r["len_raw"]); d[k]["ev"].append(r["evals"] / r["cpu_s"]); d[k]["seed"].append(r["seed"])
arms = sorted({r["arm"] for r in rows}); ms = sorted({r["marker"] for r in rows}); random.seed(1); mean = lambda x: sum(x) / len(x)
ORD = {0: "228", 1: "228", 2: "9968", 3: "9968", 4: "44720", 5: "44720", 6: "Z80252", 7: "Z80252", 8: "232161", 9: "IN51", 10: "IN51", 11: "232161"}
for a in arms:
    if a == base: continue
    # pair on (marker, seed)
    pm = {}
    for m in ms:
        sb = dict(zip(d[(base, m)]["seed"], d[(base, m)]["len"])); sa = dict(zip(d[(a, m)]["seed"], d[(a, m)]["len"]))
        c = [100 * (sa[s] / sb[s] - 1) for s in sa if s in sb]
        if c: pm[m] = c
    allp = [x for v in pm.values() for x in v]
    orders = collections.defaultdict(list)
    for m, v in pm.items(): orders[ORD[m]].append(mean(v))
    ov = [mean(v) for v in orders.values()]
    bs = sorted(mean([random.choice(ov) for _ in ov]) for _ in range(5000))
    print(f"{a} vs {base}: mean {mean(allp):+.3f}% length (neg = shorter), CI95 over {len(ov)} orders [{bs[125]:+.3f}, {bs[4874]:+.3f}], pairs {len(allp)}, wins {sum(x < 0 for x in allp)}/{len(allp)}")
    print(f"   evals/cpu-s {mean([mean(d[(a, m)]['ev']) for m in ms]):.0f} vs base {mean([mean(d[(base, m)]['ev']) for m in ms]):.0f}; max overlap {max(r['overlap'] for r in rows if r['arm']==a):.4f} mm")
