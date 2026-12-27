"""experiments/f22_orders.py: statistics on synthetic rows, acceptance rules, choice between arms, held-out guard, resume keys, and one order end to end on the fake engine."""

import argparse, json, sys
from pathlib import Path
import pytest
from conftest import FAKE_ENGINE, tiny_input

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import f22_orders as F  # noqa: E402

CFGS = {"base": {}, "chain": {"km": 12}}


def row(name, seed, cfg, eff=0.85, status="ok", kit=1e6, where="known", pair=None, **kw):
    r = dict(
        set=where,
        code="c",
        dataset=name,
        data="d" + name,
        mode="free",
        limits={},
        budget=300.0,
        seed=seed,
        cores=8,
        machine="m",
        cfg=cfg,
        planner_cfg=CFGS[cfg],
        status=status,
        valid=status == "ok",
        pair=f"{name}{seed}" if pair is None else pair,
        wall_s=300.0,
    )
    if status == "ok":
        r.update(eff=eff, kit_area=kit, fabric_area=kit / eff)
    return {**r, **kw}


def rows(gains, **kw):
    """gains: {order: (points at seed 0, at seed 1)}"""
    return [
        row(o, s, c, 0.85 + (g[s] / 100 if c == "chain" else 0), **kw)
        for o, g in gains.items()
        for s in range(len(g))
        for c in CFGS
    ]


def result(rs, want=None):
    return F.summarise(rs, want)["compare"]["chain"]


# ---- statistics
def test_known_effect():
    r = result(rows({f"o{i}": (0.3, 0.5) for i in range(6)}))
    assert (
        r["mean"] == pytest.approx(0.4)
        and r["pooled"] == pytest.approx(0.4)
        and r["mean_ci"] == pytest.approx((0.4, 0.4))
        and r["diff"]["o0", 1] == pytest.approx(0.5)
        and r["verdict"] == "PASS"
    )


def test_pooling_is_weighted_by_area_and_not_a_mean_of_efficiencies():
    rs = [
        row("big", 0, "base", 0.80, kit=9e6),
        row("small", 0, "base", 0.90),
        row("big", 0, "chain", 0.82, kit=9e6),
        row("small", 0, "chain", 0.90),
    ]
    S = F.summarise(rs)
    b, c = 100 * 10 / (9 / 0.8 + 1 / 0.9), 100 * 10 / (9 / 0.82 + 1 / 0.9)
    assert (
        S["pooled"]["base", 0] == pytest.approx(b)
        and S["compare"]["chain"]["pooled"] == pytest.approx(c - b)
        and S["compare"]["chain"]["mean"] == pytest.approx(1.0)
    )


def test_interval_covers_the_spread_between_orders():
    r = result(rows({f"o{i}": (g, g) for i, g in enumerate((-1, -0.5, 0, 0.5, 1, 1.5))}))
    lo, hi = r["mean_ci"]
    assert lo < 0 < r["mean"] < hi and r["mean"] == pytest.approx(0.25) and lo > -1 and hi < 1.5


def test_failed_missing_and_unpaired_units_leave_the_pool_for_every_configuration():
    rs = rows({"a": (0.3, 0.3), "b": (0.3, 0.3), "c": (0.3, 0.3), "d": (0.3, 0.3)})
    rs = [
        r
        for r in rs
        if (r["dataset"], r["seed"], r["cfg"]) not in (("b", 0, "chain"), ("c", 1, "base"), ("d", 0, "chain"))
    ]
    rs += [row("b", 0, "chain", status="invalid", eff=0.99), row("d", 0, "chain", 0.99, pair="another container")]
    S = F.summarise(rs)
    assert S["excluded"] == {
        ("b", 0): {"chain": "invalid"},
        ("c", 1): {"base": "missing"},
        ("d", 0): {"all": "not on the same machine"},
    }
    assert (
        len(S["use"]) == 5
        and S["pooled"]["base", 0] == pytest.approx(85)
        and S["compare"]["chain"]["mean"] == pytest.approx(0.3)
    )
    assert (
        S["states"] == {"base": {"ok": 7, "missing": 1}, "chain": {"ok": 7, "invalid": 1}}
        and S["compare"]["chain"]["new_failures"] == [("b", 0)]
        and S["compare"]["chain"]["verdict"] == "INCOMPLETE"
    )


