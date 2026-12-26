"""F17 (#74) on Modal. From finals/ (WSL/Linux, `pip install modal`, `modal token set` done once; no key belongs in this repo):
  modal run experiments/f17_modal.py --run RUNDIR --out OUT [--t 60] [--seeds 3] [--per-order 2] [--names 228,Z80252]
RUNDIR: finished runs (run_matrix.py). Resumable: finished pairs in OUT are skipped. The arms of a pair (same marker and seed) run one after
the other in one container on one core, so they share the hardware; the first arm alternates. Report: f17_insert.py --report OUT/pairs_T60"""
import glob, json, os, sys, time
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
             .env({"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", "ENGINE_BIN": "/fin/engine/target/release/marker"})
             .add_local_dir(FIN / "server", "/fin/server", ignore=lambda p: p.suffix != ".py")
             .add_local_dir(FIN / "data", "/fin/data")
             .add_local_file(HERE / "f17_insert.py", "/fin/experiments/f17_insert.py"))
app = modal.App("kas-f17-insert", image=image)
vol = modal.Volume.from_name("kas-f17", create_if_missing=True)          # no-fit polygons only


def _exp():
    os.chdir("/fin"); sys.path[:0] = ["/fin", "/fin/experiments"]
    import f17_insert
    return f17_insert


@app.function(cpu=8, memory=4096, timeout=900, volumes={"/vol": vol}, retries=1)
def nfp(name, tag):
    import pickle
    X = _exp(); from server import insert
    p = f"/vol/{tag}/{name}.pkl"
    if os.path.exists(p): return name, 0, 0.0
    o = X.Order.parse(json.load(open(f"data/{name}.json")), name); t = time.time()
    x = insert.nfp_table(X.build_items(o, {s: 1 for s in o.sizes}, "free"), 8); t = time.time() - t
    os.makedirs(f"/vol/{tag}", exist_ok=True); pickle.dump(x, open(p, "wb")); vol.commit(); return name, len(x), t


def _setup(marker, tag):
    vol.reload(); X = _exp(); os.makedirs("/tmp/m", exist_ok=True)
    if not os.path.lexists("/tmp/m/nfp"): os.symlink(f"/vol/{tag}", "/tmp/m/nfp")
    f = f"/tmp/m/{marker['name']}_m{marker['marker']}.json"; json.dump(marker, open(f, "w")); return X, f


@app.function(cpu=1, memory=2048, timeout=600, volumes={"/vol": vol}, retries=1)
def probe(marker, tag):
    X, f = _setup(marker, tag); return X.probe1(f)


@app.function(cpu=1, memory=2048, timeout=1800, volumes={"/vol": vol}, retries=2, max_containers=100)
def pair(marker, seed, T, first, tag):
    X, f = _setup(marker, tag); out = []
    for arm in (["E", "I"] if first == "E" else ["I", "E"]) + (["S"] if seed == 0 else []):
        r = X.job((f, seed, arm, T, "/tmp/r.json")); out.append(json.loads(json.dumps(r)))
    return out


@app.local_entrypoint()
def main(run: str, out: str, t: float = 60, seeds: int = 3, per_order: int = 2, names: str = ""):
    import hashlib
    run, out = os.path.abspath(run), os.path.abspath(out); os.chdir(FIN); sys.path[:0] = [str(FIN), str(HERE)]
    import f17_insert as X
    if not os.path.isdir(f"{out}/markers"): X.extract(run, f"{out}/markers", per_order)
    ms = {os.path.basename(f)[:-5]: json.load(open(f)) for f in sorted(glob.glob(f"{out}/markers/*.json"))}
    if names: ms = {k: m for k, m in ms.items() if m["name"] in names.split(",")}
    orders = sorted({m["name"] for m in ms.values()}); h = hashlib.sha256((FIN / "server/insert.py").read_bytes())
    for n in orders: h.update((FIN / f"data/{n}.json").read_bytes())
    tag = h.hexdigest()[:12]; t0 = time.time()                          # new code or data: new no-fit polygons
    for n, k, s in nfp.map(orders, kwargs={"tag": tag}): print(f"NFP {n:20s} {k} in {s:.1f} s on 8 cores" if k else f"NFP {n:20s} cached", flush=True)
    if not os.path.exists(f"{out}/probe.json"):
        pr = dict(probe.map(ms.values(), kwargs={"tag": tag})); json.dump(pr, open(f"{out}/probe.json", "w"), indent=1)
        for m, r in pr.items(): print(f"PROBE {m:26s} pieces {r['n']:4d} | right end {r['edge']:2d}, can end >=1/5/10 mm earlier {r['in1']}/{r['in5']}/{r['in10']} | other place {r['other']}")
    d = f"{out}/pairs_T{t:g}"; os.makedirs(d, exist_ok=True); todo = []
    for s in range(seeds):
        for i, (k, m) in enumerate(ms.items()):
            if not all(os.path.exists(f"{d}/{k}_{a}_s{s}.json") for a in ("EIS" if s == 0 else "EI")): todo.append((m, s, t, "EI"[(i + s) % 2], tag))
    print(f"{len(todo)} pairs, T={t:g} s", flush=True)
    for rs in pair.starmap(todo, order_outputs=False, return_exceptions=True):
        if isinstance(rs, BaseException): print("FAILED", repr(rs)[:300], flush=True); continue
        for r in rs: json.dump(r, open(f"{d}/{r['marker']}_{r['arm']}_s{r['seed']}.json", "w"))
        print(f"{rs[0]['marker']:26s} s{rs[0]['seed']} " + "  ".join(f"{r['arm']} {100*(1-r['L']/r['L0']):+.3f}%" for r in sorted(rs, key=lambda r: r["arm"])), flush=True)
    print(f"done in {time.time() - t0:.0f} s"); X.report(d)
