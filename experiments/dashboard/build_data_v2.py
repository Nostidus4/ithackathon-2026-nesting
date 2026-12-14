#!/usr/bin/env python3
"""Build web-react/public/data/** for the React dashboard from results/bench (read-only).

Re-runnable (also while benchmarks are still writing: partial lines/files are skipped):
  PYTHONPATH=src .venv/bin/python experiments/dashboard/build_data_v2.py [--out web-react/public/data]

Output
  summary.json            datasets, instances, methods, per-method per-instance results, analysis
  layouts/<instance>.json piece geometry + placements (rigid transforms) of every run that has a solution file
Every number comes from the result files; nothing is invented.
"""
import argparse, csv, glob, json, os, re, shutil, sys, time
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance   # noqa: E402
from nesting.validate import fit_rigid        # noqa: E402

BENCH = os.path.join(ROOT, "results", "bench")
TRAIN = os.path.join(ROOT, "data", "official_repo", "train")
Q0 = os.path.join(ROOT, "data", "synthetic_q0")
CIRC = os.path.join(ROOT, "data", "synthetic_circles")

LOGT = re.compile(r"\[\s*([\d.]+)s\]\s+commit n=(\d+)/(\d+)")
FALL = re.compile(r"fallback n=(\d+)/(\d+).*?\bt=([\d.]+)s")
WARNINGS = []


