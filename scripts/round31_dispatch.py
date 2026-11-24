"""Round 31 dispatcher and launcher (round31_plan.md v3 sections 3 F5-F8 and 4; amendment A1 items 2 and 4; code
review r1).

**The scheduler (`Dispatcher`, pure).** Games run on W persistent workers, one game per worker at a time. A worker is
released for its next game only after its last record passes the per-game checker (stops and F3(c) coverage in every
mode). Pilot: cells open in order and the next cell opens only after every game of the current one finished and passed
(cell barriers; the screen checks are the first cell). Smoke and shadow: one block in list order, no barriers (A1 item
2). A checker failure, or a worker error, closes dispatch for every worker; a worker error is stop 9 when it is an
information-leak or isolation assert (`STOP9_ERRORS`) or the scorer's `ScoreGuardError`, else stop 8, and the ledger
records the stop.

**The deadline.** Active seconds from the first game, pauses excluded. Every wait is bounded by the time left, and the
deadline is checked before every dispatch. A record's read and check and every power probe run in a helper call
(`Call`); the dispatcher waits on it in slices of active time left, sampling and applying power on schedule meanwhile
(code review r2 item 3), so at expiry the in-flight games are terminated even while a check or a probe runs. A record
committed or checked after the deadline (in active seconds) is "late", never "pass", so it cannot complete the run.

**Power.** Each cell opening takes one gating sample, applied before any of its games starts; a periodic probe follows.
While the probe says the host may not run (Mac on battery), every worker is stopped (SIGSTOP); the interval is stamped
when the signal is sent, on the same monotonic clock as the games' play windows. A probe that errs or has not answered
within `POWER_TIMEOUT` reads as no AC (fail closed); `pmset` itself runs under `PMSET_TIMEOUT`. A game's active
worker-seconds are its window less its overlap with pause intervals. F5 times each invocation in a supervised worker
(`supervised`).

**Records.** A worker plays one game with `rust_shop_panel.run_job` into `OUT/partial/<agent>_<deal>/`, then moves the
finished line to `OUT/ckpt/` and reports its commit time; a killed game leaves only its partial folder. `ledger.jsonl`
holds one line per finished, failed, late or terminated game, with the sha256 of the bytes the checker parsed;
`accepted(OUT)` is the only reader for rechecks, F8 and merge (files by name under `OUT/ckpt/`, hashes verified). A
record's arm comes from its file name (`load_record`). `OUT/manifest.json` binds the head, the pinned lists, the arm,
the worker count, every record, the pauses, the power log, the closure and F8's receipt.

**Launch gates.** F8 and Stage P on the Mac at W = 12, the pilot with the 8.0 h cap. A Linux smoke or pilot refuses to
launch (plan section 4, Machine; code review r2 item 5): a Linux launch path is built only when a later frozen amendment
specifies it. The shadow (F6) and F5 may run on Linux. The pilot runs only with F8's PASS receipt (`f8`) bound to this
head, LD config, platform, workers and the smoke and shadow outputs, and with every smoke and shadow record accepted.

Usage:
  python scripts/round31_dispatch.py run {shadow,smoke,pilot} --out OUT --platform {mac,linux} [--workers 12]
      [--hours 8.0] [--smoke-out SMOKE_OUT] [--shadow-out SHADOW_OUT]
      [--f8-receipt RECEIPT --f8-receipt-sha256 SHA]    # pilot: F8's PASS receipt; Mac W = 12, 8.0 h; smoke and
                                                          # pilot on the Mac only
  python scripts/round31_dispatch.py merge OUT        # OUT/panel/: one panel for ao_check.py and finalize_panel.py
  python scripts/round31_dispatch.py f8 --smoke-out SMOKE_OUT --shadow-out SHADOW_OUT --out RECEIPT   # F8's receipt
  python scripts/round31_dispatch.py f5 SHADOW_OUT/captures --out FILE --platform mac [--draws 16|8]   # F5 timings
      (at the capture's own D: equal to the shadow row; at the fallback D: correct and repeated)
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ACT, SHADOW = "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4"
LIST_DIR = ROOT / "notes" / "decisions" / "rust_port" / "round31" / "lists"
PILOT_HOURS = 8.0
MAC_WORKERS = 12                  # F8 and Stage P on the Mac (plan F8, section 4; amendment A1 item 2)
F8_TOOL = "round31_dispatch f8"
F8_F, F8_S, F8_SLOTS, F8_SCREEN_H, F8_START_H = 1.42, 155686.0, 43200.0, 0.25, 7.0   # plan F8: R = f r S / 43,200 + 0.25
CAPTURE_BASE = "ROUND31_CAPTURE_BASE"
F5_N, F5_LIMIT = 100, 10.0
D_SHADOW = 16                     # ld_rule.D at the shadow run: a capture written before captures recorded their D
TICK = 2.0
POWER_EVERY = 30.0
POWER_TIMEOUT = 20.0
PMSET_TIMEOUT = 10.0
WORKER_THREADS = 1
FROZEN_DRAWS = 16                         # plan section 2 action item 4; another D is an F5 amendment
FRESH_SHADOW = ("an F5 change of D or any F3 exclusion needs a fresh F6 shadow run at the amended head and LD config "
                "before F8 (code review r2 item 6)")


@dataclasses.dataclass(frozen=True)
class Job:
    copy: int
    deal: int
    cell: str
    arm: str

    @property
    def agent(self) -> str:
        return f"shop13c_s{self.copy}+ov2"

    @property
    def key(self) -> tuple[int, int]:
        return (self.copy, self.deal)


@dataclasses.dataclass
class Result:
    ok: bool
    file: str | None = None
    t0: float = 0.0                       # play window on time.monotonic()
    t1: float = 0.0
    seconds: float = 0.0                  # run_job's own per-game seconds (perf_counter)
    error: str = ""
    t_commit: float | None = None         # when the worker published the line into ckpt/ (time.monotonic())


def overlap(pauses: list[list], a: float, b: float, now: float) -> float:
    """Seconds of [a, b] covered by pause intervals ([start, end or None (still open: up to now)])."""
    tot = 0.0
    for p0, p1 in pauses:
        p1 = now if p1 is None else p1
        tot += max(0.0, min(b, p1) - max(a, p0))
    return tot


class Call:
    """fn() in a daemon helper thread (abandoned, never joined, when the dispatcher stops waiting): `wait(seconds)` ->
    done, `result()` -> fn's value or its exception re-raised."""

    def __init__(self, fn: Callable[[], Any], clock: Callable[[], float] = time.monotonic) -> None:
        self.done, self.value, self.error, self.t_done = threading.Event(), None, None, None

        def run() -> None:
            try:
                self.value = fn()
            except BaseException as e:  # noqa: BLE001 (re-raised by result())
                self.error = e
            finally:
                self.t_done = clock()                       # completion time on the dispatcher's clock
                self.done.set()
        threading.Thread(target=run, daemon=True).start()

    def wait(self, seconds: float) -> bool:
        return self.done.wait(max(0.0, seconds))

    def result(self) -> Any:
        if self.error is not None:
            raise self.error
        return self.value


def power_sample(p: Callable[[], Any]) -> tuple[bool, str]:
    """One power probe: (may run, the sample's text). A probe may return a bool or (bool, text)."""
    x = p()
    return (bool(x[0]), str(x[1])) if isinstance(x, tuple) else (bool(x), "")


