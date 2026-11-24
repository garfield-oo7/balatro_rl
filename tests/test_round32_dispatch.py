"""Round 32 dispatcher (scripts/round32_dispatch.py; round32_plan.md v4 sections 3.1, 5, 9 and 10; code review r1 B1,
B4, B5). The scheduler runs on Round 31's simulated clock and fake runner (`tests/test_round31_dispatch.Sim`); no game
is played."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import round32_check as C  # noqa: E402
import round32_dispatch as D  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
from test_round31_dispatch import Sim  # noqa: E402

MODELS = all((ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / f"shop13c_s{k}" / "final.zip").exists()
             for k in (1, 2, 3))
needs_models = pytest.mark.skipif(not MODELS, reason="needs the three shop13c finals in runs/")


def test_jobs_in_run_order_census_first_and_identity_pairs():
    (c1, census), (c2, rest) = D.jobs_for("production")
    rows = rss.round32_list("sample")
    assert (c1, c2) == ("census", "rest") and len(census) == 341 and len(rest) == 1314
    assert [(j.copy, j.deal) for j in census + rest] == [(int(r["copy"]), int(r["deal"])) for r in rows]
    arrivals = {(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"}
    assert {j.key for j in census} == arrivals
    assert all(j.capture and j.arm == "LHF2RR78AOa4" and j.sub == "" for j in census + rest)
    ident = D.jobs_for("identity")
    assert [c for c, _ in ident] == ["off", "on"] and [len(js) for _, js in ident] == [30, 30]
    assert [j.key for j in ident[0][1]] == [j.key for j in ident[1][1]] == D.identity_keys()
    assert not any(j.capture for j in ident[0][1]) and all(j.capture for j in ident[1][1])
    assert [[j.deal for j in js] for _, js in D.jobs_for("identity", [1, 13])] == [[980052, 980607]] * 2
    with pytest.raises(SystemExit, match="no identity game"):
        D.jobs_for("identity", [])


def test_admission_binds_the_pinned_sample():
    adm = D.admission()
    assert adm == {"route": "S", "list": "sample", "sha256": rss.ROUND32_LIST_SHA256["sample"]}


def test_deadline_is_the_earlier_of_the_hard_cap_and_the_forecast_factor_less_prior_time():
    assert D.deadline_seconds(6.0, None, 0.0) == 6 * 3600
    assert D.deadline_seconds(6.0, 3.0, 0.0) == 4.5 * 3600
    assert D.deadline_seconds(6.0, 5.0, 3600.0) == 5 * 3600
    assert D.deadline_seconds(22.0, 18.3, 1000.0) == 22 * 3600 - 1000


@pytest.mark.parametrize("platform,hard,forecast,ok", [
    ("linux", 22.0, 18.3, True), ("mac", 6.0, 4.5, True), ("linux", 22.0, None, True),
    ("linux", 22.0, 23.0, False),                    # the review's over-cap Linux forecast
    ("mac", 6.0, 6.5, False), ("linux", 20.0, 21.0, False), ("linux", 23.0, 18.0, False),
    ("linux", float("nan"), 18.0, False), ("linux", 22.0, float("inf"), False), ("linux", 22.0, 0.0, False),
    ("linux", 0.0, None, False), ("mac", -1.0, None, False),
])
def test_limits_are_finite_positive_and_the_forecast_within_the_cap(platform, hard, forecast, ok):
    assert (D.limit_failures(platform, hard, forecast) == []) == ok


# ------------------------------------------------------------------------------------------------ host ledger
def test_host_ledger_charges_every_run_smoke_and_settlement(tmp_path):
    led = tmp_path / "h.jsonl"
    led.write_text("\n".join(json.dumps(x) for x in (
        {"host": "mac:m", "active_seconds": 100.0, "out": "a"},                  # the build smoke's format
        {"host": "linux:l", "active_seconds": 5.0, "out": "b"},
        {"event": "start", "run_id": "r1", "host": "mac:m", "out": "c", "t": 0.0},
        {"event": "heartbeat", "run_id": "r1", "host": "mac:m", "active_seconds": 120.0},
        {"event": "stop", "run_id": "r1", "host": "mac:m", "active_seconds": 150.5},
        {"event": "start", "run_id": "r2", "host": "mac:m", "out": str(tmp_path / "d"), "t": 0.0},
        {"event": "heartbeat", "run_id": "r2", "host": "mac:m", "active_seconds": 300.0})) + "\n")
    assert D.prior_active(led, "mac:m") == 250.5 and D.prior_active(tmp_path / "none", "mac:m") == 0
    assert [x["run_id"] for x in D.unaccounted(led, "mac:m")] == ["r2"]     # interrupted: no stop line
    with pytest.raises(SystemExit, match="settle it on that host"):             # termination is verified locally
        D.settle(led, "r2")


HERE = f"linux:{__import__('socket').gethostname()}"


def open_run(tmp_path, **start):
    led = tmp_path / "h.jsonl"
    led.write_text(json.dumps({"event": "start", "run_id": "r2", "host": HERE, "out": str(tmp_path / "d"),
                               "t": 1000.0, "pid": 4242, "boot_id": D.boot_id(), "unit": "u.service", **start}) + "\n")
    return led


@pytest.mark.parametrize("alive, procs, active, why", [
    (True, [], False, "pid 4242 alive"),
    (False, ["77 python scripts/round32_dispatch.py worker --out d"], False, "1 processes"),
    (False, [], True, "unit active True"),
])
def test_settle_refuses_until_the_run_is_verified_ended(tmp_path, alive, procs, active, why):
    """Code review r2 B5: settlement charges a run only after its dispatcher PID is dead, no process names its output
    and its systemd unit is inactive; the ledger keeps the run open otherwise."""
    led = open_run(tmp_path)
    with pytest.raises(SystemExit, match=why):
        D.settle(led, "r2", now=lambda: 5000.0, alive=lambda pid: alive, unit=lambda u: (active, None),
                 procs=lambda out: procs)
    assert [x["run_id"] for x in D.unaccounted(led, HERE)] == ["r2"]


def test_settle_charges_a_conservative_bound_to_the_verified_end(tmp_path):
    """The charge is the wall time from the start row to the unit's recorded end, else to now: never the last
    heartbeat, which undercounts a run that kept working after it. A run of an earlier boot needs no process check."""
    led = open_run(tmp_path)
    ended = dict(now=lambda: 9000.0, alive=lambda pid: False, procs=lambda out: [])
    doc = D.settle(led, "r2", unit=lambda u: (False, 4000.0), **ended)
    assert doc["active_seconds"] == 3000.0 and D.prior_active(led, HERE) == 3000.0 and D.unaccounted(led, HERE) == []
    with pytest.raises(SystemExit, match="no open start line"):
        D.settle(led, "r2", unit=lambda u: (False, 4000.0), **ended)
    led = open_run(tmp_path, unit=None)
    assert D.settle(led, "r2", unit=lambda u: (False, None), **ended)["active_seconds"] == 8000.0
    led = open_run(tmp_path, boot_id="an-earlier-boot")
    doc = D.settle(led, "r2", now=lambda: 9000.0, alive=lambda pid: True, unit=lambda u: (False, None),
                   procs=lambda out: ["a live process"])
    assert doc["active_seconds"] == 8000.0


def test_settle_finds_a_live_run_process_however_its_out_was_typed(tmp_path):
    """The real process scan (no injection): a process whose command line names round32_dispatch.py with a relative
    `--out` that resolves to the run's OUT from its working directory is found, so settle refuses; once it exits it is
    gone. A process naming another OUT is not."""
    import subprocess
    (tmp_path / "w").mkdir()
    out = tmp_path / "runs" / "o"
    sleeper = [sys.executable, "-c", "import time; time.sleep(60)", "scripts/round32_dispatch.py", "worker", "--out"]
    p = subprocess.Popen(sleeper + ["../runs/o"], cwd=tmp_path / "w")
    q = subprocess.Popen(sleeper + ["../runs/other"], cwd=tmp_path / "w")
    try:
        import time as _t
        _t.sleep(0.5)
        live = D.run_processes(str(out))
        assert len(live) == 1 and live[0].startswith(f"{p.pid} ")
        led = open_run(tmp_path, out=str(out), unit=None, pid=999999999)
        with pytest.raises(SystemExit, match="1 processes"):
            D.settle(led, "r2")
    finally:
        p.kill(), q.kill(), p.wait(), q.wait()
    assert D.run_processes(str(out)) == []
    assert D.settle(led, "r2")["event"] == "settle"


def test_launch_and_settlement_hold_the_host_ledger_lock(tmp_path):
    """Code review r2 B5: another process holding the ledger lock blocks settlement (and a launch's checks and start
    row, which take the same lock) until it lets go."""
    import subprocess
    import time as _t
    led = open_run(tmp_path)
    hold = subprocess.Popen([sys.executable, "-c", (
        "import fcntl,sys,time; f=open(sys.argv[1],'a'); fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); "
        "time.sleep(1.5)"), f"{led.resolve()}.lock"], stdout=subprocess.PIPE, text=True)
    assert hold.stdout.readline().strip() == "held"
    t0 = _t.monotonic()
    D.settle(led, "r2", now=lambda: 2000.0, alive=lambda pid: False, unit=lambda u: (False, None),
             procs=lambda out: [])
    assert _t.monotonic() - t0 > 1.0
    hold.wait()
    with D.ledger_lock(led), D.ledger_lock(led):                    # re-entrant within one process
        pass
    src = Path(D.__file__).read_text()
    run_src = src[src.index("def run(mode"):src.index("    def log(e: dict)")]     # r3: the cut-off moved up
    assert run_src.index("lock.__enter__()") < run_src.index("unaccounted(") < run_src.index('"event": "start"') \
        < run_src.index("lock.__exit__")


def test_writes_between_disk_samples_are_bounded(tmp_path):
    """Code review r2 B5: every worker file stops at FILE_LIMIT and every launcher file at LOG_LIMIT, so one game
    writes at most DISK_MARGIN between two samples and the cutoff leaves room for every in-flight game and the log."""
    import subprocess
    assert D.DISK_MARGIN == D.FILE_LIMIT * D.FILES_PER_GAME
    src = Path(D.__file__).read_text()
    assert "cutoff = DISK_CAP - DISK_MARGIN * workers - LOG_LIMIT * TAIL_FILES" in src     # r3 item 6: every tail file
    wm = src[src.index("def worker_main"):src.index("win: dict[str, float] = {}")]
    assert "setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))" in wm
    r = subprocess.run([sys.executable, "-c", (
        "import resource,sys; resource.setrlimit(resource.RLIMIT_FSIZE, (1000, 1000))\n"
        "try:\n with open(sys.argv[1],'wb') as f: f.write(b'x'*5000)\nexcept OSError as e: print('refused', e.errno)"),
        str(tmp_path / "big")], capture_output=True, text=True)
    assert r.stdout.startswith("refused 27"), r                     # EFBIG: Python ignores SIGXFSZ


def test_charge_imports_an_earlier_ledger_once(tmp_path):
    old = tmp_path / "smoke.jsonl"
    old.write_text(json.dumps({"host": "linux:l", "mode": "identity", "out": "runs/s/identity",
                               "active_seconds": 1198.2}) + "\n" + json.dumps(
        {"host": "linux:l", "out": "runs/s/identity_b", "active_seconds": 787.3}) + "\n")
    led = tmp_path / "h.jsonl"
    doc = D.charge(led, old, "linux:l", root=tmp_path)
    assert doc["active_seconds"] == pytest.approx(1985.5) and doc["outs"] == [
        str(tmp_path / "runs/s/identity"), str(tmp_path / "runs/s/identity_b")]
    assert D.prior_active(led, "linux:l") == pytest.approx(1985.5)
    assert Path(f"{tmp_path}/runs/s/identity.log") in D.host_outputs(led, "linux:l")   # its launcher files count
    with pytest.raises(SystemExit, match="already charged"):
        D.charge(led, old, "linux:l", root=tmp_path)


@needs_models
def test_an_unaccounted_retry_refuses_the_launch(tmp_path, monkeypatch):
    import socket
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    led.write_text(json.dumps({"event": "start", "run_id": "r9", "host": f"linux:{socket.gethostname()}",
                               "out": "x", "t": 0.0}) + "\n")
    with pytest.raises(SystemExit, match="settle"):
        D.run("identity", tmp_path / "o", "linux", 1, 22.0, None, None, None, led, [1], skip_host_checks=True)


def test_hard_cap_above_the_plan_refuses(tmp_path, monkeypatch):
    monkeypatch.setattr(D, "HOST_LEDGER", tmp_path / "h")
    with pytest.raises(SystemExit, match="passes the plan"):
        D.run("identity", tmp_path / "o", "mac", 1, 7.0, None, None, None, tmp_path / "h", [1], skip_host_checks=True)
    with pytest.raises(SystemExit, match="cap"):
        D.run("identity", tmp_path / "o", "linux", 1, 22.0, 23.0, None, None, tmp_path / "h", [1],
              skip_host_checks=True)


# ------------------------------------------------------------------------------------------------ the scheduler
def sim_disp(sim, jobs, workers=1, cells=None, **kw):
    return D.Dispatcher(cells or [("block", jobs)], workers, barriers=bool(cells), clock=sim.clock, runner=sim,
                        check=kw.pop("check", lambda j, r, b: []), power=sim.power, sleep=sim.sleep, power_every=1.0,
                        tick=1.0, read=lambda f: f.encode(), call=sim.call, **kw)


def test_disk_cap_closes_dispatch_and_terminates_in_flight_games(monkeypatch):
    monkeypatch.setattr(D, "DISK_EVERY", 0.0)
    sim = Sim({1: 10, 2: 10, 3: 10})
    used = {"b": 0}

    def check(j, r, b):
        used["b"] += 6 * 10**8                       # each record adds 0.6 GB
        return []
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2, 3)], deadline=None, check=check,
                   disk=lambda: used["b"]).run()
    assert out["closed"] == "disk_cap" and not out["complete"]
    assert [r["status"] for r in out["records"]] == ["pass", "disk_cap"]   # over the cut-off: not accepted


def test_a_game_over_the_cut_off_is_not_accepted_between_samples(monkeypatch):
    """The disk is sampled again before acceptance, so output written between two DISK_EVERY samples cannot be
    accepted over the cut-off."""
    monkeypatch.setattr(D, "DISK_EVERY", 10**9)
    sim = Sim({1: 10, 2: 10})
    used = {"b": 0}

    def check(j, r, b):
        used["b"] += 10**9 if j.deal == 2 else 0
        return []
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2)], deadline=None, check=check, disk=lambda: used["b"],
                   disk_cap=900 * 10**6).run()
    assert [r["status"] for r in out["records"]] == ["pass", "disk_cap"] and out["closed"] == "disk_cap"


def test_an_archive_mismatch_stops_the_pass():
    sim = Sim({1: 10, 2: 10, 3: 10})
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2, 3)], deadline=None,
                   check=lambda j, r, b: ["mismatch"] if j.deal == 1 else []).run()
    assert out["closed"] == "failure" and [r["deal"] for r in out["records"]] == [1]


def test_deadline_terminates_in_flight_work():
    sim = Sim({1: 60, 2: 60})
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2)], deadline=100).run()
    assert out["closed"] == "deadline" and sim.terminated == [2]


def test_census_first_no_rest_game_starts_before_the_census_passed():
    """Code review r1 B5: a barrier after the arrival census; a non-arrival never starts while a census game runs."""
    sim = Sim({1: 10, 2: 50, 3: 5, 4: 5, 5: 5})
    cells = [("census", [D.Job(1, d, "census") for d in (1, 2)]), ("rest", [D.Job(1, d, "rest") for d in (3, 4, 5)])]
    out = sim_disp(sim, [], workers=3, cells=cells, deadline=None).run()
    assert out["complete"]
    t_census_done = max(r["t1"] for r in out["records"] if r["cell"] == "census")
    assert min(t for t, w, d, c in sim.started if c == "rest") >= t_census_done


def test_a_capped_exit_after_the_census_keeps_the_census():
    sim = Sim({1: 10, 2: 10, 3: 500})
    cells = [("census", [D.Job(1, d, "census") for d in (1, 2)]), ("rest", [D.Job(1, 3, "rest")])]
    out = sim_disp(sim, [], workers=2, cells=cells, deadline=100).run()
    assert out["closed"] == "deadline"
    assert [(r["cell"], r["status"]) for r in out["records"]] == [("census", "pass"), ("census", "pass"),
                                                                    ("rest", "terminated")]


def test_heartbeats_record_active_time(monkeypatch):
    monkeypatch.setattr(D, "HEARTBEAT_EVERY", 20.0)
    sim = Sim({1: 70})
    beats = []
    sim_disp(sim, [D.Job(1, 1, "block")], deadline=None, heartbeat=beats.append).run()
    assert beats and beats == sorted(beats) and all(b2 - b1 >= 20.0 for b1, b2 in zip(beats, beats[1:]))


# ------------------------------------------------------------------------------------------------ the gate and acceptance
def staged_game(out: Path, job: D.Job, n: int = 0, capture: bool | None = None) -> Path:
    """A staged record with its capture parts, as a worker leaves it (stand-in bytes)."""
    import gzip
    part = out / job.sub / "staged" / f"{job.agent}_{job.deal}_a{n}"
    (part / "capture" / "records").mkdir(parents=True, exist_ok=True)
    cap = job.capture if capture is None else capture
    parts = {}
    if cap:
        for p in ("records", "public", "hidden"):
            (part / "capture" / p).mkdir(parents=True, exist_ok=True)
            raw = gzip.compress(json.dumps({"p": p, "deal": job.deal}).encode(), mtime=0)
            (part / "capture" / p / f"{job.agent}_{job.deal}.json.gz").write_bytes(raw)
            parts[p] = {"file": f"{p}/{job.agent}_{job.deal}.json.gz", "sha256": hashlib.sha256(raw).hexdigest(),
                        "bytes": len(raw)}
    f = part / f"{job.agent}_{D.ARM}_{job.deal}.jsonl"
    f.write_text(json.dumps({"row": {"seed": job.deal}, "seconds": 1.0, "reset_hash": "0" * 64,
                             "round32": {"capture": cap, "parts": parts}}))
    return f


def finish(out: Path, job: D.Job, f: Path, fails: list[str], status: str | None = None, run_id: str = "r1") -> dict:
    """What the dispatcher does with one checked game: its record, published when it passed, then its ledger row."""
    data = f.read_bytes()
    r = {"copy": job.copy, "deal": job.deal, "cell": job.cell, "status": status or ("fail" if fails else "pass"),
         "failures": fails, "file": str(f), "sha256": hashlib.sha256(data).hexdigest(), "run_id": run_id}
    if r["status"] == "pass":
        r = D.publish(out, job, r)
    elif r["status"] == "fail":
        (out / "invalid.json").write_text(json.dumps({"game": [job.copy, job.deal], "failures": fails}))
    with open(out / "ledger.jsonl", "a") as fh:
        fh.write(json.dumps(r) + "\n")
    return r


@pytest.fixture
def stub_checks(monkeypatch):
    """The checker's game comparisons stubbed: archive passes, coverage passes, on/off passes."""
    calls = {"coverage": 0}
    monkeypatch.setattr(C, "archive_failures", lambda key, g, **k: [])
    monkeypatch.setattr(C, "onoff_failures", lambda lab, a, b: [])

    def cov(key, g, cap, anchors=None):
        calls["coverage"] += 1
        return {f: [] for f in C.COVERAGE_FIELDS}
    monkeypatch.setattr(C, "coverage_failures", cov)
    return calls


