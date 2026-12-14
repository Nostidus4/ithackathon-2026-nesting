# Circle quality benchmark — setup (no measurement yet)

Purpose: measure how well `kas` handles circle pieces (hidden tests may contain them; train has none). Measurement only, not tuning.

* Data: `data/synthetic_circles/` (20 instances, generator + manifest + README). Polygons from train sets (read-only), circles synthetic.
* Bounds: `experiments/circles/bounds.py` -> `results/bench/circles/bounds.jsonl`.
  * `ub_area` = floor(L*W/A_kit); `ub_offset_circles` = same with circle area pi(r+0.5)^2; `ub_offset_all` = polygons buffered by 0.5 too (shapely).
  * Circle-only: `hex_n` = constructive reference. Largest-first gravity-drop into rows (rows alternate a shift of one effective radius so equal circles nest hexagonally), effective radius r+0.5, binary search on kit count n over the multiset n x kit; the placement for the best n is validated by `nesting.validate` (all valid). It is a weak LOWER reference (0.60-0.76 of UB), not an optimum; true hex density ceiling is pi/(2 sqrt3)=0.9069 (`density_ceiling_n` = floor(0.9069*L*W / inflated kit area), an upper-ish estimate valid only for infinite plane; boundary losses make it unreachable).
  * `shelf_n` = baselines/trivial_shelf.py (bbox shelf, no rotation), validated.
* Harness: `PYTHONPATH=src .venv/bin/python experiments/circles/run.py --tag T --time 100 [--only a,b] [--wait]`; runs kas one instance at a time, validates with nesting.validate and the node oracle, writes `results/bench/circles/T.{jsonl,csv}` and per-instance outputs/logs.
* Validator circle support: `nesting.validate` and `nesting.oracle` both handle circles (center-only output, circle-polygon distance corrections, oracle circleRadius). Nothing missing found; the hex references validate (valid=True).

Smoke test: NOT run. The idle gate (no `kas` process and 1-min load < 4) was never met in ~17 min of polling (load 8-15, one foreign kas running); the waiter was killed. Run later: `PYTHONPATH=src .venv/bin/python experiments/circles/run.py --tag smoke10 --time 10 --only c100_small,c10_small --wait`.
