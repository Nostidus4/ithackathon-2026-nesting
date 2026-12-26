"""experiments/f22_orders.py: statistics on synthetic rows, acceptance rules, held-out guard, resume keys, and one order end to end on the fake engine."""
import argparse, json, sys
from pathlib import Path
import pytest
from conftest import FAKE_ENGINE, tiny_input

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experiments"))
import f22_orders as F      # noqa: E402

CFGS = {"base": {}, "chain": {"km": 12}}


def row(name, seed, cfg, eff=.85, status="ok", kit=1e6, where="known", pair=None, **kw):
    r = dict(set=where, code="c", dataset=name, data="d" + name, mode="free", limits={}, budget=300.0, seed=seed, cores=8, machine="m", cfg=cfg, planner_cfg=CFGS[cfg], status=status, valid=status == "ok",
             pair=f"{name}{seed}" if pair is None else pair, wall_s=300.0)
    if status == "ok": r.update(eff=eff, kit_area=kit, fabric_area=kit / eff)
    return {**r, **kw}


def rows(gains, **kw):
    """gains: {order: (points at seed 0, at seed 1)}"""
    return [row(o, s, c, .85 + (g[s] / 100 if c == "chain" else 0), **kw) for o, g in gains.items() for s in range(len(g)) for c in CFGS]


def result(rs, want=None): return F.summarise(rs, want)["compare"]["chain"]


# ---- statistics
def test_known_effect():
    r = result(rows({f"o{i}": (.3, .5) for i in range(6)}))
    assert r["mean"] == pytest.approx(.4) and r["pooled"] == pytest.approx(.4) and r["mean_ci"] == pytest.approx((.4, .4)) and r["diff"]["o0", 1] == pytest.approx(.5) and r["verdict"] == "PASS"


def test_pooling_is_weighted_by_area_and_not_a_mean_of_efficiencies():
    rs = [row("big", 0, "base", .80, kit=9e6), row("small", 0, "base", .90), row("big", 0, "chain", .82, kit=9e6), row("small", 0, "chain", .90)]
    S = F.summarise(rs); b, c = 100 * 10 / (9 / .8 + 1 / .9), 100 * 10 / (9 / .82 + 1 / .9)
    assert S["pooled"]["base", 0] == pytest.approx(b) and S["compare"]["chain"]["pooled"] == pytest.approx(c - b) and S["compare"]["chain"]["mean"] == pytest.approx(1.0)


def test_interval_covers_the_spread_between_orders():
    r = result(rows({f"o{i}": (g, g) for i, g in enumerate((-1, -.5, 0, .5, 1, 1.5))}))
    lo, hi = r["mean_ci"]; assert lo < 0 < r["mean"] < hi and r["mean"] == pytest.approx(.25) and lo > -1 and hi < 1.5


def test_failed_missing_and_unpaired_units_leave_the_pool_for_every_configuration():
    rs = rows({"a": (.3, .3), "b": (.3, .3), "c": (.3, .3), "d": (.3, .3)})
    rs = [r for r in rs if (r["dataset"], r["seed"], r["cfg"]) not in (("b", 0, "chain"), ("c", 1, "base"), ("d", 0, "chain"))]
    rs += [row("b", 0, "chain", status="invalid", eff=.99), row("d", 0, "chain", .99, pair="another container")]
    S = F.summarise(rs); assert S["excluded"] == {("b", 0): {"chain": "invalid"}, ("c", 1): {"base": "missing"}, ("d", 0): {"all": "not on the same machine"}}
    assert len(S["use"]) == 5 and S["pooled"]["base", 0] == pytest.approx(85) and S["compare"]["chain"]["mean"] == pytest.approx(.3)
    assert S["states"] == {"base": {"ok": 7, "missing": 1}, "chain": {"ok": 7, "invalid": 1}} and S["compare"]["chain"]["new_failures"] == [("b", 0)] and S["compare"]["chain"]["verdict"] == "INCOMPLETE"


def test_wanted_rows_that_never_arrived_are_reported():
    want = [(o, s, c) for o in ("a", "b") for s in (0, 1) for c in CFGS]
    S = F.summarise(rows({"a": (.3, .3)}), want); assert S["excluded"]["b", 1] == {"base": "missing", "chain": "missing"} and S["compare"]["chain"]["verdict"] == "INCOMPLETE"


def test_nothing_valid_and_all_groups_print():
    out = []; rs = [row("a", s, c, status="crash") for s in (0, 1) for c in CFGS]
    S = F.report(rs + rows({"a": (.3, .3)}, code="other", where="held-out"), say=out.append); text = "\n".join(out)
    assert len(S) == 2 and [x["compare"]["chain"]["verdict"] for x in S.values()] == ["FAIL", "PASS"] and "excluded: a seed 0 (base: crash, chain: crash)" in text


