#!/usr/bin/env python3
"""Paired analysis for E0/K0.  Usage:
  analyze.py --a results/bench/esicup/K0:ours --b results/bench/esicup/K0:sparrow [--tie 0.0005] [--boot 10000] [--out report.md]
A/B = '<run dir or results.jsonl>:<engine>'.  Pairs on (instance, gap, T, seed); reports per (gap, T):
  - mean delta-rho (A-B) with 95 % bootstrap CI over INSTANCES (seeds averaged inside an instance) and over paired RUNS,
  - W/T/L over paired runs (tie if |delta rho| <= --tie, in rho units; 0.0005 = 0.05 pp),
  - per-instance table (mean rho A, B, delta, relative %, gap to the sparrow record), and gate-1 flag
    (CI over instances excludes 0 AND no instance worse than -0.5 % relative).
Invalid runs and errors are excluded and counted.  Needs only numpy.
"""
import argparse, json, re
from collections import defaultdict
from pathlib import Path
import numpy as np

REC = Path(__file__).resolve().parents[2] / "external/sparrow/data/records"


def load(spec):
    p, eng = spec.rsplit(":", 1)
    p = Path(p)
    f = p / "results.jsonl" if p.is_dir() else p
    rows = [json.loads(l) for l in open(f) if l.strip()]
    return [r for r in rows if r.get("engine") == eng], eng


def record_density(name, area, H):
    f = REC / f"final_best_{name}.svg"
    if not f.exists():
        return None
    m = re.search(r"x_max: ([\d.]+)", open(f).read())
    return area / (float(m.group(1)) * H) if m else None


def boot_ci(x, B, rng):
    x = np.asarray(x)
    if len(x) == 0:
        return (float("nan"),) * 3
    idx = rng.integers(0, len(x), (B, len(x)))
    m = x[idx].mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a", required=True); ap.add_argument("--b", required=True)
    ap.add_argument("--tie", type=float, default=0.0005); ap.add_argument("--boot", type=int, default=10000)
    ap.add_argument("--metric", default="rho"); ap.add_argument("--out"); ap.add_argument("--seed", type=int, default=12345)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    A, ea = load(a.a); B, eb = load(a.b)
    out = []
    P = out.append
    ok = lambda r: "error" not in r and r.get("valid") is True
    bad = [(r["key"], r.get("reason", r.get("error", ""))[:60]) for r in A + B if not ok(r)]
    P(f"# Paired analysis  A={a.a}  B={a.b}  metric={a.metric} (higher is better), tie={a.tie}\n")
    P(f"Invalid/error runs excluded: {len(bad)}" + ("".join(f"\n- {k}: {w}" for k, w in bad[:20])) + "\n")
    key = lambda r: (r["instance"], r["gap"], r["T"], r["seed"])
    da = {key(r): r for r in A if ok(r)}; db = {key(r): r for r in B if ok(r)}
    pairs = sorted(set(da) & set(db))
    cells = sorted({(g, T) for _, g, T, _ in pairs})
    for gap, T in cells:
        ps = [p for p in pairs if p[1] == gap and p[2] == T]
        d = np.array([da[p][a.metric] - db[p][a.metric] for p in ps])
        w = int((d > a.tie).sum()); l = int((d < -a.tie).sum()); t = len(d) - w - l
        per = defaultdict(list)
        for p, x in zip(ps, d):
            per[p[0]].append(x)
        inst = sorted(per)
        di = np.array([np.mean(per[i]) for i in inst])
        m_i, lo_i, hi_i = boot_ci(di, a.boot, rng)
        m_r, lo_r, hi_r = boot_ci(d, a.boot, rng)
        rows = []
        worst = 0.0
        for i in inst:
            ra = [da[p][a.metric] for p in ps if p[0] == i]; rb = [db[p][a.metric] for p in ps if p[0] == i]
            any_ = da[[p for p in ps if p[0] == i][0]]
            rec = record_density(i, any_["area"], any_["H"]) if gap == "none" else None
            rel = (np.mean(ra) - np.mean(rb)) / np.mean(rb)
            worst = min(worst, rel)
            rows.append((i, len(ra), np.mean(ra), np.mean(rb), np.mean(ra) - np.mean(rb), rel, rec))
        gate = (lo_i > 0) and (worst > -0.005) and len(inst) >= 5  # meaningful only on (nearly) all DEV-E
        P(f"## gap={gap}  T={T}s  ({len(ps)} paired runs, {len(inst)} instances)\n")
        P(f"- mean delta-rho (instance-level) = {m_i*100:+.3f} pp, 95 % CI [{lo_i*100:+.3f}, {hi_i*100:+.3f}] pp (bootstrap over instances, B={a.boot})")
        P(f"- mean delta-rho (run-level)      = {m_r*100:+.3f} pp, 95 % CI [{lo_r*100:+.3f}, {hi_r*100:+.3f}] pp")
        P(f"- W/T/L ({ea} vs {eb}) = {w}/{t}/{l}; worst instance relative delta = {worst*100:+.2f} %; gate-1 (CI>0 and none worse than -0.5 %): {'PASS' if gate else 'no'}\n")
        P(f"| instance | n | rho {ea} | rho {eb} | delta pp | rel % | record rho | gap-to-record {ea} pp | {eb} pp |")
        P("|---|---|---|---|---|---|---|---|---|")
        for (i, n, ra, rb, dd, rel, rec) in rows:
            g1 = f"{(rec-ra)*100:.2f}" if rec else "-"; g2 = f"{(rec-rb)*100:.2f}" if rec else "-"
            P(f"| {i} | {n} | {ra:.4f} | {rb:.4f} | {dd*100:+.2f} | {rel*100:+.2f} | {('%.4f' % rec) if rec else '-'} | {g1} | {g2} |")
        P("")
    txt = "\n".join(out)
    print(txt)
    if a.out:
        Path(a.out).write_text(txt + "\n")


if __name__ == "__main__":
    main()
