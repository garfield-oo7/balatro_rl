"""Round 31 dispatcher and launcher (round31_plan.md v3 sections 3 F5-F8 and 4; amendment A1 items 2 and 4).

**The scheduler (`Dispatcher`, pure).** Games run on W persistent workers, one game per worker at a time. A worker is
released for its next game only after its last record passes the per-game checker. Pilot: cells open in order and the
next cell opens only after every game of the current one finished and passed (cell barriers; the screen checks are
the first cell). Smoke and shadow: one block in list order, no barriers (A1 item 2). A checker failure, or a worker
error, closes dispatch for every worker; in-flight games finish and are checked. The hard deadline (active seconds from
the first game, pauses excluded) closes dispatch and terminates in-flight work, whose partial records are disregarded.
Power: while the probe says the host may not run (Mac on battery), every worker is stopped (SIGSTOP) and the interval
is logged on the same monotonic clock as the games' own play windows; a game's active worker-seconds are its play
window less its overlap with pause intervals.

**Records.** A worker plays one game with `rust_shop_panel.run_job` (one deal, the Round 31 admission in its
environment) into `OUT/partial/<agent>_<deal>/`, then moves the finished line to `OUT/ckpt/`; a killed game leaves
only its partial folder, which no reader takes. The play window (`time.monotonic()` around `play_seed`) comes back
with the result. `OUT/manifest.json` binds the head, the pinned lists, the arm, the worker count, every game's record
sha256, window, active seconds and check result, the pauses, the power log and the closure.

Usage:
  python scripts/round31_dispatch.py run {shadow,smoke,pilot} --out OUT --platform {mac,linux} [--workers 12]
      [--hours 8.0] [--smoke-out SMOKE_OUT] [--shadow-out SHADOW_OUT]
  python scripts/round31_dispatch.py merge OUT        # OUT/panel/: one panel for ao_check.py and finalize_panel.py
  python scripts/round31_dispatch.py f5 SHADOW_OUT/captures --out FILE --platform mac [--draws 16|8]   # F5 timings
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

ACT, SHADOW = "LHF2RR78LDAOa4", "LHF2RR78LDsAOa4"
LIST_DIR = ROOT / "notes" / "decisions" / "rust_port" / "round31" / "lists"
PILOT_HOURS = 8.0
CAPTURE_BASE = "ROUND31_CAPTURE_BASE"
F5_N, F5_LIMIT = 100, 10.0
D_SHADOW = 16                     # ld_rule.D at the shadow run: a capture written before captures recorded their D
TICK = 2.0
POWER_EVERY = 30.0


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


def call_with_timeout(fn: Callable[[], Any], timeout: float) -> Any:
    """fn() in a helper thread, waited for at most `timeout` seconds (TimeoutError after; the thread is abandoned)."""
    import concurrent.futures as cf
    ex = cf.ThreadPoolExecutor(1)
    try:
        return ex.submit(fn).result(timeout=max(0.0, timeout))
    except cf.TimeoutError:
        raise TimeoutError from None
    finally:
        ex.shutdown(wait=False)


def power_sample(p: Callable[[], Any]) -> tuple[bool, str]:
    """One power probe: (may run, the sample's text). A probe may return a bool or (bool, text)."""
    x = p()
    return (bool(x[0]), str(x[1])) if isinstance(x, tuple) else (bool(x), "")


class Dispatcher:
    """The pure scheduler: `clock()` a monotonic float, `runner` (start / poll / pause / resume / terminate), `check(job,
    result, data) -> [failures]` on the record's bytes `data` (`read(file)`), `power() -> (may run, sample)`,
    `sleep(s)`, `log(dict)` (the power and cell log), `call_with_timeout(fn, seconds)` (the check's deadline guard)."""

    def __init__(self, cells: list[tuple[str, list[Job]]], workers: int, *, barriers: bool, deadline: float | None,
                 clock: Callable[[], float], runner, check: Callable[[Job, Result, bytes], list[str]],
                 power: Callable[[], Any], sleep: Callable[[float], None], log: Callable[[dict], None] = lambda e: None,
                 power_every: float = POWER_EVERY, tick: float = TICK,
                 on_record: Callable[[dict], None] = lambda r: None,
                 read: Callable[[str], bytes] = lambda f: Path(f).read_bytes(),
                 call_with_timeout: Callable[[Callable[[], Any], float], Any] = call_with_timeout) -> None:
        self.cells = [(name, list(jobs)) for name, jobs in cells]
        if not barriers:
            self.cells = [("block", [j for _, jobs in self.cells for j in jobs])]
        self.workers, self.barriers, self.deadline = int(workers), barriers, deadline
        self.clock, self.runner, self.check, self.power, self.sleep, self.log = clock, runner, check, power, sleep, log
        self.power_every, self.tick, self.on_record, self.read = power_every, tick, on_record, read
        self.call_with_timeout = call_with_timeout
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
            data = None
            try:
                data = self.read(res.file)
                extra["sha256"] = hashlib.sha256(data).hexdigest()
                left = self.left()
                fn = lambda: self.check(job, res, data)  # noqa: E731
                fails = fn() if left is None else self.call_with_timeout(fn, left)
            except TimeoutError:
                fails = None
            except Exception as e:  # noqa: BLE001 (a checker that cannot read a record fails that record)
                fails = [f"{job.agent} deal {job.deal}: checker error {type(e).__name__}: {e}"[:2000]]
            now = self.clock()
            extra.update(t_commit=res.t_commit, t_checked=now)
            if fails is None:
                status, fails = "late", ["the deadline expired during the check"]
            elif fails:
                status = "fail"
            elif self.deadline is not None and (res.t_commit is None or
                                                self.active_at(res.t_commit, now) > self.deadline or
                                                self.active_at(now, now) > self.deadline):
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

    def _open(self, i: int) -> list[Job]:
        """Open cell `i`: one gating power sample, applied before any of its games is dispatched."""
        ok, sample = power_sample(self.power)
        self.last_power = self.clock()
        self.log({"event": "cell_open", "cell": self.cells[i][0], "t": self.last_power, "power": ok, "sample": sample})
        self._gate(ok)
        return list(self.cells[i][1])

    def run(self) -> dict:
        self.idle = list(range(self.workers))
        queue = self._open(0)
        while True:
            if self.clock() - self.last_power >= self.power_every:
                ok, _ = power_sample(self.power)
                self.last_power = self.clock()
                self._gate(ok)
            stop = False
            for w, res in self.runner.poll():          # records that finished are checked before any cutoff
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
                    self.runner.start(w, job)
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
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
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
                except ProcessLookupError:
                    pass

    def pause(self) -> None:
        self._signal(signal.SIGSTOP)

    def resume(self) -> None:
        self._signal(signal.SIGCONT)

    def terminate(self) -> None:
        self._signal(signal.SIGCONT)
        self._signal(signal.SIGKILL)

    def close(self) -> None:
        for p in self.procs:
            if p.poll() is None:
                p.stdin.close()
        for p in self.procs:
            try:
                p.wait(timeout=60)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)