def check_one(out, job, f):
    return D.game_checker(out)(job, D.Result(True, str(f)), f.read_bytes())


def test_a_passing_game_is_published_with_its_acceptance_record(tmp_path, stub_checks):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)
    assert check_one(out, job, f) == [] and (f.parent / "coverage.json").exists()
    assert not (out / "ckpt").exists() and not (out / "capture").exists()       # nothing published before acceptance
    finish(out, job, f, [])
    acc = C.accepted_games(out, "census")
    g = acc[(1, 980607)]
    assert g["line"]["row"]["seed"] == 980607 and g["coverage"]["record_sha256"] == g["ledger"]["sha256"]
    assert set(C.accepted_games(out, "rest")) == {(1, 980607)}                   # one production ckpt for both cells
    assert (out / "ckpt" / f.name).exists() and (out / "capture" / "records").is_dir()


@pytest.mark.parametrize("tamper", ["part", "coverage", "line", "missing_part", "stale_receipt"])
def test_accepted_games_reverifies_every_bound_file(tmp_path, stub_checks, tamper):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)
    check_one(out, job, f)
    r = finish(out, job, f, [])
    if tamper == "part":
        (out / "capture" / r["parts"]["public"]["file"]).write_bytes(b"x")
    elif tamper == "missing_part":
        (out / "capture" / r["parts"]["hidden"]["file"]).unlink()
    elif tamper == "coverage":
        (out / r["coverage"]["file"]).write_text("{}")
    elif tamper == "line":
        (out / "ckpt" / f.name).write_text("{}")
    else:                                            # a receipt for another line, re-bound in the ledger row
        cf = out / r["coverage"]["file"]
        cf.write_text(json.dumps({"record_sha256": "0" * 64, "fields": {x: [] for x in C.COVERAGE_FIELDS}}))
        r["coverage"]["sha256"] = hashlib.sha256(cf.read_bytes()).hexdigest()
        (out / "ledger.jsonl").write_text(json.dumps(r) + "\n")
    with pytest.raises(ValueError):
        C.accepted_games(out, "census")


