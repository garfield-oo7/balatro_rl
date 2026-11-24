"""Round 32 dispatcher and launchers (round32_plan.md v4 sections 3.1, 5, 9 and 10; build brief deliverable 3; code
review r1 B1, B4 and B5).

**Scheduler.** Round 31's (`round31_dispatch.Dispatcher`): W persistent workers, one game at a time; a worker gets its
next game only after its last record passed the per-game gate; the active-time deadline terminates in-flight games;
the Mac's power probe pauses every worker (SIGSTOP) while on battery, and paused time is not active time.

**Games.** Production plays `lists/sample.tsv` in run order, capture on, in two cells with a barrier between them:
`census` (rows 1-341, the Ante 8 Boss arrivals) and `rest` (rows 342-1,655); no non-arrival game starts before every
census game has finished and passed its gate, so a capped exit keeps the census and its prefix weights. Identity mode
plays the 30 games of `lists/identity30.tsv` with the capture off (`OUT/off`) and then on (`OUT/on`). Without `--walk`
the run is the identity certification (all 30 pairs); with `--walk` it is a smoke over those walk indexes, and its
report says `certification: false`, so it can never authorize production. Every game runs under the route S admission.

**The per-game gate and acceptance.** A worker plays into `<cell>/staged/<attempt>/` (the line, its capture parts).
The gate runs the archive replay (`round32_check.archive_failures`); a mismatch, or a refused archive reference, fails
the game, closes dispatch and writes `OUT/invalid.json` (the pass is invalid; nothing is read). In the identity `on`
cell the game's on/off comparison against its accepted `off` line runs as soon as it arrives, and a mismatch is a pass
failure in the same way. With the capture on, the coverage checks run and their receipt is staged; a coverage failure
blocks that field only (plan 5(c)). Only a passing game is published to `<cell>/ckpt/`, `<cell>/capture/` and
`<cell>/coverage/`, and its ledger row (`OUT/ledger.jsonl`, status "pass", with the sha256 of the line, of each part and
of the coverage receipt) is its acceptance record. Readers use `round32_check.accepted_games`.

**Caps.** One host ledger per machine (`HOST_LEDGER`, bound in `OUT/launch.json` and in the production receipt) holds
every Phase 1 run of the host: a start line before the first game, a heartbeat of active time every
`HEARTBEAT_EVERY` seconds, and a stop line at exit, plus charge lines for earlier timing work (the build smoke). A start
without a stop or settle line refuses the next launch until `settle` charges it; `settle` first verifies that the run
ended (dispatcher PID dead, no process naming its output, its systemd unit inactive, or another boot) and charges the
wall time from its start to the unit's end, or to now. Launch checks with the start line, settlement and charges hold
an exclusive `flock` on `<ledger>.lock`, so two launches never share one remaining budget. The deadline is the earlier
of the hard cap and 1.5 x the revised forecast, less the host's charged time; the Linux unit kills its whole control
group at that deadline plus `STOP_GRACE`. The 1 GB cap counts every output the ledger names on this host (outputs,
launcher logs, exit markers, the ledger and its lock); dispatch closes at the cut-off
`DISK_CAP - DISK_MARGIN x workers - LOG_LIMIT`. Writes between samples are bounded: each worker's files stop at
`FILE_LIMIT` (RLIMIT_FSIZE) and a game writes at most `FILES_PER_GAME` of them; the unit's files stop at `LOG_LIMIT`. A
game that finishes over the cut-off is not accepted (status "disk_cap").

**Production receipt** (`make-receipt`; plan section 9, frozen after the identity reprice): platform, hard cap and
revised forecast (finite, positive, at most the cap), the head, models, lists, the host ledger, the charged ledgers,
the reprice note (file and sha256: the paired timings and the forecast drawn from them), and the identity
certification output(s) by manifest sha256: Linux always, and the Mac too for Mac production.
Production reopens each manifest and requires a passing certification of the frozen 30 pairs at the same head, models
and lists, accepted in the bound host ledger.

**Resume.** A relaunch on an existing OUT continues it: accepted games (re-verified) are skipped. It refuses a different
binding (mode, head, capture cells, models, lists, platform, arm, walk, host ledger, receipt) and an invalid pass.

Usage:
  python scripts/round32_dispatch.py run {identity,production} --out OUT --platform {linux,mac} --workers W
      --hard-hours H [--forecast-hours F --cap-receipt FILE --cap-receipt-sha256 SHA] [--host-ledger FILE]
      [--walk I [I ...]]                           # identity: a smoke over these identity30 walk indexes only
  python scripts/round32_dispatch.py launch-linux ... (the run arguments) --unit NAME   # a systemd user unit
  python scripts/round32_dispatch.py mac-script --name NAME --home DIR --python PY ... (the run arguments)
  python scripts/round32_dispatch.py prefix OUT                                 # writes OUT/prefix.json (plan 3.1)
  python scripts/round32_dispatch.py make-receipt --out FILE --platform P --hard-hours H --forecast-hours F
      --identity-out OUT [OUT] --reprice FILE [--host-ledger FILE] [--charged SHA ...]
  python scripts/round32_dispatch.py charge --from OLD_LEDGER --host HOST [--root DIR] [--host-ledger FILE]
  python scripts/round32_dispatch.py settle --run-id ID [--host-ledger FILE]
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import math
import os
import shlex
import socket
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round31_dispatch as r31d  # noqa: E402

ARM = "LHF2RR78AOa4"
MODES = ("identity", "production")
DISK_CAP = 10**9                      # 1 GB of outputs per machine (plan section 9)
DISK_EVERY = 30.0
FILE_LIMIT = 4 * 10**6                # RLIMIT_FSIZE of every worker: no file a game writes passes it (< 1 MB seen)
FILES_PER_GAME = 8                    # a game writes its line, at most 4 capture parts (each via one temp file) and
#                                       its crash record: at most 8 files
DISK_MARGIN = FILE_LIMIT * FILES_PER_GAME   # per in-flight game: bounds its writes between two disk samples
LOG_LIMIT = 16 * 10**6                # the launcher's file-size limit (LimitFSIZE on Linux, ulimit -f on the Mac): the
#                                       launcher log and every file the dispatcher writes stop at it
TAIL_FILES = 8                        # files that may grow after the last disk sample, each at most LOG_LIMIT (code
#                                       review r3 item 6): the launcher log and exit marker, the manifest, power log,
#                                       acceptance ledger, host ledger, invalid.json and the last checked game's receipt
STOP_GRACE = 900.0                    # cleanup seconds after the launcher stops the workers at the cap, before it (and
#                                       the unit's RuntimeMaxSec) kills the whole run
FORECAST_FACTOR = 1.5                 # stop at 1.5 x the revised forecast (item 10)
HARD_HOURS = {"mac": 6.0, "linux": 22.0}   # Phase 1 per host (plan section 9)
HEARTBEAT_EVERY = 60.0                # active seconds between host-ledger heartbeats
HOST_LEDGER = Path("~/personal_projects/balatro_rl/runs/round32_phase1/host_ledger.jsonl").expanduser()
ADMISSION = {"route": "S", "list": "sample"}
CENSUS = 341                          # rows 1-341 of sample.tsv: the Ante 8 Boss arrivals (plan 3.1)
IDENTITY_PAIRS = 30
RECEIPT_SCHEMA = "round32-cap-receipt-v1"
PRODUCTION_CELLS = ("census", "rest")
Result, Call, ProcessRunner, overlap = r31d.Result, r31d.Call, r31d.ProcessRunner, r31d.overlap
ISOLATION_ASSERT = "Round 32 capture changed the game or a generator"   # rust_scripted_shop._captured's assert


@dataclasses.dataclass(frozen=True)
class Job:
    copy: int
    deal: int
    cell: str                         # "census" / "rest" (production; "block" in old tests), "off" or "on" (identity)
    arm: str = ARM

    @property
    def agent(self) -> str:
        return f"shop13c_s{self.copy}+ov2"

    @property
    def key(self) -> tuple[int, int]:
        return (self.copy, self.deal)

    @property
    def capture(self) -> bool:
        return self.cell != "off"

    @property
    def sub(self) -> str:
        return "" if self.cell in ("block", *PRODUCTION_CELLS) else self.cell


def portable(p) -> str:
    """A path as the ledgers and receipts store it: home-relative (`~/...`) when under the home directory, so a Linux
    certification copied to the same place under the Mac's home is found there (rsync; AGENTS.md)."""
    p = Path(p).expanduser().resolve()
    try:
        return "~/" + str(p.relative_to(Path.home().resolve()))
    except ValueError:
        return str(p)


