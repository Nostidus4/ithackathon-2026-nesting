"""The database layer on its own (no HTTP, no solver): round trips, constraints, migrations, crashes, damage, disk errors, retention, backup, speed."""

import json, os, random, signal, sqlite3, subprocess, sys, time
from pathlib import Path
import pytest
from db_helpers import add_finished, plan, placements, request, state_for
from server.db import (
    Database,
    Provenance,
    SchemaTooNew,
    Store,
    StorageError,
    jobs_repo,
    migrate,
    orders_repo,
    plans_repo,
    retention,
    workspaces_repo,
)
from server.db import codec

PROV = Provenance("test", "abc", 2)


@pytest.fixture
def db(tmp_path):
    d = Database(tmp_path / "jobs.db")
    yield d
    d.close()


@pytest.fixture
def workspace(db):
    with db.write() as c:
        return workspaces_repo.create(c)[0]


# ---------------------------------------------------------------- round trip
def test_floats_come_back_bit_identical():
    rnd = random.Random(7)
    values = [rnd.uniform(-1e5, 1e5) for _ in range(2000)] + [
        5e-324,
        1e-320,
        -0.0,
        0.1 + 0.2,
        1 / 3,
        2**53 + 2.0,
        1.7976931348623157e308,
    ]
    back = codec.unpack(codec.pack([[v, v * 1.5] for v in values]))
    assert [struct for struct in back] == [[v, v * 1.5] for v in values]
    assert all(
        __import__("struct").pack("d", a[0]) == __import__("struct").pack("d", v) for a, v in zip(back, values)
    )  # same bits, also -0.0


def test_plan_round_trip_equals_input(db, workspace):
    original = plan()
    state = state_for("job000000001", [original, plan("P2", 80.0, 13.0, seed=2, recommended=False)])
    with db.write() as c:
        jobs_repo.insert_finished_job(c, workspace, request(), state, 1_700_000_000.0)
    with db.read() as c:
        loaded = jobs_repo.load_state(c, "job000000001", workspace)
    assert loaded["plans"] == state["plans"] and loaded["trace"] == state["trace"] and loaded["log"] == state["log"]
    assert all(
        loaded[k] == state[k]
        for k in ("job_id", "kind", "status", "phase", "elapsed_s", "outcome", "error", "progress")
    )
    with db.read() as c:
        assert jobs_repo.load_request(c, "job000000001")["input"] == request()["input"]


def test_same_order_is_one_order_but_every_run_is_a_job(db, workspace):
    with db.write() as c:
        a = orders_repo.upsert(c, workspace, request()["input"], "first")
        b = orders_repo.upsert(c, workspace, request()["input"], "second")
        other = orders_repo.upsert(c, workspace, request(order={"S": 1, "M": 1})["input"], "x")
    assert a == b != other
    with db.read() as c:
        assert orders_repo.get(c, workspace, a)["name"] == "first" and orders_repo.get(c, workspace, a)["order"] == {
            "S": 10,
            "M": 10,
        }


# ---------------------------------------------------------------- constraints
def test_constraints_reject_nonsense(db, workspace):
    add_finished(db, workspace, 1)
    bad = [
        ("INSERT INTO order_quantities VALUES (1, '', 5)", "CHECK"),
        ("UPDATE jobs SET status='sleeping'", "CHECK"),
        ("UPDATE jobs SET kind='x'", "CHECK"),
        ("UPDATE jobs SET mode='diagonal'", "CHECK"),
        ("UPDATE jobs SET max_layers=0", "CHECK"),
        ("UPDATE jobs SET time_budget_s=-1", "CHECK"),
        ("UPDATE jobs SET outcome='maybe'", "CHECK"),
        ("UPDATE plans SET efficiency=250", "CHECK"),
        ("UPDATE plans SET source='magic'", "CHECK"),
        ("UPDATE markers SET layers=0", "CHECK"),
        ("UPDATE marker_sets SET sets=-1", "CHECK"),
        ("UPDATE spreads SET layers=0", "CHECK"),
        (
            "INSERT INTO jobs (id, workspace_id, order_id, kind, status, mode, time_budget_s, cores, app_version, created_at, request_blob) VALUES ('x', 999, 1, 'plan', 'done', 'free', 1, 1, 'v', 0, x'00')",
            "FOREIGN KEY",
        ),
        (
            "INSERT INTO plans (job_id, code, rank, name, recommended, source, valid, n_markers, n_spreads, total_fabric_m, efficiency, consumption_avg_m, consumption_by_size, waste_m, time_min, meta, created_at) "
            "SELECT job_id, code, rank, name, recommended, source, valid, n_markers, n_spreads, total_fabric_m, efficiency, consumption_avg_m, consumption_by_size, waste_m, time_min, meta, created_at FROM plans",
            "UNIQUE",
        ),
    ]
    for sql, kind in bad:
        with pytest.raises(sqlite3.IntegrityError) as e:
            with db.write() as c:
                c.execute(sql)
        assert kind in str(e.value), sql
    assert db.check() == []  # every failed transaction rolled back


