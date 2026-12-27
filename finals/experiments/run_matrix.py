"""Experiment matrix: datasets x modes x seeds x limits, one JSONL line per run, resumable.

    python experiments/run_matrix.py --tag base --tier quick            # 4 dev sets, free, seed 0
    python experiments/run_matrix.py --tag base --tier val              # 10 sets, free, seed 0
    python experiments/run_matrix.py --tag base --tier full             # 10 sets x 3 modes x 3 seeds
    python experiments/run_matrix.py --tag lim --names 228 --modes free --limits '{"max_length":6000}' '{"max_layers":50}'

Defaults: 300 s per dataset, 8 engine processes per run, 2 runs at a time (16 physical cores).
Output: runs/<tag>/results.jsonl plus one exam-format result file per run. Runs already in results.jsonl are skipped.
Report: python experiments/report.py runs/<tag>
"""

import argparse, fcntl, glob, json, os, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEV = ["228", "Z80252", "44720", "232161"]
VAL = ["282626", "54304", "9968", "IN51", "PPJ-QJM-002-100CT", "V3207-BLUE"]
MODES = ["free", "per_set", "one_way"]


def engine_env():
    """Engine binary: ENGINE_BIN, else the in-repo build, else the WSL home build (CARGO_TARGET_DIR=~/finals-target)."""
    if not os.environ.get("ENGINE_BIN") and not (ROOT / "engine/target/release/marker").exists():
        alt = Path.home() / "finals-target/release/marker"
        if alt.exists():
            os.environ["ENGINE_BIN"] = str(alt)


def key(t):
    return "|".join(
        [
            t["name"],
            t["mode"],
            str(t["seed"]),
            str(t["budget"]),
            str(t["procs"]),
            json.dumps(t["limits"], sort_keys=True),
            json.dumps(t["cfg"], sort_keys=True),
        ]
    )


