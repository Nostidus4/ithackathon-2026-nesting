"""Synthetic orders for training the utilisation prior: python experiments/gen_instances.py OUT_DIR [OFFICIAL_DIR]
Three families (all seeded): (a) a single-size garment kit graded into 4 sizes, (b) a real kit scaled, (c) a real kit with pieces
removed / added from another kit. Cloth widths vary. Only geometry is stored; the order quantities are irrelevant for the label."""
import json, glob, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from server.core import area

OUT = sys.argv[1]; OFF = sys.argv[2] if len(sys.argv) > 2 else None
R = random.Random(20261226); os.makedirs(OUT, exist_ok=True)
SIZES = ["S", "M", "L", "XL"]
real = {os.path.basename(f)[:-5]: json.load(open(f)) for f in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "../data/*.json")))}
real = {k: v for k, v in real.items() if len(v["order"]) == 4}
off = [json.load(open(f)) for f in sorted(glob.glob(OFF + "/*.json"))] if OFF else []


def sc(pieces, f): return [dict(p, vertices=[[round(x * f, 3), round(y * f, 3)] for x, y in p["vertices"]]) for p in pieces]
def kit_area(ps): return sum(area(p["vertices"]) * int(p["quantity"]) for p in ps)
def height(ps): return max(max(y for _, y in p["vertices"]) - min(y for _, y in p["vertices"]) for p in ps)
def width_choice(): return R.choices([1500, 1390, 1600, 1800, 1200], [.6, .1, .12, .1, .08])[0]
def rand_order(): return {s: R.randint(8, 40) * 10 for s in SIZES}


def finish(name, W, sizes_pieces):
    pcs = [dict(p, size=s) for s in SIZES for p in sizes_pieces[s]]
    if max(height(sizes_pieces[s]) for s in SIZES) > 0.97 * W: return False
    json.dump({"W": W, "order": rand_order(), "pieces": pcs}, open(f"{OUT}/{name}.json", "w")); return True


def graded(base, g):
    step = [-g * R.uniform(.8, 1.2), 0, g * R.uniform(.8, 1.2), g * R.uniform(1.9, 2.4)]
    return {s: sc(base, 1 + d) for s, d in zip(SIZES, step)}


n = 0; SRC = {}   # instance -> real order it was derived from (for hold-out training)
for i in range(150 if off else 0):                                   # (a) graded official kits
    d = R.choice(off); target = R.uniform(.5, 1.7) * 1e6; f = (target / kit_area(d["pieces"])) ** .5; W = width_choice()
    base = sc(d["pieces"], f); n += finish(f"a{i:03d}", W, graded(base, R.uniform(.03, .08)))
for i in range(60):                                                  # (b) real kits rescaled
    k = R.choice(sorted(real)); d = real[k]; f = R.uniform(.8, 1.2); W = width_choice(); SRC[f"b{i:03d}"] = k
    n += finish(f"b{i:03d}", W, {s: sc([p for p in d["pieces"] if p["size"] == s], f) for s in SIZES})
for i in range(60):                                                  # (c) real kits with pieces dropped / added
    k = R.choice(sorted(real)); d = real[k]; f = R.uniform(.85, 1.15); W = width_choice(); donor = R.choice(off or list(real.values())); SRC[f"c{i:03d}"] = k
    ids = sorted({p["id"] for p in d["pieces"]}); drop = set(R.sample(ids, R.randint(0, max(0, len(ids) // 4)))); base = {}
    extra = R.sample(donor["pieces"], R.randint(0, 5)) if off else []
    ef = (kit_area([p for p in d["pieces"] if p["size"] == "M"]) / max(1, kit_area(donor["pieces"])) * R.uniform(.05, .3)) ** .5 if off else 1
    g = R.uniform(.03, .07); step = [-g, 0, g, 2.1 * g]
    for s, dd in zip(SIZES, step):
        keep = [p for p in d["pieces"] if p["size"] == s and p["id"] not in drop]
        base[s] = sc(keep, f) + [dict(p, id=f"x{j}") for j, p in enumerate(sc(extra, ef * (1 + dd)))]
    n += finish(f"c{i:03d}", W, base)
json.dump(SRC, open(os.environ.get("SOURCES", OUT + "_sources.json"), "w"))
print("instances written:", n, "->", OUT)