def test_wanted_rows_that_never_arrived_are_reported():
    want = [(o, s, c) for o in ("a", "b") for s in (0, 1) for c in CFGS]
    S = F.summarise(rows({"a": (0.3, 0.3)}), want)
    assert (
        S["excluded"]["b", 1] == {"base": "missing", "chain": "missing"}
        and S["compare"]["chain"]["verdict"] == "INCOMPLETE"
    )


def test_nothing_valid_and_all_groups_print():
    out = []
    rs = [row("a", s, c, status="crash") for s in (0, 1) for c in CFGS]
    S = F.report(rs + rows({"a": (0.3, 0.3)}, code="other", where="held-out"), say=out.append)
    text = "\n".join(out)
    assert (
        len(S) == 2
        and [x["compare"]["chain"]["verdict"] for x in S.values()] == ["FAIL", "PASS"]
        and "excluded: a seed 0 (base: crash, chain: crash)" in text
    )


def test_one_name_for_two_configurations_is_refused():
    with pytest.raises(ValueError):
        F.summarise(
            rows({"a": (0.3,)})
            + [row("a", 1, "base", planner_cfg={"km": 9}), row("a", 0, "base", planner_cfg={"km": 9})]
        )


# ---- acceptance rules
def test_known_orders_need_two_tenths_and_two_seeds():
    assert (
        result(rows({"a": (0.1, 0.2), "b": (0.1, 0.2)}))["verdict"] == "FAIL"
        and result(rows({"a": (0.2, 0.2), "b": (0.2, 0.2)}))["verdict"] == "PASS"
    )
    assert result(rows({"a": (0.5,), "b": (0.5,)}))["verdict"] == "INCOMPLETE"


@pytest.mark.parametrize(
    "gains,verdict,worse",
    [
        ({"a": (0.1, 0.1), "b": (0, 0)}, "PASS", []),
        ({"a": (-0.2, 0.1), "b": (0, 0)}, "FAIL", []),
        ({"a": (-0.6, -0.7), "b": (2, 2)}, "FAIL", ["a"]),
        ({"a": (-0.6, -0.4), "b": (2, 2)}, "PASS", []),
    ],
)
def test_held_out_rules(gains, verdict, worse):
    r = result(rows(gains, where="held-out"))
    assert (r["verdict"], r["worse"]) == (verdict, worse)


@pytest.mark.parametrize("status", ["invalid", "infeasible", "crash", "timeout"])
def test_held_out_failure_only_of_the_new_configuration_fails(status):
    rs = [
        r
        for r in rows({"a": (1, 1), "b": (1, 1)}, where="held-out")
        if (r["dataset"], r["seed"], r["cfg"]) != ("b", 1, "chain")
    ]
    assert result(rs + [row("b", 1, "chain", status=status, where="held-out")])["verdict"] == "FAIL"
    both = [r for r in rs if (r["dataset"], r["seed"]) != ("b", 1)] + [
        row("b", 1, c, status=status, where="held-out") for c in CFGS
    ]
    assert result(both)["verdict"] == "PASS"


# ---- several arms: choice, corrections, time limit (F32)
ARMS = tuple(F.CFGS)


def arm_rows(gains, seeds=(10, 11), stage=1, **kw):
    """gains: {order: {arm: points}}, the same at every seed"""
    return [
        {**row(o, s, "base", 0.85 + g.get(c, 0) / 100, **kw), "cfg": c, "planner_cfg": F.CFGS[c], "stage": stage}
        for o, g in gains.items()
        for s in seeds
        for c in ARMS
    ]


def test_stage_one_only_chooses_and_reports_every_arm():
    g = {f"o{i}": {"replan": 0.1, "learn2": -0.2, "both": 0.4 + 0.1 * (i % 3), "all": 0.3} for i in range(6)}
    g["dev3-105-pcs"] = {"both": -3}
    out = []
    (S,) = F.report(arm_rows(g), say=out.append).values()
    text = "\n".join(out)
    assert (
        {r["verdict"] for r in S["compare"].values()} == {"SELECTION ONLY"}
        and S["best"] == "all"
        and "Arm for stage 2: all" in text
    )  # one bad order outweighs the others for "both"
    assert (
        S["per_order"]["o1", "both"] == pytest.approx(85.5)
        and S["pooled_multi"]["both"] == pytest.approx(85.5, abs=0.01)
        and S["pooled_all"]["both"] < 85.1
        and "pooled, 6 without dev3" in text
    )


