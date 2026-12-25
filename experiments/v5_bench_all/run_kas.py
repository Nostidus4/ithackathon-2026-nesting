"""Arm 8: kas production config on the 16 sets; reuses the 8 existing outputs in results/bench/v5_p8_time/D110."""
import json, os, shutil, subprocess, sys, time, csv
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting import load_instance
from nesting.validate import validate
SETS = open(os.path.join(ROOT, "experiments/v5_bench_all/sets.txt")).read().strip().split(",")
OUT = os.path.join(ROOT, "results/bench/v5_all/kas"); os.makedirs(OUT, exist_ok=True)
OLD = os.path.join(ROOT, "results/bench/v5_p8_time/D110")
KAS = os.path.join(ROOT, "kas/target/release/kas")
env = dict(os.environ, KAS_ROTBIAS="8", KAS_POLES="32:0,8:0.8,4:0.9", KAS_ORIENT="s3", KAS_ORIENT_SCHED="0.7:0,0.3:free")
rows = []
for s in SETS:
    ip = os.path.join(ROOT, "data/official_repo/train", s + ".json"); op = os.path.join(OUT, s + ".json")
    reused = os.path.exists(os.path.join(OLD, s + ".json"))
    ut0 = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
    if reused:
        shutil.copy(os.path.join(OLD, s + ".json"), op); rt = None
        wl = [json.loads(l) for l in open(os.path.join(ROOT, "results/bench/v5_p8_time/results_default_rc.jsonl")) if json.loads(l)["set"] == s]
        rt = wl[0]["wall"] if wl else None
    else:
        t0 = time.time()
        cmd = [KAS, "--input", ip, "--output", op, "--time", "110", "--seed", "0", "--threads", "6", "--final-compact", "--compact-slack", "120",
               "--compact-time", "20", "--compact-method", "lp", "--final-recompress", "--recompress-slack", "120", "--rc-retry", "--rc-slp",
               "--rc-lp-first", "--lp-wall", "1e-4", "--wall-margin", "5"]
        r = subprocess.run(cmd, env=env, capture_output=True, text=True, cwd=ROOT)
        rt = time.time() - t0
        open(op + ".log", "w").write(r.stdout[-3000:] + r.stderr[-3000:])
    ut1 = subprocess.run(["uptime"], capture_output=True, text=True).stdout.strip()
    inst = load_instance(ip)
    v = validate(inst, op)
    kv = subprocess.run([KAS, "validate", "--instance", ip, "--output", op, "--json"], capture_output=True, text=True)
    try: kvj = json.loads(kv.stdout); kvalid = kvj.get("valid")
    except Exception: kvalid = None
    n = v.get("n", 0) if v["valid"] else 0
    row = dict(set=s, n=n, UB_area=inst.UB_area, util=n * inst.A_set / (inst.L * inst.W), valid=v["valid"], kas_valid=kvalid,
               runtime_s=rt, reused=reused, uptime_start=ut0, uptime_end=ut1)
    print(row, flush=True); rows.append(row)
with open(os.path.join(ROOT, "results/bench/v5_all/kas.csv"), "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