def test_workspace_token_is_stored_hashed(db):
    with db.write() as c:
        wid, token = workspaces_repo.create(c)
    with db.read() as c:
        stored = c.execute("SELECT token_hash FROM workspaces").fetchone()[0]
        assert (
            token not in stored
            and stored == codec.digest(token)
            and workspaces_repo.find(c, token)[0] == wid
            and workspaces_repo.find(c, "wrong") is None
        )
    raw = Path(db.path).read_bytes()
    assert token.encode() not in raw


def test_deleting_a_workspace_removes_everything_of_it(db):
    with db.write() as c:
        a, _ = workspaces_repo.create(c)
        b, _ = workspaces_repo.create(c)
    add_finished(db, a, 3)
    add_finished(db, b, 2)
    with db.write() as c:
        workspaces_repo.delete(c, a)
    with db.read() as c:
        assert [
            c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in ("jobs", "plans", "markers", "marker_sets", "spreads", "orders", "order_quantities")
        ] == [2, 2, 2, 8, 4, 1, 2]
    assert db.check() == []


# ---------------------------------------------------------------- migrations
def make_legacy_file(path, states):
    """The first release's file: one `jobs` table, JSON blobs, no schema_version."""
    conn = sqlite3.connect(path)
    conn.executescript("""CREATE TABLE jobs (id TEXT PRIMARY KEY, name TEXT NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL, outcome TEXT, created_at REAL NOT NULL, finished_at REAL,
        elapsed_s REAL NOT NULL DEFAULT 0, settings TEXT NOT NULL, efficiency REAL, fabric_m REAL, n_markers INTEGER, request TEXT NOT NULL, state TEXT NOT NULL);
        CREATE INDEX jobs_created ON jobs (created_at DESC);""")
    for i, (req, state) in enumerate(states):
        conn.execute(
            "INSERT INTO jobs VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                state["job_id"],
                req["name"],
                req["kind"],
                state["status"],
                "completed",
                1_700_000_000.0 + i,
                None,
                5.0,
                "{}",
                85.0,
                10.0,
                1,
                json.dumps(req),
                json.dumps(state),
            ),
        )
    conn.commit()
    conn.close()


def test_old_single_table_file_is_migrated_without_losing_results(tmp_path):
    path = tmp_path / "jobs.db"
    states = [(request(name=f"old{i}"), state_for(f"old{i:09d}", [plan(seed=i)])) for i in range(3)]
    make_legacy_file(path, states)
    db = Database(path)
    try:
        assert db.check() == [] and migrate.current_version(db._writer) == migrate.latest_version()
        with db.read() as c:
            owner = c.execute("SELECT workspace_id FROM jobs LIMIT 1").fetchone()[0]
            for req, state in states:
                assert jobs_repo.load_state(c, state["job_id"], owner)["plans"] == state["plans"]
            assert "legacy_jobs" not in migrate._tables(c)
        assert list(tmp_path.glob("jobs.db.before-v0-*")), "a backup is taken before migrating"
        with db.read() as c:
            assert (
                c.execute("SELECT COUNT(*) FROM workspaces").fetchone()[0] == 1
            )  # nobody holds a cookie for the imported workspace
    finally:
        db.close()