def test_simultaneous_interval_is_wider_and_centred():
    S = F.summarise(
        arm_rows(
            {f"o{i}": {"replan": i / 10, "learn2": -i / 9, "both": (i % 3) / 5, "all": (i % 2) / 3} for i in range(8)}
        )
    )
    for r in S["compare"].values():
        lo, hi = r["simultaneous_ci"]
        assert (lo + hi) / 2 == pytest.approx(r["pooled"]) and hi - lo > r["pooled_ci"][1] - r["pooled_ci"][0]


def test_leave_one_out_scores_the_arm_on_an_order_it_was_not_chosen_on():
    S = F.summarise(
        arm_rows({"a": {"replan": 3}, "b": {"learn2": 1}, "c": {"learn2": 1}, "d": {"learn2": 1}})
    )  # "replan" wins only through order a
    assert S["loo"]["picks"] == {"a": "learn2", "b": "replan", "c": "replan", "d": "replan"} and S["loo"][
        "score"
    ] == pytest.approx(dict(a=0, b=0, c=0, d=0), abs=1e-9)
    assert (
        F.summarise(arm_rows({o: {"replan": -1, "learn2": -1, "both": -1, "all": -1} for o in "abcd"}))["best"] is None
    )


def test_over_the_time_limit_is_a_failure_and_disqualifies_the_arm():
    rs = arm_rows({o: {"both": 1, "replan": 0.5} for o in "abcd"})
    next(r for r in rs if r["cfg"] == "both")["wall_s"] = 300.01
    S = F.summarise(rs)
    assert (
        S["failures"] == {("a", 10, "both"): "overtime"}
        and S["compare"]["both"]["new_failures"] == [("a", 10)]
        and S["best"] == "replan"
        and len(S["use"]) == 8
    )
    assert (
        not F.overtime(dict(budget=300, wall_s=300.0))
        and F.overtime(dict(budget=300, wall_s=300.001))
        and not F.overtime(dict(budget=12, wall_s=None))
    )


def test_stage_two_needs_gain_interval_and_no_failure():
    ok = {o: (0.3, 0.3) for o in "abcd"}
    assert (
        result(rows(ok))["verdict"] == "PASS"
        and result(rows({**ok, "a": (3, 3), "b": (-1.5, -1.5)}))["verdict"] == "FAIL"
    )  # interval contains 0
    rs = rows(ok)
    rs[-1]["wall_s"] = 400
    assert result(rs)["verdict"] == "FAIL"


def test_presets(tmp_path):
    a = F.presets(bare("--stage", "1"))
    assert (a.seeds, a.cfgs, a.max_core_hours) == ("10,11", F.CFGS, 120)
    a = F.presets(bare("--stage", "2", "--arm", "both", "--seeds", "20"))
    assert (
        a.seeds == "20"
        and list(a.cfgs) == ["base", "both"]
        and a.out != F.STAGES[1]["out"]
        and not set(F.STAGES[1]["seeds"].split(",")) & set(F.STAGES[2]["seeds"].split(","))
    )
    auto = lambda rs: F.presets(bare("--stage", "2", "--stage1", str(save(tmp_path / "s1.jsonl", rs)))).cfgs
    good = arm_rows({o: {"learn2": 1} for o in "abcd"}, code=F.code_hash())
    assert auto(good) == {"base": {}, "learn2": {"learn_gain": 2}}
    for bad, text in (
        (good[:-1], "not one complete"),
        ([], "not one complete"),
        (arm_rows({o: {} for o in "abcd"}, code=F.code_hash()), "nothing to test"),
        (arm_rows({"a": {"replan": 1}}), "code changed"),
    ):
        with pytest.raises(SystemExit, match=text):
            auto(bad)


def save(path, rs):
    path.write_text("".join(json.dumps(r) + "\n" for r in rs))
    return path


# ---- resume
def jobs(**kw):
    a = dict(seeds=[0, 1], cfgs=CFGS, budget=300, cores=8, machine="m", where="known", code="c", commit="h")
    a.update(kw)
    return F.make_jobs([("a", {"W": 1}, "free", {}), ("b", {"W": 2}, "free", {"max_length": 8000})], **a)


def done(js, status="ok"):
    return [{**F.tags(j, c), "status": status, "pair": f"{j['dataset']}{j['seed']}"} for j in js for c in j["cfgs"]]


