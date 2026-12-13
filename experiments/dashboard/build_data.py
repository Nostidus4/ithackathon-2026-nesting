#!/usr/bin/env python3
"""Build web/data/{summary.json, layouts/<set>.json} from results/bench.

Re-runnable: scans whatever runs exist now. Usage:
  .venv/bin/python experiments/dashboard/build_data.py
"""
import csv, glob, json, os, re, sys, time, shutil
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance            # noqa: E402
from nesting.validate import fit_rigid                # noqa: E402

BENCH = os.path.join(ROOT, "results", "bench")
TRAIN = os.path.join(ROOT, "data", "official_repo", "train")
OUT = os.path.join(ROOT, "web", "data")

FAMILIES = [  # (prefix, key, label)
    ("trivial_shelf", "shelf", "Mốc sàn: shelf"),
    ("nfp_blf", "A", "A · NFP + BLF"),
    ("module_tiling", "B", "B · Module tiling"),
    ("overlap_min", "C", "C · Overlap minimization"),
    ("sparrow_ref", "D", "D · sparrow (SOTA tham chiếu)"),
    ("kas_", "K", "K · KAS – kit-aware sparrow (nhóm)"),
]


def family_of(run):
    for pre, key, _ in FAMILIES:
        if run.startswith(pre):
            return key
    return None


