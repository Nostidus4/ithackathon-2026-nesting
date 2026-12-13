import csv
import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BENCH = os.path.join(ROOT, "experiments", "harness", "bench.py")


def run(solver, tmp, t, extra=()):
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "tests"))
    out = os.path.join(str(tmp), "r.csv")
    r = subprocess.run([sys.executable, BENCH, "--solver", solver, "--split", "33,37", "--time", str(t),
                        "--workers", "2", "--out", out, *extra], capture_output=True, text=True, env=env)
    assert r.returncode == 0, r.stderr
    return list(csv.DictReader(open(out))), r.stdout


def test_bench_trivial_with_oracle(tmp_path):
    rows, so = run("baselines.trivial_shelf:solve", tmp_path, 5, ["--oracle"])
    assert len(rows) == 2 and all(r["valid"] == "True" and r["oracle_valid"] == "True" for r in rows)
    assert "mean n/UB" in so


def test_bench_timeout_is_killed(tmp_path):
    rows, _ = run("sleepy_solver:solve", tmp_path, 1)
    assert all(r["status"] == "timeout" and r["n"] == "0" and r["valid"] == "False" for r in rows)
    assert all(float(r["runtime_s"]) < 12 for r in rows)


def test_viz(tmp_path):
    sys.path.insert(0, os.path.join(ROOT, "baselines"))
    import trivial_shelf
    from nesting import load_instance
    from nesting.viz import plot_solution
    inst = load_instance(os.path.join(ROOT, "data/official_repo/train/set_000033.json"))
    p = tmp_path / "a.png"
    plot_solution(inst, trivial_shelf.solve(inst, 1, 0), str(p))
    assert p.stat().st_size > 5000
