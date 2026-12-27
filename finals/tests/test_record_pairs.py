"""Pairs of interlocking pieces: open_up must give back every piece exactly once, with the pair offset applied."""

import os, sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "experiments"))
from types import SimpleNamespace as NS
import pairs as PA


def _it(v, q):
    return NS(piece=dict(vertices=v, id="x", quantity=q), slots=[0] * q, angles=[0.0, 180.0], size=None)


def test_cluster_and_open_up():
    import random

    L = [[0, 0], [100, 0], [100, 20], [20, 20], [20, 60], [0, 60]]  # an L shape
    items = [_it(L, 4)]
    PR = PA.pairs(NS(W=300.0), items)
    assert PR and PR[0][0] > 0
    its, back, m = PA.cluster(NS(W=300.0), items, PR, random.Random(1), 0.6, 0.0)
    assert m >= 2
    placed = [(i, 0.0, 10.0 * i, 0.0) for i, c in enumerate(its) for _ in c.slots]
    out = PA.open_up(placed, back)
    assert len(out) == 4 and {o[0] for o in out} == {0}
