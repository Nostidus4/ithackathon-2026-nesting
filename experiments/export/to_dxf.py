#!/usr/bin/env python3
"""Export a kas layout to ASCII DXF R12 (mm, sheet coordinates, origin bottom-left).

  to_dxf.py --instance inst.json --layout out.json --dxf out.dxf [--check]
  to_dxf.py --check-only --instance inst.json --layout out.json --dxf out.dxf

Layers: SHEET (sheet rectangle), PIECES (closed POLYLINE per polygon, CIRCLE per circle),
LABELS (TEXT "K<set_id>-<piece_id>" at the centroid). No dependencies.
DXF is in sheet coordinates: origin bottom-left, x along L, y along W, millimetres.
"""
import argparse, json, math, sys

FMT = "%.9f"


def load(inst_path, lay_path):
    inst = json.load(open(inst_path)); lay = json.load(open(lay_path))
    radius = {p["id"]: p["radius"] for p in inst["pieces"] if "radius" in p}
    items = []
    for pl in lay["placements"]:
        if "vertices" in pl:
            items.append(("poly", pl["set_id"], pl["piece_id"], [tuple(v) for v in pl["vertices"]]))
        else:
            items.append(("circle", pl["set_id"], pl["piece_id"], (tuple(pl["center"]), pl.get("radius", radius.get(pl["piece_id"])))))
    return inst, items


def centroid(vs):
    a = cx = cy = 0.0
    n = len(vs)
    for i in range(n):
        x0, y0 = vs[i]; x1, y1 = vs[(i + 1) % n]
        c = x0 * y1 - x1 * y0
        a += c; cx += (x0 + x1) * c; cy += (y0 + y1) * c
    if abs(a) < 1e-12:
        return (sum(v[0] for v in vs) / n, sum(v[1] for v in vs) / n)
    return (cx / (3 * a), cy / (3 * a))


def write_dxf(inst, items, path):
    L, W = float(inst["L"]), float(inst["W"])
    xs, ys = [0.0, L], [0.0, W]
    for k, sid, pid, g in items:
        if k == "poly":
            xs += [v[0] for v in g]; ys += [v[1] for v in g]
        else:
            (cx, cy), r = g; xs += [cx - r, cx + r]; ys += [cy - r, cy + r]
    o = []
    def e(code, val): o.append("%3d\n%s" % (code, val))
    def f(v): return FMT % v
    # HEADER
    e(0, "SECTION"); e(2, "HEADER")
    e(9, "$ACADVER"); e(1, "AC1009")
    e(9, "$INSUNITS"); e(70, 4)
    e(9, "$EXTMIN"); e(10, f(min(xs))); e(20, f(min(ys))); e(30, f(0))
    e(9, "$EXTMAX"); e(10, f(max(xs))); e(20, f(max(ys))); e(30, f(0))
    e(0, "ENDSEC")
    # TABLES
    layers = [("0", 7), ("SHEET", 1), ("PIECES", 5), ("LABELS", 3)]
    e(0, "SECTION"); e(2, "TABLES")
    e(0, "TABLE"); e(2, "LTYPE"); e(70, 1)
    e(0, "LTYPE"); e(2, "CONTINUOUS"); e(70, 0); e(3, "Solid line"); e(72, 65); e(73, 0); e(40, f(0))
    e(0, "ENDTAB")
    e(0, "TABLE"); e(2, "LAYER"); e(70, len(layers))
    for name, col in layers:
        e(0, "LAYER"); e(2, name); e(70, 0); e(62, col); e(6, "CONTINUOUS")
    e(0, "ENDTAB")
    e(0, "ENDSEC")
    # ENTITIES
    def polyline(layer, pts):
        e(0, "POLYLINE"); e(8, layer); e(66, 1); e(10, f(0)); e(20, f(0)); e(30, f(0)); e(70, 1)
        for x, y in pts:
            e(0, "VERTEX"); e(8, layer); e(10, f(x)); e(20, f(y)); e(30, f(0))
        e(0, "SEQEND"); e(8, layer)
    e(0, "SECTION"); e(2, "ENTITIES")
    polyline("SHEET", [(0, 0), (L, 0), (L, W), (0, W)])
    for k, sid, pid, g in items:
        label = "K%s-%s" % (sid, pid)
        if k == "poly":
            polyline("PIECES", g); c = centroid(g)
        else:
            (cx, cy), r = g
            e(0, "CIRCLE"); e(8, "PIECES"); e(10, f(cx)); e(20, f(cy)); e(30, f(0)); e(40, f(r)); c = (cx, cy)
        e(0, "TEXT"); e(8, "LABELS"); e(10, f(c[0])); e(20, f(c[1])); e(30, f(0)); e(40, f(12.0))
        e(1, label); e(72, 1); e(11, f(c[0])); e(21, f(c[1])); e(31, f(0))
    e(0, "ENDSEC"); e(0, "EOF")
    open(path, "w").write("\n".join(o) + "\n")


