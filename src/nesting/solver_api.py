"""Solver interface every algorithm experiment implements.

    def solve(instance: nesting.Instance, time_limit_s: float, seed: int) -> nesting.Solution

Semantics
  * `instance`: loaded Instance (L, W, pieces[], A_set, UB_area).
  * `time_limit_s`: WALL-CLOCK budget for the whole call; the bench harness hard-kills the
    process at time_limit_s + 5 s and then scores the instance as n=0 (timeout).
    Solvers must watch the clock and return in time.
  * `seed`: RNG seed; solve must be deterministic given (instance, seed) apart from time.
  * Return a Solution (list of Placement(set_id, type_index, theta, tx, ty) with
    Q = T + Rot(theta).(P - G), see nesting.solution).  Include ONLY complete sets
    (use Solution.complete_sets(instance) if unsure): one incomplete set invalidates
    the whole file.  Keep a >= 1.0 + small margin (e.g. offset radius 0.5 + 1e-4).
  * Single process is assumed per solve unless the experiment documents otherwise
    (bench --workers parallelises across instances).
"""
from typing import Protocol

from .instance import Instance
from .solution import Solution


class Solver(Protocol):
    def __call__(self, instance: Instance, time_limit_s: float, seed: int) -> Solution: ...


def solve(instance: Instance, time_limit_s: float, seed: int) -> Solution:  # reference stub
    raise NotImplementedError("implement your own solve(); see module docstring")
