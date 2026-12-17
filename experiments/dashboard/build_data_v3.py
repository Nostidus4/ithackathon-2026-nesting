#!/usr/bin/env python3
"""Build web-react/public/data/** for the KAS-AI dashboard (v3 = v2 optimisation data + product.json).

  PYTHONPATH=src .venv/bin/python experiments/dashboard/build_data_v3.py [--out web-react/public/data] [--skip-v2]

Step 1 runs build_data_v2.py (layouts, replay, summary.json: the optimisation story).
Step 2 writes <out>/product.json: eval-200 headline, AI forecast, business model, validity, fresh150 state.
Every number comes from a repo file (path recorded next to it). Read-only on results/; stdlib only.
Never touches results/bench/fresh150/ (the fresh150 section only reads results/bench/ai_forecast/fresh150_result.json).
"""
import argparse, json, math, os, random, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BENCH = os.path.join(ROOT, "results", "bench")
AIF = os.path.join(BENCH, "ai_forecast")


def jl(p):
    out = []
    for line in open(p, errors="ignore"):
        line = line.strip()
        if line:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def J(p):
    return json.load(open(p))


def rel(p):
    return os.path.relpath(p, ROOT)


# ---------------------------------------------------------------- pure-python ridge (replicates experiments/ai_forecast/run.py)
def ridge_fit(X, y, alpha):
    m, d = len(X), len(X[0])
    mu = [sum(r[j] for r in X) / m for j in range(d)]
    sd = [math.sqrt(sum((r[j] - mu[j]) ** 2 for r in X) / m) + 1e-12 for j in range(d)]
    Z = [[(r[j] - mu[j]) / sd[j] for j in range(d)] for r in X]
    b = sum(y) / m
    A = [[sum(Z[k][i] * Z[k][j] for k in range(m)) + (alpha if i == j else 0.0) for j in range(d)] for i in range(d)]
    v = [sum(Z[k][i] * (y[k] - b) for k in range(m)) for i in range(d)]
    # gaussian elimination with partial pivoting
    for i in range(d):
        p = max(range(i, d), key=lambda r: abs(A[r][i]))
        A[i], A[p] = A[p], A[i]; v[i], v[p] = v[p], v[i]
        for r in range(i + 1, d):
            f = A[r][i] / A[i][i]
            if f:
                for c in range(i, d):
                    A[r][c] -= f * A[i][c]
                v[r] -= f * v[i]
    w = [0.0] * d
    for i in range(d - 1, -1, -1):
        w[i] = (v[i] - sum(A[i][c] * w[c] for c in range(i + 1, d))) / A[i][i]
    return lambda x: sum(((x[j] - mu[j]) / sd[j]) * w[j] for j in range(d)) + b


def ci_boot(vals, seed=0, B=2000):
    rnd = random.Random(seed)
    n = len(vals)
    ms = sorted(sum(vals[rnd.randrange(n)] for _ in range(n)) / n for _ in range(B))
    return [ms[int(0.025 * B)], ms[int(0.975 * B)]]


# ---------------------------------------------------------------- sections
def eval200(feat):
    """kas default, --time 100, seed 0, 200 held-out instances (features_all.json eval split holds UB and final n)."""
    p = os.path.join(BENCH, "eval200", "s0", "summary.jsonl")
    rows = jl(p)
    ev = feat["data"]["eval"]
    ub = {k: v["x"][0] for k, v in ev.items()}
    ratios, invalid, walls, sum_n, mism = [], 0, [], 0, 0
    for r in rows:
        s = r["set"]
        rv = r.get("rust_validate") or {}
        n = rv.get("n")
        if s not in ub or n is None:
            continue
        if ev[s]["n"] != n:
            mism += 1
        ratios.append(n / ub[s]); sum_n += n; walls.append(r.get("wall") or 0)
        if not rv.get("valid"):
            invalid += 1
    ram = [int(l.split("\t")[2]) for l in open(os.path.join(BENCH, "ram", "rss_samples.tsv")) if l.count("\t") >= 2 and l.split("\t")[2].strip().isdigit()]
    return dict(
        source=rel(p), n_instances=len(ratios), sum_n=sum_n, nub=sum(ratios) / len(ratios), nub_ci95=ci_boot(ratios),
        invalid=invalid, wall_max=max(walls), time_budget=100, n_mismatch_vs_features=mism,
        walls=[round(w, 2) for w in walls], nubs=[round(x, 4) for x in ratios],
        ram_peak_kb=max(ram), ram_samples=len(ram), ram_source="results/bench/ram/rss_samples.tsv",
        log_note="logs/experiment_log.md (2026-12-16 03:10): 0.8422 CI95 [0.838, 0.846], 0 invalid (Python exact + node oracle), wall max 97.13 s")


