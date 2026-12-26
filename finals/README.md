# Finals: giác sơ đồ và lập kế hoạch cắt
`DE_THI.md` exam text, `API.md` server contract, `engine/` Rust nesting engine (fork of sparrow, MIT), `server/` planner + API + validator, `web/` React app.

    cd finals/engine && cargo build --release            # rustup: /opt/homebrew/opt/rustup/bin
    cd finals/web && npm install && npm run build
    cd finals && ../.venv/bin/python -m uvicorn server.app:app --port 8700    # open http://localhost:8700

Benchmark: `../.venv/bin/python experiments/bench.py SECONDS MODE [names] ['{"max_length":6000}']` (takes a machine-wide lock).
Workflow: experiments = issue → branch → results on the issue → merge; UI/UX = straight to main.
