#!/usr/bin/env python3
"""E0 harness: run KAS block-compressor engine ('ours', kas/target/release/spp) and upstream sparrow
(external/sparrow/target/release/sparrow) on ESICUP/gardeyn strip-packing instances, validate, log JSONL.

  esicup.py run --instances trousers,swim --engines ours,sparrow --gaps none,1mm --T 80 --seeds 0,1,2,3 \
                --workers 2 --out results/bench/esicup/K0 [--jobs 1] [--split native|same]
  esicup.py records          # best-known (records SVG) strip width / density per instance
  esicup.py validate --instance X --gap none|1mm --solution sol.json   (our spp format or upstream final_*.json)

Gap mode '1mm': min_item_separation g = H*1.005/1500 (1 mm on a 1500 mm strip, + the same 0.5 % f32 margin kas uses:
SEP=1.005), strip_height = H + 2g - 2*YS with YS = 0.003*H/1500 (kas recipe, kas-blocks/src/lib.rs).
Both engines receive the identical prepared instance file.  Needs shapely (use the repo .venv).
"""
import argparse, json, math, os, re, subprocess, sys, tempfile, time, itertools, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "external/sparrow/data/input"
REC = ROOT / "external/sparrow/data/records"
OURS = ROOT / "kas/target/release/spp"
UPSTREAM = ROOT / "external/sparrow/target/release/sparrow"
NICE = os.environ.get("ESICUP_NICE")  # e.g. "19": prefix commands with `nice -n 19`


def load(name):
    return json.load(open(DATA / f"{name}.json"))


def gap_params(H, gap):
    if gap == "none":
        return 0.0, 0.0
    if gap == "1mm":
        return H * 1.005 / 1500.0, 0.003 * H / 1500.0
    raise ValueError(gap)


def prepare_instance(name, gap, dst):
    d = load(name)
    H = float(d["strip_height"])
    g, ys = gap_params(H, gap)
    d = dict(d)
    d["name"] = f"{name}_{gap}"
    if g > 0:
        d["min_item_separation"] = g
        d["strip_height"] = H + 2 * g - 2 * ys
    Path(dst).parent.mkdir(parents=True, exist_ok=True)
    json.dump(d, open(dst, "w"))
    return d, H, g


def item_polys(d):
    from shapely.geometry import Polygon
    return {it["id"]: Polygon(it["shape"]["data"]) for it in d["items"]}


def total_area(d, polys):
    return sum(polys[it["id"]].area * it["demand"] for it in d["items"])


def validate(d, g, sw, placed):
    """placed: list of (item_id, rot_deg, tx, ty).  Transformation: p' = R(rot) p + t on the ORIGINAL shape (jagua ext frame).
    Checks demand, allowed rotations, inside container deflated by g/2, pairwise distance >= g (overlap area ~0 if g==0)."""
    from shapely import affinity
    from shapely.geometry import box
    from shapely.strtree import STRtree
    polys = item_polys(d)
    Hs = float(d["strip_height"])
    tol = 1e-6 * max(sw, Hs)
    cnt = {}
    for it in d["items"]:
        cnt[it["id"]] = 0
    shapes, ids = [], []
    for (iid, rot, tx, ty) in placed:
        cnt[iid] += 1
        shapes.append(affinity.translate(affinity.rotate(polys[iid], rot, origin=(0, 0)), tx, ty))
        ids.append(iid)
    rep = {"valid": True, "reason": "", "max_overlap": 0.0, "min_dist": None}
    for it in d["items"]:
        if cnt[it["id"]] != it["demand"]:
            return {**rep, "valid": False, "reason": f"demand item {it['id']}: {cnt[it['id']]} != {it['demand']}"}
    byid = {it["id"]: it for it in d["items"]}
    for iid, rot, _, _ in placed:
        r = byid[iid]["orientation"]["rotation"]
        if r.get("mode") == "discrete":
            if min(abs(((rot - a) + 180) % 360 - 180) for a in r["angles"]) > 1e-2:
                return {**rep, "valid": False, "reason": f"rotation {rot} not allowed for item {iid}"}
    c = box(g / 2 - tol, g / 2 - tol, sw - g / 2 + tol, Hs - g / 2 + tol)
    for s, iid in zip(shapes, ids):
        if not c.contains(s):
            out = s.difference(c).area
            if out > 4 * tol * math.sqrt(s.area):
                return {**rep, "valid": False, "reason": f"item {iid} outside strip (area {out:.3g})"}
    tree = STRtree(shapes)
    mind = float("inf")
    for i, s in enumerate(shapes):
        q = s.buffer(g + 2 * tol) if g > 0 else s
        for j in tree.query(q):
            if j <= i:
                continue
            o = s.intersection(shapes[j]).area
            lim = 4 * tol * math.sqrt(min(s.area, shapes[j].area))
            rep["max_overlap"] = max(rep["max_overlap"], o)
            if o > lim:
                return {**rep, "valid": False, "reason": f"overlap {ids[i]}/{ids[j]} area {o:.3g}"}
            if g > 0:
                dd = s.distance(shapes[j])
                mind = min(mind, dd)
                if dd < g - 2 * tol:
                    return {**rep, "valid": False, "reason": f"gap {dd:.4g} < {g:.4g} {ids[i]}/{ids[j]}"}
    rep["min_dist"] = None if mind == float("inf") else mind
    xs = [s.bounds for s in shapes]
    rep["x_extent"] = max(b[2] for b in xs) - min(b[0] for b in xs)
    return rep