class Dispatcher:
    """The pure scheduler: `clock()` a monotonic float, `runner` (start / poll / pause / resume / terminate), `check(job,
    result, data) -> [failures]` on the record's bytes `data` (`read(file)`), `power() -> (may run, sample)`,
    `sleep(s)`, `log(dict)` (the power and cell log), `call(fn)` (a helper call with `wait(seconds) -> done` and
    `result()`, for every probe and check)."""

    def __init__(self, cells: list[tuple[str, list[Job]]], workers: int, *, barriers: bool, deadline: float | None,
                 clock: Callable[[], float], runner, check: Callable[[Job, Result, bytes], list[str]],
                 power: Callable[[], Any], sleep: Callable[[float], None], log: Callable[[dict], None] = lambda e: None,
                 power_every: float = POWER_EVERY, tick: float = TICK,
                 on_record: Callable[[dict], None] = lambda r: None,
                 read: Callable[[str], bytes] = lambda f: Path(f).read_bytes(),
                 call: Callable[[Callable[[], Any]], Any] = Call, power_timeout: float = POWER_TIMEOUT) -> None:
        self.cells = [(name, list(jobs)) for name, jobs in cells]
        if not barriers:
            self.cells = [("block", [j for _, jobs in self.cells for j in jobs])]
        self.workers, self.barriers, self.deadline = int(workers), barriers, deadline
        self.clock, self.runner, self.check, self.power, self.sleep, self.log = clock, runner, check, power, sleep, log
        self.power_every, self.tick, self.on_record, self.read = power_every, tick, on_record, read
        self.call = (lambda fn: Call(fn, clock)) if call is Call else call
        self.power_timeout = power_timeout
        self.records: list[dict] = []
        self.pauses: list[list] = []
        self.closed = ""
        self.cell_i = 0
        self.t_start: float | None = None
        self.paused = False
        self.inflight: dict[int, tuple[Job, float]] = {}

    def active(self, now: float) -> float:
        """Active seconds since the first game started, pauses excluded."""
        return self.active_at(now, now)

    def active_at(self, t: float, now: float) -> float:
        """Active seconds from the first game to time `t` (pauses excluded, an open pause up to `now`)."""
        if self.t_start is None:
            return 0.0
        return (t - self.t_start) - overlap(self.pauses, self.t_start, t, now)

    def left(self) -> float | None:
        """Active seconds left before the hard deadline (None without one, or before the first game)."""
        if self.deadline is None or self.t_start is None:
            return None
        return self.deadline - self.active(self.clock())

    def expired(self) -> bool:
        x = self.left()
        return x is not None and x <= 0

    def _cell_done(self, i: int) -> bool:
        keys = {j.key for j in self.cells[i][1]}
        mine = [r for r in self.records if (r["copy"], r["deal"]) in keys]
        return len(mine) == len(keys) and all(r["status"] == "pass" for r in mine)

    def _gate(self, ok: bool) -> None:
        """Apply one power sample: stop or continue every worker, the interval stamped when the signal is sent."""
        if not ok and not self.paused:
            self.runner.pause()
            t = self.clock()
            self.pauses.append([t, None])
            self.paused = True
            self.log({"event": "pause", "t": t})
        elif ok and self.paused:
            self.runner.resume()
            t = self.clock()
            self.pauses[-1][1] = t
            self.paused = False
            self.log({"event": "resume", "t": t})

    def _expire(self) -> None:
        """The hard deadline: close dispatch and terminate every in-flight game (recorded as terminated)."""
        self.closed = self.closed or "deadline"
        if self.inflight:
            self.runner.terminate()
            for w, (job, t) in sorted(self.inflight.items()):
                self._record(self._rec(job, w, t, None, "terminated", []))
            self.inflight.clear()
        self.log({"event": "close", "why": "deadline", "t": self.clock()})

    def _wait(self, h, cap: float | None = None, gate: bool = True) -> bool:
        """Wait for a helper call in slices of the active time left (and of `cap` wall seconds), sampling and applying
        power on schedule between slices when `gate`; False when the deadline or the cap came first."""
        t0 = self.clock()
        while True:
            left = self.left()
            s = self.tick if left is None or self.paused else max(0.0, min(self.tick, left))
            if cap is not None:
                s = min(s, max(0.0, t0 + cap - self.clock()))
            if h.wait(s):
                return True
            if self.expired() or (cap is not None and self.clock() - t0 >= cap):
                return False
            if gate and self.clock() - self.last_power >= self.power_every:
                self._sample()

    def _sample(self) -> tuple[bool, str] | None:
        """One power sample in a helper call, applied at once. A probe that errs or has not answered within
        `power_timeout` reads as no AC (fail closed). None when the deadline expired while it ran."""
        h = self.call(self.power)
        if self._wait(h, self.power_timeout, gate=False):
            try:
                ok, sample = power_sample(h.result)
            except Exception as e:  # noqa: BLE001
                ok, sample = False, f"power probe error {type(e).__name__}: {e}"
        elif self.expired():
            return None
        else:
            ok, sample = False, f"power probe stalled over {self.power_timeout} s"
        self.last_power = self.clock()
        self._gate(ok)
        return ok, sample

    def _record(self, r: dict) -> None:
        self.records.append(r)
        self.on_record(r)

    def _finish(self, w: int, res: Result) -> bool:
        """Check one finished game; False when the deadline expired during its check (the caller stops)."""
        job, t = self.inflight.pop(w)
        extra: dict = {}
        if not res.ok:
            fails, status = [f"{job.agent} deal {job.deal}: {res.error}"], "fail"
        else:
            def read_check() -> tuple[str, list[str]]:
                data = self.read(res.file)
                return hashlib.sha256(data).hexdigest(), self.check(job, res, data)
            h = self.call(read_check)
            fails = None
            if self._wait(h) or h.wait(0):                  # a check that finished during a pending probe still counts
                try:
                    extra["sha256"], fails = h.result()
                except Exception as e:  # noqa: BLE001 (a checker that cannot read a record fails that record)
                    fails = [f"{job.agent} deal {job.deal}: checker error {type(e).__name__}: {e}"[:2000]]
            now = self.clock()
            t_done = getattr(h, "t_done", None) if fails is not None else None   # code review r3 item 1
            t_done = now if t_done is None else t_done
            extra.update(t_commit=res.t_commit, t_checked=t_done)
            if fails is None:
                status, fails = "late", ["the deadline expired during the check"]
            elif fails:
                status = "fail"
            elif self.deadline is not None and (res.t_commit is None or
                                                self.active_at(res.t_commit, now) > self.deadline or
                                                self.active_at(t_done, now) > self.deadline):
                status, fails = "late", ["committed or checked after the deadline"]
            else:
                status = "pass"
        r = self._rec(job, w, t, res, status, fails)
        r.update(extra)
        self._record(r)
        if status == "fail":
            self.closed = self.closed or "failure"
            self.log({"event": "close", "why": "failure", "game": list(job.key), "t": self.clock()})
        self.idle.append(w)
        if self.expired():
            self._expire()
            return False
        return True

    def _worker_exit(self, w: int, res: Result) -> None:
        """A worker that exited (or reported) with no game in flight: a run-level failure that closes dispatch. The
        games it never played are missing pairs, which the standalone report files under stop 8."""
        if w in self.idle:
            self.idle.remove(w)
        self.closed = self.closed or "worker_exit"
        self.log({"event": "worker_exit", "worker": w, "error": res.error, "t": self.clock()})

    def _open(self, i: int) -> list[Job]:
        """Open cell `i`: one gating power sample, applied before any of its games is dispatched."""
        ok, sample = self._sample() or (False, "the deadline expired during the probe")
        self.log({"event": "cell_open", "cell": self.cells[i][0], "t": self.clock(), "power": ok, "sample": sample})
        return list(self.cells[i][1])

    def run(self) -> dict:
        self.idle = list(range(self.workers))
        self.last_power = self.clock()
        queue = self._open(0)
        while True:
            if self.clock() - self.last_power >= self.power_every:
                self._sample()
            stop = False
            for w, res in self.runner.poll():          # records that finished are checked before any cutoff
                if w not in self.inflight:                 # a worker that exits with no game (code review r3 item 2)
                    self._worker_exit(w, res)
                    continue
                if not self._finish(w, res):
                    stop = True
                    break
            if stop:
                break
            if self.expired():
                self._expire()
                break
            if not self.closed and not self.paused:
                if not queue and not any(j.cell == self.cells[self.cell_i][0] for j, _ in self.inflight.values()) and \
                        self.cell_i + 1 < len(self.cells) and self._cell_done(self.cell_i):
                    self.cell_i += 1
                    queue = self._open(self.cell_i)
                while queue and self.idle and not self.paused and not self.expired():
                    w = self.idle.pop(0)
                    job = queue.pop(0)
                    t = self.clock()
                    if self.t_start is None:
                        self.t_start = t
                    try:
                        self.runner.start(w, job)
                    except OSError as e:               # a closed worker pipe at submission (code review r4 item 2)
                        queue.insert(0, job)
                        self._worker_exit(w, Result(False, error=f"worker {w} pipe closed at submission: {e}"))
                        break
                    self.inflight[w] = (job, t)
            if not self.inflight and (self.closed or (not queue and self.cell_i + 1 >= len(self.cells))):
                break
            if not self.inflight and not queue and not self.paused and not self._cell_done(self.cell_i):
                break                                       # nothing left to run: a closed or failed cell
            left = self.left()
            self.sleep(self.tick if left is None or self.paused else max(0.0, min(self.tick, left)))
        if self.paused:
            self.pauses[-1][1] = self.clock()
        complete = all(self._cell_done(i) for i in range(len(self.cells)))
        return {"closed": self.closed or ("complete" if complete else "incomplete"), "complete": complete,
                "active_seconds": self.active(self.clock()), "records": self.records, "pauses": self.pauses}

    def _rec(self, job: Job, w: int, t: float, res: Result | None, status: str, fails: list[str]) -> dict:
        now = self.clock()
        out = {"copy": job.copy, "deal": job.deal, "cell": job.cell, "arm": job.arm, "worker": w, "dispatched": t,
               "status": status, "failures": fails}
        if res is not None and res.ok:
            out.update(file=res.file, t0=res.t0, t1=res.t1, seconds=res.seconds,
                       active=(res.t1 - res.t0) - overlap(self.pauses, res.t0, res.t1, now))
        elif res is not None:
            out["error"] = res.error
            out["stop"] = stop_of_error(res.error)
        if status == "fail" and "stop" not in out:
            out["stop"] = min((int(m.split(":")[0].split()[1]) for m in fails if m.startswith("stop ")), default=2)
        return out


