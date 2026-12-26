"""F22 (#83), steps 1 and 2 of F22.md.   Run inside WSL/Linux, from finals/ (Modal: f22_modal.py, same options).
  python experiments/f22_chain.py --step pool|1|2 --out OUT [--names 228,Z80252] [--t 60] [--seeds 2] [--procs 2] [--dry] [--report]
Run the pool first; steps 1 and 2 need every block of it. Resumable: finished jobs are files in OUT/<code hash>/<step and times>/.
All lengths are exact geometry with max_overlap <= 0.006 mm. Every job is one core, JSON in and JSON out (run_job).

PRE-REGISTERED (written before any run; every rule below looks at order quantities only, never at results)
Step 1. A group is a fixed multiset of 3-4 blocks; 6 orderings of it get the same T: best_order, the worst of a random sample, and 4 random
  ones at the 1/8, 3/8, 5/8 and 7/8 ranks of the sample sorted by seam length (stratified, so their mean estimates the mean random ordering;
  the worst one is used for the correlation only). Annealing on seam length is useful only if the practical number - the mean % by which
  best_order ends shorter than the mean of the 4 random orderings after compression - is >= 0.1 % with its 95 % CI (bootstrap over ORDERS)
  above 0. Within-group Spearman and slope explain the result, they do not decide.
Step 2. One unit (order, mix n, seed) runs all arms in turn on one core, the first arm rotates. T core-seconds per arm include the arm's own
  search and the SLP at the end; making the pool is not included (fresh_plus is the control for that).
  GO: chain (or chain_ov) at least 0.3 % shorter than BOTH pair and fresh, each with the 95 % CI above 0, and no missing or failed unit."""
import os
for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"): os.environ[v] = "1"
import sys, json, glob, time, random, hashlib, itertools, resource, threading
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import numpy as np
from scipy.stats import rankdata
FIN = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(FIN), str(FIN / "experiments")]
from server.core import MarkerRun, Order, build_items, length, max_overlap, to_placements
from server import polish

MODE = "free"; TOL = .006; SLP_S = 3.0; KMIN, KMAX = 3, 6
SEARCH = .10          # share of T that the chain arm may spend on choosing blocks and their order
ORDER_S = .15         # share of T for the annealing on the piece order
OVERLAP = 10.0        # mm, chain_ov
SAMPLE = 300          # random orderings looked at per group in step 1
ARMS = ("chain", "chain_ov", "rand", "pair", "fresh", "order", "fresh_plus")
seed_of = lambda *a: int(hashlib.sha256(repr(a).encode()).hexdigest()[:8], 16)      # hash() differs between processes


