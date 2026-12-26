"""Chains of blocks (server/chain.py). Blocks are hand-made: one horizontal lane per piece, so any x is valid and no engine is needed."""
import itertools, os, random
import numpy as np
import pytest
from server import core
from server.chain import Block, Seams, anneal, best_order, build, duals, make_block
from server.core import MarkerRun, Order, build_items, max_overlap, to_placements
from server.planner import Column, Planner

W = 101.0                                                  # not a multiple of the band height
KITS = {"S": [("A", 1, [[0, 0], [60, 0], [35, 30], [0, 30]]), ("B", 2, [[0, 0], [45, 8], [30, 32], [12, 32]])],
        "M": [("A", 1, [[0, 0], [70, 0], [40, 32], [5, 32]]), ("B", 2, [[0, 0], [50, 8], [34, 33], [10, 33]])]}
MODES = [("one_way", {}), ("per_set", {}), ("free", {}), ("free", {("S", "A"): 180})]

def order(kits=KITS, q=20):
    return Order.parse({"W": W, "order": {s: q for s in kits}, "pieces": [{"id": i, "size": s, "quantity": k, "vertices": v} for s in kits for i, k, v in kits[s]]})

def block(o, mode, prot, n, seed, uid=None):
    """Sets one after the other, pieces of a set in shuffled lanes with ragged edges."""
    r = random.Random(seed); flips = tuple(r.randint(0, v) for v in n) if mode == "per_set" else ()
    it = build_items(o, dict(zip(o.sizes, n)), mode, dict(zip(o.sizes, flips)) if flips else None, prot); placed = []; x = 5.0
    sets = {}
    for i, t in enumerate(it):
        for s in t.slots: sets.setdefault(s, []).append(i)
    for ids in sets.values():
        r.shuffle(ids); y = 0.0; right = x
        for i in ids:
            a = r.choice(it[i].angles); v = core.rot(it[i].piece["vertices"], int(a)); x0, y0 = (min(p[k] for p in v) for k in (0, 1)); dx = x + r.uniform(0, 25)
            placed.append((i, a, dx - x0, y - y0)); y += max(p[1] for p in v) - y0; right = max(right, dx + max(p[0] for p in v) - x0)
        x = right
    placed.sort(key=lambda p: p[0]); return make_block(o, mode, prot, n, flips, placed, uid if uid is not None else (n, seed))

def layout(sm, n, flips, warm):
    it = sm.items(n, flips); cnt = [0] * len(it)
    for i, r, *_ in warm["items"]: cnt[i] += 1; assert float(round(r) % 360) in it[i].angles
    assert cnt == [len(t.slots) for t in it]
    return to_placements(it, warm["items"], shift=False)

def brute(sm, blocks):
    return min(sm.length(list(zip(p, t))) for p in itertools.permutations(blocks) for t in itertools.product((False, True) if sm.can_turn else (False,), repeat=len(blocks)))


def test_duals_are_prices():
    ns = [(1, 0), (0, 1), (1, 1), (2, 1)]; L = [100, 130, 215, 310]; q = [30, 20]; pi = duals(ns, L, q)
    from scipy.optimize import linprog
    assert pi @ q == pytest.approx(linprog(L, A_eq=np.array(ns).T, b_eq=q).fun) and all(pi @ n <= l + 1e-7 for n, l in zip(ns, L))
    assert pi == pytest.approx([95, 120])                 # order of sizes: (2,1) and (1,1) are cut
    assert duals([(1, 0)], [100], q) is None and duals([], [], q) is None

@pytest.mark.parametrize("mode,prot", MODES)
def test_make_block_is_exact(mode, prot):
    o = order(); b = block(o, mode, prot, (2, 1), 3); sm = Seams(o, mode, prot); pl = to_placements(sm.items(b.n, b.flips), b.placed, shift=False)
    xs = [x for p in pl for x, _ in p["vertices"]]
    assert abs(min(xs)) < 1e-6 and b.L == pytest.approx(max(xs), abs=2e-6) and max(max_overlap(pl, W)) <= .006 and hash(b) != hash(Block(b.uid, b.n, b.L, b.flips, b.placed))