def run_one(job, out, timeout_slack=60):
    name, engine, gap, T, seed, workers, split = job
    key = f"{name}|{engine}|{gap}|{T}|{seed}|{workers}"
    rd = Path(out) / "runs" / re.sub(r"[^A-Za-z0-9_.-]", "_", key)
    rd.mkdir(parents=True, exist_ok=True)
    inst = rd / "instance.json"
    d, H, g = prepare_instance(name, gap, inst)
    polys = item_polys(d)
    area = total_area(d, polys)
    pre = ["nice", "-n", NICE] if NICE else []
    t0 = time.time()
    rec = {"key": key, "instance": name, "engine": engine, "gap": gap, "T": T, "seed": seed, "workers": workers,
           "H": H, "g": g, "area": area, "n_items": sum(i["demand"] for i in d["items"]), "split": split}
    if engine == "ours":
        frac = 0.5
        cmd = pre + [str(OURS), "--instance", str(inst), "--out", str(rd / "sol.json"), "--t", str(T), "--seed", str(seed),
                     "--workers", str(workers), "--explore-frac", str(frac)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=T * 3 + timeout_slack)
        rec["wall"] = time.time() - t0
        if p.returncode != 0:
            return {**rec, "error": p.stderr[-500:]}
        s = json.load(open(rd / "sol.json"))
        sw, placed = s["strip_width"], [tuple(x) for x in s["items"]]
        rec.update(evals=s["evals"], moves=s["moves"], iters=s["iters"], engine_wall=s["wall"], trace=s["trace"],
                   evals_per_s=s["evals"] / s["wall"] if s["wall"] > 0 else None, explore_frac=frac)
    elif engine == "sparrow":
        if split == "same":
            e = int(round(T * 0.5)); c = T - e
            tl = ["-e", str(e), "-c", str(c)]; rec["explore_frac"] = 0.5
        else:
            tl = ["-t", str(T)]; rec["explore_frac"] = 0.8
        wd = rd / "cwd"
        shutil.rmtree(wd, ignore_errors=True); wd.mkdir()
        cmd = pre + [str(UPSTREAM), "-i", str(inst)] + tl + ["-s", str(seed), "--workers", str(workers)]
        p = subprocess.run(cmd, cwd=wd, capture_output=True, text=True, timeout=T * 3 + timeout_slack)
        rec["wall"] = time.time() - t0
        fj = wd / "output" / f"final_{d['name']}.json"
        if p.returncode != 0 or not fj.exists():
            return {**rec, "error": (p.stderr or p.stdout)[-500:]}
        s = json.load(open(fj))["solution"]
        sw = s["strip_width"]
        placed = [(x["item_id"], x["transformation"]["rotation"], *x["transformation"]["translation"])
                  for x in s["layout"]["placed_items"]]
        rec["sp_density"] = s["density"]
        # best-effort: mean of the non-zero per-call "[SEP] finished, evals/s: N K" log lines (explore phase only; the log
        # rounds time to 0.1 s, so a time-weighted mean is not possible).  NOT comparable 1:1 with ours (total evals / wall).
        vals = []
        lg = wd / "output" / "log.txt"
        if lg.exists():
            for ln in open(lg, errors="replace"):
                m = re.search(r"evals/s: (\d+) K", ln)
                if m and int(m.group(1)) > 0:
                    vals.append(int(m.group(1)) * 1000)
        rec["evals_per_s"] = sum(vals) / len(vals) if vals else None
        rec["evals_per_s_note"] = "mean of explore-phase log lines (best effort, not comparable with ours)"
        shutil.rmtree(wd / "output", ignore_errors=True) if os.environ.get("ESICUP_KEEP") is None else None
    else:
        raise ValueError(engine)
    Hs = float(d["strip_height"])
    v = validate(d, g, sw, placed)
    rec.update(strip_width=sw, valid=v["valid"], reason=v["reason"], max_overlap=v["max_overlap"], min_dist=v["min_dist"],
               x_extent=v.get("x_extent"), Hs=Hs)
    rec["rho_sparrow"] = area / (sw * Hs)               # what sparrow reports (== standard density when g = 0)
    rec["rho"] = area / ((sw - 2 * g) * H)              # kas block convention: width = sw - 2*SEP, height = H (equal to rho_sparrow when g=0)
    if v["valid"]:
        pass
    return rec


