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
    doc = D.settle(led, "r2")
    assert doc["active_seconds"] == 300.0 + D.HEARTBEAT_EVERY and D.unaccounted(led, "mac:m") == []
    assert D.prior_active(led, "mac:m") == 250.5 + 360.0
    with pytest.raises(SystemExit):
        D.settle(led, "r2")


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
def test_an_unaccounted_retry_refuses_the_launch(tmp_path):
    import socket
    led = tmp_path / "h.jsonl"
    led.write_text(json.dumps({"event": "start", "run_id": "r9", "host": f"linux:{socket.gethostname()}",
                               "out": "x", "t": 0.0}) + "\n")
    with pytest.raises(SystemExit, match="settle"):
        D.run("identity", tmp_path / "o", "linux", 1, 22.0, None, None, None, led, [1], skip_host_checks=True)


def test_hard_cap_above_the_plan_refuses(tmp_path):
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


def finish(out: Path, job: D.Job, f: Path, fails: list[str], status: str | None = None) -> dict:
    """What the dispatcher does with one checked game: its record, published when it passed, then its ledger row."""
    data = f.read_bytes()
    r = {"copy": job.copy, "deal": job.deal, "cell": job.cell, "status": status or ("fail" if fails else "pass"),
         "failures": fails, "file": str(f), "sha256": hashlib.sha256(data).hexdigest()}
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
        D.prefix_report(out)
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


@pytest.mark.parametrize("exc", [RuntimeError("boom"), SystemExit("list pin refused")])
def test_an_error_in_the_coverage_checks_is_a_field_failure_not_a_pass_failure(tmp_path, stub_checks, monkeypatch, exc):
    out = tmp_path / "o"
    job = D.Job(1, 980607, "census")

    def raises(*a, **k):
        raise exc
    monkeypatch.setattr(C, "coverage_failures", raises)
    f = staged_game(out, job)
    assert check_one(out, job, f) == []
    cov = json.loads((f.parent / "coverage.json").read_text())["fields"]
    assert all(cov[x] for x in C.COVERAGE_FIELDS)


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


def test_an_empty_or_partial_identity_report_never_certifies(tmp_path, stub_checks):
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
    smoke = D.identity_report(out, False, [1], "complete")
    assert smoke["pass"] is True and smoke["certification"] is False and smoke["pairs"] == 1
    assert smoke["coverage"]["masks"] == {"pass": 1, "fail": []}
    assert D.identity_report(out, True, None, "complete")["pass"] is False     # 1 of the 30 frozen pairs


# ------------------------------------------------------------------------------------------------ the receipt
def fake_certification(tmp_path, platform, head, models, ledger, passing=True) -> Path:
    out = tmp_path / f"ident_{platform}"
    out.mkdir()
    keys = [list(k) for k in D.identity_keys()]
    man = {"mode": "identity", "platform": platform, "head": head, "models": {str(k): v for k, v in models.items()},
           "list_sha256": D.list_pins(), "walk": None, "complete": True, "closed": "complete",
           "identity": {"certification": True, "pass": passing, "pairs": 30, "keys": keys}}
    (out / "manifest.json").write_text(json.dumps(man))
    (out / "ledger.jsonl").write_text("")
    for ev in ("start", "stop"):
        D.append_ledger(ledger, {"event": ev, "run_id": f"id-{platform}", "host": f"{platform}:h",
                                 "out": str(out.resolve()), "active_seconds": 100.0})
    return out


def receipt(tmp_path, ledger, idents, **kw) -> tuple[bytes, str]:
    models = {1: "a", 2: "b", 3: "c"}
    rp = tmp_path / "reprice.md"
    if not rp.exists():
        rp.write_text("paired identity timings; forecast 18.3 h")
    doc = {"schema": D.RECEIPT_SCHEMA, "platform": "linux", "hard_hours": 22.0, "forecast_hours": 18.3,
           "head": "h0", "models": {str(k): v for k, v in models.items()}, "list_sha256": D.list_pins(),
           "host_ledger": str(ledger.resolve()), "charged": [], "identity": [
               {"platform": p, "out": str(o.resolve()), "host_ledger": str(ledger.resolve()),
                "manifest_sha256": hashlib.sha256((o / "manifest.json").read_bytes()).hexdigest()}
               for p, o in idents.items()],
           "reprice": {"file": str(rp), "sha256": hashlib.sha256(rp.read_bytes()).hexdigest()}, **kw}
    raw = json.dumps(doc).encode()
    return raw, hashlib.sha256(raw).hexdigest()


