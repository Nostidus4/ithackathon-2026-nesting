"""Held-out orders for F22: about 20 orders in the finals input format, built from the one-size kits of the qualifying round.
    python experiments/f22_holdout.py OUT_DIR SOURCE_DIR [N=20] [SEED=22]
SOURCE_DIR holds set_*.json (read only). OUT_DIR gets h01.json ... and manifest.json (source, scale factors, W, order, mode, limits, sha256).
OUT_DIR must be outside any git repository: the geometry is official data and is never committed.

Sources are chosen from geometry and the seed only, never from a solver result. Do not tune anything on these orders.
The grading only APPROXIMATES real grading: one length and one width factor per size for all pieces, while a real pattern grades every
piece, and parts of a piece, differently (some not at all). The source is taken as size M; its true size is unknown."""
import glob, hashlib, json, math, os, sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from shapely.geometry import Polygon
from server.core import SIZES, Order, area
from server.planner import Planner

DATA = Path(__file__).resolve().parents[1] / "data"
FEATURES = ("pieces", "concavity", "kit_m2")
# Same style = over half of the area of BOTH kits has a partner in the other. Measured on the 10 multi-size files (41 kits of one size):
# two sizes of one style share 0.48 (S-XL) to 1.0, 95 % of them over 0.63; different styles at most 0.29.
SHAPE_TOL, SIZE_TOL, SAME = .02, .35, .5


def features(ps):
    q = [int(p["quantity"]) for p in ps]; a = sum(area(p["vertices"]) * k for p, k in zip(ps, q)); h = sum(Polygon(p["vertices"]).convex_hull.area * k for p, k in zip(ps, q))
    return sum(q), 1 - a / h, a / 1e6


# ---- shape signature
def outline(v, m=16):
    """First and last crossing of m lines in x and in y, box scaled to 1 x 1: independent of position, vertex count and of length/width grading."""
    v = (v - v.min(0)) / np.ptp(v, axis=0); t = (np.arange(m) + .5) / m; out = []
    for a in (0, 1):
        x, y = v[:, a], v[:, 1 - a]; x2, y2 = np.roll(x, -1), np.roll(y, -1)
        hit = (np.minimum(x, x2)[:, None] <= t) & (t <= np.maximum(x, x2)[:, None]) & (x != x2)[:, None]
        c = y[:, None] + (t - x[:, None]) / np.where(x == x2, 1, x2 - x)[:, None] * (y2 - y)[:, None]
        out += [np.where(hit, c, np.inf).min(0), np.where(hit, c, -np.inf).max(0)]
    return np.concatenate(out)


def signature(ps):
    """Per piece: outline and log box size in all 8 turned / mirrored positions, and its share of the kit area."""
    P, D = [], []
    for p in ps:
        v = np.array(p["vertices"], float); U = [w * (a, b) for w in (v, v[:, ::-1]) for a in (1, -1) for b in (1, -1)]
        P.append([outline(u) for u in U]); D.append([np.log(np.ptp(u, axis=0)) for u in U])
    a = np.array([area(p["vertices"]) * int(p["quantity"]) for p in ps]); return np.array(P), np.array(D), a / a.sum()


def similarity(A, B):
    """Share of the area with a partner in the other kit (the smaller of both shares). The box size may differ by 40 %: more than S to XL."""
    d = np.abs(A[0][:, None, :1] - B[0][None]).mean(-1); s = np.abs(A[1][:, None, :1] - B[1][None]).max(-1)
    ok = ((d < SHAPE_TOL) & (s < SIZE_TOL)).any(-1); return float(min(A[2] @ ok.any(1), B[2] @ ok.any(0)))


# ---- known orders: kits per size and the real size-to-size ratios
def kits(d):
    out = {}
    for p in d["pieces"]: out.setdefault(p["size"], []).append(p)
    return out


def grading_steps(known):
    """[(length ratio, width ratio)] per step between neighbouring sizes: mean over the pieces of the ratio of box sizes, weighted by box area."""
    out = []
    for d in known:
        k = kits(d); S = [s for s in SIZES if s in k]
        for s, t in zip(S, S[1:]):
            b = {p["id"]: np.ptp(np.array(p["vertices"]), axis=0) for p in k[t]}
            r = [(np.log(b[p["id"]] / e), e[0] * e[1]) for p in k[s] if p["id"] in b for e in [np.ptp(np.array(p["vertices"]), axis=0)]]
            if r: out.append(np.exp(np.average([x for x, _ in r], axis=0, weights=[w for _, w in r])))
    return np.array(out)