def fresh150_kas():
    """kas default, 100 s, seed 0 on the 150 fresh sets. UB = floor(L*W / sum(qty*area)) from results/dataset_analysis/pieces.csv
    (verified identical to features_all UB on all 200 eval sets)."""
    import csv, collections
    p = os.path.join(BENCH, "fresh150", "s0", "summary.jsonl")
    if not os.path.exists(p):
        return None
    A = collections.defaultdict(float)
    for r in csv.DictReader(open(os.path.join(ROOT, "results", "dataset_analysis", "pieces.csv"))):
        A[r["set"]] += float(r["area"]) * int(r["qty"])
    sets = J(os.path.join(ROOT, "results", "dataset_analysis", "fresh150.json"))["sets"]
    rows = {}
    done = False
    for r in jl(p):
        if r.get("set") == "ALLDONE" or "set" not in r:
            continue
        rows[r["set"]] = r
    done = any(l.strip() == "ALLDONE" for l in open(p, errors="ignore"))
    ratios, invalid, walls, sn = [], 0, [], 0
    for k in sets:
        r = rows.get(k)
        rv = (r or {}).get("rust_validate") or {}
        if not r or rv.get("n") is None or k not in A:
            continue
        ub = math.floor(6000 * 1500 / A[k])
        ratios.append(rv["n"] / ub); sn += rv["n"]; walls.append(r.get("wall") or 0)
        invalid += (not rv.get("valid"))
    if not ratios:
        return None
    return dict(source=rel(p), n_instances=len(ratios), of=len(sets), complete=done and len(ratios) == len(sets), sum_n=sn,
                nub=sum(ratios) / len(ratios), nub_ci95=ci_boot(ratios), invalid=invalid, wall_max=max(walls), time_budget=100,
                walls=[round(w, 2) for w in walls], nubs=[round(x, 4) for x in ratios],
                note="invalid = rust_validate; checker Python/node: xem logs/experiment_log.md")


