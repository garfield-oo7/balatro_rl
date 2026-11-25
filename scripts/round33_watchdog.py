"""Round 33 Step 1 cap watchdog (round33/step1_prereg.md section 7; build_design.md "Driver and watchdog").

    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick 10] [--grace 20] -- COMMAND...
    python scripts/round33_watchdog.py pause OUT
    python scripts/round33_watchdog.py resume OUT

Runs COMMAND as a child in its own process group and enforces the run's caps through the child's last write, across
every resumed segment (Sol r1 finding 8, Sol r2 finding 10; build_design.md Interface v2 G):
- Every tick (default 10 s) it appends a line to OUT/active_time.tsv (flushed and synced). Active seconds are the sum
  of the time.monotonic() deltas over every segment, from the monotonic time taken just before the child is spawned
  (a `spawn` row precedes it, a `start` row naming the child follows), with no gap rule: the monotonic clock stops
  while macOS or Linux sleeps, and every other delay (a slow or stopped watchdog) counts. A new segment reads the
  ledger and continues the sum.
- A deliberate pause goes through `pause OUT` and `resume OUT`: they signal the watchdog (OUT/watchdog.json names it),
  which stops or continues the child's group itself, logs `pause` and `resume` rows, and counts nothing in between.
  Stopping the processes by hand is counted as active time.
- A segment whose ledger does not end with an `exit` row (the watchdog crashed) is charged its unrecorded tail in a
  `crash_tail` row of the next segment, with its source. round33_run.py writes OUT/driver_tick.tsv (`wall<TAB>monotonic`)
  at its start and every DRIVER_TICK seconds while it lives, stops its games within ORPHAN_POLL of losing its
  watchdog, and its pool workers exit within ORPHAN_POLL of losing it. So the tail is the driver's last tick wall time
  minus the watchdog's last row's (at least 0), plus the longer of the crashed segment's tick and DRIVER_TICK + 2 x
  ORPHAN_POLL (source `driver_tick`); with no readable last driver tick it is the resume wall time minus the
  watchdog's last row's (source `resume_wall`). A torn last ledger line is closed by a newline and acknowledged by the
  `crash_tail` row after it; the tail runs from the last readable row, which is earlier. If the crashed segment's
  child group still runs, its last row is the `spawn` row (no child known), or any other ledger line is unreadable,
  the accounting is uncertain: the watchdog refuses to start (exit 4). `audit` (round33_run.certify) refuses a ledger
  that is uncertain in any of these ways. A command that cannot be spawned closes its segment with an `exit` row
  (exit 4).
- At the time cap, or when the bytes under OUT (`tree_bytes`) exceed the disk cap, it writes OUT/capped.json with
  the reason, sends TERM (and CONT, if paused) to the child's group, then KILL after the grace period, and exits 3. A
  child that exits with OUT over the disk cap, or after the time cap, is capped the same way. A capped OUT never starts
  again.
- When the child has exited it sends KILL to the group once more (no orphan worker keeps playing), then writes OUT.exit
  (a sibling of OUT) holding the watchdog's own exit code: 3 whenever OUT is capped, so OUT.exit always agrees with the
  cap verdict; otherwise the child's code (128 + N for signal N). A stale OUT.exit is renamed aside at start.
The child sees ROUND33_WATCHDOG = {"out", "time_seconds", "disk_bytes"} (JSON), which round33_run.py checks against
its manifest. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import NamedTuple

ENV = "ROUND33_WATCHDOG"
LEDGER = "active_time.tsv"
CAPPED = "capped.json"
INFO = "watchdog.json"
COLUMNS = ("utc", "epoch", "segment", "event", "counted", "active", "bytes", "child", "tick", "source", "code")
CAPPED_EXIT = 3
REFUSED_EXIT = 4
PAUSE, RESUME = signal.SIGUSR1, signal.SIGUSR2
DRIVER_TICKS = "driver_tick.tsv"
DRIVER_TICK = 10.0                 # seconds between the driver's ticks
ORPHAN_POLL = 1.0                  # seconds between a driver's (and each pool worker's) looks at its parent
TAIL_SOURCES = ("driver_tick", "resume_wall")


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


def exit_path(out: Path) -> Path:
    return out.parent / f"{out.name}.exit"


def utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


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
            if not all(math.isfinite(float(row[k])) for k in ("epoch", "active", "counted", "tick")):
                raise ValueError("a number is not finite")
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
    """The rows of OUT's finished ledger, or SystemExit when the accounting is uncertain or unbounded: an
    unreadable or torn ledger, a last row other than `exit`, a segment number skipped, a segment that ended without
    its exit row (or at its `spawn` row) and is not followed by a `crash_tail` row, or a `crash_tail` row whose source
    is not one of TAIL_SOURCES."""
    p = Path(out) / LEDGER
    led = read_ledger(out)
    if led.last is None or led.last["event"] != "exit" or led.torn:
        raise SystemExit(f"round33 watchdog: {p} does not end with its watchdog's exit row; uncertain accounting")
    prev = None
    for r in led.rows:
        seg = int(r["segment"])
        if prev is None or seg != int(prev["segment"]):
            if seg != (int(prev["segment"]) if prev else 0) + 1:
                raise SystemExit(f"round33 watchdog: {p}: segment {seg} follows segment "
                                 f"{prev['segment'] if prev else 0}; uncertain accounting")
            if prev is not None and prev["event"] != "exit" and (prev["event"] == "spawn"
                                                                  or r["event"] != "crash_tail"):
                raise SystemExit(f"round33 watchdog: {p}: segment {prev['segment']} ended without its exit row and "
                                 f"its tail is not bounded; uncertain accounting")
        if r["event"] == "crash_tail" and r["source"] not in TAIL_SOURCES:
            raise SystemExit(f"round33 watchdog: {p}: a crash_tail row of segment {seg} has no known source "
                             f"({r['source']!r}); uncertain accounting")
        prev = r
    return led.rows


def last_driver_tick(out: Path) -> float | None:
    """The wall time of the last line of OUT/driver_tick.tsv (`wall<TAB>monotonic`), or None when the file is missing,
    empty, torn (no final newline) or its last line is not two finite numbers."""
    try:
        raw = (Path(out) / DRIVER_TICKS).read_bytes()
        if not raw.endswith(b"\n"):
            return None
        wall, mono = raw.decode().splitlines()[-1].split("\t")
        if math.isfinite(float(wall)) and math.isfinite(float(mono)):
            return float(wall)
    except (OSError, ValueError, IndexError, UnicodeDecodeError):
        pass
    return None


def crash_tail(out: Path, last_epoch: float, tick: float) -> tuple[float, str]:
    """(seconds, source): the unrecorded active tail of a crashed segment whose last ledger row has wall time
    `last_epoch` and tick `tick` (the module docstring)."""
    driver = last_driver_tick(out)
    if driver is None:
        return max(0.0, time.time() - last_epoch), "resume_wall"
    return max(0.0, driver - last_epoch) + max(tick, DRIVER_TICK + 2 * ORPHAN_POLL), "driver_tick"


def write_json(path: Path, doc: dict) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w") as f:
        f.write(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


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


class Watchdog:
    def __init__(self, out: Path, time_cap: float, disk_cap: int, tick: float, grace: float):
        self.out, self.time_cap, self.disk_cap, self.tick, self.grace = out, time_cap, disk_cap, tick, grace
        self.segment, self.active, self.child = 0, 0.0, 0
        self.signalled, self.request, self.paused = 0, None, False

    def log(self, event: str, counted: float, size: int, source: str = "", code: int | str = "") -> None:
        p = self.out / LEDGER
        new = not p.exists()
        torn = not new and p.stat().st_size > 0 and last_byte(p) != b"\n"
        with open(p, "a") as f:
            if new:
                f.write("\t".join(COLUMNS) + "\n")
            elif torn:
                f.write("\n")                            # close a torn line (a crash mid-write) first
            f.write(f"{utc()}\t{time.time():.3f}\t{self.segment}\t{event}\t{counted:.3f}\t{self.active:.3f}\t{size}\t"
                    f"{self.child}\t{self.tick}\t{source}\t{code}\n")
            f.flush()
            os.fsync(f.fileno())

    def over(self, size: int, strict: bool) -> str | None:
        if self.active > self.time_cap or (not strict and self.active >= self.time_cap):
            return "time"
        return "disk" if size > self.disk_cap else None

    def cap(self, reason: str, size: int) -> None:
        write_json(self.out / CAPPED, {"reason": reason, "active_seconds": round(self.active, 3),
                                       "time_cap_seconds": self.time_cap, "bytes": size, "disk_cap_bytes": self.disk_cap,
                                       "segment": self.segment, "child": self.child, "utc": utc()})
        print(f"round33 watchdog: {reason} cap reached (active {self.active:.1f} s of {self.time_cap}, {size} bytes of "
              f"{self.disk_cap}); stopping the run", file=sys.stderr, flush=True)

    def finish(self, code: int) -> int:
        """OUT.exit holds the watchdog's own exit code."""
        exit_path(self.out).write_text(f"{code}\n")
        return code

    def run(self, cmd: list[str]) -> int:
        out, ex = self.out, exit_path(self.out)
        out.mkdir(parents=True, exist_ok=True)
        if ex.exists():                                   # a monitor waits on this file: never a stale one
            os.replace(ex, ex.with_name(f"{ex.name}.{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"))
        if (out / CAPPED).exists():
            print(f"round33 watchdog: {out / CAPPED} exists; a capped run never starts again", file=sys.stderr)
            return self.finish(CAPPED_EXIT)
        try:
            led = read_ledger(out)
        except SystemExit as e:
            print(e, file=sys.stderr)
            return self.finish(REFUSED_EXIT)
        self.segment, self.active = led.segment + 1, led.active
        size = tree_bytes(out)
        if led.last is not None and led.last["event"] != "exit":         # the previous watchdog died mid-segment
            if led.last["event"] == "spawn" or group_alive(int(led.last["child"])):
                print(f"round33 watchdog: segment {led.segment} ended without an exit row and its child group "
                      f"{led.last['child'] or '(not logged)'} may still run; uncertain accounting, not started",
                      file=sys.stderr)
                return self.finish(REFUSED_EXIT)
            tail, source = crash_tail(out, float(led.last["epoch"]), float(led.last["tick"]))
            self.active += tail
            self.log("crash_tail", tail, size, source)    # segment N-1's unrecorded tail, counted as active
        if reason := self.over(size, strict=False):
            self.cap(reason, size)
            return self.finish(CAPPED_EXIT)
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            if signal.getsignal(s) is not signal.SIG_IGN:      # nohup's ignored hangup stays ignored
                signal.signal(s, lambda n, _f: setattr(self, "signalled", n))
        signal.signal(PAUSE, lambda n, _f: setattr(self, "request", "pause"))
        signal.signal(RESUME, lambda n, _f: setattr(self, "request", "resume"))
        env = {**os.environ, ENV: json.dumps({"out": str(out.resolve()), "time_seconds": self.time_cap,
                                              "disk_bytes": self.disk_cap, "segment": self.segment})}
        self.log("spawn", 0.0, size)                      # a watchdog lost before `start` leaves this row: refused
        last = time.monotonic()                           # active time starts just before the spawn (Interface v2 G)
        try:
            proc = subprocess.Popen(cmd, start_new_session=True, env=env)
        except OSError as e:                              # nothing ran: close the segment, never leave it at `spawn`
            counted = time.monotonic() - last
            self.active += counted
            self.log("exit", counted, size, code=REFUSED_EXIT)
            print(f"round33 watchdog: {cmd[0]} did not start ({e})", file=sys.stderr, flush=True)
            return self.finish(REFUSED_EXIT)
        self.child = proc.pid
        write_json(out / INFO, {"pid": os.getpid(), "child": proc.pid, "segment": self.segment, "tick": self.tick})
        self.log("start", 0.0, size)
        reason, deadline, rc = None, None, None
        while rc is None:
            wait = self.tick if deadline is None else max(0.0, min(self.tick, deadline - time.time()))
            if reason is None and not self.paused:
                wait = max(0.0, min(wait, self.time_cap - self.active - (time.monotonic() - last)))
            try:
                rc = proc.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
            now = time.monotonic()
            counted = 0.0 if self.paused else now - last
            last = now
            self.active += counted
            size = tree_bytes(out)
            if rc is None:                                # the exit row, with its code, follows the cap verdict
                self.log("paused" if self.paused else "tick", counted, size)
            if reason is None and rc is None and self.request is not None:
                if self.request == "pause" and not self.paused:
                    kill_group(proc.pid, signal.SIGSTOP)
                    self.paused, now = True, time.monotonic()
                    self.active += now - last             # the child ran until the STOP: counted
                    self.log("pause", now - last, size)
                    last = now
                elif self.request == "resume" and self.paused:
                    kill_group(proc.pid, signal.SIGCONT)
                    self.paused, last = False, time.monotonic()      # counting restarts at the CONT
                    self.log("resume", 0.0, size)
                self.request = None
            if reason is None and (r := self.over(size, strict=rc is not None)
                                   or ("signal" if self.signalled and rc is None else None)):
                reason = r
                if r != "signal":
                    self.cap(r, size)
                if rc is None:
                    kill_group(proc.pid, signal.SIGTERM)
                    if self.paused:                       # a stopped group takes the TERM once continued
                        kill_group(proc.pid, signal.SIGCONT)
                        self.paused, last = False, time.monotonic()
                        self.log("resume", 0.0, size)
                    deadline = time.time() + self.grace
            elif deadline is not None and rc is None and time.time() >= deadline:
                kill_group(proc.pid, signal.SIGKILL)
        kill_group(proc.pid, signal.SIGKILL)               # orphans of the child's group (pool workers)
        if reason == "signal":
            code = 128 + int(self.signalled)
        elif reason is not None or (out / CAPPED).exists():
            code = CAPPED_EXIT
        else:
            code = rc if rc >= 0 else 128 - rc
        self.log("exit", counted, size, code=code)
        return self.finish(code)


