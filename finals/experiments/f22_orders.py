"""F22 step 3 (#83): whole orders, paired comparison of planner configurations, computed by the app's own code (server/kinds/plan.py).
  python experiments/f22_orders.py one FILE [--mode free] [--limits JSON] [--budget 300] [--seed 0]     one order, PLANNER_CFG from the environment
  python experiments/f22_orders.py run --out runs/f22-orders.jsonl [options]                             all jobs on this machine, one after another
  python experiments/f22_orders.py report runs/f22-orders.jsonl                                         tables and acceptance rules
  python experiments/f22_orders_modal.py --out ... [same options as run]                                 the same jobs on Modal
From finals/ (ENGINE_BIN optional). A job is one (order, seed): every configuration runs in it, one after another on the same machine, in rotated
order. planner.py reads PLANNER_CFG at import, so every configuration has its own process. Any --data-dir other than data/ counts as held-out."""
import argparse, glob, hashlib, json, math, os, re, signal, subprocess, sys, tempfile, time, traceback, uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent; FIN = HERE.parent; sys.path.insert(0, str(FIN))
NAMES = "228,Z80252,44720,232161,282626,54304,9968,IN51,PPJ-QJM-002-100CT,V3207-BLUE"      # the 10 multi-size orders, as in modal_final.py
CFGS = {"base": {}, "chain": {"chain": 1, "elite": 3}}
LIMITS = ("max_layers", "max_sets", "max_length")
OVERHEAD, START = 20, 40                                   # seconds: integer programmes and validation per run, container start per job (estimate only)
KNOWN_GAIN, HELD_WORST = .2, -.5                           # acceptance rules of experiments/F22.md, in points
KEY = ("set", "code", "dataset", "data", "mode", "limits", "budget", "seed", "cores", "machine", "cfg", "planner_cfg")
dump = lambda x: json.dumps(x, sort_keys=True)
key = lambda r: tuple(dump(r[k]) for k in KEY)
sha = lambda b: hashlib.sha256(b).hexdigest()[:12]
child_timeout = lambda budget: 1.5 * budget + 300


# ---- one order, one configuration
def one(raw, name, mode, limits, budget, seed):
    """The app's plan job with a chosen seed. Its recommended plan (least fabric) is the result; the validator is the one inside build_plan."""
    row = {"status": "crash", "valid": False, "error": ""}; seen, before = [], []; t0 = time.time()
    try:
        from server import core, planner
        from server.job import Job
        from server.kinds import plan
        def make(*a, **k): seen.append(planner.Planner(*a, seed=seed, **k)); return seen[-1]
        assign = plan._choose_layer_assignments
        def choose(p, usable):                            # the first call is before the final shortening
            picks = assign(p, usable)
            if picks: before.append(sum(usable[n].L * v for n, v in picks[0][1].items()))
            return picks
        plan.Planner, plan._choose_layer_assignments = make, choose
        row.update(planner_effective=planner.CFG, engine=sha(Path(core.ENGINE).read_bytes()), env={k: v for k, v in os.environ.items() if k.startswith("KAS_")})
        job = Job(dict(kind="plan", input=raw, name=name, mode=mode, limits={k: limits.get(k) for k in LIMITS}, piece_rot=[], time_budget_s=budget)); job.t0 = t0
        try:
            plan.run(job); best = job.plans[0]; p = seen[0]; check = best["validation"]; L = 1000 * best["metrics"]["total_fabric_m"]; W = job.o.W
            row.update(status="ok" if check["ok"] else "invalid", valid=bool(check["ok"]), error=json.dumps(check["errors"][:3], ensure_ascii=False) if check["errors"] else "",
                       kit_area=p.total_area, fabric_area=L * W, width=W, eff=p.total_area / (L * W), eff_before=p.total_area / (before[0] * W), max_overlap_mm=check["max_overlap_mm"],
                       markers=[dict(n_sets=sum(m["counts"].values()), counts=m["counts"], layers=m["layers"], length=m["length_mm"], eff=m["efficiency"] / 100) for m in best["markers"]])
        except planner.Infeasible as e: row.update(status="infeasible", error=str(e))
    except Exception: row.update(status="crash", valid=False, error=traceback.format_exc()[-2000:])
    row["wall_s"] = round(time.time() - t0, 1)
    if seen:
        p = seen[0]; row.update(stats=dict(p.stats), last_err=p.last_err, jobs=p.jobs, gap=None)
        if hasattr(p, "gap"):
            try: row["gap"] = p.gap()
            except Exception as e: row["gap_error"] = repr(e)   # a diagnostic must not turn a solved order into a crash
    return row


