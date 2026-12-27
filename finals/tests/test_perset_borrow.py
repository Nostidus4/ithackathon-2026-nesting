"""per_set "borrow the free solution" (issue #93): the pure parts (choice of the split, mapping of the free layout), and the job
wiring with the fake engine."""

import json, random, sys, threading
from pathlib import Path
import pytest
from server import core, planner as PL
from server.core import Order, area, build_items, rot, to_placements

RECT = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]
RAW = {
    "W": 1500,
    "order": {"S": 20, "M": 30},
    "pieces": [
        {"id": "body", "size": "S", "quantity": 1, "vertices": RECT(600, 400)},
        {"id": "sleeve", "size": "S", "quantity": 2, "vertices": [[10, 5], [310, 5], [250, 205], [40, 150]]},
        {"id": "body", "size": "M", "quantity": 1, "vertices": RECT(650, 420)},
        {"id": "sleeve", "size": "M", "quantity": 2, "vertices": [[0, 0], [320, 0], [260, 210], [30, 160]]},
        {"id": "tag", "size": "M", "quantity": 3, "vertices": [[-20, -10], [30, -10], [5, 40]]},
    ],
}
O = Order.parse(RAW, "t")
S = O.sizes


def free_layout(n, turned, seed=0):
    """A free-mode `placed` list for the mix n; turned: free item index -> copies at 180 deg."""
    r = random.Random(seed)
    out = []
    for i, it in enumerate(build_items(O, dict(zip(S, n)), "free")):
        for c in range(len(it.slots)):
            out.append((i, 180.0 if c < turned.get(i, 0) else 0.0, r.uniform(0, 3000), r.uniform(0, 1000)))
    r.shuffle(out)
    return out


def bbox(v):
    return (min(x for x, _ in v), min(y for _, y in v), max(x for x, _ in v), max(y for _, y in v))


def test_flips_follow_the_free_layout():
    # free items: 0 S body (3), 1 S sleeve (6), 2 M body (2), 3 M sleeve (4), 4 M tag (6)
    assert PL.borrow_flips(O, S, (3, 2), free_layout((3, 2), {})) == (0, 0)
    assert PL.borrow_flips(O, S, (3, 2), free_layout((3, 2), {0: 3, 1: 6, 2: 2, 3: 4, 4: 6})) == (3, 2)
    assert PL.borrow_flips(O, S, (3, 2), free_layout((3, 2), {0: 1, 1: 2, 2: 1, 3: 2, 4: 3})) == (1, 1)
    # the big body decides against the small tags
    assert PL.borrow_flips(O, S, (3, 2), free_layout((3, 2), {2: 2, 3: 4, 4: 0})) == (0, 2)
    assert PL.borrow_flips(O, S, (0, 2), free_layout((0, 2), {0: 2, 1: 4})) == (0, 2)


@pytest.mark.parametrize("seed", range(6))
def test_flips_minimise_the_turned_area(seed):
    r = random.Random(seed)
    n = (r.randint(0, 4), r.randint(1, 4))
    free = build_items(O, dict(zip(S, n)), "free")
    turned = {i: r.randint(0, len(it.slots)) for i, it in enumerate(free)}
    f = PL.borrow_flips(O, S, n, free_layout(n, turned, seed))
    for j, s in enumerate(S):
        cost = lambda x: sum(
            area(it.piece["vertices"]) * abs(turned[i] - x * int(it.piece["quantity"]))
            for i, it in enumerate(free)
            if it.size == s
        )
        assert 0 <= f[j] <= n[j] and cost(f[j]) == min(cost(x) for x in range(n[j] + 1))


@pytest.mark.parametrize("seed", range(6))
def test_warm_layout_has_the_split_and_keeps_every_box(seed):
    r = random.Random(100 + seed)
    n = (r.randint(0, 4), r.randint(1, 4))
    free = build_items(O, dict(zip(S, n)), "free")
    placed = free_layout(n, {i: r.randint(0, len(it.slots)) for i, it in enumerate(free)}, seed)
    f = PL.borrow_flips(O, S, n, placed)
    warm = PL.borrow_warm(O, S, n, f, placed)
    new = build_items(O, dict(zip(S, n)), "per_set", dict(zip(S, f)))
    cnt = {}
    for i, d, x, y in warm:
        it = new[i]
        assert it.angles == [d]
        cnt[(it.size, it.piece["id"], d)] = cnt.get((it.size, it.piece["id"], d), 0) + 1
    for j, s in enumerate(S):  # per size and piece: f * q copies at 180 deg, the others at 0 deg
        for p in O.by_size[s] if n[j] else []:
            q = int(p["quantity"])
            assert cnt.get((s, p["id"], 180.0), 0) == f[j] * q and cnt.get((s, p["id"], 0.0), 0) == (n[j] - f[j]) * q
    assert sorted(cnt.values()) == sorted(len(it.slots) for it in new)  # every engine item has exactly its demand
    boxes = lambda items, pl: sorted(
        (it.size, it.piece["id"])
        + tuple(round(c, 6) for c in bbox([[px + x, py + y] for px, py in rot(it.piece["vertices"], int(d))]))
        for i, d, x, y in pl
        for it in [items[i]]
    )
    assert boxes(new, warm) == boxes(free, placed)  # every piece is where it was, turned or not
    assert len(to_placements(new, warm)) == len(placed)  # and the list is a legal `placed` for the per_set items
    kept = {(new[i].size, new[i].piece["id"], d, x, y) for i, d, x, y in warm} & {
        (free[i].size, free[i].piece["id"], d, x, y) for i, d, x, y in placed
    }
    moved = sum(
        abs(sum(1 for i, d, *_ in placed if i == k and d == 180) - f[S.index(it.size)] * int(it.piece["quantity"]))
        for k, it in enumerate(free)
    )
    assert len(kept) >= len(placed) - moved  # only the surplus copies were touched


