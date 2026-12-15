"""Module tiling restricted to piece angles {0,180} (baselines/module_tiling, same config as `best` but ANGLES2)."""
from baselines.module_tiling.solver import make_solver, ANGLES2
solve = make_solver(ms=(1, 2, 3), rows=(1,), cluster=False, angles=tuple(ANGLES2), name="best_r2")
