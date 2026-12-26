"""Finished jobs (request + result) in SQLite from the standard library. Small on purpose: the oldest jobs beyond a cap are deleted."""
from __future__ import annotations
import json, sqlite3, threading
from pathlib import Path
from typing import Callable, Optional
from .job import INTERRUPTED_TEXT, Job

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, outcome TEXT,
  created_at REAL NOT NULL, finished_at REAL, elapsed_s REAL NOT NULL DEFAULT 0,
  settings TEXT NOT NULL, efficiency REAL, fabric_m REAL, n_markers INTEGER,
  request TEXT NOT NULL, state TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS jobs_created ON jobs (created_at DESC);
"""
ACTIVE = ("queued", "running")


def settings_summary(req: dict) -> dict:
    return {"mode": req["mode"], "limits": req["limits"], "time_budget_s": req["time_budget_s"]}


def _headline(state: dict) -> tuple[Optional[float], Optional[float], Optional[int]]:
    """(efficiency %, fabric m, markers) of the first plan (the recommended one), or Nones."""
    if not state["plans"]: return None, None, None
    m = state["plans"][0]["metrics"]; return m["efficiency"], m["total_fabric_m"], m["n_markers"]


class JobStore:
    def __init__(self, path: Path, max_jobs: int):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.max_jobs = max_jobs; self._lock = threading.RLock()
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        with self._lock:
            self._db.execute("PRAGMA journal_mode=WAL"); self._db.execute("PRAGMA synchronous=NORMAL"); self._db.executescript(SCHEMA)

    def close(self):
        with self._lock: self._db.close()

    # ---- writing
    def save(self, job: Job):
        """Insert or update a job with its current state (called when it ends and as a checkpoint while it runs)."""
        state = job.state(); eff, fabric, markers = _headline(state)
        with self._lock, self._db:
            self._db.execute(
                "INSERT INTO jobs (id, name, kind, status, outcome, created_at, finished_at, elapsed_s, settings, efficiency, fabric_m, n_markers, request, state) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET status=excluded.status, outcome=excluded.outcome, finished_at=excluded.finished_at, "
                "elapsed_s=excluded.elapsed_s, efficiency=excluded.efficiency, fabric_m=excluded.fabric_m, n_markers=excluded.n_markers, state=excluded.state",
                (job.id, job.name, job.kind, job.status, job.outcome, job.created_at, job.t1, state["elapsed_s"], json.dumps(settings_summary(job.req)),
                 eff, fabric, markers, json.dumps(job.req, separators=(",", ":")), json.dumps(state, separators=(",", ":"))))
            self._prune()

    def _prune(self):
        self._db.execute("DELETE FROM jobs WHERE id IN (SELECT id FROM jobs WHERE status NOT IN ('queued','running') "
                         "ORDER BY created_at DESC LIMIT -1 OFFSET ?)", (self.max_jobs,))

    # ---- reading
    def state(self, job_id: str) -> Optional[dict]:
        with self._lock: row = self._db.execute("SELECT state FROM jobs WHERE id=?", (job_id,)).fetchone()
        return json.loads(row["state"]) if row else None

    def request(self, job_id: str) -> Optional[dict]:
        with self._lock: row = self._db.execute("SELECT request FROM jobs WHERE id=?", (job_id,)).fetchone()
        return json.loads(row["request"]) if row else None

    def recent(self, limit: int) -> list[dict]:
        with self._lock:
            rows = self._db.execute("SELECT id, name, kind, status, outcome, settings, efficiency, fabric_m, n_markers, elapsed_s, created_at, finished_at "
                                    "FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [{"job_id": r["id"], "name": r["name"], "kind": r["kind"], "status": r["status"], "outcome": r["outcome"], "settings": json.loads(r["settings"]),
                 "efficiency": r["efficiency"], "total_fabric_m": r["fabric_m"], "n_markers": r["n_markers"], "elapsed_s": r["elapsed_s"],
                 "created_at": r["created_at"], "finished_at": r["finished_at"]} for r in rows]

    def count(self) -> int:
        with self._lock: return self._db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]

    # ---- after a restart
    def mark_interrupted(self, plan_from_checkpoint: Callable[[dict, dict], Optional[dict]]) -> int:
        """Jobs left queued or running by a stopped server cannot continue. Mark them interrupted; keep the last best layout
        as a plan when there is one (plan_from_checkpoint builds it from the request and the saved state)."""
        with self._lock:
            rows = self._db.execute(f"SELECT id, request, state FROM jobs WHERE status IN ({','.join('?' * len(ACTIVE))})", ACTIVE).fetchall()
            for r in rows:
                state = json.loads(r["state"]); plan = None
                if state.get("preview") and not state["plans"]:
                    try: plan = plan_from_checkpoint(json.loads(r["request"]), state)
                    except Exception: plan = None          # a damaged checkpoint must not stop the server from starting
                if plan: state["plans"] = [plan]
                state.update(status="done" if plan else "error", error=None if plan else INTERRUPTED_TEXT, phase="Bị gián đoạn", progress=1.0,
                             outcome="interrupted", interrupted=True, ahead=0)
                eff, fabric, markers = _headline(state)
                with self._db:
                    self._db.execute("UPDATE jobs SET status=?, outcome='interrupted', efficiency=?, fabric_m=?, n_markers=?, state=? WHERE id=?",
                                     (state["status"], eff, fabric, markers, json.dumps(state, separators=(",", ":")), r["id"]))
        return len(rows)