def test_one_name_for_two_configurations_is_refused():
    with pytest.raises(ValueError): F.summarise(rows({"a": (.3,)}) + [row("a", 1, "base", planner_cfg={"km": 9}), row("a", 0, "base", planner_cfg={"km": 9})])


# ---- acceptance rules
def test_known_orders_need_two_tenths_and_two_seeds():
    assert result(rows({"a": (.1, .2), "b": (.1, .2)}))["verdict"] == "FAIL" and result(rows({"a": (.2, .2), "b": (.2, .2)}))["verdict"] == "PASS"
    assert result(rows({"a": (.5,), "b": (.5,)}))["verdict"] == "INCOMPLETE"


@pytest.mark.parametrize("gains,verdict,worse", [({"a": (.1, .1), "b": (0, 0)}, "PASS", []), ({"a": (-.2, .1), "b": (0, 0)}, "FAIL", []),
                                                 ({"a": (-.6, -.7), "b": (2, 2)}, "FAIL", ["a"]), ({"a": (-.6, -.4), "b": (2, 2)}, "PASS", [])])
def test_held_out_rules(gains, verdict, worse):
    r = result(rows(gains, where="held-out")); assert (r["verdict"], r["worse"]) == (verdict, worse)


@pytest.mark.parametrize("status", ["invalid", "infeasible", "crash", "timeout"])
def test_held_out_failure_only_of_the_new_configuration_fails(status):
    rs = [r for r in rows({"a": (1, 1), "b": (1, 1)}, where="held-out") if (r["dataset"], r["seed"], r["cfg"]) != ("b", 1, "chain")]
    assert result(rs + [row("b", 1, "chain", status=status, where="held-out")])["verdict"] == "FAIL"
    both = [r for r in rs if (r["dataset"], r["seed"]) != ("b", 1)] + [row("b", 1, c, status=status, where="held-out") for c in CFGS]
    assert result(both)["verdict"] == "PASS"


# ---- resume
def jobs(**kw):
    a = dict(seeds=[0, 1], cfgs=CFGS, budget=300, cores=8, machine="m", where="known", code="c", commit="h"); a.update(kw)
    return F.make_jobs([("a", {"W": 1}, "free", {}), ("b", {"W": 2}, "free", {"max_length": 8000})], **a)


def done(js, status="ok"): return [{**F.tags(j, c), "status": status, "pair": f"{j['dataset']}{j['seed']}"} for j in js for c in j["cfgs"]]


def test_resume_skips_only_what_is_really_the_same():
    js = jobs(); rs = json.loads(json.dumps(done(js))); assert not F.pending(js, rs) and len(F.pending(js, rs[:-1])) == 1
    for change in (dict(code="new"), dict(budget=60), dict(cores=2), dict(machine="x"), dict(where="held-out"), dict(cfgs={**CFGS, "chain": {"km": 9}})): assert len(F.pending(jobs(**change), rs)) == 4
    assert not F.pending(js, done(js, "crash")) and len(F.pending(js, rs + done(js[:1], "lost"))) == 0 and len(F.pending(js, done(js, "lost"))) == 4
    assert len(F.pending(js, rs[:1] + [{**rs[1], "pair": "other"}] + rs[2:])) == 1      # halves from two containers are not a pair


def test_rotation_gives_each_configuration_both_positions():
    first = [list(j["cfgs"])[j["rotate"] % 2] for j in jobs()]; assert first == ["base", "chain", "chain", "base"]


def test_cut_off_line_is_skipped(tmp_path):
    f = tmp_path / "r.jsonl"; f.write_text('{"a": 1}\n{"a": '); assert F.read_rows(f) == [{"a": 1}] and F.read_rows(tmp_path / "none") == []


# ---- orders, guard, command line
def folder(tmp_path):
    d = tmp_path / "held"; d.mkdir(); (d / "x.json").write_text(json.dumps(tiny_input({"S": 4}))); (d / "manifest.json").write_text(json.dumps([{"file": "x.json", "mode": "per_set", "limits": {"max_length": 9000, "max_sets": None}}])); return d


def args(tmp_path, *more): return F.parser(argparse.ArgumentParser()).parse_args(["--out", str(tmp_path / "out" / "r.jsonl"), "--cfgs", json.dumps(CFGS), *more])


def never(jobs): raise AssertionError("must not run"); yield


