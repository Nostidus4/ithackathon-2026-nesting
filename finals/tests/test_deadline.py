"""The whole plan job ends inside its budget also for big orders, a short table and every mode (issue F53, judging limit 10 minutes), fake engine."""

import time
import pytest
from conftest import rectangle
from server.runner import run_job

BUDGET = 20


def big_input(qty=5000, W=1500):
    """4 sizes x 8 piece types, `qty` garments per size (4 x 5000 = 20000 sets in all)."""
    order = {s: qty for s in ("S", "M", "L", "XL")}
    base = {"S": 100, "M": 110, "L": 120, "XL": 130}
    pieces = [
        {"id": f"P{k}", "size": s, "quantity": 1 + k % 2, "vertices": rectangle(base[s] + 20 * k, 60 + 25 * k)}
        for s in order
        for k in range(8)
    ]
    return {"W": W, "order": order, "pieces": pieces}


@pytest.mark.parametrize("mode", ["free", "per_set", "one_way"])
def test_budget_holds_for_20000_sets_and_a_3000_mm_table(mode):
    req = {
        "kind": "plan",
        "input": big_input(),
        "name": "deadline",
        "mode": mode,
        "time_budget_s": BUDGET,
        "limits": {"max_layers": None, "max_sets": None, "max_length": 3000},
    }
    t = time.time()
    job = run_job(req)
    wall = time.time() - t
    assert wall < BUDGET + 1.5, (mode, wall, job.status, job.error)
    assert job.status == "done" and job.plans and job.error is None