def spawn(path, job, name, cfg):
    """one() in its own process. A process that dies or hangs becomes a row too."""
    out = Path(path).with_name("row.json"); out.unlink(missing_ok=True); t0 = time.time(); limit = child_timeout(job["budget"])
    env = {"OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1", **os.environ, "PLANNER_CFG": json.dumps(cfg), "SOLVER_PROCS": str(job["cores"]), "F22_CHILD": "1"}
    p = subprocess.Popen([sys.executable, str(HERE / "f22_orders.py"), "one", str(path), "--name", job["dataset"], "--mode", job["mode"], "--limits", json.dumps(job["limits"]), "--budget", str(job["budget"]),
                          "--seed", str(job["seed"]), "--out", str(out)], cwd=FIN, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", start_new_session=True)
    try: text, _ = p.communicate(timeout=limit); status = "crash"
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL) if os.name == "posix" else p.kill()          # its engine processes as well
        text, _ = p.communicate(); status = "timeout"
    if status == "crash" and p.returncode == 0 and out.exists(): return json.loads(out.read_text(encoding="utf-8"))
    return {"status": status, "valid": False, "error": f"exit code {p.returncode}: {text[-1500:]}", "wall_s": round(time.time() - t0, 1)}


def tags(job, name): return {**{k: job[k] for k in KEY if k in job}, "commit": job["commit"], "cfg": name, "planner_cfg": job["cfgs"][name]}