def local(s) -> Path:
    """A stored path on this machine (the inverse of `portable`)."""
    return Path(str(s)).expanduser().resolve()


def finite_positive(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


# ------------------------------------------------------------------------------------------------ lists
def admission() -> dict:
    import rust_scripted_shop as rss
    rss.round32_list("sample")                        # refuses unless the committed bytes hash to the pin
    return {**ADMISSION, "sha256": rss.ROUND32_LIST_SHA256["sample"]}


def identity_keys() -> list[tuple[int, int]]:
    import rust_scripted_shop as rss
    return [(int(r["copy"]), int(r["deal"])) for r in sorted(rss.round32_list("identity30"),
                                                             key=lambda r: int(r["walk_index"]))]


def jobs_for(mode: str, walk: list[int] | None = None) -> list[tuple[str, list[Job]]]:
    """Production: the census cell (run order 1-341, the arrivals) then the rest, capture on. Identity: the identity
    games (or those with the given walk indexes) with the capture off, then on (each cell opened after the last
    passed)."""
    import rust_scripted_shop as rss
    if mode == "production":
        rows = sorted(rss.round32_list("sample"), key=lambda r: int(r["run_order"]))
        census, rest = rows[:CENSUS], rows[CENSUS:]
        assert all(r["a8_boss_arrival"] == "1" for r in census) and not any(r["a8_boss_arrival"] == "1" for r in rest)
        return [(c, [Job(int(r["copy"]), int(r["deal"]), c) for r in rs]) for c, rs in (("census", census),
                                                                                       ("rest", rest))]
    rows = sorted(rss.round32_list("identity30"), key=lambda r: int(r["walk_index"]))
    if walk is not None:
        rows = [r for r in rows if int(r["walk_index"]) in set(walk)]
        if not rows:
            raise SystemExit(f"--walk {walk} selects no identity game")
    return [(c, [Job(int(r["copy"]), int(r["deal"]), c) for r in rows]) for c in ("off", "on")]


# ------------------------------------------------------------------------------------------------ the worker
def worker_main(out: str) -> int:
    """One persistent worker: a JSON job per stdin line ({agent, deal, capture, sub}), a JSON result per stdout line.
    The game plays into a new staged folder `<OUT>/<sub>/staged/<agent>_<deal>_a<n>/` (its line and its capture parts
    under `capture/`); nothing is published until the dispatcher accepts it."""
    import machine
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    import resource
    machine.cap_torch_threads(r31d.WORKER_THREADS)
    resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_LIMIT, FILE_LIMIT))   # code review r2 B5: bounded writes
    win: dict[str, float] = {}
    play = rss.play_seed

    def timed(*a, **kw):
        win["t0"] = time.monotonic()
        try:
            return play(*a, **kw)
        finally:
            win["t1"] = time.monotonic()
    rss.play_seed = timed
    th = dataclasses.asdict(rss.ARM_THRESHOLDS.get(ARM, rss.THRESHOLDS))
    for line in sys.stdin:
        j = json.loads(line)
        base = Path(out) / j["sub"]
        n = 0
        while (part := base / "staged" / f"{j['agent']}_{j['deal']}_a{n}").exists():
            n += 1                                     # a replay never reuses a staged folder
        try:
            rsp.run_job((j["agent"], ARM, 1, (int(j["deal"]),), th), ckpt=str(part), tag=f"_{j['deal']}",
                        capture=bool(j["capture"]), capture_dir=str(part / "capture"))
            f = part / f"{j['agent']}_{ARM}_{j['deal']}.jsonl"
            t_commit = time.monotonic()
            rec = json.loads(f.read_text())
            res = Result(True, str(f), win["t0"], win["t1"], float(rec["seconds"]), t_commit=t_commit)
        except BaseException as e:  # noqa: BLE001 (any failure, a refusal's SystemExit included, is a failed game)
            res = Result(False, error=f"{type(e).__name__}: {e}"[:2000])
        sys.stdout.write(json.dumps(dataclasses.asdict(res)) + "\n")
        sys.stdout.flush()
    return 0


class Runner(ProcessRunner):
    """Round 31's process runner with Round 32's worker command and job payload."""

    def __init__(self, workers: int, out: Path, env: dict[str, str]) -> None:
        super().__init__(workers, out, env, cmd=[sys.executable, "-u", __file__, "worker", "--out", str(out)])
        # each worker leads its own process group; the launcher's guard freezes and kills them by this list (r3 item 6)
        Path(f"{out}.workers").write_text("".join(f"{p.pid}\n" for p in self.procs))

    def start(self, w: int, job: Job) -> None:
        self.send(w, {"agent": job.agent, "deal": job.deal, "capture": job.capture, "sub": job.sub})


# ------------------------------------------------------------------------------------------------ the gate
def game_checker(out: Path) -> Callable[[Job, Result, bytes], list[str]]:
    """The per-game gate on a staged record: the archive replay (a failure, a refused archive reference included,
    returns at once and invalidates the pass); in the identity `on` cell the on/off comparison against the accepted
    `off` line (a mismatch invalidates the pass); with the capture on, the coverage checks, staged as
    `<staged>/coverage.json` beside the line (a failing field is blocked; the game is still accepted)."""
    import round32_check as C

    def check(job: Job, res: Result, data: bytes) -> list[str]:
        lab = f"{job.agent} deal {job.deal}"
        if bad := list_pin_failures():               # a later pin mismatch is a run-level refusal (fix A point 15)
            return [f"pin: {x}" for x in bad]
        try:
            g = json.loads(data)
            same = int(g["row"]["seed"]) == job.deal and bool((g.get("round32") or {}).get("capture")) == job.capture
        except (ValueError, KeyError, TypeError) as e:
            return [f"{lab}: archive: the record cannot be read ({type(e).__name__})"]
        if not same:
            return [f"{lab}: archive: the record is not this job's game or capture flag"]
        try:
            fails = C.archive_failures(job.key, g)
        except BaseException as e:  # noqa: BLE001 (a refused archive reference is an archive failure, never a crash)
            return [f"{lab}: archive: the archive reference was refused ({type(e).__name__}: {e})"[:2000]]
        if fails:
            return [f"archive: {x}" for x in fails]
        if job.cell == "on":
            try:
                off = C.accepted_games(out, "off")[job.key]["line"]
                bad = C.onoff_failures(f"copy {job.copy} deal {job.deal}", off, g)
            except (KeyError, ValueError) as e:
                bad = [f"{lab}: no accepted capture-off line to compare ({type(e).__name__}: {e})"]
            if bad:
                return [f"identity: {x}" for x in bad]
        if job.capture:
            try:                                        # the snapshot's recheck calls the same function (r3 item 4)
                cov = C.coverage_receipt(job.key, g, Path(res.file).parent / "capture")
            except SystemExit as e:                     # a pinned-list refusal (the fixture-list read): run level
                return [f"pin: {lab}: coverage refused a pinned input ({e})"[:2000]]
            (Path(res.file).parent / "coverage.json").write_text(json.dumps(
                {"copy": job.copy, "deal": job.deal, "record_sha256": hashlib.sha256(data).hexdigest(),
                 "fields": cov}, indent=1, sort_keys=True))
        return []
    return check


