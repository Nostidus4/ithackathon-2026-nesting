# Finals: giác sơ đồ và lập kế hoạch cắt
`DE_THI.md` exam text, `API.md` server contract, `engine/` Rust nesting engine (fork of sparrow, MIT), `server/` planner + API + validator, `web/` React app.

    cd finals/engine && cargo build --release            # rustup: /opt/homebrew/opt/rustup/bin
    cd finals/web && npm install && npm run build
    cd finals && ./run.sh                                  # builds what is missing, then serves http://localhost:8700 (API docs: /api/docs)
    docker build -t cutting-plan finals/ && docker run -p 8700:8700 -v cutplan-data:/data cutting-plan   # Linux amd64 / arm64

Configuration by environment variable (defaults in `server/settings.py`): `CUTPLAN_PORT` 8700, `CUTPLAN_CORES` all cores, `CUTPLAN_DATA_DIR` finals/var (SQLite history, git-ignored), `CUTPLAN_MAX_QUEUED` 12, `CUTPLAN_MAX_PER_CLIENT` 8 (per network address: a room on one Wi-Fi shares it), `CUTPLAN_MAX_JOBS_PER_WORKSPACE` 50, `CUTPLAN_RETENTION_DAYS` 30, `CUTPLAN_MAX_DB_MB` 300, `CUTPLAN_MAX_BUDGET_S` 900, `CUTPLAN_TRUSTED_PROXIES` empty (**set it when the app runs behind a reverse proxy or load balancer**: addresses or CIDR ranges of the proxy; `X-Forwarded-For` is ignored otherwise, so limits per address would count the proxy as one client), `CUTPLAN_ORPHAN_S` 45 (a job nobody polls for this long is stopped, best result kept; 0 = off), `ENGINE_BIN`, `GEMINI_API_KEY` (assistant, optional).
Server layout (`finals/server/`): `app.py` wiring, `routes.py` endpoints, `schemas.py` request/response models, `jobs.py` job service, `scheduler.py` queue, `db/` SQLite (see DATABASE.md), `workspace.py` anonymous cookie sessions, `limits.py`, `job.py` + `runner.py` + `kinds/{plan,marker,renest}.py` the three job kinds, `plans.py` plan metrics, `planner.py`/`core.py` algorithm, `validate.py` independent checker, `assistant.py`.
Tests: `pip install -r requirements-dev.txt && python -m pytest tests` (fake engine, about 1 minute); real-engine demo flow: `CUTPLAN_E2E=1 python experiments/with_lock.py python -m pytest tests/test_e2e_demo.py -s`.

Benchmark: `../.venv/bin/python experiments/bench.py SECONDS MODE [names] ['{"max_length":6000}']` (takes a machine-wide lock).
Experiment matrix (WSL/Linux/macOS; 300 s, 8 processes per run, 2 runs at a time; resumable, results in `runs/<tag>/`):

    python experiments/run_matrix.py --tag base --tier quick|val|full    # 4 dev sets | all 10 | 10 x 3 modes x 3 seeds
    python experiments/report.py runs/base [runs/new]                     # exam-style score; two folders = A/B

Workflow: experiments = issue → branch → results on the issue → merge; UI/UX = straight to main.

Database: `DATABASE.md` (design, privacy, retention). Backup: `python -m server.db backup FILE`, also `check` and `stats`.
