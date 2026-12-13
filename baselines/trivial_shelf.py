"""Trivial sanity solver: bounding-box shelf packing, no rotation, whole sets while they fit."""
import numpy as np

from nesting import Solution

SPACING = 1.001  # bbox gap > 1 => polygon distance >= 1.001


def solve(inst, time_limit_s, seed):
    sol = Solution()
    x = y = rowh = 0.0
    set_id = 0
    done = False
    while not done:
        placed = []
        cx, cy, ch = x, y, rowh
        for t in inst.pieces:
            minx, miny, maxx, maxy = t.bbox
            w, h = maxx - minx, maxy - miny
            for _ in range(t.quantity):
                if cx + w > inst.L:
                    cx, cy, ch = 0.0, cy + ch + SPACING, 0.0
                if cy + h > inst.W or w > inst.L:
                    done = True
                    break
                # bbox min corner at (cx,cy): T = (cx,cy) + (G - bbox_min)
                placed.append((t.index, cx + (t.centroid[0] - minx), cy + (t.centroid[1] - miny)))
                cx += w + SPACING
                ch = max(ch, h)
            if done:
                break
        if done:
            break
        set_id += 1
        for ti, tx, ty in placed:
            sol.add(set_id, ti, 0.0, tx, ty)
        x, y, rowh = cx, cy, ch
    return sol
