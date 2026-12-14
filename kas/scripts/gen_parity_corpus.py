#!/usr/bin/env python3
"""Build the validator parity corpus (GATE 1) and the expected verdicts.

Usage (repo root):  PYTHONPATH=src .venv/bin/python kas/scripts/gen_parity_corpus.py [--jobs 4] [--no-oracle]
Writes kas/tests/fixtures/parity/{corpus/*.json, manifest.json}.
manifest entry: {id, group, instance, output, py:{valid,n,min_gap,codes,n_errors}, oracle:{valid,n,codes}}
Python = src/nesting/validate.py method="exact"; oracle = node worker (src/nesting/oracle.py).
"""
import argparse, copy, glob, json, math, os, random, re, sys
from multiprocessing import Pool

import numpy as np
import shapely
from shapely.ops import nearest_points

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src"))
from nesting.instance import load_instance, instance_from_dict  # noqa: E402
from nesting.validate import validate  # noqa: E402
from nesting.solution import format_output  # noqa: E402

OUTDIR = os.path.join(ROOT, "kas", "tests", "fixtures", "parity")
SETRE = re.compile(r"set_\d{6}")
TRAIN = os.path.join(ROOT, "data", "official_repo", "train")


def inst_path(p):
    m = SETRE.search(p)
    return os.path.join(TRAIN, m.group(0) + ".json") if m else None


def load_out(p):
    try:
        d = json.load(open(p))
    except Exception:
        return None
    if isinstance(d, dict) and isinstance(d.get("placements"), list) and d["placements"] and "vertices" in d["placements"][0]:
        return d
    return None


def source_layouts():
    pats = [
        ("S2", "results/bench/h3e/final_S2/set_*.json"),
        ("p3rep", "results/bench/h3_p3_repaired/set_*/solution_ours.json"),
        ("p3", "results/bench/h3/p3/set_*/solution_ours.json"),
        ("rot", "results/bench/h3f/final_rot/set_*.json"),
        ("rotwarm", "results/bench/h3f/final_rotwarm/set_*.json"),
        ("rotfresh", "results/bench/h3f/final_rotfresh/set_*.json"),
        ("h1best", "results/bench/hybrid_h1_best/set_*.json"),
        ("h1shr", "results/bench/hybrid_h1_shrink/set_*.json"),
        ("h3dt1", "results/bench/h3d_t1/set_*.json"),
    ]
    out = []
    for tag, pat in pats:
        for p in sorted(glob.glob(os.path.join(ROOT, pat))):
            ip = inst_path(p)
            d = load_out(p)
            if ip and os.path.exists(ip) and d is not None:
                out.append((tag, p, ip, d))
    return out


def rnd(d, dec=10):
    for it in d["placements"]:
        if "vertices" in it:
            it["vertices"] = [[round(float(a), dec), round(float(b), dec)] for a, b in it["vertices"]]
    return d


def polys(d):
    return [shapely.Polygon(np.asarray(it["vertices"])) if "vertices" in it else None for it in d["placements"]]


def shift(it, dx, dy):
    it["vertices"] = [[a + dx, b + dy] for a, b in it["vertices"]]


def neighbour_pair(d, rng):
    """pick a (i,j) with small distance via a quick STRtree"""
    P = polys(d)
    tree = shapely.STRtree(P)
    idx = list(range(len(P)))
    rng.shuffle(idx)
    for i in idx[:40]:
        near = tree.query(shapely.box(*P[i].bounds).buffer(3.0))
        cand = [j for j in near if j != i and P[i].distance(P[j]) < 3.0]
        if cand:
            j = min(cand, key=lambda j: P[i].distance(P[j]))
            return i, j, P
    return None


def mutate_gap(d, target, rng):
    r = neighbour_pair(d, rng)
    if r is None:
        return None
    i, j, P = r
    pi, pj = nearest_points(P[i], P[j])
    dist = P[i].distance(P[j])
    if dist == 0:
        return None
    ux, uy = (pj.x - pi.x) / dist, (pj.y - pi.y) / dist
    s = dist - target  # move j toward i by s
    d2 = copy.deepcopy(d)
    shift(d2["placements"][j], -ux * s, -uy * s)
    return rnd(d2)


