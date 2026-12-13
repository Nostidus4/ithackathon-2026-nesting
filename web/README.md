# Dashboard & Layout Viewer

Static site (vanilla JS + SVG/Canvas, no dependencies, no backend).

## Build data (re-runnable; picks up whatever runs exist)
    cd /Users/mac/Documents/ITHackathon
    .venv/bin/python experiments/dashboard/build_data.py

Writes `web/data/summary.json` and `web/data/layouts/<set>.json` (best run per algorithm family + trivial_shelf only; placements stored as rigid transforms of the input pieces, so files are small).

## Serve
    python3 -m http.server -d web 8000
    # open http://localhost:8000

(Do not open index.html via file://, `fetch` needs HTTP.)

## Notes
- Families are grouped by run-name prefix; the best run per family = highest mean n/UB among runs with 0 invalid (preferring runs covering >=90% of the family's max instance count).
- `sparrow_ref` has no CSV: it is read from `results/bench/sparrow_ref/*_summary.jsonl`.
- Uploaded files are never validated; the viewer shows "chưa kiểm tra".