# ------------------------------------------------------------------------------------------------ lists and admission
def read_list(name: str) -> list[tuple[str, int]]:
    return [(a, int(d)) for a, d in (x.split() for x in (LIST_DIR / f"{name}.txt").read_text().splitlines())]


def mode_lists(mode: str) -> list[str]:
    import round31_lists as R
    if mode == "shadow":
        return ["shadow"]
    if mode == "smoke":
        return ["smoke"]
    return ["screen"] + [f"pilot_{i:02d}_{c[0]}" for i, c in enumerate(R.CELLS, 1)]


def admission(names: list[str]) -> dict:
    """Route P's admission over the pinned lists (refuses a list whose bytes are not the pinned sha256)."""
    import rust_scripted_shop as rss
    docs = []
    for n in names:
        raw = (LIST_DIR / f"{n}.txt").read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if rss.ROUND31_LIST_SHA256.get(n) != sha:
            raise SystemExit(f"list {n}: sha256 {sha[:12]} is not the pinned {str(rss.ROUND31_LIST_SHA256.get(n))[:12]}")
        docs.append({"name": n, "sha256": sha, "pairs": [list(p) for p in read_list(n)]})
    return {"route": "P", "lists": docs}


def cells_for(mode: str) -> list[tuple[str, list[Job]]]:
    import rust_scripted_shop as rss
    out = []
    for n in mode_lists(mode):
        arm = rss.round31_list_arm(n)
        out.append((n, [Job(int(a.split("_s")[1].split("+")[0]), d, n, arm) for a, d in read_list(n)]))
    return out


# ------------------------------------------------------------------------------------------------ the worker
def worker_main(out: str) -> int:
    """One persistent worker: a JSON job per stdin line, a JSON result per stdout line."""
    from dataclasses import asdict
    import machine
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    machine.cap_torch_threads(WORKER_THREADS)
    win: dict[str, float] = {}
    play = rss.play_seed

    def timed(*a, **kw):
        win["t0"] = time.monotonic()
        try:
            return play(*a, **kw)
        finally:
            win["t1"] = time.monotonic()
    rss.play_seed = timed
    th = asdict(rss.THRESHOLDS)
    for line in sys.stdin:
        j = json.loads(line)
        part = Path(out) / "partial" / f"{j['agent']}_{j['deal']}"
        if os.environ.get(CAPTURE_BASE):              # the shadow: F5's captured states, per copy
            os.environ["LD_CAPTURE_DIR"] = str(Path(os.environ[CAPTURE_BASE]) / j["agent"])
        try:
            if part.exists():
                raise RuntimeError(f"{part} exists: a game is never replayed into a used partial folder")
            rsp.run_job((j["agent"], j["arm"], 1, (int(j["deal"]),), th), ckpt=str(part), tag=f"_{j['deal']}")
            f = part / f"{j['agent']}_{j['arm']}_{j['deal']}.jsonl"
            dest = Path(out) / "ckpt" / f.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            os.replace(f, dest)
            t_commit = time.monotonic()
            rec = json.loads(dest.read_text())
            res = Result(True, str(dest), win["t0"], win["t1"], float(rec["seconds"]), t_commit=t_commit)
        except BaseException as e:  # noqa: BLE001 (any failure, a refusal's SystemExit included, is a failed game)
            res = Result(False, error=f"{type(e).__name__}: {e}"[:2000])
        sys.stdout.write(json.dumps(dataclasses.asdict(res)) + "\n")
        sys.stdout.flush()
    return 0


class ProcessRunner:
    """W worker processes, each in its own process group (SIGSTOP / SIGCONT / SIGKILL reach its whole tree)."""

    def __init__(self, workers: int, out: Path, env: dict[str, str], cmd: list[str] | None = None,
                 parse: Callable[[dict], Any] = lambda d: Result(**d)) -> None:
        import selectors
        self.parse = parse
        self.sel = selectors.DefaultSelector()
        self.procs, self.buf = [], {}
        for w in range(workers):
            e = {**os.environ, **env, "BALATRO_CRASH_DIR": str(out / "crash" / f"w{w:02d}")}
            Path(e["BALATRO_CRASH_DIR"]).mkdir(parents=True, exist_ok=True)
            p = subprocess.Popen(cmd or [sys.executable, "-u", __file__, "worker", "--out", str(out)], stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, text=True, env=e, cwd=ROOT, start_new_session=True)
            self.procs.append(p)
            self.buf[w] = ""
            self.sel.register(p.stdout, 1, w)

    def start(self, w: int, job: Job) -> None:
        self.send(w, {"agent": job.agent, "arm": job.arm, "deal": job.deal})

    def send(self, w: int, payload: dict) -> None:
        p = self.procs[w]
        p.stdin.write(json.dumps(payload) + "\n")
        p.stdin.flush()

    def poll(self) -> list[tuple[int, Result]]:
        out = []
        for key, _ in self.sel.select(timeout=0):
            w = key.data
            line = key.fileobj.readline()
            if not line:
                out.append((w, Result(False, error=f"worker {w} exited (code {self.procs[w].poll()})")))
                self.sel.unregister(key.fileobj)
                continue
            out.append((w, self.parse(json.loads(line))))
        return out

    def _signal(self, sig) -> None:
        for p in self.procs:
            if p.poll() is None:
                try:
                    os.killpg(p.pid, sig)
                except (ProcessLookupError, PermissionError):   # macOS: EPERM for a group whose leader exited
                    pass

    def pause(self) -> None:
        self._signal(signal.SIGSTOP)

    def resume(self) -> None:
        self._signal(signal.SIGCONT)

    def terminate(self) -> None:
        self._signal(signal.SIGCONT)
        self._signal(signal.SIGKILL)

    def close(self) -> None:
        self._signal(signal.SIGCONT)                       # a worker stopped by the power gate cannot exit (code review r3)
        for p in self.procs:
            try:
                p.stdin.close()                            # an exited worker's pipe may be broken
            except OSError:
                pass
        for p in self.procs:
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(p.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):   # macOS: EPERM for a group whose leader exited
                    pass


