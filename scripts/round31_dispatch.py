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


def overlap(pauses: list[list], a: float, b: float, now: float) -> float:
    """Seconds of [a, b] covered by pause intervals ([start, end or None (still open: up to now)])."""
    tot = 0.0
    for p0, p1 in pauses:
        p1 = now if p1 is None else p1
        tot += max(0.0, min(b, p1) - max(a, p0))
    return tot


class Dispatcher:
    """The pure scheduler: `clock()` a monotonic float, `runner` (start / poll / pause / resume / terminate), `check(job,
    result) -> [failures]`, `power() -> bool` (may run), `sleep(s)`, `log(dict)` (the power and cell log)."""

    def __init__(self, cells: list[tuple[str, list[Job]]], workers: int, *, barriers: bool, deadline: float | None,
                 clock: Callable[[], float], runner, check: Callable[[Job, Result], list[str]],
                 power: Callable[[], bool], sleep: Callable[[float], None], log: Callable[[dict], None] = lambda e: None,
                 power_every: float = POWER_EVERY, tick: float = TICK,
                 on_record: Callable[[dict], None] = lambda r: None) -> None:
        self.cells = [(name, list(jobs)) for name, jobs in cells]
        if not barriers:
            self.cells = [("block", [j for _, jobs in self.cells for j in jobs])]
        self.workers, self.barriers, self.deadline = int(workers), barriers, deadline
        self.clock, self.runner, self.check, self.power, self.sleep, self.log = clock, runner, check, power, sleep, log
        self.power_every, self.tick, self.on_record = power_every, tick, on_record
        self.records: list[dict] = []
        self.pauses: list[list] = []
        self.closed = ""
        self.cell_i = 0
        self.t_start: float | None = None

    def active(self, now: float) -> float:
        """Active seconds since the first game started, pauses excluded."""
        return 0.0 if self.t_start is None else (now - self.t_start) - overlap(self.pauses, self.t_start, now, now)

    def _cell_done(self, i: int) -> bool:
        keys = {j.key for j in self.cells[i][1]}
        mine = [r for r in self.records if (r["copy"], r["deal"]) in keys]
        return len(mine) == len(keys) and all(r["status"] == "pass" for r in mine)

    def run(self) -> dict:
        queue = list(self.cells[0][1])
        inflight: dict[int, tuple[Job, float]] = {}
        idle = list(range(self.workers))
        paused, last_power = False, None
        self.log({"event": "cell_open", "cell": self.cells[0][0], "t": self.clock()})
        while True:
            now = self.clock()
            if last_power is None or now - last_power >= self.power_every:
                ok, last_power = self.power(), now
                if not ok and not paused:
                    self.runner.pause()
                    self.pauses.append([now, None])
                    paused = True
                    self.log({"event": "pause", "t": now})
                elif ok and paused:
                    self.runner.resume()
                    self.pauses[-1][1] = now
                    paused = False
                    self.log({"event": "resume", "t": now})
            for w, res in self.runner.poll():          # records that finished are checked before any cutoff
                job, t = inflight.pop(w)
                if not res.ok:
                    fails = [f"{job.agent} deal {job.deal}: {res.error}"]
                else:
                    try:
                        fails = self.check(job, res)
                    except Exception as e:  # noqa: BLE001 (a checker that cannot read a record fails that record)
                        fails = [f"{job.agent} deal {job.deal}: checker error {type(e).__name__}: {e}"[:2000]]
                self.records.append(self._rec(job, w, t, res, "pass" if not fails else "fail", fails))
                self.on_record(self.records[-1])
                if fails:
                    self.closed = self.closed or "failure"
                    self.log({"event": "close", "why": "failure", "game": list(job.key), "t": self.clock()})
                idle.append(w)
            if self.deadline is not None and self.t_start is not None and not paused and \
                    self.active(self.clock()) >= self.deadline:
                self.closed = self.closed or "deadline"
                if inflight:
                    self.runner.terminate()
                    for w, (job, t) in sorted(inflight.items()):
                        self.records.append(self._rec(job, w, t, None, "terminated", []))
                        self.on_record(self.records[-1])
                    inflight.clear()
                break
            if not self.closed and not paused:
                if not queue and not any(j.cell == self.cells[self.cell_i][0] for j, _ in inflight.values()) and \
                        self.cell_i + 1 < len(self.cells) and self._cell_done(self.cell_i):
                    self.cell_i += 1
                    queue = list(self.cells[self.cell_i][1])
                    self.log({"event": "cell_open", "cell": self.cells[self.cell_i][0], "t": self.clock(),
                              "power": self.power()})
                while queue and idle:
                    w = idle.pop(0)
                    job = queue.pop(0)
                    t = self.clock()
                    if self.t_start is None:
                        self.t_start = t
                    self.runner.start(w, job)
                    inflight[w] = (job, t)
            if not inflight and (self.closed or (not queue and self.cell_i + 1 >= len(self.cells))):
                break
            if not inflight and not queue and not paused and not self._cell_done(self.cell_i):
                break                                       # nothing left to run: a closed or failed cell
            self.sleep(self.tick)
        if paused:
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
            rec = json.loads(dest.read_text())
            res = Result(True, str(dest), win["t0"], win["t1"], float(rec["seconds"]))
        except BaseException as e:  # noqa: BLE001 (any failure, a refusal's SystemExit included, is a failed game)
            res = Result(False, error=f"{type(e).__name__}: {e}"[:2000])
        sys.stdout.write(json.dumps(dataclasses.asdict(res)) + "\n")
        sys.stdout.flush()
    return 0


