"""Core model for the cutting-plan problem: input parsing, engine instance building, independent validation."""
from __future__ import annotations
import json, math, os, subprocess, tempfile
from dataclasses import dataclass, field
from pathlib import Path
import numpy as np

SIZES = ["S", "M", "L", "XL"]
MODES = ("one_way", "per_set", "free")
ROOT = Path(__file__).resolve().parents[1]
# Fewer circles per piece in the engine's overlap measure: more moves per second, +0.47 points on whole orders (issue #72).
os.environ.setdefault("KAS_POLES", "32:0,8:0.8,4:0.9")
ENGINE = os.environ.get("ENGINE_BIN", str(ROOT / "engine/target/release/marker"))


def area(v):
    return abs(sum(v[i][0] * v[(i + 1) % len(v)][1] - v[(i + 1) % len(v)][0] * v[i][1] for i in range(len(v)))) / 2


@dataclass
class Order:
    W: float
    order: dict          # size -> int (only sizes > 0)
    pieces: list         # raw piece dicts
    name: str = ""
    by_size: dict = field(default_factory=dict)
    kit_area: dict = field(default_factory=dict)

    @staticmethod
    def parse(d: dict, name="") -> "Order":
        W = float(d["W"])
        order = {s: int(q) for s, q in d["order"].items() if int(q) > 0}
        if not order: raise ValueError("Đơn hàng trống")
        o = Order(W, order, d["pieces"], name)
        for s in order:
            o.by_size[s] = [p for p in d["pieces"] if p["size"] == s and int(p["quantity"]) > 0]
            if not o.by_size[s]: raise ValueError(f"Cỡ {s} có trong đơn hàng nhưng không có rập")
            o.kit_area[s] = sum(area(p["vertices"]) * int(p["quantity"]) for p in o.by_size[s])
        return o

    @property
    def sizes(self):
        return sorted(self.order, key=lambda s: SIZES.index(s) if s in SIZES else 99)


def rot(v, deg):
    return [[-x, -y] for x, y in v] if deg == 180 else [[x, y] for x, y in v]


@dataclass
class Item:
    """One engine item type. `slots` lists the set_id of each copy, so demand = len(slots)."""
    size: str
    piece: dict
    angles: list
    slots: list


def build_items(o: Order, counts: dict, mode: str, flips: dict | None = None, piece_rot: dict | None = None):
    """counts: size->sets. flips: size->number of sets turned 180° (per_set mode; the last ones of each size).
    piece_rot: (size,id)->0|180 fixed by the user (free mode)."""
    items, sid = [], 0
    for s in o.sizes:
        n = counts.get(s, 0)
        if not n: continue
        ids = list(range(sid + 1, sid + n + 1)); sid += n
        f = (flips or {}).get(s, 0) if mode == "per_set" else 0
        for p in o.by_size[s]:
            q = int(p["quantity"])
            if mode == "free":
                fixed = (piece_rot or {}).get((s, p["id"]))
                items.append(Item(s, p, [0.0, 180.0] if fixed is None else [float(fixed)], [i for i in ids for _ in range(q)]))
            else:
                if n - f: items.append(Item(s, p, [0.0], [i for i in ids[:n - f] for _ in range(q)]))
                if f: items.append(Item(s, p, [180.0], [i for i in ids[n - f:] for _ in range(q)]))
    return items


def engine_instance(o: Order, items):
    return {"name": "m", "strip_height": o.W, "items": [
        {"id": i, "demand": len(it.slots), "orientation": {"rotation": {"mode": "discrete", "angles": it.angles}},
         "shape": {"type": "simple_polygon", "data": it.piece["vertices"]}, "min_quality": None} for i, it in enumerate(items)]}