def test_manifest_and_default_names(tmp_path):
    d = folder(tmp_path); (n, _, mode, lim), = F.load_orders(d); assert (n, mode, lim) == ("x", "per_set", {"max_length": 9000}) and F.held_out(d)
    assert not F.held_out("data") and [o[0] for o in F.load_orders("data")] == F.NAMES.split(",")
    with pytest.raises(SystemExit): F.load_orders("data", "nope")


def test_guard(tmp_path, monkeypatch):
    d = folder(tmp_path); a = lambda *m: args(tmp_path, "--data-dir", str(d), *m); log = tmp_path / "out" / "heldout_uses.log"
    with pytest.raises(SystemExit, match="Freeze"): F.drive(a(), never, 8, "m")
    monkeypatch.setattr(F, "git", lambda *x: (1, ""))
    with pytest.raises(SystemExit, match="not a commit"): F.drive(a("--frozen", "zzz"), never, 8, "m")
    monkeypatch.setattr(F, "git", lambda *x: (0, "f" * 40)); monkeypatch.setattr(F, "changed_since", lambda c: ["finals/server/planner.py"])
    with pytest.raises(SystemExit, match="differs"): F.drive(a("--frozen", "abc"), never, 8, "m")
    monkeypatch.setattr(F, "changed_since", lambda c: None)
    with pytest.raises(SystemExit, match="cannot compare"): F.drive(a("--frozen", "abc"), never, 8, "m")
    assert not log.exists(); monkeypatch.setattr(F, "changed_since", lambda c: [])
    for n in (1, 2):
        F.drive(a("--frozen", "abc"), lambda js: iter([RuntimeError("container")] * len(js)), 8, "m"); lines = log.read_text().splitlines(); assert len(lines) == n and "frozen=" + "f" * 40 in lines[-1]
    assert {r["status"] for r in F.read_rows(tmp_path / "out" / "r.jsonl")} == {"lost"}          # the failed containers are on record and will run again


def test_dry_cost_limit_and_unknown_keys(tmp_path, capsys):
    F.drive(args(tmp_path, "--dry", "--seeds", "0"), never, 8, "m"); text = capsys.readouterr().out
    assert "10 jobs to run" in text and f"estimate {10 * 8 * (40 + 2 * 320) / 3600:.1f} core-hours" in text and not (tmp_path / "out").exists()
    with pytest.raises(SystemExit, match="max-core-hours"): F.drive(args(tmp_path, "--max-core-hours", "1"), never, 8, "m")
    with pytest.raises(SystemExit, match="no effect"): F.drive(args(tmp_path, "--cfgs", '{"base": {}, "x": {"no_such_key": 1}}'), never, 8, "m")


def test_code_hash_ignores_line_endings(tmp_path, monkeypatch):
    monkeypatch.setattr(F, "FIN", tmp_path); (tmp_path / "server").mkdir(); f = tmp_path / "server" / "a.py"; hs = []
    for b in (b"x\ny\n", b"x\r\ny\r\n", b"x\nz\n"): f.write_bytes(b); hs.append(F.code_hash())
    assert hs[0] == hs[1] != hs[2]


# ---- the real plan code on the fake engine, one process per configuration
def test_end_to_end_statuses(tmp_path, monkeypatch):
    exe = tmp_path / "engine.py"; exe.write_bytes(Path(FAKE_ENGINE).read_bytes().replace(b"\r\n", b"\n")); exe.chmod(0o755)       # a Windows checkout has CRLF, which breaks the first line
    monkeypatch.setenv("ENGINE_BIN", str(exe)); cfgs = {"base": {}, "broken": {"km": "x"}}
    job = dict(F.make_jobs([("tiny", tiny_input(), "free", {})], [0], cfgs, 12, 2, "m", "known", F.code_hash(), "h")[0], rotate=1); b, a = F.pair(job)
    assert (a["cfg"], a["status"], a["position"]) == ("base", "ok", 1) and 0 < a["eff"] < 1 and a["eff"] >= a["eff_before"] - 1e-9 and a["fabric_area"] == pytest.approx(a["kit_area"] / a["eff"]) and a["stats"]["fresh"] > 0
    assert b["status"] == "crash" and "TypeError" in b["error"] and a["pair"] == b["pair"] and a["planner_effective"]["km"] == 12
    r, = F.pair({**job, "cfgs": {"base": {}}, "limits": {"max_length": 10}}); assert r["status"] == "infeasible" and r["error"]
    monkeypatch.setattr(F, "child_timeout", lambda b: 1); r, = F.pair({**job, "cfgs": {"base": {}}, "budget": 30}); assert r["status"] == "timeout"
    with pytest.raises(RuntimeError, match="code changed"): F.pair({**job, "code": "old"})
