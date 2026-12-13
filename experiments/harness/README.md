# Nesting research harness

Package `nesting` lives in `src/nesting/` (tests add `src/` to `sys.path`; for scripts use `PYTHONPATH=src`).
Python: `/Users/mac/Documents/ITHackathon/.venv/bin/python` (added: pytest 9.2.0, pyclipper 1.4.0, psutil 7.2.2; numba not installed - Python 3.15).

| module | purpose |
|---|---|
| `instance.py` | `load_instance(path)` -> `Instance(L,W,pieces[],A_set,UB_area)`; `PieceType(id,quantity,polygon|radius,area,centroid G,rmax,bbox)` |
| `solution.py` | `Placement(set_id,type_index,theta,tx,ty)`, `Q = T + Rot(theta)(P-G)` (G = area centroid, T = where G lands; circles: T = centre); `Solution.write_json/read_json/complete_sets`, `materialise` |
| `validate.py` | exact-spec validator on OUTPUT JSON (`validate(inst, dict_or_path, method="auto"|"exact")`) |
| `oracle.py` + `experiments/harness/node_oracle.js` | original demo-checker worker (`xt`) run in node as independent oracle |
| `geometry.py` | `rotate`, `bbox`, `area`, `centroid`, `outer_offset` (conservative Minkowski with disk), `simplify_outer` |
| `solver_api.py` | the `solve` signature |
| `viz.py` | `plot_solution(inst, sol, "out.png")` |

## Adding a solver
Create e.g. `src/experiments_x/my_algo.py` or `baselines/my_algo.py` (any importable module) with

```python
def solve(instance, time_limit_s, seed):   # -> nesting.Solution
    sol = Solution()
    sol.add(set_id, type_index, theta_rad, tx, ty)   # Q = T + Rot(theta)(P-G)
    return sol.complete_sets(instance)
```
Only complete sets must be emitted (one incomplete set => whole file invalid). Keep >= 1 mm
(+ margin, e.g. offset radius 0.5+1e-4) between ALL pieces including different sets.
`time_limit_s` is wall-clock; bench hard-kills at time+5 s.

## Running
```
PYTHONPATH=src .venv/bin/python experiments/harness/bench.py \
   --solver baselines.trivial_shelf:solve --split mini_30 --time 120 --seed 0 --workers 4 \
   --out results/bench/NAME.csv [--oracle] [--limit K]
```
`--split`: `mini_30|dev|eval|all`, or a comma list of names/ints (`set_000033,37`). Module search path
includes repo root, `src/`, `baselines/` (add your dir under the repo root: `--solver pkg.mod:fn`).
Outputs: CSV (set, n, UB_area, n_over_UB, util, valid, oracle_valid, runtime_s, peak_rss_mb, seed,
solver_hash, status, first_error) + `results/bench/NAME/<set>.json`. Summary: mean n/UB, mean util,
#invalid, mean runtime. `status` in {ok, invalid, timeout, crash}. `runtime_s` is the solver's own time
(wall time of the subprocess if killed). Validation runs in the parent after the solve (not counted).

Validate/inspect a file: `validate(load_instance(p), "results/bench/NAME/set_000033.json")`.
Tests: `.venv/bin/python -m pytest tests -q`.

## Notes
* Validator thresholds mirror the official worker: bounds eps 1e-6, gap fail iff dist + 1e-10 < 0.999999.
* Output vertices are written with 10 decimals; validate the written file, not in-memory floats.
* Oracle and validator share the rigid-fit recovery of (theta,T); the oracle then recomputes vertices
  itself with the worker's `F`, so it is independent for bounds/gap/kit logic, not for the fit.
* The official demo checker has no congruence check; the real judge's fit is only known from the spec.
