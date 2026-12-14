#!/usr/bin/env python
"""Deterministic generator of the circle QUALITY benchmark (measurement only, NOT for tuning).

Polygons are copied READ-ONLY from data/official_repo/train/set_XXXXXX.json (source set cited per
instance in manifest.json).  Circles are synthetic: integer radii in a regime, quantities chosen so
the circle share of kit AREA approximates the target (actual share is recorded in the manifest).
Run:  python data/synthetic_circles/generate.py   (idempotent; seed fixed)
"""
import json, math, os, random
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
TRAIN = os.path.join(HERE, "..", "official_repo", "train")
L, W = 6000, 1500
SEED = 20261214
REG = {"small": (20, 60), "medium": (60, 200), "large": (200, 700), "mixed": (20, 700)}

# name, share, regime, #circle types, #circle pieces total, target UB (polygon source selection, or circle kit area for 100%)
SPEC = [
    ("c00_ctrl_a", 0.0, None, 0, 0, 35),
    ("c00_ctrl_b", 0.0, None, 0, 0, 12),
    ("c10_small", 0.10, "small", 2, 6, 30),
    ("c10_medium", 0.10, "medium", 2, 4, 18),
    ("c10_large", 0.10, "large", 1, 1, 10),
    ("c10_mixed", 0.10, "mixed", 3, 6, 20),
    ("c30_small", 0.30, "small", 3, 12, 30),
    ("c30_medium", 0.30, "medium", 2, 5, 20),
    ("c30_large", 0.30, "large", 1, 2, 11),
    ("c30_mixed", 0.30, "mixed", 3, 7, 22),
    ("c60_small", 0.60, "small", 3, 14, 40),
    ("c60_medium", 0.60, "medium", 3, 6, 25),
    ("c60_large", 0.60, "large", 2, 3, 12),
    ("c60_mixed", 0.60, "mixed", 4, 8, 25),
    ("c100_small", 1.0, "small", 4, 36, 45),
    ("c100_medium", 1.0, "medium", 3, 16, 22),
    ("c100_large", 1.0, "large", 3, 6, 6),
    ("c100_mixed", 1.0, "mixed", 4, 14, 10),
    ("c100_small_b", 1.0, "small", 2, 24, 30),
    ("c100_medium_b", 1.0, "medium", 2, 9, 15),
]


def poly_area(v):
    v = np.asarray(v); x, y = v[:, 0], v[:, 1]
    return abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1))) / 2


def load_sources():
    out = []
    for fn in sorted(os.listdir(TRAIN)):
        if not fn.endswith(".json"):
            continue
        d = json.load(open(os.path.join(TRAIN, fn)))
        if d["L"] != L or d["W"] != W or any("vertices" not in p for p in d["pieces"]):
            continue
        n = sum(p["quantity"] for p in d["pieces"])
        A = sum(p["quantity"] * poly_area(p["vertices"]) for p in d["pieces"])
        ok = all(min(np.ptp(np.array(p["vertices"])[:, 0]), np.ptp(np.array(p["vertices"])[:, 1])) <= 1400
                 for p in d["pieces"])
        out.append((fn[:-5], d, n, A, ok))
    return out


def main():
    rng = random.Random(SEED)
    src = load_sources()
    manifest, used = [], set()
    for name, share, regime, nt, nc, ubt in SPEC:
        pieces, src_name, A_poly, npoly = [], None, 0.0, 0
        if share < 1.0:
            cand = [s for s in src if s[4] and 8 <= s[2] <= 40 - nc and s[0] not in used]
            cand.sort(key=lambda s: (abs(int(L * W / s[3]) - ubt), s[0]))
            sname, d, npoly, A_poly, _ = cand[0]
            used.add(sname); src_name = sname
            pieces = [dict(p) for p in d["pieces"]]
        circ = []
        if share > 0:
            lo, hi = REG[regime]
            # relative radii (log-uniform), quantities summing to nc (>=1 each)
            rel = [math.exp(rng.uniform(math.log(lo), math.log(hi))) for _ in range(nt)]
            qs = [1] * nt
            for _ in range(nc - nt):
                qs[rng.randrange(nt)] += 1
            if share < 1.0:
                Ac = share / (1 - share) * A_poly
                s = math.sqrt(Ac / sum(q * math.pi * r * r for q, r in zip(qs, rel)))
            else:   # 100% circles: ubt = target area UB of the kit
                s = math.sqrt(L * W / ubt / sum(q * math.pi * r * r for q, r in zip(qs, rel)))
            rs = [min(hi, max(lo, int(round(r * s)))) for r in rel]
            rs = [min(r, 740) for r in rs]
            circ = [{"id": f"C{i+1}", "quantity": q, "radius": r} for i, (q, r) in enumerate(zip(qs, rs))]
        allp = pieces + circ
        A_c = sum(c["quantity"] * math.pi * c["radius"] ** 2 for c in circ)
        A = A_poly + A_c
        inst = {"L": L, "W": W, "pieces": allp}
        json.dump(inst, open(os.path.join(HERE, name + ".json"), "w"), separators=(",", ":"))
        manifest.append(dict(name=name, target_share=share, regime=regime, source_set=src_name,
                             circle_types=[(c["radius"], c["quantity"]) for c in circ],
                             n_poly_pieces=npoly, n_circle_pieces=sum(c["quantity"] for c in circ),
                             pieces_per_kit=npoly + sum(c["quantity"] for c in circ),
                             actual_circle_area_share=round(A_c / A, 4), A_kit=A, UB_area=int(L * W // A)))
    json.dump(manifest, open(os.path.join(HERE, "manifest.json"), "w"), indent=1)
    for m in manifest:
        print(m["name"], m["source_set"], m["actual_circle_area_share"], m["pieces_per_kit"], m["UB_area"], m["circle_types"])


if __name__ == "__main__":
    main()
