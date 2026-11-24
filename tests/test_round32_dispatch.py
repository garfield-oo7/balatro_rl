"""Round 32 dispatcher (scripts/round32_dispatch.py; round32_plan.md v4 sections 3.1, 5, 9 and 10). The scheduler runs on
Round 31's simulated clock and fake runner (`tests/test_round31_dispatch.Sim`); no game is played."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import round32_dispatch as D  # noqa: E402
import rust_scripted_shop as rss  # noqa: E402
from test_round31_dispatch import Sim  # noqa: E402

MODELS = all((ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / f"shop13c_s{k}" / "final.zip").exists()
             for k in (1, 2, 3))


def test_jobs_in_run_order_and_identity_pairs():
    (cell, jobs), = D.jobs_for("production")
    rows = rss.round32_list("sample")
    assert cell == "block" and [(j.copy, j.deal) for j in jobs] == [(int(r["copy"]), int(r["deal"])) for r in rows]
    assert all(j.capture and j.arm == "LHF2RR78AOa4" and j.sub == "" for j in jobs)
    ident = D.jobs_for("identity")
    assert [c for c, _ in ident] == ["off", "on"] and [len(js) for _, js in ident] == [30, 30]
    assert [j.key for j in ident[0][1]] == [j.key for j in ident[1][1]]
    assert not any(j.capture for j in ident[0][1]) and all(j.capture for j in ident[1][1])
    assert [[j.deal for j in js] for _, js in D.jobs_for("identity", [1, 13])] == [[980052, 980607]] * 2


def test_admission_binds_the_pinned_sample():
    adm = D.admission()
    assert adm == {"route": "S", "list": "sample", "sha256": rss.ROUND32_LIST_SHA256["sample"]}


def test_deadline_is_the_earlier_of_the_hard_cap_and_the_forecast_factor_less_prior_time():
    assert D.deadline_seconds(6.0, None, 0.0) == 6 * 3600
    assert D.deadline_seconds(6.0, 3.0, 0.0) == 4.5 * 3600
    assert D.deadline_seconds(6.0, 5.0, 3600.0) == 5 * 3600
    assert D.deadline_seconds(22.0, 18.3, 1000.0) == 22 * 3600 - 1000


def test_host_ledger_counts_every_run_of_the_host(tmp_path):
    led = tmp_path / "h.jsonl"
    led.write_text("\n".join(json.dumps(x) for x in (
        {"host": "mac:m", "active_seconds": 100.0, "out": "a"}, {"host": "linux:l", "active_seconds": 5.0, "out": "b"},
        {"host": "mac:m", "active_seconds": 50.5, "out": "c"})) + "\n")
    assert D.prior_active(led, "mac:m") == 150.5 and D.prior_active(tmp_path / "none", "mac:m") == 0


def test_cap_receipt(tmp_path):
    doc = json.dumps({"platform": "mac", "hard_hours": 6.0, "forecast_hours": 4.6}).encode()
    sha = hashlib.sha256(doc).hexdigest()
    assert D.receipt_failures(doc, sha, "mac", 6.0, 4.6) == []
    assert D.receipt_failures(None, None, "mac", 6.0, None)
    assert D.receipt_failures(doc, "0" * 64, "mac", 6.0, 4.6)
    assert D.receipt_failures(doc, sha, "mac", 6.0, 5.0)
    assert D.receipt_failures(doc, sha, "linux", 6.0, 4.6)
    big = json.dumps({"platform": "mac", "hard_hours": 7.0, "forecast_hours": 4.6}).encode()
    assert D.receipt_failures(big, hashlib.sha256(big).hexdigest(), "mac", 7.0, 4.6)


def sim_disp(sim, jobs, workers=1, **kw):
    return D.Dispatcher([("block", jobs)], workers, barriers=False, clock=sim.clock, runner=sim,
                        check=kw.pop("check", lambda j, r, b: []), power=sim.power, sleep=sim.sleep, power_every=1.0,
                        tick=1.0, read=lambda f: f.encode(), call=sim.call, **kw)


def test_disk_cap_closes_dispatch_and_terminates_in_flight_games(monkeypatch):
    monkeypatch.setattr(D, "DISK_EVERY", 0.0)
    sim = Sim({1: 10, 2: 10, 3: 10})
    used = {"b": 0}

    def disk():
        return used["b"]

    def check(j, r, b):
        used["b"] += 6 * 10**8                       # each record adds 0.6 GB
        return []
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2, 3)], deadline=None, check=check, disk=disk).run()
    assert out["closed"] == "disk_cap" and not out["complete"]
    assert [r["status"] for r in out["records"]] == ["pass", "pass"]


def test_an_archive_mismatch_stops_the_pass():
    sim = Sim({1: 10, 2: 10, 3: 10})
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2, 3)], deadline=None,
                   check=lambda j, r, b: ["mismatch"] if j.deal == 1 else []).run()
    assert out["closed"] == "failure" and [r["deal"] for r in out["records"]] == [1]


def test_deadline_terminates_in_flight_work():
    sim = Sim({1: 60, 2: 60})
    out = sim_disp(sim, [D.Job(1, d, "block") for d in (1, 2)], deadline=100).run()
    assert out["closed"] == "deadline" and sim.terminated == [2]


def test_prefix_weights_census_first(monkeypatch):
    rows = rss.round32_list("sample")
    arrivals = {(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"}
    full = D.prefix_weights(lambda k: True)
    assert full["census_complete"] and full["k"] == 500
    assert sum(full["weights"].values()) == 2969 and all(full["weights"][k] == 1.0 for k in arrivals)
    some = next(iter(arrivals))
    miss = D.prefix_weights(lambda k: k != some)
    assert not miss["census_complete"] and miss["weights"] is None and miss["census_missing"] == [some]
    by_rank = sorted({int(r["deal"]): int(r["hash_rank"]) for r in rows if r["in_500"] == "1"}.items(),
                     key=lambda x: x[1])
    tenth = by_rank[10][0]
    cut = D.prefix_weights(lambda k: not (k[1] == tenth and k not in arrivals))
    nonarr10 = sum(1 for r in rows if r["in_500"] == "1" and int(r["deal"]) in {d for d, _ in by_rank[:10]}
                   and r["a8_boss_arrival"] != "1")
    assert cut["k"] == 10 and sum(cut["weights"].values()) == pytest.approx(len(arrivals) + nonarr10 * 100.0)
    zero = D.prefix_weights(lambda k: k in arrivals)
    first = by_rank[0][0]
    if not all((int(r["copy"]), first) in arrivals for r in rows if int(r["deal"]) == first):
        assert zero["census_complete"] and zero["k"] == 0 and set(zero["weights"]) == arrivals


@pytest.mark.skipif(not MODELS, reason="needs the three shop13c finals in runs/")
def test_resume_refuses_another_binding_or_a_failed_pass(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    bind = D.binding("identity", ["off", "on"], "linux", "deadbeef")
    (out / "launch.json").write_text(json.dumps(bind))
    (out / "ledger.jsonl").write_text("")
    kw = dict(skip_host_checks=True, runner_factory=lambda: None)
    with pytest.raises(SystemExit, match="different"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, tmp_path / "h.jsonl", [1], **kw)
    h, _ = D.r31d.head()
    (out / "launch.json").write_text(json.dumps({**bind, "head": h}))
    (out / "ledger.jsonl").write_text(json.dumps({"status": "fail", "copy": 1, "deal": 980052}) + "\n")
    with pytest.raises(SystemExit, match="failed game"):
        D.run("identity", out, "linux", 1, 22.0, None, None, None, tmp_path / "h.jsonl", [1], **kw)


@pytest.mark.skipif(not MODELS, reason="needs the three shop13c finals in runs/")
def test_run_writes_the_ledgers_and_skips_accepted_games_on_resume(tmp_path):
    """A simulated identity run of one pair (no game): the ledger, host ledger and manifest are written; a resume
    plays nothing more."""
    out, led = tmp_path / "out", tmp_path / "h.jsonl"
    (deal_copy,) = [j.key for j in D.jobs_for("identity", [1])[0][1]]
    sim = Sim({deal_copy[1]: 5})
    files = {}

    class R(Sim):
        pass

    def factory():
        def start(w, job):
            f = out / job.sub / "ckpt" / f"{job.agent}_{D.ARM}_{job.deal}.jsonl"
            f.parent.mkdir(parents=True, exist_ok=True)
            line = {"row": {"seed": job.deal}, "seconds": 1.0, "round32": {"capture": job.capture, "parts": {}}}
            f.write_text(json.dumps(line))
            files[job.cell] = str(f)
            Sim.start(sim, w, job)
        sim.start = start
        sim.close = lambda: None
        orig = sim.poll

        def poll():
            return [(w, D.Result(True, files[sim_job_cell[w]], r.t0, r.t1, r.seconds, t_commit=r.t_commit))
                    for w, r in orig()]
        sim_job_cell = {}

        def start2(w, job):
            sim_job_cell[w] = job.cell
            start(w, job)
        sim.start, sim.poll = start2, poll
        return sim
    kw = dict(skip_host_checks=True, runner_factory=factory, check=lambda j, r, b: [], clock=sim.clock,
              sleep=sim.sleep, power=sim.power, dispatcher_kw={"call": sim.call, "tick": 1.0, "power_every": 1.0})
    rc = D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    man = json.loads((out / "manifest.json").read_text())
    assert man["complete"] and man["n_records"] == 2 and len(D.host_ledger_lines(led)) == 1
    assert rc == 1 and man["identity"]["pairs"] == 1                 # the stand-in lines are not a real on/off pair
    n = len(sim.started)
    D.run("identity", out, "linux", 1, 22.0, None, None, None, led, [1], **kw)
    assert len(sim.started) == n and len(D.host_ledger_lines(led)) == 2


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


def test_hard_cap_above_the_plan_refuses(tmp_path):
    with pytest.raises(SystemExit, match="passes the plan"):
        D.run("identity", tmp_path / "o", "mac", 1, 7.0, None, None, None, tmp_path / "h", [1], skip_host_checks=True)
