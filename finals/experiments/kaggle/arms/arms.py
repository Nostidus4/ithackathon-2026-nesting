"""Paired screening: every arm on the same machine, datasets in the outer loop so that slow moments hit all arms alike.  arms.py OUT.jsonl SEED BUDGET [SHARD]   SHARD 0..3 = one of the four datasets"""
import json, os, subprocess, sys
OUT, SEED, B = sys.argv[1:4]; X = os.path.dirname(os.path.abspath(__file__))
ARMS = {"main": {}, "mi70": {"mi_from": .7, "mi_km": 16}, "mi70conc": {"mi_from": .7, "mi_km": 16, "fresh_end": .45, "top": 0, "cont_from": .45}, "sh40": {"sh": .4}, "short5": {"short_len": 5000}, "short3": {"short_len": 3000}}
NAMES = ("228", "Z80252", "44720", "232161")
for d in NAMES[int(sys.argv[4]):][:1] if len(sys.argv) > 4 else NAMES:
    for a, c in ARMS.items():
        e = {**os.environ, "PLANNER_CFG": json.dumps(c), "SOLVER_PROCS": str(os.cpu_count())}; print("==", a, d, flush=True)
        subprocess.run([sys.executable, X + "/noise_run.py", OUT, B, "free", SEED, d, "--tag", a], env=e)