def test_an_archive_failure_returns_at_once_and_invalidates_the_pass(tmp_path, stub_checks, monkeypatch):
    out = tmp_path / "o"
    a, b = D.Job(1, 980607, "census"), D.Job(2, 980607, "census")
    fa = staged_game(out, a)
    check_one(out, a, fa)
    finish(out, a, fa, [])
    monkeypatch.setattr(C, "archive_failures", lambda key, g, **k: ["trace differs"])
    fb = staged_game(out, b)
    fails = check_one(out, b, fb)
    assert fails == ["archive: trace differs"] and not (fb.parent / "coverage.json").exists()
    finish(out, b, fb, fails)
    assert C.run_status(out)["status"] == "invalid" and (out / "invalid.json").exists()
    with pytest.raises(ValueError, match="invalid"):
        C.accepted_games(out, "census")                 # a later mismatch invalidates earlier acceptances too
    with pytest.raises(SystemExit, match="invalid"):
        D.main(["prefix", str(out)])
    assert not (out / "ckpt" / fb.name).exists()


def test_a_refused_archive_reference_is_an_archive_failure_not_a_crash(tmp_path, stub_checks, monkeypatch):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)

    def refuse(key, g, **k):
        raise SystemExit("B12: sha256 is not the bound one")
    monkeypatch.setattr(C, "archive_failures", refuse)
    fails = check_one(out, job, f)
    assert len(fails) == 1 and fails[0].startswith(f"{job.agent} deal {job.deal}: archive: the archive reference")


def test_a_coverage_failure_is_accepted_and_kept_apart(tmp_path, stub_checks, monkeypatch):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    monkeypatch.setattr(C, "coverage_failures", lambda *a, **k: {**{f: [] for f in C.COVERAGE_FIELDS},
                                                                  "masks": ["bad"]})
    f = staged_game(out, job)
    assert check_one(out, job, f) == []
    finish(out, job, f, [])
    assert C.run_status(out)["status"] != "invalid"
    assert C.accepted_games(out, "census")[job.key]["coverage"]["fields"]["masks"] == ["bad"]


def test_an_unreadable_capture_is_a_coverage_failure_of_every_field(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "archive_failures", lambda key, g, **k: [])
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)
    (f.parent / "capture" / "public" / f"{job.agent}_{job.deal}.json.gz").write_bytes(b"not the part")
    assert check_one(out, job, f) == []
    cov = json.loads((f.parent / "coverage.json").read_text())["fields"]
    assert all(cov[x] for x in C.COVERAGE_FIELDS)


def test_an_error_in_the_coverage_checks_is_a_field_failure_not_a_pass_failure(tmp_path, stub_checks, monkeypatch):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")

    def raises(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(C, "coverage_failures", raises)
    f = staged_game(out, job)
    assert check_one(out, job, f) == []
    cov = json.loads((f.parent / "coverage.json").read_text())["fields"]
    assert all(cov[x] for x in C.COVERAGE_FIELDS)


def test_a_pin_refusal_or_an_interrupt_is_never_turned_into_missing_fields(tmp_path, stub_checks, monkeypatch):
    """Fix A point 15 (code review r2): a pinned-list refusal at the fixture-list read is a run-level failure of the
    gate (the pass is invalid), and an interrupt propagates; neither becomes a blocked coverage field."""
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")

    def pin(*a, **k):
        raise SystemExit("Round 32 list rr78_replay20: sha256 x is not the pinned y")
    monkeypatch.setattr(C, "coverage_failures", pin)
    f = staged_game(out, job)
    fails = check_one(out, job, f)
    assert fails and fails[0].startswith("pin: ") and not (f.parent / "coverage.json").exists()

    def interrupt(*a, **k):
        raise KeyboardInterrupt
    monkeypatch.setattr(C, "coverage_failures", interrupt)
    with pytest.raises(KeyboardInterrupt):
        check_one(out, job, staged_game(out, job, 1))


def test_a_list_changed_after_launch_fails_the_next_gate(tmp_path, stub_checks, monkeypatch):
    """Fix A point 15: the list files are re-hashed at every gate (never a memo), so a list edited after the launch
    check refuses the next game."""
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    assert D.list_pin_failures() == []
    fake = tmp_path / "identity30.tsv"
    fake.write_text("edited\n")
    real = rss.round32_list_path
    monkeypatch.setattr(rss, "round32_list_path", lambda n: fake if n == "identity30" else real(n))
    fails = check_one(out, job, staged_game(out, job))
    assert fails and fails[0].startswith("pin: list identity30")
    with pytest.raises(SystemExit, match="identity30"):
        D.list_pins()


def test_a_capture_on_line_with_no_parts_keeps_its_all_failed_receipt(tmp_path, monkeypatch):
    """Code review r2 B4: a capture-on line with no capture parts is accepted with a persisted coverage receipt that
    fails every field; `accepted_games` requires it."""
    monkeypatch.setattr(C, "archive_failures", lambda key, g, **k: [])
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)
    line = json.loads(f.read_text())
    line["round32"]["parts"] = {}
    f.write_text(json.dumps(line))
    assert check_one(out, job, f) == []
    r = finish(out, job, f, [])
    assert r["coverage"] is not None and (out / r["coverage"]["file"]).exists()
    acc = C.accepted_games(out, "census")[job.key]
    assert all(acc["coverage"]["fields"][x] for x in C.COVERAGE_FIELDS)
    (out / r["coverage"]["file"]).unlink()
    with pytest.raises(ValueError, match="coverage receipt missing"):
        C.accepted_games(out, "census")


def test_identity_pairs_are_compared_as_each_on_record_arrives(tmp_path, stub_checks, monkeypatch):
    """Code review r1 B1: the on line is compared with its accepted off line in the gate; a mismatch fails the game
    (closing dispatch, invalidating the pass) before any further dispatch."""
    out = tmp_path / "o"
    off, on = D.Job(1, 980052, "off"), D.Job(1, 980052, "on")
    f_off = staged_game(out, off)
    assert check_one(out, off, f_off) == []
    finish(out, off, f_off, [])
    f_on = staged_game(out, on)
    seen = []
    monkeypatch.setattr(C, "onoff_failures", lambda lab, a, b: seen.append((a["round32"]["capture"],
                                                                            b["round32"]["capture"])) or ["traces differ"])
    fails = check_one(out, on, f_on)
    assert seen == [(False, True)] and fails == ["identity: traces differ"]
    missing = D.Job(2, 980052, "on")
    assert check_one(out, missing, staged_game(out, missing))[0].startswith("identity: ")   # no accepted off line


def test_an_empty_or_partial_identity_report_never_certifies(tmp_path, stub_checks, monkeypatch):
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    out = tmp_path / "o"
    out.mkdir()
    (out / "ledger.jsonl").write_text("")
    rep = D.identity_report(out, True)
    assert rep["pass"] is False and rep["expected"] == 30 and rep["pairs"] == 0
    for cell in ("off", "on"):
        job = D.Job(1, 980052, cell)
        f = staged_game(out, job)
        check_one(out, job, f)
        finish(out, job, f, [])
    assert D.identity_report(out, False, [1])["pass"] is False                # no manifest yet: incomplete
    finalize(out, "identity", led, walk=[1])          # r3: the status is the run state's (a complete stop), no override
    smoke = D.identity_report(out, False, [1])
    assert smoke["pass"] is True and smoke["certification"] is False and smoke["pairs"] == 1
    assert smoke["coverage"]["masks"] == {"pass": 1, "fail": []}
    assert D.identity_report(out, True, None)["pass"] is False                 # 1 of the 30 frozen pairs


# ------------------------------------------------------------------------------------------------ the snapshot
MODELS3 = {1: "a", 2: "b", 3: "c"}


def finalize(out: Path, mode: str, led: Path, head: str = "h0", platform: str = "linux", run_id: str = "r1",
             host: str = "linux:h", walk=None, complete: bool = True, closed: str | None = None) -> None:
    """The files a dispatcher exit leaves: the launch binding, the manifest and the launch's start and stop rows, in the
    form `run` writes them (code review r3: the run state reads each row's mode and the stop's closure)."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "ledger.jsonl").touch()
    closed = closed or ("complete" if complete else "deadline")
    bind = {"mode": mode, "head": head, "platform": platform, "models": {str(k): v for k, v in MODELS3.items()},
            "list_sha256": D.list_pins(), "walk": walk, "host_ledger": str(led.resolve()), "arm": D.ARM}
    (out / "launch.json").write_text(json.dumps(bind))
    (out / "manifest.json").write_text(json.dumps({**bind, "run_id": run_id, "complete": complete, "closed": closed}))
    for ev in ("start", "stop"):
        D.append_ledger(led, {"event": ev, "run_id": run_id, "host": host, "mode": mode, "out": str(out.resolve()),
                              "head": head, "active_seconds": 100.0, **({"closed": closed} if ev == "stop" else {})})


def identity_out(tmp_path, led, keys=None, name="ident", **kw) -> Path:
    out = tmp_path / name
    for cell in ("off", "on"):
        for key in (D.identity_keys() if keys is None else keys):
            job = D.Job(*key, cell)
            f = staged_game(out, job)
            assert check_one(out, job, f) == []
            finish(out, job, f, [])
    finalize(out, "identity", led, **kw)
    return out


def test_an_empty_acceptance_ledger_never_certifies(tmp_path, monkeypatch):
    """Code review r2 B1, the review's probe: a manifest that claims 30 passing pairs, an empty acceptance ledger and a
    start and a stop row in the host ledger. The certification is rebuilt from the accepted files and refuses."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)          # r3: an identity run is read from the campaign ledger only
    out = tmp_path / "noncert"
    finalize(out, "identity", led)
    man = json.loads((out / "manifest.json").read_text())
    man["identity"] = {"certification": True, "pass": True, "pairs": 30, "keys": [list(k) for k in D.identity_keys()]}
    (out / "manifest.json").write_text(json.dumps(man))
    bad = D.certification_failures(out, "linux", "h0", MODELS3, D.list_pins(), led)
    assert any("0 of the 30 frozen identity keys" in x for x in bad), bad