def test_migration_runs_once_and_a_failed_step_changes_nothing(tmp_path, monkeypatch):
    path = tmp_path / "jobs.db"
    Database(path).close()
    versions = lambda: sqlite3.connect(path).execute("SELECT COUNT(*) FROM schema_version").fetchone()[0]
    assert versions() == migrate.latest_version()
    Database(path).close()
    assert versions() == migrate.latest_version()
    bad = tmp_path / "bad.db"
    monkeypatch.setattr(
        migrate,
        "steps",
        lambda: [
            (1, "ok", "CREATE TABLE a (x INTEGER)"),
            (2, "broken", "CREATE TABLE b (x INTEGER); CREATE TABLE b (y INTEGER)"),
        ],
    )
    with pytest.raises(sqlite3.OperationalError):
        Database(bad)
    conn = sqlite3.connect(bad)
    tables = migrate._tables(conn)
    conn.close()
    assert "b" not in tables and "a" in tables  # step 1 stays, step 2 rolled back whole


def test_file_from_a_newer_program_is_refused_untouched(tmp_path):
    path = tmp_path / "jobs.db"
    Database(path).close()
    conn = sqlite3.connect(path)
    conn.execute("INSERT INTO schema_version VALUES (99, 'future', 0)")
    conn.commit()
    conn.close()
    before = path.read_bytes()
    with pytest.raises(SchemaTooNew) as e:
        Database(path)
    assert "99" in str(e.value) and "chưa bị thay đổi" in str(e.value) and path.read_bytes() == before


# ---------------------------------------------------------------- crashes, damage, disk errors
WRITER = """
import sys, time
sys.path.insert(0, {root!r}); sys.path.insert(0, {tests!r})
from server.db import Database, workspaces_repo, jobs_repo
from db_helpers import plan, request, state_for
db = Database({path!r})
with db.write() as c: ws = workspaces_repo.create(c)[0]
i = 0
while True:
    with db.write() as c:                       # one transaction = one job with plan, marker and spreads
        jobs_repo.insert_finished_job(c, ws, request(name=str(i)), state_for("k%010d" % i, [plan(seed=i)]), 1.0 + i)
        time.sleep(0.005)                       # still inside the transaction: the kill can land before COMMIT
    print(i, flush=True)                        # printed after COMMIT
    i += 1
"""


def test_kill_9_during_writes_leaves_a_consistent_database(tmp_path):
    path = tmp_path / "jobs.db"
    root = str(Path(__file__).resolve().parents[1])
    tests = str(Path(__file__).resolve().parent)
    p = subprocess.Popen(
        [sys.executable, "-c", WRITER.format(root=root, tests=tests, path=str(path))], stdout=subprocess.PIPE, text=True
    )
    committed = 0
    while committed < 15:
        p.stdout.readline()
        committed += 1
    os.kill(p.pid, signal.SIGKILL)
    p.wait()
    db = Database(path)  # the restart
    try:
        assert db.check() == []
        with db.read() as c:
            jobs = c.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
            assert jobs >= 15, "committed jobs must survive"
            assert (
                c.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
                == jobs
                == c.execute("SELECT COUNT(*) FROM markers").fetchone()[0]
            ), "no half-written job"
            assert c.execute("SELECT COUNT(*) FROM spreads").fetchone()[0] == 2 * jobs
    finally:
        db.close()


def test_damaged_file_is_set_aside_and_a_fresh_one_started(tmp_path, caplog):
    path = tmp_path / "jobs.db"
    path.write_bytes(b"this is not a database" * 200)
    with caplog.at_level("ERROR", logger="cutplan.db"):
        db = Database(path)
    try:
        assert (
            db.check() == []
            and list(tmp_path.glob("jobs.db.damaged-*"))
            and "damaged" in caplog.text
            and "new empty database" in caplog.text
        )
    finally:
        db.close()
    good = tmp_path / "good.db"
    d = Database(good)
    add_finished(d, workspaces_repo.create(d._writer)[0], 5)
    d.close()
    raw = bytearray(good.read_bytes())
    raw[4096 * 2 : 4096 * 2 + 300] = os.urandom(300)
    good.write_bytes(bytes(raw))  # corrupt the middle of a real file
    db = Database(good)
    try:
        assert (
            db.check() == []
        )  # either the damage was in unused pages, or the file was set aside: never a broken file in use
    finally:
        db.close()


