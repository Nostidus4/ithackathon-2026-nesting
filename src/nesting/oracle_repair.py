"""Work around the demo checker's segment-intersection false positive.

Bug (layoutAnalysis.worker, function ft): after the bbox test, cross m = r*f - c*o; if |m| <= 1e-12
(parallel) it takes the "collinear" branch X(...), which only tests bbox containment of endpoints
and NOT that the segments lie on one line.  Two separated parallel slanted edges with overlapping
bboxes are therefore "intersecting" => GAP_VIOLATION.  It triggers for copies of one piece at equal
rotation or exactly 180 deg apart.

Fix: rotate pieces about their area centroid by a tiny angle (|d| ~ 1e-8 rad) so no two nearby
pieces have exactly parallel edges.  Displacement <= R*d ~ 3e-6 mm (R<=300) << gap margin.

API
  repair(inst, out_json, max_rounds=5, seed=0) -> (out_fixed, report)
  preventive_jitter(inst, solution, ...)        -> same type as `solution` (output dict or Solution)
  parse_flagged_pairs(messages)                 -> [(i, j), ...]   indices into out["placements"]
"""
from __future__ import annotations

import copy
import math
import re
from typing import List, Tuple

import numpy as np

from .instance import Instance
from .oracle import oracle_check_many
from .solution import Placement, Solution, materialise
from .validate import recover_placements, validate

DELTA_UNIT = 1e-8
_IDX = re.compile(r"#(\d+)")


def parse_flagged_pairs(messages) -> List[Tuple[int, ...]]:
    """'... #i ... #j ...' -> (i, j) per message (1-tuple if only one index)."""
    out = []
    for m in messages:
        idx = tuple(int(x) for x in _IDX.findall(m))
        if idx:
            out.append(idx[:2])
    return out


def _delta(n: int) -> float:
    """n-th distinct rotation (n>=1): +1,-1,+2,-2,... times 1e-8."""
    k = (n + 1) // 2
    return (k if n % 2 else -k) * DELTA_UNIT


class _State:
    def __init__(self, inst: Instance, out: dict):
        self.inst = inst
        self.out = copy.deepcopy(out)
        pls, errs = recover_placements(inst, self.out)
        self.errs = errs
        self.pls = list(pls)
        self.items = self.out["placements"]
        self.theta0 = [p.theta for p in pls]
        self.T = [[p.tx, p.ty] for p in pls]
        self.delta = [0.0] * len(pls)
        self.orig_v = [self._verts(k) for k in range(len(pls))]
        self.max_disp = 0.0

    def _verts(self, k):
        p = self.pls[k]
        return materialise(self.inst, Placement(p.set_id, p.type_index, self.theta0[k] + self.delta[k],
                                                self.T[k][0], self.T[k][1]))

    def apply(self, k: int, delta: float):
        """Set piece k's extra rotation to `delta` (about centroid); keep bbox inside the sheet."""
        t = self.inst.pieces[self.pls[k].type_index]
        if t.is_circle:
            return
        self.delta[k] = delta
        V0 = self.orig_v[k]
        self.T[k] = [self.pls[k].tx, self.pls[k].ty]
        V = self._verts(k)
        lo0, hi0 = V0.min(0), V0.max(0)
        lo, hi = V.min(0), V.max(0)
        lim = (np.minimum(0.0, lo0), np.maximum([self.inst.L, self.inst.W], hi0))
        sh = np.zeros(2)
        for a in range(2):
            if lo[a] < lim[0][a]:
                sh[a] = lim[0][a] - lo[a]
            elif hi[a] > lim[1][a]:
                sh[a] = lim[1][a] - hi[a]
        if sh.any():
            self.T[k] = [self.T[k][0] + sh[0], self.T[k][1] + sh[1]]
            V = self._verts(k)
        V = np.round(V, 10)
        self.items[k]["vertices"] = V.tolist()
        self.max_disp = max(self.max_disp, float(np.abs(V - V0).max()))


def _flags(inst, out):
    """(oracle_result, exact_result, flagged index tuples)."""
    o = oracle_check_many([(inst, out)])[0]
    return o, parse_flagged_pairs(o.get("first", []))


def _choose(pairs, st: _State):
    cnt = {}
    for pr in pairs:
        for i in pr:
            cnt[i] = cnt.get(i, 0) + 1
    chosen = []
    for pr in pairs:
        if any(i in chosen for i in pr):
            continue          # one rotation per pair is enough
        if len(pr) == 1:
            chosen.append(pr[0])
            continue
        i, j = pr
        # prefer an un-rotated piece, then fewer flags, then larger index
        key = lambda x: (st.delta[x] != 0.0, cnt[x], -x)
        chosen.append(min((i, j), key=key))
    return chosen


