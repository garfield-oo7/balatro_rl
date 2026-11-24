"""Round 32 dispatcher and launchers (round32_plan.md v4 sections 3.1, 5, 9 and 10; build brief deliverable 3).

**Scheduler.** Round 31's (`round31_dispatch.Dispatcher`): W persistent workers, one game at a time; a worker gets its
next game only after its last record passed the per-game gate; the active-time deadline terminates in-flight games;
the Mac's power probe pauses every worker (SIGSTOP) while on battery, and paused time is not active time.

**Games.** Production plays `lists/sample.tsv` in run order (rows 1-341 are the Ante 8 Boss census, then the other
games of the 500 deals in hash order), capture on. Identity mode plays the 30 games of `lists/identity30.tsv` with the
capture off (`OUT/off`) and then on (`OUT/on`), and compares each pair (`round32_check.onoff_failures`). Every game
runs under the route S admission (`rust_scripted_shop.round32_admits`).

**The per-game gate.** A game is quarantined until its record passes the archive replay (`round32_check.
archive_failures`); a mismatch closes dispatch and the pass is invalid. With the capture on, the coverage checks run
too and are written to `OUT/coverage/`; a coverage failure blocks that field only (plan 5(c)), it does not stop the pass.

**Caps.** The deadline of a run is the earlier of the host's hard cap and 1.5 x the revised forecast (the cap receipt,
frozen after the identity reprice; production refuses without it), both less the active time this host already spent
in Phase 1 (`--host-ledger`, one line per run, retries included). The 1 GB cap counts every output directory the host
ledger names plus this run's; reaching it closes dispatch and terminates in-flight games, as the deadline does.

**Resume.** A relaunch on an existing OUT continues it: accepted games are skipped, others replayed into a new partial
folder. It refuses a different mode, capture flag, model, list, head, platform or arm (`OUT/launch.json`), and it
refuses a pass that already holds a failed game.

**Launchers.** Linux: `launch-linux` starts the run as a systemd user unit (`systemd-run --user`) whose shell writes
`OUT.exit` with the exit code. Mac: `mac-script` writes the detached launcher (`nohup caffeinate -i ...; echo $? >
OUT.exit`) and prints the ssh line that starts it; the power rule (AGENTS.md) is checked again at launch (`pmset`).

Usage:
  python scripts/round32_dispatch.py run {identity,production} --out OUT --platform {linux,mac} --workers W
      --hard-hours H [--forecast-hours F --cap-receipt FILE --cap-receipt-sha256 SHA] [--host-ledger FILE]
      [--walk I [I ...]]                           # identity: only these identity30 walk indexes (the build smoke)
  python scripts/round32_dispatch.py launch-linux ... (the run arguments)   # a systemd user unit
  python scripts/round32_dispatch.py mac-script --name NAME --home DIR --python PY ... (the run arguments)
  python scripts/round32_dispatch.py prefix OUT [--json FILE]                # plan 3.1 prefix acceptance per field
"""
from __future__ import annotations

import argparse
import dataclasses
import hashlib
import json
import os
import shlex
import socket
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round31_dispatch as r31d  # noqa: E402

ARM = "LHF2RR78AOa4"
MODES = ("identity", "production")
DISK_CAP = 10**9                      # 1 GB of outputs per machine (plan section 9)
DISK_EVERY = 30.0
FORECAST_FACTOR = 1.5                 # stop at 1.5 x the revised forecast (item 10)
HARD_HOURS = {"mac": 6.0, "linux": 22.0}   # Phase 1 per host (plan section 9)
ADMISSION = {"route": "S", "list": "sample"}
Result, Call, ProcessRunner, overlap = r31d.Result, r31d.Call, r31d.ProcessRunner, r31d.overlap


@dataclasses.dataclass(frozen=True)
class Job:
    copy: int
    deal: int
    cell: str                         # "block" (production), "off" or "on" (identity)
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
        return "" if self.cell == "block" else self.cell


# ------------------------------------------------------------------------------------------------ lists
def admission() -> dict:
    import rust_scripted_shop as rss
    rss.round32_list("sample")                        # refuses unless the committed bytes hash to the pin
    return {**ADMISSION, "sha256": rss.ROUND32_LIST_SHA256["sample"]}


