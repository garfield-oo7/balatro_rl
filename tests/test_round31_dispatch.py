"""Round 31 dispatcher (scripts/round31_dispatch.py; round31_plan.md v3 section 4, F8; amendment A1 items 2 and 4).

The scheduler runs on a simulated clock with a fake runner: games take a set number of active seconds, a pause stops
them, `terminate` kills what is in flight. The process runner's signals run on real stand-in worker processes (no
game)."""
from __future__ import annotations

import dataclasses
import hashlib
import json
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round31_dispatch as D  # noqa: E402


class Sim:
    """Clock, runner and power probe on one simulated timeline. `dur[deal]`: active seconds a game takes;
    `off`: [(t0, t1)] power-off intervals (the Mac on battery). `call(fn)` is the dispatcher's helper call: the
    simulated seconds fn sleeps are the call's own wall time, spent only while the dispatcher waits on it."""

    def __init__(self, dur: dict[int, float], off=()):
        self.t, self.dur, self.off = 0.0, dur, list(off)
        self.running: dict[int, list] = {}        # worker -> [job, start, done active seconds]
        self.paused = False
        self.started, self.terminated, self.pause_calls, self.probes = [], [], [], []
        self.in_call, self.pending = False, 0.0

    def clock(self) -> float:
        return self.t

    def call(self, fn):
        self.in_call, self.pending = True, 0.0
        try:
            v, e = fn(), None
        except Exception as x:  # noqa: BLE001
            v, e = None, x
        finally:
            self.in_call = False
        return SimCall(self, self.pending, v, e)

    def sleep(self, s: float) -> None:
        if self.in_call:
            self.pending += s
            return
        for w, r in self.running.items():
            if not self.paused:
                r[2] += s
        self.t += s

    def power(self) -> tuple[bool, str]:
        ok = not any(a <= self.t < b for a, b in self.off)
        self.probes.append((self.t, ok))
        return ok, "AC Power" if ok else "Battery Power"

    def start(self, w, job):
        self.started.append((self.t, w, job.deal, job.cell))
        self.running[w] = [job, self.t, 0.0]

    def poll(self):
        out = []
        for w, (job, t0, done) in list(self.running.items()):
            if done >= self.dur[job.deal]:
                del self.running[w]
                out.append((w, D.Result(True, f"f{job.deal}", t0, self.t, done, t_commit=self.t)))
        return out

    def pause(self):
        self.paused = True
        self.pause_calls.append(("pause", self.t))

    def resume(self):
        self.paused = False
        self.pause_calls.append(("resume", self.t))

    def terminate(self):
        self.terminated += [job.deal for job, _, _ in self.running.values()]
        self.running.clear()


class SimCall:
    def __init__(self, sim, cost, v, e):
        self.sim, self.left, self.v, self.e = sim, cost, v, e

    def wait(self, s: float) -> bool:
        step = min(s, self.left)
        self.sim.sleep(step)
        self.left -= step
        if self.left <= 0 and getattr(self, "t_done", None) is None:
            self.t_done = self.sim.t
        return self.left <= 0

    def result(self):
        if self.e is not None:
            raise self.e
        return self.v


def jobs(cell: str, deals) -> list[D.Job]:
    return [D.Job(1, d, cell, D.ACT) for d in deals]


def disp(sim, cells, workers, barriers=True, deadline=None, fail=(), log=None, check=None, **kw):
    return D.Dispatcher(cells, workers, barriers=barriers, deadline=deadline, clock=sim.clock, runner=sim,
                        check=check or (lambda j, r, b: [f"bad {j.deal}"] if j.deal in fail else []), power=sim.power,
                        sleep=sim.sleep, log=(log.append if log is not None else lambda e: None), power_every=1.0,
                        tick=1.0, read=lambda f: f.encode(), **{"call": sim.call, **kw})


def test_failure_at_a_game_boundary_closes_dispatch_for_every_worker():
    """A record that fails its check stops every later start; the other in-flight game finishes and is checked."""
    sim = Sim({1: 10, 2: 20, 3: 10, 4: 10, 5: 10})
    out = disp(sim, [("c", jobs("c", [1, 2, 3, 4, 5]))], 2, fail={1}).run()
    assert [s[2] for s in sim.started] == [1, 2]
    assert out["closed"] == "failure" and not out["complete"]
    assert {r["deal"]: r["status"] for r in out["records"]} == {1: "fail", 2: "pass"}


def test_expiry_during_a_game_terminates_in_flight_work():
    """At the hard deadline (active seconds from the first game) in-flight games are killed and recorded as
    terminated, nothing else starts, and the run is incomplete."""
    sim = Sim({1: 60, 2: 60, 3: 60})
    out = disp(sim, [("c", jobs("c", [1, 2, 3]))], 1, deadline=100).run()
    assert sim.terminated == [2] and [s[2] for s in sim.started] == [1, 2]
    assert out["closed"] == "deadline" and not out["complete"]
    assert [(r["deal"], r["status"]) for r in out["records"]] == [(1, "pass"), (2, "terminated")]
    assert out["active_seconds"] == 100 and sim.t == 100


def test_pause_overlapping_a_game_is_excluded_from_its_active_seconds_and_the_deadline():
    """The Mac on battery from t=30 to t=80: workers are stopped, the interval is logged on the same clock, the game's
    active seconds are its window less the overlap, and the deadline counts active time only."""
    sim = Sim({1: 60, 2: 40}, off=[(30, 80)])
    log = []
    out = disp(sim, [("c", jobs("c", [1, 2]))], 1, deadline=95, log=log).run()
    assert [e["event"] for e in log if e["event"] in ("pause", "resume")] == ["pause", "resume"]
    assert out["pauses"] == [[30.0, 80.0]]
    r1 = out["records"][0]
    assert r1["status"] == "pass" and r1["t1"] - r1["t0"] == 110 and r1["active"] == 60
    assert out["closed"] == "deadline" and sim.terminated == [2]      # 60 + 35 active seconds reach 95 at t=145
    assert sim.t == 145


def test_cell_barrier_holds_the_next_cell_until_every_game_passed():
    sim = Sim({1: 10, 2: 50, 3: 10, 4: 10, 5: 10})
    out = disp(sim, [("a", jobs("a", [1, 2])), ("b", jobs("b", [3, 4, 5]))], 3).run()
    first_b = min(t for t, _, d, c in sim.started if c == "b")
    assert first_b >= 50 and out["complete"] and out["closed"] == "complete"
    sim2 = Sim({1: 10, 2: 50, 3: 10, 4: 10, 5: 10})
    out2 = disp(sim2, [("a", jobs("a", [1, 2])), ("b", jobs("b", [3, 4, 5]))], 3, barriers=False).run()
    assert min(t for t, _, d, c in sim2.started if c == "b") == 0 and out2["complete"]   # the smoke: no barriers


def test_a_failed_cell_never_opens_the_next():
    sim = Sim({1: 10, 2: 10, 3: 10})
    out = disp(sim, [("a", jobs("a", [1, 2])), ("b", jobs("b", [3]))], 1, fail={2}).run()
    assert [s[2] for s in sim.started] == [1, 2] and out["closed"] == "failure"