def repair(inst: Instance, out_json: dict, max_rounds: int = 5, seed: int = 0,
           inner_calls: int = 300) -> Tuple[dict, dict]:
    """Make an exact-valid solution also pass the demo-checker oracle.  Never mutates `out_json`.

    Returns (fixed_json, report).  fixed_json is `out_json` itself (unchanged) if already clean or if
    the repair fails.  report keys: ok, rounds, n_rotated, oracle_calls, max_displacement,
    oracle_valid_before, exact_valid_before, remaining (flag messages on failure).
    """
    rep = dict(ok=False, rounds=0, n_rotated=0, oracle_calls=0, max_displacement=0.0,
               oracle_valid_before=None, exact_valid_before=None, remaining=[])
    ex0 = validate(inst, out_json, method="exact")
    o0 = oracle_check_many([(inst, out_json)])[0]
    rep["oracle_calls"] += 1
    rep["exact_valid_before"], rep["oracle_valid_before"] = ex0["valid"], o0["valid"]
    if ex0["valid"] and o0["valid"]:
        rep["ok"] = True
        return out_json, rep
    st = _State(inst, out_json)
    if st.errs:
        rep["remaining"] = st.errs[:5]
        return out_json, rep
    counter = 0
    o = o0
    for rnd in range(1, max_rounds + 1):
        rep["rounds"] = rnd
        # sweep: the worker reports <=5 errors per call, so iterate until the oracle is clean
        for _ in range(inner_calls):
            pairs = parse_flagged_pairs(o.get("first", []))
            if o["valid"] or not pairs:
                break
            for k in _choose(pairs, st):
                counter += 1
                st.apply(k, _delta(counter))
                rep["n_rotated"] += 1
            o = oracle_check_many([(inst, st.out)])[0]
            rep["oracle_calls"] += 1
        ex = validate(inst, st.out, method="exact")
        if o["valid"] and ex["valid"]:
            rep["ok"] = True
            rep["max_displacement"] = st.max_disp
            return st.out, rep
        if not ex["valid"]:
            # rotation/shift broke the exact gap (or it was invalid): flag the pieces the exact checker names
            ep = parse_flagged_pairs([e for e in ex["errors"] if e.startswith(("GAP", "OUT"))])
            if ep:
                for k in _choose(ep, st):
                    counter += 1
                    st.apply(k, _delta(counter))
                    rep["n_rotated"] += 1
        o = oracle_check_many([(inst, st.out)])[0]
        rep["oracle_calls"] += 1
    rep["max_displacement"] = st.max_disp
    rep["remaining"] = list(o.get("first", [])) + validate(inst, st.out, method="exact")["errors"][:5]
    return out_json, rep


# ------------------------------------------------------------------ preventive jitter
def _levels(inst: Instance, boxes: np.ndarray, margin: float = 2.0, nlev: int = 41, seed: int = 0):
    """Greedy colouring: pieces whose bboxes are within `margin` get different jitter levels."""
    n = len(boxes)
    rng = np.random.default_rng(seed)
    lev = -np.ones(n, dtype=int)
    order = rng.permutation(n)
    for i in order:
        near = ((boxes[:, 0] <= boxes[i, 2] + margin) & (boxes[:, 2] >= boxes[i, 0] - margin) &
                (boxes[:, 1] <= boxes[i, 3] + margin) & (boxes[:, 3] >= boxes[i, 1] - margin))
        used = np.bincount(lev[near & (lev >= 0)], minlength=nlev)
        lev[i] = int(np.argmin(used + rng.random(nlev) * 0.5))   # unused level (random among ties)
    return lev


def preventive_jitter(inst: Instance, solution, seed: int = 0, lo: float = 1e-8, hi: float = 5e-8):
    """Give every polygon a distinct tiny extra rotation (levels spaced (hi-lo)/40 = 1e-9 apart;
    nearby pieces never share a level).  `solution`: output dict -> dict, or Solution -> Solution."""
    is_sol = isinstance(solution, Solution)
    out = solution.to_json_dict(inst) if is_sol else solution
    st = _State(inst, out)
    if st.errs:
        return solution
    n = len(st.pls)
    boxes = np.array([[v.min(0)[0], v.min(0)[1], v.max(0)[0], v.max(0)[1]] for v in st.orig_v]).reshape(-1, 4)
    nlev = int(round((hi - lo) / 1e-9)) + 1
    lev = _levels(inst, boxes, nlev=nlev, seed=seed)
    for k in range(n):
        st.apply(k, lo + lev[k] * (hi - lo) / (nlev - 1))
    if is_sol:
        return Solution.read_json(inst, st.out)
    return st.out