def done_keys(path):
    if not Path(path).exists():
        return set()
    return {json.loads(l)["key"] for l in open(path) if l.strip() and "error" not in json.loads(l)}


def cmd_run(a):
    out = Path(a.out).resolve(); out.mkdir(parents=True, exist_ok=True)  # absolute: upstream runs in a temp cwd
    res = out / "results.jsonl"
    done = done_keys(res)
    names = a.instances.split(",")
    # interleave engines inside each (instance, gap, T, seed) so paired runs see the same machine load
    jobs = []
    for T in [int(x) for x in a.T.split(",")]:
        for name, gap, seed in itertools.product(names, a.gaps.split(","), [int(x) for x in a.seeds.split(",")]):
            for eng in a.engines.split(","):
                job = (name, eng, gap, T, seed, a.workers, a.split)
                key = f"{name}|{eng}|{gap}|{T}|{seed}|{a.workers}"
                if key not in done:
                    jobs.append(job)
    print(f"{len(jobs)} runs to do ({len(done)} already done)", flush=True)
    import threading
    lock = threading.Lock()

    def work(j):
        try:
            r = run_one(j, out)
        except Exception as ex:  # noqa
            r = {"key": f"{j[0]}|{j[1]}|{j[2]}|{j[3]}|{j[4]}|{j[5]}", "instance": j[0], "engine": j[1], "gap": j[2], "T": j[3],
                 "seed": j[4], "error": repr(ex)}
        with lock:
            open(res, "a").write(json.dumps(r) + "\n")
        print(r["key"], "ERR " + r["error"][:120] if "error" in r else f"sw={r['strip_width']:.3f} rho={r['rho']:.4f} valid={r['valid']} wall={r['wall']:.1f}", flush=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        list(ex.map(work, jobs))


def svg_width(name):
    s = open(REC / f"final_best_{name}.svg").read()
    m = re.search(r"bbox: \[x_min: [-\d.]+, y_min: [-\d.]+, x_max: ([\d.]+), y_max: ([\d.]+)\]", s)
    return float(m.group(1)), float(m.group(2))


def cmd_records(a):
    from shapely.geometry import Polygon
    rows = []
    for f in sorted(REC.glob("final_best_*.svg")):
        name = f.stem.replace("final_best_", "")
        d = load(name)
        polys = item_polys(d)
        area = total_area(d, polys)
        w, h = svg_width(name)
        rows.append({"instance": name, "record_width": w, "strip_height": float(d["strip_height"]), "svg_bin_height": h,
                     "record_density": area / (w * float(d["strip_height"])), "area": area})
    out = Path(a.out) if a.out else None
    for r in rows:
        print(json.dumps(r))
    if out:
        out.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def cmd_validate(a):
    d = json.load(open(a.instance)) if a.instance.endswith(".json") else None
    d, H, g = prepare_instance(a.instance, a.gap, tempfile.mktemp(suffix=".json")) if d is None else (d, d["strip_height"], d.get("min_item_separation", 0))
    s = json.load(open(a.solution))
    if "items" in s:
        sw, placed = s["strip_width"], [tuple(x) for x in s["items"]]
    else:
        s = s["solution"]; sw = s["strip_width"]
        placed = [(x["item_id"], x["transformation"]["rotation"], *x["transformation"]["translation"]) for x in s["layout"]["placed_items"]]
    print(json.dumps(validate(d, g, sw, placed)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("run")
    r.add_argument("--instances", required=True); r.add_argument("--engines", default="ours,sparrow")
    r.add_argument("--gaps", default="none"); r.add_argument("--T", default="80"); r.add_argument("--seeds", default="0,1,2,3")
    r.add_argument("--workers", type=int, default=2); r.add_argument("--jobs", type=int, default=1)
    r.add_argument("--split", choices=["native", "same"], default="native",
                   help="native: ours 50:50 explore/compress (kas/blk), upstream -t (80:20 sparrow default); same: both 50:50")
    r.add_argument("--out", required=True)
    r.set_defaults(f=cmd_run)
    q = sp.add_parser("records"); q.add_argument("--out"); q.set_defaults(f=cmd_records)
    v = sp.add_parser("validate")
    v.add_argument("--instance", required=True); v.add_argument("--gap", default="none"); v.add_argument("--solution", required=True)
    v.set_defaults(f=cmd_validate)
    a = ap.parse_args(); a.f(a)