def jobs_for(mode: str, walk: list[int] | None = None) -> list[tuple[str, list[Job]]]:
    """Production: every sample game in run order, one cell. Identity: the identity games (or those with the given
    walk indexes) with the capture off, then on (two cells, the second opened after the first passed)."""
    import rust_scripted_shop as rss
    if mode == "production":
        rows = sorted(rss.round32_list("sample"), key=lambda r: int(r["run_order"]))
        return [("block", [Job(int(r["copy"]), int(r["deal"]), "block") for r in rows])]
    rows = sorted(rss.round32_list("identity30"), key=lambda r: int(r["walk_index"]))
    if walk is not None:
        rows = [r for r in rows if int(r["walk_index"]) in set(walk)]
    return [(c, [Job(int(r["copy"]), int(r["deal"]), c) for r in rows]) for c in ("off", "on")]


# ------------------------------------------------------------------------------------------------ the worker
def worker_main(out: str) -> int:
    """One persistent worker: a JSON job per stdin line ({agent, deal, capture, sub}), a JSON result per stdout line.
    The game plays into a new partial folder, writes its capture parts into `<OUT>/<sub>/capture/`, and its line is
    moved into `<OUT>/<sub>/ckpt/` (a killed game leaves only its partial folder)."""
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
        while (part := base / "partial" / f"{j['agent']}_{j['deal']}_a{n}").exists():
            n += 1                                     # a replay never reuses a partial folder
        try:
            rsp.run_job((j["agent"], ARM, 1, (int(j["deal"]),), th), ckpt=str(part), tag=f"_{j['deal']}",
                        capture=bool(j["capture"]), capture_dir=str(base / "capture"))
            f = part / f"{j['agent']}_{ARM}_{j['deal']}.jsonl"
            dest = base / "ckpt" / f.name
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


class Runner(ProcessRunner):
    """Round 31's process runner with Round 32's worker command and job payload."""

    def __init__(self, workers: int, out: Path, env: dict[str, str]) -> None:
        super().__init__(workers, out, env, cmd=[sys.executable, "-u", __file__, "worker", "--out", str(out)])

    def start(self, w: int, job: Job) -> None:
        self.send(w, {"agent": job.agent, "deal": job.deal, "capture": job.capture, "sub": job.sub})


# ------------------------------------------------------------------------------------------------ gate, caps
def game_checker(out: Path) -> Callable[[Job, Result, bytes], list[str]]:
    """The per-game gate: the archive replay (a failure closes dispatch); with the capture on, the coverage checks,
    written to OUT/<sub>/coverage/<agent>_<deal>.json (a failing field is blocked, the pass goes on)."""
    import round32_check as C

    def check(job: Job, res: Result, data: bytes) -> list[str]:
        g = json.loads(data)
        if g["row"]["seed"] != job.deal or bool((g.get("round32") or {}).get("capture")) != job.capture:
            return [f"{job.agent} deal {job.deal}: the record is not this job's game or capture flag"]
        fails = C.archive_failures(job.key, g)
        if job.capture:
            base = out / job.sub
            cov = C.coverage_failures(job.key, g, C.load_capture(g, base / "capture"))
            d = base / "coverage"
            d.mkdir(parents=True, exist_ok=True)
            (d / f"{job.agent}_{job.deal}.json").write_text(json.dumps(
                {"copy": job.copy, "deal": job.deal, "record_sha256": hashlib.sha256(data).hexdigest(),
                 "fields": cov}, indent=1))
        return fails
    return check


def dir_bytes(p: Path) -> int:
    tot = 0
    for root, _dirs, files in os.walk(p):
        for f in files:
            try:
                tot += os.lstat(os.path.join(root, f)).st_size
            except OSError:
                pass
    return tot