def test_worker_error_is_a_failure():
    class Bad(Sim):
        def poll(self):
            return [(w, D.Result(False, error="crash")) for w in list(self.running) if not self.running.pop(w, None) is None]
    sim = Bad({1: 1, 2: 1})
    out = disp(sim, [("c", jobs("c", [1, 2]))], 1).run()
    assert out["closed"] == "failure" and out["records"][0]["status"] == "fail" and len(sim.started) == 1


STAND_IN = """
import json, sys, time
for line in sys.stdin:
    j = json.loads(line)
    t0 = time.monotonic(); time.sleep(float(j["deal"]) / 1000); t1 = time.monotonic()
    print(json.dumps({"ok": True, "file": None, "t0": t0, "t1": t1, "seconds": t1 - t0}), flush=True)
"""


def test_process_runner_pauses_and_kills_real_workers(tmp_path):
    """SIGSTOP holds a stand-in worker's game (its monotonic window grows by the pause); SIGKILL ends in-flight work."""
    script = tmp_path / "w.py"
    script.write_text(STAND_IN)
    r = D.ProcessRunner(2, tmp_path, {}, cmd=[sys.executable, "-u", str(script)])
    def wait():
        for _ in range(500):
            if got := r.poll():
                return got
            time.sleep(0.02)
        return []
    try:
        r.start(0, D.Job(1, 1, "c", D.ACT))          # warm-up: the worker is reading its stdin
        assert wait()
        r.start(0, D.Job(1, 300, "c", D.ACT))        # 0.3 s of work
        time.sleep(0.05)
        r.pause()
        time.sleep(0.6)
        assert r.poll() == []
        r.resume()
        got = wait()
        assert got and got[0][1].ok and got[0][1].t1 - got[0][1].t0 >= 0.6   # the window spans the 0.6 s stop
        r.start(1, D.Job(1, 60000, "c", D.ACT))      # a minute: killed
        time.sleep(0.1)
        r.terminate()
        time.sleep(0.2)
        assert r.procs[1].poll() is not None
    finally:
        r.terminate()


def test_overlap():
    assert D.overlap([[0, 10], [20, None]], 5, 25, 30) == 10
    assert D.overlap([], 0, 5, 5) == 0