def mutate_oob(d, side, amt):
    d2 = copy.deepcopy(d)
    its = d2["placements"]
    if side == "left":
        k = min(range(len(its)), key=lambda k: min(v[0] for v in its[k]["vertices"]))
        mn = min(v[0] for v in its[k]["vertices"])
        shift(its[k], -mn - amt, 0)
    else:
        k = min(range(len(its)), key=lambda k: min(v[1] for v in its[k]["vertices"]))
        mn = min(v[1] for v in its[k]["vertices"])
        shift(its[k], 0, -mn - amt)
    return rnd(d2)


def structural(d, kind, rng):
    d2 = copy.deepcopy(d)
    its = d2["placements"]
    k = rng.randrange(len(its))
    if kind == "drop":
        its.pop(k)
    elif kind == "dup":
        its.append(copy.deepcopy(its[k]))
    elif kind == "unknown":
        its[k]["piece_id"] = "NOPE"
    elif kind == "dropvert":
        its[k]["vertices"] = its[k]["vertices"][:-1]
    elif kind == "noise":
        its[k]["vertices"][0][0] += 2e-6
    elif kind == "setfloat":
        its[k]["set_id"] = 1.5
    elif kind == "nan":
        its[k]["vertices"][0][0] = float("nan")
    elif kind == "mirror":
        c = its[k]["vertices"]
        cx = sum(v[0] for v in c) / len(c)
        its[k]["vertices"] = [[2 * cx - v[0], v[1]] for v in c]
    elif kind == "nokey":
        del its[k]["piece_id"]
    elif kind == "noplacements":
        d2 = {"foo": 1}
    return d2


def synthetic(rng, idx):
    """small instance with circles; returns (inst_dict, out_dict, tag)"""
    L, W = 60.0, 30.0
    pieces = [
        {"id": "c1", "quantity": 1, "radius": 5.0},
        {"id": "sq", "quantity": 1, "vertices": [[0, 0], [8, 0], [8, 8], [0, 8]]},
        {"id": "tri", "quantity": 1, "vertices": [[0, 0], [10, 0], [0, 6]]},
    ]
    g = rng.choice([1.0000001, 0.9999991, 1.0, 0.9999995, 1.000002, 0.99999, 1.5, 0.5])
    inst = instance_from_dict({"L": L, "W": W, "pieces": pieces})
    pl = []
    # circle at (5.0,5.0) ; square right of it, triangle above with chosen gap to circle/square
    cx, cy = 5.0 + 0.0, 5.0
    pl.append({"set_id": 1, "piece_id": "c1", "center": [cx, cy]})
    sx = cx + 5.0 + g  # square left edge x so horizontal gap to circle = g
    pl.append({"set_id": 1, "piece_id": "sq", "vertices": [[sx, 0.0], [sx + 8, 0.0], [sx + 8, 8.0], [sx, 8.0]]})
    ty = cy + 5.0 + g
    ang = rng.choice([0.0, 0.3, math.pi / 2])
    tri = np.array([[0, 0], [10, 0], [0, 6.0]])
    c, s = math.cos(ang), math.sin(ang)
    tri = tri @ np.array([[c, s], [-s, c]])
    tri[:, 0] += 2 - tri[:, 0].min()
    tri[:, 1] += ty - tri[:, 1].min()
    pl.append({"set_id": 1, "piece_id": "tri", "vertices": tri.tolist()})
    if idx % 3 == 0:  # second kit far away, maybe overlapping the first circle
        ox = rng.choice([30.0, 5.0])
        pl.append({"set_id": 2, "piece_id": "c1", "center": [ox + 5, 20.0]})
        pl.append({"set_id": 2, "piece_id": "sq", "vertices": [[ox + 15, 18.0], [ox + 23, 18.0], [ox + 23, 26.0], [ox + 15, 26.0]]})
        pl.append({"set_id": 2, "piece_id": "tri", "vertices": [[45, 2], [55, 2], [45, 8]]})
    out = rnd({"placements": pl})
    return {"L": L, "W": W, "pieces": pieces}, out


def write_json(path, d):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(d, f, separators=(",", ":"))