# ---- rules (order quantities only)
def pool_mixes(q, cap=12):
    """About 12 mixes of 1-3 sets: all singles, two balanced pairings of the sizes (outer with inner, neighbours), two sets of the size with
    the largest demand, three sets without the least / most wanted size, 2 most + 1 least wanted. Few sizes: filled up with small mixes."""
    m = len(q); by = sorted(range(m), key=lambda i: (-q[i], i)); hi, lo = by[0], by[-1]
    mk = lambda *ix: tuple(sum(i == j for i in ix) for j in range(m)); out = [mk(i) for i in range(m)]
    out += [mk(i, m - 1 - i) for i in range(m // 2)] + [mk(i, i + 1) for i in range(0, m - 1, 2)] + [mk(hi, hi)]
    if m > 2: out += [mk(*[i for i in by if i != lo][:3]), mk(*[i for i in by if i != hi][:3])]
    out.append(mk(hi, hi, lo)); rest = sorted((n for n in itertools.product(range(4), repeat=m) if 1 <= sum(n) <= 3), key=lambda n: (sum(n), n)) if m < 4 else []
    out = [n for n in dict.fromkeys(out + rest) if all(a <= b for a, b in zip(n, q))]
    return out[:max(cap, m)]


def rounded(q, k):
    """k sets in the proportions of the order (largest remainder)."""
    x = np.array(q, float) * k / sum(q); n = np.floor(x).astype(int)
    for i in sorted(range(len(q)), key=lambda i: (-(x[i] - n[i]), i))[:k - int(n.sum())]: n[i] += 1
    return tuple(int(v) for v in n), float(np.abs(x - n).max())


def targets(q):
    """Mixes with 4, 6 and 8 or 9 sets (whichever fits the proportions better)."""
    ns = [rounded(q, 4)[0], rounded(q, 6)[0], min((rounded(q, k) for k in (8, 9)), key=lambda r: r[1])[0]]
    return [n for n in dict.fromkeys(ns) if all(a <= b for a, b in zip(n, q))]


def groups(q, name, count=4):
    """Step 1: groups of 3, 4, 3, 4 ... pool mixes, drawn with a seed that depends on the order name only."""
    ms = pool_mixes(q); out = []
    for g in range(count):
        r = random.Random(seed_of("group", name, g)); k = 3 + g % 2
        out.append(r.sample(ms, k) if len(ms) >= k else r.choices(ms, k=k))
    return out


def multisets(blocks, n, kmin=KMIN, kmax=KMAX):
    """All multisets of blocks with mix exactly n, smallest total length first."""
    out = []
    def go(i, left, sel):
        if not any(left):
            if len(sel) >= kmin: out.append(list(sel))
            return
        if len(sel) == kmax: return
        for j in range(i, len(blocks)):
            r = [a - b for a, b in zip(left, blocks[j].n)]
            if min(r) >= 0: go(j, r, sel + [blocks[j]])
    go(0, list(n), []); return sorted(out, key=lambda s: sum(b.L for b in s))


# ---- one compression with a hard deadline
def exact(items, placed):
    """(exact length, valid)"""
    pl = to_placements(items, placed)
    if len(pl) != sum(len(it.slots) for it in items): return float("inf"), False
    return length(pl), max(max_overlap(pl, ORD[0].W)) <= TOL


ORD = [None]          # the order of the running job (one job per process at a time)


def warm_of(items, placed):
    pl = to_placements(items, placed, shift=False); x0 = min(x for q in pl for x, _ in q["vertices"]); x1 = max(x for q in pl for x, _ in q["vertices"])
    return {"strip_width": x1 - x0 + .06, "items": [(int(i), float(r), x - x0 + .01, y) for i, r, x, y in placed]}


def compress(n, flips, warm, end, seed, slp, explore=.4, spare=None):
    """Engine until `end` - slp, then SLP until `end` (time.time() values). Returns (placed, length, info): the shortest valid layout among the
    start, the engine result and the SLP result; without any, `spare` (a valid layout of the same mix). info["inv"] counts refused layouts."""
    o = ORD[0]; items = build_items(o, dict(zip(o.sizes, n)), MODE, dict(zip(o.sizes, flips)) if flips else None)
    best = None; info = {"start": None, "start_ok": None, "inv": 0, "spare": 0, "ran": False}
    if warm:
        L, ok = exact(items, warm["items"]); info.update(start=L, start_ok=ok)
        if ok: best = (L, warm["items"])
    t = end - slp - time.time()
    if t > .3:
        run = MarkerRun(o, items, t, seed=seed, workers=1, explore_frac=explore, warm=warm)
        kill = threading.Timer(t + min(1.5, .5 + slp / 2), run.stop); kill.start()        # the engine holds a result back for up to 0.5 s; the delay is taken from the SLP
        try: res = run.run()
        finally: kill.cancel()
        info["ran"] = True
        if not res: info["inv"] += 1; info["err"] = run.err[-300:] or "no layout"
        else:
            L, ok = exact(items, res[1])
            if not ok: info["inv"] += 1
            elif best is None or L < best[0]: best = (L, res[1])
    if best is None and spare is not None: best = (exact(items, spare)[0], spare); info["spare"] = 1
    if best is None: return None, None, info
    t = min(slp, end - time.time())
    if t > .05:
        P = polish.slp(items, best[1], o.W, seconds=t)[0]; L, ok = exact(items, P)
        if not ok: info["inv"] += 1
        elif L < best[0]: best = (L, P)
    return best[1], best[0], info


slp_time = lambda T: min(SLP_S, T / 5)                                             # T / 5 only matters for smoke tests
cpu = lambda: time.process_time() + sum(resource.getrusage(resource.RUSAGE_CHILDREN)[:2])


# ---- jobs
def pool_job(j):
    n = tuple(j["n"]); t0 = time.time(); s = slp_time(j["seconds"])
    P, L, info = compress(n, (), None, t0 + j["seconds"] + s, j["seed"], s, explore=.5)
    return {"n": n, "seed": j["seed"], "L": L, "placed": P, "core_s": j["seconds"] + s, "wall": time.time() - t0, "info": info}


def load_pool(j):
    from server import chain
    bs = [chain.make_block(ORD[0], MODE, {}, tuple(b["n"]), (), [tuple(p) for p in b["placed"]], b["uid"]) for b in j["pool"]]
    return chain, chain.Seams(ORD[0], MODE, {}), bs, {b["uid"]: b["core_s"] for b in j["pool"]}


def random_seq(seams, blocks, r):
    bs = list(blocks); r.shuffle(bs); return [(b, seams.can_turn and r.random() < .5) for b in bs]


def orderings(chain, seams, blocks, r):
    """[best_order, worst of the sample, 4 random ones at fixed ranks of seam length] as (length, seq)."""
    seq, _ = chain.best_order(seams, blocks); seqs = {}
    for _ in range(SAMPLE): s = random_seq(seams, blocks, r); seqs.setdefault(tuple((b.uid, t) for b, t in s), s)
    v = sorted(((seams.length(s), s) for s in seqs.values()), key=lambda x: x[0]); m = len(v) - 1                # without the worst one
    return [(seams.length(seq), seq), v[-1]] + [v[min(m, int(m * f))] for f in (1 / 8, 3 / 8, 5 / 8, 7 / 8)]


def step1_job(j):
    chain, seams, bs, _ = load_pool(j); r = random.Random(seed_of("orderings", j["name"], j["group"]))
    before, seq = orderings(chain, seams, bs, r)[j["k"]]; n, flips, warm, total = chain.build(seams, seq)
    t0 = time.time(); c0 = cpu(); P, L, info = compress(n, flips, warm, t0 + j["T"], j["seed"], slp_time(j["T"]))
    return {"group": j["group"], "k": j["k"], "seed": j["seed"], "before": before, "built": total, "after": L, "sum": sum(b.L for b in bs), "blocks": len(bs),
            "seq": [(b.uid, bool(t)) for b, t in seq], "wall": time.time() - t0, "cpu": cpu() - c0, "info": info}


def search_chain(chain, seams, sets, seconds):
    """Exact order for each multiset, smallest total length first, until the time is over: the shortest start wins."""
    t = time.time(); best = None; k = 0
    for bs in sets:
        seq, L = chain.best_order(seams, bs); k += 1
        if best is None or L < best[0]: best = (L, seq)
        if time.time() - t > seconds: break
    return best[1], time.time() - t, k


def matching(seams, chain, bs):
    """Pairs with the smallest total built length (all pairings of up to 6 blocks); with an odd number the best one to leave alone."""
    memo = {}
    def two(i, j):
        if (i, j) not in memo: memo[i, j] = chain.best_order(seams, [bs[i], bs[j]])
        return memo[i, j]
    def go(ix, odd):
        if not ix: return 0.0, [], None
        i, rest = ix[0], ix[1:]; opts = []
        for k, j in enumerate(rest):
            L, ps, single = go(rest[:k] + rest[k + 1:], odd); opts.append((L + two(i, j)[1], [(i, j)] + ps, single))
        if odd: L, ps, _ = go(rest, False); opts.append((L + bs[i].L, ps, i))
        return min(opts, key=lambda x: x[0])
    _, ps, single = go(tuple(range(len(bs))), len(bs) % 2 == 1); return [(two(*p)[0], p) for p in ps], single


def later(sizes):
    """Pieces to be merged on the levels that follow (their pairing is not known yet: list order)."""
    w = 0.0
    while len(sizes) > 1: new = [a + b for a, b in zip(sizes[::2], sizes[1::2])]; w += sum(new); sizes = new + sizes[2 * len(new):]
    return w


def pair_merge(chain, seams, blocks, end, seed, slp):
    """Current method: merge two blocks (tightest seam over both orders and turns, as Planner.concat), compress, merge the results, ...
    Every level uses the pairing with the shortest built length. Time in proportion to pieces, so the last merge is the longest."""
    o = ORD[0]; pc = np.array([sum(int(p["quantity"]) for p in o.by_size[s]) for s in o.sizes]); bs = list(blocks); inv = m = 0
    size = lambda b: float(pc @ np.array(b.n))
    while len(bs) > 1:
        ps, single = matching(seams, chain, bs); keep = [] if single is None else [bs[single]]; new = []; sz = [size(bs[i]) + size(bs[j]) for _, (i, j) in ps]
        rest = later(sz + [size(b) for b in keep]); last = len(bs) == 2
        for k, (seq, _) in enumerate(ps):
            n, flips, warm, _ = chain.build(seams, seq); m += 1; now = time.time()
            P, L, info = compress(n, flips, warm, end if last else now + (end - slp - now) * sz[k] / (sum(sz[k:]) + rest), seed + m, slp if last else 0.0); inv += info["inv"]
            if P is None: raise RuntimeError(f"merge {m} has no valid layout")
            if last: return P, L, {**info, "inv": inv, "merges": m}
            new.append(chain.make_block(o, MODE, {}, n, flips, P, ("merge", seed, m)))
        bs = new + keep


def step2_job(j):
    o = ORD[0]; chain, _, bs, core_s = load_pool(j); n = tuple(j["n"]); T, seed = j["T"], j["seed"]; slp = slp_time(T)
    items = build_items(o, dict(zip(o.sizes, n)), MODE); sets = multisets(bs, n); sets2 = multisets(bs, n, 2); found = {}; res = {}
    if not sets: raise RuntimeError(f"no chain of {KMIN}-{KMAX} blocks for {n}")
    def pick(seams):
        if not found: found["seq"], found["s"], found["tried"] = search_chain(chain, seams, sets, SEARCH * T)
        return found["seq"]
    def arm(a, r):
        """The arms chain and chain_ov use one search; both are charged for it. New Seams per arm: each one pays for its own edge profiles."""
        t0 = time.time(); seams = chain.Seams(o, MODE, {})
        if a in ("chain", "chain_ov"):
            new = not found; seq = pick(seams); end = t0 + T - (0 if new else found["s"]); n_, fl, w, _ = chain.build(seams, seq, OVERLAP if a == "chain_ov" else 0.0)
            spare = chain.build(seams, seq)[2]["items"] if a == "chain_ov" else None                     # no valid result: the chain without overlap
            return compress(n_, fl, w, end, seed, slp, spare=spare) + (len(seq),)
        if a == "rand":
            seq = random_seq(seams, r.choice(sets), r); n_, fl, w, _ = chain.build(seams, seq); return compress(n_, fl, w, t0 + T, seed, slp) + (len(seq),)
        if a == "pair": return pair_merge(chain, seams, sets2[0], t0 + T, seed, slp) + (len(sets2[0]),)          # blocks as the planner's LP: smallest total length
        if a == "order":
            import f22_order
            L, P = f22_order.search(o, items, ORDER_S * T, seed); return compress(n, (), warm_of(items, P), t0 + T, seed, slp) + (0,)
        extra = sum(core_s[u] for u in {b.uid for b, _ in pick(seams)}) if a == "fresh_plus" else 0.0
        return compress(n, (), None, time.time() + T + extra, seed, slp, explore=.5) + (0,)
    first = j["first"] % len(ARMS); order = ARMS[first:] + ARMS[:first]
    for a in order:
        r = random.Random(seed_of(a, j["name"], n, seed)); t0 = time.time(); c0 = cpu()
        try: _, L, info, k = arm(a, r); res[a] = {"L": L, "blocks": k, **info}
        except Exception as e: res[a] = {"L": None, "inv": 0, "err": repr(e)[:300]}                          # the other arms are still worth having; the report counts it
        res[a].update(wall=time.time() - t0, cpu=cpu() - c0)
        if a in ("chain_ov", "chain") and found: res[a]["search_s"] = found["s"]
    seq = pick(chain.Seams(o, MODE, {})); used = {b.uid for b, _ in seq}
    return {"n": n, "seed": seed, "sum": sum(b.L for b, _ in seq), "seq": [(b.uid, bool(t)) for b, t in seq], "multisets": len(sets), "tried": found["tried"],
            "pool_s": sum(core_s[u] for u in used), "run_order": order, "arms": res}


def run_job(j):
    """JSON-serialisable dict -> JSON-serialisable dict."""
    ORD[0] = Order.parse(j["data"], j["name"]); r = {"pool": pool_job, "1": step1_job, "2": step2_job}[j["step"]](j)
    return json.loads(json.dumps({"step": j["step"], "name": j["name"], "T": j.get("T"), **r}, default=float))


# ==== planning and report: not part of the code hash, they do not change results
def code_hash(step):
    """Only the files a step uses: a change of the chain or piece-order search must not throw away a paid pool."""
    h = hashlib.sha256(Path(__file__).read_text(encoding="utf8").split("\n# ==== planning")[0].encode())
    fs = [FIN / "server" / f for f in ("core.py", "polish.py") + (("chain.py",) if step != "pool" else ())] + ([FIN / "experiments/f22_order.py"] if step == "2" else [])
    fs += sorted(p for p in (FIN / "engine").rglob("*") if p.suffix in (".rs", ".toml", ".lock") and "target" not in p.relative_to(FIN).parts)
    for p in fs: h.update(p.name.encode() + (p.read_bytes().replace(b"\r\n", b"\n") if p.exists() else b"missing"))
    return h.hexdigest()[:10]


def sha(x): return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()[:8]


def plan(step, out, names="", T=60.0, seeds=2, spp=.5, data=FIN / "data", ngroups=4):
    """[(result file, job)]. Default orders: every file of `data` with at least two sizes (the 10 sets; dev3 has one size)."""
    root, proot = Path(out) / code_hash(step), Path(out) / code_hash("pool"); jobs = []; names = [x for x in names.split(",") if x]
    orders = {p.stem: json.loads(p.read_text(encoding="utf8")) for p in sorted(Path(data).glob("*.json")) if not names or p.stem in names}
    if set(names) - set(orders): sys.exit(f"unknown orders: {sorted(set(names) - set(orders))}")
    if not names: orders = {k: d for k, d in orders.items() if sum(int(v) > 0 for v in d["order"].values()) > 1}
    for i, (name, d) in enumerate(orders.items()):
        o = Order.parse(d, name); q = [o.order[s] for s in o.sizes]; pc = [sum(int(p["quantity"]) for p in o.by_size[s]) for s in o.sizes]; blocks = {}
        for n in pool_mixes(q):
            uid = "-".join(map(str, n)); f = proot / f"pool_spp{spp:g}" / f"{name}_{sha(d)}_{uid}.json"
            sec = max(2.0, spp * sum(a * b for a, b in zip(n, pc)))
            if step == "pool": jobs.append((f, {"step": "pool", "name": name, "data": d, "n": n, "seconds": sec, "seed": seed_of(name, n) % 100003, "est": sec + slp_time(sec)}))
            elif f.exists():
                r = json.loads(f.read_text())
                if r["placed"]: blocks[n] = {"uid": uid, "n": n, "L": r["L"], "placed": r["placed"], "core_s": r["core_s"]}
                else: print(f"POOL {name} {uid}: no valid layout, block not used")
            else: sys.exit(f"missing pool block {f}: run --step pool first")
        if step == "pool": continue
        tag = f"{name}_{sha([d, list(blocks.values())])}"; dst = root / f"step{step}_T{T:g}_spp{spp:g}"; base = {"step": step, "name": name, "data": d, "T": T}
        for s in range(seeds):
            if step == "1":
                for g, ms in enumerate(groups(q, name, ngroups)):
                    if any(n not in blocks for n in ms): print(f"GROUP {name} {g} left out: it needs an invalid pool block"); continue
                    jobs += [(dst / f"{tag}_g{g}_k{k}_s{s}.json", {**base, "group": g, "k": k, "seed": s, "pool": [blocks[n] for n in ms], "est": T}) for k in range(6)]
            else:
                for t, n in enumerate(targets(q)):
                    extra = sum(sorted((b["core_s"] for b in blocks.values()), reverse=True)[:4])                       # fresh_plus: an upper guess
                    jobs.append((dst / f"{tag}_{'-'.join(map(str, n))}_s{s}.json", {**base, "n": n, "seed": s, "first": i + t * 3 + s, "pool": list(blocks.values()), "est": T * len(ARMS) + extra}))
    return jobs


def drive(jobs, mapper, dry=False, max_hours=25.0, overhead=15.0):
    """mapper(jobs) yields (index, result or exception). Finished files are skipped; each result is saved as it arrives."""
    todo = [(f, j) for f, j in jobs if not f.exists()]; h = sum(j["est"] + overhead for _, j in todo) / 3600
    print(f"{len(jobs)} jobs planned, {len(jobs) - len(todo)} finished, {len(todo)} to run: about {h:.2f} core-hours (with {overhead:.0f} s start-up per job)", flush=True)
    if dry or not todo: return not dry
    if h > max_hours: sys.exit(f"refused: more than --max-core-hours {max_hours:g}")
    t0 = time.time(); bad = 0
    for k, (i, r) in enumerate(mapper([j for _, j in todo]), 1):
        f, _ = todo[i]
        if isinstance(r, BaseException): bad += 1; print(f"FAILED {f.name}: {r!r}"[:400], flush=True); continue
        f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp"); tmp.write_text(json.dumps(r)); os.replace(tmp, f)
        print(f"[{k}/{len(todo)} {time.time() - t0:.0f} s] {f.stem} {brief(r)}", flush=True)
    print(f"finished in {time.time() - t0:.0f} s, {bad} failed jobs"); return True


def brief(r):
    if r["step"] == "pool": return f"L {r['L']}"
    if r["step"] == "1": return f"{r['before']:.1f} -> {r['after']}"
    return " ".join(f"{a} {100 * (1 - v['L'] / r['sum']):.2f}%" if v["L"] else f"{a} FAILED" for a, v in r["arms"].items())


MIN_ORDERS = 5


def cluster_ci(by, reps=5000, seed=0):
    """by: order -> values. Mean of the order means and its 95 % interval, resampling whole orders (units of one order are not independent)."""
    m = np.array([np.mean(v) for v in by.values() if len(v)])
    if not len(m): return float("nan"), float("nan"), float("nan")
    if len(m) < MIN_ORDERS: return float(m.mean()), float("nan"), float("nan")           # an interval from so few orders means nothing (no GO either)
    b = m[np.random.default_rng(seed).integers(0, len(m), (reps, len(m)))].mean(1)
    return float(m.mean()), float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))


