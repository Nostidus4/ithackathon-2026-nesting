"""f22_orders.py on Modal: one 8-core container per (order, seed); all configurations run in it one after another.
  python experiments/f22_orders_modal.py --dry                                                    jobs and core-hours, nothing is started
  python experiments/f22_orders_modal.py --out runs/f22-orders.jsonl [--budget 300] [--seeds 0,1] [--names 228,Z80252] [--cfgs JSON]
  python experiments/f22_orders_modal.py --out runs/f22-heldout.jsonl --data-dir DIR --frozen COMMIT
From finals/ (WSL/Linux; active Modal profile, no key in this repo). Started with python, not `modal run`, so that the guard and the cost limit
come before anything is built. Orders travel as function arguments: no data file is in the image or in a volume. Results are kept by this process:
leave it running. A launch with the same --out continues."""
import os, sys
from pathlib import Path
import modal

HERE = Path(__file__).resolve().parent; FIN = HERE.parent; CORES = 8; TIMEOUT = 4 * 3600
image = modal.Image.debian_slim(python_version="3.13")
if modal.is_local():
    image = (image.apt_install("curl", "build-essential")
             .run_commands("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable")
             .add_local_dir(FIN / "engine", "/fin/engine", copy=True, ignore=["target", "target/**", "**/target/**"])
             .run_commands("cd /fin/engine && . $HOME/.cargo/env && cargo build --release -p marker")
             .pip_install("numpy==2.5.5", "scipy==1.18.1", "shapely==2.2.0")
             .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "ENGINE_BIN": "/fin/engine/target/release/marker", "SOLVER_PROCS": str(CORES)})
             .add_local_dir(FIN / "server", "/fin/server", ignore=lambda p: p.suffix != ".py")
             .add_local_file(HERE / "f22_orders.py", "/fin/experiments/f22_orders.py"))
app = modal.App("kas-f22-orders", image=image)


@app.function(cpu=CORES, memory=8192, timeout=TIMEOUT, retries=1)
def order(job):
    sys.path.insert(0, "/fin/experiments"); os.chdir("/fin")
    import f22_orders
    return f22_orders.pair(job)


def execute(jobs):
    with modal.enable_output(), app.run(): yield from order.map(jobs, order_outputs=False, return_exceptions=True)


if __name__ == "__main__":
    import argparse
    sys.path.insert(0, str(HERE)); import f22_orders
    a = f22_orders.parser(argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)).parse_args()
    f22_orders.drive(a, execute, CORES, f"modal {CORES} cores", TIMEOUT)