# ------------------------------------------------------------------------------------------------ power and pins
def pmset_line() -> str:
    return subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True).stdout.strip()


def power_probe(platform: str) -> Callable[[], bool]:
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
def game_checker(mode: str, smoke_out: str | None, shadow_out: str | None = None):
    """The per-game gate: round31_check.game_check against the world record (shadow: coverage failures too); pilot
    smoke pairs: stop 7 against the smoke record; pilot replays of shadow games: the F6 trace overlap."""
    import round30_check as r30
    import round31_check as C
    import round31_lists as R
    W, prov = r30.world()
    cls = R.classify(W)
    smoke = accepted(Path(smoke_out))[0] if smoke_out else {}
    shadow = accepted(Path(shadow_out))[0] if shadow_out and mode != "shadow" else {}

    def check(job: Job, res: Result, data: bytes) -> list[str]:
        g = json.loads(data)
        c = C.game_check(job.key, W[job.key], g, prov[job.key] == "fill", cls[job.key]["kind"],
                         "shadow" if mode == "shadow" else "pilot")
        fails = gate_failures(c, mode)
        if job.key in smoke:
            fails += C.repeat_failures(f"copy {job.copy} deal {job.deal} smoke", smoke[job.key], g)
        if job.key in shadow:
            fails += C.overlap_failures(f"copy {job.copy} deal {job.deal} shadow", shadow[job.key], g)
        return fails
    return check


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
    """The validity stop a failed game's worker error is: 9 for an information-leak or isolation assert, else 8."""
    return 9 if err.startswith(("AssertionError: ", "LDLeak: ")) and any(m in err for m in STOP9_ERRORS) else 8


def accepted(out: Path) -> tuple[dict, dict]:
    """A run's games as its ledger accepted them (code review r1 item 4): ({(copy, deal): game} for every record with
    status "pass", its file re-read and verified against the sha256 the dispatcher took of the bytes it checked;
    {(copy, deal): {"stop", "error"}} for failed records). Other files under ckpt/ (a terminated job's published
    line) are diagnostics only. A changed or missing accepted file, or a game accepted twice, refuses."""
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
            failed[key] = {"stop": r.get("stop"), "error": r.get("error") or "; ".join(r.get("failures") or [])}
        if r["status"] != "pass":
            continue
        data = Path(r["file"]).read_bytes()
        if hashlib.sha256(data).hexdigest() != r.get("sha256"):
            raise SystemExit(f"{r['file']}: sha256 is not the ledger's accepted {str(r.get('sha256'))[:12]}")
        if key in games:
            raise SystemExit(f"{led}: game {key} accepted twice")
        games[key] = json.loads(data)
    return games, failed


