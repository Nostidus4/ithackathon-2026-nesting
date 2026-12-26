"""F60 (#126 follow-up): several short fills with the best kept, against one long fill. Same 120 s of one thread per arm (every overhead included), all from the same start layout
(240 s of ordinary search), every arm keeps the best layout so far (the start if nothing is better).
 A fill 120 s d=1 | B two fills 60 s d=1 | C three fills 40 s d=1 | D fill 80 s then 40 s ordinary from the best | E fill 60 s d=1 then fill 60 s d=2 | F ordinary 120 s
  python experiments/f60_fills.py run OUT.jsonl [--seeds 71,72] [--secs 120] [--pre 240] [--cores 4] [--shard i/n] [--minutes M] [--orders ...]
  python experiments/f60_fills.py report OUT.jsonl [more.jsonl ...]"""
import gzip, json, os, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path[:0] = [os.path.dirname(os.path.dirname(os.path.abspath(__file__))), os.path.dirname(os.path.abspath(__file__))]
import numpy as np
from server.core import build_items
from record import frame, load
from turned import check, usual
from f54_fill import fill_arm, split
ORDERS = "228,9968,V3207-BLUE,232161,44720,Z80252,282626,54304,IN51"
ARMS = ("A", "B", "C", "D", "E", "F")


class Best:
    """best valid layout so far; the start counts"""
    def __init__(s, o, n, st): s.o, s.n = o, n; s.r = st; s.L, ok = check(o, n, st); s.ok0 = bool(ok); s.bad = 0
    def offer(s, r):
        if not r: return
        L, ok = check(s.o, s.n, r)
        if not ok: s.bad += 1; return
        if L < s.L: s.L, s.r = L, r


def arm(o, n, it, small, st, plan, T, seed):
    """plan: list of ('fill', d, secs) or ('cont', secs); stages run in order, each gets its share but never beyond the total T"""
    t0 = time.time(); b = Best(o, n, st); infos = []
    for k, stg in enumerate(plan):
        left = T - (time.time() - t0)
        if left < 8: break
        sec = min(stg[-1], left) if k < len(plan) - 1 else left       # the last stage takes what is left
        if stg[0] == "fill": r, inf = fill_arm(o, n, it, small, b.r, stg[1], sec, seed + 11 * (k + 1)); infos.append(inf.get("fail") or inf.get("placed"))
        else: r = usual(o, n, sec, seed + 7 + k, b.r, .2); infos.append("c")
        b.offer(r)
    return b.L, b.bad, round(time.time() - t0, 1), infos


PLANS = dict(A=[("fill", 1., 120)], B=[("fill", 1., 60), ("fill", 1., 60)], C=[("fill", 1., 40)] * 3, D=[("fill", 1., 80), ("cont", 40)], E=[("fill", 1., 60), ("fill", 2., 60)], F=[("cont", 120)])


def one(a):
    name, o, n, rec, seed, T, pre = a; it = build_items(o, dict(zip(o.sizes, n)), "free"); small = split(it); out = dict(L={}, bad={}, secs={}, info={})
    s = usual(o, n, pre / 4, seed); st = usual(o, n, pre * 3 / 4, seed + 1, s, .2) or s; L0, ok0 = check(o, n, st)
    for k in ARMS:
        try: L, bad, sec, inf = arm(o, n, it, small, st, PLANS[k], T, seed + 100 * (ARMS.index(k) + 1))
        except Exception as e: import traceback; traceback.print_exc(); L, bad, sec, inf = L0, 1, 0., [repr(e)[:80]]
        out["L"][k] = min(L, L0) if ok0 else L; out["bad"][k] = bad; out["secs"][k] = sec; out["info"][k] = inf
    return dict(dataset=name, n=n, seed=seed, record=rec, start=L0, start_ok=bool(ok0), T=T, pre=pre, **out)


def boot(v, rng): return np.percentile(rng.choice(v, (9999, len(v))).mean(1), (2.5, 97.5))


def report(files):
    R = [json.loads(l) for f in files for l in open(f)]; rng = np.random.default_rng(0)
    if not R: print("no runs"); return
    print("runs", len(R), "orders", sorted({r["dataset"] for r in R}), "start invalid", sum(not r["start_ok"] for r in R))
    print("invalid layouts offered (dropped) per arm", {k: sum(r["bad"][k] for r in R) for k in ARMS}, "| mean secs", {k: round(float(np.mean([r["secs"][k] for r in R])), 1) for k in ARMS})
    verdict = []
    for ref in ("A", "F"):
        for x in ARMS:
            if x == ref: continue
            D = {}
            for r in R: D.setdefault(r["dataset"], []).append(100 * (r["L"][ref] / r["L"][x] - 1))
            v = np.array([np.mean(q) for q in D.values()]); q = boot(v, rng); s = [z for y in D.values() for z in y]
            print(f"{x} - {ref}: {v.mean():+.3f} % [{q[0]:+.3f}, {q[1]:+.3f}]  better {sum(z > 1e-3 for z in s)} worse {sum(z < -1e-3 for z in s)} of {len(s)}  ", {k: round(float(np.mean(z)), 2) for k, z in D.items()})
            if ref == "A": verdict.append((x, v.mean(), q[0]))
    ok = [x for x, m, lo in verdict if m > .1 and lo > 0]
    print("verdict by the rule (mean > 0.1 % and lower end > 0 against A):", f"arm(s) {ok} replace A (best: {max((m, x) for x, m, lo in verdict if x in ok)[1]})" if ok else "A stays")


if __name__ == "__main__":
    if sys.argv[1] == "report": report(sys.argv[2:]); sys.exit()
    out = sys.argv[2]; opt = dict(zip(sys.argv[3::2], sys.argv[4::2])); T = float(opt.get("--secs", 120)); pre = float(opt.get("--pre", 240)); seeds = [int(x) for x in opt.get("--seeds", "71,72").split(",")]
    si, sn = [int(x) for x in opt.get("--shard", "0/1").split("/")]; end = float(opt["--until"]) if "--until" in opt else time.time() + 60 * float(opt.get("--minutes", 1e4)); root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); recdir = os.path.join(os.environ["EXTRA"], "records") if os.environ.get("EXTRA") else os.path.join(root, "results/records"); J = []
    per = {}
    for name in opt.get("--orders", ORDERS).split(","):
        _, o = load(name); fr = frame(o, json.loads(gzip.open(os.path.join(recdir, name + ".json.gz")).read()))
        per[name] = (o, [(n, c["L"]) for n, c in sorted(fr.items(), key=lambda t: -t[1]["L"] * t[1]["v"]) if 4 <= sum(n) <= 10][:3])
    for sd in seeds:
        for k in range(3):
            for name, (o, ms) in per.items():
                if k < len(ms): J.append((name, o, ms[k][0], ms[k][1], sd * 1000 + 10 * k, T, pre))
    J = J[si::sn]; need = pre + 6 * T + 90
    def work(a):
        if time.time() + need > end: print("skip (no time)", a[0], a[2], flush=True); return
        try: r = one(a)
        except Exception as e: import traceback; traceback.print_exc(); print("error", a[0], repr(e), flush=True); return
        open(out, "a").write(json.dumps(r, default=float) + "\n"); print(a[0], a[2], r["L"], flush=True)
    with ThreadPoolExecutor(int(opt.get("--cores", 4))) as ex: list(ex.map(work, J))