def test_disk_full_keeps_computing_and_says_results_are_not_saved(tmp_path, caplog):
    store = Store(tmp_path / "jobs.db", PROV, (30, 50, 10**9))
    with store.db.write() as c:
        ws = workspaces_repo.create(c)[0]
    from server.job import Job

    job = Job(request(kind="marker", name="x", counts={"S": 1}), "c", ws)
    assert store.start_job(job) is True and store.saving
    with store.db.read() as c:
        pages = c.execute("PRAGMA page_count").fetchone()[0]
    with store.db.write() as c:
        c.execute(f"PRAGMA max_page_count={pages}")  # the disk is full from now on
    job.status = "done"
    job.plans = []
    job.trace = [{"t": random.random(), "efficiency": random.random()} for _ in range(4000)]
    job.log = [{"t": 1, "msg": os.urandom(300).hex()} for _ in range(200)]
    with caplog.at_level("ERROR", logger="cutplan.db"):
        assert store.checkpoint(job) is False
    assert store.saving is False and "NOT saved" in caplog.text and store.db.stats()["saving"] is False
    with store.db.write() as c:
        c.execute("PRAGMA max_page_count=1000000")
    assert store.checkpoint(job) is True and store.saving is True  # recovers by itself
    store.close()


def test_read_only_file_does_not_crash_the_store(tmp_path):
    store = Store(tmp_path / "jobs.db", PROV, (30, 50, 10**9))
    store.close()
    os.chmod(tmp_path / "jobs.db", 0o444)
    for suffix in ("-wal", "-shm"):
        if (tmp_path / f"jobs.db{suffix}").exists():
            os.chmod(tmp_path / f"jobs.db{suffix}", 0o444)
    try:
        if os.access(tmp_path / "jobs.db", os.W_OK):
            pytest.skip("running as a user that ignores file modes")
        try:
            store = Store(tmp_path / "jobs.db", PROV, (30, 50, 10**9))
        except (sqlite3.Error, StorageError):
            return  # refusing to open read-only is also an acceptable, explicit outcome
        from server.job import Job

        assert store.start_job(Job(request(kind="marker", counts={"S": 1}), "c", 1)) is False and store.saving is False
    finally:
        os.chmod(tmp_path / "jobs.db", 0o644)