def test_a_certification_is_rebuilt_from_the_accepted_files(tmp_path, stub_checks, monkeypatch):
    """Code review r2 B1: exactly the 30 pinned keys in each cell, the on/off comparison and the coverage re-run on the
    accepted parts, the start and stop rows of every accepting launch on the right host and head."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)          # r3: an identity run is read from the campaign ledger only
    out = identity_out(tmp_path, led)
    args = ("linux", "h0", MODELS3, D.list_pins(), led)
    bad, ev = D.certification(out, *args)
    assert bad == [] and ev["ledger_sha256"] and ev["coverage"]["masks"] == {"pass": 30, "fail": []}
    assert D.certification_failures(out, "linux", "h1", MODELS3, D.list_pins(), led)          # another head
    assert D.certification_failures(out, "mac", "h0", MODELS3, D.list_pins(), led)            # another host
    assert D.certification_failures(out, *args[:-1], tmp_path / "fresh.jsonl")                # another ledger
    monkeypatch.setattr(C, "onoff_failures", lambda lab, a, b: ["traces differ"])
    assert any("differs" in x for x in D.certification_failures(out, *args))                  # on/off recomputed
    monkeypatch.setattr(C, "onoff_failures", lambda lab, a, b: [])
    monkeypatch.setattr(C, "coverage_failures", lambda key, g, cap, anchors=None: {
        **{f: [] for f in C.COVERAGE_FIELDS}, "masks": ["x"]})
    assert any("receipt" in x for x in D.certification_failures(out, *args))                  # coverage re-run


@pytest.mark.parametrize("damage", ["extra_key", "missing_key", "walk", "open_launch", "foreign_run", "incomplete",
                                    "invalid"])
def test_a_certification_refuses_anything_but_the_frozen_complete_run(tmp_path, stub_checks, damage, monkeypatch):
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)          # r3: an identity run is read from the campaign ledger only
    keys = D.identity_keys()
    if damage == "missing_key":
        out = identity_out(tmp_path, led, keys[:-1])
    elif damage == "extra_key":
        out = identity_out(tmp_path, led, keys + [(2, 980999)])
    else:
        out = identity_out(tmp_path, led, walk=[1] if damage == "walk" else None,
                           complete=damage != "incomplete", closed="incomplete" if damage == "incomplete" else None)
    if damage == "open_launch":
        D.append_ledger(led, {"event": "start", "run_id": "r2", "host": "linux:h", "out": str(out), "head": "h0"})
    elif damage == "foreign_run":                     # a game accepted by a launch with no rows in the host ledger
        rows = C.ledger_rows(out)
        rows[0]["run_id"] = "elsewhere"
        (out / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    elif damage == "invalid":
        (out / "invalid.json").write_text("{}")
    assert D.certification_failures(out, "linux", "h0", MODELS3, D.list_pins(), led)


def test_an_interrupted_production_run_keeps_its_checked_prefix_and_an_interrupted_identity_never_certifies(
        tmp_path, stub_checks, monkeypatch):
    """Amendment A2 item 1, as code review r3 item 7 reads it: a production run closed by a worker crash is resumable
    while the caps permit, so the snapshot reads it ("resumable", its accepted games kept) but no prefix is computed
    from it until a refused resume caps it (`test_interrupted_prefix_requires_cap_refusal_and_uses_latest_attempt`);
    an identity batch closed the same way does not certify, since certification needs all 30 checked pairs and
    disposition complete."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    out = tmp_path / "prod"
    for r in rss.round32_list("sample")[:2]:
        job = D.Job(int(r["copy"]), int(r["deal"]), "census")
        f = staged_game(out, job)
        check_one(out, job, f)
        finish(out, job, f, [])
    finalize(out, "production", led, complete=False, closed="interrupted")
    snap = C.accepted_snapshot(out)
    assert snap["doc"]["disposition"] == "resumable" and len(snap["games"]["production"]) == 2
    with pytest.raises(SystemExit, match="not final"):
        D.main(["prefix", str(out)])
    ident = identity_out(tmp_path, led, complete=False, closed="interrupted")
    assert C.accepted_snapshot(ident)["doc"]["disposition"] == "resumable"
    bad = D.certification_failures(ident, "linux", "h0", MODELS3, D.list_pins(), led)
    assert any("resumable" in x for x in bad), bad


def test_the_snapshot_refuses_an_unfinished_or_changed_run(tmp_path, stub_checks):
    led = tmp_path / "h.jsonl"
    out = tmp_path / "prod"
    rows = rss.round32_list("sample")
    for r in rows[:2]:
        job = D.Job(int(r["copy"]), int(r["deal"]), "census")
        f = staged_game(out, job)
        check_one(out, job, f)
        finish(out, job, f, [])
    with pytest.raises(ValueError, match="not a finished"):
        C.accepted_snapshot(out)                         # still running: no launch binding or manifest
    finalize(out, "production", led, complete=False, closed="incomplete")
    with pytest.raises(ValueError, match="incomplete"):
        C.accepted_snapshot(out)
    finalize(out, "production", led, complete=False, closed="deadline", run_id="r2")   # r3: a resume is a new attempt
    snap = C.accepted_snapshot(out)
    doc = snap["doc"]
    assert doc["disposition"] == "capped" and set(doc["cells"]) == {"production"} and len(snap["games"]["production"]) == 2
    assert C.verify_snapshot(doc) == []
    job = D.Job(int(rows[2]["copy"]), int(rows[2]["deal"]), "census")
    f = staged_game(out, job)
    check_one(out, job, f)
    finish(out, job, f, [])                              # a resume accepted one more game
    assert C.verify_snapshot(doc)
    D.append_ledger(led, {"event": "start", "run_id": "r3", "host": "linux:h", "out": str(out), "head": "h0"})
    with pytest.raises(ValueError, match="no stop row"):
        C.accepted_snapshot(out)


def test_the_receipt_binds_certifications_rebuilt_from_their_files(tmp_path, stub_checks, monkeypatch):
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    monkeypatch.setattr(D.r31d, "head", lambda: ("h0", False))
    monkeypatch.setattr(D.socket, "gethostname", lambda: "h")
    lin = identity_out(tmp_path, led)
    rp = tmp_path / "reprice.md"
    rp.write_text("paired identity timings; forecast 18.3 h")
    sha = D.make_receipt(tmp_path / "receipt.json", "linux", 22.0, 18.3, [lin], led, rp)
    raw = (tmp_path / "receipt.json").read_bytes()
    args = ("linux", 22.0, 18.3, "h0", led, MODELS3)
    assert D.receipt_failures(raw, sha, *args) == []
    assert D.receipt_failures(raw, "0" * 64, *args)                              # other bytes
    assert D.receipt_failures(raw, sha, "linux", 22.0, 18.3, "h1", led, MODELS3)  # another head
    assert D.receipt_failures(raw, sha, "mac", 6.0, 4.5, "h0", led, MODELS3)      # Mac production: no Mac identity
    doc = json.loads(raw)
    for k, v in (("forecast_hours", 23.0), ("charged", ["f" * 64]), ("reprice", None), ("made_at", None)):
        r2 = json.dumps({**doc, k: v}).encode()
        assert D.receipt_failures(r2, hashlib.sha256(r2).hexdigest(), *args), k
    D.append_ledger(led, {"event": "charge", "host": "linux:h", "source_sha256": "e" * 64, "t": doc["made_at"] - 1})
    assert D.receipt_failures(raw, sha, *args)                                   # a charge the receipt omitted
    lines = led.read_text().splitlines()[:-1]
    led.write_text("\n".join(lines) + "\n")
    assert D.receipt_failures(raw, sha, *args) == []
    rp.write_text("changed")
    assert D.receipt_failures(raw, sha, *args)                                   # the reprice changed under it
    rp.write_text("paired identity timings; forecast 18.3 h")
    job = D.Job(*D.identity_keys()[0], "on")
    rows = C.ledger_rows(lin)
    rows.append(rows[-1])                                                        # the acceptance ledger changed
    (lin / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    assert D.receipt_failures(raw, sha, *args)
    assert D.receipt_failures(None, None, "linux", 22.0, None)
    other = tmp_path / "other.jsonl"
    assert D.ledger_failures(other, "linux", "linux") and D.ledger_failures(led, "linux", "linux") == []
    del job


# ------------------------------------------------------------------------------------------------ first failure
def test_a_gate_mismatch_terminates_in_flight_work_instead_of_draining_it():
    """Code review r2 B1: Round 31's scheduler closes submissions on a failed game but lets in-flight games finish
    (`round31_dispatch.py:303-311,335-365`). Round 32 terminates them at once."""
    sim = Sim({1: 10, 2: 50, 3: 50})
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2, 3)], workers=3, deadline=None,
                   check=lambda j, r, b: ["mismatch"] if j.deal == 1 else []).run()
    assert out["closed"] == "failure"
    assert [(r["deal"], r["status"]) for r in out["records"]] == [(1, "fail"), (2, "terminated"), (3, "terminated")]
    assert sim.terminated