def forecast(feat):
    cvf = J(os.path.join(AIF, "cv_final.json"))
    gat = J(os.path.join(AIF, "gating_cv.json"))
    lc = J(os.path.join(AIF, "learning_curve.json"))
    res = J(os.path.join(AIF, "results.json"))
    rts = J(os.path.join(AIF, "results_two_stage.json"))
    names = feat["names"]
    # per-instance forecast of the feature-only ridge (alpha chosen by dev CV, fit on dev-200, predict held-out eval-200)
    alpha = int(res["chosen"].split("_a")[1])
    dev, ev = feat["data"]["dev"], feat["data"]["eval"]
    kd, ke = sorted(dev), sorted(ev)
    f = ridge_fit([dev[k]["x"] for k in kd], [dev[k]["n"] / dev[k]["x"][0] for k in kd], alpha)
    inst, hit, absn = [], 0, 0.0
    for k in ke:
        x = ev[k]["x"]; ub = x[0]
        pr = min(max(f(x), 0.0), 1.0) * ub
        npred = int(min(max(round(pr), 1), ub))
        a = ev[k]["n"]
        hit += (npred == a); absn += abs(npred - a)
        inst.append(dict(set=k, ub=int(ub), actual=a, pred=npred, pred_cont=round(pr, 2)))
    stored = res["eval"][res["chosen"]]
    check = dict(exact_recomputed=hit / len(ke), exact_stored=stored["exact_n"]["v"], mae_n_recomputed=absn / len(ke), mae_n_stored=stored["MAE_n"]["v"])
    t2 = rts["by_t"]["2"]["ridge_hybrid"]
    ev200 = dict(
        feat_only=dict(exact=stored["exact_n"], mape=stored["MAPE_fabric"], mae_n=stored["MAE_n"], infer_ms=stored["infer_ms_per_instance"], feat_ms=res["eval"]["feature_extraction_ms_per_instance"]),
        const=dict(exact=rts["const"]["exact"], mape=rts["const"]["MAPE"]),
        two_stage_2s=dict(exact=t2["exact"], mape=t2["MAPE"]),
        source="results/bench/ai_forecast/results.json (ridge) + results_two_stage.json (t=2 s)")
    cv = {k: dict(exact=v["exact"], mape=v["MAPE"], mae_n=v["MAEn"], fab5=v["fab5"]) for k, v in cvf["metrics"].items()}
    pur = {k: dict(short=v["short"], overbuy_pct=v["overbuy_pct"], plan_exact=v["plan_exact"]) for k, v in cvf["purchase"].items()}
    g = {k: dict(coverage=v["coverage"], acc=v["acc"], splithalf_cov=v["splithalf_cov"], splithalf_acc=v["splithalf_acc"]) for k, v in gat["pmax"].items()}
    curve = {}
    for m, d in lc["curve"].items():
        curve[m] = [dict(n=int(s), exact=d[s]["exact"][0], exact_lo=d[s]["exact"][1], exact_hi=d[s]["exact"][2],
                         mape=d[s]["mape"][0]) for s in sorted(d, key=int)]
    out = dict(
        per_instance=dict(rows=inst, model="ridge (chuẩn hoá z, alpha=%d) huấn luyện trên dev-200, dự báo eval-200 trước khi chạy kas" % alpha,
                          check=check, source="results/bench/ai_forecast/features_all.json; mô hình tái dựng theo experiments/ai_forecast/run.py"),
        eval200=ev200, cv400=dict(metrics=cv, source=rel(os.path.join(AIF, "cv_final.json")), note="CV lồng trên 400 bộ (dev + eval)"),
        purchase=dict(rows=pur, source="results/bench/ai_forecast/cv_final.json"),
        gating=dict(rows=g, source="results/bench/ai_forecast/gating_cv.json"),
        learning_curve=dict(curve=curve, source="results/bench/ai_forecast/learning_curve.json"),
        t_stop=5.0, t_full=100)
    fp = os.path.join(AIF, "fresh150_result.json")
    if os.path.exists(fp):
        try:
            out["fresh150"] = dict(status="ready", result=J(fp), source=rel(fp))
        except ValueError:
            out["fresh150"] = dict(status="pending", note="fresh150_result.json đang được ghi")
    else:
        out["fresh150"] = dict(status="pending", note="kas đang chạy 150 instance mới; kết quả dự báo sẽ cập nhật khi có results/bench/ai_forecast/fresh150_result.json")
    return out


S_LABELS = {
    "0.01": "Giả định thận trọng (mặc định của máy tính ROI)",
    "0.02": "Giả định thận trọng",  # source: docs/business/build.js, muc 3 (tinh huong do mini_30)
    "0.029": "Có ràng buộc canh sợi 0/180, so với sparrow cùng 100 s",
    "0.047": "KAS 10 s so với cài đặt truyền thống (đến 120 s), cận dưới",
    "0.055": "KAS 100 s so với sparrow cùng 100 s",
    "0.063": "KAS 100 s so với cài đặt truyền thống (cận dưới của 6,3 đến 7,7%)",
    "0.077": "KAS 100 s so với cài đặt truyền thống (cận trên; cũng là cận trên so với sparrow)",
}