def test_merge_builds_one_panel_that_ao_check_and_finalize_read(tmp_path, monkeypatch):
    """The cap paragraph: the run's records become one panel (results.json, one checkpoint per job, the lists in the
    manifest); ao_check and finalize_panel's list check pass on it; a failed record is left out."""
    import json
    import ao_check
    import finalize_panel
    import rust_shop_panel as rsp
    smoke = D.read_list("smoke")[:3]
    monkeypatch.setattr(D, "cells_for", lambda mode: [("smoke", [D.Job(int(a[9]), d, "smoke", D.ACT) for a, d in smoke])])
    streams = rsp.arm_streams(D.ACT)
    recs = []
    for i, (a, d) in enumerate(smoke):
        g = {"thresholds": {"t": 1}, "identity": {"x": 1}, "row": {"seed": d}, "events": [], "hand_events": [],
             **{s: [] for s in streams}, "seconds": 1.0}
        g["ao_log"] = [{"changed": 1}]
        f = tmp_path / "ckpt" / f"{a}_{D.ACT}_{d}.jsonl"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(g) + "\n")
        recs.append({"copy": int(a[9]), "deal": d, "status": "fail" if i == 2 else "pass", "file": str(f),
                     "sha256": hashlib.sha256(f.read_bytes()).hexdigest()})
    (tmp_path / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    (tmp_path / "manifest.json").write_text(json.dumps({"mode": "smoke", "records": recs, "lists": {"smoke": "s"},
                                                        "complete": False, "closed": "failure"}))
    assert D.merge(tmp_path) == 0
    panel = tmp_path / "panel"
    res = json.loads((panel / "results.json").read_text())
    assert res["n"] == 2 and ao_check.failures(res) == []
    finalize_panel.list_pairs(panel, res)            # raises SystemExit on any mismatch
    man = json.loads((panel / "manifest.json").read_text())
    assert man["round31"]["complete"] is False and man["round31"]["games"] == 2


def test_a_game_finishing_at_the_deadline_tick_is_checked_not_terminated():
    """Records that finished are polled and checked before the deadline cutoff, so a game whose file is already in
    ckpt/ is never ledgered as terminated."""
    sim = Sim({1: 100, 2: 100})
    recs = []
    d = D.Dispatcher([("c", jobs("c", [1, 2]))], 1, barriers=True, deadline=100, clock=sim.clock, runner=sim,
                     check=lambda j, r, b: [], power=sim.power, sleep=sim.sleep, log=lambda e: None, power_every=1.0,
                     tick=1.0, on_record=recs.append, read=lambda f: f.encode(), call=sim.call)
    out = d.run()
    assert [(r["deal"], r["status"]) for r in out["records"]] == [(1, "pass")]
    assert out["closed"] == "deadline" and recs == out["records"]


def test_a_checker_exception_is_a_failed_game_and_closes_dispatch():
    """A checker that cannot read a record fails that record (the run is not lost; on_record ledgers it)."""
    sim = Sim({1: 10, 2: 10, 3: 10})
    recs = []

    def check(j, r, b):
        if j.deal == 1:
            raise KeyError("lh_log")
        return []
    out = D.Dispatcher([("c", jobs("c", [1, 2, 3]))], 1, barriers=True, deadline=None, clock=sim.clock, runner=sim,
                       check=check, power=sim.power, sleep=sim.sleep, log=lambda e: None, power_every=1.0, tick=1.0,
                       on_record=recs.append, read=lambda f: f.encode(), call=sim.call).run()
    assert out["closed"] == "failure" and [s[2] for s in sim.started] == [1]
    assert out["records"][0]["status"] == "fail" and "checker error KeyError" in out["records"][0]["failures"][0]
    assert recs == out["records"]


def test_host_pins_on_this_host():
    """F7 on the host running the tests: the pinned official 0.2.3 wheel for its platform, with no score API, passes;
    the other platform is refused. Closed with Round 31: jackdaw 1.3.0 is official and carries the score API."""
    from importlib.metadata import version
    import platform as pf
    if tuple(int(x) for x in version("jackdaw").split("+")[0].split(".")[:2]) >= (1, 3):
        pytest.skip("jackdaw >= 1.3.0 (upgrade 17 Dec 2026, notes/decisions/upstream/jackdaw_130/): Round 31 pinned "
                    "the official 0.2.3 wheel without the score API; closed round, pins kept")
    here, other = ("mac", "linux") if pf.system() == "Darwin" else ("linux", "mac")
    assert D.host_failures(here) == []
    assert D.host_failures(other)


def test_admission_on_this_host():
    """Route P admits every job of every mode in its own arm only (a shadow game is refused in the LD arm)."""
    import json
    import os
    import rust_scripted_shop as rss
    old = os.environ.get(rss.ROUND31_ADMISSION_ENV)
    try:
        for mode, n_jobs in (("shadow", 467), ("smoke", 36), ("pilot", 1305)):
            os.environ[rss.ROUND31_ADMISSION_ENV] = json.dumps(D.admission(D.mode_lists(mode)))
            cells = D.cells_for(mode)
            assert sum(len(js) for _, js in cells) == n_jobs
            for _, js in cells:
                for j in js:
                    rss.admit_deal(j.deal, j.arm, j.agent)
                    wrong = rss.ROUND31_ARMS[1] if j.arm == rss.ROUND31_ARMS[0] else rss.ROUND31_ARMS[0]
                    try:
                        rss.admit_deal(j.deal, wrong, j.agent)
                    except SystemExit:
                        continue
                    raise AssertionError(f"{mode} {j.key} admitted in {wrong}")
    finally:
        if old is None:
            os.environ.pop(rss.ROUND31_ADMISSION_ENV, None)
        else:
            os.environ[rss.ROUND31_ADMISSION_ENV] = old


def test_worker_assert_records_its_stop_in_the_ledger():
    """Code review r1 item 3: a worker error is recorded with its stop (9 for an information-leak or isolation assert,
    8 otherwise) and every checker failure with the stop its message names."""
    class Leak(Sim):
        def poll(self):
            out = []
            for w in list(self.running):
                job = self.running.pop(w)[0]
                msg = "LDLeak: LD information leak: x" if job.deal == 1 else "AssertionError: LD: an action outside"
                out.append((w, D.Result(False, error=msg)))
            return out
    for deal, n in ((1, 9), (2, 8)):
        sim = Leak({deal: 1})
        out = disp(sim, [("c", jobs("c", [deal]))], 1).run()
        assert out["records"][0]["stop"] == n and out["records"][0]["status"] == "fail"
    c = {"stops": {9: ["g: isolation"], 2: ["g: prefix"]}, "coverage": ["g: uncovered"]}
    assert D.gate_failures(c, "pilot") == ["stop 9: g: isolation", "stop 2: g: prefix", "coverage: g: uncovered"]



# ------------------------------------------------------------------------------------------------ fix round 1, items 4-5
def test_a_late_record_cannot_complete_the_run():
    """Code review r1 item 4 (the reviewer's repro): a game ending at t=11 against a 10.5 s active deadline is killed at
    10.5, never passed; the run is incomplete."""
    sim = Sim({1: 11})
    out = disp(sim, [("c", jobs("c", [1]))], 1, deadline=10.5).run()
    assert out["closed"] == "deadline" and not out["complete"] and sim.t == 10.5
    assert [(r["deal"], r["status"]) for r in out["records"]] == [(1, "terminated")]


def test_a_record_committed_or_checked_after_expiry_is_late():
    """Item 4: each record carries its commit time and its checker-pass time; a record whose commit or pass falls after
    the deadline (in active seconds) is "late", not passed, and cannot complete the run."""
    class Racing(Sim):                                 # the worker commits its line 0.75 s after the poll saw it
        def poll(self):
            return [(w, dataclasses.replace(r, t_commit=r.t1 + 0.75)) for w, r in super().poll()]
    sim = Racing({1: 10})
    out = disp(sim, [("c", jobs("c", [1]))], 1, deadline=10.5).run()
    assert out["records"][0]["status"] == "late" and not out["complete"]
    sim = Sim({1: 10, 2: 10})

    def slow(j, r, b):                                 # a check that takes 1 s of the clock
        sim.sleep(1.0)
        return []
    out = disp(sim, [("c", jobs("c", [1, 2]))], 1, deadline=10.5, check=slow).run()
    r = out["records"][0]
    assert r["status"] == "late" and r["t_checked"] == 10.5 and r["t_commit"] == 10.0 and not out["complete"]
    assert [s[2] for s in sim.started] == [1]          # nothing starts after expiry


def test_workers_are_terminated_at_expiry_while_a_record_is_being_checked():
    """Item 4: the check is waited on only while active time is left; at expiry the in-flight games are terminated
    while the check still runs, and the record being checked is late."""
    sim = Sim({1: 10, 2: 30})
    out = disp(sim, [("c", jobs("c", [1, 2]))], 2, deadline=10.5, check=lambda j, r, b: sim.sleep(5.0) or []).run()
    assert sim.t == 10.5
    st = {r["deal"]: r["status"] for r in out["records"]}
    assert st == {1: "late", 2: "terminated"} and sim.terminated == [2] and out["closed"] == "deadline"


def test_the_wait_is_bounded_by_the_active_time_left():
    """Item 4: with a long tick the deadline still lands on time, and expiry while the power gate pauses the run still
    closes it."""
    sim = Sim({1: 100})
    d = disp(sim, [("c", jobs("c", [1]))], 1, deadline=15)
    d.tick = 10.0
    out = d.run()
    assert sim.t == 15 and out["closed"] == "deadline" and sim.terminated == [1]
    sim = Sim({1: 100}, off=[(15, 1000)])               # battery detected exactly at expiry
    out = disp(sim, [("c", jobs("c", [1]))], 1, deadline=15).run()
    assert out["closed"] == "deadline" and sim.t == 15 and sim.terminated == [1]


def test_the_ledger_carries_the_hash_of_the_checked_bytes():
    """Item 4: the record's sha256 is taken from the bytes the checker parsed, at accept time."""
    sim = Sim({1: 1})
    seen = []
    out = disp(sim, [("c", jobs("c", [1]))], 1, check=lambda j, r, b: seen.append(b) or []).run()
    assert seen == [b"f1"] and out["records"][0]["sha256"] == hashlib.sha256(b"f1").hexdigest()


def test_accepted_ledger_is_authoritative_for_rechecks_and_merge(tmp_path):
    """Item 4: the standalone check and merge read only records the ledger accepted, each verified against the ledger's
    sha256; a published line of a terminated job is a diagnostic, and a changed file refuses."""
    import json
    import pytest
    ck = tmp_path / "ckpt"
    ck.mkdir()
    lines = {}
    for deal, status in ((980001, "pass"), (980002, "terminated"), (980003, "fail")):
        f = ck / f"shop13c_s1+ov2_{D.ACT}_{deal}.jsonl"
        f.write_text(json.dumps({"row": {"seed": deal}}) + "\n")
        lines[deal] = {"copy": 1, "deal": deal, "status": status, "file": str(f), "stop": 9 if status == "fail" else None,
                       "error": "LDLeak: LD information leak: x" if status == "fail" else "",
                       "sha256": hashlib.sha256(f.read_bytes()).hexdigest()}
    (tmp_path / "ledger.jsonl").write_text("".join(json.dumps(r) + "\n" for r in lines.values()))
    games, failed = D.accepted(tmp_path)
    assert set(games) == {(1, 980001)} and failed == {(1, 980003): {"stop": 9, "error": lines[980003]["error"],
                                                                     "failures": []}}
    (ck / f"shop13c_s1+ov2_{D.ACT}_980001.jsonl").write_text(json.dumps({"row": {"seed": 980001, "x": 1}}) + "\n")
    with pytest.raises(SystemExit, match="sha256"):
        D.accepted(tmp_path)


def test_power_is_sampled_at_each_cell_opening_before_dispatch():
    """Code review r1 item 5 (the reviewer's repro): the Mac goes on battery as the second cell opens; that cell's
    gating sample pauses the run before any of its games starts, and the pause is timed on the game clock when the
    stop signal is sent."""
    sim = Sim({1: 1, 2: 1}, off=[(1, 5)])
    log = []
    d = disp(sim, [("a", jobs("a", [1])), ("b", jobs("b", [2]))], 1, log=log)
    d.power_every = 4.0                                 # the next periodic probe (t=5) sees AC and resumes
    out = d.run()
    assert [(t, c) for t, _, _, c in sim.started] == [(0.0, "a"), (5.0, "b")]
    opens = [e for e in log if e["event"] == "cell_open"]
    assert [(e["cell"], e["power"], e["sample"]) for e in opens] == [("a", True, "AC Power"), ("b", False, "Battery Power")]
    assert out["pauses"][0][0] == 1.0 and ("pause", 1.0) in sim.pause_calls
    assert out["complete"]


def test_f5_invocation_runs_under_power_supervision():
    """Code review r1 item 5: a timed F5 invocation runs in a supervised worker; a switch to battery during it stops the
    worker, the interval is stamped on the same clock, and the invocation's active time is its window less only the
    overlap with that interval. A wait before an invocation is outside every window."""
    sim = Sim({1: 10}, off=[(0, 3), (6, 9)])

    class One:
        def __init__(self):
            self.job = None

        def send(self, w, payload):
            sim.start(w, D.Job(1, 1, "f5", D.ACT))

        def poll(self):
            return [(w, {"t0": r.t0, "t1": r.t1, "result": {"u": 1}}) for w, r in sim.poll()]

        pause, resume = sim.pause, sim.resume
    res, pauses, waits = D.supervised(One(), {"file": "x"}, sim.power, sim.clock, sim.sleep, every=1.0, tick=1.0)
    assert waits == [[0.0, 3.0]] and pauses == [[6.0, 9.0]]
    assert res["t1"] - res["t0"] == 13.0 and res["active"] == 10.0


# ------------------------------------------------------------------------------------------------ fix round 1, item 6
def f8_inputs(n=36, active=110.0, arch=100.0):
    """A complete smoke and shadow: windows [10 i, 10 i + active] (game 0 overlaps the 1-2 s pause by 1 s), the ledger's
    accepted records equal to the manifest's."""
    keys = [(1 + i % 3, 980000 + i) for i in range(n)]
    recs = [{"copy": k, "deal": d, "status": "pass", "t0": 10.0 * i, "t1": 10.0 * i + active + (i == 0),
             "active": active, "sha256": "x"} for i, (k, d) in enumerate(keys)]
    smoke = {"manifest": {"mode": "smoke", "complete": True, "closed": "complete", "platform": "mac", "workers": 12,
                          "head": "H", "pauses": [[1.0, 2.0]], "records": recs, "worker_threads": 1},
             "records": recs, "keys": keys, "status": "PASS", "ld": [{"draws": 16}] * n}
    shadow = {"manifest": {"mode": "shadow", "complete": True, "closed": "complete"}, "keys": [(1, 1)],
              "accepted": [(1, 1)], "status": "PASS", "ld": [{"draws": 16, "mode": "shadow"}]}
    return smoke, shadow, {k: arch for k in keys}


def test_f8_receipt_computes_r_and_r_by_the_plan_and_binds_its_inputs():
    """Code review r1 item 6: F8's receipt computes r (the smoke's pause-corrected active worker-seconds over the
    archived seconds of the same 36 games) and R = f r S / 43,200 + 0.25 with f = 1.42 and S = 155,686, passes only
    at R <= 7.0, and binds the smoke's head, LD config, platform, workers and the shadow set."""
    smoke, shadow, arch = f8_inputs()
    doc = D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 16})
    assert doc["status"] == "PASS" and abs(doc["r"] - 1.1) < 1e-12 and doc["failures"] == []
    assert abs(doc["R"] - (1.42 * 1.1 * 155686 / 43200 + 0.25)) < 1e-9 and doc["binds"]["workers"] == 12
    assert doc["binds"]["build_head"] == "H" and doc["binds"]["ld"] == {"draws": 16} and doc["start_gate_hours"] == 7.0
    slow, _, _ = f8_inputs(active=150.0)                # R = 7.93 h
    assert D.f8_receipt(slow, shadow, arch, head="H", ld={"draws": 16})["status"] == "STOP"     # R > 7.0


