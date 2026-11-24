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
without a stop or settle line refuses the next launch until `settle` charges it. The deadline is the earlier of the
hard cap and 1.5 x the revised forecast, less the host's charged time. The 1 GB cap counts every output the ledger
names on this host (outputs, launcher logs, exit markers, the ledger itself); dispatch closes at the cut-off
`DISK_CAP - DISK_MARGIN x workers` (a margin per in-flight game, so writes between samples stay under the cap), and a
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
DISK_MARGIN = 16 * 10**6              # per in-flight game: bounds writes between disk samples (a game writes < 1 MB)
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
    machine.cap_torch_threads(r31d.WORKER_THREADS)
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
            try:
                cap = C.load_capture(g, Path(res.file).parent / "capture")
                cov = C.coverage_failures(job.key, g, cap)
            except BaseException as e:  # noqa: BLE001 (any coverage error is a field failure, never a pass failure)
                cov = {f: [f"{lab}: coverage could not run ({type(e).__name__}: {e})"[:500]] for f in C.COVERAGE_FIELDS}
            (Path(res.file).parent / "coverage.json").write_text(json.dumps(
                {"copy": job.copy, "deal": job.deal, "record_sha256": hashlib.sha256(data).hexdigest(),
                 "fields": cov}, indent=1, sort_keys=True))
        return []
    return check


def publish(out: Path, job: Job, r: dict) -> dict:
    """Move an accepted game from its staged folder into `<cell>/ckpt`, `<cell>/capture` and `<cell>/coverage`, and
    return its acceptance record (the ledger row with every file's sha256). The line moves last, so a crash before the
    ledger row leaves a game a resume replays."""
    staged = Path(r["file"])
    base = out / job.sub
    raw = staged.read_bytes()
    line = json.loads(raw)
    parts = (line.get("round32") or {}).get("parts") or {}
    for meta in parts.values():
        dst = base / "capture" / meta["file"]
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged.parent / "capture" / meta["file"], dst)
    cov = None
    if parts:
        dst = base / "coverage" / f"{job.agent}_{job.deal}.json"
        dst.parent.mkdir(parents=True, exist_ok=True)
        os.replace(staged.parent / "coverage.json", dst)
        cov = {"file": f"coverage/{dst.name}", "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()}
    dst = base / "ckpt" / staged.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    os.replace(staged, dst)
    return {**r, "file": str(dst), "sha256": hashlib.sha256(raw).hexdigest(), "capture": job.capture,
            "parts": parts, "coverage": cov}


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
                 heartbeat: Callable[[float], None] = lambda s: None, **kw) -> None:
        super().__init__(*a, **kw)
        self.disk, self.disk_cap, self._disk_t, self.disk_seen = disk, disk_cap, None, 0
        self.heartbeat, self._beat = heartbeat, 0.0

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
    outs: set[Path] = {Path(path)}
    for x in host_ledger_lines(path):
        if x.get("host") != host:
            continue
        for o in [x.get("out"), *(x.get("outs") or [])]:
            if o:
                o = local(o)
                outs |= {o, Path(f"{o}.log"), Path(f"{o}.exit"), Path(f"{o}_launch_pmset.txt")}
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


def list_pins() -> dict[str, str]:
    import rust_scripted_shop as rss
    return {n: rss.ROUND32_LIST_SHA256[n] for n in ("sample", "identity30", "rr78_replay20")}