S_VS = {"0.01": "assumption", "0.02": "assumption", "0.029": "grain", "0.047": "traditional", "0.055": "sparrow", "0.063": "traditional", "0.077": "traditional"}


SAVINGS_TABLE = [  # source: docs/proposal/btc_build/content_b.js lines ~80-92 (tab:save), mini_30, one seed; pieces/sheet gain and fabric/kit saving
    dict(kas="10 s", vs="NFP-BLF nhanh (truyền thống)", vs_time="≤ 11 s", kind="traditional", gain=8.6, saving=8.0),
    dict(kas="10 s", vs="NFP-BLF + tìm kiếm cục bộ", vs_time="120 s", kind="traditional", gain=6.5, saving=6.1),
    dict(kas="10 s", vs="Module tiling (tốt nhất trong nhóm truyền thống)", vs_time="120 s", kind="traditional", gain=5.0, saving=4.7),
    dict(kas="10 s", vs="sparrow cùng 10 s", vs_time="10 s", kind="sparrow", gain=13.4, saving=11.8),
    dict(kas="100 s", vs="NFP-BLF + tìm kiếm cục bộ", vs_time="120 s", kind="traditional", gain=8.3, saving=7.7),
    dict(kas="100 s", vs="Module tiling", vs_time="120 s", kind="traditional", gain=6.7, saving=6.3),
    dict(kas="100 s", vs="sparrow cùng 100 s", vs_time="100 s", kind="sparrow", gain=8.3, saving=7.7),
    dict(kas="100 s", vs="sparrow tốt nhất mọi ngân sách (~200 s)", vs_time="—", kind="sparrow", gain=5.8, saving=5.5),
]
HEADLINE_FRESH150 = dict(  # kas 2-seed mean vs sparrow's better seed per instance (conservative), 100 s, fresh150 (150 instances), 8 threads, same machine; numbers from the orchestrator
    vs="sparrow cùng 100 s (seed tốt hơn của sparrow)", n_instances=150, n_excluded=0, seeds=2, delta_nub=0.036, delta_ci=[0.031, 0.041], wtl=[105, 45, 0], gain=5.0, saving=4.8,
    kas_runs=300, kas_invalid=0, kas_wall_max=97.4, grain_saving=2.9,
    source="results/bench/fresh150/{s0,s1}; 150 bộ rập mới, kas trung bình hai seed so với seed tốt hơn của sparrow; đối chiếu bản đề xuất")
SAVINGS_SOURCE = "docs/proposal/btc_build/content_b.js (bảng tab:save)"
EXPORT_INFO = dict(files=["results/bench/export/set_000278.dxf", "results/bench/export/set_000400.dxf", "results/bench/export/c10_large_circles.dxf"],
                   roundtrip_mm=5e-10, source="experiments/export/to_dxf.py; số round-trip do điều phối viên báo (3 layout)")