@pytest.mark.parametrize("mode,prot", MODES)
@pytest.mark.parametrize("seed", range(4))
def test_two_blocks_match_concat(mode, prot, seed):
    o = order(); P = Planner(o, mode, piece_rot=prot); sm = Seams(o, mode, prot); a, b = block(o, mode, prot, (1, 1), seed), block(o, mode, prot, (0, 2), seed + 50)
    for x, y in ((a, b), (a, a)):
        flips, warm = P.concat(Column(x.n, x.L, x.flips, x.placed), Column(y.n, y.L, y.flips, y.placed))
        seq, L = best_order(sm, [x, y]); n, f, w, tot = build(sm, seq)
        assert w["strip_width"] == pytest.approx(warm["strip_width"], abs=1e-5) and tot == pytest.approx(L)
        assert n == tuple(u + v for u, v in zip(x.n, y.n)) and max(max_overlap(layout(sm, n, f, w), W)) <= .006

@pytest.mark.parametrize("mode,prot", MODES)
def test_four_blocks_every_turn(mode, prot):
    o = order(); sm = Seams(o, mode, prot); a, b, c = (block(o, mode, prot, n, 7 + i) for i, n in enumerate([(1, 0), (0, 1), (2, 1)]))
    for turns in itertools.product((False, True), repeat=4):
        seq = list(zip((a, b, c, a), turns))
        if any(turns) and not sm.can_turn:
            with pytest.raises(ValueError): build(sm, seq)
            continue
        n, f, w, tot = build(sm, seq); pl = layout(sm, n, f, w)
        assert n == (4, 2) and max(max_overlap(pl, W)) <= .006 and max(x for p in pl for x, _ in p["vertices"]) == pytest.approx(tot + .01, abs=1e-5)
        if mode == "per_set": assert f == tuple(sum(v[k] - g[k] if t else g[k] for (v, g), t in zip(((x.n, x.flips) for x, _ in seq), turns)) for k in (0, 1))

@pytest.mark.parametrize("mode,prot", MODES[1:3])
def test_overlap_is_bounded(mode, prot):
    o = order(); sm = Seams(o, mode, prot); seq = [(block(o, mode, prot, (1, 1), s), bool(s % 2)) for s in range(4)]
    x0, L0 = sm.starts(seq); x, L = sm.starts(seq, 10.0); n, f, w, tot = build(sm, seq, 10.0); depth, out = max_overlap(layout(sm, n, f, w), W)
    assert L0 - 30 - 1e-6 <= L < L0 and tot == L and min(x) == 0 and .006 < depth <= 10 and out <= .006
    assert min(sm.starts(seq, 1e4)[0]) == 0

def test_neighbours_of_a_short_block_touch():
    r = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
    o = order({"S": [("A", 1, r(100, 40)), ("B", 1, r(20, 50))], "M": [("A", 1, r(30, 50))], "L": [("A", 1, r(30, 40))]}); sm = Seams(o, "one_way", {})
    mk = lambda n, *p: make_block(o, "one_way", {}, n, (), list(p), n)
    a, b, c = mk((1, 0, 0), (0, 0, 0, 0), (1, 0, 0, 50)), mk((0, 1, 0), (0, 0, 0, 50)), mk((0, 0, 1), (0, 0, 0, 0)); seq = [(a, False), (b, False), (c, False)]
    assert sm.offset(seq[1], seq[2]) == pytest.approx(.05)         # the neighbour alone would let c start inside a
    x, L = sm.starts(seq); assert x == pytest.approx([0, 20.05, 100.05]) and L == pytest.approx(130.05)
    n, f, w, _ = build(sm, seq); assert max(max_overlap(layout(sm, n, f, w), W)) <= .006

@pytest.mark.parametrize("mode,prot", MODES[:3])
def test_best_order_is_the_brute_force_optimum(mode, prot):
    o = order(); sm = Seams(o, mode, prot); a, b, c, d = (block(o, mode, prot, n, 20 + i) for i, n in enumerate([(1, 0), (0, 1), (1, 1), (0, 1)]))
    for bs in ([a], [a, b, c], [a, b, c, d], [a, a, b, b]):
        seq, L = best_order(sm, bs); assert L == pytest.approx(brute(sm, bs)) == sm.length(seq) and sorted(b.uid for b, _ in seq) == sorted(b.uid for b in bs)
    bs = [a, b, c, d] * 2; seq, L = best_order(sm, bs)            # heuristic: a permutation, no worse than the input order
    assert L <= sm.length([(b, False) for b in bs]) + 1e-9 and sorted(b.uid for b, _ in seq) == sorted(b.uid for b in bs)

def setup(mode="per_set"):
    o = order(); sm = Seams(o, mode, {}); pool = [block(o, mode, {}, n, 30 + i) for i, n in enumerate([(1, 0), (0, 1), (1, 1), (2, 0), (0, 1)])]
    return sm, pool, np.array([90.0, 100.0]), lambda seq: .01 * (len(seq) - 1) / len(seq)