class Dispatcher(r31d.Dispatcher):
    """Round 31's scheduler plus the 1 GB output cap, checked every DISK_EVERY seconds and before each dispatch:
    reaching it closes dispatch ("disk_cap") and terminates in-flight games, as the deadline does."""

    def __init__(self, *a, disk: Callable[[], int] = lambda: 0, disk_cap: int = DISK_CAP, **kw) -> None:
        super().__init__(*a, **kw)
        self.disk, self.disk_cap, self._disk_t, self.disk_seen = disk, disk_cap, None, 0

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
        if self.disk_seen >= self.disk_cap:
            self.closed = self.closed or "disk_cap"
            return True
        return super().expired()


def host_ledger_lines(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()] if path.exists() else []


def prior_active(path: Path, host: str) -> float:
    """Active seconds this host already spent in Phase 1 (identity and production runs, retries included)."""
    return sum(float(x.get("active_seconds") or 0.0) for x in host_ledger_lines(path) if x.get("host") == host)


def deadline_seconds(hard_hours: float, forecast_hours: float | None, prior: float) -> float:
    """The run's active-time deadline: the earlier of the hard cap and 1.5 x the revised forecast, less the host's
    earlier active time."""
    lim = hard_hours * 3600.0
    if forecast_hours is not None:
        lim = min(lim, FORECAST_FACTOR * forecast_hours * 3600.0)
    return lim - prior


def receipt_failures(raw: bytes | None, sha: str | None, platform: str, hard: float, forecast: float | None) -> list[str]:
    """Production's cap receipt (frozen after the identity reprice): its bytes hash to the given sha256 and it names
    this host's platform, hard cap and revised forecast."""
    if raw is None or sha is None or forecast is None:
        return ["production needs --cap-receipt, --cap-receipt-sha256 and --forecast-hours (plan section 9)"]
    if hashlib.sha256(raw).hexdigest() != sha:
        return ["the cap receipt's bytes are not the given sha256"]
    doc = json.loads(raw)
    want = {"platform": platform, "hard_hours": hard, "forecast_hours": forecast}
    bad = [f"the cap receipt's {k} is {doc.get(k)!r}, not {v!r}" for k, v in want.items() if doc.get(k) != v]
    if hard > HARD_HOURS[platform]:
        bad.append(f"the hard cap {hard} h passes the plan's {HARD_HOURS[platform]} h for {platform}")
    return bad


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


def binding(mode: str, capture_cells: list[str], platform: str, h: str) -> dict:
    """What a resume must match (plan section 10): mode, head, capture flags, models, list, arm, platform."""
    import rust_scripted_shop as rss
    return {"mode": mode, "head": h, "capture": capture_cells, "models": model_pins(), "arm": ARM,
            "list_sha256": {n: rss.ROUND32_LIST_SHA256[n] for n in ("sample", "identity30", "rr78_replay20")},
            "platform": platform}


def accepted(out: Path, sub: str = "") -> dict[tuple[int, int], dict]:
    """The games a run's ledger accepted ({(copy, deal): ledger record}); each file re-read and verified."""
    games = {}
    led = out / "ledger.jsonl"
    for line in (led.read_text().splitlines() if led.exists() else []):
        if not line.strip():
            continue
        r = json.loads(line)
        if r["status"] != "pass" or r.get("cell", "block") not in (sub or "block",):
            continue
        f = out / sub / "ckpt" / Path(r["file"]).name
        if hashlib.sha256(f.read_bytes()).hexdigest() != r.get("sha256"):
            raise SystemExit(f"{f}: sha256 is not the ledger's accepted {str(r.get('sha256'))[:12]}")
        key = (int(r["copy"]), int(r["deal"]))
        if key in games:
            raise SystemExit(f"{led}: game {key} accepted twice")
        games[key] = r
    return games