@pytest.mark.parametrize("fault", ["missing_game", "timing", "open_pause", "workers", "platform", "head", "ld",
                                   "smoke_check", "shadow_incomplete", "shadow_check", "incomplete"])
def test_f8_receipt_refuses_incomplete_or_unbound_inputs(fault):
    smoke, shadow, arch = f8_inputs()
    if fault == "missing_game":
        smoke["records"] = smoke["records"][1:]
    elif fault == "timing":
        smoke["records"][3] = {**smoke["records"][3], "active": None}
    elif fault == "open_pause":
        smoke["manifest"]["pauses"] = [[1.0, None]]
    elif fault == "workers":
        smoke["manifest"]["workers"] = 8
    elif fault == "platform":
        smoke["manifest"]["platform"] = "linux"
    elif fault == "head":
        smoke["manifest"]["head"] = "G"
    elif fault == "ld":
        smoke["ld"] = [{"draws": 8}] * 36
    elif fault == "smoke_check":
        smoke["status"] = "STOP"
    elif fault == "shadow_incomplete":
        shadow["accepted"] = []
    elif fault == "shadow_check":
        shadow["status"] = "FAIL"
    else:
        smoke["manifest"]["complete"] = False
    doc = D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 16})
    assert doc["status"] == "INVALID" and doc["failures"], fault


def test_pilot_launch_requires_the_bound_f8_receipt():
    """Item 6: the pilot launcher refuses without a PASS receipt whose bytes hash to the logged sha256, at this head and
    LD config, for the smoke and shadow outputs given, on the Mac at W = 12 with the 8.0 h cap."""
    smoke, shadow, arch = f8_inputs()
    doc = D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 16})
    doc["binds"].update(smoke_manifest_sha256="S", shadow_manifest_sha256="W", smoke_ledger_sha256="SL",
                        shadow_ledger_sha256="WL")
    raw = json.dumps(doc).encode()
    sha = hashlib.sha256(raw).hexdigest()
    ok = dict(raw=raw, sha=sha, head="H", ld={"draws": 16}, platform="mac", workers=12, hours=8.0,
              smoke_sha="S", shadow_sha="W", smoke_ledger_sha="SL", shadow_ledger_sha="WL")
    assert D.pilot_gate_failures(**ok) == []
    for k, v in (("sha", "0" * 64), ("head", "G"), ("ld", {"draws": 8}), ("workers", 11), ("hours", 9.0),
                 ("platform", "linux"), ("smoke_sha", "T"), ("shadow_sha", "V")):
        assert D.pilot_gate_failures(**{**ok, k: v}), k
    stop = {**doc, "status": "STOP"}
    raw2 = json.dumps(stop).encode()
    assert D.pilot_gate_failures(**{**ok, "raw": raw2, "sha": hashlib.sha256(raw2).hexdigest()})


