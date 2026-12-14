"""C2 near-miss targeting evaluation: one kas run at a time, paired configs per instance, resumable.
usage: runner.py run [--seed S] [--groups near,control] [--cfgs D,C]
Results: results/bench/c2/runs.jsonl ; outputs results/bench/c2/out/s<seed>/<cfg>/<set>.{json,log}
"""
import json, os, subprocess, sys, time
R = "/Users/mac/Documents/ITHackathon"
BIN = f"{R}/results/bench/c2/bin/kas"
OUT = f"{R}/results/bench/c2"
CFGS = {
    "D": [],                                                                          # current default
    "C": ["--tail-frac", "0.6", "--tail-window", "0.02", "--tail-seeds"],             # V1+V2+V3
    "V3": ["--tail-seeds"], "V2": ["--tail-window", "0.02"], "V1": ["--tail-frac", "0.6"],
    "V2V3": ["--tail-window", "0.02", "--tail-seeds"],
}
T = 100
def main():
    a = sys.argv[2:]
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else 0
    groups = (a[a.index("--groups") + 1] if "--groups" in a else "near,control").split(",")
    cfgs = (a[a.index("--cfgs") + 1] if "--cfgs" in a else "D,C").split(",")
    inst = json.load(open(f"{R}/experiments/c2/instances.json"))
    done = set()
    rp = f"{OUT}/runs.jsonl"
    if os.path.exists(rp):
        for l in open(rp):
            try: r = json.loads(l); done.add((r["seed"], r["cfg"], r["set"]))
            except Exception: pass
    for g in groups:
        for s in inst[g]:
            for c in cfgs:
                if (seed, c, s) in done: continue
                d = f"{OUT}/out/s{seed}/{c}"; os.makedirs(d, exist_ok=True)
                outp = f"{d}/{s}.json"
                l0 = os.getloadavg()[0]; t0 = time.time()
                p = subprocess.run([BIN, "--input", f"{R}/data/official_repo/train/{s}.json", "--output", outp, "--time", str(T), "--seed", str(seed), *CFGS[c]],
                                   capture_output=True, text=True)
                wall = time.time() - t0
                open(f"{d}/{s}.log", "w").write(p.stderr)
                v = subprocess.run([BIN, "validate", "--instance", f"{R}/data/official_repo/train/{s}.json", "--output", outp, "--json"], capture_output=True, text=True)
                try: rv = json.loads(v.stdout)
                except Exception: rv = {"valid": False, "n": 0}
                rec = dict(seed=seed, cfg=c, set=s, group=g, rc=p.returncode, wall=round(wall, 2), load_start=round(l0, 2), load_end=round(os.getloadavg()[0], 2),
                           rust_valid=rv.get("valid"), n=rv.get("n"), min_gap=rv.get("min_gap"))
                open(rp, "a").write(json.dumps(rec) + "\n")
    open(rp, "a").write(json.dumps({"ALLDONE": True, "seed": seed, "groups": groups, "cfgs": cfgs}) + "\n")
if __name__ == "__main__":
    main()