def pair(job):
    """All configurations of one (order, seed) on this machine. Returns one row per configuration."""
    if code_hash() != job["code"]: raise RuntimeError("the code changed between planning the job and running it")
    names = list(job["cfgs"]); k = job["rotate"] % len(names); pid = uuid.uuid4().hex[:12]; rows = []
    cpu = next((l.split(":")[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name")), "") if os.path.exists("/proc/cpuinfo") else ""
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "order.json"; path.write_text(json.dumps(job["raw"]), encoding="utf-8")
        for pos, name in enumerate(names[k:] + names[:k]): rows.append({**spawn(path, job, name, job["cfgs"][name]), **tags(job, name), "pair": pid, "position": pos, "cpu": cpu})
    return rows


# ---- code identity and the held-out guard
def code_hash():
    """Solver and engine sources, independent of line endings (Windows checkout, Linux container)."""
    fs = [*(FIN / "server").rglob("*.py"), *(f for f in (FIN / "engine").rglob("*") if f.suffix in (".rs", ".toml") and "target" not in f.relative_to(FIN).parts)]
    h = hashlib.sha256()
    for f in sorted(fs, key=lambda f: f.relative_to(FIN).as_posix()): h.update(f.relative_to(FIN).as_posix().encode() + b"\0" + f.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return h.hexdigest()[:12]


def git(*a):
    """(return code, output). A worktree made by Windows git stores a D:/ path, which git inside WSL cannot follow."""
    top = FIN.parent; cmd = ["git", "-c", "core.autocrlf=input", "-c", "core.safecrlf=false", "-c", "core.fileMode=false"]; dot = top / ".git"
    if dot.is_file():
        g = dot.read_text().split("gitdir:")[1].strip(); m = re.match(r"([A-Za-z]):[/\\](.*)", g)
        if m and os.name == "posix": g = f"/mnt/{m[1].lower()}/" + m[2].replace("\\", "/")
        cmd += ["--git-dir", g, "--work-tree", str(top)]
    try: r = subprocess.run(cmd + list(a), cwd=top, capture_output=True, text=True, env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"})
    except OSError as e: return 127, str(e)
    return r.returncode, r.stdout.strip()


def changed_since(commit):
    """Solver files that differ from the commit, new files included; None when that cannot be determined."""
    a, x = git("diff", "--numstat", commit, "--", "finals/server", "finals/engine"); b, y = git("ls-files", "--others", "--exclude-standard", "--", "finals/server", "finals/engine")
    return None if a or b else [l.split("\t")[-1] for l in (x + "\n" + y).splitlines() if l]


def guard(is_held, frozen, out, note):
    """The held-out orders may be used only with a frozen, committed solver; every use leaves a line next to the results."""
    if not is_held: return
    if not frozen: raise SystemExit('Held-out orders: refused. Freeze the parameters, commit them, then pass --frozen "<commit>".')
    rc, commit = git("rev-parse", "--verify", "--quiet", f"{frozen}^{{commit}}")
    if rc or not commit: raise SystemExit(f"Held-out orders: refused, {frozen!r} is not a commit.")
    diff = changed_since(commit)
    if diff is None: raise SystemExit("Held-out orders: refused, git cannot compare the code with the commit.")
    if diff: raise SystemExit(f"Held-out orders: refused, the solver differs from {commit[:10]} in: " + ", ".join(diff[:8]))
    folder = Path(out).resolve().parent
    if folder.is_relative_to(FIN.parent) and git("check-ignore", "-q", str(folder / "x"))[0]: raise SystemExit(f"Held-out orders: refused, {folder} is tracked by git; use runs/ or a folder outside the repository.")
    folder.mkdir(parents=True, exist_ok=True); log = folder / "heldout_uses.log"; n = len(log.read_text(encoding="utf-8").splitlines()) if log.exists() else 0
    with open(log, "a", encoding="utf-8") as f: f.write(f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} frozen={commit} {note}\n")
    print(f"held-out orders: use number {n + 1}, logged in {log}", flush=True)


held_out = lambda d: Path(d).resolve() != (FIN / "data").resolve()


# ---- jobs
def load_orders(data_dir, names=None, mode="free", limits=None):
    """[(name, raw, mode, limits)]. manifest.json (a list, or {"orders": list}) gives file, mode and limits; mode and limits given here are for orders without them."""
    d = Path(data_dir); m = d / "manifest.json"; entries = json.loads(m.read_text(encoding="utf-8")) if m.exists() else [{"file": Path(f).name} for f in sorted(glob.glob(str(d / "*.json")))]
    if isinstance(entries, dict): entries = entries.get("orders") or entries.get("entries")
    if not isinstance(entries, list): raise SystemExit(f"{m}: expected a list of entries, or an object with the list under 'orders' or 'entries'")
    pick = names.split(",") if names and names != "all" else None if held_out(d) or names == "all" else NAMES.split(","); out = []
    for e in entries:
        f = d / e["file"]; name = e.get("name") or Path(e["file"]).stem
        if pick is None or name in pick: out.append((name, json.loads(f.read_text(encoding="utf-8")), e.get("mode") or mode, {k: v for k, v in (e.get("limits", limits) or {}).items() if v is not None}))
    lost = set(pick or []) - {o[0] for o in out}
    if lost: raise SystemExit(f"not in {d}: " + ", ".join(sorted(lost)))
    if len({(o[0], o[2], dump(o[3])) for o in out}) < len(out): raise SystemExit(f"{m}: two entries have the same name, mode and limits")
    return sorted(out, key=lambda o: -len(json.dumps(o[1]))) if pick is None else sorted(out, key=lambda o: pick.index(o[0]))


def make_jobs(orders, seeds, cfgs, budget, cores, machine, where, code, commit):
    """The rotation depends on the whole list, so a resumed run keeps it."""
    return [dict(set=where, code=code, commit=commit, dataset=n, data=sha(dump(raw).encode()), raw=raw, mode=mode, limits=lim, budget=float(budget), seed=int(s), cores=cores, machine=machine, cfgs=cfgs, rotate=i + j)
            for j, s in enumerate(seeds) for i, (n, raw, mode, lim) in enumerate(orders)]


def pending(jobs, rows):
    """Jobs with a configuration that has no result ("lost" = the container failed, not the solver). They run whole again: a pair shares its machine."""
    done = {key(r): r["pair"] for r in rows if r["status"] != "lost"}; out = []
    for j in jobs:
        ids = {done.get(key(tags(j, c))) for c in j["cfgs"]}
        if None in ids or len(ids) > 1: out.append(j)
    return out


def read_rows(path):
    """A line cut off by an interrupted write is skipped: its job counts as not done."""
    rows = []
    for i, l in enumerate(open(path, encoding="utf-8") if os.path.exists(path) else [], 1):
        try: rows.append(json.loads(l))
        except ValueError: print(f"{path}: line {i} is not complete, skipped", flush=True)
    return rows


def core_hours(jobs): return sum(j["cores"] * (START + len(j["cfgs"]) * (j["budget"] + OVERHEAD)) for j in jobs) / 3600


def unknown_keys(cfgs):
    """A misspelt or not yet implemented key would silently compare base with base."""
    src = "".join(f.read_text(encoding="utf-8") for f in (FIN / "server/planner.py", FIN / "server/chain.py") if f.exists())
    return sorted({k for c in cfgs.values() for k in c if not re.search(rf"[\"']{re.escape(k)}[\"']", src)})


# ---- report
def order_id(r): return " ".join([r["dataset"], *([r["mode"]] if r["mode"] != "free" else []), *(f"{k[4:]}={v:g}" for k, v in sorted(r["limits"].items()) if v is not None)])


def compare(rows, base, cfg, use, seeds, n_boot=10000):
    """Paired differences in points over the usable (order, seed) units `use`; bootstrap over data sets (all their seeds and limit variants together)."""
    d = {(o, s): 100 * (rows[o, s, cfg]["eff"] - rows[o, s, base]["eff"]) for o, s in use}
    per = {o: float(np.mean([v for (p, _), v in d.items() if p == o])) for o in dict.fromkeys(o for o, _ in use)}
    group = {o: next(rows[p, s, base]["dataset"] for p, s in use if p == o) for o in per}; G = sorted(set(group.values())); out = dict(diff=d, per_order=per)
    if not per: return {**out, "mean": None, "pooled": None}
    tot = lambda f: np.array([f(g) for g in G], float)
    A = tot(lambda g: sum(v for o, v in per.items() if group[o] == g)); N = tot(lambda g: sum(group[o] == g for o in per))
    K, B, C = (np.array([tot(lambda g: sum(rows[o, s, c][k] for o, s in use if s == t and group[o] == g)) for t in seeds]) for k, c in (("kit_area", base), ("fabric_area", base), ("fabric_area", cfg)))
    def stats(w):
        k, b, c = w @ K.T, w @ B.T, w @ C.T; ok = k > 0; e = np.where(ok, 100 * k * (1 / np.where(ok, c, 1) - 1 / np.where(ok, b, 1)), 0.0)
        return (w @ A) / (w @ N), e.sum(1) / ok.sum(1)
    m, p = stats(np.ones((1, len(G)))); mb, pb = stats(np.random.default_rng(0).multinomial(len(G), np.full(len(G), 1 / len(G)), n_boot).astype(float))
    ci = lambda x: tuple(float(v) for v in np.percentile(x, [2.5, 97.5]))
    return {**out, "mean": float(m[0]), "mean_ci": ci(mb), "pooled": float(p[0]), "pooled_ci": ci(pb), "clusters": len(G)}


def summarise(rows, want=None, base="base"):
    """One comparable group of rows -> numbers of the report. want: [(order id, seed, cfg)] that should exist."""
    last = {}
    for r in rows:
        k = (order_id(r), r["seed"], r["cfg"])
        if k in last and (last[k]["planner_cfg"] != r["planner_cfg"] or last[k]["data"] != r["data"]): raise ValueError(f"{k}: one name for two configurations or two data files; report them separately")
        last[k] = r                                        # a repeated run replaces the earlier one
    keys = list(dict.fromkeys([*(want or []), *last])); orders, cfgs = (list(dict.fromkeys(k[i] for k in keys)) for i in (0, 2)); seeds = sorted({k[1] for k in keys})
    if base not in cfgs: raise ValueError(f"no rows of the reference configuration {base!r}")
    state = {(o, s, c): last[o, s, c]["status"] if (o, s, c) in last else "missing" for o in orders for s in seeds for c in cfgs}; use, excluded = [], {}
    for s in seeds:
        for o in orders:
            bad = {c: state[o, s, c] for c in cfgs if state[o, s, c] != "ok"}
            if not bad and len({last[o, s, c]["pair"] for c in cfgs}) > 1: bad = {"all": "not on the same machine"}
            if bad: excluded[o, s] = bad
            else: use.append((o, s))
    eff = {(c, s): 100 * sum(last[o, t, c]["kit_area"] for o, t in use if t == s) / sum(last[o, t, c]["fabric_area"] for o, t in use if t == s) for c in cfgs for s in seeds if any(t == s for _, t in use)}
    out = dict(orders=orders, seeds=seeds, cfgs=cfgs, base=base, use=use, excluded=excluded, pooled=eff, states={c: dict(Counter(state[o, s, c] for o in orders for s in seeds)) for c in cfgs},
               wall={c: [last[k]["wall_s"] for k in state if k[2] == c and last.get(k, {}).get("wall_s") is not None] for c in cfgs}, compare={})
    where = next(iter(last.values()))["set"]; complete = len(seeds) >= 2 and not any(v in ("missing", "lost") for v in state.values()) and all("all" not in v for v in excluded.values())
    for c in cfgs:
        if c == base: continue
        r = compare(last, base, c, use, seeds)
        r["new_failures"] = [(o, s) for o in orders for s in seeds if state[o, s, base] == "ok" and state[o, s, c] in ("invalid", "infeasible", "crash", "timeout")]
        r["worse"] = [o for o in r["per_order"] if sum(o == p for p, _ in use) >= 2 and all(v < HELD_WORST for (p, _), v in r["diff"].items() if p == o)]
        r["rules"] = {f"pooled efficiency at least +{KNOWN_GAIN} points": r["pooled"] is not None and r["pooled"] >= KNOWN_GAIN - 1e-9} if where == "known" else \
                     {"mean difference not negative": r["mean"] is not None and r["mean"] >= 0, "no failure on an order that base solves": not r["new_failures"], f"no order worse by more than {-HELD_WORST} points in every seed": not r["worse"]}
        r["verdict"] = "INCOMPLETE" if not complete else "PASS" if all(r["rules"].values()) else "FAIL"; out["compare"][c] = r
    return out


def report(rows, want=None, base="base", say=print):
    """Prints every comparable group (same code, budget, machine) separately; want applies when there is a single group. Returns {group: summary}."""
    groups = {}; res = {}
    for r in rows: groups.setdefault((r["set"], r["code"], r["budget"], r["machine"], r["cores"], r["mode"] if r["set"] == "known" else "mode per order"), []).append(r)
    for g, rs in groups.items():
        S = res[g] = summarise(rs, want if len(groups) == 1 else None, base); w = max(24, *(len(o) + 2 for o in S["orders"]))
        say(f"\n=== {g[0]} orders, code {g[1]}, budget {g[2]:g} s, {g[3]}, {g[4]} workers, {g[5]} ===\n{'configuration':{w}s}" + "".join(f"{'seed ' + str(s) + ' %':>12s}" for s in S["seeds"]) + f"{'wall s mean/max':>18s}  runs")
        for c in S["cfgs"]:
            t = S["wall"][c]; say(f"{c:{w}s}" + "".join(f"{S['pooled'][c, s]:12.3f}" if (c, s) in S["pooled"] else f"{'-':>12s}" for s in S["seeds"]) + (f"{np.mean(t):11.0f}/{max(t):<6.0f}" if t else f"{'-':>18s}") + "  " + ", ".join(f"{v} {k}" for k, v in sorted(S["states"][c].items())))
        say(f"pooled efficiency: sum of kit area / sum of fabric area, over {len(S['use'])} (order, seed) units in which every configuration is valid")
        for (o, s), bad in S["excluded"].items(): say(f"  excluded: {o} seed {s} ({', '.join(f'{c}: {v}' for c, v in bad.items())})")
        for c, r in S["compare"].items():
            say(f"\n{c} - {base}, points\n{'order':{w}s}" + "".join(f"{'seed ' + str(s):>12s}" for s in S["seeds"]) + f"{'mean':>12s}")
            for o in S["orders"]: say(f"{o:{w}s}" + "".join(f"{r['diff'][o, s]:+12.3f}" if (o, s) in r["diff"] else f"{'-':>12s}" for s in S["seeds"]) + (f"{r['per_order'][o]:+12.3f}" if o in r["per_order"] else f"{'-':>12s}"))
            if r["mean"] is not None:
                for k, text in (("mean", "mean paired difference"), ("pooled", "pooled difference, mean of the seeds")): say(f"{text}: {r[k]:+.3f}  (95 % CI {r[k + '_ci'][0]:+.3f} .. {r[k + '_ci'][1]:+.3f}, bootstrap over {r['clusters']} data sets)")
            for k, ok in r["rules"].items(): say(f"  [{'yes' if ok else 'NO'}] {k}")
            if r["worse"]: say("  worse in every seed: " + ", ".join(r["worse"]))
            if r["new_failures"]: say(f"  WARNING: {c} fails where {base} is valid (not visible in the pooled numbers): " + ", ".join(f"{o} seed {s}" for o, s in r["new_failures"]))
            say(f"  verdict: {r['verdict']}" + (" (needs at least 2 seeds and every run finished)" if r["verdict"] == "INCOMPLETE" else ""))
    return res


# ---- command line, shared with f22_orders_modal.py
def parser(p):
    p.add_argument("--out", default="runs/f22-orders.jsonl"); p.add_argument("--data-dir", default=str(FIN / "data")); p.add_argument("--names", help="comma separated, or all")
    p.add_argument("--mode", default="free"); p.add_argument("--limits", type=json.loads, default={}); p.add_argument("--budget", type=float, default=300); p.add_argument("--seeds", default="0,1")
    p.add_argument("--cfgs", type=json.loads, default=CFGS, help='JSON {"base": {...}, "name": {...}}'); p.add_argument("--frozen", help="commit of the frozen parameters; needed for held-out orders")
    p.add_argument("--max-core-hours", type=float, default=40); p.add_argument("--dry", action="store_true"); return p


def drive(a, execute, cores, machine, max_seconds=math.inf):
    """execute(jobs) yields a list of rows, or an exception, per job in any order."""
    if "base" not in a.cfgs or not all(isinstance(c, dict) for c in a.cfgs.values()): raise SystemExit('--cfgs needs an object of objects with a "base" entry')
    if not a.budget > 0: raise SystemExit("--budget must be positive")
    where = "held-out" if held_out(a.data_dir) else "known"; seeds = list(dict.fromkeys(int(s) for s in a.seeds.split(","))); rc, head = git("rev-parse", "HEAD"); diff = changed_since("HEAD") if not rc else None
    commit = "unknown" if rc or diff is None else head + ("+changes" if diff else "")
    jobs = make_jobs(load_orders(a.data_dir, a.names, a.mode, a.limits), seeds, a.cfgs, a.budget, cores, machine, where, code_hash(), commit)
    if not jobs: raise SystemExit("no orders")
    todo = pending(jobs, read_rows(a.out)); hours = core_hours(todo); worst = sum(cores * len(j["cfgs"]) * child_timeout(j["budget"]) for j in todo) / 3600; unknown = unknown_keys(a.cfgs)
    print(f"{where} orders, code {jobs[0]['code']}, commit {commit}\n{len(todo)} jobs to run, {len(jobs) - len(todo)} done; {len(a.cfgs)} configurations each: {json.dumps(a.cfgs)}\n"
          f"estimate {hours:.1f} core-hours for this launch (limit {a.max_core_hours:g}; if every run hit its time limit: {worst:.1f})", flush=True)
    if unknown: print("WARNING: planner.py does not know the configuration keys " + ", ".join(unknown), flush=True)
    if a.dry:
        for j in todo: names = list(j["cfgs"]); k = j["rotate"] % len(names); print(f"  {order_id(j):40s} seed {j['seed']}  budget {j['budget']:g} s  {cores} cores  " + " -> ".join(names[k:] + names[:k]))
        return None
    if todo:
        if hours > a.max_core_hours: raise SystemExit("refused: estimate above --max-core-hours")
        if unknown: raise SystemExit("refused: those keys would have no effect")
        if len(a.cfgs) * child_timeout(a.budget) + 120 > max_seconds: raise SystemExit("refused: a job could exceed the time limit of its container")
        guard(where == "held-out", a.frozen, a.out, f"code={jobs[0]['code']} jobs={len(todo)} seeds={a.seeds} budget={a.budget:g} machine={machine!r} cfgs={dump(a.cfgs)} data={Path(a.data_dir).resolve()} out={Path(a.out).name}")
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); t0 = time.time(); left = {key(tags(j, "base")): j for j in todo}
        def save(rs):
            text = "".join(json.dumps(r) + "\n" for r in rs)
            with open(a.out, "ab+") as f:
                if f.tell() and (f.seek(-1, 2), f.read(1))[1] != b"\n": f.write(b"\n")       # after a cut-off line
                f.write(text.encode())
        for rs in execute(todo):
            if isinstance(rs, BaseException): print("FAILED JOB", repr(rs)[:1500], flush=True); continue
            save(rs); left.pop(key(next(r for r in rs if r["cfg"] == "base")), None)
            print(f"{time.time() - t0:6.0f} s  {order_id(rs[0])} seed {rs[0]['seed']}: " + ", ".join(f"{r['cfg']} {100 * r['eff']:.2f} %" if r["status"] == "ok" else f"{r['cfg']} {r['status'].upper()}" for r in rs), flush=True)
        for j in left.values(): save([{**tags(j, c), "status": "lost", "valid": False, "error": "no result from the container", "wall_s": None, "pair": ""} for c in j["cfgs"]])     # not dropped; run again by the next launch
    ids = {key(tags(j, c)) for j in jobs for c in j["cfgs"]}; return report([r for r in read_rows(a.out) if key(r) in ids], [(order_id(j), j["seed"], c) for j in jobs for c in j["cfgs"]])


def local(jobs):
    for j in jobs:
        try: yield pair(j)
        except Exception as e: yield e


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("one"); p.add_argument("file"); p.add_argument("--name"); p.add_argument("--mode", default="free"); p.add_argument("--limits", type=json.loads, default={})
    p.add_argument("--budget", type=float, default=300); p.add_argument("--seed", type=int, default=0); p.add_argument("--out", default="runs/f22-one.json"); p.add_argument("--frozen")
    p = parser(sub.add_parser("run")); p.add_argument("--procs", type=int, default=int(os.environ.get("SOLVER_PROCS", 2)))
    p = sub.add_parser("report"); p.add_argument("file"); p.add_argument("--base", default="base"); a = ap.parse_args()
    if a.cmd == "report": report(read_rows(a.file), base=a.base)
    elif a.cmd == "run": drive(a, local, a.procs, f"local {os.uname().nodename if os.name == 'posix' else os.environ.get('COMPUTERNAME', '')}")
    else:
        if not os.environ.get("F22_CHILD"): guard(held_out(Path(a.file).resolve().parent), a.frozen, a.out, f"code={code_hash()} one={a.file} seed={a.seed} cfg={os.environ.get('PLANNER_CFG', '{}')}")
        row = one(json.loads(Path(a.file).read_text(encoding="utf-8")), a.name or Path(a.file).stem, a.mode, a.limits, a.budget, a.seed)
        os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True); Path(a.out).write_text(json.dumps(row), encoding="utf-8")
        if not os.environ.get("F22_CHILD"): print(json.dumps(row, indent=1, ensure_ascii=False))


if __name__ == "__main__": main()
