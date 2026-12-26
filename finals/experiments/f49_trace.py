"""F49 / F50 measurement: run the planner search with a trace and analyse it.
  python experiments/f49_trace.py OUT.json BUDGET SEED NAME [N=8]
Run from finals/. Search phase only (no endgame, no polish): what choose() and the workers do. SOLVER_PROCS sets the threads."""
import itertools, json, math, os, sys, time
import numpy as np
sys.path.insert(0, ".")
from server.core import Order
from server.planner import PROCS, Planner

out, budget, seed, name = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]; N = int(sys.argv[5]) if len(sys.argv) > 5 else 8
raw = json.load(open(f"data/{name}.json")); o = Order.parse(raw, name)
p = Planner(o, "free", {}, budget=budget, seed=seed); p.trace = []; p.end_share = 0.0; t0 = time.time(); p.run(); wall = time.time() - t0
W = o.W; S = p.S
wmax = {s: max(max(x for x, _ in q["vertices"]) - min(x for x, _ in q["vertices"]) for q in o.by_size[s]) for s in S}
lmin = lambda n: max(float(p.A @ n) / W, max(wmax[s] for s, v in zip(S, n) if v))
us = p.usable(); fab0, y0 = p.ip(list(us), [c.L for c in us.values()], limit=3.0, gap=1e-6); eff0 = p.total_area / (fab0 * W)
T = p.trace; starts = [e for e in T if e[0] == "start"]; res = {"name": name, "procs": PROCS, "budget": budget, "seed": seed, "wall": wall, "eff": eff0, "jobs": len(starts)}

# ---- F49 (a): partners of a sampled plan. new = a mix in the plan that is not owned (fresh or merge kind), not already running
plans = [e for e in T if e[0] == "plan"]; pair_hit = []; any_hit = []; base_hit = []; sizes_new = []
sidx = {e[2]: i for i, e in enumerate(starts)}
for e in plans:
    t, items = e[1], e[2]; new = [n for n, kd, y, L in items if kd in ("fresh", "merge") and y > 0 and n not in us]
    # new mixes that were not yet owned at the time: owned = a finished column; use the starts log
    done_before = {s[4] for s in starts if s[1] < t}; new = [n for n in dict.fromkeys(new) if n not in done_before]
    sizes_new.append(len(new))
    nxt = [s for s in starts if s[1] >= t]
    if len(new) < 2 or not nxt: continue
    first = nxt[0][4]                                  # the job that this decision started (or the next job of the planner)
    if first not in new: continue
    for b in new:
        if b == first: continue
        later = [s[4] for s in nxt[1:1 + N]]; pair_hit.append(b in later); any_hit.append(b in [s[4] for s in nxt[1:]])
res["plans"] = len(plans); res["plans_with_2plus_new"] = sum(k >= 2 for k in sizes_new); res["mean_new_per_plan"] = float(np.mean(sizes_new)) if sizes_new else 0
res["partner_events"] = len(pair_hit); res["partner_started_within_N"] = float(np.mean(pair_hit)) if pair_hit else None; res["partner_started_ever"] = float(np.mean(any_hit)) if any_hit else None
# base rate: a random other fresh mix of the same run starts within N of a random start
fr = [s[4] for s in starts]; res["distinct_mixes_started"] = len(set(fr)); res["fresh_starts"] = sum(s[3] == "fresh" for s in starts)

# ---- F49 (a2): w = chance per draw that a not-yet-owned column of the sampled plan is the one picked (weight y*L among the non-owned columns)
ws = []; first_seen = {}; first_start = {}; njob_at = lambda t: sum(1 for s_ in starts if s_[1] < t)
for s_ in starts: first_start.setdefault(s_[4], s_[1])
for e in plans:
    pk = [(n, w) for n, w in e[3] if n not in {s_[4] for s_ in starts if s_[1] < e[1] and s_[3] == "fresh"}]
    tot_w = sum(w for _, w in e[3]) or 1
    for n, w in pk:
        ws.append(w / tot_w); first_seen.setdefault(n, e[1])
res["w_mean_per_draw"] = float(np.mean(ws)) if ws else None; res["w_median"] = float(np.median(ws)) if ws else None
# per not-yet-owned mix that appeared in the support of a sampled plan: draws it appeared in, draws that really chose it, and the jobs until its first start
app = {}; hit = {}; seen_at = {}
for e in plans:
    started = {s_[4] for s_ in starts if s_[1] <= e[1]}
    nxt = next((s_ for s_ in starts if s_[1] >= e[1]), None)
    for n, w in e[3]:
        if n in started: continue
        app[n] = app.get(n, 0) + 1; seen_at.setdefault(n, e[1])
        if nxt is not None and nxt[4] == n: hit[n] = hit.get(n, 0) + 1
