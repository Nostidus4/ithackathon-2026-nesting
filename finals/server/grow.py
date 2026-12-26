"""Grow runner: lay out the marker with its small pieces shrunk, then restore them to full size from that layout, so that the large
pieces find a global arrangement first (issue #81). Same interface as MarkerRun (run, stop, best, err); best is always a full-size layout.
"""
from __future__ import annotations
import copy, threading, time
from shapely.geometry import Polygon
from .core import MarkerRun, area

SMALL_SHARE = .05                       # a piece type holding less than this share of its size's kit area is "small"
# (scale of the small pieces, share of the time, explore fraction); the last stage is always scale 1
VARIANTS = {1: [(.75, .4, .45), (1., .6, .2)],
            2: [(.6, .35, .45), (.8, .1, .1), (.92, .1, .1), (1., .45, .2)]}
CONT_STAGES = [(.85, .2, .4), (1., .8, .4)]


def small_items(o, items):
    """Indices of item types whose total area is below SMALL_SHARE of the kit area of their size."""
    return {i for i, it in enumerate(items) if area(it.piece["vertices"]) * int(it.piece["quantity"]) < SMALL_SHARE * o.kit_area[it.size]}


def scaled(items, small, f):
    """Items with the small pieces scaled by f about their centroid (same indices, ids and demands)."""
    if f == 1: return items
    out = []
    for i, it in enumerate(items):
        if i not in small: out.append(it); continue
        c = Polygon(it.piece["vertices"]).centroid; j = copy.copy(it)
        j.piece = dict(it.piece, vertices=[[c.x + f * (x - c.x), c.y + f * (y - c.y)] for x, y in it.piece["vertices"]]); out.append(j)
    return out


def stretch(items, small, width, placed, f0, f1):
    """Warm start for the next stage: spread the layout along x in proportion to the area the small pieces gain, so that growing them
    does not start from deep overlaps. Pieces turned by 180 degrees (rotation about the origin) have a negated centroid."""
    if f1 <= f0: return {"strip_width": width + .05, "items": [(int(i), d, x, y) for i, d, x, y in placed]}
    ar = [area(it.piece["vertices"]) * len(it.slots) for it in items]; sm = sum(a for i, a in enumerate(ar) if i in small)
    g = 1 + 1.5 * sm * (f1 * f1 - f0 * f0) / max(sum(ar), 1e-9); out = []
    for i, d, x, y in placed:
        c = Polygon(items[int(i)].piece["vertices"]).centroid; cx = (c.x if round(abs(d)) % 360 == 0 else -c.x) + x
        out.append((int(i), d, x + (g - 1) * cx, y))
    return {"strip_width": width * g + 5, "items": out}


class GrowRun:
    """Runs the stages one after another inside `seconds`. A failed stage hands the remaining time to a plain run from the initial warm
    start, so the job is never wasted. stop() ends the current stage and prevents later ones."""

    def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=.5, warm=None, pinned=(), stages=None, variant=1):
        self.o, self.items, self.seconds, self.seed, self.workers, self.warm0, self.pinned = o, items, seconds, seed, workers, warm, pinned
        self.explore_frac = explore_frac; self.stages = stages or VARIANTS[variant]; self.small = small_items(o, items)
        self.best = None; self.err = ""; self.stopped = False; self.cur = None; self.trace = []; self.fell_back = False
        self.lock = threading.Lock()

    def _run(self, items, secs, seed, expl, warm, final):
        with self.lock:
            if self.stopped: return None
            r = self.cur = MarkerRun(self.o, items, secs, seed, self.workers, expl, warm, self.pinned)
        b = r.run((lambda r: setattr(self, "best", r.best)) if final else None)
        if r.err: self.err = r.err
        return b

    def run(self, on_improve=None):
        t0 = time.time(); warm = self.warm0; n = len(self.stages); stage_best = None
        for j, (f, w, e) in enumerate(self.stages):
            if self.stopped: return self.best
            last = j == n - 1
            if last and f != 1: f = 1.
            b = self._run(scaled(self.items, self.small, f), max(.5, self.seconds * w), self.seed * 101 + j, e, warm, last)
            if self.stopped: return self.best
            if b is None: stage_best = None; break
            self.trace.append((f, b[0]))
            if last: stage_best = b; break
            warm = stretch(self.items, self.small, b[0], b[1], f, self.stages[j + 1][0])
        if stage_best is None:                      # a growing stage failed: spend what is left on a normal run
            self.fell_back = True; left = max(.5, self.seconds - (time.time() - t0))
            self._run(self.items, left, self.seed * 101 + 97, self.explore_frac, self.warm0, True)
        return self.best

    def stop(self):
        with self.lock:
            self.stopped = True; r = self.cur
        if r: r.stop()
