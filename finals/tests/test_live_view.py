"""The page gets the marker being nested from the first second, and a failing picture never stops the search."""

import json, pathlib
import server.planner as PL
from server.core import Order

RAW = json.loads((pathlib.Path(__file__).parents[1] / "data/44720.json").read_text(encoding="utf8"))


def plan(show):
    p = PL.Planner(Order.parse(RAW, "t"), "free", {}, budget=6, seed=0, procs=2, on_layout=show)
    p.run()
    return p


def test_layouts_arrive_before_the_first_plan():
    seen = []
    p = plan(lambda q, n, fl, placed: seen.append((q.best_u, sum(n), len(placed))))
    assert p.best_u > 0 and seen and not seen[0][0]  # the first picture came while there was no plan yet
    for _, sets, pieces in seen:
        assert pieces == sets * sum(int(x["quantity"]) for x in RAW["pieces"] if x["size"] == "S")


def test_a_failing_picture_does_not_stop_the_search():
    def broken(*a):
        raise RuntimeError("no picture")

    p = plan(broken)
    assert p.best_u > 0 and "no picture" in p.last_err
