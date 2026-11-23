"""Round 31 dispatcher (scripts/round31_dispatch.py; round31_plan.md v3 section 4, F8; amendment A1 items 2 and 4).

The scheduler runs on a simulated clock with a fake runner: games take a set number of active seconds, a pause stops
them, `terminate` kills what is in flight. The process runner's signals run on real stand-in worker processes (no
game)."""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round31_dispatch as D  # noqa: E402


class Sim:
    """Clock, runner and power probe on one simulated timeline. `dur[deal]`: active seconds a game takes;
    `off`: [(t0, t1)] power-off intervals (the Mac on battery)."""

    def __init__(self, dur: dict[int, float], off=()):
        self.t, self.dur, self.off = 0.0, dur, list(off)
        self.running: dict[int, list] = {}        # worker -> [job, start, done active seconds]
        self.paused = False
        self.started, self.terminated, self.pause_calls = [], [], []

    def clock(self) -> float:
        return self.t

    def sleep(self, s: float) -> None:
        for w, r in self.running.items():
            if not self.paused:
                r[2] += s
        self.t += s

    def power(self) -> bool:
        return not any(a <= self.t < b for a, b in self.off)

    def start(self, w, job):
        self.started.append((self.t, w, job.deal, job.cell))
        self.running[w] = [job, self.t, 0.0]

    def poll(self):
        out = []
        for w, (job, t0, done) in list(self.running.items()):
            if done >= self.dur[job.deal]:
                del self.running[w]
                out.append((w, D.Result(True, f"f{job.deal}", t0, self.t, done)))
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


def jobs(cell: str, deals) -> list[D.Job]:
    return [D.Job(1, d, cell, D.ACT) for d in deals]


def disp(sim, cells, workers, barriers=True, deadline=None, fail=(), log=None):
    return D.Dispatcher(cells, workers, barriers=barriers, deadline=deadline, clock=sim.clock, runner=sim,
                        check=lambda j, r: [f"bad {j.deal}"] if j.deal in fail else [], power=sim.power,
                        sleep=sim.sleep, log=(log.append if log is not None else lambda e: None), power_every=1.0,
                        tick=1.0)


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
    assert 100 <= out["active_seconds"] <= 102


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
        recs.append({"copy": int(a[9]), "deal": d, "status": "fail" if i == 2 else "pass", "file": str(f)})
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
                     check=lambda j, r: [], power=sim.power, sleep=sim.sleep, log=lambda e: None, power_every=1.0,
                     tick=1.0, on_record=recs.append)
    out = d.run()
    assert [(r["deal"], r["status"]) for r in out["records"]] == [(1, "pass")]
    assert out["closed"] == "deadline" and recs == out["records"]


def test_a_checker_exception_is_a_failed_game_and_closes_dispatch():
    """A checker that cannot read a record fails that record (the run is not lost; on_record ledgers it)."""
    sim = Sim({1: 10, 2: 10, 3: 10})
    recs = []

    def check(j, r):
        if j.deal == 1:
            raise KeyError("lh_log")
        return []
    out = D.Dispatcher([("c", jobs("c", [1, 2, 3]))], 1, barriers=True, deadline=None, clock=sim.clock, runner=sim,
                       check=check, power=sim.power, sleep=sim.sleep, log=lambda e: None, power_every=1.0, tick=1.0,
                       on_record=recs.append).run()
    assert out["closed"] == "failure" and [s[2] for s in sim.started] == [1]
    assert out["records"][0]["status"] == "fail" and "checker error KeyError" in out["records"][0]["failures"][0]
    assert recs == out["records"]


def test_host_pins_and_admission_on_this_host():
    """F7 on the host running the tests (the pinned official wheel for its platform passes, the other platform is
    refused), and route P admits every job of every mode in its own arm only (a shadow game is refused in the LD arm)."""
    import json
    import os
    import platform as pf
    import rust_scripted_shop as rss
    here, other = ("mac", "linux") if pf.system() == "Darwin" else ("linux", "mac")
    assert D.host_failures(here) == []
    assert D.host_failures(other)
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