# ------------------------------------------------------------------------------------------------ power and pins
def pmset_line() -> str:
    """`pmset -g batt`, or "" (not on AC) when it errs or does not answer within PMSET_TIMEOUT."""
    try:
        return subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True,
                              timeout=PMSET_TIMEOUT).stdout.strip()
    except (subprocess.TimeoutExpired, OSError):
        return ""


def power_probe(platform: str) -> Callable[[], tuple[bool, str]]:
    """The project's power gate: the Mac runs only on AC (`pmset -g batt`); Linux always may."""
    if platform != "mac":
        return lambda: (True, "")

    def probe() -> tuple[bool, str]:
        line = pmset_line()
        return "AC Power" in line, line
    return probe


def host_failures(platform: str) -> list[str]:
    """F7: no score API in the engine, and the platform's pinned official wheel."""
    import round29_check as r29
    import rust_score as rs
    from balatro_wrappers import engine_provenance
    bad = []
    if rs.api_available():
        bad.append("rust_score.api_available() is True: not the official wheel")
    eng = engine_provenance()
    got = {k: eng.get(k) for k in ("version", "wheel", "wheel_sha256")}   # the fields a game identity records
    if not eng.get("official") or r29.canonical(got) != r29.canonical(r29.PLATFORM_ENGINES.get(platform)):
        bad.append(f"engine {eng} is not the pinned official {platform} wheel")
    return bad


def head() -> tuple[str, bool]:
    h = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    dirty = bool(subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], capture_output=True,
                                text=True, cwd=ROOT).stdout.strip())
    return h, dirty


# ------------------------------------------------------------------------------------------------ the checker gate
def game_checker(mode: str, smoke_out: str | None, shadow_out: str | None = None, platform: str | None = None):
    """The per-game gate: round31_check.game_check against the world record, stops and F3(c) coverage in every mode
    (gate_failures); pilot smoke pairs: stop 7 against the smoke record; pilot replays of shadow games: the F6 trace overlap."""
    import round30_check as r30
    import round31_check as C
    import round31_lists as R
    W, prov = r30.world()
    cls = R.classify(W)
    smoke = accepted(Path(smoke_out))[0] if smoke_out else {}
    shadow = accepted(Path(shadow_out))[0] if shadow_out and mode != "shadow" else {}
    if mode == "pilot":                               # every reference record, or a repeat or overlap would be skipped
        bad = reference_set_failures("smoke", smoke, [(int(a.split("_s")[1][0]), d) for a, d in read_list("smoke")]) + \
            reference_set_failures("shadow", shadow, [(int(a.split("_s")[1][0]), d) for a, d in read_list("shadow")])
        if bad:
            raise SystemExit("; ".join(bad))

    def check(job: Job, res: Result, data: bytes) -> list[str]:
        g = load_record(res.file, data)
        c = C.game_check(job.key, W[job.key], g, prov[job.key] == "fill", cls[job.key]["kind"],
                         "shadow" if mode == "shadow" else "pilot", platform=platform)
        return gate_failures(c, mode) + reference_failures(job, g, smoke, shadow)
    return check


def reference_failures(job: Job, g: dict, smoke: dict, shadow: dict) -> list[str]:
    """A pilot game against its reference records, each line under its stop: the smoke repeat ("stop 7: ...") and the
    F6 trace overlap ("stop 2: ...")."""
    import round31_check as C
    lab = f"copy {job.copy} deal {job.deal}"
    out = [f"stop 7: {m}" for m in C.repeat_failures(f"{lab} smoke", smoke[job.key], g)] if job.key in smoke else []
    if job.key in shadow:
        out += [f"stop 2: {m}" for m in C.overlap_failures(f"{lab} shadow", shadow[job.key], g)]
    return out


def gate_failures(c: dict, mode: str) -> list[str]:
    """A game's per-game gate failures in every mode (shadow, smoke, pilot): its stops ("stop N: ...") and its F3(c)
    coverage ("coverage: ...")."""
    return [f"stop {n}: {m}" for n, msgs in c["stops"].items() for m in msgs] + [f"coverage: {m}" for m in c["coverage"]]


#: stop 9 (plan section 4): the information-leak and isolation asserts, by the text a worker reports for them (LD's
#: leak assert, the play loop's isolation asserts around every rule, LHF's live H2 board check, a seed-span overrun).
#: Every other crash, refusal or assert (LD's offered-discard assert included) is stop 8.
STOP9_ERRORS = ("LDLeak: LD information leak", "changed the live game or a generator", "changed the game or a generator",
                "LHF live H2", "preview seeds in one decision")


def stop_of_error(err: str) -> int:
    """The validity stop a failed game's worker error is: 9 for an information-leak or isolation assert or the pinned
    scorer's typed live-game guard (`ScoreGuardError`, when enabled), else 8."""
    if err.startswith("ScoreGuardError: "):
        return 9
    return 9 if err.startswith(("AssertionError: ", "LDLeak: ")) and any(m in err for m in STOP9_ERRORS) else 8


def reference_set_failures(name: str, games: dict, keys: list[tuple[int, int]]) -> list[str]:
    """The pilot's reference set (the checked smoke or shadow run) holds an accepted record for every listed game."""
    miss = [k for k in keys if k not in games]
    return [f"the {name} run has no accepted record for {len(miss)} of its {len(keys)} games ({miss[:3]})"] if miss else []


LINUX_REFUSED = ("a Linux {mode} refuses to launch: plan section 4, Machine (Sol r2 item 1) runs F8's smoke and Stage P "
                 "on the Mac at W = 12; a Linux launch path needs a later frozen amendment that specifies it")


def launch_shape_failures(mode: str, platform: str, workers: int, hours: float | None) -> list[str]:
    """F8 and Stage P launch on the Mac at W = 12, the pilot with the 8.0 h cap (plan F8, section 4); a Linux smoke or
    pilot refuses (`LINUX_REFUSED`). The shadow may run anywhere."""
    if mode == "shadow":
        return []
    if platform != "mac":
        return [LINUX_REFUSED.format(mode=mode)]
    bad = [] if workers == MAC_WORKERS else [f"the Mac {mode} runs at W = {MAC_WORKERS}, not {workers}"]
    if mode == "pilot" and hours != PILOT_HOURS:
        bad.append(f"the pilot's hard cap is {PILOT_HOURS} active hours, not {hours}")
    return bad