def sim_run(tmp_path, monkeypatch, walk, durations, *, errors=None, check=None, pins=None, out=None):
    """One simulated identity launch through `run` (comparisons stubbed by the caller): `errors[deal]` makes that game's
    worker return an error instead of a record; `pins()` the dispatcher's pin re-check."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    if not MODELS:
        monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    sim = Sim(durations)
    files, jobs = {}, {}
    out = out or tmp_path / "out"
    errors = errors or {}

    def factory():
        orig_poll = sim.poll

        def start(w, job):
            files[w], jobs[w] = staged_game(out.resolve(), job), job
            Sim.start(sim, w, job)

        def poll():
            return [(w, D.Result(False, error=errors[jobs[w].deal]) if jobs[w].deal in errors else
                     D.Result(True, str(files[w]), r.t0, r.t1, r.seconds, t_commit=r.t_commit))
                    for w, r in orig_poll()]
        sim.start, sim.poll, sim.close = start, poll, lambda: None
        return sim
    kw = dict(skip_host_checks=True, runner_factory=factory, clock=sim.clock, sleep=sim.sleep, power=sim.power,
              check=check, dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0,
                                          **({"pins": pins} if pins else {})})
    code = D.run("identity", out, "linux", 2, 22.0, None, None, None, led, walk, **kw)
    return code, out, sim


def test_the_earliest_failure_is_kept_with_its_game_and_run_id(tmp_path, stub_checks, monkeypatch):
    """Should-fix 1 (code review r2): the first failure goes to invalid.json, the manifest and the log, with its game
    key and run ID; the other in-flight game is terminated, never drained into a second failure."""
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    code, out, _ = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9},
                           check=lambda job, res, data: [f"archive: mismatch {job.deal}"])
    assert code == 1
    rows = C.ledger_rows(out)
    assert [(r["deal"], r["status"]) for r in rows] == [(k1[1], "fail"), (k2[1], "terminated")]
    first = json.loads((out / "invalid.json").read_text())
    man = json.loads((out / "manifest.json").read_text())
    assert first["game"] == list(k1) and first["failures"] == [f"archive: mismatch {k1[1]}"]
    assert first["run_id"] == man["run_id"] and man["first_failure"] == first
    assert all(r["run_id"] == man["run_id"] for r in rows)
    log = json.loads((out / "power_log.json").read_text())
    assert [e["game"] for e in log if e["event"] == "first_failure"] == [list(k1)]


def test_a_worker_crash_interrupts_the_launch_and_a_resume_finishes_it(tmp_path, stub_checks, monkeypatch):
    """Amendment A2 item 1: a worker crash before a checked result leaves the game unaccepted, stops submissions,
    terminates in-flight work, charges the active time and records an interrupted launch (never an invalid pass). A
    resume of the same bound output replays the crashed game."""
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    code, out, sim = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9},
                             errors={k1[1]: "RuntimeError: the engine panicked"})
    assert code == 1 and not (out / "invalid.json").exists() and sim.terminated
    rows = C.ledger_rows(out)
    assert [(r["deal"], r["status"]) for r in rows] == [(k1[1], "crash"), (k2[1], "terminated")]
    st = C.run_status(out)
    man = json.loads((out / "manifest.json").read_text())
    assert st["status"] == "interrupted" and man["closed"] == "interrupted" and "first_failure" not in man
    led = tmp_path / "h.jsonl"
    stop = [x for x in D.host_ledger_lines(led) if x["event"] == "stop"]
    assert len(stop) == 1 and stop[0]["active_seconds"] > 0 and stop[0]["closed"] == "interrupted"
    assert D.certification_failures(
        out, "linux", D.r31d.head()[0], D.model_pins(), D.list_pins(), led)       # interrupted: never certifies
    code, out, sim = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9}, out=out)
    assert code == 0 and C.run_status(out)["status"] == "complete"
    assert set(C.accepted_games(out, "off")) == set(C.accepted_games(out, "on")) == {k1, k2}


@pytest.mark.parametrize("case", ["pin", "isolation"])
def test_a_pin_failure_or_an_isolation_assertion_in_a_worker_invalidates_the_pass(tmp_path, stub_checks, monkeypatch,
                                                                                   case):
    """Amendment A2 item 1: a verified input-pin failure (the dispatcher re-checks the pins when a worker errs) or a
    capture isolation assertion invalidates the pass; in-flight work is terminated."""
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    err = "SystemExit: list moved" if case == "pin" else \
        f"AssertionError: {D.ISOLATION_ASSERT} (seed {k1[1]}, step 40)"
    code, out, _ = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9}, errors={k1[1]: err},
                           pins=(lambda: ["list sample: sha256 x is not the pinned y"]) if case == "pin" else None)
    assert code == 1 and C.run_status(out)["status"] == "invalid"
    first = json.loads((out / "invalid.json").read_text())
    assert first["game"] == list(k1) and (first["failures"][0].count("pin: ") if case == "pin" else
                                          D.ISOLATION_ASSERT in first["failures"][0])
    assert [r["status"] for r in C.ledger_rows(out)] == ["fail", "terminated"]


def test_a_resume_under_another_binding_leaves_the_disposition_intact(tmp_path, stub_checks, monkeypatch):
    """Amendment A2 item 1: an attempted resume with a different binding is rejected and leaves the existing pass's
    files and disposition as they were."""
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    code, out, _ = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9},
                           errors={k1[1]: "RuntimeError: boom"})
    before = {f.name: f.read_bytes() for f in out.iterdir() if f.is_file()}
    led_before = (tmp_path / "h.jsonl").read_bytes()
    with pytest.raises(SystemExit, match="different"):
        sim_run(tmp_path, monkeypatch, [1], {k1[1]: 5}, out=out)
    assert {f.name: f.read_bytes() for f in out.iterdir() if f.is_file()} == before
    assert (tmp_path / "h.jsonl").read_bytes() == led_before and C.run_status(out)["status"] == "interrupted"


# ------------------------------------------------------------------------------------------------ prefix
def test_prefix_weights_census_first():
    rows = rss.round32_list("sample")
    arrivals = {(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"}
    full = C.prefix_weights(lambda k: True)
    assert full["census_complete"] and full["k"] == 500 and full["combined_gate"]
    assert sum(full["weights"].values()) == 2969 and all(full["weights"][k] == 1.0 for k in arrivals)
    some = next(iter(arrivals))
    miss = C.prefix_weights(lambda k: k != some)
    assert not miss["census_complete"] and miss["weights"] is None and miss["census_missing"] == [some]
    assert not miss["combined_gate"]
    by_rank = sorted({int(r["deal"]): int(r["hash_rank"]) for r in rows if r["in_500"] == "1"}.items(),
                     key=lambda x: x[1])
    tenth = by_rank[10][0]
    cut = C.prefix_weights(lambda k: not (k[1] == tenth and k not in arrivals))
    nonarr10 = sum(1 for r in rows if r["in_500"] == "1" and int(r["deal"]) in {d for d, _ in by_rank[:10]}
                   and r["a8_boss_arrival"] != "1")
    assert cut["k"] == 10 and sum(cut["weights"].values()) == pytest.approx(len(arrivals) + nonarr10 * 100.0)
    assert cut["prefix_deals"] == [d for d, _ in by_rank[:10]]
    zero = C.prefix_weights(lambda k: k in arrivals)
    first = by_rank[0][0]
    if not all((int(r["copy"]), first) in arrivals for r in rows if int(r["deal"]) == first):
        assert zero["census_complete"] and zero["k"] == 0 and set(zero["weights"]) == arrivals
        assert not zero["combined_gate"]                # the census readout only (plan 3.1)


def test_the_prefix_file_round_trips_through_the_reader(tmp_path, stub_checks, monkeypatch):
    """The contract with the rules: `prefix OUT` writes OUT/prefix.json; `round32_check.read_prefix` recomputes it from
    the finalized snapshot and gives tuples. A capped run is readable; its accepted games failing a field are
    `blocked` with their weight. A file that differs from the recomputation, or a run changed since, refuses (code
    review r2 B4)."""
    out, led = tmp_path / "o", tmp_path / "h.jsonl"
    rows = rss.round32_list("sample")
    some = [(int(r["copy"]), int(r["deal"])) for r in rows[:3]]
    monkeypatch.setattr(C, "coverage_failures", lambda key, *a, **kw: {
        **{f: [] for f in C.COVERAGE_FIELDS}, "values": ["x"] if key == some[1] else []})
    for k in some[:2]:
        job = D.Job(*k, "census")
        f = staged_game(out, job)
        check_one(out, job, f)
        finish(out, job, f, [])
    with pytest.raises(SystemExit, match="not a finished"):
        D.main(["prefix", str(out)])                   # no prefix for a run still going
    finalize(out, "production", led, complete=False, closed="deadline")
    assert D.main(["prefix", str(out)]) == 0
    doc = C.read_prefix(out / "prefix.json")
    assert doc["run"]["status"] == "capped" and set(doc["fields"]) == set(C.COVERAGE_FIELDS)
    v = doc["fields"]["values"]
    assert not v["census_complete"] and v["weights"] is None and v["k"] is None and not v["combined_gate"]
    assert v["blocked"] == {some[1]: 1.0} and some[0] not in v["census_missing"] and some[1] in v["census_missing"]
    bad = json.loads((out / "prefix.json").read_text())
    bad["fields"]["values"]["combined_gate"] = True
    (tmp_path / "bad.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError, match="stale or altered"):
        C.read_prefix(tmp_path / "bad.json")
    job = D.Job(*some[2], "census")                     # the run resumed and accepted another game
    f = staged_game(out, job)
    check_one(out, job, f)
    finish(out, job, f, [])
    with pytest.raises(ValueError, match="stale or altered"):
        C.read_prefix(out / "prefix.json")
    (out / "invalid.json").write_text("{}")             # invalidated after the file was written
    with pytest.raises(ValueError, match="invalid"):
        C.read_prefix(out / "prefix.json")


# ------------------------------------------------------------------------------------------------ run
@needs_models
def test_resume_refuses_another_binding_or_a_failed_pass(tmp_path, monkeypatch):
    out = tmp_path / "out"
    out.mkdir()
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    h, _ = D.r31d.head()
    bind = D.binding("identity", ["off", "on"], "linux", h, [1], led.resolve(), None)
    (out / "launch.json").write_text(json.dumps({**bind, "head": "deadbeef"}))
    (out / "ledger.jsonl").write_text("")
    kw = dict(skip_host_checks=True, runner_factory=lambda: None)
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    (out / "launch.json").write_text(json.dumps(bind))
    with pytest.raises(SystemExit, match="campaign host ledger"):   # code review r2 B5: never a fresh ledger
        D.run("identity", out, "linux", 1, 22.0, None, None, None, tmp_path / "fresh.jsonl", [1], **kw)
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1, 4], **kw)
    (out / "ledger.jsonl").write_text(json.dumps({"status": "fail", "copy": 1, "deal": 980052}) + "\n")
    with pytest.raises(SystemExit, match="failed game"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)


@needs_models
def test_run_charges_the_host_ledger_and_skips_accepted_games_on_resume(tmp_path, stub_checks, monkeypatch):
    """A simulated identity smoke of one pair through the real gate (comparisons stubbed): the games are staged,
    checked, published and accepted; the host ledger gets start and stop lines; the report is a smoke, never a
    certification; a resume plays nothing more."""
    out, led = tmp_path / "out", tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    (key,) = [j.key for j in D.jobs_for("identity", [1])[0][1]]
    sim = Sim({key[1]: 5})
    files: dict = {}

    def factory():
        orig_poll = sim.poll

        def start(w, job):
            files[w] = staged_game(out.resolve(), job)
            Sim.start(sim, w, job)

        def poll():
            return [(w, D.Result(True, str(files[w]), r.t0, r.t1, r.seconds, t_commit=r.t_commit))
                    for w, r in orig_poll()]
        sim.start, sim.poll, sim.close = start, poll, lambda: None
        return sim
    kw = dict(skip_host_checks=True, runner_factory=factory, clock=sim.clock, sleep=sim.sleep, power=sim.power,
              dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0})
    rc_ = D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    man = json.loads((out / "manifest.json").read_text())
    assert rc_ == 0 and man["complete"] and man["n_records"] == 2 and man["walk"] == [1]
    assert man["identity"]["pass"] and not man["identity"]["certification"]
    assert man["identity"]["run_status"] == "complete" == C.run_status(out)["status"]
    start = D.host_ledger_lines(led)[0]
    assert start["pid"] == __import__("os").getpid() and start["boot_id"] == D.boot_id() and "unit" in start
    assert [x["event"] for x in D.host_ledger_lines(led)] == ["start", "stop"] and D.unaccounted(led, "linux:" +
                                                                                                 __import__("socket").gethostname()) == []
    assert set(C.accepted_games(out, "on")) == {key} and (out / "on" / "coverage").is_dir()
    n = len(sim.started)
    D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    assert len(sim.started) == n and [x["event"] for x in D.host_ledger_lines(led)] == ["start", "stop"] * 2


def test_launchers_carry_the_exit_marker():
    cmd = D.linux_unit_cmd("round32-identity", "/py", ["run", "identity", "--out", "/o"], Path("/o"))
    assert cmd[:4] == ["systemd-run", "--user", "--unit=round32-identity", "--same-dir"]
    assert "echo $rc > /o.exit" in cmd[-1] and "nice -n 10" in cmd[-1]
    cmd = D.linux_unit_cmd("round32-identity", "/py", ["run"], Path("/o"), 3600.2)     # code review r2 B5, r3 item 6
    assert "cap=3600;" in cmd[-1]                     # the guard freezes the workers at the cap, no grace
    for p in ("KillMode=control-group", f"LimitFSIZE={D.LOG_LIMIT}", f"RuntimeMaxSec={3601 + int(D.STOP_GRACE)}"):
        assert cmd[cmd.index(p) - 1] == "-p"
    assert "--setenv=ROUND32_UNIT=round32-identity.service" in cmd
    s = D.mac_script("/home/x", "/py", ["run", "production", "--out", "jobs/out"], "jobs/out")
    assert "caffeinate -i" in s and "echo $rc > jobs/out.exit" in s and "pmset -g batt" in s


def test_launch_refuses_a_preset_admission(monkeypatch):
    monkeypatch.setenv(rss.ROUND31_ADMISSION_ENV, "{}")
    assert D.preset_env_failures()
    monkeypatch.delenv(rss.ROUND31_ADMISSION_ENV)
    monkeypatch.delenv(rss.ROUND32_ADMISSION_ENV, raising=False)
    assert D.preset_env_failures() == []


def test_stored_paths_are_home_relative_so_a_copied_certification_is_found():
    p = Path.home() / "personal_projects" / "balatro_rl" / "jobs" / "x" / "identity"
    assert D.portable(p) == "~/personal_projects/balatro_rl/jobs/x/identity" and D.local(D.portable(p)) == p.resolve()
    assert D.portable("/opt/elsewhere") == "/opt/elsewhere"


# ------------------------------------------------------------------------------------------------ code review r3
# Acceptance tests written before the r3 fixes (round32/test_brief_r3.md): each fails at add9def31 for the defect the
# review names. The fix may not edit these assertions. Host-ledger rows here have the shape `run` writes (start: mode,
# head, pid, boot_id, unit; stop: mode, closed, active_seconds), never the reduced rows of `finalize` above.
_REAL_ARCHIVE = C.archive_failures                     # captured at import, before any fixture stubs it


def launch_rows(led: Path, out: Path, run_id: str, mode: str, *, head: str = "h0", host: str = HERE,
                closed: str | None = "complete", active: float = 100.0) -> None:
    """One launch's start row and, unless `closed` is None (a killed launch), its stop row, as `run` writes them."""
    D.append_ledger(led, {"event": "start", "run_id": run_id, "host": host, "mode": mode, "out": D.portable(out),
                          "t": 1000.0, "head": head, "pid": 999999999, "boot_id": D.boot_id(), "unit": None})
    if closed is not None:
        D.append_ledger(led, {"event": "stop", "run_id": run_id, "host": host, "mode": mode, "out": D.portable(out),
                              "start": 1000.0, "end": 1000.0 + active, "active_seconds": active, "closed": closed,
                              "games": 0})


