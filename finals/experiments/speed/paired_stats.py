"""python experiments/speed/paired_stats.py OUT.jsonl BASE_ARM: relative length change per marker (mean over seeds), 95% bootstrap CI over markers."""
import json, sys, random, collections
rows = [json.loads(l) for l in open(sys.argv[1])]; base = sys.argv[2]
d = collections.defaultdict(lambda: collections.defaultdict(list))
for r in rows: d[(r["arm"], r["marker"])]["pol"].append(r["len_pol"]); d[(r["arm"], r["marker"])]["raw"].append(r["len_raw"]); d[(r["arm"], r["marker"])]["ev"].append(r["evals"] / r["cpu_s"])
arms = sorted({r["arm"] for r in rows}); ms = sorted({r["marker"] for r in rows}); random.seed(1)
mean = lambda x: sum(x) / len(x)
for a in arms:
    if a == base: continue
    for key, label in (("pol", "after polish"), ("raw", "engine only")):
        rel = [100 * (mean(d[(a, m)][key]) / mean(d[(base, m)][key]) - 1) for m in ms if d[(a, m)][key] and d[(base, m)][key]]
        bs = sorted(mean([random.choice(rel) for _ in rel]) for _ in range(5000))
        print(f"{a} vs {base} {label}: mean {mean(rel):+.3f}% length (negative = shorter), CI95 [{bs[125]:+.3f}, {bs[4874]:+.3f}], markers {len(rel)}, seeds {len(set(r['seed'] for r in rows))}")
    print(f"   evals/cpu-s {mean([mean(d[(a, m)]['ev']) for m in ms]):.0f} vs {mean([mean(d[(base, m)]['ev']) for m in ms]):.0f}")