class MarkerRun:
    """One engine process. `best` = (length, placed) is updated live by run(); stop() ends it early, keeping `best`."""

    def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=0.5, warm=None, pinned=()):
        self.job = {"instance": engine_instance(o, items), "seed": seed, "workers": workers, "explore": seconds * explore_frac,
                    "compress": seconds * (1 - explore_frac), "warm": warm, "pinned": list(pinned)}
        self.best = None; self.proc = None; self.stopped = False; self.trace = []; self.err = ""

    def run(self, on_improve=None):
        self.proc = subprocess.Popen(["nice", "-n", "5", ENGINE], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            if self.stopped: self.proc.kill()
            self.proc.stdin.write(json.dumps(self.job)); self.proc.stdin.close()
        except BrokenPipeError:
            pass
        for line in self.proc.stdout:
            try: d = json.loads(line)
            except ValueError: continue               # line cut by a kill
            self.best = (d["w"], [tuple(x) for x in d["items"]]); self.trace.append((d["t"], d["w"]))
            if on_improve: on_improve(self)
        self.err = self.proc.stderr.read()[-2000:]
        self.proc.wait(); self.proc.stdout.close(); self.proc.stderr.close()
        return self.best

    def stop(self):
        self.stopped = True
        if self.proc and self.proc.poll() is None: self.proc.kill()


def to_placements(items, placed, marker_id=1, shift=True):
    """Exact f64 placements in the exam's output format (+ rotation); the layout is shifted so that min x = 0."""
    out, cnt = [], {}
    for i, deg, tx, ty in placed:
        it = items[int(i)]; deg = int(round(deg)) % 360
        k = cnt.get(i, 0); cnt[i] = k + 1
        out.append({"marker_id": marker_id, "set_id": it.slots[k], "size": it.size, "piece_id": it.piece["id"], "rotation": deg,
                    "vertices": [[x + tx, y + ty] for x, y in rot(it.piece["vertices"], deg)]})
    x0 = min(x for q in out for x, _ in q["vertices"]) if shift else 0.0
    for q in out: q["vertices"] = [[round(x - x0, 6), round(y, 6)] for x, y in q["vertices"]]
    return out


def length(pl): return max(x for q in pl for x, _ in q["vertices"])


def max_overlap(pl, W):
    """(max penetration depth in mm, max outside-of-cloth in mm). Depth: the larger of 2 * overlap area / perimeter (long flat overlaps)
    and the depth of the corners of the overlap inside either piece (sharp tips), as in validate.py."""
    from shapely import STRtree, distance, get_coordinates, points
    from shapely.geometry import Polygon
    P = [Polygon(q["vertices"]) for q in pl]
    P = [g if g.is_valid else g.buffer(0) for g in P]
    t = STRtree(P); worst = 0.0
    a, b = t.query(P, predicate="intersects")
    for i, j in zip(a, b):
        if i < j:
            x = P[i].intersection(P[j])
            if x.area > 0:
                worst = max(worst, 2 * x.area / x.length)
                tips = points(get_coordinates(x))                                          # sharp tips: small area, but deep
                worst = max(worst, max(max(u, v) for u, v in zip(distance(tips, P[i].exterior), distance(tips, P[j].exterior))))
    out = max(max(-min(y for _, y in q["vertices"]), max(y for _, y in q["vertices"]) - W, -min(x for x, _ in q["vertices"])) for q in pl)
    return worst, out


def edge_profile(polys, W, side, step=4.0):
    """Per horizontal band: rightmost (side=+1) or leftmost (side=-1) x of the layout. Conservative (band-wise extreme)."""
    m = int(math.ceil(W / step)) + 1; out = np.full(m, -np.inf)
    for v in polys:
        for (x1, y1), (x2, y2) in zip(v, v[1:] + v[:1]):
            if y1 > y2: x1, y1, x2, y2 = x2, y2, x1, y1
            i0, i1 = max(0, int(y1 // step)), min(m - 1, int(y2 // step))
            i = np.arange(i0, i1 + 1)
            if y2 - y1 < 1e-9: xs = np.full(len(i), max(side * x1, side * x2))
            else:
                a = x1 + (x2 - x1) * np.clip((i * step - y1) / (y2 - y1), 0, 1); b = x1 + (x2 - x1) * np.clip(((i + 1) * step - y1) / (y2 - y1), 0, 1)
                xs = np.maximum(side * a, side * b)
            out[i0:i1 + 1] = np.maximum(out[i0:i1 + 1], xs)
    return out