def one(t):
    """A single run in this process. Mirrors experiments/bench.py."""
    os.environ["SOLVER_PROCS"] = str(t["procs"])
    os.environ["PLANNER_CFG"] = json.dumps(t["cfg"])
    engine_env()
    sys.path.insert(0, str(ROOT))
    os.chdir(ROOT)
    from server.core import Order, to_placements
    from server.planner import Planner, Infeasible, DEFAULT_LAYERS
    from server.validate import validate

    raw = json.load(open(f"data/{t['name']}.json"))
    o = Order.parse(raw, t["name"])
    lim = t["limits"]
    rec = dict(
        t,
        key=key(t),
        status="ok",
        valid=False,
        pieces=sum(int(p["quantity"]) for s in o.sizes for p in o.by_size[s]),
        order=o.order,
        W=o.W,
    )
    t0 = time.time()
    p = Planner(o, t["mode"], lim, budget=t["budget"], seed=t["seed"])
    try:
        p.run()
    except Infeasible as e:
        rec.update(status="infeasible", error=str(e), seconds=round(time.time() - t0, 1))
        return rec
    us = p.usable()
    y = p.ilp(us)
    if not y:
        rec.update(status="no_plan", error=p.last_err[:200], seconds=round(time.time() - t0, 1))
        return rec
    cap = lim.get("max_layers") or DEFAULT_LAYERS
    res = {"markers": [], "placements": []}
    markers = []
    for i, (n, v) in enumerate(y.items()):
        res["markers"].append({"marker_id": i + 1, "spreads": [min(cap, v - j) for j in range(0, v, cap)]})
        res["placements"] += to_placements(p.items(n, us[n].flips), us[n].placed, i + 1)
        markers.append(
            {
                "n": list(n),
                "layers": v,
                "L": round(us[n].L, 3),
                "util": round(p.util(n, us[n].L), 5),
                "runs": us[n].runs,
            }
        )
    seconds = time.time() - t0  # press "run" -> result, as in the exam's indicator 8
    fab = sum(us[n].L * v for n, v in y.items())
    v = validate(raw, res, t["mode"], lim)
    Path(t["out"]).write_text(json.dumps(res))
    rec.update(
        valid=bool(v["ok"]),
        area_mm2=p.total_area,
        fabric_mm=fab,
        util=p.total_area / (fab * o.W),
        lp_util=p.best_u,
        seconds=round(seconds, 1),
        max_overlap_mm=v["max_overlap_mm"],
        max_outside_mm=v["max_outside_mm"],
        errors=[e["message"] for e in v["errors"][:3]],
        markers=markers,
        spreads=sum(len(m["spreads"]) for m in res["markers"]),
        jobs=p.jobs,
        stats=p.stats,
        last_err=p.last_err[:120],
    )
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tag", required=True, help="output folder runs/<tag>")
    ap.add_argument(
        "--tier", choices=["quick", "val", "full"], help="quick: dev sets; val: all 10; full: 10 x 3 modes x 3 seeds"
    )
    ap.add_argument("--names", help="comma list, or dev | val | all")
    ap.add_argument("--modes", help="comma list of free,per_set,one_way")
    ap.add_argument("--seeds", help="comma list")
    ap.add_argument(
        "--limits", nargs="*", default=None, help="JSON objects, e.g. '{\"max_length\":6000}'; default: no limits"
    )
    ap.add_argument("--budget", type=float, default=300.0, help="seconds per dataset")
    ap.add_argument("--procs", type=int, default=8, help="engine processes per run")
    ap.add_argument("--jobs", type=int, default=2, help="runs at the same time")
    ap.add_argument("--cfg", default=os.environ.get("PLANNER_CFG", "{}"), help="PLANNER_CFG JSON")
    ap.add_argument("--one", help=argparse.SUPPRESS)
    a = ap.parse_args()
    if a.one:
        print("##" + json.dumps(one(json.loads(a.one)), ensure_ascii=False), flush=True)
        return

    sets = {"dev": DEV, "val": VAL, "all": DEV + VAL}
    tier = {
        "quick": ("dev", "free", "0"),
        "val": ("all", "free", "0"),
        "full": ("all", ",".join(MODES), "0,1,2"),
        None: ("dev", "free", "0"),
    }[a.tier]
    names = a.names or tier[0]
    names = sets.get(names) or names.split(",")
    modes = (a.modes or tier[1]).split(",")
    seeds = [int(s) for s in (a.seeds or tier[2]).split(",")]
    limits = [json.loads(x) for x in a.limits] if a.limits else [{}]
    cfg = json.loads(a.cfg)
    for n in names:
        if not (ROOT / f"data/{n}.json").exists():
            sys.exit(
                f"no data/{n}.json; have: "
                + ", ".join(sorted(Path(f).stem for f in glob.glob(str(ROOT / "data/*.json"))))
            )
    engine_env()
    eng = os.environ.get("ENGINE_BIN", str(ROOT / "engine/target/release/marker"))
    if not Path(eng).exists():
        sys.exit(f"engine not built: {eng}")
    out = ROOT / "runs" / a.tag
    out.mkdir(parents=True, exist_ok=True)
    log = out / "results.jsonl"
    commit = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True
    ).stdout.strip()
    done = {json.loads(l)["key"] for l in open(log)} if log.exists() else set()
    tasks = []
    for seed in seeds:  # seed outermost: a full first seed is usable early
        for li, lim in enumerate(limits):
            for mode in modes:
                for n in names:
                    t = {
                        "name": n,
                        "mode": mode,
                        "seed": seed,
                        "budget": a.budget,
                        "procs": a.procs,
                        "limits": lim,
                        "cfg": cfg,
                    }
                    if key(t) in done:
                        continue
                    lk = "" if not lim else "__" + "_".join(f"{k[4:]}{v:g}" for k, v in sorted(lim.items()))
                    tasks.append(
                        dict(
                            t,
                            commit=commit,
                            tag=a.tag,
                            jobs_parallel=a.jobs,
                            out=str(out / f"{n}__{mode}__s{seed}__t{a.budget:g}{lk}.json"),
                        )
                    )
    print(
        f"{len(tasks)} runs to do, {len(done)} already done; about {len(tasks) * (a.budget + 15) / a.jobs / 60:.0f} min; engine {eng}; commit {commit}",
        flush=True,
    )
    lock = open("/tmp/finals_bench.lock", "w")
    fcntl.flock(lock, fcntl.LOCK_EX)  # same machine lock as bench.py

    def launch(t):
        r = subprocess.run(
            [sys.executable, __file__, "--tag", a.tag, "--one", json.dumps(t)], capture_output=True, text=True
        )
        line = next((l[2:] for l in r.stdout.splitlines() if l.startswith("##")), None)
        rec = json.loads(line) if line else dict(t, key=key(t), status="crash", valid=False, error=r.stderr[-600:])
        rec["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
        with open(log, "a") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        u = (
            f"util {rec['util']:.4f} fabric {rec['fabric_mm'] / 1000:.2f} m"
            if "util" in rec
            else rec.get("error", "")[:160]
        )
        print(
            f"{rec['name']:20s} {rec['mode']:8s} s{rec['seed']} {json.dumps(rec['limits'])} {rec['status']:10s} valid {rec['valid']} {u} t {rec.get('seconds', 0):.0f}",
            flush=True,
        )

    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(launch, tasks))
    print(f"done -> {log}\nreport: python experiments/report.py runs/{a.tag}")


if __name__ == "__main__":
    main()