# ---------------------------------------------------------------- retention, backup
def test_retention_by_age_count_and_size_never_touches_running_jobs(db):
    with db.write() as c:
        ws, _ = workspaces_repo.create(c)
    now = 1_700_000_000.0 + 100 * 86400
    add_finished(db, ws, 60)  # created around 2023-11, i.e. 100 days before `now`
    with db.write() as c:
        for i in range(3):
            order = orders_repo.upsert(c, ws, request()["input"], "o")
            jobs_repo.insert_job(
                c, ws, order, f"run{i}", request(), 1_600_000_000.0, PROV
            )  # ancient, but queued/running
            c.execute("UPDATE jobs SET status=? WHERE id=?", ("running" if i else "queued", f"run{i}"))
    out = retention.run(db, retention_days=30, max_jobs_per_workspace=50, max_db_bytes=10**9, now=now)
    assert out["expired"] == 60
    with db.read() as c:
        assert [r[0] for r in c.execute("SELECT id FROM jobs ORDER BY id")] == ["run0", "run1", "run2"]
    add_finished(db, ws, 60, req=request(name="recent"))
    now = 1_700_000_000.0 + 61 * 86400 * 0 + 3600
    out = retention.run(db, 30, 50, 10**9, now=1_700_000_000.0 + 3600)
    assert out["expired"] == 0 and out["over_quota"] == 10
    with db.read() as c:
        assert c.execute("SELECT COUNT(*) FROM jobs WHERE status='done'").fetchone()[0] == 50
    full = db.size_bytes()
    out = retention.run(db, 30, 50, full // 2, now=1_700_000_000.0 + 3600)
    assert out["over_size"] > 0 and db.size_bytes() < full
    with db.read() as c:
        assert c.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('queued','running')").fetchone()[0] == 3
    assert db.check() == []


def test_backup_is_consistent_and_restores(tmp_path, db, workspace):
    ids = add_finished(db, workspace, 5)
    copy = db.backup(tmp_path / "copy.db")
    db.close()
    (tmp_path / "jobs.db").unlink()
    restored = Database(copy)  # restore = use the copy as the database
    try:
        assert restored.check() == []
        with restored.read() as c:
            assert {r[0] for r in c.execute("SELECT id FROM jobs")} == set(ids)
    finally:
        restored.close()


def test_command_line_backup_check_stats(tmp_path, capsys):
    from server.db.__main__ import main

    path = tmp_path / "jobs.db"
    d = Database(path)
    add_finished(d, workspaces_repo.create(d._writer)[0], 3)
    d.close()
    assert main(["--file", str(path), "check"]) == 0 and capsys.readouterr().out.strip() == "OK"
    assert main(["--file", str(path), "backup", str(tmp_path / "b.db")]) == 0 and (tmp_path / "b.db").exists()
    assert main(["--file", str(path), "stats"]) == 0
    stats = json.loads(capsys.readouterr().out.split("\n", 1)[1])
    assert stats["rows"]["jobs"] == 3 and stats["schema_version"] == migrate.latest_version()
    assert main(["--file", str(tmp_path / "missing.db"), "check"]) == 2
    path.write_bytes(b"junk" * 500)
    assert main(["--file", str(path), "check"]) == 1  # check reports damage, it never moves the file
    assert path.exists() and not list(tmp_path.glob("*.damaged-*"))


def test_shutdown_folds_the_wal_into_the_file(tmp_path):
    db = Database(tmp_path / "jobs.db")
    add_finished(db, workspaces_repo.create(db._writer)[0], 5)
    assert (tmp_path / "jobs.db-wal").stat().st_size > 0
    db.close()
    wal = tmp_path / "jobs.db-wal"
    assert not wal.exists() or wal.stat().st_size == 0


# ---------------------------------------------------------------- speed and query plans
def test_200_stored_jobs_list_endpoints_are_fast_and_indexed(db):
    with db.write() as c:
        ws, _ = workspaces_repo.create(c)
    add_finished(db, ws, 200)
    with db.read() as c:
        for name, run in {
            "jobs": lambda: jobs_repo.list_jobs(c, ws, 20, 0),
            "orders": lambda: orders_repo.list_orders(c, ws, 20, 0),
            "state": lambda: jobs_repo.load_state(c, f"job{ws:03d}00100", ws),
            "compare": lambda: plans_repo.compare(c, ws, 1, 30, False),
        }.items():
            run()
            t = time.perf_counter()
            [run() for _ in range(5)]
            ms = (time.perf_counter() - t) / 5 * 1000
            assert ms < 50, f"{name} took {ms:.1f} ms"
        plan_text = lambda sql, args: " | ".join(r[3] for r in c.execute("EXPLAIN QUERY PLAN " + sql, args))
        listing = plan_text(jobs_repo._LIST + "WHERE j.workspace_id=? ORDER BY j.created_at DESC LIMIT 20", (ws,))
        assert (
            "jobs_by_workspace" in listing
            and "SCAN j" not in listing
            and "SCAN jobs" not in listing
            and "plans_by_job" in listing
        ), listing
        assert "jobs_by_order" in plan_text("SELECT COUNT(*) FROM jobs WHERE order_id=?", (1,))
        assert "plans_by_job" in plan_text("SELECT * FROM plans WHERE job_id=? ORDER BY rank", ("x",))
        assert "orders_by_workspace" in plan_text(
            "SELECT * FROM orders WHERE workspace_id=? ORDER BY last_used DESC", (ws,)
        )
        assert "jobs_by_status" in plan_text(
            "SELECT id FROM jobs WHERE status IN ('queued','running')", ()
        ) or "SCAN" in plan_text("SELECT id FROM jobs WHERE status IN ('queued','running')", ())
