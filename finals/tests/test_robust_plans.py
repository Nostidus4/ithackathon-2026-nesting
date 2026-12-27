"""Orders with few choices, short budgets, repeated piece ids and pieces the engine refuses (no engine is started)."""

import math, os, sys
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import server.planner as PL  # noqa: E402
from server.core import Order, max_overlap, to_placements  # noqa: E402
from server.job import Job  # noqa: E402
from server.kinds import plan as KP  # noqa: E402
from server.planner import Infeasible, Planner  # noqa: E402
from server.runner import execute  # noqa: E402
from server.schemas import JobRequest  # noqa: E402


def rect(w, h):
    return [[0, 0], [w, 0], [w, h], [0, h]]


def pc(pid, size, w, h, q=1):
    return {"id": pid, "size": size, "quantity": q, "vertices": rect(w, h)}


KIT = [
    p
    for s, k in (("S", 1.0), ("M", 1.1))
    for p in (pc("A", s, 40 * k, 50 * k), pc("B", s, 60 * k, 30 * k), pc("C", s, 20 * k, 25 * k))
]


def raw(order, pieces=KIT, W=100):
    return {"W": W, "order": order, "pieces": pieces}


def planner(order, pieces=KIT, mode="free", lim=None, budget=100, procs=1):
    return Planner(Order.parse(raw(order, pieces), "t"), mode, lim, budget=budget, procs=procs)


def row(items, sequence=None, gap=0.0, y=0.0):
    """Valid layout: all copies in one row, in the given order of items."""
    x, out = 0.0, []
    for i in sequence or range(len(items)):
        for _ in items[i].slots:
            deg = items[i].angles[0]
            v = PL.rot(items[i].piece["vertices"], int(deg))
            x0 = min(a for a, _ in v)
            y0 = min(b for _, b in v)
            out.append((i, deg, x - x0, y - y0))
            x += max(a for a, _ in v) - x0 + gap
    return out


def give(p, n, **kw):
    return p.accept(n, (0,) * len(n) if p.mode == "per_set" else (), row(p.items(n, ()), **kw))


# ---- layouts remembered for alternative plans
def test_only_really_different_layouts_of_single_sets_are_remembered():
    p = planner({"S": 4, "M": 4})
    e = (1, 0)
    assert give(p, e, sequence=[0, 1, 2], gap=1.0) and give(
        p, e, sequence=[0, 1, 2]
    )  # the same layout, compressed: replaces the first
    assert len(p.layouts[e]) == 1 and p.other_layouts(e) == []
    assert not give(p, e, sequence=[0, 1, 2], gap=0.1) and len(p.layouts[e]) == 1  # longer and alike
    assert not give(p, e, sequence=[2, 1, 0], gap=2.0) and [round(k.L) for k in p.other_layouts(e)] == [124]
    best = p.cols[e]
    assert p.layouts[e][0].placed is best.placed and best.L == pytest.approx(120)
    assert give(p, (1, 1)) and (1, 1) not in p.layouts  # larger markers offer other mixes instead


def test_a_kit_of_one_piece_has_one_layout():
    p = planner({"S": 4}, [pc("A", "S", 40, 50)])
    assert give(p, (1,)) and not give(p, (1,), y=50.0) and p.other_layouts((1,)) == []


def test_other_layouts_fit_the_table_and_are_valid():
    p = planner({"S": 4}, lim={"max_length": 123})
    give(p, (1,))
    give(p, (1,), sequence=[2, 1, 0], gap=2.0)
    assert p.other_layouts((1,)) == []
    p.accept((1,), (), [(i, d, 0.0, 0.0) for i, d, *_ in row(p.items((1,), ()))])
    assert len(p.layouts[(1,)]) == 2  # overlapping: refused


# ---- three plans
def run_plan(monkeypatch, order, limits, fill, pieces=KIT, mode="free"):
    """kinds/plan.py from start to end; `fill(planner)` takes the place of the search."""
    monkeypatch.setattr(Planner, "run", lambda self: (fill(self), self)[1])
    monkeypatch.setattr(KP, "polish_columns", lambda *a: 0)
    job = Job(
        JobRequest(kind="plan", input=raw(order, pieces), mode=mode, limits=limits, time_budget_s=60).model_dump()
    )
    execute(job)
    assert job.status == "done", job.error
    fabric = [p["metrics"]["total_fabric_m"] for p in job.plans]
    assert fabric == sorted(fabric)
    assert [p["id"] for p in job.plans] == [f"P{i + 1}" for i in range(len(job.plans))] and [
        p["recommended"] for p in job.plans
    ] == [True] + [False] * (len(job.plans) - 1)
    assert all(p["validation"]["ok"] for p in job.plans)
    return job.plans