def control(out: Path, action: str, timeout: float | None = None) -> int:
    """`pause OUT` / `resume OUT`: signal OUT's running watchdog and wait for its `pause` / `resume` ledger row."""
    info_path = out / INFO
    if not info_path.exists():
        raise SystemExit(f"round33 watchdog: {info_path} does not exist; no watchdog has run on {out}")
    info = json.loads(info_path.read_text())
    led = read_ledger(out)
    if led.last is None or int(led.last["segment"]) != info["segment"] or led.last["event"] == "exit":
        raise SystemExit(f"round33 watchdog: segment {info['segment']} on {out} is not running")
    ps = subprocess.run(["ps", "-o", "command=", "-p", str(info["pid"])], capture_output=True, text=True).stdout
    if "round33_watchdog.py" not in ps:
        raise SystemExit(f"round33 watchdog: process {info['pid']} is not {out}'s watchdog ({ps.strip()!r})")
    rows = len((out / LEDGER).read_text().splitlines())
    os.kill(info["pid"], PAUSE if action == "pause" else RESUME)
    deadline = time.time() + (timeout if timeout is not None else 3 * float(info["tick"]) + 5)
    while time.time() < deadline:
        new = (out / LEDGER).read_text().splitlines()[rows:]
        if any(line.split("\t")[3:4] == [action] for line in new):
            print(f"round33 watchdog: {out} {action}d", flush=True)
            return 0
        if any(line.split("\t")[3:4] == ["exit"] for line in new):
            break
        time.sleep(0.05)
    raise SystemExit(f"round33 watchdog: no {action} row on {out}; the run may have ended or already be {action}d")


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2 and argv[0] in ("pause", "resume"):
        return control(Path(argv[1]), argv[0])
    if "--" not in argv:
        raise SystemExit("usage: round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick T] [--grace G] -- CMD...\n"
                         "       round33_watchdog.py pause|resume OUT")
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
