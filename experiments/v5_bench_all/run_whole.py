"""Arms 6 (plain sparrow) and 7 (PackingSolver LS-DT) on the whole 6000x1500 sheet, 120 s total wall per set.
usage: run_whole.py sparrow|ps [sets_csv]
Protocol: strip packing for a fixed multiset (n kits); n searched adaptively inside ONE 120 s budget per set.
  n0 = ceil(0.80*UB_area). Slices: 35 s while >=55 s remain, else all remaining time. After a slice:
  feasible(len<=L and valid): best=n, next=min(UB,max(n+1,floor(n*L/len))) ; infeasible: next=max(best+1,min(n-1,floor(n*L/len))).
  Stop if next already known infeasible / <=best. Output = best valid complete-kit layout (largest n)."""
import csv, json, math, os, subprocess, sys, time, shutil
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src")); sys.path.insert(0, HERE)
from nesting import load_instance
from nesting.validate import validate
from nesting.solution import Solution, materialise
from sp_convert import to_sparrow, from_sparrow
sys.path.insert(0, os.path.join("/Users/mac/Documents/ITHackathon", "experiments/analysis"))
KAS = os.path.join(ROOT, "kas/target/release/kas")
SPARROW = "/Users/mac/Documents/ITHackathon/external/sparrow/target/release/sparrow"
PS = "/Users/mac/Documents/ITHackathon/external/packingsolver/build/src/irregular/packingsolver_irregular"
TRAIN = "/Users/mac/Documents/ITHackathon/data/official_repo/train"
BUDGET, SLICE, WORKERS, SEED = 120.0, 35.0, 6, 0
arm = sys.argv[1]
SETS = (sys.argv[2] if len(sys.argv) > 2 else open(os.path.join(HERE, "sets.txt")).read().strip()).split(",")
OUT = os.path.join(ROOT, "results/bench/v5_all", {"sparrow": "sparrow", "ps": "ps"}[arm]); os.makedirs(OUT, exist_ok=True)

def ccw(v):
    a = sum(v[i][0]*v[(i+1)%len(v)][1]-v[(i+1)%len(v)][0]*v[i][1] for i in range(len(v)))
    return v if a > 0 else v[::-1]

def run_sparrow(inst, n, t, d):
    inp = f"{d}/input.json"; json.dump(to_sparrow(inst, n), open(inp, "w"))
    subprocess.run([SPARROW, "-i", inp, "-t", str(int(t)), "--workers", str(WORKERS), "-s", str(SEED)], cwd=d, capture_output=True, text=True, timeout=t + 60)
    name = f"{inst.name}_n{n}"; op = f"{d}/output/final_{name}.json"
    if not os.path.exists(op): return None, None
    out = json.load(open(op)); shutil.rmtree(f"{d}/output/sols_{name}", ignore_errors=True)
    return from_sparrow(inst, n, out)