def finite(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def timing_failures(r: dict) -> list[str]:
    """A record's timing is complete: a finite play window and pause-corrected active seconds inside it."""
    t0, t1, a = r.get("t0"), r.get("t1"), r.get("active")
    if not all(finite(x) for x in (t0, t1, a)) or not (0 < a <= t1 - t0 + 1e-9):
        return [f"copy {r.get('copy')} deal {r.get('deal')}: incomplete timing (t0 {t0}, t1 {t1}, active {a})"]
    return []


def ledger_timing_failures(timing: dict, manifest: dict | None) -> list[str]:
    """The run's timing for F8 and the readouts (plan section 4, Timing; code review r2 item 4). `timing`: {(copy,
    deal): {"t0", "t1", "active"}} from the accepted ledger. The manifest's pause intervals are complete (a list of
    finite [start, end] pairs, in order, not overlapping); each accepted record's active seconds are its window less
    its overlap with those intervals; the accepted ledger's timing is the manifest's pass records, one to one."""
    m = manifest or {}
    pauses = m.get("pauses")
    if not isinstance(pauses, list) or not all(isinstance(p, list) and len(p) == 2 and finite(p[0]) and finite(p[1])
                                               and p[0] <= p[1] for p in pauses):
        return [f"the manifest's pause intervals are not complete [start, end] pairs ({pauses!r:.200})"]
    bad = ["the manifest's pause intervals overlap or are out of order"] if \
        any(b[0] < a[1] for a, b in zip(pauses, pauses[1:])) else []
    for (c, d), t in sorted(timing.items()):
        if f := timing_failures({"copy": c, "deal": d, **t}):
            bad += f
        elif abs(t["active"] - ((t["t1"] - t["t0"]) - overlap(pauses, t["t0"], t["t1"], t["t1"]))) > 1e-6:
            bad.append(f"copy {c} deal {d}: active {t['active']} is not its window less its pause overlap")
    man = {(int(r["copy"]), int(r["deal"])): {k: r.get(k) for k in ("t0", "t1", "active")}
           for r in m.get("records") or [] if r.get("status") == "pass"}
    if man != {k: {f: t.get(f) for f in ("t0", "t1", "active")} for k, t in timing.items()}:
        bad.append(f"the accepted ledger's timing ({len(timing)} records) is not the manifest's {len(man)} pass records")
    return bad


def f8_receipt(smoke: dict, shadow: dict, arch: dict, head: str, ld: dict) -> dict:
    """F8's reprice (plan F8, code review r1 item 6): r = the smoke's pause-corrected active worker-seconds over the
    archived seconds of the same 36 games; R = f r S / 43,200 + 0.25 with the frozen f = 1.42 and S = 155,686 s. The
    receipt is PASS only for the checked, complete 36-game smoke set (the manifest complete, every game accepted and
    passing the applicable pilot stops, its timing validated by `ledger_timing_failures`) at this head and LD config,
    on the Mac at W = 12, with the complete F6 shadow set checked, and R <= 7.0; STOP when R
    is above 7.0 ("adopt nothing"); INVALID on any failed input. `smoke`: {"manifest", "records" (accepted ledger
    records), "keys", "status" (round31_check on the smoke set), "ld" (each record's ld identity block)}; `shadow`:
    {"manifest", "keys", "accepted", "status" (round31_check shadow mode at this head's pins), "ld" (each record's ld
    block)}; `arch`: {(copy, deal): archived checkpoint seconds}. The shadow is checked at this head's pins and LD
    config, not at its own: a change of D or of the exclusions needs a fresh F6 shadow run (`FRESH_SHADOW`)."""
    m, bad = smoke["manifest"], []
    if m.get("mode") != "smoke" or not m.get("complete") or m.get("closed") != "complete":
        bad.append(f"the smoke run is not complete (mode {m.get('mode')}, closed {m.get('closed')})")
    if m.get("head") != head:
        bad.append(f"the smoke ran at {m.get('head')}, not this head {head}")
    if m.get("platform") != "mac":
        bad.append(LINUX_REFUSED.format(mode="smoke") + f" (the smoke ran on {m.get('platform')})")
    elif m.get("workers") != MAC_WORKERS:
        bad.append(f"the smoke ran at W = {m.get('workers')}, not {MAC_WORKERS}")
    recs = {(r["copy"], r["deal"]): r for r in smoke["records"] if r.get("status") == "pass"}
    if sorted(recs) != sorted(smoke["keys"]) or len(smoke["keys"]) != 36:
        bad.append(f"{len(recs)} accepted smoke records for the {len(smoke['keys'])} listed (36 required)")
    bad += ledger_timing_failures({k: {f: r.get(f) for f in ("t0", "t1", "active")} for k, r in recs.items()}, m)
    if smoke.get("status") != "PASS":
        bad.append(f"the smoke set fails the applicable pilot stops ({smoke.get('status')})")
    if any(x != ld for x in smoke.get("ld") or [None]):
        bad.append("a smoke record's LD config is not this head's")
    if m.get("worker_threads") != WORKER_THREADS:
        bad.append(f"the smoke ran with {m.get('worker_threads')} torch threads per worker, not {WORKER_THREADS}")
    sm = shadow["manifest"]
    if sm.get("mode") != "shadow" or not sm.get("complete") or sorted(shadow["accepted"]) != sorted(shadow["keys"]) \
            or shadow.get("status") != "PASS":
        bad.append(f"the F6 shadow set is not complete and passing at this head's pins and LD config "
                   f"({len(shadow['accepted'])} of {len(shadow['keys'])} accepted, {shadow.get('status')}); "
                   + FRESH_SHADOW)
    if any(x != {**ld, "mode": "shadow"} for x in shadow.get("ld") or [None]):
        bad.append("a shadow record's LD config is not this head's in shadow mode; " + FRESH_SHADOW)
    if (ld.get("draws") != FROZEN_DRAWS or ld.get("excluded_jokers")) and sm.get("head") != head:
        bad.append(f"the F6 shadow ran at {sm.get('head')}, not the amended head {head}; " + FRESH_SHADOW)
    if missing := [k for k in smoke["keys"] if k not in arch]:
        bad.append(f"no archived seconds for {missing[:3]}")
    act = sum(float(r["active"]) for r in recs.values()) if not bad else None
    den = sum(arch[k] for k in smoke["keys"]) if not bad else None
    r_ = act / den if not bad else None
    R = F8_F * r_ * F8_S / F8_SLOTS + F8_SCREEN_H if not bad else None
    status = "INVALID" if bad else ("PASS" if R <= F8_START_H else "STOP")
    return {"tool": F8_TOOL, "gate": "f8", "status": status, "failures": bad, "r": r_, "R": R,
            "active_worker_seconds": act, "archived_seconds": den, "f": F8_F, "S": F8_S, "start_gate_hours": F8_START_H,
            "binds": {"build_head": head, "ld": ld, "platform": m.get("platform"), "workers": m.get("workers"),
                      "pilot_hours": PILOT_HOURS}}


def pilot_gate_failures(raw: bytes, sha: str, head: str, ld: dict, platform: str, workers: int, hours: float | None,
                        smoke_sha: str, shadow_sha: str, smoke_ledger_sha: str | None,
                        shadow_ledger_sha: str | None) -> list[str]:
    """The pilot launcher's F8 gate: a PASS receipt whose bytes hash to the logged sha256, at this head and LD config,
    for these smoke and shadow outputs (their manifests' and ledgers' sha256), with a finite R at most 7.0 h and the
    bound 8.0 h cap, on the Mac with W = 12 (code review r2 item 4)."""
    if hashlib.sha256(raw).hexdigest() != sha:
        return ["the F8 receipt's bytes are not the logged sha256"]
    doc = json.loads(raw)
    b, bad = doc.get("binds") or {}, []
    if doc.get("tool") != F8_TOOL or doc.get("status") != "PASS":
        bad.append(f"the F8 receipt is not a PASS (tool {doc.get('tool')!r}, status {doc.get('status')!r})")
    for k, v in (("build_head", head), ("ld", ld), ("platform", platform), ("workers", workers),
                 ("smoke_manifest_sha256", smoke_sha), ("shadow_manifest_sha256", shadow_sha),
                 ("smoke_ledger_sha256", smoke_ledger_sha), ("shadow_ledger_sha256", shadow_ledger_sha),
                 ("pilot_hours", PILOT_HOURS)):
        if b.get(k) != v or v is None:
            bad.append(f"the F8 receipt binds {k} {b.get(k)!r}, this launch has {v!r}")
    if not finite(doc.get("R")) or doc["R"] > F8_START_H:
        bad.append(f"the F8 receipt's estimate R {doc.get('R')!r} is not a finite number at most {F8_START_H} h")
    bad += launch_shape_failures("pilot", platform, workers, hours)
    return bad


def load_record(file: str, data: bytes) -> dict:
    """A game record line as the gates read it: the JSON, with `arm` set from its file name (`<agent>_<arm>_<deal>.jsonl`,
    worker_main's name; run_job writes no arm into the line), refused when the name does not parse."""
    import rust_scripted_shop as rss
    g = json.loads(data)
    name = Path(file).name
    for arm in rss.ROUND31_ARMS:
        for k in (1, 2, 3):
            if name == f"shop13c_s{k}+ov2_{arm}_{int(g['row']['seed'])}.jsonl":
                g["arm"] = arm
                return g
    raise SystemExit(f"{file}: not a Round 31 record name for deal {g['row'].get('seed')}")


def accepted(out: Path) -> tuple[dict, dict]:
    """A run's games as its ledger accepted them (code review r1 item 4): ({(copy, deal): game} for every record with
    status "pass", its file re-read and verified against the sha256 the dispatcher took of the bytes it checked;
    {(copy, deal): {"stop", "error", "failures"}} for failed records). Other files under ckpt/ (a terminated job's
    published line) are diagnostics only. A changed or missing accepted file, or a game accepted twice, refuses."""
    games, failed = {}, {}
    led = Path(out) / "ledger.jsonl"
    if not led.exists():
        raise SystemExit(f"{led}: no ledger; a Round 31 run is read through its accepted ledger only")
    for line in led.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        key = (int(r["copy"]), int(r["deal"]))
        if r["status"] == "fail":
            failed[key] = {"stop": r.get("stop"), "error": r.get("error") or "; ".join(r.get("failures") or []),
                           "failures": list(r.get("failures") or [])}
        if r["status"] != "pass":
            continue
        f = Path(out) / "ckpt" / Path(r["file"]).name          # by name under this OUT (runs move between machines)
        data = f.read_bytes()
        if hashlib.sha256(data).hexdigest() != r.get("sha256"):
            raise SystemExit(f"{f}: sha256 is not the ledger's accepted {str(r.get('sha256'))[:12]}")
        if key in games:
            raise SystemExit(f"{led}: game {key} accepted twice")
        games[key] = load_record(str(f), data)
    return games, failed


def sha256_of(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def launch(mode: str, out: Path, platform: str, workers: int, hours: float | None, smoke_out: str | None,
           shadow_out: str | None = None, receipt: Path | None = None, receipt_sha: str | None = None) -> int:
    h, dirty = head()
    if dirty:
        raise SystemExit("the worktree has uncommitted changes: a Round 31 run plays a committed head only")
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty: every run gets a new --out")
    if bad := host_failures(platform):
        raise SystemExit("; ".join(bad))
    if bad := launch_shape_failures(mode, platform, workers, hours):
        raise SystemExit("; ".join(bad))
    if mode == "pilot":                                # F8's receipt gates Stage P (plan F8; code review r1 item 6)
        import ld_rule
        if not (smoke_out and shadow_out and receipt and receipt_sha):
            raise SystemExit("the pilot needs --smoke-out, --shadow-out, --f8-receipt and --f8-receipt-sha256")
        if bad := pilot_gate_failures(Path(receipt).read_bytes(), receipt_sha, h, ld_rule.config(True), platform,
                                      workers, hours, sha256_of(Path(smoke_out) / "manifest.json"),
                                      sha256_of(Path(shadow_out) / "manifest.json"),
                                      sha256_of(Path(smoke_out) / "ledger.jsonl"),
                                      sha256_of(Path(shadow_out) / "ledger.jsonl")):
            raise SystemExit("; ".join(bad))
    power = power_probe(platform)
    plog: list[dict] = []
    if platform == "mac":
        line = pmset_line()
        plog.append({"event": "launch_pmset", "pmset": line, "t": time.monotonic()})
        if "AC Power" not in line:
            raise SystemExit(f"the Mac is not on AC ({line!r}; empty: pmset failed or stalled): ask the owner (project "
                             "power rule) before a launch")
    adm = admission(mode_lists(mode))
    out.mkdir(parents=True, exist_ok=True)
    (out / "ledger.jsonl").touch()                     # exists even if no game ever finishes (code review r4 item 2)
    cells = cells_for(mode)
    deadline = None if hours is None else hours * 3600.0

    def log(e: dict) -> None:
        plog.append(e)
        (out / "power_log.json").write_text(json.dumps(plog, indent=1))
    env = {"ROUND31_ADMISSION": json.dumps(adm), **({CAPTURE_BASE: str(out / "captures")} if mode == "shadow" else {})}
    runner = ProcessRunner(workers, out, env)

    def ledger(r: dict) -> None:  # one line per finished, failed or terminated game, written as it happens
        with open(out / "ledger.jsonl", "a") as f:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    d = Dispatcher(cells, workers, barriers=(mode == "pilot"), deadline=deadline, clock=time.monotonic,
                   runner=runner, check=game_checker(mode, smoke_out, shadow_out, platform), power=power, sleep=time.sleep, log=log,
                   on_record=ledger)
    summary: dict = {"records": d.records, "closed": "error", "complete": False, "active_seconds": None}
    try:
        summary = d.run()
    except BaseException as e:  # the timing ledger is written on every exit path
        summary["error"] = f"{type(e).__name__}: {e}"[:2000]
        raise
    finally:
        runner.close()
        man = {"mode": mode, "head": h, "platform": platform, "workers": workers, "deadline_hours": hours,
               "worker_threads": WORKER_THREADS,
               "f8_receipt_sha256": receipt_sha if mode == "pilot" else None,
               "lists": {x["name"]: x["sha256"] for x in adm["lists"]},
               "arm": sorted({j.arm for _, js in cells for j in js}), "power_log": plog, **summary}
        (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True, default=str))
    print(json.dumps({k: man[k] for k in ("mode", "closed", "complete", "active_seconds")}))
    return 0 if summary["complete"] else 1


def f5_order(captures: Path) -> list[tuple[tuple, Path]]:
    """F5's states (plan section 3): the captured terminal trigger states (the shadow's would-act state at the game's
    archived terminal candidate), active Ante 8 Boss states first, then by sha256("round31-cost:{copy}:{deal}:{step}")
    within each group."""
    import round30_check as r30
    import round31_lists as R
    W, _ = r30.world()
    cls = R.classify(W)
    out = []
    for f in sorted(Path(captures).glob("shop13c_s*+ov2/*.json.gz")):
        k = int(f.parent.name.split("_s")[1].split("+")[0])
        deal, step = (int(x) for x in f.name.split(".")[0].split("_"))
        v = cls.get((k, deal)) or {}
        if v.get("kind") != "trigger" or int(v["row"]["step"]) != step:
            continue
        a8 = v["cell"] == (8, "Boss")
        out.append(((0 if a8 else 1, hashlib.sha256(f"round31-cost:{k}:{deal}:{step}".encode()).hexdigest()), f))
    return sorted(out)


F5_FIELDS = ("u", "level", "chosen", "evals", "cands")


def f5_result_failures(doc: dict, draws: int, runs: list[dict]) -> list[str]:
    """F5's check of one state's timed results (code review r1 item 6, r2 item 6). At the capture's own D
    (`doc["draws"]`) the result equals the shadow row. At another D (the D = 8 fallback) the same state is run twice
    and must repeat exactly, with the shadow's U, level and candidate targets, D evaluations per ranked candidate (the
    first-largest fallback's choice is the shadow's). At either D the choice is the frozen score and tie rule's
    (round31_check.rule_choice: plan section 2, action items 1-3)."""
    import round31_check as C
    want = {k: doc["row"].get(k) for k in F5_FIELDS}
    got = [json.loads(json.dumps(r)) for r in runs]
    if not got:
        return ["no timed result"]
    bad = [] if got[0]["chosen"] == C.rule_choice({**got[0], "offered_disc": doc["row"].get("offered_disc")}) else \
        [f"at D = {draws} the choice {got[0]['chosen']} is not the frozen score and tie rule's"]
    if int(draws) == int(doc["draws"]):
        return bad + ([] if got[0] == want else [f"at the capture's D = {draws} the result is not the shadow row"])
    if len(got) < 2 or any(g != got[0] for g in got[1:]):
        bad.append(f"at D = {draws} the state does not give the same result twice")
    g, targets = got[0], [c[0] for c in want["cands"] or []]
    if (g["u"], g["level"]) != (want["u"], want["level"]) or [c[0] for c in g["cands"] or []] != targets:
        bad.append(f"at D = {draws} U, level or candidates differ from the shadow's")
    ranked = want["level"] in ("C1", "C2")
    if g["evals"] != (int(draws) * len(targets) if ranked else 0):
        bad.append(f"at D = {draws} {g['evals']} evaluations for {len(targets)} ranked candidates")
    if not ranked and g["chosen"] != want["chosen"]:
        bad.append(f"at D = {draws} the first-largest choice {g['chosen']} is not the shadow's")
    return bad


def supervised(runner, payload: dict, power: Callable[[], Any], clock: Callable[[], float],
               sleep: Callable[[float], None], every: float = POWER_EVERY, tick: float = 0.05) -> tuple[dict, list, list]:
    """One timed invocation under the run's power supervision (code review r1 item 5): wait for AC before sending it
    (the wait is logged and lies outside the window), then probe every `every` seconds while it runs, stopping and
    continuing the worker with the interval stamped when each signal is sent. Returns (the worker's result with
    `active` = its own monotonic window less only its overlap with those intervals, the pauses, the waits)."""
    pauses, waits = [], []
    t, waited = clock(), False
    while not power_sample(power)[0]:
        waited = True
        sleep(every)
    if waited:
        waits.append([t, clock()])
    runner.send(0, payload)
    last, paused = clock(), False
    while True:
        got = runner.poll()
        if got:
            x = got[0][1]
            res = {"error": x.error} if isinstance(x, Result) else dict(x)   # a Result: the worker exited
            break
        if clock() - last >= every:
            ok, last = power_sample(power)[0], clock()
            if not ok and not paused:
                runner.pause()
                pauses.append([clock(), None])
                paused = True
            elif ok and paused:
                runner.resume()
                pauses[-1][1] = clock()
                paused = False
        sleep(tick)
    if paused:
        runner.resume()
        pauses[-1][1] = clock()
    if "t0" in res:
        res["active"] = (res["t1"] - res["t0"]) - overlap(pauses, res["t0"], res["t1"], clock())
    return res, pauses, waits


def f5_worker_main() -> int:
    """F5's timing worker: one JSON {file, draws} per stdin line; LD's whole computation timed single-threaded; one JSON
    {t0, t1, result} (or {error}) per stdout line."""
    import gzip
    import ld_rule
    for line in sys.stdin:
        j = json.loads(line)
        try:
            win: dict = {}
            _, res = ld_rule.time_capture(json.loads(gzip.open(j["file"], "rt").read()), int(j["draws"]), win)
            out = {"t0": win["t0"], "t1": win["t1"], "result": res}
        except Exception as e:  # noqa: BLE001
            out = {"error": f"{type(e).__name__}: {e}"[:2000]}
        sys.stdout.write(json.dumps(out) + "\n")
        sys.stdout.flush()
    return 0


def f5(captures: Path, out: Path, platform: str, draws: int, n: int = F5_N) -> int:
    """F5: the single-thread wall time of LD's whole computation on the first `n` states, each invocation in a
    supervised worker (`supervised`: pause-corrected active seconds on the same clock), each state's results checked by
    `f5_result_failures` (at a D other than the capture's, a second timed run repeats it); the 99th smallest active
    time of 100 against the 10-second limit."""
    import gzip
    if bad := host_failures(platform):
        raise SystemExit("; ".join(bad))
    states = f5_order(captures)
    if len(states) < n:
        raise SystemExit(f"F5: {len(states)} eligible captured states, fewer than {n}: stop and amend (plan F5)")
    power, rows, all_pauses, all_waits = power_probe(platform), [], [], []
    ok, sample = power_sample(power)
    launch_power = {"ok": ok, "sample": sample, "t": time.monotonic()}
    runner = ProcessRunner(1, Path(out).parent / "f5_work", {}, cmd=[sys.executable, "-u", __file__, "f5worker"],
                           parse=dict)
    try:
        for (grp, _), f in states[:n]:
            doc = json.loads(gzip.open(f, "rt").read())
            doc.setdefault("draws", D_SHADOW)
            reps = 1 if int(draws) == int(doc["draws"]) else 2
            runs = []
            for _ in range(reps):
                res, pauses, waits = supervised(runner, {"file": str(f), "draws": draws}, power, time.monotonic,
                                                time.sleep)
                all_pauses += pauses
                all_waits += waits
                if "error" in res:
                    raise SystemExit(f"F5: {f.name}: {res['error']}")
                runs.append(res)
            rows.append({"file": f.name, "copy": f.parent.name, "a8_boss": grp == 0, "seconds": runs[0]["active"],
                         "window": [runs[0]["t0"], runs[0]["t1"]],
                         "failures": f5_result_failures(doc, draws, [r["result"] for r in runs])})
    finally:
        runner.close()
    times = sorted(r["seconds"] for r in rows)
    p99 = times[n - 2] if n >= 2 else times[-1]
    mism = sum(bool(r["failures"]) for r in rows)
    doc = {"draws": draws, "n": n, "platform": platform, "p99_of_100": p99, "limit": F5_LIMIT,
           "pass": p99 <= F5_LIMIT and not mism, "mismatches": mism, "launch_power": launch_power,
           "pauses": all_pauses, "waits": all_waits, "rows": rows}
    Path(out).write_text(json.dumps(doc, indent=1))
    print(json.dumps({k: doc[k] for k in ("draws", "n", "p99_of_100", "pass", "mismatches")}))
    return 0 if doc["pass"] else 1


def f8(smoke_out: Path, shadow_out: Path, out: Path) -> int:
    """F8's receipt (`f8_receipt`) from the smoke and shadow run folders, read through their accepted ledgers: the
    smoke set checked by the applicable pilot stops (round31_check pilot mode, no repeat), the shadow set by F6
    (round31_check shadow mode), the archived Mac checkpoint seconds validated by round30_check.archive_c (and S
    re-summed over the 1,245 trigger games). Writes the receipt and prints its sha256 for the pilot launch."""
    import ld_rule
    import round30_check as r30
    import round31_check as C
    import round31_lists as R
    h, dirty = head()
    if dirty:
        raise SystemExit("the worktree has uncommitted changes: F8's receipt binds a committed head")
    W, prov = r30.world()
    cls = R.classify(W)
    by, bad = r30.archive_c(W, prov, {k: {"offered": prov[k] == "played"} for k in W}, r30.ARCHIVE)
    if bad:
        raise SystemExit(f"F8: archived checkpoint seconds: {bad[:3]}")
    arch = {(k, d): s for (k, _, d), s in by["by"].items()}
    S = sum(arch[k] for k, v in cls.items() if v["kind"] == "trigger")
    if round(S) != F8_S:
        raise SystemExit(f"F8: the 1,245 trigger games' archived seconds sum to {S:.1f}, not the plan's {F8_S:.0f}")
    keys = lambda n: [(int(a.split("_s")[1][0]), d) for a, d in read_list(n)]  # noqa: E731
    sg, sf = accepted(smoke_out)
    wg, wf = accepted(shadow_out)
    led = [json.loads(x) for x in (smoke_out / "ledger.jsonl").read_text().splitlines() if x.strip()]
    sm, wm = (json.loads((o / "manifest.json").read_text()) for o in (smoke_out, shadow_out))
    smoke = {"manifest": sm, "keys": keys("smoke"), "records": [r for r in led if r["status"] == "pass"],
             "status": C.check_run(sg, "pilot", W, prov, lists={"smoke": keys("smoke")}, failed=sf,
                                   platform=sm.get("platform"))["status"],
             "ld": [(g.get("identity") or {}).get("ld") for g in sg.values()]}
    shadow = {"manifest": wm, "keys": keys("shadow"), "accepted": list(wg),
              "status": C.check_run(wg, "shadow", W, prov, failed=wf, platform=wm.get("platform"))["status"],
              "ld": [(g.get("identity") or {}).get("ld") for g in wg.values()]}
    doc = f8_receipt(smoke, shadow, arch, h, ld_rule.config(True))
    doc["binds"].update(smoke_manifest_sha256=sha256_of(smoke_out / "manifest.json"),
                        shadow_manifest_sha256=sha256_of(shadow_out / "manifest.json"),
                        smoke_ledger_sha256=sha256_of(smoke_out / "ledger.jsonl"),
                        shadow_ledger_sha256=sha256_of(shadow_out / "ledger.jsonl"))
    doc["S_resummed"] = S
    Path(out).write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
    print(json.dumps({"status": doc["status"], "R": doc["R"], "r": doc["r"], "receipt_sha256": sha256_of(out),
                      "failures": doc["failures"][:3]}))
    return 0 if doc["status"] == "PASS" else 1


def merge(out: Path) -> int:
    """One panel from a run's per-game records (plan section 4, cap paragraph): OUT/panel/ with results.json (one job
    per copy, every stream of the arm), ckpt/<agent>_<arm>.jsonl (the record lines copied in list order) and a
    manifest binding the union of the run's pinned lists, the dispatcher manifest's sha256 and completeness, so
    `ao_check.py` and `finalize_panel.py` read the run as one arm. The raw records stay where they are. Only records
    the ledger accepted are merged, each verified against its accepted sha256; an incomplete run's panel says so
    (diagnostics only)."""
    import ao_check
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    raw = (out / "manifest.json").read_bytes()
    man = json.loads(raw)
    led = [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines() if x.strip()]
    passed = {(r["copy"], r["deal"]): r for r in led if r["status"] == "pass"}   # the accepted ledger is authoritative
    order = [(j.agent, j.deal, j.arm) for _, js in cells_for(man["mode"]) for j in js]
    arm = {a for _, _, a in order}
    if len(arm) != 1:
        raise SystemExit(f"{out}: a merged panel holds one arm, the run has {sorted(arm)}")
    arm = arm.pop()
    panel = out / "panel"
    if panel.exists():
        raise SystemExit(f"{panel} exists: merge into a new run folder only")
    (panel / "ckpt").mkdir(parents=True)
    streams = ("events", "hand_events", "offers", *rsp.arm_streams(arm))
    jobs: dict[str, dict] = {}
    lists: dict[str, list[int]] = {}
    th = None
    for agent, deal, _ in order:
        k = int(agent.split("_s")[1].split("+")[0])
        r = passed.get((k, deal))
        if r is None:
            continue
        data = (out / "ckpt" / Path(r["file"]).name).read_bytes()
        if hashlib.sha256(data).hexdigest() != r.get("sha256"):
            raise SystemExit(f"{r['file']}: sha256 is not the ledger's accepted {str(r.get('sha256'))[:12]}")
        line = data.decode()
        g = json.loads(line)
        th = g["thresholds"] if th is None else th
        if g["thresholds"] != th:
            raise SystemExit(f"{r['file']}: thresholds differ within the run")
        j = jobs.setdefault(agent, {"agent": agent, "arm": arm, "model": None, "identity": g["identity"], "rows": [],
                                    **{s_: [] for s_ in streams}, "seconds": 0.0, "offer_log": False})
        if g["identity"] != j["identity"]:
            raise SystemExit(f"{r['file']}: identity differs within copy {agent}")
        j["rows"].append(g["row"])
        for s_ in streams:
            j[s_] += g.get(s_, [])
        j["seconds"] += float(g["seconds"])
        lists.setdefault(agent, []).append(deal)
        with open(panel / "ckpt" / f"{agent}_{arm}.jsonl", "a") as f:
            f.write(line if line.endswith("\n") else line + "\n")
    lsha = hashlib.sha256(json.dumps(lists, sort_keys=True).encode()).hexdigest()
    n = sum(map(len, lists.values()))
    results = {"thresholds": th, "seed_offset": None, "n": n, "deal_list_sha256": lsha, "results": list(jobs.values())}
    (panel / "results.json").write_text(json.dumps(results))
    (panel / "manifest.json").write_text(json.dumps({
        "deals": {"lists": lists, "list_sha256": lsha}, "arms": [arm],
        "round31": {"mode": man["mode"], "dispatcher_manifest_sha256": hashlib.sha256(raw).hexdigest(),
                    "pinned_lists": man["lists"], "complete": bool(man["complete"]) and n == len(order),
                    "closed": man["closed"], "games": n, "listed": len(order)}}, indent=1, sort_keys=True))
    bad = [] if rss.ARMS[arm].get("ao") is None else ao_check.failures(results)
    print(json.dumps({"panel": str(panel), "games": n, "listed": len(order), "ao_check": bad or "PASS"}))
    return 0 if not bad else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("f5worker")
    w = sub.add_parser("worker")
    w.add_argument("--out", required=True)
    r = sub.add_parser("run")
    r.add_argument("mode", choices=("shadow", "smoke", "pilot"))
    r.add_argument("--out", required=True)
    r.add_argument("--platform", choices=("mac", "linux"), required=True)
    r.add_argument("--workers", type=int, default=12)
    r.add_argument("--hours", type=float, default=None, help="hard deadline in active hours (pilot: 8.0)")
    r.add_argument("--smoke-out", default=None)
    r.add_argument("--shadow-out", default=None, help="pilot: the shadow run's out, for the F6 trace overlap")
    r.add_argument("--f8-receipt", default=None, help="pilot: F8's PASS receipt (round31_dispatch.py f8)")
    r.add_argument("--f8-receipt-sha256", default=None, help="pilot: the receipt's logged sha256")
    f = sub.add_parser("f5")
    f.add_argument("captures")
    f.add_argument("--out", required=True)
    f.add_argument("--platform", choices=("mac", "linux"), required=True)
    f.add_argument("--draws", type=int, default=16, choices=(16, 8))
    e = sub.add_parser("f8")
    e.add_argument("--smoke-out", required=True)
    e.add_argument("--shadow-out", required=True)
    e.add_argument("--out", required=True)
    m = sub.add_parser("merge")
    m.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "merge":
        return merge(Path(a.out))
    if a.cmd == "f8":
        return f8(Path(a.smoke_out), Path(a.shadow_out), Path(a.out))
    if a.cmd == "f5":
        return f5(Path(a.captures), Path(a.out), a.platform, a.draws)
    if a.cmd == "worker":
        return worker_main(a.out)
    if a.cmd == "f5worker":
        return f5_worker_main()
    hours = a.hours if a.hours is not None else (PILOT_HOURS if a.mode == "pilot" else None)
    return launch(a.mode, Path(a.out), a.platform, a.workers, hours, a.smoke_out, a.shadow_out,
                  Path(a.f8_receipt) if a.f8_receipt else None, a.f8_receipt_sha256)


if __name__ == "__main__":
    sys.exit(main())
