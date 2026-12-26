"""F54 (#126): whole order, paired arms off / on for the hole filling job (server/fill.py), computed with bench_final.py (search, endgame, polish, ILP, validator).
  python experiments/f54_orders.py one OUT.jsonl ORDER SEED [BUDGET=570]      both arms one after another in this process tree (order of the arms depends on the seed), SOLVER_PROCS from the environment
  python experiments/f54_orders.py report OUT.jsonl                          pooled and per order efficiency, gain on / off in points, bootstrap over orders
Arms: off = CUTPLAN_FILL=0 CUTPLAN_FILL_END=0; on = CUTPLAN_FILL=0.3 CUTPLAN_FILL_END=0.3 (override with ON_FILL, ON_FILL_END). Run from finals/."""
import json, os, subprocess, sys, tempfile
import numpy as np
ARMS = {"off": dict(CUTPLAN_FILL="0", CUTPLAN_FILL_END="0"), "on": dict(CUTPLAN_FILL=os.environ.get("ON_FILL", "0.3"), CUTPLAN_FILL_END=os.environ.get("ON_FILL_END", "0.3"))}


def one(out, name, seed, budget):
    here = os.path.dirname(os.path.abspath(__file__)); order = ["off", "on"] if seed % 2 == 0 else ["on", "off"]
    for arm in order:
        tmp = tempfile.mktemp(suffix=".jsonl"); env = dict(os.environ, **ARMS[arm])
        subprocess.run([sys.executable, os.path.join(here, "bench_final.py"), tmp, str(budget), str(seed), "free", name], env=env, cwd=os.path.dirname(here), check=False)
        if os.path.exists(tmp):
            for l in open(tmp): r = json.loads(l); r.update(arm=arm, fill=ARMS[arm]); open(out, "a").write(json.dumps(r) + "\n")
            os.remove(tmp)


def report(f):
    R = [json.loads(l) for l in open(f)]; rng = np.random.default_rng(0); D = {}
    for r in R: D.setdefault((r["dataset"], r["seed"]), {})[r["arm"]] = r
    P = {k: v for k, v in D.items() if {"on", "off"} <= set(v)}; print("pairs", len(P), "invalid", sum(not a.get("valid", True) for r in R for a in [r]))
    per = {}
    for (name, seed), v in P.items(): per.setdefault(name, []).append(100 * (v["on"]["eff"] - v["off"]["eff"]))
    if not per: return
    m = np.array([np.mean(x) for x in per.values()]); q = np.percentile(rng.choice(m, (9999, len(m))).mean(1), (2.5, 97.5))
    pool = lambda arm: 100 * sum(v[arm]["kit_area"] for v in P.values()) / sum(v[arm]["fabric_area"] for v in P.values())
    print(f"efficiency on - off, mean over orders: {m.mean():+.3f} points [{q[0]:+.3f}, {q[1]:+.3f}]; pooled off {pool('off'):.3f} on {pool('on'):.3f}")
    print({k: round(float(np.mean(x)), 3) for k, x in per.items()})


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2])
    else: one(sys.argv[2], sys.argv[3], int(sys.argv[4]), float(sys.argv[5]) if len(sys.argv) > 5 else 570.)
