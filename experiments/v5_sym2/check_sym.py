"""V5-sym2: check that `blk --sym` blocks are centrally symmetric. usage: check_sym.py DIR  (reads DIR/blocks/*_sym.json)
Prints per block: max centroid mismatch (mm) and max angle mismatch (deg) between each piece and the mirror image of
its best same-type partner.  Aggregates only; no coordinates are written."""
import glob, json, math, os, sys
d = sys.argv[1]
worst = 0.0
for f in sorted(glob.glob(os.path.join(d, 'blocks', '*_sym.json'))):
    rows = json.load(open(f))
    n = len(rows)
    cx = sum(r[3] for r in rows) / n
    cy = sum(r[4] for r in rows) / n
    md = ma = 0.0
    used = set()
    for i, (_, t, th, x, y) in enumerate(rows):
        best = None
        for j, (_, t2, th2, x2, y2) in enumerate(rows):
            if j == i or t2 != t:
                continue
            dd = math.hypot(x2 - (2 * cx - x), y2 - (2 * cy - y))
            da = abs((th2 - th - math.pi + math.pi) % (2 * math.pi) - math.pi)
            if best is None or dd + da < best[0] + best[1]:
                best = (dd, da, j)
        md = max(md, best[0]); ma = max(ma, math.degrees(best[1])); used.add(best[2])
    worst = max(worst, md)
    print(f"{os.path.basename(f)}: pieces={n} partners={len(used)} max_centroid_mismatch={md:.4f} mm max_angle_mismatch={ma:.4f} deg")
print(f"worst centroid mismatch over all blocks: {worst:.4f} mm")
