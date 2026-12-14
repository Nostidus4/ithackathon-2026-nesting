#!/usr/bin/env python3
"""Build web-react/public/data/** for the React dashboard from results/bench (read-only).

Re-runnable (also while benchmarks are still writing: partial lines/files are skipped):
  PYTHONPATH=src .venv/bin/python experiments/dashboard/build_data_v2.py [--out web-react/public/data]

Output
  summary.json            datasets, instances, methods, per-method per-instance results, analysis
  layouts/<instance>.json piece geometry + placements (rigid transforms) of every run that has a solution file
  thumbs/<instance>.svg   tiny static preview of the headline KAS layout (Compare table hover)
  replay/manifest.json    which sets have REAL solver snapshots (results/bench/snapshots/<set>/index.json + snap_NNNN.json)
  replay/<set>/index.json compact snapshots {t, n, source, pl:[[kit,type,theta,x,y]...], blocks?}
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



# ---------------------------------------------------------------- presentation metadata (plan 11 sec 3.5 #2)
# role: kas | rival | base  -> colour role in the UI (KAS always accent, sparrow always warm, baselines grey)
META = {
    "kas_acc2": ("kas", "KAS ACC-2", "secondary", "Cấu hình ACC-2 (gate 2) của KAS, dùng để phân tích tổn thất (loss anatomy) trên 30 instance mini."),
    "kas_new_s0": ("kas", "KAS mới (seed 0)", "primary", "KAS (Rust), cấu hình mới: ghép khối nhỏ bằng quy hoạch động theo chiều dài vải. Seed 0."),
    "kas_new_s1": ("kas", "KAS mới (seed 1)", "secondary", "Cùng cấu hình với KAS mới, seed 1 (kiểm tra độ ổn định)."),
    "kas_base_s0": ("kas", "KAS cơ sở (seed 0)", "secondary", "KAS cấu hình cơ sở (trước các cải tiến M9), seed 0."),
    "kas_base_s1": ("kas", "KAS cơ sở (seed 1)", "secondary", "KAS cấu hình cơ sở, seed 1."),
    "kas_dev200_new": ("kas", "KAS mới · dev-200", "primary", "KAS cấu hình mới trên tập dev-200 (200 instance, đã chạy xong)."),
    "kas_dev200_base": ("kas", "KAS cơ sở · dev-200", "secondary", "KAS cấu hình cơ sở trên dev-200 (200 instance, đã chạy xong)."),
    "kas_q0": ("kas", "KAS · q0", "primary", "KAS trên 12 instance tổng hợp q0 (polygon lẫn hình tròn)."),
    "kas_circles": ("kas", "KAS · circles", "primary", "KAS trên benchmark hình tròn tổng hợp."),
    "base_H3e": ("kas", "KAS H3e (Python)", "secondary", "Bản KAS Python cũ (H3e), tiền thân của bản Rust."),
    "sparrow_a120": ("rival", "sparrow 120 s", "primary", "sparrow, thuật toán nesting mã nguồn mở tham chiếu: 2 luồng, 120 s, 1 seed, tìm n lớn nhất vừa dải 6000 mm."),
    "sparrow_b600": ("rival", "sparrow 600 s", "secondary", "sparrow với ngân sách 600 s."),
    "base_A": ("base", "NFP + BLF", "primary", "Baseline A: xếp từng mảnh bằng no-fit polygon + bottom-left-fill."),
    "base_B": ("base", "Module tiling", "primary", "Baseline B: lát một khối (module) lặp lại theo chiều dài vải."),
    "base_C": ("base", "Overlap-min", "primary", "Baseline C: tối thiểu hóa chồng lấn bằng tìm kiếm cục bộ."),
    "shelf": ("base", "Shelf (mốc sàn)", "floor", "Xếp hàng ngang tầm thường, dùng làm mốc sàn."),
    "circ_shelf": ("base", "Shelf (mốc sàn)", "floor", "Xếp hàng ngang cho kit tròn, mốc sàn."),
    "circ_hex": ("base", "Hex packing", "primary", "Cận xếp lục giác cho kit toàn hình tròn (chỉ có ở một số instance)."),
}
KAS_HERO_PREF = ["kas_new_s0", "kas_dev200_new", "kas_q0", "kas_circles", "kas_acc2", "kas_base_s0"]
HERO_SET = "set_000278"


def enrich_methods(meth):
    for m in meth:
        role, short, emph, desc = META.get(m["key"], ("base", m["label"], "primary", m["desc"]))
        m.update(role=role, short_label=short, emphasis=emph, description=desc,
                 group={"kas": "KAS", "rival": "Đối thủ", "base": "Baseline"}[role])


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



# ---------------------------------------------------------------- fair compare (results/bench/compare/runs.jsonl)
def build_fair_compare(mini):
    """Paired kas-vs-sparrow(8 workers) at equal wall budget T, from compare/runs.jsonl (tolerates partial lines).
    Returns None when the file is absent / has no paired set yet."""
    path = os.path.join(BENCH, "compare", "runs.jsonl")
    rows = jsonl(path)
    if not rows:
        return None
    runs = {}
    for r in rows:
        if {"solver", "T", "set", "n", "UB"} <= set(r):
            runs[(r["solver"], int(r["T"]), r["set"])] = r
    out = []
    for T in sorted({k[1] for k in runs}):
        ss = [x for x in mini if ("kas", T, x) in runs and ("sparrow", T, x) in runs]
        if not ss:
            continue
        ub = np.array([runs[("kas", T, x)]["UB"] for x in ss], float)
        nk = np.array([runs[("kas", T, x)]["n"] for x in ss], float)
        ns = np.array([runs[("sparrow", T, x)]["n"] for x in ss], float)
        dn = nk - ns
        wk = [runs[("kas", T, x)].get("wall") for x in ss if runs[("kas", T, x)].get("wall") is not None]
        ws = [runs[("sparrow", T, x)].get("wall") for x in ss if runs[("sparrow", T, x)].get("wall") is not None]
        out.append(dict(T=T, paired=len(ss), of=len(mini), complete=len(ss) >= len(mini),
                        kas_nub=round(float((nk / ub).mean()), 4), sparrow_nub=round(float((ns / ub).mean()), 4),
                        wins=int((dn > 0).sum()), ties=int((dn == 0).sum()), losses=int((dn < 0).sum()),
                        mean_dn=round(float(dn.mean()), 3), wall_max_kas=max(wk) if wk else None, wall_max_sparrow=max(ws) if ws else None,
                        sparrow_no_feasible=sum(1 for x in ss if runs[("sparrow", T, x)].get("status") in ("no_feasible", "unsupported", "crash"))))
    if not out:
        return None
    return dict(source="results/bench/compare/runs.jsonl", protocol="kas và sparrow (8 luồng) cùng tổng ngân sách wall T, chạy lần lượt trên cùng máy",
                n_rows=len(rows), postcheck=os.path.exists(os.path.join(BENCH, "compare", "postcheck.jsonl")), by_T=out)


# ---------------------------------------------------------------- thumbnails
def thumb_svg(inst, pl, L, W, scale=6.0):
    """Tiny static SVG of a layout; kits get 3 alternating shades. Circles -> round-capped zero-length strokes."""
    shades = ["#3b6fd9", "#5f8fe8", "#2a55b0"]
    from shapely.geometry import Polygon
    paths = {i: [] for i in range(3)}
    cpaths = {}
    simp = {}   # type index -> centred, simplified polygon (tolerance 1.2 thumb px)
    for kit, ti, th, x, y in pl:
        t = inst.pieces[ti]
        sh = int(kit) % 3
        if t.is_circle:
            cpaths.setdefault((sh, float(t.radius)), []).append(f"M{x/scale:.0f} {(W-y)/scale:.0f}h0")
            continue
        if ti not in simp:
            v0 = np.asarray(t.polygon, float)
            m0 = v0.mean(axis=0)
            sp = Polygon(v0 - m0).simplify(1.2 * scale)
            simp[ti] = np.asarray(sp.exterior.coords)[:-1] if not sp.is_empty else v0 - m0
        v = simp[ti]
        c, s_ = np.cos(th), np.sin(th)
        X = x + c * v[:, 0] - s_ * v[:, 1]
        Y = y + s_ * v[:, 0] + c * v[:, 1]
        pts = [f"{a/scale:.0f} {(W-b)/scale:.0f}" for a, b in zip(X, Y)]
        paths[sh].append("M" + "L".join(pts) + "Z")
    body = "".join(f'<path fill="{shades[i]}" d="{"".join(paths[i])}"/>' for i in range(3) if paths[i])
    for (sh, r), segs in cpaths.items():
        body += f'<path stroke="{shades[sh]}" stroke-linecap="round" stroke-width="{2*r/scale:.1f}" d="{"".join(segs)}"/>'
    w, h = L / scale, W / scale
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w:.0f} {h:.0f}" width="{w:.0f}" height="{h:.0f}">'
            f'<rect x="0.5" y="0.5" width="{w-1:.0f}" height="{h-1:.0f}" fill="none" stroke="#8b93a5" stroke-width="1"/>{body}</svg>')


# ---------------------------------------------------------------- replay (real solver snapshots)
def export_replay(snap_root, out_dir, tbl_paths):
    """results/bench/snapshots/<set>/{index.json,snap_NNNN.json} -> out_dir/<set>/index.json (compact) + manifest.json."""
    os.makedirs(out_dir, exist_ok=True)
    manifest = {}
    if not os.path.isdir(snap_root):
        json.dump(dict(sets={}, source="results/bench/snapshots (chưa có)"), open(os.path.join(out_dir, "manifest.json"), "w"))
        return manifest
    for d in sorted(glob.glob(os.path.join(snap_root, "*"))):
        name = os.path.basename(d)
        ip = os.path.join(d, "index.json")
        if not os.path.isfile(ip):
            continue
        try:
            idx = json.load(open(ip))
        except ValueError:
            WARNINGS.append(f"replay {name}: index.json đang được ghi, bỏ qua")
            continue
        ipath = tbl_paths(name)
        if not ipath:
            WARNINGS.append(f"replay {name}: không tìm thấy instance")
            continue
        I = get_inst(name, ipath)
        snaps = []
        for sn in idx.get("snapshots", []):
            fp = os.path.join(d, sn.get("file") or f"snap_{int(sn['seq']):04d}.json")
            if not os.path.exists(fp):
                continue
            try:
                pl, _, nk = encode_layout(I, fp)
            except Exception as e:   # partial file / json being written
                WARNINGS.append(f"replay {name} seq {sn.get('seq')}: {e}")
                continue
            e = dict(seq=sn["seq"], t=round(float(sn["t"]), 3), n=int(sn["n"]), source=sn.get("source", ""), pl=pl)
            if sn.get("blocks"):
                e["blocks"] = [[round(b["x0"], 2), round(b["x1"], 2), b["k"], bool(b.get("rot180"))] for b in sn["blocks"]]
            snaps.append(e)
        if not snaps:
            continue
        doc = dict(set=name, instance=idx.get("instance", name), time_budget=idx.get("time_budget"),
                   L=I.L, W=I.W, A_set=I.A_set, UB=I.UB_area, pieces=geometry(I), snapshots=snaps)
        os.makedirs(os.path.join(out_dir, name), exist_ok=True)
        with open(os.path.join(out_dir, name, "index.json"), "w") as fh:
            json.dump(doc, fh, separators=(",", ":"))
        manifest[name] = dict(n_snapshots=len(snaps), t_max=max(x["t"] for x in snaps), n_max=max(x["n"] for x in snaps),
                              time_budget=idx.get("time_budget"), source=f"results/bench/snapshots/{name}")
    json.dump(dict(sets=manifest, source="results/bench/snapshots"), open(os.path.join(out_dir, "manifest.json"), "w"))
    return manifest


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "web-react", "public", "data"))
    ap.add_argument("--snapshots-root", default=os.path.join(BENCH, "snapshots"),
                    help="dir holding <set>/index.json + snap_NNNN.json written by `kas --snapshots DIR`")
    ap.add_argument("--replay-out", default=None, help="default: <out>/replay")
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
        reg(key, label, "kas", f"Rust kas (M9) cấu hình {cfg}, dev-200 seed 0 (đã chạy xong).",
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
    fair = build_fair_compare(mini)
    compare_present = fair is not None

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
                           L=I.L, W=I.W, circles=sum(1 for q in I.pieces if q.is_circle), n_pieces=I.pieces_per_set,
                           max_pieces=I.pieces_per_set * max([m["results"][s]["n"] for m in METHODS.values() if s in m["results"]] or [0]))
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
        thumb_key = next((k for k in KAS_HERO_PREF if k in doc["runs"]), next(iter(doc["runs"]), None))
        if thumb_key:
            os.makedirs(os.path.join(OUT, "thumbs"), exist_ok=True)
            with open(os.path.join(OUT, "thumbs", s + ".svg"), "w") as fh:
                fh.write(thumb_svg(I, doc["runs"][thumb_key]["pl"], I.L, I.W))
            inst_tbl[s]["thumb"] = f"thumbs/{s}.svg"
            inst_tbl[s]["thumb_run"] = thumb_key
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
    labels = dict(mini_30="mini_30 (30 set train)", dev_200="dev-200 (200 instance)", circles="circles (tổng hợp)", q0="q0 (tổng hợp, polygon + tròn)")
    for k in ("mini_30", "dev_200", "circles", "q0"):
        if k == "mini_30":
            names = sorted(s for s in mini if s in inst_tbl)
        elif k == "dev_200":
            names = sorted(s for s in dev_sets if s in inst_tbl)
        else:
            names = sorted(s for s, v in inst_tbl.items() if v["dataset"] == k)
        if names:
            datasets.append(dict(key=k, label=labels[k], instances=names))

    enrich_methods(meth)
    M = {m["key"]: m for m in meth}
    mini_ok = [x for x in mini if x in inst_tbl]

    def mean_nub(key, sets):
        rs = [M[key]["results"][x] for x in sets if x in M[key]["results"]]
        return float(np.mean([r["n"] / r["ub"] for r in rs])) if rs else None

    kk, rk = "kas_new_s0", "sparrow_a120"
    common = [x for x in mini_ok if x in M[kk]["results"] and x in M[rk]["results"]]
    dn = [M[kk]["results"][x]["n"] - M[rk]["results"][x]["n"] for x in common]
    base_cands = [(mean_nub(k, mini_ok), k) for k in ("base_A", "base_B", "base_C") if k in M]
    best_base = max(base_cands)[1] if base_cands else None
    kas_runs = [m for m in meth if m["family"] == "kas" and m["key"] != "base_H3e"]
    invalid_total = sum(1 for m in kas_runs for r in m["results"].values() if not r["valid"])
    runs_total = sum(len(m["results"]) for m in kas_runs)
    walls_mini = [r["wall"] for k in ("kas_new_s0", "kas_new_s1", "kas_base_s0", "kas_base_s1", "kas_acc2") if k in M
                  for x, r in M[k]["results"].items() if x in mini_ok and r["wall"] is not None]
    n_sleep = sum(1 for m in meth for r in m["results"].values() if r.get("sleep_affected"))
    hero = HERO_SET if HERO_SET in inst_tbl else (mini_ok[0] if mini_ok else None)
    hero_runs = {}
    if hero:
        for k in ("kas_new_s0", "sparrow_a120", "base_B"):
            r = M.get(k, {}).get("results", {}).get(hero)
            if r:
                hero_runs[k] = dict(n=r["n"], nub=round(r["n"] / r["ub"], 4), wall=r["wall"])
    story = dict(
        headline=dict(kas_key=kk, rival_key=rk, base_key=best_base, kas_nub=mean_nub(kk, mini_ok), rival_nub=mean_nub(rk, mini_ok),
                      base_nub=mean_nub(best_base, mini_ok) if best_base else None, kas_seed1_nub=mean_nub("kas_new_s1", mini_ok),
                      shelf_nub=mean_nub("shelf", mini_ok), n_instances=len(common), set="mini_30"),
        vs_rival=dict(wins=sum(1 for d in dn if d > 0), ties=sum(1 for d in dn if d == 0), losses=sum(1 for d in dn if d < 0),
                      mean_dn=round(float(np.mean(dn)), 3) if dn else None, n=len(dn)),
        invalid_total=invalid_total, runs_total=runs_total,
        wall_max_mini=max(walls_mini) if walls_mini else None, sleep_affected_runs=n_sleep,
        n_instances_total=len(inst_tbl), hero_instance=hero, hero_runs=hero_runs,
        hero_ub=inst_tbl[hero]["UB"] if hero else None,
        fairness_note="sparrow chạy 2 luồng, 120 s, 1 seed; KAS chạy 8 luồng với --time 100. Hai bên chưa cùng ngân sách tính toán, nên 0.803 là cận dưới của sparrow.",
        fair_compare_available=fair is not None,
        sources=dict(headline="summary.methods[kas_new_s0|sparrow_a120].results (mean n/UB over mini_30)",
                     vs_rival="summary.methods[kas_new_s0].results vs summary.methods[sparrow_a120].results, n per instance",
                     invalid="summary.methods[family=kas].results[*].valid (validator Rust của kas)",
                     files=dict(kas_new_s0="results/bench/kas_m9/mini_new_s0", sparrow_a120="results/bench/sparrow_ref/a120_summary.jsonl",
                                loss="results/bench/loss_anatomy/tables.json", fair="results/bench/compare/runs.jsonl")))

    replay_out = a.replay_out or os.path.join(OUT, "replay")

    def _ipath(name):
        for ds in ("mini_30", "q0", "circles"):
            p_ = inst_path(ds, name)
            if os.path.exists(p_):
                return p_
        return None
    replay = export_replay(a.snapshots_root, replay_out, _ipath)

    summary = dict(
        generated=time.strftime("%Y-%m-%d %H:%M:%S"),
        fabric=dict(L=6000, W=1500), datasets=datasets, instances=inst_tbl, methods=meth,
        headline=dict(kas="kas_new_s0", sparrow="sparrow_a120", baselines=["base_B", "base_C", "base_A", "shelf"]),
        analysis=dict(loss=la, elasticity=elast, elasticity_head=ela_head, tables_head=tab_head, composition=composition,
                      circles=circ_info, blocks_source="results/bench/loss_anatomy/per_set.jsonl (ACC-2)"),
        compare_present=compare_present, fair_compare=fair, story=story, replay=replay, warnings=WARNINGS,
        chosen_baselines=chosen,
    )
    with open(os.path.join(OUT, "summary.json"), "w") as fh:
        json.dump(summary, fh, separators=(",", ":"))
    tot = sum(os.path.getsize(os.path.join(dp, fn)) for dp, _, fns in os.walk(OUT) for fn in fns)
    print("methods:", {m["key"]: len(m["results"]) for m in meth})
    print("chosen baselines:", chosen)
    print("story:", json.dumps(story["headline"]), story["vs_rival"], story["invalid_total"], "/", story["runs_total"])
    print("fair compare:", None if not fair else [(x["T"], x["paired"]) for x in fair["by_T"]], "| replay sets:", list(replay))
    print(f"layout files={nfiles} worst rigid residual={worst_all:.2e} mm ; size={tot/1e6:.2f} MB ; {time.time()-t0:.1f}s")
    for w in WARNINGS[:20]:
        print("WARN", w)


if __name__ == "__main__":
    main()