# ------------------------------------------------------------------------------------------------ run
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
    h, dirty = r31d.head()
    if not skip_host_checks:
        if dirty:
            raise SystemExit("the worktree has uncommitted changes: a Round 32 run plays a committed head only")
        if bad := r31d.host_failures(platform) + preset_env_failures():
            raise SystemExit("; ".join(bad))
    if hard > HARD_HOURS[platform]:
        raise SystemExit(f"--hard-hours {hard} passes the plan's {HARD_HOURS[platform]} h for {platform}")
    if mode == "production" and (bad := receipt_failures(None if receipt is None else Path(receipt).read_bytes(),
                                                         receipt_sha, platform, hard, forecast)):
        raise SystemExit("; ".join(bad))
    plog: list[dict] = []
    if platform == "mac" and not skip_host_checks:
        line = r31d.pmset_line()
        plog.append({"event": "launch_pmset", "pmset": line, "t": time.time()})
        if "AC Power" not in line:
            raise SystemExit(f"the Mac is not on AC ({line!r}): ask the owner (AGENTS.md power rule) before a launch")
    cells = jobs_for(mode, walk)
    bind = json.loads(json.dumps(binding(mode, [c for c, _ in cells], platform, h)))   # as launch.json holds it
    out.mkdir(parents=True, exist_ok=True)
    lf = out / "launch.json"
    if lf.exists():                                    # a resume: same binding, no failed game
        old = json.loads(lf.read_text())
        if (diff := sorted(k for k in set(old) | set(bind) if old.get(k) != bind.get(k))):
            raise SystemExit(f"{out}: a resume under a different {diff} refuses (plan section 10); use a new --out")
        if any(json.loads(x).get("status") == "fail" for x in (out / "ledger.jsonl").read_text().splitlines() if x):
            raise SystemExit(f"{out}: the pass holds a failed game; an identity or archive mismatch invalidates it")
    else:
        lf.write_text(json.dumps(bind, indent=1, sort_keys=True))
    (out / "ledger.jsonl").touch()
    done = {c: set(accepted(out, "" if c == "block" else c)) for c, _ in cells}
    cells = [(c, [j for j in js if j.key not in done[c]]) for c, js in cells]
    host = f"{platform}:{socket.gethostname()}"
    prior = prior_active(host_ledger, host)
    deadline = deadline_seconds(hard, forecast, prior)
    if deadline <= 0:
        raise SystemExit(f"{host} has no active time left under the cap ({prior / 3600:.2f} h spent)")
    outs = {Path(x["out"]) for x in host_ledger_lines(host_ledger) if x.get("host") == host} | {out}
    disk = lambda: sum(dir_bytes(p) for p in outs if p.exists())  # noqa: E731

    def log(e: dict) -> None:
        plog.append(e)
        (out / "power_log.json").write_text(json.dumps(plog, indent=1))

    def ledger(r: dict) -> None:
        with open(out / "ledger.jsonl", "a") as f:
            f.write(json.dumps(r, sort_keys=True) + "\n")
    env = {"ROUND32_ADMISSION": json.dumps(admission())}
    runner = (runner_factory or (lambda: Runner(workers, out, env)))()
    d = Dispatcher([c for c in cells if c[1]] or [("block", [])], workers, barriers=(mode == "identity"),
                   deadline=deadline, clock=clock, runner=runner, check=check or game_checker(out),
                   power=power or r31d.power_probe(platform), sleep=sleep, log=log, on_record=ledger, disk=disk,
                   **(dispatcher_kw or {}))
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
        with open(host_ledger, "a") as f:              # per-host active time, retries included (plan section 9)
            f.write(json.dumps({"host": host, "mode": mode, "out": str(out), "start": t_start, "end": time.time(),
                                "active_seconds": float(summary.get("active_seconds") or d.active(clock())),
                                "closed": summary.get("closed"), "games": len(d.records)}) + "\n")
        man = {**bind, "workers": workers, "hard_hours": hard, "forecast_hours": forecast,
               "cap_receipt_sha256": receipt_sha, "deadline_seconds": deadline, "prior_active_seconds": prior,
               "disk_bytes": d.disk_seen, "power_log": plog, **{k: v for k, v in summary.items() if k != "records"},
               "n_records": len(d.records)}
        if mode == "identity":
            man["identity"] = identity_report(out, [j for _, js in jobs_for(mode, walk) for j in js if j.cell == "on"])
        (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True, default=str))
    print(json.dumps({k: man.get(k) for k in ("mode", "closed", "complete", "active_seconds")}))
    ok = summary["complete"] and (mode != "identity" or man["identity"]["pass"])
    return 0 if ok else 1