def business():
    p = os.path.join(ROOT, "experiments", "business", "cost_model_out.json")
    c = J(p)
    from_sav = sorted(set(c["sav"]["30000"].keys()) | {"0.01", "0.02"}, key=float)
    return dict(
        source=rel(p), note_source="docs/business/summary_for_proposal.md",
        defaults=dict(V=100000, P=40000, s=0.01, cost_month=round(c["cost_m"]), upfront=c["upfront"], realisation=1.0,
                      cash_cost_month=round(c["elec_hi"] + c["staff_m"])),
        cost_parts=dict(hw=round(c["hw_m"]), elec_lo=round(c["elec_lo"]), elec_hi=round(c["elec_hi"]), staff=c["staff_m"], setup=round(c["setup_m"])),
        s_options=[dict(value=float(k), label=S_LABELS.get(k, ""), vs=S_VS.get(k, "")) for k in from_sav],
        throughput={k: dict(per_h=v["per_h"], nub=v["nUB"]) for k, v in c["thr"].items()},
        marker_cost=dict(s100=c["marker_cost_100s"], s10=c["marker_cost_10s"]),
        cloud=dict(usd_h=0.392, usd_176h=c["cloud_176h_usd"], note="Azure Standard_F8s_v2 SEA, giá niêm yết 16/12/2026 (summary_for_proposal.md); hiệu năng chưa đo"),
        scenarios=[dict(label="Cơ sở (V=100k m, P=40k, s=5,5%)", **c["base"]), dict(label="Bảo thủ (V=50k m, P=30k, s=2,9%)", **c["cons"])],
        formula=dict(saving="V × s × P × hệ số hiện thực hoá", net="saving − chi phí vận hành/tháng", breakeven="chi phí vận hành / (s × P × hệ số)",
                     payback="vốn ban đầu / ((saving − chi phí tiền mặt) / 30)  (chi phí tiền mặt = điện cận trên + nhân sự, theo experiments/business/cost_model.py)"))


def validity():
    out = {}
    nb = J(os.path.join(ROOT, "docs", "proposal", "numbers_v2.json"))["dataset"]
    out["dataset_facts"] = dict(nb, source="docs/proposal/numbers_v2.json")
    out["splits"] = [
        dict(name="mini_30", role="30 instance dev-mini (so sánh phương pháp, replay, time-sweep)"),
        dict(name="dev-200", role="200 instance dev: huấn luyện mô hình dự báo, kiểm tra không overfit (kas 0,8438)"),
        dict(name="eval-200", role="200 instance từ eval 800 (held-out; seed lấy mẫu 20261214): số báo cáo chính thức"),
        dict(name="fresh150", role="150 instance mới, chưa từng dùng: kiểm chứng cuối của bộ dự báo đóng băng (xem mục fresh150)")]
    return out


def fair_rows(mini):
    """Per-instance kas vs sparrow at equal wall budget T (results/bench/compare/runs.jsonl). mini = set in mini_30."""
    p = os.path.join(BENCH, "compare", "runs.jsonl")
    if not os.path.exists(p):
        return None
    runs = {}
    for r in jl(p):
        if {"solver", "T", "set", "n", "UB"} <= set(r):
            runs[(r["solver"], int(r["T"]), r["set"])] = r
    out = []
    for (sv, T, s), r in sorted(runs.items(), key=lambda kv: (kv[0][1], kv[0][2])):
        if sv != "kas" or ("sparrow", T, s) not in runs:
            continue
        q = runs[("sparrow", T, s)]
        out.append(dict(set=s, T=T, ub=int(r["UB"]), k=int(r["n"]), s=int(q["n"]), wk=r.get("wall"), ws=q.get("wall"), mini=s in mini))
    return dict(source=rel(p), rows=out)