class ProcessRunner:
    """W worker processes, each in its own process group (SIGSTOP / SIGCONT / SIGKILL reach its whole tree)."""

    def __init__(self, workers: int, out: Path, env: dict[str, str], cmd: list[str] | None = None) -> None:
        import selectors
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
        p = self.procs[w]
        p.stdin.write(json.dumps({"agent": job.agent, "arm": job.arm, "deal": job.deal}) + "\n")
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
            out.append((w, Result(**json.loads(line))))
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
        return lambda: True
    return lambda: "AC Power" in pmset_line()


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
    smoke = C.read_games(Path(smoke_out) / "ckpt") if smoke_out else {}
    shadow = C.read_games(Path(shadow_out) / "ckpt") if shadow_out and mode != "shadow" else {}

    def check(job: Job, res: Result) -> list[str]:
        g = json.loads(Path(res.file).read_text())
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

    def log(e: dict) -> None:
        if platform == "mac" and e.get("event") == "cell_open":
            e["pmset"] = pmset_line()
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
        for r in summary["records"]:
            if r.get("file") and Path(r["file"]).exists():
                r["sha256"] = hashlib.sha256(Path(r["file"]).read_bytes()).hexdigest()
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


def f5(captures: Path, out: Path, platform: str, draws: int, n: int = F5_N) -> int:
    """F5: the single-thread wall time of LD's whole computation on the first `n` states, each checked against its
    shadow row; the 99th smallest of 100 against the 10-second limit. On the Mac the power gate is checked before each
    state (a wait is logged; no state is timed across one)."""
    import gzip
    import ld_rule
    if bad := host_failures(platform):
        raise SystemExit("; ".join(bad))
    states = f5_order(captures)
    if len(states) < n:
        raise SystemExit(f"F5: {len(states)} eligible captured states, fewer than {n}: stop and amend (plan F5)")
    power, waits, rows = power_probe(platform), [], []
    for (grp, _), f in states[:n]:
        t = time.monotonic()
        while not power():
            time.sleep(POWER_EVERY)
        if time.monotonic() - t > 1:
            waits.append([t, time.monotonic()])
        doc = json.loads(gzip.open(f, "rt").read())
        sec, res = ld_rule.time_capture(doc, draws)
        want = {k: doc["row"].get(k) for k in ("u", "level", "chosen", "evals", "cands")}
        rows.append({"file": f.name, "copy": f.parent.name, "a8_boss": grp == 0, "seconds": sec,
                     "same_as_shadow": json.loads(json.dumps(res)) == want})
    times = sorted(r["seconds"] for r in rows)
    p99 = times[n - 2] if n >= 2 else times[-1]
    doc = {"draws": draws, "n": n, "platform": platform, "p99_of_100": p99, "limit": F5_LIMIT, "pass": p99 <= F5_LIMIT,
           "mismatches": sum(not r["same_as_shadow"] for r in rows), "waits": waits, "rows": rows}
    Path(out).write_text(json.dumps(doc, indent=1))
    print(json.dumps({k: doc[k] for k in ("draws", "n", "p99_of_100", "pass", "mismatches")}))
    return 0 if doc["pass"] and not doc["mismatches"] else 1


def merge(out: Path) -> int:
    """One panel from a run's per-game records (plan section 4, cap paragraph): OUT/panel/ with results.json (one job
    per copy, every stream of the arm), ckpt/<agent>_<arm>.jsonl (the record lines copied in list order) and a
    manifest binding the union of the run's pinned lists, the dispatcher manifest's sha256 and completeness, so
    `ao_check.py` and `finalize_panel.py` read the run as one arm. The raw records stay where they are. Only records
    that passed their check are merged; an incomplete run's panel says so (diagnostics only)."""
    import ao_check
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    raw = (out / "manifest.json").read_bytes()
    man = json.loads(raw)
    passed = {(r["copy"], r["deal"]): r for r in man["records"] if r["status"] == "pass"}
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
        line = Path(r["file"]).read_text()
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
    hours = a.hours if a.hours is not None else (PILOT_HOURS if a.mode == "pilot" else None)
    return launch(a.mode, Path(a.out), a.platform, a.workers, hours, a.smoke_out, a.shadow_out)


if __name__ == "__main__":
    sys.exit(main())
