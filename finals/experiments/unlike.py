"""Orders unlike the ten samples: many sizes, tiny / huge / uneven quantities, other cloth widths, table and layer limits, one direction per set.
  python experiments/unlike.py OUT.jsonl BUDGETS SEED [BASES] [CASES]      # BUDGETS like 100,300; files go to data/x_*.json (temporary)"""
import copy, json, os, subprocess, sys
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(root); sys.path[:0] = [root]



def grown(raw, names, f):
    """New sizes: outlines of M scaled by f (grading is not a pure scaling, good enough for a stress test)."""
    M = [p for p in raw["pieces"] if p["size"] == "M"]; return [{**p, "size": s, "vertices": [[round(x * k, 3), round(y * k, 3)] for x, y in p["vertices"]]} for s, k in zip(names, f) for p in M]


def cases(raw):
    q = raw["order"]; S = list(q); c = {"as given": (raw, "free", {})}; names = ["XXS", "XS", "S", "M", "L", "XL", "XXL", "3XL"]
    def new(**k): r = copy.deepcopy(raw); r.update(k); return r
    for n in (6, 8):
        s = names[:n]; f = [.88 + .3 * i / (n - 1) for i in range(n)]; c[f"{n} sizes"] = (new(order={x: 60 + 25 * min(i, n - 1 - i) for i, x in enumerate(s)}, pieces=grown(raw, s, f)), "free", {})
    c["tiny order, 11 sets"] = (new(order=dict(zip(S, (2, 4, 3, 2)))), "free", {}); c["huge order, 20000 sets"] = (new(order=dict(zip(S, (4000, 7000, 6000, 3000)))), "free", {})
    c["uneven order"] = (new(order=dict(zip(S, (97, 13, 211, 1)))), "free", {}); c["cloth 1200"] = (new(W=1200), "free", {}); c["cloth 1800"] = (new(W=1800), "free", {})
    c["table 6 m"] = (raw, "free", {"max_length": 6000}); c["table 3 m"] = (raw, "free", {"max_length": 3000}); c["at most 30 layers"] = (raw, "free", {"max_layers": 30}); c["per set"] = (raw, "per_set", {}); c["one direction"] = (raw, "one_way", {}); return c


if __name__ == "__main__":
    out, budgets, seed = sys.argv[1:4]; bases = (sys.argv[4] if len(sys.argv) > 4 else "44720").split(","); only = sys.argv[5].split(";") if len(sys.argv) > 5 else None
    for b in bases:
        for i, (c, (raw, mode, lim)) in enumerate(cases(json.load(open(f"data/{b}.json"))).items()):
            if only and c not in only: continue
            n = f"x_{b}_{i}"; json.dump(raw, open(f"data/{n}.json", "w"))
            try:
                for B in budgets.split(","):
                    p = subprocess.run([sys.executable, "experiments/bench_final.py", out + ".tmp", B, seed, mode, n, json.dumps(lim)], capture_output=True, text=True)
                    try: r = json.loads(open(out + ".tmp").read()); os.remove(out + ".tmp"); r.update(case=c, base=b); open(out, "a").write(json.dumps(r) + "\n"); print(f"{b} {c:24s} {B:>4s} s: {100 * r['eff']:.2f} %  valid {r['valid']}  wall {r['wall_s']}  markers {len(r['markers'])}", flush=True)
                    except Exception: print(b, c, B, "FAILED", p.stderr[-300:].replace("\n", " | "), flush=True)
            finally: os.remove(f"data/{n}.json")