def parse_dxf(path):
    """Minimal reader: returns dict(header, polylines[(layer,pts,closed)], circles, texts)."""
    lines = open(path).read().split("\n")
    pairs = [(int(lines[i].strip()), lines[i + 1].strip()) for i in range(0, len(lines) - 1, 2) if lines[i].strip() != ""]
    res = {"insunits": None, "extmin": None, "extmax": None, "polylines": [], "circles": [], "texts": []}
    i, section, n = 0, None, len(pairs)
    cur = None; hdr = None
    while i < n:
        c, v = pairs[i]
        if c == 0 and v == "SECTION":
            section = pairs[i + 1][1]; i += 2; continue
        if c == 0 and v == "ENDSEC":
            section = None; i += 1; continue
        if section == "HEADER":
            if c == 9: hdr = v; hv = {}
            elif hdr:
                if hdr == "$INSUNITS" and c == 70: res["insunits"] = int(v)
                if hdr in ("$EXTMIN", "$EXTMAX"):
                    hv[c] = float(v)
                    if 20 in hv: res["extmin" if hdr == "$EXTMIN" else "extmax"] = (hv[10], hv[20])
            i += 1; continue
        if section == "ENTITIES" and c == 0:
            if v == "POLYLINE":
                i += 1; layer, flag = None, 0
                while pairs[i][0] != 0:
                    if pairs[i][0] == 8: layer = pairs[i][1]
                    if pairs[i][0] == 70: flag = int(pairs[i][1])
                    i += 1
                pts = []
                while pairs[i] == (0, "VERTEX"):
                    i += 1; x = y = None
                    while pairs[i][0] != 0:
                        if pairs[i][0] == 10: x = float(pairs[i][1])
                        if pairs[i][0] == 20: y = float(pairs[i][1])
                        i += 1
                    pts.append((x, y))
                assert pairs[i] == (0, "SEQEND"), "missing SEQEND"
                i += 1
                res["polylines"].append((layer, pts, bool(flag & 1)))
                continue
            if v in ("CIRCLE", "TEXT"):
                i += 1; d = {}
                while pairs[i][0] != 0:
                    d.setdefault(pairs[i][0], pairs[i][1]); i += 1
                if v == "CIRCLE": res["circles"].append((d[8], (float(d[10]), float(d[20])), float(d[40])))
                else: res["texts"].append((d[8], d[1], (float(d[10]), float(d[20]))))
                continue
        i += 1
    return res


def check(inst, items, dxf, tol=1e-6):
    r = parse_dxf(dxf)
    assert r["insunits"] == 4, "INSUNITS != 4"
    L, W = inst["L"], inst["W"]
    sheets = [p for p in r["polylines"] if p[0] == "SHEET"]
    assert len(sheets) == 1 and sheets[0][2] and len(sheets[0][1]) == 4
    assert sorted(sheets[0][1]) == sorted([(0, 0), (L, 0), (L, W), (0, W)]), "sheet rect mismatch"
    polys = [p for p in r["polylines"] if p[0] == "PIECES"]
    in_polys = [it for it in items if it[0] == "poly"]; in_circ = [it for it in items if it[0] == "circle"]
    assert len(polys) == len(in_polys), "polygon count %d != %d" % (len(polys), len(in_polys))
    assert len(r["circles"]) == len(in_circ), "circle count mismatch"
    assert len(r["texts"]) == len(items), "label count mismatch"
    maxerr = 0.0
    for (lay, pts, closed), it in zip(polys, in_polys):
        assert closed, "polyline not closed"
        assert len(pts) == len(it[3]), "vertex count mismatch"
        for a, b in zip(pts, it[3]):
            maxerr = max(maxerr, abs(a[0] - b[0]), abs(a[1] - b[1]))
    for (lay, c, rad), it in zip(r["circles"], in_circ):
        (cx, cy), rr = it[3]
        maxerr = max(maxerr, abs(c[0] - cx), abs(c[1] - cy), abs(rad - rr))
    for (lay, txt, _), it in zip(r["texts"], items):
        assert txt == "K%s-%s" % (it[1], it[2]), "label mismatch"
    assert maxerr <= tol, "max coordinate error %g > %g" % (maxerr, tol)
    return len(polys), len(r["circles"]), maxerr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--instance", required=True); ap.add_argument("--layout", required=True)
    ap.add_argument("--dxf", required=True); ap.add_argument("--check", action="store_true")
    ap.add_argument("--check-only", action="store_true")
    a = ap.parse_args()
    inst, items = load(a.instance, a.layout)
    if not a.check_only:
        write_dxf(inst, items, a.dxf)
    if a.check or a.check_only:
        np_, nc, err = check(inst, items, a.dxf)
        print("CHECK OK %s: %d polygons + %d circles, max |dxf-input| = %.3g mm" % (a.dxf, np_, nc, err))


if __name__ == "__main__":
    main()