def three_layouts(p):
    for e in p.singles:
        give(p, e)
        give(p, e, sequence=[2, 1, 0], gap=0.5)
        give(p, e, sequence=[1, 2, 0], gap=1.0)


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_one_set_per_marker_gives_three_plans_with_other_layouts(monkeypatch, mode):
    plans = run_plan(monkeypatch, {"S": 6, "M": 4}, {"max_sets": 1}, three_layouts, mode=mode)
    assert [p["name"] for p in plans] == ["Tiết kiệm vải nhất", "Cách xếp khác", "Cách xếp khác (2)"]
    where = [tuple(tuple(map(tuple, q["vertices"])) for m in p["markers"] for q in m["placements"]) for p in plans]
    assert len(set(where)) == 3
    more = plans[1]["metrics"]["total_fabric_m"] - plans[0]["metrics"]["total_fabric_m"]
    assert "2 sơ đồ" in plans[1]["description"] and ("gần như bằng" in plans[1]["description"]) == (more < 0.005)


def test_lower_stacks_complete_the_list_when_there_is_one_layout(monkeypatch):
    plans = run_plan(monkeypatch, {"S": 80, "M": 30}, {"max_sets": 1}, lambda p: [give(p, e) for e in p.singles])
    assert [p["name"] for p in plans] == ["Tiết kiệm vải nhất", "Chồng vải thấp hơn", "Chồng vải thấp hơn (2)"]
    assert [max(v for m in p["markers"] for v in m["spreads"]) for p in plans] == [80, 40, 27] and [
        p["metrics"]["n_spreads"] for p in plans
    ] == [2, 3, 5]
    assert "tối đa 40 lớp thay vì 80" in plans[1]["description"] and "3 bàn thay vì 2" in plans[1]["description"]


def test_nothing_is_invented_when_there_is_one_plan(monkeypatch):
    assert len(run_plan(monkeypatch, {"S": 1}, {}, lambda p: give(p, (1,)), [pc("A", "S", 40, 50)])) == 1


def test_orders_with_enough_mixes_get_no_variants(monkeypatch):
    def fill(p):
        [give(p, n) for n in p.cand]
        three_layouts(p)

    monkeypatch.setattr(KP, "_add_variants", lambda *a: pytest.fail("not needed"))
    assert len(run_plan(monkeypatch, {"S": 6, "M": 4}, {}, fill)) == 3


# ---- time of a job
def running(p, *mixes):
    p.running = {i: (None, n) for i, n in enumerate(mixes)}


def test_last_job_takes_the_rest_only_when_every_size_has_a_marker(monkeypatch):
    p = planner({"S": 4, "M": 4}, budget=4.6, procs=1)
    monkeypatch.setattr(p, "elapsed", lambda: 0.0)
    assert p.fit_time((1, 0), 1.0) == 1.0 and p.fit_time((1, 0), 4.0) == pytest.approx(4.3 / 2)  # M has nothing yet
    running(p, (0, 1))
    assert p.fit_time((1, 0), 1.0) == pytest.approx(4.3)  # M is being nested
    running(p)
    give(p, (0, 1))
    assert p.fit_time((1, 0), 1.0) == pytest.approx(4.3)


def test_long_budgets_keep_their_job_times(monkeypatch):
    p = planner({"S": 4, "M": 4}, budget=288, procs=2)
    for t in (0.0, 100.0, 250.0, 283.0, 287.0):
        monkeypatch.setattr(p, "elapsed", lambda t=t: t)
        left = 288 - t
        if t:
            give(p, (1, 0))
            give(p, (0, 1))
        for T in (1.0, 12.0, 40.0):
            old = min(T, max(1.0, left - 0.3))
            old = max(1.0, left - 0.3) if left - old < 4 else old
            assert p.fit_time((1, 0), T) == old