def f(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def read_csv_run(path):
    rows = {}
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        cols = rd.fieldnames or []
        if not {"set", "n", "UB_area"} <= set(cols):
            return None
        for r in rd:
            try:
                n = int(float(r["n"])); ub = int(float(r["UB_area"]))
            except (TypeError, ValueError):
                continue  # partially written row
            if not r.get("set", "").startswith("set_"):
                continue
            ok = (r.get("valid", "").strip() == "True" and r.get("oracle_valid", "").strip() != "False"
                  and r.get("status", "ok").strip() in ("ok", ""))
            rows[r["set"]] = dict(n=n, UB=ub, util=f(r.get("util")), valid=ok,
                                  oracle=r.get("oracle_valid", "").strip() or None,
                                  rt=f(r.get("runtime_s"), 0.0), err=r.get("first_error", ""))
    return rows


def read_sparrow(path_dir):
    """sparrow_ref has no csv: use a120_summary.jsonl (one best-n per set)."""
    runs = {}
    for p in glob.glob(os.path.join(path_dir, "*_summary.jsonl")):
        tag = os.path.basename(p)[:-len("_summary.jsonl")]
        rows = {}
        for line in open(p):
            try:
                d = json.loads(line)
            except ValueError:
                continue
            b = d.get("best_res") or {}
            if "set" not in d or "best_n" not in d:
                continue
            rows[d["set"]] = dict(n=int(d["best_n"]), UB=int(d["UB"]), util=None,
                                  valid=bool(b.get("valid")) and b.get("status") == "ok",
                                  oracle=None, rt=f(b.get("wall_s"), 0.0), err="",
                                  sol=os.path.join(path_dir, tag, f"{d['set']}_n{d['best_n']}", "solution_ours.json"))
        runs["sparrow_ref_" + tag] = rows
    return runs


def solution_path(run, s, row):
    if row.get("sol"):
        return row["sol"]
    for c in (f"{s}.json", f"{s}__best.json"):
        p = os.path.join(BENCH, run, c)
        if os.path.exists(p):
            return p
    return None


def encode_layout(inst, path):
    """Placement -> compact rigid transform [kit, type, theta, mqx, mqy]."""
    out = json.load(open(path))
    tid = inst.type_by_id()
    pl = []
    worst = 0.0
    for it in out["placements"]:
        t = tid[it["piece_id"]]
        Q = np.asarray(it["vertices"], float)
        u, mp, mq, res, sc = fit_rigid(t.polygon, Q)
        worst = max(worst, res)
        pl.append([int(it["set_id"]), t.index, round(float(np.angle(u)), 6),
                   round(float(mq[0]), 2), round(float(mq[1]), 2)])
    return pl, worst


def main():
    t0 = time.time()
    runs = {}   # name -> rows
    for p in sorted(glob.glob(os.path.join(BENCH, "*.csv"))):
        name = os.path.basename(p)[:-4]
        try:
            rows = read_csv_run(p)
        except Exception as e:  # being written
            print("skip", name, e); continue
        if rows:
            runs[name] = rows
        else:
            print("skip (no per-set n/UB):", name)
    for d in glob.glob(os.path.join(BENCH, "sparrow_ref")):
        runs.update({k: v for k, v in read_sparrow(d).items() if v})

    insts = {}
    def inst_of(s):
        if s not in insts:
            insts[s] = load_instance(os.path.join(TRAIN, s + ".json"))
        return insts[s]

    run_list = []
    for name, rows in sorted(runs.items()):
        fam = family_of(name)
        if fam is None:
            print("skip (unknown family):", name); continue
        for s, r in rows.items():
            I = inst_of(s)
            if r["util"] is None:
                r["util"] = r["n"] * I.A_set / (I.L * I.W)
        v = list(rows.values())
        rts = [r["rt"] for r in v]
        run_list.append(dict(
            name=name, family=fam, n_inst=len(v),
            mean_n=float(np.mean([r["n"] for r in v])),
            mean_nub=float(np.mean([r["n"] / r["UB"] for r in v])),
            mean_util=float(np.mean([r["util"] for r in v])),
            invalid=sum(not r["valid"] for r in v),
            rt_mean=float(np.mean(rts)), rt_max=float(np.max(rts)),
            oracle_checked=all(r["oracle"] == "True" for r in v),
            per_set={s: [r["n"], round(r["util"], 5), int(r["valid"]), round(r["rt"], 2)] for s, r in rows.items()},
        ))
    # best run per family
    best = {}
    for pre, key, _ in FAMILIES:
        rl = [r for r in run_list if r["family"] == key]
        if not rl:
            continue
        mx = max(r["n_inst"] for r in rl)
        cand = [r for r in rl if r["invalid"] == 0] or []
        if key == "shelf":
            cand = cand or rl
        if not cand:
            continue
        cand.sort(key=lambda r: (r["n_inst"] >= 0.9 * mx, r["mean_nub"]), reverse=True)
        best[key] = cand[0]["name"]
    for r in run_list:
        r["is_best"] = best.get(r["family"]) == r["name"]

    sets = sorted({s for r in run_list for s in r["per_set"]})
    inst_tbl = {}
    for s in sets:
        I = inst_of(s)
        inst_tbl[s] = dict(UB=I.UB_area, A_set=round(I.A_set, 2),
                           n_types=len(I.pieces), per_kit=I.pieces_per_set)

    # layouts
    lay_dir = os.path.join(OUT, "layouts")
    shutil.rmtree(lay_dir, ignore_errors=True)
    os.makedirs(lay_dir, exist_ok=True)
    worst_all = 0.0
    byname = {r["name"]: r for r in run_list}
    for s in sets:
        I = inst_of(s)
        doc = dict(set=s, L=I.L, W=I.W, A_set=I.A_set, UB=I.UB_area,
                   pieces=[dict(id=p.id, q=p.quantity, area=round(p.area, 2),
                                v=[round(float(c), 3) for c in p.polygon.ravel()]) for p in I.pieces],
                   layouts={})
        for fam, rn in best.items():
            row = runs[rn].get(s)
            if not row:
                continue
            sp = solution_path(rn, s, row)
            if not sp or not os.path.exists(sp):
                continue
            try:
                pl, w = encode_layout(I, sp)
            except Exception as e:
                print("layout fail", rn, s, e); continue
            worst_all = max(worst_all, w)
            doc["layouts"][fam] = dict(run=rn, n=row["n"], valid=row["valid"], rt=row["rt"],
                                       util=row["util"], pl=pl)
        with open(os.path.join(lay_dir, s + ".json"), "w") as fh:
            json.dump(doc, fh, separators=(",", ":"))

    summary = dict(
        generated=time.strftime("%Y-%m-%d %H:%M:%S"),
        families=[dict(key=k, label=l) for _, k, l in FAMILIES],
        best=best, sets=sets, instances=inst_tbl, runs=run_list,
        fabric=dict(L=6000, W=1500),
    )
    with open(os.path.join(OUT, "summary.json"), "w") as fh:
        json.dump(summary, fh, separators=(",", ":"))

    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(OUT) for fn in fns)
    print(f"runs={len(run_list)} sets={len(sets)} best={best}")
    print(f"max rigid-fit residual over layouts: {worst_all:.2e} mm")
    print(f"web/data size: {tot/1e6:.2f} MB  ({time.time()-t0:.1f}s)")


if __name__ == "__main__":
    main()