def within(gs):
    """gs: [(x values, y values)] per group. (Spearman, slope) with every variable centred in its group."""
    c = lambda v: np.asarray(v, float) - np.mean(v); X = np.concatenate([c(x) for x, _ in gs]); Y = np.concatenate([c(y) for _, y in gs])
    A = np.concatenate([c(rankdata(x)) for x, _ in gs]); B = np.concatenate([c(rankdata(y)) for _, y in gs]); d = float(np.sqrt((A @ A) * (B @ B)))
    return float(A @ B) / d if d > 0 else float("nan"), float(X @ Y / (X @ X)) if X @ X > 0 else float("nan")


def step1_stats(rs, reps=2000):
    """Seeds of one ordering are averaged first. Groups with a missing or failed ordering are returned in `bad`, not used."""
    by, bad = {}, []
    for r in rs: by.setdefault((r["name"], r["group"]), {}).setdefault(r["k"], []).append(r)
    gs, gain, span, noise = {}, {}, [], []
    for (name, g), ks in sorted(by.items()):
        if set(ks) != set(range(6)) or any(r["after"] is None for v in ks.values() for r in v) or len({tuple(sorted(r["seed"] for r in v)) for v in ks.values()}) > 1: bad.append((name, g)); continue
        x = [np.mean([100 * r["before"] / r["sum"] for r in ks[k]]) for k in range(6)]; y = [np.mean([100 * r["after"] / r["sum"] for r in ks[k]]) for k in range(6)]
        span.append(max(x) - min(x)); noise += [np.var([100 * r["after"] / r["sum"] for r in v], ddof=1) for v in ks.values() if len(v) > 1]
        gs.setdefault(name, []).append((x, y)); gain.setdefault(name, []).append(100 * (1 - y[0] / np.mean(y[2:])))
    if not gs: return {"bad": bad, "groups": 0}
    names = list(gs); rng = np.random.default_rng(0); boot = np.array([within([g for i in rng.integers(0, len(names), len(names)) for g in gs[names[i]]]) for _ in range(reps)])
    rho, slope = within([g for v in gs.values() for g in v]); ci = lambda k: tuple(float(v) for v in np.nanpercentile(boot[:, k], [2.5, 97.5])) if len(names) >= MIN_ORDERS else (float("nan"),) * 2
    p = cluster_ci(gain); return {"bad": bad, "groups": sum(map(len, gs.values())), "orders": len(gs), "rho": (rho, *ci(0)), "slope": (slope, *ci(1)), "practical": p, "useful": p[0] >= .1 and p[1] > 0, "gain": gain,
            "span": (float(np.mean(span)), min(span), max(span)), "noise": float(np.sqrt(np.mean(noise))) if noise else float("nan")}


