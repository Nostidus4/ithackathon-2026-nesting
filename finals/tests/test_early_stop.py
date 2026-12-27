"""Stopping before the first plan is reported as a stop, not as an impossible order; a real impossibility keeps its own message."""

import pytest
from server import runner
from server.job import Job
from server.planner import Infeasible
from server.schemas import JobRequest

REQ = {
    "kind": "plan",
    "input": {
        "W": 100,
        "order": {"S": 1},
        "pieces": [{"id": "a", "size": "S", "quantity": 1, "vertices": [[0, 0], [50, 0], [50, 50], [0, 50]]}],
    },
}


@pytest.mark.parametrize(
    "stopped, text, early",
    [
        (True, "Không tìm được sơ đồ hợp lệ với giới hạn đã nhập (cỡ S).", True),
        (False, "Không tìm được sơ đồ hợp lệ với giới hạn đã nhập (cỡ S).", False),
        (True, "Chi tiết a lớn hơn khổ vải", False),
    ],
)
def test_early_stop(monkeypatch, stopped, text, early):
    def run(job):
        job.stop_flag = stopped
        raise Infeasible(text)

    monkeypatch.setitem(runner.RUNNERS, "plan", run)
    job = Job(JobRequest(**REQ).model_dump())
    runner.execute(job)
    assert (
        job.status == "infeasible"
        and job.outcome == ("stopped" if stopped else "completed")
        and job.error == (runner.EARLY_STOP if early else text)
    )
