"""F22 (#83) steps 1 and 2 on Modal; jobs, rules and report are in f22_chain.py. From finals/ (WSL/Linux; the Modal token stays outside this repo):
  modal run experiments/f22_modal.py --step pool --out OUT --dry      number of jobs and core-hours only
  modal run experiments/f22_modal.py --step pool|1|2 --out OUT [--names 228,Z80252] [--t 60] [--seeds 2] [--spp 0.5] [--groups 4] [--data DIR] [--max-core-hours 25]
No volume: a job carries its order and blocks, each result is saved in OUT as it arrives. Run again to continue. OUT must be the same for all steps."""
import os, sys
from pathlib import Path
import modal

HERE = Path(__file__).resolve().parent; FIN = HERE.parent
image = modal.Image.debian_slim(python_version="3.13")
if modal.is_local():
    image = (image.apt_install("curl", "build-essential")
             .run_commands("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable")
             .add_local_dir(FIN / "engine", "/fin/engine", copy=True, ignore=["target", "target/**", "**/target/**"])
             .run_commands("cd /fin/engine && . $HOME/.cargo/env && cargo build --release -p marker")
             .pip_install("numpy==2.5.5", "scipy==1.18.1", "shapely==2.2.0")
             .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "ENGINE_BIN": "/fin/engine/target/release/marker"})      # KAS_POLES: server/core.py
             .add_local_dir(FIN / "server", "/fin/server", ignore=lambda p: p.suffix != ".py")
             .add_local_file(HERE / "f22_chain.py", "/fin/experiments/f22_chain.py"))
    if (HERE / "f22_order.py").exists(): image = image.add_local_file(HERE / "f22_order.py", "/fin/experiments/f22_order.py")
app = modal.App("kas-f22-chain", image=image)


@app.function(cpu=1, memory=2048, timeout=7200, retries=2, max_containers=100)
def work(i, job):
    os.chdir("/fin"); sys.path[:0] = ["/fin", "/fin/experiments"]
    import f22_chain
    return i, f22_chain.run_job(job)


@app.local_entrypoint()
def main(step: str, out: str, names: str = "", t: float = 60, seeds: int = 2, spp: float = .5, data: str = "", groups: int = 4, dry: bool = False, max_core_hours: float = 25):
    out = os.path.abspath(out); data = os.path.abspath(data) if data else str(FIN / "data"); sys.path[:0] = [str(FIN), str(HERE)]
    import f22_chain as X
    if step not in ("pool", "1", "2"): sys.exit("--step pool, 1 or 2")
    if step == "2" and not (HERE / "f22_order.py").exists(): sys.exit("experiments/f22_order.py is missing: the arm `order` would fail in every unit")
    js = X.plan(step, out, names, t, seeds, spp, data, groups)
    if any(j["est"] > 6000 for _, j in js): sys.exit("a job would be close to the time limit of its container: smaller --t")

    def mapper(jobs):
        left = set(range(len(jobs)))
        for r in work.starmap(enumerate(jobs), order_outputs=False, return_exceptions=True):
            if isinstance(r, BaseException): print("FAILED after retries:", repr(r)[:300], flush=True); continue        # it does not say which job; see below
            left.discard(r[0]); yield r
        for i in sorted(left): yield i, RuntimeError("no result from Modal")
    if X.drive(js, mapper, dry, max_core_hours): X.report(step, js)
