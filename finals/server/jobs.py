"""Job service: what the HTTP routes call. Ties together the queue (who runs when), the store (what survives a restart) and the plan builder."""
from __future__ import annotations
import logging, os, time
from typing import Optional
from . import core
from .core import Order
from .job import Job
from .plans import build_plan
from .scheduler import JobQueue, QueueFull
from .schemas import JobRequest
from .settings import Settings
from .storage import JobStore

log = logging.getLogger("cutplan.jobs")
__all__ = ["JOBS", "JobService", "QueueFull", "StoredJob", "BudgetError"]


class BudgetError(ValueError): pass


class StoredJob:
    """A finished job read back from the database. Same read interface as Job where the API and the assistant need it."""

    def __init__(self, state: dict, store: JobStore):
        self._state, self._store = state, store; self.id = state["job_id"]; self.finished = True

    def state(self) -> dict: return self._state

    @property
    def req(self) -> dict: return self._store.request(self.id) or {}


class JobService:
    def __init__(self, settings: Settings):
        self.settings = settings; self.started = time.time()
        self.store = JobStore(settings.data_dir / "jobs.db", settings.max_stored_jobs)
        n = self.store.mark_interrupted(_plan_from_checkpoint)
        if n: log.warning("%d job(s) were running when the server stopped; marked as interrupted", n)
        self.queue = JobQueue(settings, self.store)

    def close(self):
        self.queue.shutdown(); self.store.close()

    # ---- jobs
    def submit(self, request: JobRequest, client: str) -> Job:
        """ValueError / BudgetError -> 400, QueueFull -> 429."""
        lo, hi = self.settings.min_budget_s, self.settings.max_budget_s
        if not lo <= request.time_budget_s <= hi: raise BudgetError(f"time_budget_s phải từ {lo} đến {hi} giây")
        job = Job(request.model_dump(), client)
        self.queue.submit(job)
        return job

    def get(self, job_id: str) -> Optional[Job | StoredJob]:
        live = self.queue.live(job_id)
        if live is not None: return live
        state = self.store.state(job_id)
        return StoredJob(state, self.store) if state else None

    def stop(self, job: Job | StoredJob) -> dict:
        if isinstance(job, Job): self.queue.stop(job)
        return job.state()

    def recent(self, limit: int) -> list[dict]: return self.store.recent(limit)

    def health(self) -> dict:
        present = os.path.isfile(core.ENGINE) and os.access(core.ENGINE, os.X_OK)
        return {"status": "ok" if present else "degraded", "version": self.settings.version, "engine_present": present, "cores": self.settings.cores,
                "queue_length": self.queue.length, "running": self.queue.busy, "max_queued": self.settings.max_queued,
                "stored_jobs": self.store.count(), "uptime_s": int(time.time() - self.started)}


def _plan_from_checkpoint(req: dict, state: dict) -> Optional[dict]:
    """The best layout a marker / re-nest job had when the server stopped, as a plan (same checks as a finished job)."""
    if req["kind"] not in ("marker", "renest"): return None
    preview = state["preview"]; order = Order.parse({**req["input"], "order": preview["counts"]}, req.get("name") or "")
    pieces = req["piece_rot"] if req["mode"] == "free" else []
    plan_id, name = ("M1", "Sơ đồ theo tỷ lệ cỡ") if req["kind"] == "marker" else ("R1", "Sơ đồ giác lại")
    return build_plan(order, req, req["limits"], req["mode"], pieces, [(preview["counts"], 1, preview["placements"])], plan_id=plan_id, name=name,
                      description="Sơ đồ tốt nhất trước khi máy chủ dừng", recommended=True, whole_order=False, minutes=state["elapsed_s"] / 60)


class JobRegistry(dict):
    """`JOBS.get(id)` for the assistant: a job by id, live or stored. Items put in by hand win (the assistant tests rely on that)."""
    service: Optional[JobService] = None

    def get(self, job_id, default=None):
        if job_id in self: return self[job_id]
        found = self.service.get(job_id) if self.service and isinstance(job_id, str) else None
        return default if found is None else found


JOBS = JobRegistry()