def test_linux_smoke_and_pilot_refuse_to_launch():
    """Code review r2 item 5 (coordinator decision): a Linux smoke or pilot refuses to launch, naming plan section 4's
    Machine rule, whatever file is offered; F8's receipt refuses a Linux smoke and the pilot gate a Linux pilot. The
    shadow (F6) still runs anywhere; the Mac shape is unchanged."""
    for mode, hours in (("smoke", None), ("pilot", 10.5), ("pilot", 8.0)):
        bad = D.launch_shape_failures(mode, "linux", 8, hours)
        assert bad and "section 4" in bad[0] and "Machine" in bad[0], bad
    assert D.launch_shape_failures("shadow", "linux", 8, None) == []
    assert D.launch_shape_failures("pilot", "mac", 12, 8.0) == []
    assert D.launch_shape_failures("smoke", "mac", 12, None) == []
    for args in (("pilot", "mac", 8, 8.0), ("pilot", "mac", 12, 9.0), ("smoke", "mac", 6, None)):
        assert D.launch_shape_failures(*args), args
    smoke, shadow, arch = f8_inputs()
    smoke["manifest"].update(platform="linux", workers=2, linux_amendment_sha256="L")
    doc = D.f8_receipt(smoke, shadow, arch, "H", {"draws": 16})
    assert doc["status"] == "INVALID" and any("Linux" in m for m in doc["failures"]), doc["failures"]
    smoke, shadow, arch = f8_inputs()
    doc = D.f8_receipt(smoke, shadow, arch, "H", {"draws": 16})
    doc["binds"].update(platform="linux", workers=2, smoke_manifest_sha256="S", shadow_manifest_sha256="W")
    raw = json.dumps(doc).encode()
    bad = D.pilot_gate_failures(raw, hashlib.sha256(raw).hexdigest(), "H", {"draws": 16}, "linux", 2, 99.0, "S", "W",
                                None, None)
    assert any("Machine" in m for m in bad), bad


def test_pilot_checker_needs_the_complete_smoke_and_shadow_sets():
    """Item 6: the pilot's per-game gate refuses to start without every smoke and every shadow record (a missing record
    would silently skip the repeat or overlap check)."""
    assert D.reference_set_failures("smoke", {(1, 2): {}}, [(1, 2), (1, 3)])
    assert D.reference_set_failures("smoke", {(1, 2): {}}, [(1, 2)]) == []


LEAK_WORKER = """
import sys
sys.path.insert(0, {scripts!r})
import round31_dispatch as D
import rust_shop_panel as rsp
import ld_rule

def boom(job, ckpt=None, tag=""):
    if job[3][0] == 1:
        raise ld_rule.LDLeak("LD information leak: a live card id on LD's board")
    if job[3][0] == 2:
        raise AssertionError("LH changed the live game or a generator (seed 2, step 7)")
    raise AssertionError("LD: an action outside the offered discards")
rsp.run_job = boom
import pathlib
pathlib.Path({out!r}, "ready").write_text("ready")   # imports done: the worker reads its stdin next
sys.exit(D.worker_main({out!r}))
"""


def test_stop_9_text_survives_the_real_worker(tmp_path):
    """Advisor (fix round): an LD leak assert and the play loop's isolation assert raised inside a real worker process
    reach the dispatcher as stop 9; LD's offered-discard assert as stop 8. Code review r2 should-fix: the test waits
    for the worker to report it is ready (its imports done, a cold start under load can take many seconds), then for
    each result in turn, one request outstanding at a time; a wait that runs out fails by name."""
    script = tmp_path / "w.py"
    script.write_text(LEAK_WORKER.format(scripts=str(ROOT / "scripts"), out=str(tmp_path / "out")))
    r = D.ProcessRunner(1, tmp_path / "out", {}, cmd=[sys.executable, "-u", str(script)])

    def until(what, f, limit=300.0):
        t = time.monotonic()
        while time.monotonic() - t < limit:
            if x := f():
                return x
            time.sleep(0.02)
        raise AssertionError(f"the worker gave no {what} in {limit} s")
    try:
        until("readiness", lambda: (tmp_path / "out" / "ready").exists() or r.procs[0].poll() is not None)
        got = []
        for deal in (1, 2, 3):
            r.start(0, D.Job(1, deal, "c", D.ACT))
            got.append(until(f"result for deal {deal}", r.poll)[0][1])
    finally:
        r.close()
    assert [g.ok for g in got] == [False] * 3
    assert [D.stop_of_error(g.error) for g in got] == [9, 9, 8], [g.error for g in got]


def test_pilot_launch_branch_refuses_without_its_inputs(tmp_path, monkeypatch):
    """Advisor (fix round): the launcher's pilot branch runs: on the Mac shape it refuses without the smoke, shadow and
    receipt inputs, and with a receipt that does not bind this launch (before any worker starts)."""
    monkeypatch.setattr(D, "head", lambda: ("H", False))
    monkeypatch.setattr(D, "host_failures", lambda p: [])
    with pytest.raises(SystemExit, match="needs --smoke-out"):
        D.launch("pilot", tmp_path / "out", "mac", 12, 8.0, None, None)
    for n in ("smoke", "shadow"):
        (tmp_path / n).mkdir()
        (tmp_path / n / "manifest.json").write_text("{}")
        (tmp_path / n / "ledger.jsonl").write_text("")
    rc = tmp_path / "receipt.json"
    rc.write_text(json.dumps({"tool": D.F8_TOOL, "status": "PASS", "binds": {"build_head": "G"}}))
    with pytest.raises(SystemExit, match="binds build_head"):
        D.launch("pilot", tmp_path / "out", "mac", 12, 8.0, str(tmp_path / "smoke"), str(tmp_path / "shadow"),
                 receipt=rc, receipt_sha=hashlib.sha256(rc.read_bytes()).hexdigest())
    with pytest.raises(SystemExit, match="W = 12"):
        D.launch("pilot", tmp_path / "out", "mac", 8, 8.0, None, None)
    assert not (tmp_path / "out").exists()


def test_call_returns_waits_or_reraises():
    """The dispatcher's helper call: a daemon thread whose wait is bounded and whose result re-raises fn's error."""
    h = D.Call(lambda: 7)
    assert h.wait(1.0) and h.result() == 7
    t = time.monotonic()
    h = D.Call(lambda: time.sleep(0.5))
    assert not h.wait(0.05) and time.monotonic() - t < 0.4
    h = D.Call(lambda: 1 / 0)
    assert h.wait(1.0)
    with pytest.raises(ZeroDivisionError):
        h.result()


def test_supervised_reports_a_worker_exit():
    class Gone:
        def send(self, w, payload):
            pass

        def poll(self):
            return [(0, D.Result(False, error="worker 0 exited (code -9)"))]
    res, pauses, waits = D.supervised(Gone(), {}, lambda: (True, ""), time.monotonic, lambda s: None)
    assert res == {"error": "worker 0 exited (code -9)"} and pauses == waits == []


@pytest.mark.parametrize("fault", ["impossible_active", "no_pauses", "open_pause", "overlapping_pauses",
                                   "ledger_not_manifest", "manifest_record_missing"])