def finalize_real(out: Path, mode: str, led: Path, *, run_id: str = "r1", head: str = "h0", host: str = HERE,
                  complete: bool = True, closed: str | None = None, walk=None, rows: bool = True) -> None:
    """The files a dispatcher exit leaves (launch binding, manifest) and the launch's host-ledger rows."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "ledger.jsonl").touch()
    closed = closed or ("complete" if complete else "deadline")
    bind = {"mode": mode, "head": head, "platform": "linux", "models": {str(k): v for k, v in MODELS3.items()},
            "list_sha256": D.list_pins(), "walk": walk, "host_ledger": str(led.resolve()), "arm": D.ARM}
    (out / "launch.json").write_text(json.dumps(bind))
    (out / "manifest.json").write_text(json.dumps({**bind, "run_id": run_id, "complete": complete, "closed": closed}))
    if rows:
        launch_rows(led, out, run_id, mode, head=head, host=host, closed=closed)


def accept(out: Path, job: D.Job, run_id: str = "r1", trace: bool = True) -> dict:
    """One game staged, gated and published with its acceptance row (comparisons as the caller stubs them)."""
    f = staged_game(out, job)
    if trace:                                         # an archive-shaped field set, so the real comparison can run
        line = json.loads(f.read_text())
        line.update(trace=[], events=[])
        f.write_text(json.dumps(line))
    assert check_one(out, job, f) == []
    return finish(out, job, f, [], run_id=run_id)


def ident_real(tmp_path: Path, led: Path, name: str = "ident", **kw) -> Path:
    out = tmp_path / name
    for cell in ("off", "on"):
        for key in D.identity_keys():
            accept(out, D.Job(*key, cell))
    finalize_real(out, "identity", led, **kw)
    return out


def _certify(out, led):
    return D.certification_failures(out, "linux", "h0", MODELS3, D.list_pins(), led)


CERT_DAMAGE = ["archive", "wrong_mode_stop", "error_stop", "stale_manifest", "foreign_cell_row"]


@pytest.mark.parametrize("damage", CERT_DAMAGE)
def test_certification_rejects_equal_non_archive_lines_and_stale_or_wrong_mode_stop(tmp_path, stub_checks,
                                                                                      monkeypatch, damage):
    """Code review r3 item 1 (B1, fix A point 14). Each case is the clean certification with one change:
    - archive: the 60 accepted lines are equal off and on but are not archive replays (empty traces). Certification
      re-runs the pinned archive comparison on every accepted identity line;
    - wrong_mode_stop / error_stop: the launch's host rows are for another mode, or its stop says `error` while the
      manifest claims complete;
    - stale_manifest: the complete manifest is from r1, and a later attempt r2 on the same output ended interrupted
      without writing a manifest: the manifest's run is not the latest final attempt;
    - foreign_cell_row: the acceptance ledger holds a row of a production cell, which no identity launch writes."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    out = ident_real(tmp_path, led)
    assert _certify(out, led) == []                                     # control: the clean run certifies
    if damage == "archive":
        monkeypatch.setattr(C, "archive_failures", _REAL_ARCHIVE)
    elif damage in ("wrong_mode_stop", "error_stop"):
        led.write_text("")
        launch_rows(led, out, "r1", "production" if damage == "wrong_mode_stop" else "identity",
                    closed="complete" if damage == "wrong_mode_stop" else "error")
    elif damage == "stale_manifest":
        launch_rows(led, out, "r2", "identity", closed="interrupted", active=5.0)
    else:
        rows = C.ledger_rows(out)
        stray = {**rows[0], "cell": "census"}
        (out / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows + [stray]))
    bad = _certify(out, led)
    assert bad, f"item 1: certification accepts the {damage} case"


@pytest.mark.parametrize("case", ["malformed_gzip", "missing_declared_part"])
def test_unreadable_capture_receipt_survives_publication_and_recheck(tmp_path, stub_checks, monkeypatch, case):
    """Code review r3 item 4 (B4, fix A point 15). A capture-on game whose part is malformed gzip, or whose declared
    part is missing from staging, is a coverage failure of every field, not a pass failure. Its coverage evidence is
    the same wherever the files sit (stable codes, relative part names), so `publish` accepts the checked line and
    receipt (binding the missing part's absence) and the snapshot's coverage recheck equals the receipt."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    out = tmp_path / "prod"
    r0 = rss.round32_list("sample")[0]
    job = D.Job(int(r0["copy"]), int(r0["deal"]), "census")
    f = staged_game(out, job)
    line = json.loads(f.read_text())
    meta = line["round32"]["parts"]["records"]
    part = f.parent / "capture" / meta["file"]
    if case == "malformed_gzip":
        part.write_bytes(b"not a gzip stream")
        meta.update(sha256=hashlib.sha256(part.read_bytes()).hexdigest(), bytes=part.stat().st_size)
    else:
        part.unlink()
    f.write_text(json.dumps(line))
    assert check_one(out, job, f) == []                                 # a coverage failure, never a pass failure
    staged_receipt = json.loads((f.parent / "coverage.json").read_text())
    assert all(staged_receipt["fields"][x] for x in C.COVERAGE_FIELDS)
    try:
        finish(out, job, f, [])
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"item 4: publish aborts on a game whose capture bytes are unreadable ({type(e).__name__})")
    finalize_real(out, "production", led, complete=False, closed="deadline")
    try:
        snap = C.accepted_snapshot(out, recheck_coverage=True)
    except ValueError as e:
        pytest.fail(f"item 4: the coverage recheck of the published game is not its receipt ({str(e)[:160]})")
    assert job.key in snap["games"]["production"]
    assert not any(snap["doc"]["cells"]["production"][f"{job.copy}:{job.deal}"]["coverage"].values())
    msgs = []
    for folder in ("stage", "published"):                              # Sol's probe: relocation-independent evidence
        d = tmp_path / folder
        d.mkdir()
        (d / "r").write_bytes(b"bad")
        doc = {"round32": {"capture": True, "parts": {"records": {"file": "r",
                                                                  "sha256": hashlib.sha256(b"bad").hexdigest()}}}}
        with pytest.raises(C.CaptureUnreadable) as e:
            C.load_capture(doc, d)
        msgs.append(str(e.value))
    assert msgs[0] == msgs[1], "item 4: the unreadable-part evidence names the folder it was read from"


def _eof_on_idle(sim, worker: int, at: float):
    orig = sim.poll
    sent = {"done": False}

    def poll():
        out = orig()
        if not sent["done"] and sim.t >= at:
            sent["done"] = True
            out.append((worker, D.Result(False, error=f"worker {worker} exited (EOF on its pipe)")))
        return out
    sim.poll = poll


@pytest.mark.parametrize("case", ["broken_send", "idle_worker_eof"])
def test_broken_worker_send_interrupts_and_kills_inflight(case):
    """Code review r3 item 5 (B5, A2 item 1). A worker pipe that breaks when a game is submitted, or a worker that exits
    (EOF) with no game in flight, is an interrupted launch: submissions stop, every in-flight game is terminated at
    once (not drained) and the launch closes `interrupted`, never Round 31's `worker_exit`."""
    if case == "broken_send":                                            # Sol's probe
        sim = Sim({1: 2, 2: 2})
        prior = sim.start

        def broken_send(w, job):
            if job.deal == 2:
                raise BrokenPipeError("simulated worker exit at send")
            prior(w, job)
        sim.start = broken_send
        summ = sim_disp(sim, [D.Job(1, i, "block") for i in (1, 2)], workers=2, deadline=None).run()
        inflight = 1
    else:
        sim = Sim({1: 100})
        _eof_on_idle(sim, 1, at=5.0)
        summ = sim_disp(sim, [D.Job(1, 1, "block")], workers=2, deadline=None).run()
        inflight = 1
    assert summ["closed"] == "interrupted", f"item 5: a {case} closes the launch {summ['closed']!r}, not interrupted"
    assert sim.terminated == [inflight], f"item 5: the in-flight game is drained, not terminated, after a {case}"