def launch(mode: str, out: Path, platform: str, workers: int, hours: float | None, smoke_out: str | None,
           shadow_out: str | None = None) -> int:
    h, dirty = head()
    if dirty:
        raise SystemExit("the worktree has uncommitted changes: a Round 31 run plays a committed head only")
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty: every run gets a new --out")
    if bad := host_failures(platform):
        raise SystemExit("; ".join(bad))
    power = power_probe(platform)
    plog: list[dict] = []
    if platform == "mac":
        line = pmset_line()
        plog.append({"event": "launch_pmset", "pmset": line, "t": time.monotonic()})
        if "AC Power" not in line:
            raise SystemExit(f"the Mac is on battery ({line!r}): ask the owner (project power rule) before a launch")
    adm = admission(mode_lists(mode))
    out.mkdir(parents=True, exist_ok=True)
    cells = cells_for(mode)
    deadline = None if hours is None else hours * 3600.0

    def log(e: dict) -> None:   # a cell opening's entry holds the gating sample itself ("sample", the pmset line)
        plog.append(e)
        (out / "power_log.json").write_text(json.dumps(plog, indent=1))
    env = {"ROUND31_ADMISSION": json.dumps(adm), **({CAPTURE_BASE: str(out / "captures")} if mode == "shadow" else {})}
    runner = ProcessRunner(workers, out, env)

    def ledger(r: dict) -> None:  # one line per finished, failed or terminated game, written as it happens
        with open(out / "ledger.jsonl", "a") as f:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    d = Dispatcher(cells, workers, barriers=(mode == "pilot"), deadline=deadline, clock=time.monotonic,
                   runner=runner, check=game_checker(mode, smoke_out, shadow_out), power=power, sleep=time.sleep, log=log,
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
    """F5's check of one state's timed results (code review r1 item 6). At the capture's own D (`doc["draws"]`) the
    result equals the shadow row. At another D (the D = 8 fallback) the same state is run twice and must repeat
    exactly, with the shadow's U, level and candidate targets, D evaluations per ranked candidate and a choice among
    the targets (the first-largest fallback's choice is the shadow's)."""
    want = {k: doc["row"].get(k) for k in F5_FIELDS}
    got = [json.loads(json.dumps(r)) for r in runs]
    if not got:
        return ["no timed result"]
    if int(draws) == int(doc["draws"]):
        return [] if got[0] == want else [f"at the capture's D = {draws} the result is not the shadow row"]
    bad = []
    if len(got) < 2 or any(g != got[0] for g in got[1:]):
        bad.append(f"at D = {draws} the state does not give the same result twice")
    g, targets = got[0], [c[0] for c in want["cands"] or []]
    if (g["u"], g["level"]) != (want["u"], want["level"]) or [c[0] for c in g["cands"] or []] != targets:
        bad.append(f"at D = {draws} U, level or candidates differ from the shadow's")
    ranked = want["level"] in ("C1", "C2")
    if g["evals"] != (int(draws) * len(targets) if ranked else 0):
        bad.append(f"at D = {draws} {g['evals']} evaluations for {len(targets)} ranked candidates")
    if g["chosen"] not in targets or (not ranked and g["chosen"] != want["chosen"]):
        bad.append(f"at D = {draws} the choice {g['chosen']} is not the rule's")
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
            res = dict(got[0][1])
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
    doc = {"draws": draws, "n": n, "platform": platform, "p99_of_100": p99, "limit": F5_LIMIT, "pass": p99 <= F5_LIMIT,
           "mismatches": sum(bool(r["failures"]) for r in rows), "pauses": all_pauses, "waits": all_waits, "rows": rows}
    Path(out).write_text(json.dumps(doc, indent=1))
    print(json.dumps({k: doc[k] for k in ("draws", "n", "p99_of_100", "pass", "mismatches")}))
    return 0 if doc["pass"] and not doc["mismatches"] else 1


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
        data = Path(r["file"]).read_bytes()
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
    f = sub.add_parser("f5")
    f.add_argument("captures")
    f.add_argument("--out", required=True)
    f.add_argument("--platform", choices=("mac", "linux"), required=True)
    f.add_argument("--draws", type=int, default=16, choices=(16, 8))
    m = sub.add_parser("merge")
    m.add_argument("out")
    a = ap.parse_args(argv)
    if a.cmd == "merge":
        return merge(Path(a.out))
    if a.cmd == "f5":
        return f5(Path(a.captures), Path(a.out), a.platform, a.draws)
    if a.cmd == "worker":
        return worker_main(a.out)
    if a.cmd == "f5worker":
        return f5_worker_main()
    hours = a.hours if a.hours is not None else (PILOT_HOURS if a.mode == "pilot" else None)
    return launch(a.mode, Path(a.out), a.platform, a.workers, hours, a.smoke_out, a.shadow_out)


if __name__ == "__main__":
    sys.exit(main())