def identity_report(out: Path, on_jobs: list[Job]) -> dict:
    """Plan 5(b): each identity game off against on, plus the reprice inputs (per-game seconds and capture bytes)."""
    import round32_check as C
    off, on = accepted(out, "off"), accepted(out, "on")
    pairs, fails, secs, nbytes = 0, {}, [], []
    for j in on_jobs:
        if j.key not in off or j.key not in on:
            continue
        a = json.loads((out / "off" / "ckpt" / Path(off[j.key]["file"]).name).read_text())
        b = json.loads((out / "on" / "ckpt" / Path(on[j.key]["file"]).name).read_text())
        pairs += 1
        if bad := C.onoff_failures(f"copy {j.copy} deal {j.deal}", a, b):
            fails[f"{j.copy}:{j.deal}"] = bad
        secs.append({"copy": j.copy, "deal": j.deal, "off": a["seconds"], "on": b["seconds"]})
        nbytes.append({"copy": j.copy, "deal": j.deal, "line_off": len(json.dumps(a)), "line_on": len(json.dumps(b)),
                       **{p: m["bytes"] for p, m in (b["round32"]["parts"] or {}).items()}})
    return {"pairs": pairs, "expected": len(on_jobs), "failures": fails, "seconds": secs, "bytes": nbytes,
            "pass": pairs == len(on_jobs) and not fails}


# ------------------------------------------------------------------------------------------------ prefix acceptance
def prefix_weights(passing: Callable[[tuple[int, int]], bool]) -> dict:
    """Plan 3.1 (Sol B6) for one field: `passing(key)` is True when the game is accepted and passes its archive and
    that field's coverage checks. Returns {"census_complete", "census_missing", "k", "weights"}: when all 341 Ante 8
    Boss arrivals pass, the longest complete-deal prefix of the 500 deals in hash order (k deals, arrival-complete deals
    included) is accepted, arrivals weigh 1 and each prefix non-arrival game 1,000 / k; with an incomplete census the
    combined weights are withheld (`weights` None) and the missing games are listed."""
    import rust_scripted_shop as rss
    rows = rss.round32_list("sample")
    arrivals = [(int(r["copy"]), int(r["deal"])) for r in rows if r["a8_boss_arrival"] == "1"]
    missing = [k for k in arrivals if not passing(k)]
    if missing:
        return {"census_complete": False, "census_missing": missing, "k": None, "weights": None}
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
    return {"census_complete": True, "census_missing": [], "k": k, "weights": weights}


def prefix_report(out: Path) -> dict:
    """Prefix acceptance per coverage field from a production OUT's ledger and coverage files."""
    import round32_check as C
    acc = accepted(out)
    cov = {}
    for key, r in acc.items():
        f = out / "coverage" / f"shop13c_s{key[0]}+ov2_{key[1]}.json"
        cov[key] = json.loads(f.read_text())["fields"] if f.exists() else None
    res = {}
    for field in C.COVERAGE_FIELDS:
        p = prefix_weights(lambda k, f=field: k in acc and cov.get(k) is not None and not cov[k][f])
        res[field] = {**p, "weights": None if p["weights"] is None else
                      {f"{a}:{b}": w for (a, b), w in sorted(p["weights"].items())},
                      "census_missing": [list(x) for x in p["census_missing"]]}
    return res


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
        p.add_argument("--host-ledger", type=Path, default=None)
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
    pp.add_argument("--json")
    a = ap.parse_args(argv)
    if a.cmd == "worker":
        return worker_main(a.out)
    if a.cmd == "prefix":
        res = prefix_report(a.out)
        text = json.dumps(res, indent=1)
        if a.json:
            Path(a.json).write_text(text)
        print(json.dumps({f: {k: v for k, v in r.items() if k != "weights"} for f, r in res.items()}, indent=1))
        return 0
    if a.walk is not None and a.mode != "identity":
        raise SystemExit("--walk is for the identity smoke only")
    if a.host_ledger is None:
        a.host_ledger = a.out.parent / "round32_host_time.jsonl"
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