def certification_failures(out: Path, platform: str, head: str, models: dict, lists: dict, host_ledger: Path,
                           want_sha: str | None = None) -> list[str]:
    """An identity certification output, reopened (never trusted from a copy): its manifest (and, with `want_sha`,
    its bytes) and its report pass on the frozen 30 pairs at this head, models and lists on the platform; the run is
    not invalid; and the run's start and stop lines are in the bound host ledger."""
    import round32_check as C
    out = Path(out)
    mf = out / "manifest.json"
    if not mf.exists():
        return [f"{out}: no identity manifest"]
    raw = mf.read_bytes()
    if want_sha is not None and hashlib.sha256(raw).hexdigest() != want_sha:
        return [f"{mf}: not the bytes the receipt binds"]
    man = json.loads(raw)
    rep = man.get("identity") or {}
    bad = []
    want = {"mode": "identity", "platform": platform, "head": head, "models": {str(k): v for k, v in models.items()},
            "list_sha256": lists, "walk": None}
    got = {"mode": man.get("mode"), "platform": man.get("platform"), "head": man.get("head"),
           "models": {str(k): v for k, v in (man.get("models") or {}).items()}, "list_sha256": man.get("list_sha256"),
           "walk": man.get("walk")}
    bad += [f"{out}: identity {k} is {got[k]!r}, not {v!r}" for k, v in want.items() if got[k] != v]
    if not (rep.get("certification") and rep.get("pass") and rep.get("pairs") == IDENTITY_PAIRS and
            [tuple(k) for k in rep.get("keys") or []] == identity_keys()):
        bad.append(f"{out}: not a passing certification of the frozen {IDENTITY_PAIRS} identity pairs")
    if C.run_status(out)["status"] != "complete":
        bad.append(f"{out}: the identity run is {C.run_status(out)['status']}, not complete")
    runs = [x for x in host_ledger_lines(host_ledger) if x.get("out") and local(x["out"]) == out.resolve()]
    if not any(x.get("event") == "start" for x in runs) or not any(x.get("event") == "stop" for x in runs):
        bad.append(f"{out}: the identity run is not charged in the host ledger {host_ledger}")
    return bad


def receipt_failures(raw: bytes | None, sha: str | None, platform: str, hard: float, forecast: float | None,
                     head: str | None = None, host_ledger: Path | None = None, models: dict | None = None) -> list[str]:
    """Production's cap receipt (frozen after the identity reprice), validated against this launch: its bytes hash to
    the given sha256; it names this platform, hard cap and forecast (finite, positive, within the cap), this head, the
    models, the lists and the bound host ledger; every ledger it charged is in that ledger; and each identity
    certification it binds (Linux, and the Mac for Mac production) passes `certification_failures`."""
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
    if head is None or bad:
        return bad
    rp = doc.get("reprice") or {}
    if not rp.get("file") or not local(rp["file"]).exists() or \
            hashlib.sha256(local(rp["file"]).read_bytes()).hexdigest() != rp.get("sha256"):
        bad.append("the cap receipt binds no reprice file, or the file is not the bytes it binds")
    lines = host_ledger_lines(host_ledger)
    charged = {x.get("source_sha256") for x in lines if x.get("event") == "charge"}
    bad += [f"the charged ledger {s} is not in {host_ledger}" for s in doc.get("charged") or [] if s not in charged]
    idents = {x.get("platform"): x for x in doc.get("identity") or []}
    for p in ["linux"] + (["mac"] if platform == "mac" else []):
        x = idents.get(p)
        if x is None:
            bad.append(f"the cap receipt binds no {p} identity certification")
            continue
        bad += certification_failures(local(x["out"]), p, head, models or {}, list_pins(),
                                      local(x.get("host_ledger") or host_ledger), x.get("manifest_sha256"))
    return bad