# ---- one order
def grade(ps, size, f):
    return [{"id": p["id"], "size": size, "quantity": int(p["quantity"]), "vertices": [[round(x * f[0], 3), round(y * f[1], 3)] for x, y in p["vertices"]]} for p in ps]


def shelf_length(ps, W):
    """Length of one set packed as boxes in columns: an upper bound that proves the set can be cut on a table of this length."""
    B = sorted((tuple(np.ptp(np.array(p["vertices"]), axis=0)) for p in ps for _ in range(int(p["quantity"]))), reverse=True); L = y = w = 0.0
    for a, b in B:
        if y + b > W: L += w; y = w = 0.0
        w = max(w, a); y += b
    return L + w


def split(total, k, rng):
    w = rng.uniform(.4, 1.6, k); q = np.maximum(3, np.round(total * w / w.sum())).astype(int); return [int(v) for v in q]


def deal(values, n, rng):
    """The values repeated to n entries in random order: the proportions are fixed, the combination with other properties is not."""
    return [values[i] for i in rng.permutation([i * len(values) // n for i in range(n)])]


def spread(n, rng): return (rng.permutation(n) + rng.random(n)) / n      # one draw in each of n equal parts of [0, 1]


def problems(d, mode, limits):
    """Reasons why an order cannot be used; empty = parses, simple polygons, fits the cloth and the table."""
    o = Order.parse(d); bad = []
    for p in d["pieces"]:
        g = Polygon(p["vertices"]); h = np.ptp(np.array(p["vertices"]), axis=0)[1]
        if not g.is_valid or g.area <= 0 or any(a == b for a, b in zip(p["vertices"], p["vertices"][1:] + p["vertices"][:1])): bad.append(f"{p['id']} {p['size']}: not a simple polygon")
        if h > o.W: bad.append(f"{p['id']} {p['size']}: higher than the cloth")
    Lm = limits.get("max_length")
    if Lm and any(shelf_length(ps, o.W) * 1.05 > Lm for ps in o.by_size.values()): bad.append("one set does not surely fit the table")
    if not bad:
        p = Planner(o, mode, limits, procs=1); p.precheck()                    # construction only: nothing is nested
        if not set(p.singles) <= p.cand_set: bad.append("a single set is no candidate")
    return bad


def generate(sources, known, n=20, seed=22):
    """sources: [(name, pieces)], known: finals inputs. Returns ([(file name, order dict, manifest entry)], source features)."""
    rng = np.random.default_rng(seed); F = np.array([features(ps) for _, ps in sources]); steps = grading_steps(known); lo, hi = steps.min(0), steps.max(0)
    # Latin hypercube over the RANGE of every feature (not over its ranks: these would mostly give average kits); each target takes the nearest usable kit
    R = (F - F.min(0)) / np.maximum(np.ptp(F, axis=0), 1e-9); T = np.array([spread(n, rng) for _ in FEATURES]).T
    k_sizes = deal([1, 1, 1, 2, 2, 2, 2, 2, 3, 3, 3, 3, 3, 4, 4, 4, 4, 4, 4, 4], n, rng)
    modes = deal(["free"] * 14 + ["per_set"] * 3 + ["one_way"] * 3, n, rng); kinds = deal([()] * 13 + [("max_length",)] * 3 + [("max_sets",)] * 2 + [("max_layers",), ("max_length", "max_layers")], n, rng)
    widths = 1300 + 500 * spread(n, rng); totals = 50 * 30 ** spread(n, rng); round5 = deal([True, False], n, rng)
    seen = [signature(ps) for d in known for ps in kits(d).values()]; used, out, dup = set(), [], 0
    for i in range(n):
        W = int(round(widths[i] / 10) * 10); k = k_sizes[i]; first = int(rng.integers(0, len(SIZES) - k + 1)); S = SIZES[first:first + k]
        st = rng.uniform(lo, hi, (3, 2)); cum = np.vstack([1 / st[0], [1, 1], st[1], st[1] * st[2]]); scale = {s: [round(float(v), 5) for v in cum[SIZES.index(s)]] for s in S}
        q = split(totals[i], k, rng); q = [max(5, 5 * round(v / 5)) for v in q] if round5[i] else q
        draw = {"max_length": rng.uniform(3, 8), "max_sets": int(rng.integers(2, 6)), "max_layers": int(rng.integers(20, 71))}
        for j in np.argsort(((R - T[i]) ** 2).sum(1), kind="stable"):
            if j in used: continue
            name, ps = sources[j]; sg = signature(ps)
            sim = max((similarity(sg, x) for x in seen), default=0.0)
            if sim >= SAME: dup += 1; continue
            d = {"W": W, "order": dict(zip(S, q)), "pieces": [p for s in S for p in grade(ps, s, scale[s])]}; limits = {}
            for kind in kinds[i]:
                if kind == "max_length":                                       # a table for 3-8 sets of the largest size at 85 %, so that the limit matters; never below the box packing + 5 %
                    big = d["pieces"][-len(ps):]; one = sum(area(p["vertices"]) * p["quantity"] for p in big) / W / .85
                    limits[kind] = int(math.ceil(max(draw[kind] * one, 1.06 * max(shelf_length([p for p in d["pieces"] if p["size"] == s], W) for s in S)) / 50) * 50)
                else: limits[kind] = draw[kind]
            if problems(d, modes[i], limits): continue
            used.add(j); seen.append(sg); break
        else: raise SystemExit(f"no usable source left for order {i + 1}")
        out.append((f"h{i + 1:02d}.json", d, {"source": name, "scale": scale, "W": W, "order": d["order"], "mode": modes[i], "limits": limits,
                                               "features": dict(zip(FEATURES, [int(F[j][0]), round(float(F[j][1]), 4), round(float(F[j][2]), 4)])), "piece_types": len(ps), "max_similarity": round(sim, 3), "skipped_as_duplicate": dup})); dup = 0
    return out, F


def dump(d): return (json.dumps(d, separators=(",", ":")) + "\n").encode()


def write(out_dir, orders, seed, steps):
    out_dir = Path(out_dir).resolve()
    if any((p / ".git").exists() for p in (out_dir, *out_dir.parents)): raise SystemExit("OUT_DIR is inside a git repository: official geometry must not be committed")
    out_dir.mkdir(parents=True, exist_ok=True); man = []
    for name, d, m in orders:
        b = dump(d); (out_dir / name).write_bytes(b); man.append({"file": name, **m, "sha256": hashlib.sha256(b).hexdigest()})
    head = {"seed": seed, "note": "Approximate grading: one length and one width factor per size for all pieces. Source taken as size M. Selected by geometry only.",
            "grading_step_range": {"length": [round(float(v), 4) for v in (steps[:, 0].min(), steps[:, 0].max())], "width": [round(float(v), 4) for v in (steps[:, 1].min(), steps[:, 1].max())]}}
    (out_dir / "manifest.json").write_bytes((json.dumps({**head, "orders": man}, indent=1) + "\n").encode())
    return man


if __name__ == "__main__":
    out_dir, src = sys.argv[1:3]; n, seed = int(sys.argv[3]) if len(sys.argv) > 3 else 20, int(sys.argv[4]) if len(sys.argv) > 4 else 22
    files = sorted(glob.glob(os.path.join(src, "set_*.json")))
    if not files: raise SystemExit(f"no set_*.json in {src}")
    known = [json.loads(p.read_text()) for p in sorted(DATA.glob("*.json"))]
    orders, F = generate([(os.path.basename(f)[:-5], json.load(open(f))["pieces"]) for f in files], known, n, seed); steps = grading_steps(known); man = write(out_dir, orders, seed, steps)
    K = np.array([features(kits(d)["M"]) for d in known]); H = np.array([[m["features"][f] for f in FEATURES] for m in man])
    print(f"{'min / 25 % / median / 75 % / max':34s}" + "".join(f"{f:>38s}" for f in FEATURES))
    for t, X in (("known orders, size M", K), (f"{len(F)} sources", F), ("held-out", H)): print(f"{t:34s}" + "".join(f"{'  '.join(f'{v:.3f}' for v in np.percentile(c, [0, 25, 50, 75, 100])):>38s}" for c in X.T))
    print("grading step between sizes, min-max: length %.4f-%.4f, width %.4f-%.4f" % (*[f(steps[:, 0]) for f in (min, max)], *[f(steps[:, 1]) for f in (min, max)]))
    print("held-out kits outside the known range:", ", ".join(f"{f} {int(((h < k.min()) | (h > k.max())).sum())}" for f, h, k in zip(FEATURES, H.T, K.T)))
    print(f"skipped as duplicates: {sum(m['skipped_as_duplicate'] for m in man)}; highest similarity kept {max(m['max_similarity'] for m in man):.2f} (limit {SAME})")
    for m in man:
        f = m["features"]; print(f"{m['file'][:-5]} {m['source']}  n={f['pieces']:2d} types={m['piece_types']:2d} conc={f['concavity']:.3f} m2={f['kit_m2']:.3f}  W={m['W']}  {m['mode']:8s}"
                                 f"{'/'.join(m['order'])} {'/'.join(map(str, m['order'].values()))} = {sum(m['order'].values())}  {m['limits'] or ''}")
