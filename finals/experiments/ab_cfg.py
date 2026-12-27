"""Paired comparison of planner settings on whole orders: same machine, same order, same seed, arms one after another in a rotating order.
python experiments/ab_cfg.py run OUT.jsonl BUDGET SEED MODE NAMES|all 'ARM={"end_share":0}' 'ARM2={}' ...
python experiments/ab_cfg.py report OUT.jsonl [...]          # differences against the first arm; bootstrap over orders"""

import json, os, random, subprocess, sys
from collections import defaultdict
from statistics import mean

HERE = os.path.dirname(os.path.abspath(__file__))
ALL = "228,Z80252,44720,232161,282626,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE"
if sys.argv[1] == "run":
    out, budget, seed, mode, names = sys.argv[2:7]
    arms = [a.split("=", 1) for a in sys.argv[7:]]
    done = {(r["dataset"], r["seed"], r["arm"]) for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    for i, n in enumerate((ALL if names == "all" else names).split(",")):
        for k in range(len(arms)):
            arm, cfg = arms[(i + k + int(seed)) % len(arms)]
            if (n, int(seed), arm) in done:
                continue
            tmp = f"{out}.{arm}.tmp"
            open(tmp, "w").close()
            subprocess.run(
                [sys.executable, os.path.join(HERE, "bench_final.py"), tmp, budget, seed, mode, n],
                env={**os.environ, "PLANNER_CFG": cfg},
                stdout=subprocess.DEVNULL,
            )
            for l in open(tmp):
                r = json.loads(l)
                r["arm"], r["cfg"], r["seed"] = arm, cfg, int(seed)
                open(out, "a").write(json.dumps(r) + "\n")
                print(n, arm, round(100 * r["eff"], 2), r["valid"], round(r.get("wall_s", 0), 1), flush=True)
else:
    R = [json.loads(l) for f in sys.argv[2:] for l in open(f)]
    D = {(r["dataset"], r["seed"], r["arm"]): r for r in R}
    arms = list(dict.fromkeys(r["arm"] for r in R))
    base = next((a for a in arms if a == "base"), arms[0])
    rnd = random.Random(0)
    print(
        "rows",
        len(R),
        "invalid",
        sum(not r["valid"] for r in R),
        {
            a: f"{100 * mean(r['eff'] for r in R if r['arm'] == a):.2f} % wall {mean(r.get('wall_s', 0) for r in R if r['arm'] == a):.0f} s"
            for a in arms
        },
    )
    for a in arms:
        d = defaultdict(list)
        for n, s, x in D:
            if x == a != base and (n, s, base) in D:
                d[n].append(100 * (D[n, s, a]["eff"] - D[n, s, base]["eff"]))
        v = [x for q in d.values() for x in q]
        if v:
            B = sorted(mean(x for n in rnd.choices(list(d), k=len(d)) for x in d[n]) for _ in range(9999))
            print(
                f"{a} - {base}: {mean(v):+.3f} points [{B[250]:+.3f}, {B[9749]:+.3f}] wins {sum(x > 0 for x in v)}/{len(v)}",
                {n: [round(x, 2) for x in q] for n, q in d.items()},
            )