def make_receipt(out: Path, platform: str, hard: float, forecast: float, identity_outs: list[Path],
                 host_ledger: Path, charged: list[str], reprice: Path) -> str:
    """Write the production receipt from checked identity outputs (each reopened and verified); returns its sha256."""
    h, dirty = r31d.head()
    models = model_pins()
    if bad := limit_failures(platform, hard, forecast):
        raise SystemExit("; ".join(bad))
    idents = []
    for o in identity_outs:
        man = json.loads((Path(o) / "manifest.json").read_text())
        p = man.get("platform")
        ledger = local(man.get("host_ledger") or host_ledger)
        if bad := certification_failures(Path(o), p, h, models, list_pins(), ledger):
            raise SystemExit("; ".join(bad))
        idents.append({"platform": p, "out": portable(o), "host_ledger": portable(ledger),
                       "manifest_sha256": hashlib.sha256((Path(o) / "manifest.json").read_bytes()).hexdigest()})
    doc = {"schema": RECEIPT_SCHEMA, "platform": platform, "hard_hours": hard, "forecast_hours": forecast, "head": h,
           "models": {str(k): v for k, v in models.items()}, "list_sha256": list_pins(),
           "host_ledger": portable(host_ledger), "charged": list(charged), "identity": idents,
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
    host = f"{platform}:{socket.gethostname()}"
    host_ledger, out = Path(host_ledger).resolve(), Path(out).resolve()   # the ledger names outputs absolutely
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
    if lf.exists():                                    # a resume: same binding, a valid pass
        old = json.loads(lf.read_text())
        if (diff := sorted(k for k in set(old) | set(bind) if old.get(k) != bind.get(k))):
            raise SystemExit(f"{out}: a resume under a different {diff} refuses (plan section 10); use a new --out")
        if C.run_status(out)["status"] == "invalid":
            raise SystemExit(f"{out}: the pass holds a failed game; an identity or archive mismatch invalidates it")
    else:
        lf.write_text(json.dumps(bind, indent=1, sort_keys=True))
    (out / "ledger.jsonl").touch()
    try:
        done = {c: set(C.accepted_games(out, c)) for c, _ in cells}
    except ValueError as e:
        raise SystemExit(f"{out}: {e}") from None
    cells = [(c, [j for j in js if j.key not in done[c]]) for c, js in cells]
    prior = prior_active(host_ledger, host)
    deadline = deadline_seconds(hard, forecast, prior)
    if deadline <= 0:
        raise SystemExit(f"{host} has no active time left under the cap ({prior / 3600:.2f} h spent)")
    run_id = f"{time.strftime('%Y%m%dT%H%M%S', time.gmtime())}-{uuid.uuid4().hex[:8]}"
    append_ledger(host_ledger, {"event": "start", "run_id": run_id, "host": host, "mode": mode, "out": portable(out),
                                "t": time.time(), "head": h})
    cutoff = DISK_CAP - DISK_MARGIN * workers

    def disk() -> int:
        return sum(dir_bytes(p) for p in host_outputs(host_ledger, host) | {out} if p.exists())

    def log(e: dict) -> None:
        plog.append(e)
        (out / "power_log.json").write_text(json.dumps(plog, indent=1))

    def on_record(r: dict) -> None:
        job = Job(r["copy"], r["deal"], r["cell"])
        if r["status"] == "pass":
            r.update(publish(out, job, r))
        elif r["status"] == "fail":                  # persisted before the ledger row (code review r1 B4)
            (out / "invalid.json").write_text(json.dumps({"game": [r["copy"], r["deal"]], "cell": r["cell"],
                                                          "failures": r["failures"], "t": time.time()}, indent=1))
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
                   disk_cap=cutoff, heartbeat=heartbeat, **(dispatcher_kw or {}))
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
        append_ledger(host_ledger, {"event": "stop", "run_id": run_id, "host": host, "mode": mode, "out": portable(out),
                                    "start": t_start, "end": time.time(), "active_seconds": active,
                                    "closed": summary.get("closed"), "games": len(d.records)})
        man = {**bind, "workers": workers, "hard_hours": hard, "forecast_hours": forecast,
               "deadline_seconds": deadline, "prior_active_seconds": prior, "disk_cutoff": cutoff,
               "disk_bytes": d.disk_seen, "power_log": plog, "run_id": run_id,
               **{k: v for k, v in summary.items() if k != "records"}, "n_records": len(d.records)}
        if mode == "identity":                         # the status this exit gives (the manifest is not yet written)
            status = "invalid" if (out / "invalid.json").exists() else "complete" if summary.get("complete") else \
                "capped" if summary.get("closed") in C.CAPPED else "incomplete"
            man["identity"] = identity_report(out, walk is None, walk, status)
        (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True, default=str))
    print(json.dumps({k: man.get(k) for k in ("mode", "closed", "complete", "active_seconds")}))
    ok = summary["complete"] and (mode != "identity" or man["identity"]["pass"])
    return 0 if ok else 1


