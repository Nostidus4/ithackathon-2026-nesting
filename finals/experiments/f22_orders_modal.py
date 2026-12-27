"""f22_orders.py on Modal: one 8-core container per (order, seed); all configurations run in it one after another.
  python experiments/f22_orders_modal.py --stage 1 --dry                                          jobs, core-hours and price, nothing is started
  python experiments/f22_orders_modal.py --stage 1                                                F32: base and six arms, seeds 10 and 11, rows in runs/f32-s1.jsonl
  python experiments/f22_orders_modal.py --stage 2 --arm auto                                     F32: the arm chosen by stage 1 against base, seeds 12, 13, 14
  python experiments/f22_orders_modal.py --out runs/x.jsonl [--budget 300] [--seeds 0,1] [--names 228,Z80252] [--cfgs JSON]
  python experiments/f22_orders_modal.py --out runs/f22-heldout.jsonl --data-dir DIR --frozen COMMIT
From finals/ (WSL/Linux; active Modal profile, no key in this repo). Started with python, not `modal run`, so that the guard and the cost limit
come before anything is built. Orders travel as function arguments: no data file is in the image.
The app is detached: it goes on when this process dies. Every finished row is put in the Modal Dict STORE at once and stays there until it is on the
local disk. The same command again collects what is finished, waits for what still runs and starts only the rest. To stop: `modal app stop <id>`,
then add --respawn to the next launch."""

import json, os, sys, time
from pathlib import Path
import modal

HERE = Path(__file__).resolve().parent
FIN = HERE.parent
CORES = 8
GIB = 8
TIMEOUT = 4 * 3600
PARALLEL = 40
STORE = "kas-f32-rows"
image = modal.Image.debian_slim(python_version="3.13")
if modal.is_local():
    image = (
        image.apt_install("curl", "build-essential")
        .run_commands("curl -sSf https://sh.rustup.rs | sh -s -- -y --profile minimal --default-toolchain stable")
        .add_local_dir(FIN / "engine", "/fin/engine", copy=True, ignore=["target", "target/**", "**/target/**"])
        .run_commands("cd /fin/engine && . $HOME/.cargo/env && cargo build --release -p marker")
        .pip_install("numpy==2.5.5", "scipy==1.18.1", "shapely==2.2.0")
        .env(
            {
                "OMP_NUM_THREADS": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "ENGINE_BIN": "/fin/engine/target/release/marker",
                "SOLVER_PROCS": str(CORES),
            }
        )
        .add_local_dir(FIN / "server", "/fin/server", ignore=lambda p: p.suffix != ".py")
        .add_local_file(HERE / "f22_orders.py", "/fin/experiments/f22_orders.py")
    )
app = modal.App("kas-f32-orders", image=image)
store = modal.Dict.from_name(STORE, create_if_missing=True)  # no network access before the first use


def stored(store, jid, names):
    """The rows of a job when all are there and come from one container, else None."""
    rows = [json.loads(t) if (t := store.get(f"{jid}:{c}")) else None for c in names]
    return rows if all(rows) and len({r["pair"] for r in rows}) == 1 else None


# request = limit: an arm that starts more threads than the others gets no extra cores
@app.function(
    cpu=(CORES, CORES),
    memory=GIB * 1024,
    timeout=TIMEOUT,
    retries=modal.Retries(max_retries=2, initial_delay=10.0),
    max_containers=PARALLEL,
)
def order(job):
    """A retry is on another machine, so it starts the job from its first configuration and overwrites the rows of the failed attempt."""
    sys.path.insert(0, "/fin/experiments")
    os.chdir("/fin")
    import f22_orders as F

    jid = F.job_id(job)
    return stored(store, jid, job["cfgs"]) or F.pair(job, lambda r: store.put(f"{jid}:{r['cfg']}", json.dumps(r)))


def collect(jobs, store, spawn, attach, respawn=False, wait=15, sleep=time.sleep):
    """Yields the rows, or an exception, of every job. spawn(job) starts one and returns its call, attach(id) finds the call of an earlier launch."""
    import f22_orders as F

    calls, offline = {}, 0
    for j in jobs:
        jid = F.job_id(j)
        rows = stored(store, jid, j["cfgs"])
        old = store.get(f"{jid}:call")
        if rows:
            calls[jid] = (j, None, rows)
        else:
            calls[jid] = (j, attach(old) if old and not respawn else None, None)
    for jid, (j, call, rows) in calls.items():
        if call is None and rows is None:
            call = spawn(j)
            store.put(f"{jid}:call", call.object_id)
            calls[jid] = (j, call, None)
    print(f"{len(calls)} jobs under way or finished on Modal; closing this process does not stop them", flush=True)
    while calls:
        for jid, (j, call, rows) in list(calls.items()):
            err = None
            if rows is None:
                try:
                    rows = call.get(timeout=0)
                    offline = 0
                except modal.exception.ConnectionError as e:  # says nothing about the job
                    offline += 1
                    if offline > 40 * len(calls):
                        raise SystemExit(f"no connection to Modal ({e}); run the same command again later")
                    continue
                except (modal.exception.TimeoutError, TimeoutError) as e:
                    if type(e) in (modal.exception.TimeoutError, TimeoutError):
                        continue  # not finished; the subclasses mean that the function or its output timed out
                    err = e
                except Exception as e:
                    err = e
            del calls[jid]
            if err is not None:
                store.pop(f"{jid}:call", None)
                yield err
                continue  # after its retries; the next launch starts it again
            yield rows  # on the local disk when the generator continues
            for k in ("call", *j["cfgs"]):
                store.pop(f"{jid}:{k}", None)
        if calls:
            sleep(wait)


def execute(jobs, respawn):
    with modal.enable_output(), app.run(detach=True):
        yield from collect(jobs, store, order.spawn, modal.FunctionCall.from_id, respawn)


if __name__ == "__main__":
    import argparse

    sys.path.insert(0, str(HERE))
    import f22_orders

    p = f22_orders.parser(
        argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    )
    p.add_argument("--respawn", action="store_true", help="do not wait for the calls of an earlier launch")
    a = p.parse_args()
    f22_orders.drive(a, lambda jobs: execute(jobs, a.respawn), CORES, f"modal {CORES} cores", TIMEOUT, GIB, PARALLEL)