# ---- a set that is a little too long for the table
def test_all_workers_help_the_size_that_is_too_long_by_turns(monkeypatch):
    p = planner({"S": 4, "M": 4}, lim={"max_length": 119})
    give(p, (1, 0))
    p.cols[(0, 1)] = PL.Column((0, 1), 118.0, (), row(p.items((0, 1), ())))
    monkeypatch.setattr(p, "elapsed", lambda: 97.0)
    seen = []
    for i in range(12):
        kd, n, *_ = p.choose()
        seen.append(kd)
        assert n == (1, 0)
        p.running[i] = (None, n)
    assert seen == ["cont", "fresh"] * 6


# ---- the same piece id twice in a size
@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_concat_with_a_repeated_piece_id(mode):
    pieces = KIT + [pc("A", "S", 30, 20, 2), pc("A", "M", 33, 22, 2)]
    p = planner({"S": 8, "M": 8}, pieces, mode)
    flips = (1, 1) if mode == "per_set" else ()
    a, b = (2, 1), (1, 2)
    for n in (a, b):
        assert p.accept(n, flips, row(p.items(n, flips)))
    for x, y in ((a, b), (a, a)):
        fl, warm = p.concat(p.cols[x], p.cols[y])
        items = p.items(tuple(u + v for u, v in zip(x, y)), fl)
        assert [sum(1 for i, *_ in warm["items"] if i == k) for k in range(len(items))] == [len(t.slots) for t in items]
        assert max(max_overlap(to_placements(items, warm["items"]), p.o.W)) <= PL.SAFE_OVERLAP
        if mode == "per_set":
            assert all(items[i].angles == [float(r)] for i, r, *_ in warm["items"])


# ---- pieces the engine refuses
def engine(monkeypatch, refuse, started):
    """refuse(vertices) -> error text or None; other items are laid in a row."""

    class Run:
        def __init__(self, o, items, seconds, *a):
            self.items, self.stopped, self.err = items, False, ""
            started.append(items)

        def stop(self):
            self.stopped = True

        def run(self):
            self.err = next((e for t in self.items if (e := refuse(t.piece["vertices"]))), "")
            return None if self.err else (1.0, row(self.items))

    monkeypatch.setattr(PL, "MarkerRun", Run)


def test_the_refused_piece_is_named_and_the_search_ends(monkeypatch):
    bad = [{"id": "Túi", "size": s, "quantity": 1, "vertices": rect(7, 7)} for s in ("S", "M")]
    started = []
    engine(
        monkeypatch,
        lambda v: "Error: simple polygon contains intersecting edges 0 and 2\n" if v[1][0] == 7 else None,
        started,
    )
    with pytest.raises(Infeasible) as e:
        planner({"S": 4, "M": 4}, KIT + bad, budget=60).run()
    assert (
        "chi tiết Túi cỡ S, M: đường viền tự cắt" in str(e.value)
        and "Nới giới hạn hoặc tăng thời gian không giúp được" in str(e.value)
        and len(started) < 20
    )


def test_unknown_engine_error_is_quoted(monkeypatch):
    engine(monkeypatch, lambda v: "Error: something new\nmore" if v[1][0] == 40 else None, [])
    with pytest.raises(Infeasible, match='chi tiết A cỡ S: bộ giác báo lỗi "Error: something new"'):
        planner({"S": 4}, budget=60).run()


def test_an_engine_that_never_works_is_not_blamed_on_a_piece(monkeypatch):
    engine(monkeypatch, lambda v: "nice: marker: No such file or directory", [])
    with pytest.raises(RuntimeError, match="Bộ giác sơ đồ không chạy được") as e:
        planner({"S": 4}, budget=60).run()
    assert not isinstance(e.value, Infeasible)


def test_errors_of_whole_markers_do_not_end_the_search(monkeypatch):
    """Each piece is accepted alone: the search goes on, and each size is examined once."""
    p = planner({"S": 4})
    started = []
    engine(monkeypatch, lambda v: None, started)
    p.diagnose((1,))
    n = len(started)
    p.diagnose((1,))
    assert p.fatal is None and not p.stop_flag and len(started) == n == 1 + len(p.items((1,), ()))


def test_a_size_with_a_marker_is_never_suspected(monkeypatch):
    p = planner({"S": 4})
    give(p, (1,))
    started = []
    engine(monkeypatch, lambda v: "Error", started)
    p.diagnose((2,))
    assert not started and p.fatal is None
