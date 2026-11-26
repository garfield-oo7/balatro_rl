"""Round 33 Step 1 cap watchdog (round33/step1_prereg.md section 7; build_design.md "Driver and watchdog"; amendment A1).

    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick 10] [--grace 20] -- COMMAND...

Runs COMMAND as a child in its own process group and enforces the run's caps through the child's last write, across
every resumed segment (Sol r1 finding 8, r2 finding 10, r3 finding 2):
- **One sample per row.** Every ledger row (OUT/active_time.tsv, appended, flushed and synced) is one sample taken
  before any slow work (the disk walk, watchdog.json): the active total, the wall time (`epoch`, for people only), the
  recovery clock (`clock`: sleep-including and never slewed, CLOCK_MONOTONIC_RAW on the Mac, CLOCK_BOOTTIME on Linux)
  and the boot id (`boot`: `kern.bootsessionuuid` on the Mac, /proc/sys/kernel/random/boot_id on Linux, read once),
  and the host rule (`rule`, one per ledger). The `spawn` and `exit` rows also hold the complete checkpoint lines
  under OUT/ckpt (`lines`, `ckpt_newlines`) at the segment's start and end, so certification can tell that every
  record came from this OUT's watched segments (fix4 property 1). Active seconds are summed over every segment from
  just before the child is spawned, by the host rule (prereg 7, amendment A1, `MAC`):
  - **Mac: active Mac hours.** time.monotonic() deltas while a segment runs (the clock stops while the Mac sleeps;
    every other delay counts).
  - **Linux: Linux wall hours.** CLOCK_BOOTTIME deltas (suspend included) through the final write.
  **Pausing is not supported** (amendment A1, council r3: no interval is ever excluded). To stop a run, terminate its
  watchdog (TERM) and resume it later under a new one. A group stopped by any means (`kill -STOP`) is charged on both
  hosts and logged as an `oob_pause` row at each tick that observes it stopped.
- **Resume gaps** (A1 "Crash recovery"). Once the previous segment's child group is confirmed gone, the time since its
  last readable row is charged as the first row of the next segment, the recovery clock's advance rounded up to the
  next whole second (`tail_seconds`), on the same boot id: after a crash (no `exit` row: the watchdog died) in a
  `crash_tail` row on both hosts, and under the Linux rule after a clean stop too, in a `gap` row (wall time from
  launch through the final write). A Mac clean stop (exit row written, group gone) is not charged. A changed or
  unreadable boot id, or a recovery clock below the last row's, bounds nothing: the watchdog logs an `unbounded` row
  with the reason and refuses (exit 4), and the OUT never runs or certifies again. A torn last ledger line is closed by
  a newline and acknowledged by the `crash_tail` row after it; the tail runs from the last readable row, which is
  earlier. `audit` (round33_run.certify) checks every one of these from the ledger bytes alone. A command that
  cannot be spawned closes its segment with an `exit` row (exit 4).
- **One watchdog per OUT.** A watchdog first takes an exclusive lock on OUT/watchdog.lock (released when it ends, by
  any means) and confirms the last segment's child group is gone. Until then it writes nothing under or beside OUT:
  another watchdog on OUT, an unreadable ledger, a group that may still run (or a last row `spawn`, no child known)
  refuse with exit 4 and leave OUT.exit and the ledger as they are; so do a finished OUT (its last exit row has code
  0: no later start can charge a gap that un-certifies it) and a ledger kept under the other host rule.
- At the time cap, or when the bytes under OUT (`tree_bytes`) exceed the disk cap, it writes OUT/capped.json with
  the reason, sends TERM and CONT to the child's group, then KILL after the grace period, and exits 3. A
  child that exits with OUT over the disk cap, or after the time cap, is capped the same way. A capped OUT never starts
  again.
- When the child has exited it sends KILL to the group once more (no orphan worker keeps playing), then logs the `exit`
  row with the watchdog's own exit code (`code`: 3 whenever OUT is capped; otherwise the child's code, 128 + N for
  signal N). An exit after a watchdog stop signal records `note=signal` when the child exits nonzero and no cap
  was reached. OUT.exit (a sibling of OUT, for monitors) gets the same code. A stale OUT.exit is renamed aside.
The child sees ROUND33_WATCHDOG = {"out", "time_seconds", "disk_bytes", "segment", "pid"} (JSON); round33_run.py checks the
caps against its manifest, checks the parent PID and records the segment in done.json. Standard library only.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

ENV = "ROUND33_WATCHDOG"
LEDGER = "active_time.tsv"
CAPPED = "capped.json"
INFO = "watchdog.json"
LOCK = "watchdog.lock"
COLUMNS = ("utc", "epoch", "segment", "event", "counted", "active", "bytes", "lines", "child", "tick", "clock", "boot",
           "rule", "code", "note")
RULES = ("mac", "linux")
CAPPED_EXIT = 3
REFUSED_EXIT = 4
RECOVERY_CLOCK = time.CLOCK_MONOTONIC_RAW if sys.platform == "darwin" else time.CLOCK_BOOTTIME
MAC = sys.platform == "darwin"     # the host rule: active Mac hours, else Linux wall hours (prereg 7, A1)


def tree_bytes(path: Path) -> int:
    """Apparent size (st_size) of every regular file under `path`, symlinks not followed; the one size the disk cap and
    I0's bytes per game are measured in."""
    total = 0
    for d, _, files in os.walk(path):
        for f in files:
            try:
                st = os.lstat(os.path.join(d, f))
            except FileNotFoundError:                     # a temporary file renamed while walking
                continue
            if not os.path.islink(os.path.join(d, f)):
                total += st.st_size
    return total