def test_resume_skips_only_what_is_really_the_same():
    js = jobs()
    rs = json.loads(json.dumps(done(js)))
    assert not F.pending(js, rs) and len(F.pending(js, rs[:-1])) == 1
    for change in (
        dict(code="new"),
        dict(budget=60),
        dict(cores=2),
        dict(machine="x"),
        dict(where="held-out"),
        dict(cfgs={**CFGS, "chain": {"km": 9}}),
    ):
        assert len(F.pending(jobs(**change), rs)) == 4
    assert (
        not F.pending(js, done(js, "crash"))
        and len(F.pending(js, rs + done(js[:1], "lost"))) == 0
        and len(F.pending(js, done(js, "lost"))) == 4
    )
    assert (
        len(F.pending(js, rs[:1] + [{**rs[1], "pair": "other"}] + rs[2:])) == 1
    )  # halves from two containers are not a pair


def test_rotation_gives_each_configuration_both_positions():
    first = [list(j["cfgs"])[j["rotate"] % 2] for j in jobs()]
    assert first == ["base", "chain", "chain", "base"]


def test_cut_off_line_is_skipped(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text('{"a": 1}\n{"a": ')
    assert F.read_rows(f) == [{"a": 1}] and F.read_rows(tmp_path / "none") == []


def test_no_duplicate_rows_and_lost_never_replaces_a_result(tmp_path):
    a = lambda: args(tmp_path, "--names", "9968", "--seeds", "0")
    made = []

    def run(js):
        for j in js:
            rs = [{**row("9968", 0, c), **F.tags(j, c)} for c in j["cfgs"]]
            made.append(rs)
            yield rs
            yield rs  # the container answered twice

    F.drive(a(), lambda js: iter([RuntimeError("gone")]), 8, "m")
    F.drive(a(), run, 8, "m")
    F.drive(a(), never, 8, "m")
    rs = F.read_rows(tmp_path / "out" / "r.jsonl")
    assert [r["status"] for r in rs] == ["lost", "lost", "ok", "ok"] and [r["status"] for r in F.latest(rs)] == [
        "ok",
        "ok",
    ] == [r["status"] for r in F.latest(rs[2:] + rs[:2])]


class Call:
    """A Modal call that needs two polls, then answers or fails."""

    def __init__(self, i, answer):
        self.object_id, self.answer, self.polls = i, answer, 0

    def get(self, timeout):
        self.polls += 1
        if self.polls < 3:
            raise TimeoutError
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer


def test_modal_collects_waits_and_starts_only_the_rest():
    M = pytest.importorskip("f22_orders_modal")
    js = jobs()
    ids = [F.job_id(j) for j in js]
    assert len(set(ids)) == 4 and ids[0] == F.job_id(json.loads(json.dumps(js[0])))
    rs = [[{**F.tags(j, c), "status": "ok", "pair": i} for c in j["cfgs"]] for i, j in zip(ids, js)]
    store = {"put": 0}

    class Store(dict):
        put = dict.__setitem__

    store = Store({f"{ids[0]}:{r['cfg']}": json.dumps(r) for r in rs[0]})
    store.update({f"{ids[1]}:call": "old", f"{ids[1]}:base": json.dumps(rs[1][0])})
    started = []  # finished; still running, one row there; new; new

    def spawn(j):
        i = ids.index(F.job_id(j))
        started.append(i)
        return Call(f"c{i}", rs[i] if i == 2 else M.modal.exception.FunctionTimeoutError("4 h"))

    got = list(M.collect(js, store, spawn, lambda i: Call(i, rs[1]), sleep=lambda s: None))
    assert (
        started == [2, 3]
        and got[:3] == rs[:3]
        and isinstance(got[3], M.modal.exception.FunctionTimeoutError)
        and not store
    )  # a time-out of the function is not "still running"
    half = Store({f"{ids[0]}:base": json.dumps(rs[0][0]), f"{ids[0]}:chain": json.dumps({**rs[0][1], "pair": "other"})})
    assert M.stored(half, ids[0], CFGS) is None  # rows of two attempts are not a pair


# ---- orders, guard, command line
def folder(tmp_path):
    d = tmp_path / "held"
    d.mkdir()
    (d / "x.json").write_text(json.dumps(tiny_input({"S": 4})))
    (d / "manifest.json").write_text(
        json.dumps([{"file": "x.json", "mode": "per_set", "limits": {"max_length": 9000, "max_sets": None}}])
    )
    return d


def args(tmp_path, *more):
    return F.parser(argparse.ArgumentParser()).parse_args(
        ["--out", str(tmp_path / "out" / "r.jsonl"), "--cfgs", json.dumps(CFGS), *more]
    )


def bare(*more):
    return F.parser(argparse.ArgumentParser()).parse_args(list(more))


def never(jobs):
    raise AssertionError("must not run")
    yield


def test_manifest_and_default_names(tmp_path):
    d = folder(tmp_path)
    ((n, _, mode, lim),) = F.load_orders(d)
    assert (n, mode, lim) == ("x", "per_set", {"max_length": 9000}) and F.held_out(d)
    assert not F.held_out("data") and [o[0] for o in F.load_orders("data")] == F.NAMES.split(",")
    with pytest.raises(SystemExit):
        F.load_orders("data", "nope")


def test_guard(tmp_path, monkeypatch):
    d = folder(tmp_path)
    a = lambda *m: args(tmp_path, "--data-dir", str(d), *m)
    log = tmp_path / "out" / "heldout_uses.log"
    with pytest.raises(SystemExit, match="Freeze"):
        F.drive(a(), never, 8, "m")
    monkeypatch.setattr(F, "git", lambda *x: (1, ""))
    with pytest.raises(SystemExit, match="not a commit"):
        F.drive(a("--frozen", "zzz"), never, 8, "m")
    monkeypatch.setattr(F, "git", lambda *x: (0, "f" * 40))
    monkeypatch.setattr(F, "changed_since", lambda c: ["finals/server/planner.py"])
    with pytest.raises(SystemExit, match="differs"):
        F.drive(a("--frozen", "abc"), never, 8, "m")
    monkeypatch.setattr(F, "changed_since", lambda c: None)
    with pytest.raises(SystemExit, match="cannot compare"):
        F.drive(a("--frozen", "abc"), never, 8, "m")
    assert not log.exists()
    monkeypatch.setattr(F, "changed_since", lambda c: [])
    for n in (1, 2):
        F.drive(a("--frozen", "abc"), lambda js: iter([RuntimeError("container")] * len(js)), 8, "m")
        lines = log.read_text().splitlines()
        assert len(lines) == n and "frozen=" + "f" * 40 in lines[-1]
    assert {r["status"] for r in F.read_rows(tmp_path / "out" / "r.jsonl")} == {
        "lost"
    }  # the failed containers are on record and will run again


def test_dry_cost_limit_and_unknown_keys(tmp_path, capsys):
    F.drive(args(tmp_path, "--dry", "--seeds", "0"), never, 8, "m")
    text = capsys.readouterr().out
    assert (
        "11 jobs to run" in text
        and f"estimate {11 * 8 * (40 + 2 * 320) / 3600:.1f} core-hours" in text
        and not (tmp_path / "out").exists()
    )
    with pytest.raises(SystemExit, match="max-core-hours"):
        F.drive(args(tmp_path, "--max-core-hours", "1"), never, 8, "m")
    with pytest.raises(SystemExit, match="no effect"):
        F.drive(args(tmp_path, "--cfgs", '{"base": {}, "x": {"no_such_key": 1}}'), never, 8, "m")


def test_unknown_keys(tmp_path, monkeypatch):
    assert not [k for k in F.unknown_keys(F.CFGS)] and F.unknown_keys({"x": {"chain_typo": 1}}) == ["chain_typo"]
    monkeypatch.setattr(F, "FIN", tmp_path)
    (tmp_path / "server" / "kinds").mkdir(parents=True)
    (tmp_path / "server" / "planner.py").write_text('CFG = {"a": 1, "b": 2}\nx = CFG["a"]\n')
    assert F.unknown_keys({"x": {"a": 1, "b": 1}}) == ["b"]  # a default that nothing reads
    (tmp_path / "server" / "kinds" / "plan.py").write_text("    from ..pool import pooled_run\n")
    assert F.unknown_keys({"x": {"a": 1}}) == ["(missing file pool.py)"]
    (tmp_path / "server" / "kinds" / "plan.py").write_text("    if x: from ..other import run\n")
    assert F.unknown_keys({"x": {"a": 1}}) == ["(missing file other.py)"]


def test_plain_and_price():
    import numpy as np

    class Gain:
        def __init__(self):
            self.m = np.float64(0.5)

    assert F.plain({(1, 2): Gain(), "a": np.arange(2), "b": None}) == {"(1, 2)": {"m": 0.5}, "a": [0, 1], "b": None}
    assert F.dollars(jobs(), 8) == pytest.approx(4 * 680 * 8 * (0.0000131 + 0.00000222))


def test_code_hash_ignores_line_endings(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "FIN", tmp_path)
    (tmp_path / "server").mkdir()
    f = tmp_path / "server" / "a.py"
    hs = []
    for b in (b"x\ny\n", b"x\r\ny\r\n", b"x\nz\n"):
        f.write_bytes(b)
        hs.append(F.code_hash())
    assert hs[0] == hs[1] != hs[2]


def check_export(tmp_path, monkeypatch, a, b):
    d = tmp_path / "orders"
    d.mkdir()
    (d / "tiny.json").write_text(json.dumps(tiny_input()))
    out = tmp_path / "exam"
    quiet = lambda *x: None
    (s,) = F.export([a, b], "base", out, d, quiet)
    f = json.loads((out / "tiny_seed0.json").read_text())
    assert s["valid"] and s["eff"] == pytest.approx(100 * a["eff"]) and s["exam"] == a["exam"]
    assert set(f) == {"markers", "placements"} and set(f["placements"][0]) == {
        "marker_id",
        "set_id",
        "size",
        "piece_id",
        "vertices",
    }
    (s,) = F.export([a, b], "broken", out, d, quiet)
    assert not s["valid"] and not (out / "tiny_seed0.json").exists()
    moved = json.loads(json.dumps(a))
    moved["result"]["placements"][0]["vertices"][0][0] += 5
    (s,) = F.export([moved], "base", out, d, quiet)
    assert not s["valid"] and s["errors"]
    (d / "tiny.json").write_text(json.dumps(tiny_input({"S": 1})))
    (s,) = F.export([a], "base", out, d, quiet)
    assert not s["valid"] and "differs" in s["errors"][0]


# ---- the real plan code on the fake engine, one process per configuration
def test_end_to_end_statuses(tmp_path, monkeypatch):
    exe = tmp_path / "engine.py"
    exe.write_bytes(Path(FAKE_ENGINE).read_bytes().replace(b"\r\n", b"\n"))
    exe.chmod(0o755)  # a Windows checkout has CRLF, which breaks the first line
    monkeypatch.setenv("ENGINE_BIN", str(exe))
    cfgs = {"base": {}, "broken": {"km": "x"}}
    job = dict(
        F.make_jobs([("tiny", tiny_input(), "free", {})], [0], cfgs, 12, 2, "m", "known", F.code_hash(), "h")[0],
        rotate=1,
    )
    b, a = F.pair(job)
    assert (
        (a["cfg"], a["status"], a["position"]) == ("base", "ok", 1)
        and 0 < a["eff"] < 1
        and a["eff"] >= a["eff_before"] - 1e-9
        and a["fabric_area"] == pytest.approx(a["kit_area"] / a["eff"])
        and a["stats"]["fresh"] > 0
    )
    assert (
        set(a["exam"])
        == {
            "1_markers",
            "2_spreads",
            "3_marker_length_m",
            "4_marker_efficiency_pct",
            "5_total_fabric_m",
            "6_consumption_m",
            "7_waste_m",
            "8_time_min",
        }
        and a["validation"]["ok"]
        and a["log"]
        and a["commit"] == "h"
        and not a["failed"]
        and "over_budget_s" in a
    )
    assert sum(1000 * v for v in a["exam"]["3_marker_length_m"].values()) == pytest.approx(
        sum(m["length"] for m in a["markers"])
    ) and a["exam"]["5_total_fabric_m"] * 1000 * a["width"] == pytest.approx(a["fabric_area"])
    check_export(tmp_path, monkeypatch, a, b)
    assert (
        b["status"] == "crash"
        and "TypeError" in b["error"]
        and a["pair"] == b["pair"]
        and a["planner_effective"]["km"] == 12
    )
    (r,) = F.pair({**job, "cfgs": {"base": {}}, "limits": {"max_length": 10}})
    assert r["status"] == "infeasible" and r["error"]
    monkeypatch.setattr(F, "child_timeout", lambda b: 1)
    (r,) = F.pair({**job, "cfgs": {"base": {}}, "budget": 30})
    assert r["status"] == "timeout"
    with pytest.raises(RuntimeError, match="code changed"):
        F.pair({**job, "code": "old"})
