"""bench_final.py on Modal: whole orders as the app computes them, one 8-core container per order and seed, all at the same time.
  modal run experiments/modal_final.py --out runs/modal-final.jsonl [--budget 300] [--seeds 0] [--mode free] [--names 228,Z80252]
From finals/ (WSL/Linux; `modal token set` done once, no key in this repo). Default: the 10 multi-size orders. Orders already in OUT are skipped."""
import json, os, sys, time
from pathlib import Path
import modal

HERE = Path(__file__).resolve().parent; FIN = HERE.parent; CORES = 8
NAMES = "228,Z80252,44720,232161,282626,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE"
image = modal.Image.debian_slim(python_version="3.13")
if modal.is_local():
    image = (image.apt_install("curl", "build-essential")
             .run_commands("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable")
             .add_local_dir(FIN / "engine", "/fin/engine", copy=True, ignore=["target", "target/**", "**/target/**"])
             .run_commands("cd /fin/engine && . $HOME/.cargo/env && cargo build --release -p marker")
             .pip_install("numpy==2.5.5", "scipy==1.18.1", "shapely==2.2.0")
             .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "ENGINE_BIN": "/fin/engine/target/release/marker", "SOLVER_PROCS": str(CORES)})
             .add_local_dir(FIN / "server", "/fin/server", ignore=lambda p: p.suffix != ".py")
             .add_local_dir(FIN / "data", "/fin/data")
             .add_local_file(HERE / "bench_final.py", "/fin/experiments/bench_final.py"))
app = modal.App("kas-final", image=image)


@app.function(cpu=CORES, memory=8192, timeout=2400, retries=1)
def order(name, budget, seed, mode):
    import subprocess
    if os.path.exists("/tmp/r.jsonl"): os.remove("/tmp/r.jsonl")
    r = subprocess.run([sys.executable, "experiments/bench_final.py", "/tmp/r.jsonl", str(budget), str(seed), mode, name], cwd="/fin", capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr[-1500:])
    return dict(json.loads(open("/tmp/r.jsonl").read()), machine=f"modal {CORES} cores")


@app.local_entrypoint()
def main(out: str, budget: float = 300, seeds: str = "0", mode: str = "free", names: str = NAMES):
    key = lambda r: (r["dataset"], r["budget"], r["seed"], r["mode"]); os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True); t0 = time.time()
    rows = {key(r): r for r in map(json.loads, open(out))} if os.path.exists(out) else {}
    want = [(n, budget, int(s), mode) for s in seeds.split(",") for n in names.split(",")]; todo = [w for w in want if w not in rows]
    print(f"{len(todo)} orders to run, {len(want) - len(todo)} done", flush=True)
    for r in order.starmap(todo, order_outputs=False, return_exceptions=True):
        if isinstance(r, BaseException): print("FAILED", repr(r)[:1500], flush=True); continue
        rows[key(r)] = r; open(out, "a").write(json.dumps(r) + "\n"); print(f"finished {r['dataset']} seed {r['seed']} {time.time() - t0:.0f} s", flush=True)
    for s in sorted({w[2] for w in want}):
        rs = [rows[w] for w in want if w[2] == s and w in rows]
        if not rs: continue
        print(f"\nseed {s}\n{'order':20s}{'before SLP %':>13s}{'final %':>9s}{'fabric m':>10s}{'markers':>8s}{'time s':>8s}{'overlap mm':>11s}  valid")
        for r in rs: print(f"{r['dataset']:20s}{100*r['eff_before']:13.2f}{100*r['eff']:9.2f}{r['fabric_area']/r['width']/1000:10.2f}{len(r['markers']):8d}{r['wall_s']:8.1f}{r['max_overlap_mm']:11.4f}  {r['valid']}")
        a = sum(r["kit_area"] for r in rs); pool = lambda k: 100 * a / sum(r["kit_area"] / r[k] for r in rs)
        print(f"{'POOLED':20s}{pool('eff_before'):13.2f}{pool('eff'):9.2f}{sum(r['fabric_area']/r['width'] for r in rs)/1000:10.2f}   {len(rs)} orders, {sum(not r['valid'] for r in rs)} invalid")