def eval_py(args):
    ip, op = args
    inst = load_instance(ip)
    r = validate(inst, op, method="exact")
    return dict(valid=r["valid"], n=r["n"], min_gap=r["min_gap_found"], codes=r["error_codes"], n_errors=r["n_errors"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--no-oracle", action="store_true")
    ap.add_argument("--max-base", type=int, default=140)
    a = ap.parse_args()
    rng = random.Random(12345)
    corpus = os.path.join(OUTDIR, "corpus")
    os.makedirs(corpus, exist_ok=True)
    entries = []

    def add(group, name, ip, d):
        p = os.path.join(corpus, name + ".json")
        write_json(p, d)
        entries.append(dict(id=name, group=group, instance=os.path.relpath(ip, ROOT), output=os.path.relpath(p, ROOT)))

    src = source_layouts()
    seen = set()
    base = []
    for tag, p, ip, d in src:
        key = (tag, os.path.relpath(p, ROOT))
        if key in seen:
            continue
        seen.add(key)
        base.append((tag, p, ip, d))
    rng.shuffle(base)
    base = base[: a.max_base]
    print("base layouts:", len(base))
    for n, (tag, p, ip, d) in enumerate(base):
        add("valid_src", f"base_{n:03d}_{tag}_{SETRE.search(p).group(0)}", ip, d)
    # mutations on 14 base layouts
    mut_src = [b for b in base if len(b[3]["placements"]) < 900][:14]
    for n, (tag, p, ip, d) in enumerate(mut_src):
        sid = SETRE.search(p).group(0)
        for tname, tgt in [("pass5e7", 1 - 0.5e-6), ("fail2e6", 1 - 2e-6), ("touch", 0.0), ("overlap", -1.0)]:
            m = mutate_gap(d, tgt, rng)
            if m is not None:
                add("near_threshold", f"mut{n:02d}_gap_{tname}_{sid}", ip, m)
        add("near_threshold", f"mut{n:02d}_oob_left_pass_{sid}", ip, mutate_oob(d, "left", 0.5e-6))
        add("near_threshold", f"mut{n:02d}_oob_left_fail_{sid}", ip, mutate_oob(d, "left", 2e-6))
        add("near_threshold", f"mut{n:02d}_oob_bot_fail_{sid}", ip, mutate_oob(d, "bot", 2e-6))
        for kind in ["drop", "dup", "unknown", "dropvert", "noise", "setfloat", "nan", "mirror", "nokey"]:
            if (n + len(kind)) % 3 == 0 or n < 5:
                add("structural", f"mut{n:02d}_{kind}_{sid}", ip, structural(d, kind, rng))
    d0 = mut_src[0]
    add("structural", "mut_noplacements", d0[2], structural(d0[3], "noplacements", rng))
    # synthetic with circles
    for i in range(18):
        idict, out = synthetic(rng, i)
        ip = os.path.join(OUTDIR, "synth", f"synth_{i:02d}.json")
        os.makedirs(os.path.dirname(ip), exist_ok=True)
        json.dump(idict, open(ip, "w"))
        add("synthetic", f"synth_{i:02d}", ip, out)
    print("entries:", len(entries))
    # python expected
    with Pool(a.jobs) as pool:
        res = pool.map(eval_py, [(os.path.join(ROOT, e["instance"]), os.path.join(ROOT, e["output"])) for e in entries], chunksize=1)
    for e, r in zip(entries, res):
        e["py"] = r
    if not a.no_oracle:
        from nesting.oracle import oracle_check_many
        insts = {}
        B = 20
        for s in range(0, len(entries), B):
            chunk = entries[s:s + B]
            items = []
            for e in chunk:
                ipath = os.path.join(ROOT, e["instance"])
                inst = insts.setdefault(ipath, load_instance(ipath))
                items.append((inst, json.load(open(os.path.join(ROOT, e["output"])))))
            for e, r in zip(chunk, oracle_check_many(items)):
                e["oracle"] = dict(valid=r["valid"], n=r["n"], codes=r.get("codes"))
    json.dump(entries, open(os.path.join(OUTDIR, "manifest.json"), "w"), indent=0)
    from collections import Counter
    print(Counter((e["group"], e["py"]["valid"]) for e in entries))


if __name__ == "__main__":
    main()