def fnum(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


def jsonl(path):
    rows = []
    if not os.path.exists(path):
        return rows
    for line in open(path, errors="ignore"):
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue  # partial line still being written
    return rows


def parse_log(path):
    """Anytime curve [[t, n], ...] from a kas log."""
    if not path or not os.path.exists(path):
        return []
    pts = []
    for line in open(path, errors="ignore"):
        m = FALL.search(line)
        if m:
            pts.append([round(float(m.group(3)), 3), int(m.group(1))])
            continue
        m = LOGT.search(line)
        if m:
            pts.append([float(m.group(1)), int(m.group(2))])
    return pts


DONE = re.compile(r"done n=\d+/\d+.*?wall=([\d.]+)s")


def log_wall(path):
    """Solver's own monotonic wall from the kas log line 'done ... wall=XX.XXs' (None if absent)."""
    if not path or not os.path.exists(path):
        return None
    w = None
    for line in open(path, errors="ignore"):
        m = DONE.search(line)
        if m:
            w = float(m.group(1))
    return w


def wall_fields(ext, logw):
    """-> (wall, extra). wall = log wall when present; external wall kept as secondary field."""
    if logw is None:
        return ext, {}
    ex = {"wall_ext": None if ext is None else round(float(ext), 2)}
    if ext is not None and ext - logw > 5:
        ex["sleep_affected"] = True
    return logw, ex


# ---------------------------------------------------------------- instances
_inst = {}


def get_inst(name, path):
    if name not in _inst:
        _inst[name] = load_instance(path)
    return _inst[name]


def inst_path(dataset, name):
    if dataset in ("mini_30", "dev_200"):
        return os.path.join(TRAIN, name + ".json")
    if dataset == "q0":
        return os.path.join(Q0, name + ".json")
    return os.path.join(CIRC, name + ".json")


# ---------------------------------------------------------------- layouts
def encode_layout(inst, path):
    """Output JSON -> compact [kit, type_index, theta, x, y] rigid transforms (circle: theta=0, centre)."""
    out = json.load(open(path))
    tid = inst.type_by_id()
    pl, worst = [], 0.0
    kits = set()
    for it in out["placements"]:
        t = tid[it["piece_id"]]
        kits.add(int(it["set_id"]))
        if t.is_circle:
            c = it.get("center") or [0, 0]
            pl.append([int(it["set_id"]), t.index, 0.0, round(float(c[0]), 2), round(float(c[1]), 2)])
            continue
        Q = np.asarray(it["vertices"], float)
        u, mp, mq, res, sc = fit_rigid(t.polygon, Q)
        worst = max(worst, res)
        pl.append([int(it["set_id"]), t.index, round(float(np.angle(u)), 6),
                   round(float(mq[0]), 2), round(float(mq[1]), 2)])
    return pl, worst, len(kits)


def geometry(inst):
    out = []
    for p in inst.pieces:
        d = dict(id=p.id, q=p.quantity, area=round(float(p.area), 2))
        if p.is_circle:
            d["r"] = p.radius
        else:
            d["v"] = [round(float(c), 3) for c in p.polygon.ravel()]
        out.append(d)
    return out


# ---------------------------------------------------------------- method registry
METHODS = {}   # key -> dict(label, family, desc, results={inst: {...}}, dataset hints)
SOLUTIONS = {}  # (method, inst) -> path


def add_result(mkey, inst, n, wall, valid, ub, sol=None, commits=None, extra=None):
    m = METHODS[mkey]
    r = dict(n=int(n), wall=None if wall is None else round(float(wall), 2), valid=bool(valid), ub=int(ub))
    if commits:
        r["commits"] = commits
    if extra:
        r.update(extra)
    m["results"][inst] = r
    if sol and os.path.exists(sol):
        SOLUTIONS[(mkey, inst)] = sol


def reg(key, label, family, desc, color_group=None, source=""):
    METHODS[key] = dict(key=key, label=label, family=family, desc=desc, source=source, results={})


# ---------------------------------------------------------------- readers
def read_csv_run(path, ub_of):
    rows = {}
    with open(path, newline="") as fh:
        rd = csv.DictReader(fh)
        cols = set(rd.fieldnames or [])
        if not {"set", "n", "UB_area"} <= cols:
            return None
        for r in rd:
            try:
                n = int(float(r["n"])); ub = int(float(r["UB_area"]))
            except (TypeError, ValueError):
                continue
            if not (r.get("set") or "").startswith("set_"):
                continue
            ok = (r.get("valid", "").strip() == "True" and r.get("oracle_valid", "").strip() != "False"
                  and r.get("status", "ok").strip() in ("ok", ""))
            rows[r["set"]] = dict(n=n, ub=ub, valid=ok, wall=fnum(r.get("runtime_s"), 0.0))
    return rows


def load_baseline_csvs():
    """name -> {set: row} for every csv that has per-set n/UB_area."""
    runs = {}
    for p in sorted(glob.glob(os.path.join(BENCH, "*.csv"))):
        name = os.path.basename(p)[:-4]
        try:
            rows = read_csv_run(p, None)
        except Exception as e:  # being written
            WARNINGS.append(f"skip csv {name}: {e}")
            continue
        if rows:
            runs[name] = rows
    return runs


def sol_for_csv_run(run, s):
    for c in (f"{s}.json", f"{s}__best.json"):
        p = os.path.join(BENCH, run, c)
        if os.path.exists(p):
            return p
    return None


def pick_best(runs, prefix, cover, exclude=()):
    """Best run with the given prefix: 0 invalid on `cover`, covering all of it, highest mean n/UB."""
    cands = []
    for name, rows in runs.items():
        if not name.startswith(prefix) or name in exclude:
            continue
        have = [s for s in cover if s in rows]
        if len(have) < len(cover):
            continue
        if any(not rows[s]["valid"] for s in have):
            continue
        m = float(np.mean([rows[s]["n"] / rows[s]["ub"] for s in have]))
        cands.append((m, name))
    cands.sort(reverse=True)
    return cands[0][1] if cands else None


def read_kas_dir(mkey, d, dataset, summary_rows):
    """summary_rows: iterable of dict(set, rc, wall, rust_validate)."""
    cnt = 0
    for row in summary_rows:
        s = row.get("set")
        rv = row.get("rust_validate") or {}
        if not s or "n" not in rv:
            continue
        jp = os.path.join(d, s + ".json")
        if not os.path.exists(jp):
            continue
        p = inst_path(dataset, s)
        if not os.path.exists(p):
            WARNINGS.append(f"missing instance {p}")
            continue
        I = get_inst(s, p)
        lp = os.path.join(d, s + ".log")
        wall, wex = wall_fields(row.get("wall"), log_wall(lp))
        add_result(mkey, s, rv["n"], wall, rv.get("valid") and row.get("rc") == 0, I.UB_area,
                   sol=jp, commits=parse_log(lp), extra=dict(min_gap=rv.get("min_gap"), **wex))
        cnt += 1
    return cnt


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "web-react", "public", "data"))
    a = ap.parse_args()
    OUT = a.out
    t0 = time.time()
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "layouts"), exist_ok=True)

    # ---- mini_30 set list (the 30 sets of the Phase-B mini benchmark)
    mini = open(os.path.join(BENCH, "kas_m9", "mini30.txt")).read().split()
    dataset_of = {s: "mini_30" for s in mini}

    # ---- KAS runs
    reg("kas_acc2", "KAS ACC-2 (gate 2)", "kas", "Rust kas, cấu hình ACC-2, 1 lần chạy / 30 set.", source="results/bench/kas_gate2/acc2")
    d = os.path.join(BENCH, "kas_gate2", "acc2")
    read_kas_dir("kas_acc2", d, "mini_30", jsonl(os.path.join(d, "summary.jsonl")))
    for tag, label in (("mini_new_s0", "KAS mới · seed 0"), ("mini_new_s1", "KAS mới · seed 1"),
                       ("mini_base_s0", "KAS cơ sở · seed 0"), ("mini_base_s1", "KAS cơ sở · seed 1")):
        key = "kas_" + tag.replace("mini_", "")
        reg(key, label, "kas", "Rust kas (M9) " + ("cấu hình mới" if "new" in tag else "cấu hình cơ sở") + ", 30 set mini.",
            source=f"results/bench/kas_m9/{tag}")
        d = os.path.join(BENCH, "kas_m9", tag)
        read_kas_dir(key, d, "mini_30", jsonl(os.path.join(d, "summary.jsonl")))

    # dev200 (paired new/base, partial)
    dev_sets = set()
    d = os.path.join(BENCH, "dev200", "s0")
    drows = jsonl(os.path.join(d, "summary.jsonl"))
    for cfg, label in (("new", "KAS mới · dev-200"), ("base", "KAS cơ sở · dev-200")):
        key = f"kas_dev200_{cfg}"
        reg(key, label, "kas", f"Rust kas (M9) cấu hình {cfg}, dev-200 seed 0 (đang chạy, đọc phần đã xong).",
            source="results/bench/dev200/s0")
        read_kas_dir(key, os.path.join(d, cfg), "dev_200", [r for r in drows if r.get("cfg") == cfg])
        dev_sets |= set(METHODS[key]["results"])
    for s in dev_sets:
        dataset_of.setdefault(s, "dev_200")   # path kind only; membership computed below

    # q0
    reg("kas_q0", "KAS · q0 (hỗn hợp tròn)", "kas", "Rust kas, 12 instance tổng hợp q0 (polygon + tròn).",
        source="results/bench/kas_m9/q0_default")
    d = os.path.join(BENCH, "kas_m9", "q0_default")
    read_kas_dir("kas_q0", d, "q0", jsonl(os.path.join(d, "summary.jsonl")))
    q0desc = json.load(open(os.path.join(Q0, "descriptions.json")))
    for s in METHODS["kas_q0"]["results"]:
        dataset_of[s] = "q0"

    # circles
    reg("kas_circles", "KAS · circles", "kas", "Rust kas m9_t100 trên benchmark tròn tổng hợp.", source="results/bench/circles/m9_t100")
    reg("circ_shelf", "Shelf (mốc sàn)", "baseline", "Xếp hàng ngang đơn giản, mốc sàn cho benchmark tròn.", source="results/bench/circles/bounds.jsonl")
    reg("circ_hex", "Hex packing (cận)", "baseline", "Cận dưới xếp lục giác cho kit toàn tròn.", source="results/bench/circles/bounds.jsonl")
    cdir = os.path.join(BENCH, "circles")
    bounds = {r["name"]: r for r in jsonl(os.path.join(cdir, "bounds.jsonl"))}
    circ_rows = []
    cp = os.path.join(cdir, "m9_t100.csv")
    if os.path.exists(cp):
        for r in csv.DictReader(open(cp, newline="")):
            circ_rows.append(r)
    circ_info = []
    for r in circ_rows:
        s = r["name"]
        p = inst_path("circles", s)
        if not os.path.exists(p):
            continue
        I = get_inst(s, p)
        dataset_of[s] = "circles"
        ok = r.get("valid") == "True" and r.get("oracle_valid") != "False"
        jp = os.path.join(cdir, "m9_t100", s + ".json")
        lp = os.path.join(cdir, "m9_t100", s + ".log")
        wall, wex = wall_fields(fnum(r.get("wall")), log_wall(lp))
        add_result("kas_circles", s, int(r["n"]), wall, ok, I.UB_area, sol=jp, commits=parse_log(lp), extra=wex)
        b = bounds.get(s, {})
        if b.get("shelf_n") is not None:
            add_result("circ_shelf", s, b["shelf_n"], None, b.get("shelf_valid", True), I.UB_area)
        if b.get("hex_n") is not None:
            add_result("circ_hex", s, b["hex_n"], None, b.get("hex_valid", True), I.UB_area)
        circ_info.append(dict(name=s, circle_share=fnum(r.get("circle_share")), regime=r.get("regime") or None,
                              ub_area=int(r["ub_area"]), ub_offset=fnum(r.get("ub_offset_circles")),
                              hex_n=b.get("hex_n"), shelf_n=b.get("shelf_n"), n=int(r["n"]),
                              pieces_per_kit=b.get("pieces_per_kit"), oracle_n=fnum(r.get("oracle_n"))))

    # ---- baselines on mini_30 (best run per family, selected on mini_30) and sparrow
    runs = load_baseline_csvs()
    reg("shelf", "Shelf (mốc sàn)", "baseline", "Xếp hàng ngang tầm thường.", source="results/bench/trivial_shelf.csv")
    fam = [("shelf", "trivial_shelf", "Shelf (mốc sàn)"), ("A", "nfp_blf", "A · NFP + BLF"),
           ("B", "module_tiling", "B · Module tiling"), ("C", "overlap_min", "C · Overlap minimization"),
           ("H3e", "kas_h3e", "KAS H3e (Python, cũ)")]
    chosen = {}
    for key, pre, label in fam:
        run = pick_best(runs, pre, mini, exclude=("kas_h3a_p3",)) if key != "H3e" else ("kas_h3e" if "kas_h3e" in runs else None)
        if key == "shelf":
            run = "trivial_shelf" if "trivial_shelf" in runs else None
        if not run:
            continue
        mk = "shelf" if key == "shelf" else "base_" + key
        if mk not in METHODS:
            reg(mk, label, "baseline" if key != "H3e" else "kas", f"Run tốt nhất của họ '{pre}' trên mini_30: {run}.", source=f"results/bench/{run}.csv")
        METHODS[mk]["run"] = run
        chosen[mk] = run
        for s, r in runs[run].items():
            if s not in dataset_of:   # only sets that some KAS run covers (mini_30 / dev-200 so far)
                continue
            add_result(mk, s, r["n"], r["wall"], r["valid"], r["ub"], sol=sol_for_csv_run(run, s))
    # sparrow
    for tag, label in (("a120", "sparrow · 120 s"), ("b600", "sparrow · 600 s")):
        sp = os.path.join(BENCH, "sparrow_ref", f"{tag}_summary.jsonl")
        mk = "sparrow_" + tag
        reg(mk, label, "sparrow", f"sparrow (SOTA tham chiếu), tlim {tag[1:]} s, tìm n lớn nhất vừa dải 6000 mm.",
            source=f"results/bench/sparrow_ref/{tag}_summary.jsonl")
        for d_ in jsonl(sp):
            if "set" not in d_ or "best_n" not in d_:
                continue
            b = d_.get("best_res") or {}
            solp = os.path.join(BENCH, "sparrow_ref", tag, f"{d_['set']}_n{d_['best_n']}", "solution_ours.json")
            add_result(mk, d_["set"], d_["best_n"], b.get("wall_s"), bool(b.get("valid")) and b.get("status") == "ok",
                       d_["UB"], sol=solp)

    # optional: compare/ (appears later)
    cmp_dir = os.path.join(BENCH, "compare")
    compare_present = os.path.isdir(cmp_dir)
    if compare_present:
        WARNINGS.append("results/bench/compare/ exists; its format is not defined yet, so it is not included (update build_data_v2.py when it is populated)")

    # ---- instance table
    all_insts = sorted({s for m in METHODS.values() for s in m["results"]})
    inst_tbl = {}
    for s in all_insts:
        ds = dataset_of.get(s, "dev_200")
        p = inst_path(ds, s)
        if not os.path.exists(p):
            continue
        I = get_inst(s, p)
        inst_tbl[s] = dict(dataset=ds, UB=I.UB_area, A_set=round(I.A_set, 2), n_types=len(I.pieces), per_kit=I.pieces_per_set,
                           L=I.L, W=I.W, circles=sum(1 for q in I.pieces if q.is_circle))
        if s in q0desc:
            inst_tbl[s]["desc"] = q0desc[s][0]
            inst_tbl[s]["note"] = q0desc[s][1]

    # ---- blocks (loss anatomy per-set, ACC-2 run)
    blocks = {}
    for r in jsonl(os.path.join(BENCH, "loss_anatomy", "per_set.jsonl")):
        blocks[r["set"]] = dict(xmax=r.get("xmax"), tail=r.get("tail"), rho=r.get("rho"),
                                blocks=[[round(b["minx"], 2), round(b["maxx"], 2), b["k"]] for b in r.get("blocks", [])])

    # ---- layouts
    worst_all = 0.0
    nfiles = 0
    for s in sorted(inst_tbl):
        I = get_inst(s, inst_path(inst_tbl[s]["dataset"], s))
        doc = dict(set=s, L=I.L, W=I.W, A_set=I.A_set, UB=I.UB_area, pieces=geometry(I), runs={})
        for mk, m in METHODS.items():
            sp = SOLUTIONS.get((mk, s))
            r = m["results"].get(s)
            if not sp or not r:
                continue
            try:
                pl, w, nk = encode_layout(I, sp)
            except Exception as e:
                WARNINGS.append(f"layout fail {mk} {s}: {e}")
                continue
            worst_all = max(worst_all, w)
            ent = dict(n=r["n"], wall=r["wall"], wall_ext=r.get("wall_ext"), sleep=bool(r.get("sleep_affected")), valid=r["valid"], kits_in_file=nk, pl=pl)
            if mk == "kas_acc2" and s in blocks:
                ent["blocks"] = blocks[s]
            doc["runs"][mk] = ent
        if doc["runs"]:
            with open(os.path.join(OUT, "layouts", s + ".json"), "w") as fh:
                json.dump(doc, fh, separators=(",", ":"))
            nfiles += 1

    # ---- analysis: loss anatomy + elasticity
    la = {}
    tp = os.path.join(BENCH, "loss_anatomy", "tables.json")
    if os.path.exists(tp):
        la = json.load(open(tp))
    elast = []
    ep = os.path.join(BENCH, "loss_anatomy", "elasticity.txt")
    if os.path.exists(ep):
        for line in open(ep):
            m = re.match(r"\s*([\d.]+)\s+(\d+)\s+([\d.]+)\s+\(([+-][\d.]+) pts\)", line)
            if m:
                elast.append(dict(delta=float(m.group(1)), sum_n=int(m.group(2)), mean_nub=float(m.group(3)), pts=float(m.group(4))))
    ela_head = open(ep).readline().strip() if os.path.exists(ep) else ""
    tab_head = ""
    composition = None
    tt = os.path.join(BENCH, "loss_anatomy", "tables.txt")
    if os.path.exists(tt):
        L = open(tt).read().splitlines()
        tab_head = " | ".join(L[:4])
        txt = "\n".join(L)
        m1 = re.search(r"mean raster P ([\d.]+).*?clear ([\d.]+) ; free ([\d.]+)", txt)
        m2 = re.search(r"tail pts ([\d.]+) ; c/UB ([\d.]+) => rounding ([\d.]+)", txt)
        if m1 and m2:
            composition = dict(P=float(m1.group(1)), clear=float(m1.group(2)), free=float(m1.group(3)),
                               tail_pts=float(m2.group(1)), c_ub=float(m2.group(2)), rounding=float(m2.group(3)))

    # methods -> json (drop empty)
    meth = []
    for k, m in METHODS.items():
        if not m["results"]:
            continue
        meth.append({kk: vv for kk, vv in m.items()})

    datasets = []
    labels = dict(mini_30="mini_30 (30 set train)", dev_200="dev-200 (đang chạy)", circles="circles (tổng hợp)", q0="q0 (tổng hợp, polygon + tròn)")
    for k in ("mini_30", "dev_200", "circles", "q0"):
        if k == "mini_30":
            names = sorted(s for s in mini if s in inst_tbl)
        elif k == "dev_200":
            names = sorted(s for s in dev_sets if s in inst_tbl)
        else:
            names = sorted(s for s, v in inst_tbl.items() if v["dataset"] == k)
        if names:
            datasets.append(dict(key=k, label=labels[k], instances=names))

    summary = dict(
        generated=time.strftime("%Y-%m-%d %H:%M:%S"),
        fabric=dict(L=6000, W=1500), datasets=datasets, instances=inst_tbl, methods=meth,
        headline=dict(kas="kas_new_s0", sparrow="sparrow_a120", baselines=["base_B", "base_C", "base_A", "shelf"]),
        analysis=dict(loss=la, elasticity=elast, elasticity_head=ela_head, tables_head=tab_head, composition=composition,
                      circles=circ_info, blocks_source="results/bench/loss_anatomy/per_set.jsonl (ACC-2)"),
        compare_present=compare_present, warnings=WARNINGS,
        chosen_baselines=chosen,
    )
    with open(os.path.join(OUT, "summary.json"), "w") as fh:
        json.dump(summary, fh, separators=(",", ":"))
    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(OUT) for fn in fns)
    print("methods:", {m["key"]: len(m["results"]) for m in meth})
    print("chosen baselines:", chosen)
    print(f"layout files={nfiles} worst rigid residual={worst_all:.2e} mm ; size={tot/1e6:.2f} MB ; {time.time()-t0:.1f}s")
    for w in WARNINGS[:20]:
        print("WARN", w)


if __name__ == "__main__":
    main()