PAIRS = [("chain", "pair"), ("chain", "fresh"), ("chain_ov", "pair"), ("chain_ov", "fresh"), ("chain", "rand"), ("order", "fresh"), ("chain", "fresh_plus"), ("chain_ov", "fresh_plus")]


def step2_stats(us):
    """us: results of step2_job. Shortening in % of the length of the chain's blocks; a difference is positive when the first arm is shorter."""
    g = lambda u, a: 100 * (1 - u["arms"][a]["L"] / u["sum"]) if u["arms"].get(a, {}).get("L") else None; out = {"arms": {}, "diff": {}, "failed": []}
    for u in us: out["failed"] += [(u["name"], tuple(u["n"]), u["seed"], a) for a in ARMS if g(u, a) is None]
    for a in ARMS:
        by = {}
        for u in us:
            if g(u, a) is not None: by.setdefault(u["name"], []).append(g(u, a))
        v = [u["arms"][a] for u in us if a in u["arms"]]; t = lambda k: float(np.mean([x.get(k) or 0 for x in v])) if v else float("nan")
        out["arms"][a] = {"gain": cluster_ci(by), "inv": sum(x.get("inv", 0) for x in v), "spare": sum(x.get("spare", 0) for x in v), "wall": t("wall") + 0.0, "cpu": t("cpu"), "blocks": t("blocks")}
    for a, b in PAIRS:
        by = {}
        for u in us:
            if g(u, a) is not None and g(u, b) is not None: by.setdefault(u["name"], []).append(g(u, a) - g(u, b))
        v = [x for d in by.values() for x in d]; out["diff"][a, b] = {"ci": cluster_ci(by), "wins": sum(x > 0 for x in v), "units": len(v)}
    ok = lambda a: all(out["diff"][a, b]["ci"][0] >= .3 and out["diff"][a, b]["ci"][1] > 0 for b in ("pair", "fresh"))
    out["go"] = [a for a in ("chain", "chain_ov") if ok(a)]; return out


