"""Builders for database tests: a plan dict in the shape the web app shows, without running a solver."""

import random
from server.core import SIZES
from server.job import Job
from server.schemas import JobRequest
from conftest import job_body, tiny_input


def placements(n=6, seed=0, marker_id=1):
    rnd = random.Random(seed)
    out = []
    for i in range(n):
        x, y = rnd.uniform(0, 3000), rnd.uniform(0, 1400)
        out.append(
            {
                "marker_id": marker_id,
                "set_id": 1 + i % 2,
                "size": "S",
                "piece_id": f"R{i % 3}",
                "rotation": rnd.choice((0, 180)),
                "vertices": [
                    [x, y],
                    [x + rnd.uniform(1, 90), y],
                    [x + rnd.uniform(1, 90), y + rnd.random() * 1e-9 + 100],
                    [x, y + 100.123456789012345],
                ],
            }
        )
    return out


def plan(code="P1", efficiency=85.5, fabric=12.5, seed=0, recommended=True):
    pl = placements(seed=seed)
    marker = {
        "marker_id": 1,
        "counts": {"S": 2, "M": 0, "L": 0, "XL": 0},
        "spreads": [60, 40],
        "layers": 100,
        "length_mm": 3000.123456789,
        "efficiency": efficiency,
        "placements": pl,
    }
    return {
        "id": code,
        "name": "Tiết kiệm vải nhất",
        "description": "d",
        "recommended": recommended,
        "markers": [marker],
        "metrics": {
            "n_markers": 1,
            "n_spreads": 2,
            "total_fabric_m": fabric,
            "efficiency": efficiency,
            "consumption_avg_m": 0.0625,
            "consumption_by_size": {"S": 0.0625},
            "waste_m": 1.8,
            "time_min": 0.5,
        },
        "suggested": {"max_layers": 60, "max_sets": 2, "max_length": 3010},
        "suggested_source": {"max_layers": "auto", "max_sets": "auto", "max_length": "auto"},
        "validation": {"ok": True, "errors": [], "max_overlap_mm": 0.0, "max_outside_mm": 0.0},
    }


def request(name="t", kind="plan", order=None, **extra):
    extra = {**({"counts": None} if kind == "marker" else {}), **extra}
    return JobRequest(**job_body(kind, name=name, input=tiny_input(order or {"S": 10, "M": 10}), **extra)).model_dump()


def state_for(job_id, plans, status="done", **extra):
    return {
        "job_id": job_id,
        "kind": "plan",
        "status": status,
        "error": None,
        "phase": "Hoàn tất",
        "progress": 1.0,
        "elapsed_s": 12.5,
        "log": [{"t": 1.0, "msg": "x"}],
        "trace": [{"t": 1.0, "efficiency": 80.1}],
        "plans": plans,
        "ahead": 0,
        "preview": None,
        "mixes": None,
        "outcome": "completed",
        "interrupted": False,
        "time_budget_s": 180.0,
        **extra,
    }


def add_finished(db, workspace_id, n, efficiency=85.0, req=None):
    """Insert n finished jobs with one plan each; returns their ids."""
    from server.db import jobs_repo

    ids = []
    with db.write() as c:
        for i in range(n):
            jid = f"job{workspace_id:03d}{i:05d}"
            jobs_repo.insert_finished_job(
                c,
                workspace_id,
                req or request(name=f"n{i}"),
                state_for(jid, [plan(efficiency=efficiency + i % 5, fabric=10 + i % 7, seed=i)]),
                1_700_000_000.0 + i,
            )
            ids.append(jid)
    return ids
