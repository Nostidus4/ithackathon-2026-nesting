"""Generator of the held-out orders (experiments/f22_holdout.py) on small synthetic kits; no official data."""
import hashlib, json, math, sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import f22_holdout as H                      # noqa: E402
from server.core import Order                # noqa: E402


def star(rng, w, h, m=14):
    """A random star-shaped (therefore simple) polygon in a w x h box."""
    a = (np.arange(m) + rng.uniform(.1, .9, m)) / m * 2 * math.pi; r = rng.uniform(.45, 1, m); v = np.c_[r * np.cos(a), r * np.sin(a)]; v = (v - v.min(0)) / np.ptp(v, axis=0) * (w, h)
    return [[round(float(x), 3), round(float(y), 3)] for x, y in v]


def kit(seed):
    rng = np.random.default_rng(seed); return [{"id": f"p{i}", "quantity": int(rng.integers(1, 4)), "vertices": star(rng, *rng.uniform(80, 500, 2))} for i in range(int(rng.integers(3, 8)))]


def known():
    """One known style in 4 sizes, every step 2 % longer and 5 % wider."""
    ps = kit(999); return [{"W": 1500, "order": dict.fromkeys(H.SIZES, 10), "pieces": [q for i, s in enumerate(H.SIZES) for q in H.grade(ps, s, (1.02 ** i, 1.05 ** i))]}]


def sources(n=40): return [(f"set_{i}", kit(i)) for i in range(n)]


@pytest.fixture(scope="module")
def orders(): return H.generate(sources(), known(), 20, 3)[0]


def test_grading_steps_are_measured():
    assert H.grading_steps(known()) == pytest.approx(np.array([[1.02, 1.05]] * 3), abs=1e-4)


def test_signature_ignores_position_grading_turning_and_start_vertex():
    a = kit(1); b = H.grade(a, "XL", (1.06, 1.2))
    for p in b: v = [[-x + 300, -y + 70] for x, y in p["vertices"]]; p["vertices"] = v[3:] + v[:3]
    assert H.similarity(H.signature(a), H.signature(b[::-1])) > .99
    assert H.similarity(H.signature(a), H.signature(kit(2))) < H.SAME


def test_duplicates_are_left_out():
    kn = known(); twin = [("twin_of_known", H.grade(H.kits(kn[0])["M"], "M", (1.03, .96))), ("twin_of_0", H.grade(kit(0), "M", (1.05, 1.1)))]
    names = [m["source"] for _, _, m in H.generate(twin + sources(5), kn, 6 - 1, 1)[0]]
    assert "twin_of_known" not in names and len({"twin_of_0", "set_0"} & set(names)) == 1 and len(set(names)) == 5
    with pytest.raises(SystemExit): H.generate(twin + sources(5), kn, 6, 1)


def test_orders_are_feasible_and_follow_the_manifest(orders):
    src = dict(sources())
    for _, d, m in orders:
        assert set(d) == {"W", "order", "pieces"} and 1300 <= d["W"] <= 1800 and not H.problems(d, m["mode"], m["limits"])
        o = Order.parse(json.loads(H.dump(d))); ps = src[m["source"]]; assert o.sizes == list(m["scale"])
        for s, (fx, fy) in m["scale"].items():
            for p, q in zip(ps, o.by_size[s], strict=True):                     # same vertex order, one pair of factors for all pieces of a size
                assert p["quantity"] == q["quantity"] and np.array(q["vertices"]) == pytest.approx(np.array(p["vertices"]) * (fx, fy), abs=6e-4)
                assert q["vertices"] == [[round(x, 3), round(y, 3)] for x, y in q["vertices"]]


def test_variety(orders):
    M = [m for *_, m in orders]; tot = [sum(m["order"].values()) for m in M]
    assert {len(m["order"]) for m in M} == {1, 2, 3, 4} and {m["mode"] for m in M} == {"free", "per_set", "one_way"} and min(tot) < 80 and max(tot) > 1000
    assert {k for m in M for k in m["limits"]} == {"max_length", "max_sets", "max_layers"} and sum(bool(m["limits"]) for m in M) < 10
    assert any(q % 2 for m in M for q in m["order"].values())


def test_problems_are_found():
    sq = lambda w, h: [[0, 0], [w, 0], [w, h], [0, h]]; d = lambda v: {"W": 1300, "order": {"M": 5}, "pieces": [{"id": "a", "size": "M", "quantity": 1, "vertices": v}]}
    assert not H.problems(d(sq(300, 200)), "free", {"max_length": 400})
    assert H.problems(d(sq(300, 1301)), "free", {}) and H.problems(d(sq(300, 200)), "free", {"max_length": 310})
    assert H.problems(d([[0, 0], [100, 100], [100, 0], [0, 100]]), "free", {})


def test_same_seed_gives_identical_files(tmp_path):
    st = H.grading_steps(known())
    for t in ("a", "b"): H.write(tmp_path / t, H.generate(sources(), known(), 6, 5)[0], 5, st)
    A, B = ({f.name: f.read_bytes() for f in (tmp_path / t).iterdir()} for t in ("a", "b")); assert A == B and len(A) == 7
    for m in json.loads(A["manifest.json"])["orders"]: assert m["sha256"] == hashlib.sha256(A[m["file"]]).hexdigest()
    assert [m["source"] for *_, m in H.generate(sources(), known(), 6, 6)[0]] != [m["source"] for m in json.loads(A["manifest.json"])["orders"]]


def test_refuses_to_write_into_a_repository(tmp_path):
    (tmp_path / ".git").write_text("gitdir: x")
    with pytest.raises(SystemExit): H.write(tmp_path / "out", [], 0, H.grading_steps(known()))
    assert not (tmp_path / "out").exists()