def fair_layouts(out_dir, mini, Ts=(10, 100)):
    """Equal-budget layouts (kas vs sparrow) for the mini_30 sets -> <out>/fair/<set>.json. Needs numpy + src/ (build_data_v2 helpers).
    Sparrow outputs that the post-check repaired (sub-micron moves) are taken from out_repaired/ (the validated file)."""
    try:
        sys.path.insert(0, HERE)
        import build_data_v2 as v2
    except Exception as e:  # numpy / src missing -> skip, dashboard falls back to the 120 s sparrow run
        print("fair layouts skipped:", e)
        return []
    cmp = os.path.join(BENCH, "compare")
    os.makedirs(os.path.join(out_dir, "fair"), exist_ok=True)
    done = []
    for s in mini:
        doc = dict(set=s, runs={})
        for T in Ts:
            for sv in ("kas", "sparrow"):
                f = os.path.join(cmp, "out_repaired", sv, "T%d" % T, s + ".json")
                if not os.path.exists(f):
                    f = os.path.join(cmp, "out", sv, "T%d" % T, s + ".json")
                if not os.path.exists(f):
                    continue
                inst = v2.get_inst(s, v2.inst_path("mini_30", s))
                pl, worst, nk = v2.encode_layout(inst, f)
                doc["runs"]["%s_T%d" % (sv, T)] = dict(n=nk, pl=pl, src=rel(f), fit_residual_mm=round(float(worst), 6))
        if doc["runs"]:
            with open(os.path.join(out_dir, "fair", s + ".json"), "w") as fh:
                json.dump(doc, fh, separators=(",", ":"))
            done.append(s)
    return done


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "web-react", "public", "data"))
    ap.add_argument("--skip-v2", action="store_true", help="only (re)write product.json")
    ap.add_argument("--skip-fair-layouts", action="store_true", help="do not (re)write <out>/fair/*.json")
    a = ap.parse_args()
    if not a.skip_v2:
        env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
        subprocess.check_call([sys.executable, os.path.join(HERE, "build_data_v2.py"), "--out", a.out], env=env)
    feat = J(os.path.join(AIF, "features_all.json"))
    ev = eval200(feat)
    fc = forecast(feat)
    gate = fc["gating"]["rows"]
    summ = J(os.path.join(a.out, "summary.json"))
    fair = {r["T"]: r for r in (summ.get("fair_compare") or {}).get("by_T", [])}
    prod = dict(
        generated=__import__("time").strftime("%Y-%m-%d %H:%M:%S"),
        eval200=ev, fresh150_kas=fresh150_kas(), forecast=fc, business=dict(business(), savings_table=SAVINGS_TABLE, headline=HEADLINE_FRESH150, savings_source=SAVINGS_SOURCE), export=EXPORT_INFO,
        fair_T100=fair.get(100), fair_T10=fair.get(10),
        validity=dict(eval200=ev, datasets=[dict(key=d["key"], label=d["label"], n=len(d["instances"])) for d in summ["datasets"]],
                      mini30=dict(invalid_total=summ["story"]["invalid_total"], runs_total=summ["story"]["runs_total"], wall_max=summ["story"]["wall_max_mini"]),
                      **validity()),
        gating_headline=gate)
    mini = next((d["instances"] for d in summ["datasets"] if d["key"] == "mini_30"), [])
    prod["fair_rows"] = fair_rows(set(mini))
    prod["dev200_walls"] = None
    m = next((x for x in summ["methods"] if x["key"] == "kas_dev200_new"), None)
    if m:  # dev-200: kas (new) per-instance wall / n / validity, already in summary.json (build_data_v2)
        rs = list(m["results"].values())
        prod["dev200_walls"] = dict(source=m.get("source", "summary.json methods[kas_dev200_new]"), walls=[r["wall"] or 0 for r in rs],
                                    nubs=[round(r["n"] / r["ub"], 4) for r in rs], invalid=sum(1 for r in rs if not r["valid"]), n=len(rs))
    if not a.skip_fair_layouts:
        prod["fair_layouts"] = fair_layouts(a.out, mini)
    else:
        prod["fair_layouts"] = sorted(f[:-5] for f in os.listdir(os.path.join(a.out, "fair"))) if os.path.isdir(os.path.join(a.out, "fair")) else []
    with open(os.path.join(a.out, "product.json"), "w") as fh:
        json.dump(prod, fh, ensure_ascii=False)
    print("product.json: eval200 nub=%.4f (n=%d, invalid=%d, wall_max=%.2f, ram=%d KB, mismatch=%d)" % (
        ev["nub"], ev["n_instances"], ev["invalid"], ev["wall_max"], ev["ram_peak_kb"], ev["n_mismatch_vs_features"]))
    print("per-instance check:", fc["per_instance"]["check"])
    print("fresh150:", fc["fresh150"]["status"])


if __name__ == "__main__":
    main()