def test_broken_worker_send_interrupts_and_kills_inflight_through_run(tmp_path, stub_checks, monkeypatch):
    """Code review r3 item 5 through `run`: the broken submission charges the launch's active time and leaves an
    interrupted, resumable output (manifest, run status and the host stop row agree)."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    if not MODELS:
        monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    sim = Sim({k1[1]: 5, k2[1]: 50})
    out, files, jobs = tmp_path / "out", {}, {}

    def factory():
        orig_poll = sim.poll

        def start(w, job):
            if job.deal == k2[1]:
                raise BrokenPipeError("simulated worker exit at send")
            files[w], jobs[w] = staged_game(out.resolve(), job), job
            Sim.start(sim, w, job)

        def poll():
            return [(w, D.Result(True, str(files[w]), r.t0, r.t1, r.seconds, t_commit=r.t_commit))
                    for w, r in orig_poll()]
        sim.start, sim.poll, sim.close = start, poll, lambda: None
        return sim
    sim.dur[k1[1]] = 100
    D.run("identity", out, "linux", 2, 22.0, None, None, None, led, [1, 13], skip_host_checks=True,
          runner_factory=factory, clock=sim.clock, sleep=sim.sleep, power=sim.power,
          dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0})
    man = json.loads((out / "manifest.json").read_text())
    stop = [x for x in D.host_ledger_lines(led) if x["event"] == "stop"]
    assert (man["closed"], C.run_status(out)["status"], stop[-1]["closed"]) == ("interrupted",) * 3, \
        f"item 5: a broken submission closes the launch {man['closed']!r}, not interrupted"
    assert sim.terminated and stop[-1]["active_seconds"] > 0


@pytest.mark.parametrize("case", ["killed_settled_resumed", "settled_latest_attempt"])
def test_settled_attempt_allows_same_binding_resume_and_final_snapshot(tmp_path, stub_checks, monkeypatch, case):
    """Code review r3 item 5 (B5, A2 item 1). `settle` is terminal host evidence for a killed launch:
    - killed_settled_resumed: launch r1 accepted games and was killed (a start row, no stop, no manifest); `settle`
      charged it; a same-binding resume r2 finished the walk. The final snapshot reads both launches and is complete;
    - settled_latest_attempt (Sol's probe): after a finalized capped launch, a later attempt was started and settled
      with no game; the snapshot is still readable, and the disposition follows that latest attempt (not complete)."""
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    ended = dict(now=lambda: 5000.0, alive=lambda pid: False, unit=lambda u: (False, None), procs=lambda o: [])
    if case == "settled_latest_attempt":
        out = tmp_path / "prod"
        for r in rss.round32_list("sample")[:2]:
            accept(out, D.Job(int(r["copy"]), int(r["deal"]), "census"))
        finalize_real(out, "production", led, complete=False, closed="deadline")
        assert C.accepted_snapshot(out)["doc"]["disposition"] == "capped"           # control
        launch_rows(led, out, "settled", "production", closed=None)
        D.settle(led, "settled", **ended)
        try:
            doc = C.accepted_snapshot(out)["doc"]
        except ValueError as e:
            pytest.fail(f"item 5: a settled latest attempt does not close the snapshot ({str(e)[:160]})")
        assert doc["disposition"] != "complete"
        return
    if not MODELS:
        monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    out = (tmp_path / "out").resolve()
    (k1, k2) = [j.key for j in D.jobs_for("identity", [1, 13])[0][1]]
    h = D.r31d.head()[0]
    out.mkdir(parents=True)
    (out / "launch.json").write_text(json.dumps(D.binding("identity", ["off", "on"], "linux", h, [1, 13],
                                                          led.resolve(), None), indent=1, sort_keys=True))
    for job in (D.Job(*k1, "off"), D.Job(*k2, "off"), D.Job(*k1, "on")):
        accept(out, job, trace=False)                                   # launch r1's accepted games
    launch_rows(led, out, "r1", "identity", head=h, closed=None)         # r1 killed: no stop, no manifest
    assert [x["run_id"] for x in D.unaccounted(led, HERE)] == ["r1"]
    D.settle(led, "r1", **ended)
    code, out2, _ = sim_run(tmp_path, monkeypatch, [1, 13], {k1[1]: 5, k2[1]: 9}, out=out)
    assert code == 0 and C.run_status(out)["status"] == "complete"      # the resume finished the walk
    try:
        doc = C.accepted_snapshot(out)["doc"]
    except ValueError as e:
        pytest.fail(f"item 5: the settled launch r1 keeps the resumed output from a final snapshot ({str(e)[:160]})")
    assert doc["disposition"] == "complete" and "r1" in doc["run_ids"]


def _receipt_setup(tmp_path, monkeypatch, stub):
    led = tmp_path / "h.jsonl"
    monkeypatch.setattr(D, "HOST_LEDGER", led)
    monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
    monkeypatch.setattr(D.r31d, "head", lambda: ("h0", False))
    monkeypatch.setattr(D.socket, "gethostname", lambda: "h")
    lin = tmp_path / "ident"
    for cell in ("off", "on"):
        for key in D.identity_keys():
            accept(lin, D.Job(*key, cell))
    finalize_real(lin, "identity", led, host="linux:h")
    D.append_ledger(led, {"event": "charge", "host": "linux:h", "source_sha256": "c" * 64, "t": 1.0,
                          "active_seconds": 600.0, "runs": 1, "outs": []})
    rp = tmp_path / "reprice.md"
    rp.write_text("paired identity timings; forecast 18.3 h")
    sha = D.make_receipt(tmp_path / "receipt.json", "linux", 22.0, 18.3, [lin], led, rp)
    return led, (tmp_path / "receipt.json").read_bytes(), sha


@pytest.mark.parametrize("case", ["foreign_host", "charge_amount", "sibling_ledger"])
def test_receipt_cannot_omit_charges_by_substituting_host_or_sibling_ledger(tmp_path, stub_checks, monkeypatch, case):
    """Code review r3 item 8 (B1, B5). The production receipt is bound to the real launch host and the canonical
    campaign ledger:
    - foreign_host: a receipt naming another host with an empty charge list, while the real host has a charge before
      the receipt was made, is refused;
    - charge_amount: the receipt checks each charge row with its amount; a charge whose amount changed after the
      receipt was made is refused;
    - sibling_ledger: a certification read from an arbitrary file beside the campaign ledger is refused (only the
      canonical ledger or one explicitly bound copy of it)."""
    led, raw, sha = _receipt_setup(tmp_path, monkeypatch, stub_checks)
    args = ("linux", 22.0, 18.3, "h0", led, MODELS3)
    assert D.receipt_failures(raw, sha, *args) == []                    # control: the honest receipt holds
    assert D.ledger_failures(led, "linux", "linux") == []
    if case == "foreign_host":
        doc = json.loads(raw)
        doc.update(host="linux:wrong-host", charged=[])
        raw = json.dumps(doc).encode()
        bad = D.receipt_failures(raw, hashlib.sha256(raw).hexdigest(), *args)
    elif case == "charge_amount":
        lines = D.host_ledger_lines(led)
        for x in lines:
            if x.get("event") == "charge":
                x["active_seconds"] = 1.0
        led.write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in lines))
        bad = D.receipt_failures(raw, sha, *args)
    else:
        bad = D.ledger_failures(tmp_path / "same-dir.jsonl", "mac", "linux")
    assert bad, f"item 8: the receipt check accepts the {case} case"


@pytest.mark.parametrize("case", ["fixture_read", "gate"])
def test_changed_fixture_pin_after_gate_precheck_invalidates_pass(tmp_path, stub_checks, monkeypatch, case):
    """Code review r3 item 4 (fix A point 15). The pinned fixture list is checked before the gate, but the fixture
    read returned rows memoized earlier, so a list file that changed after the pre-check still passed. The bytes used
    at the fixture boundary are hashed (or the pin revalidated before acceptance):
    - fixture_read (Sol's probe): after the memo is primed, a changed rr78_replay20 file refuses `anchors_for`;
    - gate: the list changes after the gate's pre-check and before the coverage checks read the fixture list; the game
      is not accepted (a pin failure invalidates the pass)."""
    import round32_capture as RC
    RC.anchors_for(1, 980607)                                            # prime the memo with the pinned rows
    fake = tmp_path / "replay.tsv"
    fake.write_text("changed after the pre-gate pin check\n")
    real_path = rss.round32_list_path
    changed = {"on": case == "fixture_read"}
    monkeypatch.setattr(rss, "round32_list_path",
                        lambda n: fake if changed["on"] and n == "rr78_replay20" else real_path(n))
    if case == "fixture_read":
        try:
            RC.anchors_for(1, 980607)
        except SystemExit:
            return
        pytest.fail("item 4: the fixture read returns memoized rows of a list whose bytes changed")
    real_pins = D.list_pin_failures

    def precheck():
        bad = real_pins()
        changed["on"] = True                                             # the file changes right after the pre-check
        return bad
    monkeypatch.setattr(D, "list_pin_failures", precheck)
    monkeypatch.setattr(C, "coverage_failures", lambda key, g, cap, anchors=None: (
        RC.anchors_for(*key), {f: [] for f in C.COVERAGE_FIELDS})[1])
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")
    f = staged_game(out, job)
    fails = check_one(out, job, f)
    assert fails, "item 4: a list changed between the gate's pin pre-check and the fixture read still passes the gate"


# ------------------------------------------------------------------------------------------------ r3: bounds (item 6)
# The launcher tests run the real launcher (a transient systemd user unit on Linux; the generated Mac script, on Linux
# with `caffeinate` and `pmset` shims or on the Mac itself) around a stand-in dispatcher: a script given as `--python`
# that starts one worker child and then stalls or dies. No game is played. Enforcement is therefore tested at the
# launcher, outside the dispatcher process: a dispatcher that does not respond cannot be relied on to stop its workers.
CAP_HOURS = 0.002                                     # a 7.2 s active-time cap
SLACK = 8.0                                           # seconds allowed past the cap for the enforcement to act

STANDIN = """#!/bin/bash
# Stands in for the dispatcher the launcher starts: one worker child, then {how}.
out=""; while [ $# -gt 0 ]; do [ "$1" = "--out" ] && out="$2"; shift; done
sleep 600 &
echo $! > "$out.worker_pid"
{tail}
"""
STALL = "sleep 600"
DIE = "kill -9 $$"
WRITE = "head -c {n} /dev/zero; mkdir -p \"$out\"; head -c {n} /dev/zero > \"$out/big.bin\"; sleep 600"


def standin(tmp_path: Path, how: str, tail: str) -> Path:
    f = tmp_path / f"standin_{how}"
    f.write_text(STANDIN.format(how=how, tail=tail))
    f.chmod(0o755)
    return f


def _pid(out: Path, wait: float = 10.0) -> int:
    import time as _t
    f = Path(f"{out}.worker_pid")
    t0 = _t.monotonic()
    while not (f.exists() and f.read_text().strip()) and _t.monotonic() - t0 < wait:
        _t.sleep(0.1)
    if not f.exists():
        pytest.fail("the launcher never started the stand-in dispatcher")
    return int(f.read_text().strip())


def _running(pid: int) -> bool:
    """The worker still runs: it exists and is not stopped (frozen) or a zombie."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:
        st = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0]
    except OSError:
        import subprocess
        st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()[:1]
    return st not in ("T", "t", "Z", "X", "")


def _kill(pid: int | None, group: bool = False) -> None:
    """Kill a test process (with `group`, its whole session's process group: the launcher and its stand-in)."""
    import signal
    if pid:
        try:
            (os.killpg if group else os.kill)(pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):   # macOS: EPERM for a group that has already exited
            pass


import os  # noqa: E402


@pytest.mark.skipif(sys.platform != "linux", reason="the Linux launcher is a systemd user unit")
def test_stalled_dispatcher_cannot_keep_workers_past_hard_cap(tmp_path):
    """Code review r3 item 6 (B5). The Linux launcher stops (or freezes) every worker of the run at the frozen
    active-time cap, independently of the dispatcher: with a dispatcher that stalls after starting its worker, the
    worker no longer runs a few seconds after a 7.2 s cap (at add9def31 the unit kills only at the cap plus
    STOP_GRACE, 900 s later). Cleanup time after the workers stop is the launcher's to allow."""
    import subprocess
    import time as _t
    import uuid as _u
    out, led = tmp_path / "out", tmp_path / "h.jsonl"
    unit = f"r32test-{_u.uuid4().hex[:10]}"
    py = standin(tmp_path, "a stall", STALL)
    pid = None
    t0 = _t.monotonic()
    try:
        assert D.main(["launch-linux", "identity", "--out", str(out), "--platform", "linux", "--workers", "1",
                       "--hard-hours", str(CAP_HOURS), "--host-ledger", str(led), "--unit", unit,
                       "--python", str(py)]) == 0
        pid = _pid(out)
        while _running(pid) and _t.monotonic() - t0 < CAP_HOURS * 3600 + SLACK:
            _t.sleep(0.5)
        alive = _running(pid)
        assert not alive, "item 6: a stalled dispatcher keeps its worker running past the frozen active-time cap"
    finally:
        subprocess.run(["systemctl", "--user", "stop", f"{unit}.service"], capture_output=True)
        _kill(pid)


def _mac_run(tmp_path: Path, how: str, tail: str, sim: bool, extra: list[str] | None = None):
    """Write the Mac launcher with `mac-script` and start it as the Mac would (detached bash). On Linux, `caffeinate`
    runs its command and `pmset` reports AC power (shims on PATH). Returns (process, OUT)."""
    import subprocess
    out = tmp_path / "out"
    script = tmp_path / "launch.sh"
    py = standin(tmp_path, how, tail)
    assert D.main(["mac-script", "identity", "--out", str(out), "--platform", "mac", "--workers", "1",
                   "--hard-hours", str(CAP_HOURS), "--host-ledger", str(tmp_path / "h.jsonl"), "--home", str(ROOT),
                   "--python", str(py), "--script", str(script), *(extra or [])]) == 0
    env = dict(os.environ)
    if sim:
        shims = tmp_path / "shims"
        shims.mkdir()
        (shims / "caffeinate").write_text("#!/bin/bash\nwhile [ \"${1#-}\" != \"$1\" ]; do shift; done\nexec \"$@\"\n")
        (shims / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        for f in shims.iterdir():
            f.chmod(0o755)
        env["PATH"] = f"{shims}:{env['PATH']}"
    p = subprocess.Popen(["bash", str(script)], env=env, start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return p, out


MAC_ROUTES = [pytest.param(True, id="linux_sim"), pytest.param(False, id="mac", marks=pytest.mark.mac_only)]


@pytest.mark.parametrize("sim", MAC_ROUTES)
def test_mac_dead_dispatcher_cannot_leave_surviving_worker(tmp_path, sim):
    """Code review r3, fix C point 5 (Mac production route). The Mac launcher verifies that the run's worker group
    dies with its dispatcher: a dispatcher killed outright (SIGKILL, no cleanup of its own) leaves no worker running
    once the launcher has finished."""
    import time as _t
    pid = None
    p, out = _mac_run(tmp_path, "an abrupt death", DIE, sim)
    try:
        pid = _pid(out)
        p.wait(timeout=30)
        t0 = _t.monotonic()
        while _running(pid) and _t.monotonic() - t0 < 5:
            _t.sleep(0.2)
        alive = _running(pid)
        assert not alive, "fix C point 5: a dead Mac dispatcher leaves its worker running"
    finally:
        _kill(pid)
        _kill(p.pid, group=True)


@pytest.mark.parametrize("sim", MAC_ROUTES)
def test_mac_launcher_enforces_the_active_time_cap(tmp_path, sim):
    """Code review r3, fix C point 5. The Mac launcher enforces the frozen active-time cap itself: with a dispatcher
    that stalls after starting its worker, the worker no longer runs a few seconds after a 7.2 s cap (wall time is a
    conservative bound on active time)."""
    import time as _t
    pid = None
    p, out = _mac_run(tmp_path, "a stall", STALL, sim)
    t0 = _t.monotonic()
    try:
        pid = _pid(out)
        while _running(pid) and _t.monotonic() - t0 < CAP_HOURS * 3600 + SLACK:
            _t.sleep(0.5)
        alive = _running(pid)
        assert not alive, "fix C point 5: the Mac launcher lets a stalled run's worker run past the active-time cap"
    finally:
        _kill(pid)
        _kill(p.pid, group=True)


@pytest.mark.parametrize("sim", MAC_ROUTES)
def test_mac_launcher_bounds_its_output_writes(tmp_path, sim, monkeypatch):
    """Code review r3, fix C point 5 and item 6: the Mac launcher bounds the run's writes as the Linux unit's
    LimitFSIZE does: the launcher log and each file the dispatcher writes stop at LOG_LIMIT (here lowered to 100 kB),
    so the cut-off's reserve holds on the Mac too."""
    import time as _t
    monkeypatch.setattr(D, "LOG_LIMIT", 100_000)
    pid = None
    p, out = _mac_run(tmp_path, "writes past the limit", WRITE.format(n=300_000), sim)
    try:
        pid = _pid(out)
        t0 = _t.monotonic()
        big = out / "big.bin"
        while _t.monotonic() - t0 < 5 and not (big.exists() and big.stat().st_size >= 300_000):
            _t.sleep(0.2)
        log = Path(f"{out}.log")
        sizes_ok = (not log.exists() or log.stat().st_size <= 100_000) and \
            (not big.exists() or big.stat().st_size <= 100_000)
        assert sizes_ok, "fix C point 5: the Mac launcher lets one output file grow past LOG_LIMIT"
    finally:
        _kill(pid)
        _kill(p.pid, group=True)


def test_aggregate_output_growth_cannot_cross_cap_between_checks(tmp_path, stub_checks, monkeypatch):
    """Code review r3 item 6 (B5). The 1 GB cap is cumulative over every output of the host. With a lowered test cap,
    two workers each writing their full allowance (FILES_PER_GAME files of FILE_LIMIT bytes) per game, the dispatcher's
    own coverage receipts (near LOG_LIMIT each), its ledger, power log and manifest, an earlier attempt's output, and
    the launcher log growing to LOG_LIMIT after the last sample, the total never passes the cap, whatever the cap's
    value across a sweep (at add9def31 the cut-off reserves only the workers and one launcher file)."""
    FL, FPG, LL, W = 1000, 8, 4000, 2
    over = []
    for cap in range(50_000, 150_001, 2_500):
        base = tmp_path / f"cap{cap}"
        led = base / "h.jsonl"
        monkeypatch.setattr(D, "HOST_LEDGER", led)
        if not MODELS:
            monkeypatch.setattr(D, "model_pins", lambda: MODELS3)
        for k, v in dict(FILE_LIMIT=FL, FILES_PER_GAME=FPG, DISK_MARGIN=FL * FPG, LOG_LIMIT=LL, DISK_CAP=cap,
                         DISK_EVERY=10**9).items():
            monkeypatch.setattr(D, k, v)
        monkeypatch.setattr(C, "coverage_failures", lambda key, g, c, anchors=None: {
            f: (["x" * 3400] if f == "masks" else []) for f in C.COVERAGE_FIELDS})
        out = (base / "out").resolve()
        prior = (base / "earlier").resolve()                            # an earlier attempt's output, with a retry
        (prior / "staged" / "a1").mkdir(parents=True)
        (prior / "staged" / "a1" / "line.jsonl").write_bytes(b"r" * FL)
        D.append_ledger(led, {"event": "start", "run_id": "r0", "host": HERE, "mode": "identity",
                              "out": D.portable(prior), "t": 0.0})
        D.append_ledger(led, {"event": "stop", "run_id": "r0", "host": HERE, "mode": "identity",
                              "out": D.portable(prior), "active_seconds": 1.0, "closed": "interrupted"})
        sim = Sim({j.deal: 5 for j in D.jobs_for("identity")[0][1]})
        files = {}

        def factory(sim=sim, out=out, files=files):
            orig_poll = sim.poll

            def start(w, job):
                f = staged_game(out, job)
                for i in range(FPG - 1):
                    (f.parent / f"pad{i}").write_bytes(b"p" * FL)
                files[w] = f
                Sim.start(sim, w, job)

            def poll():
                return [(w, D.Result(True, str(files[w]), r.t0, r.t1, r.seconds, t_commit=r.t_commit))
                        for w, r in orig_poll()]
            sim.start, sim.poll, sim.close = start, poll, lambda: None
            return sim
        D.run("identity", out, "linux", W, 22.0, None, None, None, led, None, skip_host_checks=True,
              runner_factory=factory, clock=sim.clock, sleep=sim.sleep, power=sim.power,
              dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0})
        Path(f"{out}.log").write_bytes(b"l" * LL)                       # the launcher log, after the last sample
        total = sum(D.dir_bytes(p) for p in D.host_outputs(led, HERE) | {out} if p.exists())
        if total > cap:
            over.append(cap)
    assert not over, f"item 6: the host's outputs pass a lowered cap at {len(over)} of 41 cap values"


def test_runner_signals_tolerate_eperm_from_an_exited_worker_group(monkeypatch):
    """Mac identity launch, 24 Nov 2026: a worker crashed at start (no model manifest), and `Runner.close` raised
    PermissionError from `os.killpg` (macOS returns EPERM for a process group whose leader has exited), so the run
    ended without its stop row. Signalling or closing must never raise for an exited worker group."""
    import signal as _signal
    import round31_dispatch as r31

    class _Pipe:
        def close(self):
            pass

    class P:
        pid = 424242
        stdin = _Pipe()

        def poll(self):
            return None

        def wait(self, timeout=None):
            import subprocess
            raise subprocess.TimeoutExpired("w", timeout)

    def eperm(pid, sig):
        raise PermissionError(1, "Operation not permitted")

    monkeypatch.setattr(r31.os, "killpg", eperm)
    runner = r31.ProcessRunner.__new__(r31.ProcessRunner)
    runner.procs = [P()]
    runner._signal(_signal.SIGCONT)
    runner.terminate()
    runner.close()