def test_the_receipt_binds_a_reopened_certification(tmp_path):
    led = tmp_path / "h.jsonl"
    models = {1: "a", 2: "b", 3: "c"}
    lin = fake_certification(tmp_path, "linux", "h0", models, led)
    raw, sha = receipt(tmp_path, led, {"linux": lin})
    args = ("linux", 22.0, 18.3, "h0", led, models)
    assert D.receipt_failures(raw, sha, *args) == []
    assert D.receipt_failures(raw, "0" * 64, *args)                              # other bytes
    assert D.receipt_failures(raw, sha, "linux", 22.0, 18.3, "h1", led, models)  # another head
    assert D.receipt_failures(raw, sha, "linux", 22.0, 18.3, "h0", tmp_path / "other.jsonl", models)
    assert D.receipt_failures(raw, sha, "mac", 6.0, 4.5, "h0", led, models)      # Mac production: no Mac identity
    r23, s23 = receipt(tmp_path, led, {"linux": lin}, forecast_hours=23.0)
    assert D.receipt_failures(r23, s23, "linux", 22.0, 23.0, "h0", led, models)   # the review's 23 h receipt
    rc_, sc_ = receipt(tmp_path, led, {"linux": lin}, charged=["f" * 64])
    assert D.receipt_failures(rc_, sc_, *args)                                   # a charge not in the ledger
    rn, sn = receipt(tmp_path, led, {"linux": lin}, reprice=None)
    assert D.receipt_failures(rn, sn, *args)                                     # no reprice bound
    (tmp_path / "reprice.md").write_text("changed")
    assert D.receipt_failures(raw, sha, *args)                                   # the reprice changed under it
    (tmp_path / "reprice.md").write_text("paired identity timings; forecast 18.3 h")
    (lin / "manifest.json").write_text((lin / "manifest.json").read_text().replace('"pass": true', '"pass": false'))
    assert D.receipt_failures(raw, sha, *args)                                   # the manifest changed under it
    assert D.receipt_failures(None, None, "linux", 22.0, None)


def test_a_certification_is_refused_when_it_is_not_the_frozen_run(tmp_path):
    led = tmp_path / "h.jsonl"
    models = {1: "a", 2: "b", 3: "c"}
    out = fake_certification(tmp_path, "linux", "h0", models, led, passing=False)
    assert D.certification_failures(out, "linux", "h0", models, D.list_pins(), led)
    man = json.loads((out / "manifest.json").read_text())
    man["identity"]["pass"] = True
    man["walk"] = [1, 4, 13]
    (out / "manifest.json").write_text(json.dumps(man))
    assert any("walk" in x for x in D.certification_failures(out, "linux", "h0", models, D.list_pins(), led))
    man["walk"] = None
    (out / "manifest.json").write_text(json.dumps(man))
    assert D.certification_failures(out, "linux", "h0", models, D.list_pins(), led) == []
    assert D.certification_failures(out, "linux", "h0", models, D.list_pins(), tmp_path / "fresh.jsonl")
    (out / "invalid.json").write_text("{}")
    assert D.certification_failures(out, "linux", "h0", models, D.list_pins(), led)