def publish(out: Path, job: Job, r: dict) -> dict:
    """Move an accepted game from its staged folder into `<cell>/ckpt`, `<cell>/capture` and `<cell>/coverage`, and
    return its acceptance record (the ledger row with every file's sha256). The line moves last, so a crash before the
    ledger row leaves a game a resume replays. A declared part missing from staging (its receipt fails every field) is
    bound absent (`absent`), and the game is still accepted (code review r3 item 4)."""
    staged = Path(r["file"])
    base = out / job.sub
    raw = staged.read_bytes()
    line = json.loads(raw)
    parts = (line.get("round32") or {}).get("parts") or {}
    absent = []
    for part, meta in parts.items():
        src = staged.parent / "capture" / str(meta.get("file"))
        if not src.is_file():                          # the receipt already fails every field: bind the absence
            absent.append(part)
            continue
        dst = base / "capture" / meta["file"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(src, dst)
    cov = None
    if job.capture:                                    # every capture-on line, parts or not (code review r2 B4)
        dst = base / "coverage" / f"{job.agent}_{job.deal}.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged.parent / "coverage.json", dst)
        cov = {"file": f"coverage/{dst.name}", "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
    dst = base / "ckpt" / staged.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(staged, dst)
    return {**r, "file": str(dst), "sha256": hashlib.sha256(raw).hexdigest(), "capture": job.capture,
            "parts": parts, "coverage": cov, **({"absent": sorted(absent)} if absent else {})}


def dir_bytes(p: Path) -> int:
    if p.is_file():
        return p.stat().st_size
    tot = 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                tot += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return tot


class Dispatcher(r31d.Dispatcher):
    """Round 31's scheduler plus the disk cut-off and the host-ledger heartbeat. The disk is sampled every
    DISK_EVERY seconds and again before a game is accepted; at the cut-off dispatch closes ("disk_cap"), in-flight games
    are terminated, and a game that finished over it is recorded "disk_cap", not accepted."""

    def __init__(self, *a, disk: Callable[[], int] = lambda: 0, disk_cap: int = DISK_CAP,
                 heartbeat: Callable[[float], None] = lambda s: None, pins: Callable[[], list[str]] = lambda: [],
                 **kw) -> None:
        super().__init__(*a, **kw)
        self.disk, self.disk_cap, self._disk_t, self.disk_seen = disk, disk_cap, None, 0
        self.heartbeat, self._beat = heartbeat, 0.0
        self.pins = pins

    def _cell_done(self, i: int) -> bool:
        """Round 31's test keyed by (copy, deal) alone; identity mode plays the same games in two cells, so a record
        counts only toward its own cell."""
        name, jobs = self.cells[i]
        keys = {j.key for j in jobs}
        mine = [r for r in self.records if (r["copy"], r["deal"]) in keys and r["cell"] == name]
        return len(mine) == len(keys) and all(r["status"] == "pass" for r in mine)

    def expired(self) -> bool:
        now = self.clock()
        if self._disk_t is None or now - self._disk_t >= DISK_EVERY:
            self._disk_t, self.disk_seen = now, self.disk()
        if self.t_start is not None and self.active(now) - self._beat >= HEARTBEAT_EVERY:
            self._beat = self.active(now)
            self.heartbeat(self._beat)
        if self.closed == "disk_cap" or self.disk_seen >= self.disk_cap:
            self.closed = self.closed or "disk_cap"
            return True
        return super().expired()

    def _finish(self, w: int, res: Result) -> bool:
        """Round 31's check of one finished game, with amendment A2 item 1 and code review r2 B1:
        - a worker error that is not a verified input-pin failure (the dispatcher re-checks every list and model pin
          now) or a capture isolation assertion is a crash: the game is unaccepted (status "crash"), submissions stop,
          in-flight work is terminated and the launch closes "interrupted" (resumable; never invalid);
        - a pin failure, an isolation assertion, or a gate mismatch (archive or on/off) fails the game and invalidates
          the pass, and in-flight work is terminated at once instead of drained."""
        if not res.ok:
            job, t = self.inflight[w]
            pins = self.pins()
            if not pins and ISOLATION_ASSERT not in (res.error or ""):
                del self.inflight[w]
                self._record(self._rec(job, w, t, res, "crash", [
                    f"{job.agent} deal {job.deal}: worker crash before a checked result: {res.error}"[:2000]]))
                self.closed = self.closed or "interrupted"
                self.log({"event": "close", "why": "interrupted", "game": list(job.key), "t": self.clock()})
                self.idle.append(w)
                self._terminate_inflight("worker crash")
                if self.expired():
                    self._expire()
                    return False
                return True
            if pins:
                res = dataclasses.replace(res, error=f"pin: {'; '.join(pins)} (worker: {res.error})"[:2000])
        more = super()._finish(w, res)
        last = self.records[-1] if self.records else None
        if last is not None and last["status"] == "fail":
            self._terminate_inflight("gate mismatch" if res.ok else "invalidating worker error")
        return more

    def _worker_exit(self, w: int, res: Result) -> None:
        """A worker lost outside a checked result: its pipe broke when a game was submitted, or it exited (EOF) with no
        game in flight (code review r3 item 5, A2 item 1). An interrupted launch, as a crash is: submissions stop,
        every in-flight game is terminated at once (never drained) and the launch closes "interrupted" (resumable).
        Round 31's `worker_exit` closure is not used."""
        if w in self.idle:
            self.idle.remove(w)
        self.closed = self.closed or "interrupted"
        self.log({"event": "close", "why": "interrupted", "worker": w, "error": res.error, "t": self.clock()})
        self._terminate_inflight("worker lost")

    def _terminate_inflight(self, why: str) -> None:
        if not self.inflight:
            return
        self.runner.terminate()
        for w2, (job, t) in sorted(self.inflight.items()):
            self._record(self._rec(job, w2, t, None, "terminated", [f"terminated: {why}"]))
        self.inflight.clear()
        self.log({"event": "terminate", "why": why, "t": self.clock()})

    def _record(self, r: dict) -> None:
        if r["status"] == "pass":                        # the cut-off before accepting (code review r1 B5)
            self.disk_seen, self._disk_t = self.disk(), self.clock()
            if self.disk_seen >= self.disk_cap:
                r.update(status="disk_cap", failures=["outputs at the disk cut-off when the game finished"])
                self.closed = self.closed or "disk_cap"
        super()._record(r)


# ------------------------------------------------------------------------------------------------ the host ledger
def host_ledger_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()] if Path(path).exists() else []


_LOCKS: dict[str, list] = {}


class ledger_lock:
    """An exclusive `flock` on `<host ledger>.lock` (code review r2 B5): launch checks and the start row, and settlement,
    run one at a time per host, so two launches never see the same remaining budget. Re-entrant in one process."""

    def __init__(self, path: Path) -> None:
        self.key = str(Path(path).expanduser().resolve()) + ".lock"

    def __enter__(self):
        import fcntl
        held = _LOCKS.get(self.key)
        if held is None:
            Path(self.key).parent.mkdir(parents=True, exist_ok=True)
            f = open(self.key, "a")
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            held = _LOCKS[self.key] = [f, 0]
        held[1] += 1
        return self

    def __exit__(self, *exc) -> None:
        import fcntl
        held = _LOCKS[self.key]
        held[1] -= 1
        if held[1] == 0:
            fcntl.flock(held[0].fileno(), fcntl.LOCK_UN)
            held[0].close()
            del _LOCKS[self.key]


def boot_id() -> str:
    """This boot's id (Linux), or the kernel boot time (the Mac): a process from another boot is dead."""
    try:
        return Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    except OSError:
        import subprocess
        return subprocess.run(["sysctl", "-n", "kern.boottime"], capture_output=True, text=True).stdout.strip()


def append_ledger(path: Path, doc: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        f.write(json.dumps(doc, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())


CHARGED = (None, "stop", "charge", "settle")       # lines that charge active time (None: the build smoke's format)


def prior_active(path: Path, host: str) -> float:
    """Active seconds this host already spent in Phase 1 (identity, smoke and production runs, retries included)."""
    return sum(float(x.get("active_seconds") or 0.0) for x in host_ledger_lines(path)
               if x.get("host") == host and x.get("event") in CHARGED)


def unaccounted(path: Path, host: str) -> list[dict]:
    """Start lines of this host with no stop or settle line: a run that ended without charging its time."""
    lines = [x for x in host_ledger_lines(path) if x.get("host") == host]
    closed = {x.get("run_id") for x in lines if x.get("event") in ("stop", "settle")}
    return [x for x in lines if x.get("event") == "start" and x.get("run_id") not in closed]


def host_outputs(path: Path, host: str) -> set[Path]:
    """Every output the host ledger names on this host, with its launcher files (log, exit marker, pmset text)."""
    outs: set[Path] = {Path(path), Path(f"{Path(path).expanduser().resolve()}.lock")}
    for x in host_ledger_lines(path):
        if x.get("host") != host:
            continue
        for o in [x.get("out"), *(x.get("outs") or [])]:
            if o:
                o = local(o)
                outs |= {o, Path(f"{o}.log"), Path(f"{o}.exit"), Path(f"{o}.workers"), Path(f"{o}_launch_pmset.txt")}
    return outs


def deadline_seconds(hard_hours: float, forecast_hours: float | None, prior: float) -> float:
    """The run's active-time deadline: the earlier of the hard cap and 1.5 x the revised forecast, less the host's
    earlier active time."""
    lim = hard_hours * 3600.0
    if forecast_hours is not None:
        lim = min(lim, FORECAST_FACTOR * forecast_hours * 3600.0)
    return lim - prior


def limit_failures(platform: str, hard: float, forecast: float | None) -> list[str]:
    """Finite positive limits, the hard cap at most the plan's, and a revised forecast at most the cap (plan section
    9: a forecast past the cap runs elsewhere or reports the shortfall; it never launches)."""
    bad = []
    if not finite_positive(hard):
        bad.append(f"the hard cap {hard!r} is not a finite positive number of hours")
    elif hard > HARD_HOURS[platform]:
        bad.append(f"the hard cap {hard} h passes the plan's {HARD_HOURS[platform]} h for {platform}")
    if forecast is not None:
        if not finite_positive(forecast):
            bad.append(f"the forecast {forecast!r} is not a finite positive number of hours")
        elif forecast > min(HARD_HOURS[platform], hard if finite_positive(hard) else 0.0):
            bad.append(f"the forecast {forecast} h passes the {platform} cap: report the shortfall or run elsewhere")
    return bad


# ------------------------------------------------------------------------------------------------ the receipt
def model_pin_failures() -> list[str]:
    try:
        model_pins()
    except SystemExit as e:
        return [str(e)]
    return []


def model_pins() -> dict[int, str]:
    import round29_check as r29
    out = {}
    for k in (1, 2, 3):
        f = ROOT / "runs" / "jackdaw_0.2.3+scoreapi.597d581" / f"shop13c_s{k}" / "final.zip"
        got = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None
        if got != r29.PINS[k]:
            raise SystemExit(f"{f}: sha256 {got} is not copy {k}'s pin")
        out[k] = got
    return out


LISTS = ("sample", "identity30", "rr78_replay20")


def list_pin_failures() -> list[str]:
    """The three Round 32 list files re-hashed from their bytes now (never a memo): each must be its pinned sha256
    (fix A point 15: verified before any job starts and again at every game's gate)."""
    import rust_scripted_shop as rss
    bad = []
    for n in LISTS:
        f = rss.round32_list_path(n)
        got = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None
        if got != rss.ROUND32_LIST_SHA256[n]:
            bad.append(f"list {n}: sha256 {got} is not the pinned {rss.ROUND32_LIST_SHA256[n]}")
    return bad


def center_pin_failures() -> list[str]:
    """The engine's center table (`centers.json`), re-hashed now against `round32_capture.CENTERS_SHA256`: the public
    validator resolves every `ability.extra` against it (code review r3 item 2), so another wheel's table is a pin
    failure, checked before launch and at every worker error."""
    import round32_capture as rc
    from jackdaw.engine import data
    f = data.DATA_DIR / "centers.json"
    got = hashlib.sha256(f.read_bytes()).hexdigest() if f.exists() else None
    return [] if got == rc.CENTERS_SHA256 else [f"jackdaw centers.json: sha256 {got} is not the pinned {rc.CENTERS_SHA256}"]


def list_pins() -> dict[str, str]:
    """The pinned sha256 of each list, after checking each file's bytes against it (refuses a mismatch)."""
    import rust_scripted_shop as rss
    if bad := list_pin_failures():
        raise SystemExit("; ".join(bad))
    return {n: rss.ROUND32_LIST_SHA256[n] for n in LISTS}


def certification(out: Path, platform: str, head: str, models: dict, lists: dict, host_ledger: Path,
                  want_sha: str | None = None) -> tuple[list[str], dict]:
    """An identity certification, rebuilt from its accepted files (code review r2 B1; never read from the manifest's
    report): the finalized accepted-run snapshot of OUT (`round32_check.accepted_snapshot`, with the coverage checks
    re-run on the accepted parts and equal to their receipts) at this platform and head, bound to `host_ledger`;
    the launch binding names these models and lists and no walk; each of the `off` and `on` cells holds exactly the
    frozen 30 identity keys; every accepted line passes the pinned archive comparison again and every pair's on/off
    comparison, recomputed, passes (code review r3 item 1); and the run state (`round32_check.run_status`, through the
    snapshot) is complete: its latest attempt is the manifest's, closed `complete` by a stop row of identity mode at
    this head on one host, and the acceptance ledger holds only identity cells. With `want_sha`, the manifest must be
    those bytes. Returns (failures, evidence): evidence holds the snapshot digest, the acceptance-ledger digest, the
    manifest sha256, the run IDs, the host and the coverage tally per field, for the receipt."""
    import round32_check as C
    out = Path(out).expanduser().resolve()
    mf = out / "manifest.json"
    if not mf.exists():
        return [f"{out}: no identity manifest"], {}
    if want_sha is not None and hashlib.sha256(mf.read_bytes()).hexdigest() != want_sha:
        return [f"{mf}: not the bytes the receipt binds"], {}
    try:
        snap = C.accepted_snapshot(out, recheck_coverage=True, host_ledger=host_ledger)
    except ValueError as e:
        return [f"{out}: {e}"[:1000]], {}
    doc, games = snap["doc"], snap["games"]
    bind = json.loads((out / "launch.json").read_text())
    bad = []
    want = {"mode": "identity", "platform": platform, "head": head, "models": {str(k): v for k, v in models.items()},
            "list_sha256": lists, "walk": None}
    got = {"mode": doc["mode"], "platform": doc["platform"], "head": doc["head"],
           "models": {str(k): v for k, v in (bind.get("models") or {}).items()}, "list_sha256": bind.get("list_sha256"),
           "walk": bind.get("walk")}
    bad += [f"{out}: identity {k} is {got[k]!r}, not {v!r}" for k, v in want.items() if got[k] != v]
    if not C._same_path(doc["host_ledger"], host_ledger):  # noqa: SLF001
        bad.append(f"{out}: the identity run is bound to {doc['host_ledger']}, not the host ledger {host_ledger}")
    if doc["disposition"] != "complete":
        bad.append(f"{out}: the identity run is {doc['disposition']}, not complete")
    keys = set(identity_keys())
    for cell in ("off", "on"):
        for key, g in sorted(games[cell].items()):
            try:
                fails = C.archive_failures(key, g["line"])
            except BaseException as e:  # noqa: BLE001 (a refused archive reference refuses the certification)
                fails = [f"the archive reference was refused ({type(e).__name__}: {e})"]
            if fails:
                bad.append(f"{out}: {cell} line {key} is not its archive replay: {fails[0]}"[:500])
        have = set(games[cell])
        if have != keys:
            bad.append(f"{out}: the {cell} cell holds {len(have & keys)} of the {IDENTITY_PAIRS} frozen identity "
                       f"keys and {len(have - keys)} others")
    tally = {f: {"pass": 0, "fail": []} for f in C.COVERAGE_FIELDS}
    for key in sorted(keys & set(games["off"]) & set(games["on"])):
        if fails := C.onoff_failures(f"copy {key[0]} deal {key[1]}", games["off"][key]["line"],
                                     games["on"][key]["line"]):
            bad.append(f"{out}: identity pair {key} differs: {fails[0]}"[:500])
        for f, ok in (doc["cells"]["on"][f"{key[0]}:{key[1]}"]["coverage"] or {}).items():
            if ok:
                tally[f]["pass"] += 1
            else:
                tally[f]["fail"].append(list(key))
    ev = {"snapshot_digest": doc["digest"], "ledger_sha256": doc["ledger_sha256"],
          "manifest_sha256": hashlib.sha256(mf.read_bytes()).hexdigest(), "run_ids": doc["run_ids"],
          "host": doc["host"], "coverage": tally}
    return bad, ev


def certification_failures(out: Path, platform: str, head: str, models: dict, lists: dict, host_ledger: Path,
                           want_sha: str | None = None) -> list[str]:
    return certification(out, platform, head, models, lists, host_ledger, want_sha)[0]


LEDGER_COPY = "host_ledger_{own}.jsonl"   # the one bound copy of another machine's campaign ledger (r3 item 8)


def ledger_failures(host_ledger: Path, platform: str, own: str) -> list[str]:
    """The campaign ledger rule (code review r2 B5, r3 item 8): certification and production charge the campaign host
    ledger (`HOST_LEDGER`, one per machine), never a fresh file. A certification made on the other machine (`own` !=
    this platform: the Linux certification read on the Mac) is read from the one explicitly bound copy of that
    machine's ledger, `LEDGER_COPY` beside the campaign ledger; any other file, a sibling included, is refused."""
    want = Path(HOST_LEDGER).expanduser().resolve()
    got = Path(host_ledger).expanduser().resolve()
    if own != platform:
        want = want.with_name(LEDGER_COPY.format(own=own))
    return [] if got == want else [f"{host_ledger} is not the campaign host ledger {want} (code review r3 item 8)"]


def charge_rows(host_ledger: Path, host: str, until: float | None = None) -> list[dict]:
    """The host's charge lines (code review r3 item 8: each with its amount) up to `until`, in a canonical order."""
    rows = [{"source_sha256": x.get("source_sha256"), "active_seconds": float(x.get("active_seconds") or 0.0),
             "t": float(x.get("t") or 0.0)} for x in host_ledger_lines(host_ledger)
            if x.get("event") == "charge" and x.get("host") == host and
            (until is None or float(x.get("t", 0.0)) <= until)]
    return sorted(rows, key=lambda r: (str(r["source_sha256"]), r["t"], r["active_seconds"]))


def receipt_failures(raw: bytes | None, sha: str | None, platform: str, hard: float, forecast: float | None,
                     head: str | None = None, host_ledger: Path | None = None, models: dict | None = None) -> list[str]:
    """Production's cap receipt (frozen after the identity reprice), validated against this launch: its bytes hash to
    the given sha256; it names this platform, hard cap and forecast (finite, positive, within the cap), this head, the
    models, the lists and the campaign host ledger; its charges are exactly the ledger's charge lines up to the
    receipt's time (both directions); and each identity certification it binds (Linux, and the Mac for Mac
    production) is rebuilt from its files (`certification`) with the same manifest, snapshot digest and acceptance
    ledger digest the receipt bound."""
    if raw is None or sha is None or forecast is None:
        return ["production needs --cap-receipt, --cap-receipt-sha256 and --forecast-hours (plan section 9)"]
    if hashlib.sha256(raw).hexdigest() != sha:
        return ["the cap receipt's bytes are not the given sha256"]
    try:
        doc = json.loads(raw)
    except ValueError:
        return ["the cap receipt is not JSON"]
    bad = limit_failures(platform, hard, forecast)
    bad += limit_failures(platform, doc.get("hard_hours"), doc.get("forecast_hours"))
    want = {"schema": RECEIPT_SCHEMA, "platform": platform, "hard_hours": hard, "forecast_hours": forecast}
    if head is not None:
        want.update(head=head, list_sha256=list_pins(), models={str(k): v for k, v in (models or {}).items()})
    bad += [f"the cap receipt's {k} is {doc.get(k)!r}, not {v!r}" for k, v in want.items() if doc.get(k) != v]
    if head is not None and (not doc.get("host_ledger") or local(doc["host_ledger"]) != local(host_ledger)):
        bad.append(f"the cap receipt's host ledger {doc.get('host_ledger')!r} is not this launch's {host_ledger}")
    host = f"{platform}:{socket.gethostname()}"
    if head is not None and doc.get("host") != host:  # code review r3 item 8: the real launch host
        bad.append(f"the cap receipt names host {doc.get('host')!r}, not this launch's {host}")
    if head is None or bad:
        return bad
    bad += ledger_failures(host_ledger, platform, platform)
    rp = doc.get("reprice") or {}
    if not rp.get("file") or not local(rp["file"]).exists() or \
            hashlib.sha256(local(rp["file"]).read_bytes()).hexdigest() != rp.get("sha256"):
        bad.append("the cap receipt binds no reprice file, or the file is not the bytes it binds")
    made = doc.get("made_at")
    if not finite_positive(made):
        bad.append("the cap receipt has no time it was made")
    elif json.dumps(doc.get("charged"), sort_keys=True) != \
            json.dumps(charge_rows(host_ledger, host, made), sort_keys=True):
        bad.append(f"the cap receipt's charges are not the charge lines (with their amounts) of {host} in "
                   f"{host_ledger} when it was made")
    idents = {x.get("platform"): x for x in doc.get("identity") or []}
    for p in ["linux"] + (["mac"] if platform == "mac" else []):
        x = idents.get(p)
        if x is None:
            bad.append(f"the cap receipt binds no {p} identity certification")
            continue
        led = local(x.get("host_ledger") or host_ledger)
        bad += ledger_failures(led, platform, p)
        fails, ev = certification(local(x["out"]), p, head, models or {}, list_pins(), led, x.get("manifest_sha256"))
        bad += fails
        if not fails and (ev["snapshot_digest"], ev["ledger_sha256"]) != (x.get("snapshot_digest"),
                                                                          x.get("ledger_sha256")):
            bad.append(f"the {p} certification's accepted files changed since the receipt bound them")
    return bad


def make_receipt(out: Path, platform: str, hard: float, forecast: float, identity_outs: list[Path],
                 host_ledger: Path, reprice: Path) -> str:
    """Write the production receipt from identity certifications rebuilt from their files (`certification`): each
    binds its manifest sha256, snapshot digest and acceptance-ledger digest. The charges are the campaign ledger's
    charge lines of this host now. Returns the receipt's sha256."""
    h, dirty = r31d.head()
    models = model_pins()
    if bad := limit_failures(platform, hard, forecast) + ledger_failures(host_ledger, platform, platform):
        raise SystemExit("; ".join(bad))
    host = f"{platform}:{socket.gethostname()}"
    idents = []
    for o in identity_outs:
        bind = json.loads((Path(o) / "launch.json").read_text())
        p = bind.get("platform")
        ledger = local(bind.get("host_ledger") or host_ledger) if p == platform else \
            Path(HOST_LEDGER).expanduser().with_name(LEDGER_COPY.format(own=p))   # the bound copy (r3 item 8)
        fails, ev = certification(Path(o), p, h, models, list_pins(), ledger)
        if fails or (bad := ledger_failures(ledger, platform, p)):
            raise SystemExit("; ".join(fails or bad))
        idents.append({"platform": p, "out": portable(o), "host_ledger": portable(ledger),
                       "manifest_sha256": ev["manifest_sha256"], "snapshot_digest": ev["snapshot_digest"],
                       "ledger_sha256": ev["ledger_sha256"], "run_ids": ev["run_ids"], "coverage": ev["coverage"]})
    made = time.time()
    doc = {"schema": RECEIPT_SCHEMA, "platform": platform, "hard_hours": hard, "forecast_hours": forecast, "head": h,
           "models": {str(k): v for k, v in models.items()}, "list_sha256": list_pins(),
           "host_ledger": portable(host_ledger), "host": host, "made_at": made,
           "charged": charge_rows(host_ledger, host, made), "identity": idents,
           "reprice": {"file": portable(reprice),
                       "sha256": hashlib.sha256(Path(reprice).read_bytes()).hexdigest()}}
    raw = json.dumps(doc, indent=1, sort_keys=True).encode()
    Path(out).write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


# ------------------------------------------------------------------------------------------------ run
def binding(mode: str, capture_cells: list[str], platform: str, h: str, walk: list[int] | None = None,
            host_ledger: Path | None = None, receipt_sha: str | None = None) -> dict:
    """What a resume must match (plan section 10; code review r1 B5): mode, head, capture flags, models, lists, arm,
    platform, the identity subset, the host ledger and the production receipt."""
    return {"mode": mode, "head": h, "capture": capture_cells, "models": model_pins(), "arm": ARM,
            "list_sha256": list_pins(), "platform": platform, "walk": None if walk is None else sorted(walk),
            "host_ledger": None if host_ledger is None else portable(host_ledger), "cap_receipt_sha256": receipt_sha}


def preset_env_failures() -> list[str]:
    import rust_scripted_shop as rss
    return [f"{e} is set in the launch environment" for e in
            (rss.ROUND29_ADMISSION_ENV, rss.ROUND30_ADMISSION_ENV, rss.ROUND31_ADMISSION_ENV, rss.ROUND32_ADMISSION_ENV)
            if os.environ.get(e)]


def run(mode: str, out: Path, platform: str, workers: int, hard: float, forecast: float | None,
        receipt: Path | None, receipt_sha: str | None, host_ledger: Path, walk: list[int] | None = None,
        runner_factory=None, check=None, clock=time.monotonic, sleep=time.sleep, power=None,
        skip_host_checks: bool = False, dispatcher_kw: dict | None = None) -> int:
    """One launch or resume (module docstring). The keyword arguments after `walk` are test seams: a fake runner,
    checker, clock, power probe and the scheduler's helper call."""
    import round32_check as C
    h, dirty = r31d.head()
    if not skip_host_checks:
        if dirty:
            raise SystemExit("the worktree has uncommitted changes: a Round 32 run plays a committed head only")
        if bad := r31d.host_failures(platform) + preset_env_failures():
            raise SystemExit("; ".join(bad))
    if bad := limit_failures(platform, hard, forecast):
        raise SystemExit("; ".join(bad))
    if mode == "production" and walk is not None:
        raise SystemExit("--walk is for the identity smoke only")
    list_pins()                                        # every list file against its pin before any job (point 15)
    if bad := center_pin_failures():
        raise SystemExit("; ".join(bad))
    if bad := ledger_failures(host_ledger, platform, platform):
        raise SystemExit("; ".join(bad))
    host = f"{platform}:{socket.gethostname()}"
    host_ledger, out = Path(host_ledger).resolve(), Path(out).resolve()   # the ledger names outputs absolutely
    # code review r3 item 6: the cap is cumulative over every output of the host. Between two disk samples each
    # in-flight game writes at most DISK_MARGIN, and each of the TAIL_FILES dispatcher and launcher files grows at most
    # LOG_LIMIT (the launcher's file-size limit), so the cut-off leaves room for all of them.
    cutoff = DISK_CAP - DISK_MARGIN * workers - LOG_LIMIT * TAIL_FILES

    def disk() -> int:
        return sum(dir_bytes(p) for p in host_outputs(host_ledger, host) | {out} if p.exists())
    lock = ledger_lock(host_ledger)
    lock.__enter__()                                   # code review r2 B5: one launch check at a time per host
    try:
        if pend := unaccounted(host_ledger, host):
            raise SystemExit(f"{host_ledger}: run {pend[0].get('run_id')} ({pend[0].get('out')}) started without a stop "
                             f"line; charge it with `settle --run-id` before another launch (code review r1 B5)")
        if mode == "production" and (bad := receipt_failures(
                None if receipt is None else Path(receipt).read_bytes(), receipt_sha, platform, hard, forecast, h,
                host_ledger, model_pins())):
            raise SystemExit("; ".join(bad))
        plog: list[dict] = []
        if platform == "mac" and not skip_host_checks:
            line = r31d.pmset_line()
            plog.append({"event": "launch_pmset", "pmset": line, "t": time.time()})
            if "AC Power" not in line:
                raise SystemExit(f"the Mac is not on AC ({line!r}): ask the owner (AGENTS.md power rule) before a launch")
        cells = jobs_for(mode, walk)
        bind = json.loads(json.dumps(binding(mode, [c for c, _ in cells], platform, h, walk, host_ledger,
                                             receipt_sha if mode == "production" else None)))
        out.mkdir(parents=True, exist_ok=True)
        lf = out / "launch.json"
        state = None
        if lf.exists():                                    # a resume: same binding, a valid pass
            old = json.loads(lf.read_text())
            if (diff := sorted(k for k in set(old) | set(bind) if old.get(k) != bind.get(k))):
                raise SystemExit(f"{out}: a resume under a different {diff} refuses (plan section 10); use a new --out")
            state = C.run_status(out, host_ledger)
            if state["status"] == "invalid":
                raise SystemExit(f"{out}: the pass holds a failed game; an identity or archive mismatch invalidates it")
        try:
            done = {c: set(C.accepted_games(out, c)) for c, _ in cells}
        except ValueError as e:
            raise SystemExit(f"{out}: {e}") from None
        cells = [(c, [j for j in js if j.key not in done[c]]) for c, js in cells]
        prior = prior_active(host_ledger, host)
        deadline = deadline_seconds(hard, forecast, prior)
        run_id = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{uuid.uuid4().hex[:8]}"
        used = disk()
        if any(js for _, js in cells) and (deadline <= 0 or used >= cutoff):
            # code review r3 item 7 (A2 item 1): the caps prevent the resume. A resume of a launched OUT records the
            # refusal, its frozen cap and its charge or disk evidence; that attempt moves the run to its final capped
            # state, which every reader takes from `run_status`. A new OUT launches nothing.
            why = "deadline" if deadline <= 0 else "disk_cap"
            if state is not None and state["status"] not in ("unlaunched", "open"):
                append_ledger(host_ledger, {
                    "event": "refuse", "run_id": run_id, "host": host, "mode": mode, "out": portable(out),
                    "head": h, "t": time.time(), "why": why, "previous": state["status"],
                    "cap": {"hard_hours": hard, "forecast_hours": forecast, "prior_active_seconds": prior,
                            "deadline_seconds": deadline, "disk_bytes": used, "disk_cutoff": cutoff,
                            "disk_cap": DISK_CAP}})
            raise SystemExit(f"{host}: the caps refuse this launch ({why}: {prior / 3600:.2f} h spent, deadline "
                             f"{deadline:.0f} s, outputs {used} of a {cutoff} byte cut-off)")
        if not lf.exists():
            lf.write_text(json.dumps(bind, indent=1, sort_keys=True))
        (out / "ledger.jsonl").touch()
        t_row = time.time()
        append_ledger(host_ledger, {"event": "start", "run_id": run_id, "host": host, "mode": mode, "out": portable(out),
                                    "t": t_row, "head": h, "pid": os.getpid(), "boot_id": boot_id(),
                                    "unit": os.environ.get("ROUND32_UNIT")})
    finally:
        lock.__exit__(None, None, None)

    def log(e: dict) -> None:
        plog.append(e)
        (out / "power_log.json").write_text(json.dumps(plog, indent=1))

    def on_record(r: dict) -> None:
        job = Job(r["copy"], r["deal"], r["cell"])
        r["run_id"] = run_id
        if r["status"] == "pass":
            r.update(publish(out, job, r))
        elif r["status"] == "fail":                  # persisted before the ledger row (code review r1 B4)
            first = {"game": [r["copy"], r["deal"]], "cell": r["cell"], "run_id": run_id, "failures": r["failures"],
                     "t": time.time()}
            try:                                     # the earliest failure is kept; a later one never replaces it
                with open(out / "invalid.json", "x") as f:
                    f.write(json.dumps(first, indent=1))
                log({"event": "first_failure", **first})
            except FileExistsError:
                pass
        with open(out / "ledger.jsonl", "a") as f:
            f.write(json.dumps(r, sort_keys=True) + "\n")

    def heartbeat(active: float) -> None:
        append_ledger(host_ledger, {"event": "heartbeat", "run_id": run_id, "host": host, "out": portable(out),
                                    "active_seconds": active, "t": time.time()})
    env = {"ROUND32_ADMISSION": json.dumps(admission())}
    runner = (runner_factory or (lambda: Runner(workers, out, env)))()
    d = Dispatcher([c for c in cells if c[1]] or [("block", [])], workers, barriers=True,
                   deadline=deadline, clock=clock, runner=runner, check=check or game_checker(out),
                   power=power or r31d.power_probe(platform), sleep=sleep, log=log, on_record=on_record, disk=disk,
                   disk_cap=cutoff, heartbeat=heartbeat,
                   **{"pins": lambda: list_pin_failures() + model_pin_failures() + center_pin_failures(),
                      **(dispatcher_kw or {})})
    t_start = time.time()
    summary: dict = {"records": d.records, "closed": "error", "complete": False, "active_seconds": 0.0}
    try:
        summary = d.run() if any(js for _, js in cells) else {"records": [], "closed": "complete", "complete": True,
                                                               "active_seconds": 0.0, "pauses": []}
    except BaseException as e:  # noqa: BLE001 (the host ledger and manifest are written on every exit path)
        summary["error"] = f"{type(e).__name__}: {e}"[:2000]
        raise
    finally:
        runner.close()
        active = float(summary.get("active_seconds") or d.active(clock()))
        if summary.get("closed") == "interrupted":   # charged as a settled launch is (code review r3 item 5): the
            active = max(active, time.time() - t_row)  # wall time since its start row, never below its active time
        append_ledger(host_ledger, {"event": "stop", "run_id": run_id, "host": host, "mode": mode, "out": portable(out),
                                    "start": t_start, "end": time.time(), "active_seconds": active,
                                    "closed": summary.get("closed"), "games": len(d.records)})
        man = {**bind, "workers": workers, "hard_hours": hard, "forecast_hours": forecast,
               "deadline_seconds": deadline, "prior_active_seconds": prior, "disk_cutoff": cutoff,
               "disk_bytes": d.disk_seen, "power_log": plog, "run_id": run_id,
               **{k: v for k, v in summary.items() if k != "records"}, "n_records": len(d.records)}
        if (out / "invalid.json").exists():          # the earliest failure, with its game key and run ID
            man["first_failure"] = json.loads((out / "invalid.json").read_text())
        (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True, default=str))
        if mode == "identity":                         # its status from the one run state, now the stop row and
            man["identity"] = identity_report(out, walk is None, walk)   # the manifest name this attempt
            (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True, default=str))
    print(json.dumps({k: man.get(k) for k in ("mode", "closed", "complete", "active_seconds")}))
    ok = summary["complete"] and (mode != "identity" or man["identity"]["pass"])
    return 0 if ok else 1


def identity_report(out: Path, certification: bool, walk: list[int] | None = None) -> dict:
    """Plan 5(b): each identity pair off against on (already compared as each `on` game arrived; compared again
    here), the archive acceptance of both cells, coverage per field from the `on` cell's receipts, and the reprice
    inputs (per-game seconds and capture bytes). `certification` is True only for the full frozen 30-pair run; a
    smoke (`--walk`) report never certifies."""
    import round32_check as C
    want = identity_keys() if certification else [j.key for j in jobs_for("identity", walk)[0][1]]
    rep = {"certification": bool(certification), "keys": [list(k) for k in want], "expected": len(want), "pairs": 0,
           "failures": {}, "coverage": {f: {"pass": 0, "fail": []} for f in C.COVERAGE_FIELDS}, "seconds": [],
           "bytes": [], "run_status": C.run_status(out)["status"]}
    try:
        off, on = C.accepted_games(out, "off"), C.accepted_games(out, "on")
    except ValueError as e:
        return {**rep, "pass": False, "error": str(e)[:500]}
    for key in want:
        if key not in off or key not in on:
            continue
        a, b = off[key]["line"], on[key]["line"]
        rep["pairs"] += 1
        if bad := C.onoff_failures(f"copy {key[0]} deal {key[1]}", a, b):
            rep["failures"][f"{key[0]}:{key[1]}"] = bad
        for f, v in ((on[key]["coverage"] or {}).get("fields") or {}).items():
            if v:
                rep["coverage"][f]["fail"].append(list(key))
            else:
                rep["coverage"][f]["pass"] += 1
        rep["seconds"].append({"copy": key[0], "deal": key[1], "off": a["seconds"], "on": b["seconds"]})
        rep["bytes"].append({"copy": key[0], "deal": key[1], "line_off": len(json.dumps(a)),
                             "line_on": len(json.dumps(b)),
                             **{p: m["bytes"] for p, m in (b["round32"]["parts"] or {}).items()}})
    rep["pass"] = rep["pairs"] == len(want) and not rep["failures"] and rep["run_status"] == "complete" and \
        (not certification or (want == identity_keys() and rep["pairs"] == IDENTITY_PAIRS))
    return rep


# ------------------------------------------------------------------------------------------------ launchers
def run_argv(a) -> list[str]:
    argv = ["run", a.mode, "--out", str(a.out), "--platform", a.platform, "--workers", str(a.workers),
            "--hard-hours", str(a.hard_hours), "--host-ledger", str(a.host_ledger)]
    if a.forecast_hours is not None:
        argv += ["--forecast-hours", str(a.forecast_hours)]
    if a.cap_receipt:
        argv += ["--cap-receipt", str(a.cap_receipt), "--cap-receipt-sha256", a.cap_receipt_sha256]
    if a.walk:
        argv += ["--walk", *map(str, a.walk)]
    return argv


def guard_shell(launch: str, out, cap: float | None) -> str:
    """The launcher's guard around one dispatcher (code review r3 item 6 and fix C point 5), the same bash text in the
    Linux unit and the Mac script. It enforces three limits outside the dispatcher process, so a stalled or dead
    dispatcher cannot pass them:
    - files: `ulimit -f` holds every file the dispatcher and its workers write to LOG_LIMIT (rounded down to 1 kB
      blocks; workers lower theirs to FILE_LIMIT), the launcher log included;
    - time: at `cap` seconds after launch (the frozen active-time cap of this launch: wall time bounds active time
      from above, so the launcher acts no later than the cap) it freezes (SIGSTOP) every worker, again each second,
      while the dispatcher stays free to stop at its own deadline and write its stop row and manifest; STOP_GRACE
      seconds later it kills the whole run;
    - lifetime: when the dispatcher exits, however it died, every worker is killed and the exit code goes to OUT.exit.
    A worker is a process in the dispatcher's process group (`set -m` gives it one) other than the dispatcher, or a
    worker process group the dispatcher's runner lists in OUT.workers whose command line names OUT."""
    q = shlex.quote
    wf, o = q(f"{out}.workers"), str(out)
    lines = ["set -m", f"ulimit -f {LOG_LIMIT // 1024}", f"{launch} > {q(f'{out}.log')} 2>&1 &", 'd=$!',
             "sig() {",
             '  for p in $(pgrep -g "$d" 2>/dev/null); do [ "$p" = "$d" ] || kill -"$1" "$p" 2>/dev/null; done',
             f'  if [ -f {wf} ]; then for p in $(cat {wf}); do',
             f'    case "$(ps -o command= -p "$p" 2>/dev/null)" in *{q(o)}*) kill -"$1" -- -"$p" 2>/dev/null;; esac',
             "  done; fi",
             "}"]
    if cap is not None:
        lines += [f"cap={max(0, int(math.floor(cap)))}; end=$((cap + {int(math.ceil(STOP_GRACE))}))",
                  'while kill -0 "$d" 2>/dev/null; do',
                  '  if [ "$SECONDS" -ge "$end" ]; then sig KILL; kill -KILL -- -"$d" 2>/dev/null; break; fi',
                  '  if [ "$SECONDS" -ge "$cap" ]; then sig STOP; fi',
                  "  sleep 1",
                  "done"]
    lines += ['wait "$d"; rc=$?', "sig CONT; sig KILL; kill -KILL -- -\"$d\" 2>/dev/null",
              f"echo $rc > {q(o + '.exit')}"]
    return "\n".join(lines) + "\n"


def linux_unit_cmd(name: str, python: str, argv: list[str], out: Path, cap: float | None = None) -> list[str]:
    """`systemd-run --user` for one run (code review r2 B5, r3 item 6): the unit runs `guard_shell` around the
    dispatcher (workers frozen at `cap`, the run's frozen active-time cap; the whole run killed STOP_GRACE later), its
    LimitFSIZE holds every file to LOG_LIMIT, KillMode=control-group and RuntimeMaxSec (cap + STOP_GRACE) back the guard
    up, and its start row names the unit so `settle` can verify it ended. The exit code goes to OUT.exit."""
    inner = " ".join(shlex.quote(x) for x in [python, "-u", "scripts/round32_dispatch.py", *argv])
    shell = guard_shell(f"nice -n 10 {inner}", out, cap)
    props = ["-p", "KillMode=control-group", "-p", f"LimitFSIZE={LOG_LIMIT}", f"--setenv=ROUND32_UNIT={name}.service"]
    if cap is not None:
        props += ["-p", f"RuntimeMaxSec={int(math.ceil(cap + STOP_GRACE))}"]
    return ["systemd-run", "--user", f"--unit={name}", "--same-dir", "--collect", *props, "bash", "-c", shell]


def mac_script(home: str, python: str, argv: list[str], out: str, cap: float | None = None) -> str:
    """The Mac's detached launcher (Round 31's pattern plus fix C point 5): the AC check text, `caffeinate` while the
    dispatcher lives (it pauses its workers on battery), and `guard_shell`, which gives the Mac the Linux unit's three
    guarantees without systemd: bounded files, workers frozen at the frozen cap, and no worker outliving its
    dispatcher. Generate it on the Mac, so `cap` subtracts the Mac's own charged time."""
    inner = " ".join(shlex.quote(x) for x in [python, "-u", "scripts/round32_dispatch.py", *argv])
    guard = guard_shell(inner, out, cap).replace('d=$!\n', 'd=$!\ncaffeinate -i -w "$d" >/dev/null 2>&1 &\n', 1)
    return ("#!/bin/bash\n# Round 32 dispatcher (scripts/round32_dispatch.py mac-script); exit code in OUT.exit\n"
            f"cd {shlex.quote(home)} || exit 99\n"
            f"pmset -g batt > {shlex.quote(out + '_launch_pmset.txt')}\n" + guard)


def charge(host_ledger: Path, source: Path, host: str, root: Path | None = None) -> dict:
    """Charge an earlier ledger's active time (the build smoke's) to this host's Phase 1 ledger, once per source. Its
    relative output paths resolve against `root` (the checkout the runs started in; default the working directory),
    so their bytes count toward the host's disk cap."""
    with ledger_lock(host_ledger):
        return _charge(host_ledger, source, host, root)


def _charge(host_ledger: Path, source: Path, host: str, root: Path | None) -> dict:
    raw = Path(source).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if any(x.get("event") == "charge" and x.get("source_sha256") == sha for x in host_ledger_lines(host_ledger)):
        raise SystemExit(f"{source} (sha256 {sha[:12]}) is already charged in {host_ledger}")
    lines = [json.loads(x) for x in raw.decode().splitlines() if x.strip()]
    mine = [x for x in lines if x.get("host") == host and x.get("event") in CHARGED]
    if not mine:
        raise SystemExit(f"{source}: no charged line of host {host}")
    root = Path(root or os.getcwd())
    outs = sorted({portable(root / x["out"]) for x in mine if x.get("out")})
    doc = {"event": "charge", "host": host, "source": str(Path(source).resolve()), "source_sha256": sha,
           "active_seconds": sum(float(x.get("active_seconds") or 0.0) for x in mine), "runs": len(mine),
           "outs": outs, "t": time.time()}
    append_ledger(host_ledger, doc)
    return doc


def run_processes(out: str) -> list[str]:
    """Live processes of a run on this host: a dispatcher or worker command line whose `--out` resolves (against the
    process's working directory) to the run's output folder, however it was typed."""
    import subprocess
    want, me = local(out), os.getpid()
    found = []
    for x in subprocess.run(["ps", "-eo", "pid=,args="], capture_output=True, text=True).stdout.splitlines():
        pid, _, args = x.strip().partition(" ")
        argv = args.split()
        if not pid.isdigit() or int(pid) == me or "--out" not in argv or \
                not any(a.endswith("round32_dispatch.py") for a in argv):
            continue
        i = argv.index("--out") + 1
        try:
            cwd = Path(os.readlink(f"/proc/{pid}/cwd"))
        except OSError:
            cwd = Path.cwd()
        if i < len(argv) and (cwd / Path(argv[i]).expanduser()).resolve() == want:
            found.append(x.strip())
    return found


def unit_end(unit: str | None) -> tuple[bool, float | None]:
    """(the unit is still active, the wall time it went inactive) for a systemd user unit; (False, None) without one."""
    import subprocess
    if not unit:
        return False, None
    r = subprocess.run(["systemctl", "--user", "show", unit, "-p", "ActiveState", "-p", "InactiveEnterTimestamp",
                        "--timestamp=unix"], capture_output=True, text=True)
    kv = dict(x.split("=", 1) for x in r.stdout.splitlines() if "=" in x)
    active = kv.get("ActiveState") in ("active", "activating", "deactivating", "reloading")
    ts = kv.get("InactiveEnterTimestamp", "").lstrip("@")
    return active, float(ts) if ts.replace(".", "", 1).isdigit() else None


def settle(host_ledger: Path, run_id: str, *, now=time.time, alive=None, unit=unit_end, procs=run_processes) -> dict:
    """Charge a run that started without a stop line (code review r2 B5), only after verifying that its dispatcher and
    workers are gone: another boot, or (same boot) its dispatcher PID dead, no process naming its output, and its
    systemd unit (if any) inactive. The charge is the wall time from its start to the verified end: the unit's
    inactive time when systemd recorded it, else now (an upper bound on active time). Run under the ledger lock."""
    def pid_alive(pid) -> bool:
        try:
            os.kill(int(pid), 0)
        except (ProcessLookupError, ValueError, TypeError):
            return False
        except PermissionError:
            return True
        return True
    alive = alive or pid_alive
    with ledger_lock(host_ledger):
        lines = host_ledger_lines(host_ledger)
        start = next((x for x in lines if x.get("event") == "start" and x.get("run_id") == run_id), None)
        if start is None or any(x.get("run_id") == run_id and x.get("event") in ("stop", "settle") for x in lines):
            raise SystemExit(f"{host_ledger}: run {run_id} has no open start line")
        if start.get("host") != f"{start.get('host', '').split(':')[0]}:{socket.gethostname()}":
            raise SystemExit(f"run {run_id} ran on {start.get('host')}: settle it on that host")
        same_boot = start.get("boot_id") is None or start.get("boot_id") == boot_id()
        active_unit, ended = unit(start.get("unit"))
        live = procs(start["out"]) if same_boot else []
        if same_boot and (start.get("pid") is None or alive(start["pid"]) or live or active_unit):
            raise SystemExit(f"run {run_id} is not verified ended (pid {start.get('pid')} alive, {len(live)} processes "
                             f"name its output, unit active {active_unit}): stop it before settling")
        # the launcher's units are --collect: systemd forgets one once it ends, so `ended` is normally None and the
        # charge runs to now (an overcharge that grows with the delay before settling, never an undercharge)
        end = ended if ended is not None and ended >= float(start["t"]) else now()
        doc = {"event": "settle", "run_id": run_id, "host": start["host"], "mode": start.get("mode"),
               "out": start["out"], "active_seconds": max(0.0, end - float(start["t"])),
               "basis": "wall time from start to the unit's end" if end == ended else
               "wall time from start to the verified end (now)", "t": now()}
        append_ledger(host_ledger, doc)
    return doc


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def run_args(p):
        p.add_argument("mode", choices=MODES)
        p.add_argument("--out", type=Path, required=True)
        p.add_argument("--platform", choices=("linux", "mac"), required=True)
        p.add_argument("--workers", type=int, required=True)
        p.add_argument("--hard-hours", type=float, required=True)
        p.add_argument("--forecast-hours", type=float)
        p.add_argument("--cap-receipt", type=Path)
        p.add_argument("--cap-receipt-sha256")
        p.add_argument("--host-ledger", type=Path, default=HOST_LEDGER)
        p.add_argument("--walk", type=int, nargs="+")
    run_args(sub.add_parser("run"))
    lp = sub.add_parser("launch-linux")
    run_args(lp)
    lp.add_argument("--unit", required=True)
    lp.add_argument("--python", default=sys.executable)
    mp = sub.add_parser("mac-script")
    run_args(mp)
    mp.add_argument("--home", required=True)
    mp.add_argument("--python", required=True)
    mp.add_argument("--script", type=Path, required=True)
    w = sub.add_parser("worker")
    w.add_argument("--out", required=True)
    pp = sub.add_parser("prefix")
    pp.add_argument("out", type=Path)
    rp = sub.add_parser("make-receipt")
    rp.add_argument("--out", type=Path, required=True)
    rp.add_argument("--platform", choices=("linux", "mac"), required=True)
    rp.add_argument("--hard-hours", type=float, required=True)
    rp.add_argument("--forecast-hours", type=float, required=True)
    rp.add_argument("--identity-out", type=Path, nargs="+", required=True)
    rp.add_argument("--host-ledger", type=Path, default=HOST_LEDGER)
    rp.add_argument("--reprice", type=Path, required=True)
    cp = sub.add_parser("charge")
    cp.add_argument("--from", dest="source", type=Path, required=True)
    cp.add_argument("--host", required=True)
    cp.add_argument("--host-ledger", type=Path, default=HOST_LEDGER)
    cp.add_argument("--root", type=Path)
    sp = sub.add_parser("settle")
    sp.add_argument("--run-id", required=True)
    sp.add_argument("--host-ledger", type=Path, default=HOST_LEDGER)
    a = ap.parse_args(argv)
    if a.cmd == "worker":
        return worker_main(a.out)
    if a.cmd == "prefix":
        import round32_check as C
        try:
            res = C.prefix_report(a.out)
        except ValueError as e:
            raise SystemExit(str(e)) from None
        (a.out / "prefix.json").write_text(json.dumps(res, indent=1, sort_keys=True))
        print(json.dumps({f: {k: v for k, v in r.items() if k not in ("weights", "blocked", "prefix_deals")}
                          for f, r in res["fields"].items()}, indent=1))
        return 0
    if a.cmd == "make-receipt":
        print(make_receipt(a.out, a.platform, a.hard_hours, a.forecast_hours, a.identity_out, a.host_ledger,
                           a.reprice))
        return 0
    if a.cmd == "charge":
        print(json.dumps(charge(a.host_ledger, a.source, a.host, a.root)))
        return 0
    if a.cmd == "settle":
        print(json.dumps(settle(a.host_ledger, a.run_id)))
        return 0
    if a.walk is not None and a.mode != "identity":
        raise SystemExit("--walk is for the identity smoke only")
    if a.cmd == "launch-linux":
        import subprocess
        host = f"{a.platform}:{socket.gethostname()}"
        cap = deadline_seconds(a.hard_hours, a.forecast_hours, prior_active(a.host_ledger, host))
        a.out = (ROOT / a.out).resolve()     # one absolute OUT for the dispatcher, its workers and the guard's match
        cmd = linux_unit_cmd(a.unit, a.python, run_argv(a), a.out, cap)
        print(" ".join(shlex.quote(x) for x in cmd))
        return subprocess.run(cmd, cwd=ROOT).returncode
    if a.cmd == "mac-script":
        host = f"{a.platform}:{socket.gethostname()}"
        cap = deadline_seconds(a.hard_hours, a.forecast_hours, prior_active(a.host_ledger, host))
        a.out = (Path(a.home).expanduser() / a.out).resolve()   # one absolute OUT (the script runs in --home)
        a.script.write_text(mac_script(a.home, a.python, run_argv(a), str(a.out), cap))
        print(f"ssh mac 'nohup bash {a.script} >/dev/null 2>&1 &'")
        return 0
    return run(a.mode, a.out, a.platform, a.workers, a.hard_hours, a.forecast_hours, a.cap_receipt,
               a.cap_receipt_sha256, a.host_ledger, a.walk)


if __name__ == "__main__":
    sys.exit(main())