late = [n for n, t in seen_at.items() if t < .6 * budget]            # appeared early enough to have had time
lag = [njob_at(first_start[n]) - njob_at(seen_at[n]) for n in late if n in first_start]
res["support_mixes"] = len(seen_at); res["support_early_mixes"] = len(late); res["support_early_never_started"] = sum(n not in first_start for n in late)
res["empirical_w"] = sum(hit.values()) / max(1, sum(app.values())); res["appearances"] = sum(app.values())
res["support_start_lag_jobs"] = {"median": float(np.median(lag)) if lag else None, "p90": float(np.percentile(lag, 90)) if lag else None}
res["miss_after_40_draws_if_w"] = (1 - res["empirical_w"]) ** 40

# ---- F49 (b): finished markers that the final plan does not use
used = {list(us)[i] for i in y0}; own = [n for n, c in p.cols.items() if c.placed]
sec = {n: c.seconds for n, c in p.cols.items()}; res["markers"] = len(own); res["markers_in_plan"] = len(used)
res["valueless_markers"] = len([n for n in own if n not in used]); res["valueless_sec_share"] = sum(sec[n] for n in own if n not in used) / max(1e-9, sum(sec[n] for n in own))
res["valueless_multi_set"] = len([n for n in own if n not in used and sum(n) > 1])

# ---- F49 (c): retrospective, optimistic: add one or two untried mixes at the model's predicted length
spp = p.job_time((1,) + (0,) * (len(S) - 1)) / p.pc[0]; C = np.linalg.inv(p.model.P); th = C @ p.model.b
pred = {}
for n in p.cand:
    if n in p.cols and p.cols[n].placed: continue
    x = p.model.x(n, spp); u = float(np.clip(x @ th, .3, .97)); sd = float(math.sqrt(x @ C @ x)); pred[n] = (u, sd)
def plan_with(extra):
    cols = {**{n: c.L for n, c in us.items()}, **{n: p.A @ np.array(n) / (W * u) for n, u in extra.items()}}
    ns = list(cols); v, _ = p.ip(ns, [cols[n] for n in ns], limit=1.5, gap=1e-5); return v
def gain(v): return 100 * (p.total_area / (v * W) - eff0)
for tag, k in (("mean", 0.0), ("pess", 1.0)):                    # pess: predicted utilisation minus one posterior sd (the model is fitted on its own jobs)
    P = {n: u - k * sd for n, (u, sd) in pred.items()}; one = {n: gain(plan_with({n: u})) for n, u in P.items()}
    top = sorted(one, key=one.get, reverse=True)[:25]; best2 = (0, None)
    for a, b in itertools.combinations(top, 2):
        g2 = gain(plan_with({a: P[a], b: P[b]})); syn = g2 - one[a] - one[b]
        if g2 > best2[0]: best2 = (g2, (a, b, one[a], one[b], syn))
    res[f"retro_{tag}"] = {"best1": max(one.values(), default=0), "best1_mix": max(one, key=one.get) if one else None, "best2": best2[0], "best2_detail": best2[1], "n_untried": len(pred)}

# ---- F50: bound
fin = p.total_area / (fab0 * W); jobs = []
ends = {e[2]: e for e in T if e[0] == "end"}
tot = used_at_start = at_end = low = 0.0
for s in starts:
    e = ends.get(s[2]); n = s[4]
    if not e: continue
    d = e[1] - s[1]; b = lmin(np.array(n)); Ls, Le = s[6], e[6]; tot += d
    if Ls is not None and Ls <= b * 1.001: used_at_start += d
    if Le is not None and Le <= b * 1.001: at_end += d
    if float(p.A @ n) / (W * b) < fin - .02: low += d
fil = fl_n = 0.0; cnt = cnt_f = 0
for i, s_ in enumerate(T):
    if s_[0] != "start" or s_[3] != "fresh" or i == 0 or T[i - 1][0] != "plan" or not T[i - 1][4]: continue
    n = s_[4]; e = ends.get(s_[2]); cnt += 1
    if float(np.dot(T[i - 1][4], n)) <= lmin(np.array(n)) and e: fil += e[1] - s_[1]; cnt_f += 1
res["f50_filter"] = {"fresh_jobs_with_duals": cnt, "filtered_jobs": cnt_f, "filtered_thread_sec_share": fil / tot}
res["f50"] = {"thread_sec": tot, "started_at_bound": used_at_start / tot, "ended_at_bound": at_end / tot, "bound_util_below_final_eff_minus_2pts": low / tot, "final_eff": fin}
json.dump(T, open(out + ".trace", "w"), default=str); json.dump(res, open(out, "w"), indent=1, default=str); print(json.dumps(res, indent=1, default=str))