# ------------------------------------------------------------------------------------------------ prefix
def test_prefix_weights_census_first():
    rows = rss.round32_list("sample")
    arrivals = {(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"}
    full = D.prefix_weights(lambda k: True)
    assert full["census_complete"] and full["k"] == 500 and full["combined_gate"]
    assert sum(full["weights"].values()) == 2969 and all(full["weights"][k] == 1.0 for k in arrivals)
    some = next(iter(arrivals))
    miss = D.prefix_weights(lambda k: k != some)
    assert not miss["census_complete"] and miss["weights"] is None and miss["census_missing"] == [some]
    assert not miss["combined_gate"]
    by_rank = sorted({int(r["deal"]): int(r["hash_rank"]) for r in rows if r["in_500"] == "1"}.items(),
                     key=lambda x: x[1])
    tenth = by_rank[10][0]
    cut = D.prefix_weights(lambda k: not (k[1] == tenth and k not in arrivals))
    nonarr10 = sum(1 for r in rows if r["in_500"] == "1" and int(r["deal"]) in {d for d, _ in by_rank[:10]}
                   and r["a8_boss_arrival"] != "1")
    assert cut["k"] == 10 and sum(cut["weights"].values()) == pytest.approx(len(arrivals) + nonarr10 * 100.0)
    assert cut["prefix_deals"] == [d for d, _ in by_rank[:10]]
    zero = D.prefix_weights(lambda k: k in arrivals)
    first = by_rank[0][0]
    if not all((int(r["copy"]), first) in arrivals for r in rows if int(r["deal"]) == first):
        assert zero["census_complete"] and zero["k"] == 0 and set(zero["weights"]) == arrivals
        assert not zero["combined_gate"]                # the census readout only (plan 3.1)


def test_the_prefix_file_round_trips_through_the_reader(tmp_path, stub_checks, monkeypatch):
    """The contract with fix B: `prefix OUT` writes OUT/prefix.json; `round32_check.read_prefix` validates it and
    gives tuples. A capped run is readable; its accepted games failing a field are `blocked` with their weight."""
    out = tmp_path / "o"
    rows = rss.round32_list("sample")
    some = [(int(r["copy"]), int(r["deal"])) for r in rows[:3]]
    monkeypatch.setattr(C, "coverage_failures", lambda key, *a, **kw: {
        **{f: [] for f in C.COVERAGE_FIELDS}, "values": ["x"] if key == some[1] else []})
    for k in some:
        job = D.Job(*k, "census")
        f = staged_game(out, job)
        check_one(out, job, f)
        finish(out, job, f, [])
    (out / "manifest.json").write_text(json.dumps({"closed": "deadline", "complete": False}))
    assert D.main(["prefix", str(out)]) == 0
    doc = C.read_prefix(out / "prefix.json")
    assert doc["run"]["status"] == "capped" and set(doc["fields"]) == set(C.COVERAGE_FIELDS)
    v = doc["fields"]["values"]
    assert not v["census_complete"] and v["weights"] is None and v["k"] is None and not v["combined_gate"]
    assert v["blocked"] == {some[1]: 1.0} and some[0] not in v["census_missing"] and some[1] in v["census_missing"]
    bad = json.loads((out / "prefix.json").read_text())
    bad["fields"]["values"]["combined_gate"] = True
    (tmp_path / "bad.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        C.read_prefix(tmp_path / "bad.json")


# ------------------------------------------------------------------------------------------------ run
@needs_models
def test_resume_refuses_another_binding_or_a_failed_pass(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    led = tmp_path / "h.jsonl"
    h, _ = D.r31d.head()
    bind = D.binding("identity", ["off", "on"], "linux", h, [1], led.resolve(), None)
    (out / "launch.json").write_text(json.dumps({**bind, "head": "deadbeef"}))
    (out / "ledger.jsonl").write_text("")
    kw = dict(skip_host_checks=True, runner_factory=lambda: None)
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    (out / "launch.json").write_text(json.dumps(bind))
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, tmp_path / "fresh.jsonl", [1], **kw)
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1, 4], **kw)
    (out / "ledger.jsonl").write_text(json.dumps({"status": "fail", "copy": 1, "deal": 980052}) + "\n")
    with pytest.raises(SystemExit, match="failed game"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)


@needs_models
def test_run_charges_the_host_ledger_and_skips_accepted_games_on_resume(tmp_path, stub_checks):
    """A simulated identity smoke of one pair through the real gate (comparisons stubbed): the games are staged,
    checked, published and accepted; the host ledger gets start and stop lines; the report is a smoke, never a
    certification; a resume plays nothing more."""
    out, led = tmp_path / "out", tmp_path / "h.jsonl"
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
    assert [x["event"] for x in D.host_ledger_lines(led)] == ["start", "stop"] and D.unaccounted(led, "linux:" +
                                                                                                 __import__("socket").gethostname()) == []
    assert set(C.accepted_games(out, "on")) == {key} and (out / "on" / "coverage").is_dir()
    n = len(sim.started)
    D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    assert len(sim.started) == n and [x["event"] for x in D.host_ledger_lines(led)] == ["start", "stop"] * 2


def test_launchers_carry_the_exit_marker():
    cmd = D.linux_unit_cmd("round32-identity", "/py", ["run", "identity", "--out", "/o"], Path("/o"))
    assert cmd[:4] == ["systemd-run", "--user", "--unit=round32-identity", "--same-dir"]
    assert "echo $? > /o.exit" in cmd[-1] and "nice -n 10" in cmd[-1]
    s = D.mac_script("/home/x", "/py", ["run", "production", "--out", "jobs/out"], "jobs/out")
    assert "caffeinate -i" in s and "echo $? > jobs/out.exit" in s and "pmset -g batt" in s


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
