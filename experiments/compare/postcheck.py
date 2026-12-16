"""Independent validation of every output in runs.jsonl: Python exact validator + node oracle; repair if oracle flags.
usage: postcheck.py   (resumable; writes results/bench/compare/postcheck.jsonl)"""
import json, os, sys
ROOT = "/Users/mac/Documents/ITHackathon"; sys.path.insert(0, f"{ROOT}/src")
from nesting.instance import load_instance
from nesting.validate import validate
from nesting.oracle import oracle_check_many
from nesting.oracle_repair import repair
OUT = os.environ.get("COMPARE_OUT", f"{ROOT}/results/bench/compare")
PC = f"{OUT}/postcheck.jsonl"
done = set()
if os.path.exists(PC):
    for l in open(PC):
        r = json.loads(l); done.add((r["solver"], r["T"], r["set"]))
todo = []
for l in open(f"{OUT}/runs.jsonl"):
    r = json.loads(l)
    k = (r["solver"], r["T"], r["set"])
    p = f"{OUT}/out/{r['solver']}/T{r['T']}/{r['set']}.json"
    if k in done or not os.path.exists(p): continue
    todo.append((r, p))
print(len(todo), "to check", flush=True)
for i in range(0, len(todo), 15):
    chunk = todo[i:i + 15]; items = []; insts = []; outs = []
    for r, p in chunk:
        inst = load_instance(f"{ROOT}/data/official_repo/train/{r['set']}.json"); o = json.load(open(p))
        insts.append(inst); outs.append(o)
    ex = [validate(inst, o, method="exact") for inst, o in zip(insts, outs)]
    orc = oracle_check_many(list(zip(insts, outs)))
    for (r, p), inst, o, e, c in zip(chunk, insts, outs, ex, orc):
        d = dict(solver=r["solver"], T=r["T"], set=r["set"], n_run=r.get("n"), n_out=e["n"], exact_valid=bool(e["valid"]), oracle_valid=bool(c["valid"]),
                 repaired=None, oracle_valid_after=bool(c["valid"]) if e["valid"] else False)
        if e["valid"] and not c["valid"]:
            fixed, rep = repair(inst, o)
            d["repaired"] = bool(rep["ok"]); d["oracle_valid_after"] = bool(rep["ok"])
            d["repair_rounds"] = rep["rounds"]; d["repair_rotated"] = rep["n_rotated"]; d["max_displacement"] = rep["max_displacement"]
            if rep["ok"]:
                rp = p.replace("/out/", "/out_repaired/"); os.makedirs(os.path.dirname(rp), exist_ok=True)
                json.dump(fixed, open(rp, "w"))
        with open(PC, "a") as f: f.write(json.dumps(d) + "\n")
    print(i + len(chunk), "/", len(todo), flush=True)