def ckpt_newlines(out: Path) -> int:
    """Complete checkpoint lines under OUT/ckpt: newlines over every regular file there (finalize_panel's `.gz`
    decompressed); a torn last line is not counted."""
    import gzip
    n, d = 0, Path(out) / "ckpt"
    for f in sorted(p for p in d.iterdir() if p.is_file() and not p.is_symlink()) if d.is_dir() else []:
        with (gzip.open if f.name.endswith(".gz") else open)(f, "rb") as h:
            for chunk in iter(lambda: h.read(1 << 20), b""):
                n += chunk.count(b"\n")
    return n


def exit_path(out: Path) -> Path:
    return out.parent / f"{out.name}.exit"


def utc(wall: float) -> str:
    return datetime.fromtimestamp(wall, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def boot_id() -> str:
    """This boot's id ("" when it cannot be read: no crash tail can then be bounded)."""
    try:
        if sys.platform == "darwin":
            got = subprocess.run(["sysctl", "-n", "kern.bootsessionuuid"], capture_output=True, text=True,
                                 timeout=10).stdout
        else:
            got = Path("/proc/sys/kernel/random/boot_id").read_text()
    except (OSError, subprocess.SubprocessError):
        return ""
    got = got.strip()
    return got if got and not any(c.isspace() for c in got) else ""


def recovery_clock() -> float:
    return time.clock_gettime(RECOVERY_CLOCK)


def active_clock() -> float:
    """The clock active seconds advance by: monotonic (sleep excluded) under the Mac rule, CLOCK_BOOTTIME (suspend
    included) under the Linux rule."""
    return time.monotonic() if MAC else time.clock_gettime(time.CLOCK_BOOTTIME)


def group_stopped(pgid: int) -> bool:
    """Every process of the group observed stopped (`ps` state T); False when running, gone or unreadable."""
    try:
        got = subprocess.run(["ps", "-A", "-o", "pgid=,stat="], capture_output=True, text=True, timeout=10)
        states = [st for pg, st in (line.split() for line in got.stdout.splitlines() if line.strip())
                  if int(pg) == pgid]
    except (OSError, subprocess.SubprocessError, ValueError):
        return False
    return got.returncode == 0 and bool(states) and all(st.startswith("T") for st in states)


def tail_seconds(last_clock: str, now_clock: str) -> int:
    """The charge for a resume gap (`crash_tail`, `gap`): the whole second above the recovery clock's advance (both as
    logged to the millisecond, so the true advance is under a millisecond more and still covered)."""
    return math.floor(Fraction(now_clock) - Fraction(last_clock)) + 1


class Ledger(NamedTuple):
    segment: int                   # the last segment logged (0: none)
    active: float                  # active seconds so far
    last: dict | None              # the last readable row
    torn: bool                     # the final line was torn (a crash mid-write)
    rows: list[dict]               # every readable row, in order


def read_ledger(out: Path) -> Ledger:
    """OUT/active_time.tsv. SystemExit (uncertain accounting) on a wrong header or any unreadable line but a torn final
    one."""
    p = Path(out) / LEDGER
    if not p.exists():
        return Ledger(0, 0.0, None, False, [])
    lines = p.read_text().splitlines()
    if not lines or lines[0].split("\t") != list(COLUMNS):
        raise SystemExit(f"round33 watchdog: {p}: the ledger header is not {COLUMNS}; uncertain accounting")
    rows = []
    for n, line in enumerate(lines[1:], 2):
        parts = line.split("\t")
        try:
            if len(parts) != len(COLUMNS):
                raise ValueError(f"{len(parts)} fields")
            row = dict(zip(COLUMNS, parts))
            int(row["segment"]), int(row["child"])
            if int(row["bytes"]) < 0:
                raise ValueError("negative disk sample")
            if not all(math.isfinite(float(row[k])) for k in ("epoch", "active", "counted", "tick", "clock")):
                raise ValueError("a number is not finite")
            if row["rule"] not in RULES:
                raise ValueError(f"rule {row['rule']!r}")
        except ValueError as e:
            row = {"unreadable": f"{p}:{n} is unreadable ({e})"}
        rows.append(row)
    last, torn = None, False
    for i, row in enumerate(rows):
        if "unreadable" not in row:
            last = row
        elif i == len(rows) - 1:                         # a torn final line: the next segment counts it
            torn = True
        elif rows[i + 1].get("event") != "crash_tail":   # a torn line is acknowledged by the crash_tail after it
            raise SystemExit(f"round33 watchdog: {row['unreadable']}; uncertain accounting")
    good = [r for r in rows if "unreadable" not in r]
    if last is None:
        return Ledger(0, 0.0, None, torn, good)
    return Ledger(int(last["segment"]), float(last["active"]), last, torn, good)


def audit(out: Path) -> list[dict]:
    """The rows of OUT's finished ledger, from its bytes alone (no clock, host or boot read here), or SystemExit when the
    accounting is uncertain or unbounded, or its records are not all from its watched segments: a segment with
    child rows but no spawn row (one without any, whose watchdog was lost before its spawn, ran nothing), segment 1 starting with checkpoint lines, a later segment starting with other lines than the previous
    one's exit row holds (after a crash, fewer than the crashed one started with), an unreadable or torn ledger, more
    than one host rule, a last row other than `exit`, an `unbounded` row, a segment number skipped, a resume gap not charged (after a segment that ended without
    its exit row, or at its `spawn` row, and under the Linux rule after every segment) by a `crash_tail` or `gap` row
    that bounds it (the same non-empty boot id, a recovery clock not below the last row's, and a charge of at least
    `tail_seconds`), or a recovery clock that goes backwards within one boot."""
    p = Path(out) / LEDGER
    led = read_ledger(out)
    if led.last is None or led.last["event"] != "exit" or led.torn:
        raise SystemExit(f"round33 watchdog: {p} does not end with its watchdog's exit row; uncertain accounting")
    if len({r["rule"] for r in led.rows}) != 1:
        raise SystemExit(f"round33 watchdog: {p} mixes host rules {sorted({r['rule'] for r in led.rows})}")
    prev = None
    for r in led.rows:
        seg = int(r["segment"])
        if r["event"] == "unbounded":
            raise SystemExit(f"round33 watchdog: {p}: segment {seg} found no bound for a resume gap ({r['note']}); "
                             f"never certified")
        if prev is None or seg != int(prev["segment"]):
            if seg != (int(prev["segment"]) if prev else 0) + 1:
                raise SystemExit(f"round33 watchdog: {p}: segment {seg} follows segment "
                                 f"{prev['segment'] if prev else 0}; uncertain accounting")
            charge = None if prev is None else "crash_tail" if prev["event"] != "exit" else \
                "gap" if r["rule"] == "linux" else None
            if charge and (prev["event"] == "spawn" or r["event"] != charge or not r["boot"]
                           or r["boot"] != prev["boot"] or Fraction(r["clock"]) < Fraction(prev["clock"])
                           or Fraction(r["counted"]) < tail_seconds(prev["clock"], r["clock"])):
                raise SystemExit(f"round33 watchdog: {p}: the resume gap after segment {prev['segment']} "
                                 f"({prev['event']} row) is not charged by a bounding {charge} row; uncertain accounting")
        if prev is not None and r["boot"] and r["boot"] == prev["boot"] and Fraction(r["clock"]) < Fraction(prev["clock"]):
            raise SystemExit(f"round33 watchdog: {p}: the recovery clock went backwards at segment {seg} "
                             f"({prev['clock']} -> {r['clock']}); uncertain accounting")
        if prev is not None and r["boot"] != prev["boot"] and prev["event"] != "exit":
            raise SystemExit(f"round33 watchdog: {p}: the boot id changed inside segment {prev['segment']}; uncertain "
                             f"accounting")
        prev = r
    spawns = {int(r["segment"]): r for r in led.rows if r["event"] == "spawn"}
    exits = {int(r["segment"]): r for r in led.rows if r["event"] == "exit"}
    want, low = 0, None                                  # segment 1 starts with no checkpoint lines
    for seg in range(1, led.segment + 1):
        if seg not in spawns:                            # a watchdog lost (or capped) before its spawn ran no child
            if any(int(r["segment"]) == seg and r["event"] in ("start", "tick", "oob_pause") for r in led.rows):
                raise SystemExit(f"round33 watchdog: {p}: segment {seg} has child rows but no spawn row; its records "
                                 f"are not bound to its watched segments")
            continue
        try:
            start = int(spawns[seg]["lines"])
            end = int(exits[seg]["lines"]) if seg in exits else None
        except ValueError as e:
            raise SystemExit(f"round33 watchdog: {p}: segment {seg} has no readable checkpoint lines at its spawn or "
                             f"exit row ({e!r}); its records are not bound to its watched segments")
        if (want is not None and start != want) or (want is None and start < low):
            raise SystemExit(f"round33 watchdog: {p}: segment {seg} started with {start} checkpoint lines, not "
                             f"{want if want is not None else f'at least {low}'}; records came from outside this OUT's "
                             f"watched segments")
        want, low = (end, None) if end is not None else (None, start)   # after a crash: at least its start
    return led.rows


def write_json(path: Path, doc: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as f:
        f.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def untouched(why: str) -> int:
    """A refusal before this watchdog may own OUT (another watchdog holds OUT's lock, the ledger is unreadable, or the
    last segment's child group may still run): nothing under or beside OUT is written, OUT.exit included."""
    print(f"round33 watchdog: {why}; not started, OUT left as it is", file=sys.stderr, flush=True)
    return REFUSED_EXIT


def kill_group(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except (ProcessLookupError, PermissionError):
        pass


def last_byte(path: Path) -> bytes:
    with open(path, "rb") as f:
        f.seek(-1, os.SEEK_END)
        return f.read(1)


def group_alive(pgid: int) -> bool:
    if pgid <= 0:
        return False
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


class Sample(NamedTuple):
    """One instant: the seconds counted since the previous sample, the active total with them, the wall time and the
    recovery clock."""
    counted: float
    active: float
    wall: float
    clock: float


class Watchdog:
    def __init__(self, out: Path, time_cap: float, disk_cap: int, tick: float, grace: float):
        self.out, self.time_cap, self.disk_cap, self.tick, self.grace = out, time_cap, disk_cap, tick, grace
        self.segment, self.active, self.child, self.boot, self.signalled = 0, 0.0, 0, "", 0
        self.rule = "mac" if MAC else "linux"
        self.last: float | None = None                     # active_clock() at the last sample; None before the spawn

    def sample(self) -> Sample:
        """Advance the active total to now (by the active clock since the last sample; nothing before the spawn) and
        read the wall time and the recovery clock. A sample ends a counted interval, so the recovery clock is read
        first: any delay before the active read is counted as active and also lies after the row's recovery clock,
        where a crash tail charges it again (counted twice at worst, never missed)."""
        clock, wall, now = recovery_clock(), time.time(), active_clock()
        counted = now - self.last if self.last is not None else 0.0
        if self.last is not None:
            self.last = now
        self.active += counted
        return Sample(counted, self.active, wall, clock)

    def write(self, event: str, s: Sample, size: int, code: int | str = "", note: str = "", lines: int | str = "") -> None:
        """One ledger row holding sample `s` (taken before any slow work this row waited for)."""
        p = self.out / LEDGER
        new = not p.exists()
        torn = not new and p.stat().st_size > 0 and last_byte(p) != b"\n"
        active_ms = math.ceil(Fraction(str(s.active)) * 1000)   # a resume must reload an upper bound
        active = f"{active_ms // 1000}.{active_ms % 1000:03d}"
        with open(p, "a") as f:
            if new:
                f.write("\t".join(COLUMNS) + "\n")
            elif torn:
                f.write("\n")                            # close a torn line (a crash mid-write) first
            f.write(f"{utc(s.wall)}\t{s.wall:.3f}\t{self.segment}\t{event}\t{s.counted:.3f}\t{active}\t"
                    f"{size}\t{lines}\t{self.child}\t{self.tick}\t{s.clock:.3f}\t{self.boot}\t"
                    f"{self.rule}\t{code}\t{note}\n")
            f.flush()
            os.fsync(f.fileno())

    def log(self, event: str, size: int, code: int | str = "", lines: int | str = "") -> Sample:
        s = self.sample()
        self.write(event, s, size, code, lines=lines)
        return s

    def over(self, size: int, strict: bool) -> str | None:
        if self.active > self.time_cap or (not strict and self.active >= self.time_cap):
            return "time"
        return "disk" if size > self.disk_cap else None

    def cap(self, reason: str, size: int) -> None:
        write_json(self.out / CAPPED, {"reason": reason, "active_seconds": round(self.active, 3),
                                       "time_cap_seconds": self.time_cap, "bytes": size, "disk_cap_bytes": self.disk_cap,
                                       "segment": self.segment, "child": self.child, "utc": utc(time.time())})
        print(f"round33 watchdog: {reason} cap reached (active {self.active:.1f} s of {self.time_cap}, {size} bytes of "
              f"{self.disk_cap}); stopping the run", file=sys.stderr, flush=True)

    def finish(self, code: int) -> int:
        """OUT.exit holds the watchdog's own exit code (for monitors; certification reads the ledger's exit row)."""
        exit_path(self.out).write_text(f"{code}\n")
        return code

    def recover(self, led: Ledger, event: str, size: int) -> str | None:
        """Charge the resume gap since the last readable row (an `event` row: `crash_tail` or `gap`) and count active
        time on from here, or log why it has no bound (`unbounded` row) and return that reason."""
        last = led.last
        self.last = active_clock()                       # a resume starts a counted interval: active first, so a
        wall, sample_clock = time.time(), recovery_clock()   # delay before this read is counted twice, never missed
        clock = f"{sample_clock:.3f}"
        if not self.boot or last["boot"] != self.boot:
            why = f"the boot id changed ({last['boot'] or '(unreadable)'} -> {self.boot or '(unreadable)'})"
        elif Fraction(clock) < Fraction(last["clock"]):
            why = f"the recovery clock went backwards ({last['clock']} -> {clock})"
        else:
            tail = tail_seconds(last["clock"], clock)
            self.active += tail
            self.write(event, Sample(tail, self.active, wall, sample_clock), size)
            return None
        self.write("unbounded", Sample(0.0, self.active, wall, sample_clock), size, note=why)
        return f"segment {led.segment}'s tail has no bound: {why}; this OUT never runs or certifies again"

    def run(self, cmd: list[str]) -> int:
        out, ex = self.out, exit_path(self.out)
        out.mkdir(parents=True, exist_ok=True)
        self.lock = open(out / LOCK, "a")                 # held until this process ends, by any means
        try:
            fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            led = read_ledger(out)
        except (BlockingIOError, SystemExit) as e:
            return untouched(f"another watchdog runs on {out}" if isinstance(e, BlockingIOError) else str(e))
        if led.last is None and led.torn:
            return untouched(f"{out / LEDGER} has a torn first row and no recovery clock")
        if led.last is not None and (led.last["event"] == "spawn" or group_alive(int(led.last["child"]))):
            return untouched(f"segment {led.segment}'s child group {led.last['child'] or '(not logged)'} may still run")
        if led.last is not None and led.last["event"] == "exit" and led.last["code"] == "0":
            return untouched(f"segment {led.segment} finished OUT (exit code 0); a finished OUT is never started again")
        if led.last is not None and led.last["rule"] != self.rule:
            return untouched(f"{out / LEDGER} is kept under the {led.last['rule']} rule, this watchdog runs the "
                             f"{self.rule} rule")
        if ex.exists():                                   # this watchdog owns OUT now; a monitor never sees a stale file
            os.replace(ex, ex.with_name(f"{ex.name}.{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"))
        if (out / CAPPED).exists():
            print(f"round33 watchdog: {out / CAPPED} exists; a capped run never starts again", file=sys.stderr)
            return self.finish(CAPPED_EXIT)
        if bad := [r for r in led.rows if r["event"] == "unbounded"]:
            print(f"round33 watchdog: {out / LEDGER} holds an unbounded tail ({bad[0]['note']}); not started",
                  file=sys.stderr)
            return self.finish(REFUSED_EXIT)
        self.segment, self.active, self.boot = led.segment + 1, led.active, boot_id()
        size = tree_bytes(out)
        crashed = led.last is not None and led.last["event"] != "exit"    # the previous watchdog died mid-segment
        if crashed or (led.last is not None and self.rule == "linux"):
            if why := self.recover(led, "crash_tail" if crashed else "gap", size):
                print(f"round33 watchdog: {why}; not started", file=sys.stderr)
                return self.finish(REFUSED_EXIT)
        if reason := self.over(size, strict=False):
            self.cap(reason, size)
            return self.finish(CAPPED_EXIT)
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            if signal.getsignal(s) is not signal.SIG_IGN:      # nohup's ignored hangup stays ignored
                signal.signal(s, lambda n, _f: setattr(self, "signalled", n))
        env = {**os.environ, ENV: json.dumps({"out": str(out.resolve()), "time_seconds": self.time_cap,
                                              "disk_bytes": self.disk_cap, "segment": self.segment,
                                              "pid": os.getpid()})}
        lines = ckpt_newlines(out)
        self.log("spawn", size, lines=lines)              # a watchdog lost before `start` leaves this row: refused
        if self.last is None:                             # active time starts just before the spawn (Interface v2 G),
            self.last = active_clock()                    # or at a charged resume gap
        try:
            proc = subprocess.Popen(cmd, start_new_session=True, env=env)
        except OSError as e:                              # nothing ran: close the segment, never leave it at `spawn`
            self.log("exit", size, code=REFUSED_EXIT, lines=lines)
            print(f"round33 watchdog: {cmd[0]} did not start ({e})", file=sys.stderr, flush=True)
            return self.finish(REFUSED_EXIT)
        self.child = proc.pid
        s = self.sample()                                 # the start row's sample precedes watchdog.json's write
        write_json(out / INFO, {"pid": os.getpid(), "child": proc.pid, "segment": self.segment, "tick": self.tick})
        self.write("start", s, size)
        reason, deadline, rc = None, None, None
        while rc is None:
            wait = self.tick if deadline is None else max(0.0, min(self.tick, deadline - time.monotonic()))
            if reason in (None, "signal"):
                wait = max(0.0, min(wait, self.time_cap - self.active - (active_clock() - self.last)))
            try:
                rc = proc.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
            event = "oob_pause" if rc is None and group_stopped(proc.pid) else "tick"   # charged all the same
            s = self.sample()                             # before the disk walk: the row is this instant
            size = tree_bytes(out)
            if rc is None:                                # the exit row, with its code, follows the cap verdict
                self.write(event, s, size)
            if reason in (None, "signal") and (cap := self.over(size, strict=rc is not None)):
                reason = cap
                self.cap(cap, size)
            elif reason is None and self.signalled and rc is None:
                reason = "signal"
            if reason is not None and rc is None:
                if deadline is None:
                    kill_group(proc.pid, signal.SIGTERM)
                    kill_group(proc.pid, signal.SIGCONT)  # a group stopped by hand takes the TERM once continued
                    deadline = time.monotonic() + self.grace
                elif time.monotonic() >= deadline:
                    kill_group(proc.pid, signal.SIGKILL)
        kill_group(proc.pid, signal.SIGKILL)               # orphans of the child's group (pool workers)
        note = ""
        if reason in ("time", "disk") or (out / CAPPED).exists():
            code = CAPPED_EXIT
        elif reason == "signal" and rc != 0:
            code, note = 128 + int(self.signalled), "signal"
        else:
            code = rc if rc >= 0 else 128 - rc
        self.write("exit", s, size, code=code, note=note, lines=ckpt_newlines(out))
        return self.finish(code)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        raise SystemExit("usage: round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick T] [--grace G] -- CMD...\n"
                         "(pausing is not supported: stop the watchdog with TERM and resume under a new one)")
    i = argv.index("--")
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--time-cap", required=True, type=float, help="active seconds")
    p.add_argument("--disk-cap", required=True, type=int, help="bytes under OUT")
    p.add_argument("--tick", type=float, default=10.0)
    p.add_argument("--grace", type=float, default=20.0, help="seconds between TERM and KILL")
    a = p.parse_args(argv[:i])
    if not argv[i + 1:]:
        raise SystemExit("round33 watchdog: no command after --")
    if a.time_cap <= 0 or a.disk_cap <= 0 or a.tick <= 0:
        raise SystemExit("round33 watchdog: caps and tick must be positive")
    return Watchdog(a.out, a.time_cap, a.disk_cap, a.tick, a.grace).run(argv[i + 1:])


if __name__ == "__main__":
    raise SystemExit(main())
