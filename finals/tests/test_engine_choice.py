"""Start-up choice between the baseline engine and the x86-64-v3 build (issue F53)."""
import os, stat, sys
from pathlib import Path
from server import core

FAKE = str(Path(__file__).parent / "fake_engine.py")
FLAGS = "flags\t\t: fpu sse2 avx avx2 bmi1 bmi2 fma movbe abm f16c\n"


def fake_cpu(tmp_path, monkeypatch, text=FLAGS):
    f = tmp_path / "cpuinfo"; f.write_text(text); monkeypatch.setattr("platform.system", lambda: "Linux"); monkeypatch.setattr("platform.machine", lambda: "x86_64"); return str(f)


def test_cpu_flags(tmp_path, monkeypatch):
    assert core.cpu_has_v3(fake_cpu(tmp_path, monkeypatch))
    assert not core.cpu_has_v3(fake_cpu(tmp_path, monkeypatch, "flags : fpu sse2 avx bmi1 fma movbe abm f16c\n"))      # no avx2
    assert core.cpu_has_v3(fake_cpu(tmp_path, monkeypatch, FLAGS.replace("abm", "lzcnt")))
    path = fake_cpu(tmp_path, monkeypatch); monkeypatch.setattr("platform.machine", lambda: "arm64"); assert not core.cpu_has_v3(path)


def make(tmp_path, v3_body):
    base = tmp_path / "marker"; base.write_text("#!/bin/sh\nexit 0\n"); base.chmod(0o755)
    v3 = tmp_path / "marker-v3"; v3.write_text(v3_body); v3.chmod(0o755); return str(base)


def test_no_sibling_or_wrong_cpu_keeps_the_given_binary(tmp_path, monkeypatch):
    base = tmp_path / "marker"; base.write_text("x"); base.chmod(0o755)
    assert core.choose_engine(str(base)) == str(base)                                    # no -v3 file: exactly as before
    base = make(tmp_path, f"#!{sys.executable}\n" + Path(FAKE).read_text().split("\n", 1)[1])
    monkeypatch.setattr(core, "cpu_has_v3", lambda *a: False); assert core.choose_engine(base) == base


def test_v3_used_when_it_runs_and_dropped_when_it_crashes(tmp_path, monkeypatch):
    monkeypatch.setattr(core, "cpu_has_v3", lambda *a: True)
    good = make(tmp_path, Path(FAKE).read_text()); assert core.choose_engine(good) == good + "-v3"
    bad = make(tmp_path, "#!/bin/sh\nkill -ILL $$\n"); assert core.choose_engine(bad) == bad                                    # illegal instruction
    silent = make(tmp_path, "#!/bin/sh\ncat >/dev/null\n"); assert core.choose_engine(silent) == silent                           # no layout
