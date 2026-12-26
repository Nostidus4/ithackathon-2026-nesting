"""Statistics and rules of experiments/f22_chain.py on synthetic data (no engine)."""
import sys
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import pytest
pytest.importorskip("resource")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import f22_chain as X                        # noqa: E402

NAMES = [f"o{i}" for i in range(10)]


def step1(slope, noise, seed=0):
    """Length after = group level + slope * length before + noise; the group level varies much more than the effect."""
    r = np.random.default_rng(seed); out = []
    for name in NAMES:
        for g in range(4):
            level = r.normal(96, 2); before = [97.0, 102.0, 98.0, 99.0, 100.0, 101.0]
            out += [{"name": name, "group": g, "k": k, "seed": s, "sum": 1000.0, "before": 10 * b, "after": 10 * (level + slope * (b - 99.5) + r.normal(0, noise))} for k, b in enumerate(before) for s in range(2)]
    return out


def step2(effect, noise=.2, seed=0):
    """effect: arm -> shortening in %."""
    r = np.random.default_rng(seed); out = []
    for name in NAMES:
        bias = r.normal(0, 1)
        for n in ((1, 1, 1, 1), (2, 2, 1, 1), (2, 2, 2, 2)):
            for s in range(2):
                out.append({"name": name, "n": n, "seed": s, "sum": 5000.0, "arms": {a: {"L": 5000 * (1 - (2 + bias + effect.get(a, 0) + r.normal(0, noise)) / 100), "inv": 0, "wall": 60, "cpu": 60} for a in X.ARMS}})
    return out


def test_step1_known_effect():
    s = X.step1_stats(step1(.3, .1), reps=300)
    assert s["groups"] == 40 and not s["bad"]
    assert s["slope"][0] == pytest.approx(.3, abs=.05) and s["slope"][1] < .3 < s["slope"][2] + .02
    assert s["rho"][1] > .8 and s["practical"][0] == pytest.approx(.3 * 2.5 / .96, abs=.1) and s["useful"]
    assert s["span"] == pytest.approx((5, 5, 5)) and s["noise"] == pytest.approx(.1, abs=.02)


def test_step1_no_effect():
    hits = [X.step1_stats(step1(0, .3, seed), reps=100) for seed in range(20)]
    assert sum(s["useful"] for s in hits) <= 1 and abs(np.mean([s["rho"][0] for s in hits])) < .05 and abs(np.mean([s["slope"][0] for s in hits])) < .02


def test_step1_reports_incomplete_groups():
    rs = step1(.3, .1); rs = [r for r in rs if not (r["name"] == "o0" and r["group"] == 1 and r["k"] == 3 and r["seed"] == 0)]; rs[-1]["after"] = None
    s = X.step1_stats(rs, reps=50); assert s["bad"] == [("o0", 1), ("o9", 3)] and s["groups"] == 38


def test_step2_known_effect():
    s = X.step2_stats(step2({"chain": .5, "pair": 0, "fresh": -.2}))
    d = s["diff"]; assert s["go"] == ["chain"] and d["chain", "pair"]["ci"][0] == pytest.approx(.5, abs=.1) and d["chain", "fresh"]["ci"][0] == pytest.approx(.7, abs=.1)
    assert d["chain", "pair"]["ci"][1] > .3 and d["chain", "pair"]["wins"] > 50 and d["chain", "pair"]["units"] == 60      # the order level (sd 1 %) cancels in the pairs


def test_step2_no_effect_and_one_sided():
    assert not any(X.step2_stats(step2({}, seed=i))["go"] for i in range(20))
    assert X.step2_stats(step2({"chain": .6, "chain_ov": .6, "fresh": .6}))["go"] == []                                    # better than pair only


def test_step2_failed_arm_is_listed():
    us = step2({"chain": .5}); us[0]["arms"]["pair"]["L"] = None; us[1]["arms"].pop("order"); s = X.step2_stats(us)
    assert s["failed"] == [("o0", (1, 1, 1, 1), 0, "pair"), ("o0", (1, 1, 1, 1), 1, "order")]
    assert s["diff"]["chain", "pair"]["units"] == 59 and s["diff"]["chain", "fresh"]["units"] == 60


def test_cluster_ci_resamples_orders():
    """100 equal values of one order count as one observation: fewer than 5 orders give no interval, so no GO."""
    m, lo, hi = X.cluster_ci({"a": [1.0] * 100, **{k: [0.0] for k in "bcde"}}); assert m == pytest.approx(.2) and lo == 0 and hi >= .4
    assert np.isnan(X.cluster_ci({"a": [1.0] * 100, "b": [1.0]})[1]) and X.step2_stats([u for u in step2({"chain": 2}) if u["name"] in ("o0", "o1")])["go"] == []


def test_report_never_hides_missing(tmp_path, capsys):
    import json
    us = step2({"chain": .5}); jobs = [(tmp_path / f"u{i}.json", {}) for i in range(len(us))]
    for (f, _), u in list(zip(jobs, us))[1:]: f.write_text(json.dumps(u))
    X.report("2", jobs); t = capsys.readouterr().out
    assert "59 of 60" in t and "MISSING u0" in t and "INCOMPLETE" in t


def test_rules():
    q = [245, 245, 190, 130]; ms = X.pool_mixes(q); assert len(ms) == len(set(ms)) == 12 and all(1 <= sum(n) <= 3 for n in ms) and ms[:4] == [(1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)]
    ts = X.targets(q); assert [sum(n) for n in ts][:2] == [4, 6] and sum(ts[2]) in (8, 9)
    assert X.pool_mixes([105]) == [(1,), (2,), (3,)] and X.pool_mixes([1, 1]) == [(1, 0), (0, 1), (1, 1)] and X.groups(q, "a") == X.groups(q, "a")
    bs = [SimpleNamespace(n=n, L=100.0 * sum(n) + i) for i, n in enumerate(ms)]
    for n in ts:
        sets = X.multisets(bs, n); assert sets and all(3 <= len(s) <= 6 and tuple(map(sum, zip(*(b.n for b in s)))) == n for s in sets)


def test_cost_guard(tmp_path):
    with pytest.raises(SystemExit): X.drive([(tmp_path / "a.json", {"est": 1e6})], None, max_hours=25)
    assert X.drive([(tmp_path / "a.json", {"est": 1e6})], None, dry=True) is False


def test_matching_is_the_best_pairing():
    """Synthetic seam: cost of a pair is given; compare with brute force over all pairings, odd and even."""
    import itertools
    r = np.random.default_rng(1)
    for m in (2, 3, 4, 5, 6):
        bs = [SimpleNamespace(i=i, L=float(r.uniform(50, 60))) for i in range(m)]; c = r.uniform(90, 120, (m, m)); c = c + c.T
        fake = SimpleNamespace(best_order=lambda _, two: (two, c[two[0].i, two[1].i])); ps, single = X.matching(None, fake, bs)
        cost = lambda pairs, s: sum(c[a, b] for a, b in pairs) + (bs[s].L if s is not None else 0)
        brute = min(cost(list(zip(p[: m // 2 * 2 : 2], p[1::2])), p[-1] if m % 2 else None) for p in itertools.permutations(range(m)))
        assert cost([p for _, p in ps], single) == pytest.approx(brute) and sorted([i for _, p in ps for i in p] + ([single] if m % 2 else [])) == list(range(m))
    assert X.later([2, 3, 4]) == 5 + 9 and X.later([7]) == 0
