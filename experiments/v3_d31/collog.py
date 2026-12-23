#!/usr/bin/env python3
"""V3-D31: do exploration failures recur on the same cluster of colliding pieces?
Input: KAS_COLLOG jsonl files (one per run; an {"event":"start"} line starts an exploration phase = one segment).
Per segment and target width: consecutive failures, repeat rate of the dominant (max-loss) collision component:
  any-earlier (same width) / immediately-previous, Jaccard >= 0.7, on item indices and on item-type multisets.
Null: for each failure draw a random item set of equal size among items whose x lies in the dominant
component's x-range (item x from the same attempt), and test it against the same earlier dominant sets.
Decision rule (pre-registered): drop MAP-Elites if repeat rate < 30% or not higher than the null;
"insufficient data" if fewer than MIN_FAIL failures that have an earlier failure at the same width.
"""
import sys, json, random, argparse
from collections import Counter

TH = 0.7
MIN_FAIL = 30      # failures with >=1 earlier same-width failure required to decide
NPERM = 200

def jac(a, b):
    a, b = set(a), set(b)
    u = len(a | b)
    return len(a & b) / u if u else 0.0

def mjac(a, b):  # multiset Jaccard on type counts
    ca, cb = Counter(a), Counter(b)
    inter = sum((ca & cb).values()); uni = sum((ca | cb).values())
    return inter / uni if uni else 0.0

def segments(paths):
    for p in paths:
        seg = None
        for line in open(p):
            line = line.strip()
            if not line: continue
            r = json.loads(line)
            if r["event"] == "start":
                if seg: yield seg
                seg = {"file": p, "start": r, "att": []}
            elif seg is not None:
                seg["att"].append(r)
        if seg: yield seg

def dom(r):
    c = r["components"][0] if r["components"] else None
    return c

def analyse(segs, rng):
    n_fail = 0; runs_of_fail = []; evals_between = []
    n_eligible = 0; any_i = any_t = prev_i = prev_t = 0
    null_any_i = null_any_t = 0.0; n_prev_el = 0
    for sg in segs:
        att = sg["att"]; last_fail_evals = None
        by_w = {}   # width -> list of (items, types)
        run = 0; run_w = None
        for r in att:
            if r["outcome"] == "success":
                if run: runs_of_fail.append(run)
                run = 0; run_w = None; last_fail_evals = None; continue
            n_fail += 1
            if last_fail_evals is not None: evals_between.append(r["evals"] - last_fail_evals)
            last_fail_evals = r["evals"]
            w = round(r["width"], 2)
            if run_w == w: run += 1
            else:
                if run: runs_of_fail.append(run)
                run, run_w = 1, w
            c = dom(r)
            if c is None: continue
            items, types = c["items"], c["types"]
            hist = by_w.setdefault(w, [])
            if hist:
                n_eligible += 1
                any_i += any(jac(items, h[0]) >= TH for h in hist)
                any_t += any(mjac(types, h[1]) >= TH for h in hist)
                # null: random same-size item set within the x-range of the component
                xs = [r["all_x"][i] for i in items]; lo, hi = min(xs), max(xs)
                pool = [i for i, x in enumerate(r["all_x"]) if lo <= x <= hi]
                k = min(len(items), len(pool)); ni = nt = 0
                for _ in range(NPERM):
                    s = rng.sample(pool, k); st = [r["all_type"][i] for i in s]
                    ni += any(jac(s, h[0]) >= TH for h in hist)
                    nt += any(mjac(st, h[1]) >= TH for h in hist)
                null_any_i += ni / NPERM; null_any_t += nt / NPERM
            if hist and hist[-1] is not None:
                n_prev_el += 1
                prev_i += jac(items, hist[-1][0]) >= TH
                prev_t += mjac(types, hist[-1][1]) >= TH
            hist.append((items, types))
        if run: runs_of_fail.append(run)
    f = lambda a, b: (a / b if b else float("nan"))
    res = {
        "n_segments": len(segs), "n_failures": n_fail,
        "consecutive_fail_run_dist": dict(sorted(Counter(runs_of_fail).items())),
        "n_eligible_failures": n_eligible,
        "repeat_any_items": f(any_i, n_eligible), "repeat_any_types": f(any_t, n_eligible),
        "null_any_items": f(null_any_i, n_eligible), "null_any_types": f(null_any_t, n_eligible),
        "repeat_prev_items": f(prev_i, n_prev_el), "repeat_prev_types": f(prev_t, n_prev_el),
        "evals_between_failures_median": sorted(evals_between)[len(evals_between)//2] if evals_between else None,
    }
    if n_eligible < MIN_FAIL: verdict = "insufficient data"
    else:
        r_, nl = res["repeat_any_items"], res["null_any_items"]
        verdict = "DROP MAP-Elites (repeat <30% or not above null)" if (r_ < 0.30 or r_ <= nl) else "KEEP (repeat >=30% and above null)"
    res["verdict_items"] = verdict
    return res

def activity(segs):
    """attempt outcome shares, time/evals in failed vs successful attempts, how each phase ends."""
    na = nf = 0; tf = ts = ef = es = 0.0; ends = Counter(); per_run_fail = []
    trail = []
    for sg in segs:
        pw = pe = 0.0; nfail = 0
        att = sg["att"]
        for r in att:
            dw, de = r["wall"] - pw, r["evals"] - pe; pw, pe = r["wall"], r["evals"]
            na += 1
            if r["outcome"] == "fail": nf += 1; nfail += 1; tf += dw; ef += de
            else: ts += dw; es += de
        per_run_fail.append(nfail)
        if not att: continue
        last = att[-1]
        k = 0
        for r in reversed(att):
            if r["outcome"] == "fail": k += 1
            else: break
        # the last attempt is cut by the time limit; "stuck" = it and >=1 earlier ones failed at the final width
        ends["last_attempt_success(timeout while succeeding)" if last["outcome"] == "success" else ("last_attempt_fail_only_1(cut by timeout)" if k == 1 else "stuck_failing(>=2 trailing fails)")] += 1
        trail.append(k)
    f = lambda a, b: (a / b if b else float("nan"))
    return {"n_attempts": na, "n_fail_attempts": nf, "frac_attempts_fail": f(nf, na),
            "failures_per_segment": per_run_fail,
            "time_share_failed": f(tf, tf + ts), "evals_share_failed": f(ef, ef + es),
            "time_failed_s": tf, "time_success_s": ts,
            "phase_end": dict(ends), "trailing_fail_run_len": dict(sorted(Counter(trail).items()))}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("files", nargs="+"); ap.add_argument("--json"); ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(); rng = random.Random(a.seed)
    segs = list(segments(a.files))
    import re
    out = {"pooled": analyse(segs, rng), "pooled_activity": activity(segs), "by_cfg": {}, "per_file": {}}
    for c in sorted({(re.search(r"collog_([A-Za-z]+)_", x) or [0, "all"])[1] for x in a.files}):
        ss = [g for g in segs if (re.search(r"collog_([A-Za-z]+)_", g["file"]) or [0, "all"])[1] == c]
        out["by_cfg"][c] = {"analysis": analyse(ss, rng), "activity": activity(ss)}
    for p in a.files:
        out["per_file"][p] = analyse([s for s in segs if s["file"] == p], rng)
    for c, v in out["by_cfg"].items():
        print("== cfg", c)
        for kk, vv in {**v["analysis"], **v["activity"]}.items(): print(f"  {kk}: {vv}")
    if a.json: json.dump(out, open(a.json, "w"), indent=1)

if __name__ == "__main__": main()