def run_ps(inst, n, t, d):
    items = []
    for p in inst.pieces:
        v = ccw([list(map(float, x)) for x in json.load(open(f"{TRAIN}/{inst.name}.json"))["pieces"][p.index]["vertices"]])
        items.append({"type": "polygon", "vertices": [{"x": x, "y": y} for x, y in v], "copies": p.quantity * n, "allowed_rotations": [{"start": 0, "end": 360}]})
    ip, cp = f"{d}/in.json", f"{d}/cert.json"
    json.dump({"objective": "open-dimension-x", "parameters": {"item_item_minimum_spacing": 1.0},
               "bin_types": [{"type": "rectangle", "width": inst.L, "height": inst.W, "copies": 1}], "item_types": items}, open(ip, "w"))
    try:
        subprocess.run([PS, "--input", ip, "--certificate", cp, "--time-limit", str(int(t)), "--seed", str(SEED), "-v", "0",
                        "--use-tree-search", "0", "--use-tree-search-periodic-packing", "0", "--use-tree-search-maximal-spaces", "0",
                        "--use-local-search-direct-trigonometry", "1"], capture_output=True, text=True, timeout=t + 20)
    except subprocess.TimeoutExpired:
        pass
    if not os.path.exists(cp): return None, None
    c = json.load(open(cp)); sol = Solution(); cnt = {}; xmax = 0.0; tot = 0
    for b in c["bins"]:
        for it in b["items"]:
            ti = it["id"]; pc = inst.pieces[ti]; th = math.radians(it["angle"]); cs, sn = math.cos(th), math.sin(th); g = pc.centroid
            k = cnt.get(ti, 0); cnt[ti] = k + 1; tot += 1
            sol.add(k // pc.quantity, ti, th, it["x"] + cs*g[0] - sn*g[1], it["y"] + sn*g[0] + cs*g[1])
    if tot != sum(p.quantity for p in inst.pieces) * n: return None, None   # not all items placed
    for pl in sol.placements: xmax = max(xmax, float(materialise(inst, pl)[:, 0].max()))
    return sol, xmax

runner = {"sparrow": run_sparrow, "ps": run_ps}[arm]
rows = []
for s in SETS:
    inst = load_instance(os.path.join(TRAIN, s + ".json")); UB = inst.UB_area
    sd = f"{OUT}/{s}"; os.makedirs(sd, exist_ok=True)
    ut0 = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
    T0 = time.time(); best = 0; tried = {}; inf_min = UB + 1; n = max(1, math.ceil(0.80 * UB)); log = []; log_all = []
    while True:
        rem = BUDGET - (time.time() - T0)
        if rem < 20: break
        t = SLICE if rem >= 55 else rem - 3
        d = f"{sd}/n{n}"; os.makedirs(d, exist_ok=True)
        t1 = time.time()
        try: sol, xmax = runner(inst, n, t, d)
        except Exception as e: sol, xmax = None, None; log.append(f"n{n} err {e!r}")
        ok = False; est = None
        if sol is not None:
            est = int(math.floor(n * inst.L / xmax))
            if xmax <= inst.L:
                v = validate(inst, sol.to_json_dict(inst)); ok = bool(v["valid"])
                if ok and n > best:
                    best = n; sol.write_json(inst, f"{OUT}/{s}.json")
        tried[n] = (xmax, ok, round(time.time() - t1, 1)); log.append(f"n{n} len={xmax} ok={ok} t={tried[n][2]}")
        print(s, log[-1], flush=True)
        if not ok: inf_min = min(inf_min, n)
        if ok: nxt = min(UB, max(n + 1, est if est else n + 1))
        else: nxt = max(best + 1, min(n - 1, est if est else n - 1))
        nxt = min(nxt, inf_min - 1)
        if nxt in tried or nxt <= best or nxt < 1 or nxt > UB:
            # leftover budget: retry best+1 once with all remaining time (longer than any earlier slice)
            rem2 = BUDGET - (time.time() - T0); b1 = best + 1
            if rem2 >= 40 and b1 <= UB and b1 in tried and tried[b1][2] < rem2 - 6 and not tried[b1][1]: n = b1; tried.pop(b1); continue
            break
        n = nxt
    rt = time.time() - T0
    ut1 = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
    valid = False; kvalid = None
    if best > 0:
        op = f"{OUT}/{s}.json"; v = validate(inst, op); valid = bool(v["valid"]); best = v.get("n", 0) if valid else 0
        kv = subprocess.run([KAS, "validate", "--instance", f"{TRAIN}/{s}.json", "--output", op, "--json"], capture_output=True, text=True)
        try: kvalid = json.loads(kv.stdout).get("valid")
        except Exception: kvalid = None
    row = dict(set=s, n=best, UB_area=UB, util=best * inst.A_set / (inst.L * inst.W), valid=valid, kas_valid=kvalid, runtime_s=round(rt, 1),
               tried=";".join(log), uptime_start=ut0, uptime_end=ut1)
    print(row, flush=True); rows.append(row)
    with open(os.path.join(ROOT, f"results/bench/v5_all/{ 'sparrow' if arm=='sparrow' else 'ps'}.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
