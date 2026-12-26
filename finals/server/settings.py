"""Server configuration, read once from environment variables (all optional, defaults suit a single demo machine).

  CUTPLAN_HOST / CUTPLAN_PORT   address for run.sh / `python -m server`      0.0.0.0 / 8700
  CUTPLAN_CORES                 cores the optimiser may use (all by default)  os.cpu_count()
  CUTPLAN_DATA_DIR              where the SQLite history lives                finals/var
  CUTPLAN_MAX_STORED_JOBS       finished jobs kept in the history             100
  CUTPLAN_MAX_QUEUED            jobs waiting in the queue, all clients        12
  CUTPLAN_MAX_PER_CLIENT        queued + running jobs of one address          8   (a whole room behind one Wi-Fi is one address)
  CUTPLAN_PUBLIC_HISTORY        1 = GET /api/jobs lists everybody's jobs      0
  CUTPLAN_MAX_BODY_MB           request body size limit                       8
  CUTPLAN_MAX_BUDGET_S          longest time budget a job may ask for         900
  CUTPLAN_LOG_LEVEL             DEBUG / INFO / WARNING                        INFO
  ENGINE_BIN                    nesting engine binary                         finals/engine/target/release/marker
"""
from __future__ import annotations
import os
from dataclasses import dataclass
from pathlib import Path

VERSION = "1.0.0"
ROOT = Path(__file__).resolve().parents[1]      # finals/


def _int(name: str, default: int, low: int = 1) -> int:
    try: return max(low, int(os.environ.get(name, default)))
    except ValueError: return default


@dataclass(frozen=True)
class Settings:
    host: str
    port: int
    cores: int
    data_dir: Path
    max_stored_jobs: int
    max_queued: int
    max_per_client: int
    max_body_bytes: int
    max_budget_s: int
    min_budget_s: int
    log_level: str
    public_history: bool = False
    version: str = VERSION

    @staticmethod
    def from_env() -> "Settings":
        return Settings(
            host=os.environ.get("CUTPLAN_HOST", "0.0.0.0"), port=_int("CUTPLAN_PORT", 8700),
            cores=_int("CUTPLAN_CORES", os.cpu_count() or 4), data_dir=Path(os.environ.get("CUTPLAN_DATA_DIR") or ROOT / "var"),
            max_stored_jobs=_int("CUTPLAN_MAX_STORED_JOBS", 100), max_queued=_int("CUTPLAN_MAX_QUEUED", 12, 0),
            max_per_client=_int("CUTPLAN_MAX_PER_CLIENT", 8), max_body_bytes=_int("CUTPLAN_MAX_BODY_MB", 8) * 1024 * 1024,
            max_budget_s=_int("CUTPLAN_MAX_BUDGET_S", 900, 5), min_budget_s=_int("CUTPLAN_MIN_BUDGET_S", 5),
            log_level=os.environ.get("CUTPLAN_LOG_LEVEL", "INFO").upper(),
            public_history=os.environ.get("CUTPLAN_PUBLIC_HISTORY", "0") == "1")


SETTINGS = Settings.from_env()
# the planner reads its core count from SOLVER_PROCS when it is imported, so this module must be imported first
os.environ.setdefault("SOLVER_PROCS", str(SETTINGS.cores))