def enumerate_best(sm, pool, pi, q, km, Lmax, gain, kmin, kmax, avoid):
    best = {}
    for k in range(kmin, kmax + 1):
        for bs in itertools.product(pool, repeat=k):
            n = tuple(map(sum, zip(*(b.n for b in bs))))
            if sum(n) > km or any(v > u for v, u in zip(n, q)) or n in avoid: continue
            for t in itertools.product((False, True) if sm.can_turn else (False,), repeat=k):
                s = list(zip(bs, t)); l = (1 - gain(s)) * sm.length(s)
                if l <= Lmax: best[n] = max(best.get(n, -1e9), pi @ n - l)
    return best

@pytest.mark.parametrize("mode", ["one_way", "per_set"])
@pytest.mark.parametrize("q,km,Lmax,avoid", [((20, 20), 12, 1e9, ()), ((2, 3), 4, 1e9, ()), ((20, 20), 12, 265.0, ()), ((20, 20), 12, 1e9, "best")])
def test_anneal_finds_the_optimum_within_the_limits(mode, q, km, Lmax, avoid):
    sm, pool, pi, gain = setup(mode); full = enumerate_best(sm, pool, pi, q, km, Lmax, gain, 3, 4, ())
    if avoid: avoid = [max(full, key=full.get)]; full = {n: v for n, v in full.items() if n not in avoid}
    res = anneal(sm, pool, pi, q, km, Lmax, gain, np.random.default_rng(1), 8000, 3, 4, avoid)
    assert full and res[0][0] == pytest.approx(max(full.values())); mixes = []
    for v, s in res:
        n = tuple(map(sum, zip(*(b.n for b, _ in s)))); l = (1 - gain(s)) * sm.length(s); mixes.append(n)
        assert v == pytest.approx(pi @ n - l) and v <= full[n] + 1e-6 and all(a <= b for a, b in zip(n, q)) and sum(n) <= km and l <= Lmax + 1e-6 and 3 <= len(s) <= 4 and n not in avoid
    assert len(set(mixes)) == len(mixes) and [v for v, _ in res] == sorted((v for v, _ in res), reverse=True)

def test_anneal_is_deterministic_and_survives_empty_searches():
    sm, pool, pi, gain = setup(); run = lambda rng, **k: [(v, [(b.uid, t) for b, t in s]) for v, s in anneal(sm, pool, pi, (20, 20), 12, None, gain, rng, 3000, **k)]
    assert run(np.random.default_rng(5)) == run(np.random.default_rng(5)) and run(random.Random(5)) == run(random.Random(5)) and run(np.random.default_rng(5))
    assert run(np.random.default_rng(5), kmin=5, kmax=4) == [] and anneal(sm, [], pi, (20, 20), 12, None, gain, np.random.default_rng(0), 100) == []
    assert anneal(sm, pool, pi, (1, 1), 12, None, gain, np.random.default_rng(0), 500) == [] and anneal(sm, pool, pi, (20, 20), 12, 10.0, gain, np.random.default_rng(0), 500) == []

@pytest.mark.skipif(not os.path.exists(os.environ.get("ENGINE_BIN", "")), reason="needs the real engine (ENGINE_BIN)")
@pytest.mark.parametrize("mode", ["one_way", "per_set", "free"])
def test_engine_blocks(mode, monkeypatch):
    """Real blocks of a real order: valid as built, and the engine accepts the chain as a warm start."""
    import json
    monkeypatch.setattr(core, "ENGINE", os.environ["ENGINE_BIN"]); o = Order.parse(json.load(open(core.ROOT / "data/44720.json"))); sm = Seams(o, mode, {}); pool = []
    P = Planner(o, mode)
    for i in range(2):
        n = tuple(int(j == i) for j in range(len(o.sizes))); fl = P.rand_flips(n); w, placed = MarkerRun(o, sm.items(n, fl), 2.0, i + 1).run(); pool.append(make_block(o, mode, {}, n, fl, placed, i))
    flips, warm = P.concat(*(Column(b.n, b.L, b.flips, b.placed) for b in pool)); assert best_order(sm, pool)[1] + .06 == pytest.approx(warm["strip_width"], abs=1e-5)
    seq, L = best_order(sm, pool + pool[:1]); n, f, w, tot = build(sm, seq + [(pool[1], False)]); assert sum(n) == 4 and max(max_overlap(layout(sm, n, f, w), o.W)) <= .006
    res = MarkerRun(o, sm.items(n, f), 2.0, 9, 1, .4, w).run(); assert res and res[0] <= tot + .1