def report(step, jobs):
    rs, missing = [], []
    for f, _ in jobs:
        if f.exists(): rs.append(json.loads(f.read_text()))
        else: missing.append(f.stem)
    print(f"\nREPORT step {step}: {len(rs)} of {len(jobs)} planned results")
    for m in missing: print("MISSING", m)
    if not rs: return
    few = step != "pool" and len({r["name"] for r in rs}) < MIN_ORDERS
    if few: print(f"fewer than {MIN_ORDERS} orders: no confidence interval, no verdict")
    ci = lambda v: f"{v[0]:+.3f} [{v[1]:+.3f}, {v[2]:+.3f}]"
    if step == "pool":
        fail = [r for r in rs if not r["placed"]]
        for r in fail: print("NO VALID LAYOUT", r["name"], r["n"], r["info"])
        print(f"{len(rs) - len(fail)} valid blocks, {len(fail)} without a valid layout, {sum(r['info']['inv'] for r in rs)} layouts refused; {sum(r['core_s'] for r in rs) / 3600:.2f} core-hours"); return
    if step == "1":
        s = step1_stats(rs)
        for r in rs:
            if r["after"] is None: print("FAILED", r["name"], "group", r["group"], "ordering", r["k"], "seed", r["seed"], r["info"])
        for b in s["bad"]: print("GROUP NOT USED (missing or failed ordering)", *b)
        print(f"refused layouts {sum(r['info']['inv'] for r in rs)}, invalid starts {sum(r['info']['start_ok'] is False for r in rs)}, wall {np.mean([r['wall'] for r in rs]):.1f} s (max {max(r['wall'] for r in rs):.1f})")
        if not s["groups"]: return
        for n, v in s["gain"].items(): print(f"  {n:20s} best_order shorter than random by " + "  ".join(f"{x:+.3f}" for x in v) + " % (one number per group)")
        print(f"{s['groups']} groups, {s['orders']} orders; 95 % CI by bootstrap over orders\nwithin-group Spearman {ci(s['rho'])}\nwithin-group slope    {ci(s['slope'])} (% of length after per % before)")
        print("seam-length range inside a group before compression: mean {:.3f} %, min {:.3f}, max {:.3f}; ".format(*s["span"]) + f"engine noise (sd between seeds of one ordering) {s['noise']:.3f} %")
        print(f"PRACTICAL NUMBER: best_order ends shorter than the mean random ordering by {ci(s['practical'])} %")
        if few: return
        print(("INCOMPLETE, so far: " if missing or s["bad"] else "") + ("annealing on seams is useful" if s["useful"] else "annealing on seams is NOT useful") + " (rule: >= 0.1 % and CI above 0)"); return
    s = step2_stats(rs)
    print(f"shortening in % of the summed length of the chain's blocks, 95 % CI by bootstrap over {len({r['name'] for r in rs})} orders\n{'arm':12s}{'gain':>28s}{'refused':>9s}{'spare':>7s}{'blocks':>8s}{'wall s':>8s}{'cpu s':>8s}")
    for a, v in s["arms"].items(): print(f"{a:12s}{ci(v['gain']):>28s}{v['inv']:9d}{v['spare']:7d}{v['blocks']:8.1f}{v['wall']:8.1f}{v['cpu']:8.1f}")
    print("(chain and chain_ov share one search: its seconds are charged to both but appear in the wall time of only one of them)")
    for f in s["failed"]: print("FAILED ARM, not in the differences:", *f)
    for (a, b), v in s["diff"].items(): print(f"{a + ' - ' + b:22s}{ci(v['ci']):>28s} %   shorter in {v['wins']}/{v['units']}" + ("   (secondary)" if b == "fresh_plus" else ""))
    if few: return
    print(("INCOMPLETE, so far: " if missing or s["failed"] else "") + (f"GO with {', '.join(s['go'])}" if s["go"] else "not GO") + " (rule: >= 0.3 % shorter than both pair and fresh, CI above 0)")


def local(procs):
    def m(jobs):
        with ProcessPoolExecutor(procs) as ex:
            fs = {ex.submit(run_job, j): i for i, j in enumerate(jobs)}
            for f in as_completed(fs): yield fs[f], f.exception() or f.result()
    return m


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(); p.add_argument("--step", required=True, choices=("pool", "1", "2")); p.add_argument("--out", required=True); p.add_argument("--names", default="")
    p.add_argument("--t", type=float, default=60); p.add_argument("--seeds", type=int, default=2); p.add_argument("--spp", type=float, default=.5, help="pool: engine seconds per piece")
    p.add_argument("--groups", type=int, default=4, help="step 1: groups per order"); p.add_argument("--data", default=str(FIN / "data")); p.add_argument("--procs", type=int, default=2); p.add_argument("--dry", action="store_true"); p.add_argument("--report", action="store_true")
    p.add_argument("--max-core-hours", type=float, default=25); a = p.parse_args(); js = plan(a.step, a.out, a.names, a.t, a.seeds, a.spp, a.data, a.groups)
    if a.report or drive(js, local(a.procs), a.dry, a.max_core_hours, overhead=1.0): report(a.step, js)
