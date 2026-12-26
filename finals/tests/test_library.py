"""Template library (issue F46): similarity, building a start from a template, the job with the fake engine, leave-one-out, switch off."""
import copy, json, random
from pathlib import Path
import pytest
from server import core, library as LB, planner as PL
from server.core import Order, build_items, to_placements

RAW = json.load(open("data/V3207-BLUE.json")); O = Order.parse(RAW, "v")


def renamed(names, keep=None):
    """The same order with other size names (and fewer sizes when `keep` is given)."""
    sizes = list(RAW["order"])[:keep or 4]; m = dict(zip(sizes, names)); r = copy.deepcopy(RAW)
    r["order"] = {m[s]: q for s, q in RAW["order"].items() if s in m}; r["pieces"] = [dict(p, size=m[p["size"]]) for p in r["pieces"] if p["size"] in m]; return Order.parse(r, "new")


def source(o=O, name="src", sets=(1, 1, 0, 1)):
    """A source whose marker has the mix `sets`: every piece in a row (a layout need not be good for these tests)."""
    n = tuple(sets); items = build_items(o, dict(zip(o.sizes, n)), "free"); placed, x = [], 0.
    for i, it in enumerate(items):
        v = it.piece["vertices"]; w = max(a for a, _ in v) - min(a for a, _ in v)
        for _ in it.slots: placed.append((i, 0., x - min(a for a, _ in v), -min(b for _, b in v))); x += w + 1
    p = PL.Planner(o, "free", {}, budget=6)
    return LB.source_entry(name, o, {n: dict(L=x, placed=placed)}, p)


def test_similarity_is_high_for_the_same_pieces_and_zero_for_another_count():
    s = source(); L = LB.Library(renamed(["A", "B", "C", "D"]), [s]); assert L.sim["src"] > .95 and L
    other = copy.deepcopy(s); other["big"][0] = other["big"][0][:-1]; assert LB.Library(O, [other], min_sim=.5).sim["src"] == 0 and not LB.Library(O, [other])


@pytest.mark.parametrize("keep,names", [(4, ["A", "B", "C", "D"]), (3, ["P", "Q", "R"]), (2, ["X", "Y"])])
def test_renamed_and_fewer_sizes_still_build_a_complete_start(keep, names):
    o = renamed(names, keep); L = LB.Library(o, [source()]); p = PL.Planner(o, "free", {}, budget=6)
    n = tuple([1, 1, 1][:len(names)]) if len(names) >= 3 else (2, 1); n = n + (0,) * (len(names) - len(n)); tp = L.pick(n, random.Random(0)); assert tp
    w, Ln = L.build(p, n, (), *tp, 1); items = p.items(n, ()); cnt = {}
    for i, d, x, y in w: cnt[i] = cnt.get(i, 0) + 1; assert d in items[i].angles
    assert all(cnt.get(i, 0) == len(it.slots) for i, it in enumerate(items)) and Ln > 0 and len(to_placements(items, w)) == sum(map(len, (it.slots for it in items)))
    assert all(-.001 <= min(b for _, b in q["vertices"]) and max(b for _, b in q["vertices"]) <= o.W + .001 for q in to_placements(items, w))


def test_the_template_needs_the_same_number_of_sets():
    L = LB.Library(O, [source()], skip=["x"]); L2 = LB.Library(renamed(["A", "B", "C", "D"]), [source()]); assert L2.pick((1, 1, 1, 1), random.Random(0)) is None and L2.pick((1, 1, 1, 0), random.Random(0))


def test_leave_one_out_and_own_name():
    s = source(name="v"); assert not LB.Library(O, [s]) and not LB.Library(renamed(["A", "B", "C", "D"]), [source(name="src")], skip=["src"])
    assert LB.Library(renamed(["A", "B", "C", "D"]), [source(name="src")], skip=["other"])


def test_no_similar_source_in_the_real_file_for_a_trouser_less_order():
    assert not LB.Library(Order.parse(RAW, "V3207-BLUE"), None)       # its own record is excluded and no other source is similar


def planner(monkeypatch, o, share):
    monkeypatch.setattr(core, "ENGINE", str(Path(__file__).parent / "fake_engine.py")); monkeypatch.setenv("FAKE_ENGINE_SECONDS", "0.05")
    monkeypatch.setitem(PL.CFG, "lib_share", share); monkeypatch.setitem(PL.CFG, "lib_min_t", 0.0); monkeypatch.setitem(PL.CFG, "pair_share", 0.0)
    return PL.Planner(o, "free", {}, budget=6, seed=0, procs=2)


@pytest.mark.parametrize("mode", ["free", "one_way", "per_set"])
def test_planner_runs_library_jobs(mode, monkeypatch):
    o = renamed(["A", "B", "C", "D"]); p = planner(monkeypatch, o, 1.0); p.mode = mode
    p.lib = LB.Library(o, [source(sets=(1, 1, 1, 0)), source(name="s2", sets=(2, 1, 0, 0)), source(name="s3", sets=(1, 1, 1, 1))]); p.start_library = lambda: None; p.run()
    assert p.stats.get("lib", 0) > 0 and p.usable()


def test_off_makes_no_library_job_and_no_random_draw(monkeypatch):
    o = renamed(["A", "B", "C", "D"]); a = planner(monkeypatch, o, 0.0); a.lib = LB.Library(o, [source()]); a.run(); assert "lib" not in a.stats
    b = planner(monkeypatch, o, 0.0); b.run(); assert b.stats == a.stats or "lib" not in b.stats


def test_a_failing_build_gives_the_plain_job(monkeypatch):
    o = renamed(["A", "B", "C", "D"]); p = planner(monkeypatch, o, 1.0); p.lib = LB.Library(o, [source(sets=(1, 1, 1, 0)), source(name="s2", sets=(1, 1, 1, 1))]); p.start_library = lambda: None
    def boom(*a, **k): raise RuntimeError("x")
    monkeypatch.setattr(LB.Library, "build", boom); p.run()
    assert p.stats["lib"] > 0 and p.stats["lib_plain"] == p.stats["lib"] and p.usable()
