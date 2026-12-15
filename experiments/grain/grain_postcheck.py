"""Independent validation (exact Python + node oracle, repair if oracle flags) + angle check of all grain-experiment outputs.
Writes results/bench/grain/postcheck.jsonl (resumable)."""
import json, os, sys, math
ROOT = "/Users/mac/Documents/ITHackathon"; sys.path.insert(0, f"{ROOT}/src")
from nesting.instance import load_instance
from nesting.validate import validate, recover_placements
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
G = f"{ROOT}/results/bench/grain"; PC = f"{G}/postcheck.jsonl"
MINI = json.load(open(f"{ROOT}/results/dataset_analysis/split.json"))["mini_30"]
SRC = {  # solver -> output dir
    "kas_r2": f"{G}/out/kas_r2/T100", "sparrow_r2": f"{G}/out/sparrow_r2/T100",
    "nfp_r2": f"{ROOT}/results/bench/nfp_blf_c_R2_area", "mt_r2": f"{G}/mt_r2_30",
}
def angdev(inst, o):
    pls, errs = recover_placements(inst, o)
    dev = 0.0
    for p in pls:
        t = p.theta % (2 * math.pi)
        dev = max(dev, min(abs(t), abs(t - math.pi), abs(t - 2 * math.pi)))
    return dev, len(errs)
done = set()
if os.path.exists(PC):
    for l in open(PC):
        r = json.loads(l); done.add((r["solver"], r["set"]))
todo = [(sv, s, f"{d}/{s}.json") for sv, d in SRC.items() for s in MINI if (sv, s) not in done and os.path.exists(f"{d}/{s}.json")]
print(len(todo), "to check", flush=True)
for i in range(0, len(todo), 15):
    chunk = todo[i:i + 15]
    insts = [load_instance(f"{ROOT}/data/official_repo/train/{s}.json") for _, s, _ in chunk]
    outs = [json.load(open(p)) for _, _, p in chunk]
    ex = [validate(a, o, method="exact") for a, o in zip(insts, outs)]
    orc = oracle_check_many(list(zip(insts, outs)))
    for (sv, s, p), inst, o, e, c in zip(chunk, insts, outs, ex, orc):
        d = dict(solver=sv, set=s, n_out=e["n"], exact_valid=bool(e["valid"]), oracle_valid=bool(c["valid"]), repaired=None,
                 oracle_valid_after=bool(c["valid"]) if e["valid"] else False)
        dev, ne = angdev(inst, o); d["max_angle_dev"] = dev
        if e["valid"] and not c["valid"]:
            fixed, rep = repair(inst, o)
            d["repaired"] = bool(rep["ok"]); d["oracle_valid_after"] = bool(rep["ok"]); d["repair_rotated"] = rep["n_rotated"]
            d["max_displacement"] = rep["max_displacement"]
            if rep["ok"]:
                d["max_angle_dev_after"] = angdev(inst, fixed)[0]
        with open(PC, "a") as f: f.write(json.dumps(d) + "\n")
    print(i + len(chunk), "/", len(todo), flush=True)