def test_f8_receipt_validates_the_timing_that_prices_it(fault):
    """Code review r2 item 4 (the reviewer's repro: every 100 s window claiming 1 active second under one 20 s pause
    passed): the manifest's pause intervals are complete, each accepted record's active seconds are its window less
    its overlap with them, and the accepted ledger's timing is the manifest's pass records."""
    smoke, shadow, arch = f8_inputs()
    assert D.f8_receipt(smoke, shadow, arch, "H", {"draws": 16})["status"] == "PASS"
    m = smoke["manifest"]
    if fault == "impossible_active":
        smoke, shadow, arch = f8_inputs(active=100)
        smoke["manifest"]["pauses"] = [[10.0, 30.0]]
        smoke["records"] = [{**r, "active": 1} for r in smoke["records"]]
        smoke["manifest"]["records"] = smoke["records"]
    elif fault == "no_pauses":
        m.pop("pauses")
    elif fault == "open_pause":
        m["pauses"] = [[1.0, 2.0], [900.0, None]]
    elif fault == "overlapping_pauses":
        m["pauses"] = [[1.0, 2.0], [1.5, 1.8]]
    elif fault == "ledger_not_manifest":
        m["records"] = [{**r, "active": r["active"] + 1} if i == 5 else r for i, r in enumerate(m["records"])]
    else:
        m["records"] = m["records"][1:]
    doc = D.f8_receipt(smoke, shadow, arch, "H", {"draws": 16})
    assert doc["status"] == "INVALID" and doc["failures"], fault


def test_pilot_preflight_checks_the_ledgers_the_estimate_and_the_cap():
    """Code review r2 item 4 (the reviewer's repro: status PASS with R = 9 and unrelated ledger hashes passed): the
    pilot's preflight compares both actual ledger hashes, needs a finite R at most 7.0 h and the bound 8.0 h cap."""
    smoke, shadow, arch = f8_inputs()
    doc = D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 16})
    doc["binds"].update(smoke_manifest_sha256="S", shadow_manifest_sha256="W", smoke_ledger_sha256="SL",
                        shadow_ledger_sha256="WL")
    ok = dict(head="H", ld={"draws": 16}, platform="mac", workers=12, hours=8.0, smoke_sha="S", shadow_sha="W",
              smoke_ledger_sha="SL", shadow_ledger_sha="WL")

    def gate(d, **kw):
        raw = json.dumps(d).encode()
        return D.pilot_gate_failures(raw, hashlib.sha256(raw).hexdigest(), **{**ok, **kw})
    assert gate(doc) == []
    assert gate(doc, smoke_ledger_sha="from_another_run") and gate(doc, shadow_ledger_sha="from_another_run")
    for R in (9, 7.0001, float("nan"), None, "6"):
        assert gate({**doc, "R": R}), R
    assert gate({**doc, "binds": {**doc["binds"], "pilot_hours": 9.0}})
    assert gate({**doc, "binds": {**doc["binds"], "smoke_ledger_sha256": None}}, smoke_ledger_sha=None)


def test_f8_checks_each_record_against_its_own_runs_platform(tmp_path, monkeypatch):
    """Code review r2 item 4: F8 checks the smoke records against the smoke manifest's platform and the shadow records
    against the shadow manifest's (the record's launched wheel), not with the platform check off."""
    import round30_check as r30
    import round31_check as C
    import round31_lists as R
    seen = []
    W = {}
    monkeypatch.setattr(D, "head", lambda: ("H", False))
    monkeypatch.setattr(r30, "world", lambda: (W, {}))
    monkeypatch.setattr(R, "classify", lambda W: {(1, 1): {"kind": "trigger"}})
    monkeypatch.setattr(r30, "archive_c", lambda *a: ({"by": {(1, "a", 1): D.F8_S}}, []))
    monkeypatch.setattr(C, "check_run", lambda games, mode, *a, **kw: seen.append((mode, kw.get("platform"))) or
                        {"status": "PASS"})
    for n, plat in (("smoke", "mac"), ("shadow", "linux")):
        (tmp_path / n).mkdir()
        (tmp_path / n / "ledger.jsonl").write_text("")
        (tmp_path / n / "manifest.json").write_text(json.dumps({"mode": n, "platform": plat}))
    D.f8(tmp_path / "smoke", tmp_path / "shadow", tmp_path / "receipt.json")
    assert seen == [("pilot", "mac"), ("shadow", "linux")]


def test_a_slow_power_probe_cannot_outrun_the_deadline():
    """Code review r2 item 3 (the reviewer's repro: a 5 s cap and a periodic probe taking 20 s let the worker run to
    t=21): the probe runs in a helper call and the deadline is enforced while it runs; at t=5 the game is terminated."""
    sim = Sim({1: 60})
    honest = sim.power

    def slow_probe():
        if sim.t:
            sim.sleep(20)
        return honest()
    sim.power = slow_probe
    out = disp(sim, [("a", jobs("a", [1]))], 1, deadline=5).run()
    assert out["closed"] == "deadline" and sim.t == 5 and sim.terminated == [1]


def test_a_stalled_probe_fails_closed_for_dispatch():
    """Item 3: a power probe that has not answered within its cap reads as no AC: no game is dispatched, the workers are
    paused, and dispatch waits for a probe that answers AC."""
    sim = Sim({1: 5})
    honest = sim.power
    calls = []

    def stalls_once():
        calls.append(sim.t)
        if len(calls) == 1:
            sim.sleep(100)
        return honest()
    sim.power = stalls_once
    log = []
    out = disp(sim, [("a", jobs("a", [1]))], 1, log=log, power_timeout=20.0).run()
    opening = next(e for e in log if e["event"] == "cell_open")
    assert opening["power"] is False and "stalled" in opening["sample"]
    assert [e["event"] for e in log if e["event"] in ("pause", "resume")] == ["pause", "resume"]
    assert sim.started[0][0] >= 20.0 and out["complete"]


def test_a_pause_during_a_check_is_applied_and_the_check_cutoff_counts_active_time():
    """Item 3: power is sampled and applied while a record is being checked (the battery from t=15 to t=30 stops the
    other worker during the 30 s check), and the check's cutoff counts active time: the check ends at t=40 with 25
    active seconds, inside the 35 s deadline, so the record passes; the other game is terminated at active 35 (t=50)."""
    sim = Sim({1: 10, 2: 100}, off=[(15, 30)])

    def check(j, r, b):
        if j.deal == 1:
            sim.sleep(30)
        return []
    out = disp(sim, [("c", jobs("c", [1, 2]))], 2, deadline=35, check=check).run()
    r1 = next(r for r in out["records"] if r["deal"] == 1)
    assert r1["status"] == "pass" and r1["t_checked"] == 40, r1
    assert ("pause", 15.0) in sim.pause_calls and ("resume", 30.0) in sim.pause_calls and out["pauses"] == [[15.0, 30.0]]
    assert sim.terminated == [2] and sim.t == 50 and out["closed"] == "deadline"


def test_pmset_has_a_timeout_and_a_stalled_pmset_is_no_ac(monkeypatch):
    """Item 3: pmset runs with a timeout; one that stalls reads as "not on AC" (fail closed) for the launch gate, the
    dispatcher's probe and F5's supervision."""
    import subprocess

    def stalled(cmd, **kw):
        assert kw.get("timeout"), "pmset runs without a timeout"
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])
    monkeypatch.setattr(D.subprocess, "run", stalled)
    assert D.pmset_line() == "" and D.power_probe("mac")()[0] is False


def f5_doc(level="C1", chosen=(0, 2), cands=(((0, 1), 0.5), ((0, 2), 0.6)), evals=32):
    return {"draws": 16, "row": {"u": 5.0, "level": level, "chosen": list(chosen), "evals": evals,
                                 "cands": [[list(t), sc] for t, sc in cands]}}