def identity_report(out: Path, certification: bool, walk: list[int] | None = None, status: str | None = None) -> dict:
    """Plan 5(b): each identity pair off against on (already compared as each `on` game arrived; compared again
    here), the archive acceptance of both cells, coverage per field from the `on` cell's receipts, and the reprice
    inputs (per-game seconds and capture bytes). `certification` is True only for the full frozen 30-pair run; a
    smoke (`--walk`) report never certifies."""
    import round32_check as C
    want = identity_keys() if certification else [j.key for j in jobs_for("identity", walk)[0][1]]
    rep = {"certification": bool(certification), "keys": [list(k) for k in want], "expected": len(want), "pairs": 0,
           "failures": {}, "coverage": {f: {"pass": 0, "fail": []} for f in C.COVERAGE_FIELDS}, "seconds": [],
           "bytes": [], "run_status": status or C.run_status(out)["status"]}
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


# ------------------------------------------------------------------------------------------------ prefix acceptance
def prefix_weights(passing: Callable[[tuple[int, int]], bool]) -> dict:
    """Plan 3.1 (Sol B6) for one field: `passing(key)` is True when the game is accepted and passes that field's
    coverage. Returns {"census_complete", "census_missing", "k", "prefix_deals", "combined_gate", "weights"}: when
    all 341 Ante 8 Boss arrivals pass, the longest complete-deal prefix of the 500 deals in hash order (k deals,
    arrival-complete deals included) is accepted, arrivals weigh 1 and each prefix non-arrival game 1,000 / k; a
    zero-length prefix keeps the census weights and withholds the combined gate; with an incomplete census the combined
    weights are withheld (`weights` None) and the missing games are listed."""
    import rust_scripted_shop as rss
    rows = rss.round32_list("sample")
    arrivals = [(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"]
    missing = [k for k in arrivals if not passing(k)]
    if missing:
        return {"census_complete": False, "census_missing": missing, "k": None, "prefix_deals": [],
                "combined_gate": False, "weights": None}
    by_deal: dict[int, list[dict]] = {}
    for r in rows:
        if r["in_500"] == "1":
            by_deal.setdefault(int(r["deal"]), []).append(r)
    order = sorted(by_deal, key=lambda d: int(by_deal[d][0]["hash_rank"]))
    k = 0
    for d in order:
        if not all(passing((int(r["copy"]), d)) for r in by_deal[d]):
            break
        k += 1
    weights = {key: 1.0 for key in arrivals}
    for d in order[:k]:
        for r in by_deal[d]:
            if r["a8_boss_arrival"] != "1":
                weights[(int(r["copy"]), d)] = 1000.0 / k
    return {"census_complete": True, "census_missing": [], "k": k, "prefix_deals": order[:k], "combined_gate": k > 0,
            "weights": weights}


def prefix_report(out: Path) -> dict:
    """The checked census and prefix per coverage field of a production OUT (schema `round32-prefix-v1`; read it with
    `round32_check.read_prefix`). Refuses an invalid pass. A field's `blocked` games are accepted games whose coverage
    failed that field, with their design weight."""
    import round32_check as C
    import rust_scripted_shop as rss
    st = C.run_status(out)
    if st["status"] == "invalid":
        raise SystemExit(f"{out}: the pass is invalid; no prefix is read")
    acc = C.accepted_games(out, "block")
    design = {(int(r["copy"]), int(r["deal"])): float(r["design_weight"]) for r in rss.round32_list("sample")}
    fields = {}
    for field in C.COVERAGE_FIELDS:
        ok = {k for k, g in acc.items() if g["coverage"] is not None and not g["coverage"]["fields"][field]}
        p = prefix_weights(lambda k, ok=ok: k in ok)
        fields[field] = {**p, "census_missing": [list(x) for x in p["census_missing"]],
                         "weights": None if p["weights"] is None else
                         {f"{a}:{b}": w for (a, b), w in sorted(p["weights"].items())},
                         "blocked": {f"{a}:{b}": design[(a, b)] for (a, b) in sorted(set(acc) - ok)}}
    return {"schema": C.PREFIX_SCHEMA, "out": str(out),
            "run": {k: st.get(k) for k in ("status", "closed", "ledger_sha256")}, "fields": fields}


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


def linux_unit_cmd(name: str, python: str, argv: list[str], out: Path) -> list[str]:
    """`systemd-run --user` for one run; the unit's shell writes the exit code to OUT.exit."""
    inner = " ".join(shlex.quote(x) for x in [python, "-u", "scripts/round32_dispatch.py", *argv])
    log = shlex.quote(f"{out}.log")
    shell = f"nice -n 10 {inner} > {log} 2>&1; echo $? > {shlex.quote(str(out) + '.exit')}"
    return ["systemd-run", "--user", f"--unit={name}", "--same-dir", "--collect", "bash", "-c", shell]


def mac_script(home: str, python: str, argv: list[str], out: str) -> str:
    """The Mac's detached launcher (Round 31's pattern): caffeinate, the dispatcher (which pauses its workers on
    battery), the exit marker."""
    inner = " ".join(shlex.quote(x) for x in [python, "-u", "scripts/round32_dispatch.py", *argv])
    return ("#!/bin/bash\n# Round 32 dispatcher (scripts/round32_dispatch.py mac-script); exit code in OUT.exit\n"
            f"cd {shlex.quote(home)} || exit 99\n"
            f"pmset -g batt > {shlex.quote(out + '_launch_pmset.txt')}\n"
            f"caffeinate -i {inner} > {shlex.quote(out + '.log')} 2>&1\n"
            f"echo $? > {shlex.quote(out + '.exit')}\n")


def charge(host_ledger: Path, source: Path, host: str, root: Path | None = None) -> dict:
    """Charge an earlier ledger's active time (the build smoke's) to this host's Phase 1 ledger, once per source. Its
    relative output paths resolve against `root` (the checkout the runs started in; default the working directory),
    so their bytes count toward the host's disk cap."""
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


def settle(host_ledger: Path, run_id: str) -> dict:
    """Charge a run that started without a stop line: its last heartbeat's active seconds plus one heartbeat interval,
    or, with no heartbeat, the wall time from its start to the newest file under its output (an upper bound)."""
    lines = host_ledger_lines(host_ledger)
    start = next((x for x in lines if x.get("event") == "start" and x.get("run_id") == run_id), None)
    if start is None or any(x.get("run_id") == run_id and x.get("event") in ("stop", "settle") for x in lines):
        raise SystemExit(f"{host_ledger}: run {run_id} has no open start line")
    beats = [float(x["active_seconds"]) for x in lines if x.get("event") == "heartbeat" and x.get("run_id") == run_id]
    if beats:
        active, basis = max(beats) + HEARTBEAT_EVERY, "last heartbeat + one interval"
    else:
        newest = max((os.lstat(os.path.join(r, f)).st_mtime for r, _d, fs in os.walk(local(start["out"])) for f in fs),
                     default=float(start["t"]))
        active, basis = max(0.0, newest - float(start["t"])), "wall time to the newest output file"
    doc = {"event": "settle", "run_id": run_id, "host": start["host"], "mode": start.get("mode"), "out": start["out"],
           "active_seconds": active, "basis": basis, "t": time.time()}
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
    rp.add_argument("--charged", nargs="*", default=[])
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
        res = prefix_report(a.out)
        (a.out / "prefix.json").write_text(json.dumps(res, indent=1, sort_keys=True))
        print(json.dumps({f: {k: v for k, v in r.items() if k not in ("weights", "blocked", "prefix_deals")}
                          for f, r in res["fields"].items()}, indent=1))
        return 0
    if a.cmd == "make-receipt":
        print(make_receipt(a.out, a.platform, a.hard_hours, a.forecast_hours, a.identity_out, a.host_ledger,
                           a.charged, a.reprice))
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
        cmd = linux_unit_cmd(a.unit, a.python, run_argv(a), a.out)
        print(" ".join(shlex.quote(x) for x in cmd))
        return subprocess.run(cmd, cwd=ROOT).returncode
    if a.cmd == "mac-script":
        a.script.write_text(mac_script(a.home, a.python, run_argv(a), str(a.out)))
        print(f"ssh mac 'nohup bash {a.script} >/dev/null 2>&1 &'")
        return 0
    return run(a.mode, a.out, a.platform, a.workers, a.hard_hours, a.forecast_hours, a.cap_receipt,
               a.cap_receipt_sha256, a.host_ledger, a.walk)


if __name__ == "__main__":
    sys.exit(main())
