"""Hosts the app on Modal: one container (SQLite history + in-memory jobs), 16 cores = 32 threads. History lives on the container disk (SQLite does not suit a network volume) and is lost when the container restarts.
MODAL_PROFILE=<profile> modal deploy web_m.py     stop: modal app stop nep-web"""

import modal, subprocess

img = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("curl", "build-essential")
    .pip_install("fastapi", "uvicorn", "pydantic", "numpy", "scipy", "shapely")
    .run_commands("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal")
    .add_local_file("web.tgz", "/root/web.tgz", copy=True)
    .run_commands(
        "mkdir -p /s && tar xzf /root/web.tgz -C /s && cd /s/finals/engine && PATH=/root/.cargo/bin:$PATH RUSTFLAGS='-C target-cpu=x86-64-v3' cargo build --release 2>&1 | tail -2"
    )
)
app = modal.App("nep-web", image=img)


@app.function(cpu=(16, 16), memory=8192, min_containers=1, max_containers=1, timeout=86400)
@modal.concurrent(max_inputs=200)
@modal.web_server(8700, startup_timeout=120)
def web():
    import os

    os.makedirs("/data", exist_ok=True)
    e = dict(
        os.environ,
        ENGINE_BIN="/s/finals/engine/target/release/marker",
        CUTPLAN_HOST="0.0.0.0",
        CUTPLAN_PORT="8700",
        CUTPLAN_CORES="32",
        CUTPLAN_DATA_DIR="/data",
        CUTPLAN_TRUSTED_PROXIES="127.0.0.0/8,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16",
        OMP_NUM_THREADS="1",
    )
    subprocess.Popen(["python", "-m", "server"], cwd="/s/finals", env=e)
