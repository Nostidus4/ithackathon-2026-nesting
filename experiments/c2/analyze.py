"""Paired analysis of the C2 runs. usage: analyze.py [--seed 0] [--check]  (--check runs the Python validator + node oracle on all outputs)"""
import json, re, sys, random, os
sys.path[:0] = ["/Users/mac/Documents/ITHackathon/src"]
R = "/Users/mac/Documents/ITHackathon"; OUT = f"{R}/results/bench/c2"
seed = int(sys.argv[sys.argv.index("--seed") + 1]) if "--seed" in sys.argv else 0
runs = {}
for l in open(f"{OUT}/runs.jsonl"):
    r = json.loads(l)
    if "set" in r and r["seed"] == seed: runs[(r["cfg"], r["set"])] = r
inst = json.load(open(f"{R}/experiments/c2/instances.json"))
def logi(cfg, s):
    t = open(f"{OUT}/out/s{seed}/{cfg}/{s}.log").read()
    ub = int(re.search(r"fallback n=\d+/(\d+)", t).group(1))
    w = re.search(r"done n=\d+/\d+ source=\S+ wall=([0-9.]+)s", t)
    pb = re.search(r"phase B: n=\d+ next plan excess=([0-9.]+) mm \((\w+)", t)
    return ub, float(w.group(1)) if w else None, (float(pb.group(1)), pb.group(2)) if pb else None
def boot(d, B=10000):
    rnd = random.Random(12345); n = len(d); m = []
    for _ in range(B): m.append(sum(d[rnd.randrange(n)] for _ in range(n)) / n)
    m.sort(); return m[int(.025 * B)], m[int(.975 * B)]
cfgs = sorted({c for c, _ in runs})
pyres = {}
if "--check" in sys.argv:
    from nesting.instance import load_instance
    from nesting.validate import validate
    from nesting.oracle import oracle_check_many
    for c in cfgs:
        items, names = [], []
        for (cc, s) in runs:
            if cc != c: continue
            i = load_instance(f"{R}/data/official_repo/train/{s}.json"); o = json.load(open(f"{OUT}/out/s{seed}/{c}/{s}.json"))
            v = validate(i, o, method="exact"); items.append((i, o)); names.append((s, v["valid"], v["n"]))
        orc = oracle_check_many(items)
        for (s, pv, n), o in zip(names, orc): pyres[(c, s)] = (bool(pv), bool(o["valid"]), n)
base = "D"
for g in ["near", "control"]:
    sets = [s for s in inst[g] if all((c, s) in runs for c in cfgs)]
    if not sets: continue
    print(f"\n== group {g}: {len(sets)} sets (seed {seed}) ==")
    ubs = {s: logi(base, s)[0] for s in sets}
    for c in cfgs:
        ns = [runs[(c, s)]["n"] for s in sets]
        rustinv = sum(not runs[(c, s)]["rust_valid"] for s in sets)
        walls = [logi(c, s)[1] or 0 for s in sets]; ew = max(runs[(c, s)]["wall"] for s in sets)
        loads = [runs[(c, s)]["load_start"] for s in sets]
        line = f"{c:5s} sum n {sum(ns):4d}  mean n/UB {sum(n/ubs[s] for n, s in zip(ns, sets))/len(sets):.5f}  rust-invalid {rustinv}  max solver wall {max(walls):.2f}s  max ext wall {ew:.2f}s  mean load_start {sum(loads)/len(loads):.1f}"
        if pyres: line += f"  py-invalid {sum(not pyres[(c,s)][0] for s in sets)} oracle-invalid {sum(not pyres[(c,s)][1] for s in sets)}"
        print(line)
    for c in cfgs:
        if c == base: continue
        d = [runs[(c, s)]["n"] - runs[(base, s)]["n"] for s in sets]
        dr = [x / ubs[s] for x, s in zip(d, sets)]
        W, L = sum(x > 0 for x in d), sum(x < 0 for x in d)
        lo, hi = boot(dr)
        from math import comb
        k = min(W, L); nn = W + L
        p = min(1.0, 2 * sum(comb(nn, i) for i in range(k + 1)) / 2 ** nn) if nn else 1.0
        print(f"paired {c} - {base}: W/T/L {W}/{len(d)-W-L}/{L}  d(sum n) {sum(d):+d}  d(n/UB) {sum(dr)/len(dr):+.5f}  95% CI [{lo:+.5f}, {hi:+.5f}]  sign p {p:.3f}")
        # phase-B mechanics
        tg = [s for s in sets if (logi(c, s)[2] or (0, ""))[1] == "targeted"]
        print(f"   {c}: phase B 'targeted' in {len(tg)}/{len(sets)} sets; {base}: {sum((logi(base, s)[2] or (0,''))[1]=='targeted' for s in sets)}")
        print("   per set (set, e_D mm, n_D, n_%s): " % c + "; ".join(f"{s[-3:]} {logi(base,s)[2][0] if logi(base,s)[2] else None} {runs[(base,s)]['n']}->{runs[(c,s)]['n']}" for s in sets if runs[(c,s)]['n'] != runs[(base,s)]['n']))