def test_f5_choice_follows_the_frozen_score_and_tie_rule():
    """Code review r2 item 6 (the reviewer's repro: two identical D = 8 runs choosing a 0.1 candidate over a 0.5 one
    passed): at the fallback D, as at the capture's own D, `chosen` must be the frozen rule's (highest mean, ties to
    fewer cards, then the smaller tuple)."""
    doc = f5_doc()
    good = {"u": 5.0, "level": "C1", "chosen": [0, 1], "evals": 16, "cands": [[[0, 1], 0.5], [[0, 2], 0.1]]}
    assert D.f5_result_failures(doc, 8, [good, good]) == []
    bad = {**good, "chosen": [0, 2]}
    assert D.f5_result_failures(doc, 8, [bad, bad])
    tie = {**good, "cands": [[[0, 1], 0.5], [[0, 2], 0.5]], "chosen": [0, 2]}
    assert D.f5_result_failures(doc, 8, [tie, tie])
    own = f5_doc(chosen=(0, 1))
    assert D.f5_result_failures(own, 16, [dict(own["row"])])
    assert D.f5_result_failures(f5_doc(), 16, [dict(f5_doc()["row"])]) == []


def test_f8_refusal_names_the_fresh_shadow_rule():
    """Item 6 (coordinator decision): F8 checks the shadow at this head's pins and LD config; a shadow at another D (an
    F5 change of D) or another exclusion set is refused with the rule: a fresh F6 shadow run at the amended head and LD
    config before F8."""
    smoke, shadow, arch = f8_inputs()
    assert D.f8_receipt(smoke, shadow, arch, "H", {"draws": 8})["status"] == "INVALID"
    smoke["ld"] = [{"draws": 8}] * 36
    shadow["ld"] = [{"draws": 16, "mode": "shadow"}]
    doc = D.f8_receipt(smoke, shadow, arch, "H", {"draws": 8})
    assert doc["status"] == "INVALID" and any("fresh F6 shadow run" in m for m in doc["failures"]), doc["failures"]
    shadow["ld"] = [{"draws": 8, "mode": "shadow"}]
    shadow["manifest"]["head"] = "H"                    # code review r3 item 3: the amended head itself
    assert D.f8_receipt(smoke, shadow, arch, "H", {"draws": 8})["status"] == "PASS"


def test_f5_records_its_launch_power_and_its_pass_flag_counts_mismatches(tmp_path, monkeypatch):
    """Code review r2 should-fix: F5's output records the launch power sample it took, and its JSON pass flag is False
    when any state's result is wrong, as the exit status already is."""
    import gzip
    files = []
    for i in range(2):
        f = tmp_path / f"s{i}.json.gz"
        with gzip.open(f, "wt") as fh:
            json.dump(f5_doc(), fh)
        files.append(((1, str(i)), f))
    monkeypatch.setattr(D, "host_failures", lambda p: [])
    monkeypatch.setattr(D, "f5_order", lambda c: files)
    monkeypatch.setattr(D, "power_probe", lambda p: lambda: (True, "Now drawing from 'AC Power'"))

    class Runner:
        def __init__(self, *a, **kw):
            pass

        def close(self):
            pass
    monkeypatch.setattr(D, "ProcessRunner", Runner)
    results = iter([dict(f5_doc()["row"]), {**f5_doc()["row"], "chosen": [0, 1]}])
    monkeypatch.setattr(D, "supervised", lambda *a, **kw: ({"t0": 0.0, "t1": 1.0, "active": 1.0,
                                                            "result": next(results)}, [], []))
    out = tmp_path / "f5.json"
    assert D.f5(tmp_path, out, "mac", 16, n=2) == 1
    doc = json.loads(out.read_text())
    assert doc["mismatches"] == 1 and doc["pass"] is False
    assert "AC Power" in doc["launch_power"]["sample"] and doc["launch_power"]["ok"] is True


def test_persistent_workers_cap_torch_threads_as_the_panel_does(monkeypatch):
    """Code review r2 should-fix: each persistent game worker sets torch's threads (machine.cap_torch_threads) to the
    panel's default before its first game; the launcher records the count, and F8 needs the smoke at that count."""
    import io
    import machine
    got = []
    import rust_scripted_shop as rss
    monkeypatch.setattr(rss, "play_seed", rss.play_seed)   # worker_main wraps it; restored after the test
    monkeypatch.setattr(machine, "cap_torch_threads", got.append)
    monkeypatch.setattr(sys, "stdin", io.StringIO(""))
    assert D.worker_main("/nonexistent") == 0 and got == [D.WORKER_THREADS] == [1]
    smoke, shadow, arch = f8_inputs()
    smoke["manifest"]["worker_threads"] = 0
    assert D.f8_receipt(smoke, shadow, arch, "H", {"draws": 16})["status"] == "INVALID"


def test_reference_failures_reach_the_ledger_under_their_own_stops():
    """Advisor (fix round 2): the pilot gate's smoke repeat and F6 overlap failures are written as "stop 7: ..." and
    "stop 2: ..." lines, so the dispatcher's record takes the lowest stop named (2) and the standalone report
    (round31_check.ledger_stops) files each line under its own stop, from the lines the checker itself writes."""
    import round31_check as C
    a = {"row": {"seed": 1, "blinds": 20, "won": 0, "engine_steps": 2}, "ld_log": [], "trace": [[0, 1, "h0"], [1, 2, "h1"]]}
    b = {**a, "trace": [[0, 1, "h0"], [1, 2, "hX"]]}
    key = (1, 1)
    lines = D.reference_failures(D.Job(1, 1, "c", D.ACT), b, {key: a}, {key: a})
    assert lines and all(m.startswith(("stop 7: ", "stop 2: ")) for m in lines), lines
    assert any(m.startswith("stop 7: ") for m in lines) and any(m.startswith("stop 2: ") for m in lines)
    sim = Sim({1: 1})
    out = disp(sim, [("c", jobs("c", [1]))], 1, check=lambda j, r, d: lines).run()
    r = out["records"][0]
    assert r["status"] == "fail" and r["stop"] == 2
    stops, cov = C.ledger_stops(key, {"stop": r["stop"], "error": "", "failures": r["failures"]})
    assert set(stops) == {2, 7} and cov == []


def test_the_dispatcher_runs_with_the_real_helper_call():
    """Advisor (fix round 2): the production helper call (`Call`, a daemon thread) under the scheduler, no deadline: a
    pass, a checker failure and a checker exception are each recorded as such."""
    for check, want in ((lambda j, r, b: [], "pass"), (lambda j, r, b: ["stop 5: x"], "fail"),
                        (lambda j, r, b: 1 / 0, "fail")):
        sim = Sim({1: 2})
        out = disp(sim, [("c", jobs("c", [1]))], 1, check=check, call=D.Call).run()
        assert out["records"][0]["status"] == want, (want, out["records"][0])
    assert "checker error ZeroDivisionError" in out["records"][0]["failures"][0]


# ------------------------------------------------------------------------------------------------ code review r3 (fix 3)
class _RealRunner:
    """One game that finishes at once on worker 0 (a stand-in, no process); worker 1 optionally exits while idle."""

    def __init__(self, idle_exit=False):
        self.job, self.idle_exit, self.exited = None, idle_exit, False

    def start(self, w, job):
        self.job = (w, job, time.monotonic())

    def poll(self):
        out = []
        if self.idle_exit and not self.exited:
            self.exited = True
            out.append((1, D.Result(False, error="worker 1 exited (code 1)")))
        if self.job is not None:
            w, job, t = self.job
            self.job = None
            out.append((w, D.Result(True, f"f{job.deal}", t, time.monotonic(), 0.01, t_commit=time.monotonic())))
        return out

    def pause(self):
        pass

    def resume(self):
        pass

    def terminate(self):
        pass


