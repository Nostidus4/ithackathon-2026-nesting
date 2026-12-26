"""Size swap (server/swap.py): the exchanged start has the right pieces."""
import random
from collections import Counter
from server import swap


def order(sizes=("S", "M", "L"), odd=False):
    ps = []
    for k, s in enumerate(sizes):
        w = 300 + 20 * k
        ps += [{"id": "leg", "size": s, "quantity": 2, "vertices": [[0, 0], [600 + 30 * k, 0], [600 + 30 * k, w * .6], [0, w]]},
               {"id": "bag" if not (odd and k) else "other", "size": s, "quantity": 1, "vertices": [[0, 0], [150 + 5 * k, 0], [150 + 5 * k, 90], [0, 90]]}]
    return ps


class O:                                      # the few fields of an Order that swap.py needs
    def __init__(self, ps, W=1500.):
        self.W = W; self.sizes = list(dict.fromkeys(p["size"] for p in ps)); self.by_size = {s: [p for p in ps if p["size"] == s] for s in self.sizes}


class It:
    def __init__(self, s, p, k): self.size, self.piece, self.slots = s, p, [0] * (p["quantity"] * k)


def items(o, n): return [It(s, p, k) for s, k in zip(o.sizes, n) if k for p in o.by_size[s]]


def test_exchange_counts_and_width():
    o = O(order()); n, m = (2, 1, 0), (1, 1, 1); a, b = items(o, n), items(o, m); r = random.Random(1)
    placed = [(i, float(r.choice((0, 180))), 700., 700.) for i, t in enumerate(a) for _ in t.slots]
    w = swap.exchange(o, a, n, placed, b, m, r)
    assert Counter(i for i, *_ in w) == {i: len(t.slots) for i, t in enumerate(b)}
    for i, d, x, y in w: q = swap._box(b[i].piece["vertices"], d, x, y); assert q[2] >= -1e-9 and q[3] <= o.W + 1e-9


def test_exchange_refuses_other_number_of_sets():
    o = O(order()); a = items(o, (2, 0, 0)); assert swap.exchange(o, a, (2, 0, 0), [(i, 0., 0., 400.) for i, t in enumerate(a) for _ in t.slots], items(o, (0, 3, 0)), (0, 3, 0), random.Random(0)) is None


def test_same_kit(): assert swap.same_kit(O(order())) and not swap.same_kit(O(order(odd=True)))