def test_incomplete_free_layout_is_refused():
    with pytest.raises(ValueError):
        PL.borrow_warm(O, S, (1, 1), (0, 0), free_layout((1, 1), {})[:-1])


def planner(mode, monkeypatch, borrow=1.0, budget=4):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py"))
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "ps_borrow", borrow)
    return PL.Planner(O, mode, {}, budget=budget, seed=0, procs=2)


def test_borrow_job_runs_both_stages_and_stores_a_per_set_column(monkeypatch):
    p = planner("per_set", monkeypatch)
    seen = []
    Run = PL.MarkerRun

    class Spy(Run):
        def __init__(self, o, items, seconds, seed=0, workers=1, explore_frac=0.5, warm=None, pinned=()):
            seen.append((max(len(it.angles) for it in items), bool(warm), seconds))
            super().__init__(o, items, seconds, seed, workers, explore_frac, warm, pinned)

    monkeypatch.setattr(PL, "MarkerRun", Spy)
    p.run()
    assert p.stats["borrow"] == p.stats["fresh"] > 0 and not p.stats.get("borrow_failed")
    free = [s for s in seen if s[0] == 2]
    fixed = [s for s in seen if s[0] == 1]
    assert free and not any(w for _, w, _ in free)  # stage 1: free angles, from scratch
    assert len(fixed) >= len(free) - 2 and any(
        w for _, w, _ in fixed
    )  # stage 2: fixed angles, warm (later merge/cont jobs are warm too)
    del seen[:]
    res = PL.Borrow(
        p, (1, 1), 2.0, 1
    ).run()  # one job of 2 s: half for the free nesting, what is left for the repair (the fake engine ends early)
    assert res and [s[:2] for s in seen] == [(2, False), (1, True)] and seen[0][2] == 1.0 and 1.0 <= seen[1][2] < 2.0
    for n, c in p.usable().items():  # the fake engine never turns a piece, so no set is turned
        assert len(c.flips) == len(S) and all(0 <= f <= v for f, v in zip(c.flips, n))
        assert all(d in (0.0, 180.0) and p.items(n, c.flips)[i].angles == [d] for i, d, *_ in c.placed)
    assert p.usable()


@pytest.mark.parametrize("mode", ["free", "one_way"])
def test_other_modes_ignore_the_key(mode, monkeypatch):
    p = planner(mode, monkeypatch, budget=3)
    monkeypatch.setattr(PL, "Borrow", lambda *a: 1 / 0)
    p.run()
    assert "borrow" not in p.stats and p.usable()


def test_off_by_default_and_draws_nothing(monkeypatch):
    assert (
        json.loads("{}") == {}
        and PL.CFG["ps_borrow"] == 0.0
        or "ps_borrow" in json.loads(__import__("os").environ.get("PLANNER_CFG", "{}"))
    )
    p = planner("per_set", monkeypatch, borrow=0.0, budget=3)
    monkeypatch.setattr(PL, "Borrow", lambda *a: 1 / 0)
    p.run()
    assert "borrow" not in p.stats and p.usable()


def test_borrow_job_stops_and_failures_do_not_kill_the_worker(monkeypatch):
    p = planner("per_set", monkeypatch, budget=30)
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "30")
    t = threading.Thread(target=p.worker, daemon=True)
    t.start()
    import time

    time.sleep(1.0)
    assert p.running
    p.stop()
    t.join(5)
    assert not t.is_alive()
    b = PL.Borrow(p, (1, 1), 1.0, 1)
    monkeypatch.setattr(PL, "borrow_warm", lambda *a: 1 / 0)
    monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    assert b.run() is None and "ZeroDivisionError" in b.err