def test_a_check_that_passed_before_the_deadline_stays_on_time_while_a_power_probe_is_pending():
    """Code review r3 item 1: the checker (real helper thread) finishes 0.2 s after the commit, well inside a 1.5 s
    active deadline, while a power probe started meanwhile takes 4 s. The record is judged by the check's own completion
    time on the shared monotonic clock, so it passes and the run is complete."""
    calls = []

    def slow_power():                                   # the cell-opening sample is quick; the next one stalls 4 s
        calls.append(time.monotonic())
        if len(calls) > 1:
            time.sleep(4.0)
        return True, "AC Power"

    def check(job, res, data):
        time.sleep(0.2)
        return []

    d = D.Dispatcher([("c", jobs("c", [1]))], 1, barriers=True, deadline=1.5, clock=time.monotonic,
                     runner=_RealRunner(), check=check, power=slow_power, sleep=time.sleep, log=lambda e: None,
                     power_every=0.1, tick=0.05, power_timeout=10.0, read=lambda f: f.encode())
    d.last_power = time.monotonic()
    out = d.run()
    assert len(calls) == 2, calls                       # the stalled probe ran during the check
    assert [r["status"] for r in out["records"]] == ["pass"], out["records"]
    assert out["complete"]


def test_an_idle_worker_exit_closes_dispatch_and_is_logged_without_crashing():
    """Code review r3 item 2: a worker that exits with no game in flight is a run-level worker failure: dispatch
    closes, the exit is logged with its message, and the game already in flight on another worker is still checked."""
    log = []
    sim = Sim({1: 1.0})

    class ExitSim(Sim):
        pass

    exits = [(1, D.Result(False, error="worker 1 exited (code 1)"))]
    orig_poll = sim.poll

    def poll():
        out = orig_poll()
        if exits and sim.started:
            out = exits[:] + out
            exits.clear()
        return out

    sim.poll = poll
    d = disp(sim, [("c", jobs("c", [1]))], 2, log=log)     # worker 1 never gets a game
    d.idle = []                                 # run() resets it; the exit must not raise KeyError
    out = d.run()
    assert out["closed"] == "worker_exit"
    assert any(e.get("event") == "worker_exit" and e.get("worker") == 1 for e in log)
    assert not out["complete"] or all(r["status"] == "pass" for r in out["records"])


def test_f8_refuses_an_amended_config_shadow_run_from_another_head():
    """Code review r3 item 3 (coordinator decision, fix brief r2): after an F5 change of D or an F3 exclusion, F8 needs
    the F6 shadow run at the amended head itself, not only matching LD bytes and config."""
    smoke, shadow, arch = f8_inputs()
    smoke["ld"] = [{"draws": 8}] * 36
    shadow["ld"] = [{"draws": 8, "mode": "shadow"}]
    shadow["manifest"]["head"] = "OTHER"
    doc = D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 8})
    assert doc["status"] == "INVALID" and any("head" in f for f in doc["failures"]), doc["failures"]
    shadow["manifest"]["head"] = "H"
    assert D.f8_receipt(smoke, shadow, arch, head="H", ld={"draws": 8})["status"] == "PASS"
    smoke2, shadow2, _ = f8_inputs()
    shadow2["manifest"]["head"] = "OTHER"                 # the frozen default config keeps the identity-pin rule
    assert D.f8_receipt(smoke2, shadow2, arch, head="H", ld={"draws": 16})["status"] == "PASS"


# ------------------------------------------------------------------------------------------------ code review r4
def test_f5_accepts_a_valid_first_largest_fallback_at_both_draw_counts():
    """Code review r4 item 1: F5's rule check reads the captured row's `offered_disc`, so the correct unranked
    fallback passes at the capture's D = 16 and on both D = 8 repeats."""
    row = {"u": 120.0, "level": "first_largest", "chosen": [0, 1], "evals": 0, "cands": [[[0, 1], None]],
           "offered_disc": [[0], [0, 1], [1, 2]]}
    doc = {"row": row, "draws": 16}
    res = {k: row[k] for k in D.F5_FIELDS}
    assert D.f5_result_failures(doc, 16, [res]) == []
    assert D.f5_result_failures(doc, 8, [res, dict(res)]) == []
    wrong = {**res, "chosen": [1, 2], "cands": [[[1, 2], None]]}
    assert D.f5_result_failures(doc, 16, [wrong])


EXIT_AFTER_ONE = """
import json, sys, time
line = sys.stdin.readline()
t0 = time.monotonic(); t1 = time.monotonic()
print(json.dumps({"ok": True, "file": "f1", "t0": t0, "t1": t1, "seconds": 0.0, "t_commit": t1}), flush=True)
sys.exit(41)
"""


def test_a_worker_that_exits_during_the_next_cells_power_probe_closes_dispatch(tmp_path):
    """Code review r4 item 2: a real worker serves one game and exits (code 41) while the next cell's opening power
    probe runs; the next submission meets a closed pipe. Dispatch closes as `worker_exit` with the cause logged; the
    unplayed game stays missing (stop 8 in the standalone report); nothing raises."""
    script = tmp_path / "w.py"
    script.write_text(EXIT_AFTER_ONE)
    runner = D.ProcessRunner(1, tmp_path / "out", {}, cmd=[sys.executable, "-u", str(script)])
    n = []

    def power():
        n.append(1)
        if len(n) == 2:                                  # the second cell's opening sample: the worker exits meanwhile
            time.sleep(0.8)
        return True, "AC Power"

    log = []
    d = D.Dispatcher([("a", jobs("a", [1])), ("b", jobs("b", [2]))], 1, barriers=True, deadline=None,
                     clock=time.monotonic, runner=runner, check=lambda j, r, b: [], power=power, sleep=time.sleep,
                     log=log.append, power_every=60.0, tick=0.02, read=lambda f: b"x")
    try:
        out = d.run()
    finally:
        runner.close()
    assert out["closed"] == "worker_exit" and not out["complete"], out
    assert [r["deal"] for r in out["records"]] == [1]
    assert any(e.get("event") == "worker_exit" for e in log)


def test_a_worker_that_exits_at_startup_closes_dispatch(tmp_path):
    """Code review r4 item 2: a worker that exits before its first game (code 41) closes dispatch as `worker_exit`."""
    script = tmp_path / "w.py"
    script.write_text("import sys\nsys.exit(41)\n")
    runner = D.ProcessRunner(1, tmp_path / "out", {}, cmd=[sys.executable, "-u", str(script)])
    time.sleep(0.5)
    d = D.Dispatcher([("a", jobs("a", [1]))], 1, barriers=True, deadline=None, clock=time.monotonic, runner=runner,
                     check=lambda j, r, b: [], power=lambda: (True, "AC Power"), sleep=time.sleep, log=lambda e: None,
                     power_every=60.0, tick=0.02, read=lambda f: b"x")
    try:
        out = d.run()
    finally:
        runner.close()
    assert out["closed"] == "worker_exit" and not out["complete"], out
