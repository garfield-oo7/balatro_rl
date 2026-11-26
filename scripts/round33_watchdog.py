"""Round 33 Step 1 cap watchdog (round33/step1_prereg.md section 7; build_design.md "Driver and watchdog"; amendment A1).

    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick 10] [--grace 20] -- COMMAND...
    python scripts/round33_watchdog.py pause OUT
    python scripts/round33_watchdog.py resume OUT

Runs COMMAND as a child in its own process group and enforces the run's caps through the child's last write, across
every resumed segment (Sol r1 finding 8, r2 finding 10, r3 finding 2):
- **One sample per row.** Every ledger row (OUT/active_time.tsv, appended, flushed and synced) is one sample taken
  before any slow work (the disk walk, watchdog.json): the active total, the wall time (`epoch`, for people only), the
  recovery clock (`clock`: sleep-including and never slewed, CLOCK_MONOTONIC_RAW on the Mac, CLOCK_BOOTTIME on Linux)
  and the boot id (`boot`: `kern.bootsessionuuid` on the Mac, /proc/sys/kernel/random/boot_id on Linux, read once).
  Active seconds are summed over every segment from just before the child is spawned, by the host rule (prereg 7,
  amendment A1, `MAC`):
  - **Mac: active Mac hours.** time.monotonic() deltas (the clock stops while the Mac sleeps; every other delay
    counts). Only a pause the watchdog made itself is not counted: `pause OUT` and `resume OUT` signal the watchdog
    (OUT/watchdog.json names it), which stops or continues the child's group and logs `pause` and `resume` rows. A tick
    inside such a pause that observes the group running (a hand `kill -CONT`) ends the exclusion there (`pause_broken`,
    charged). A group stopped by anything else is charged and logged as `oob_pause` at each tick that observes it
    stopped (council r3: two stopped observations do not prove a continuous pause).
  - **Linux: Linux wall hours.** CLOCK_BOOTTIME deltas (suspend included) through the final write, pauses included:
    `pause OUT` still stops the group, and the time counts.
- **Crash recovery.** A segment whose ledger does not end with an `exit` row (the watchdog died) is charged in a
  `crash_tail` row of the next segment, once its child group is confirmed gone: the recovery clock's advance since the
  crashed segment's last readable row, charged as the next whole second above it (`tail_seconds`), on the same boot
  id. A changed or unreadable boot id, or a recovery clock below the last row's, bounds nothing: the watchdog logs an `unbounded` row
  with the reason and refuses (exit 4), and the OUT never runs or certifies again. A torn last ledger line is closed by
  a newline and acknowledged by the `crash_tail` row after it; the tail runs from the last readable row, which is
  earlier. A crashed segment whose child group still runs, or whose last row is `spawn` (no child known), refuses to
  start (exit 4). `audit` (round33_run.certify) checks every one of these from the ledger bytes alone. A command that
  cannot be spawned closes its segment with an `exit` row (exit 4).
- At the time cap, or when the bytes under OUT (`tree_bytes`) exceed the disk cap, it writes OUT/capped.json with
  the reason, sends TERM (and CONT, if paused) to the child's group, then KILL after the grace period, and exits 3. A
  child that exits with OUT over the disk cap, or after the time cap, is capped the same way. A capped OUT never starts
  again.
- When the child has exited it sends KILL to the group once more (no orphan worker keeps playing), then logs the `exit`
  row with the watchdog's own exit code (`code`: 3 whenever OUT is capped; otherwise the child's code, 128 + N for
  signal N) and writes the same code to OUT.exit (a sibling of OUT, for monitors; a stale one is renamed aside).
The child sees ROUND33_WATCHDOG = {"out", "time_seconds", "disk_bytes", "segment"} (JSON); round33_run.py checks the
caps against its manifest and records the segment in done.json. Standard library only.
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
COLUMNS = ("utc", "epoch", "segment", "event", "counted", "active", "bytes", "child", "tick", "clock", "boot", "code",
           "note")
CAPPED_EXIT = 3
REFUSED_EXIT = 4
PAUSE, RESUME = signal.SIGUSR1, signal.SIGUSR2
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
    """The charge for a crashed segment's unrecorded tail: the whole second above the recovery clock's advance (both as
    logged to the millisecond, so the true advance is under a millisecond more and still covered)."""
    return math.floor(float(now_clock) - float(last_clock)) + 1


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
            if not all(math.isfinite(float(row[k])) for k in ("epoch", "active", "counted", "tick", "clock")):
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
    """The rows of OUT's finished ledger, from its bytes alone (no clock, host or boot read here), or SystemExit when the
    accounting is uncertain or unbounded: an unreadable or torn ledger, a last row other than `exit`, an `unbounded`
    row, a segment number skipped, a segment that ended without its exit row (or at its `spawn` row) and is not
    followed by a `crash_tail` row that bounds it (the same non-empty boot id, a recovery clock not below the last
    row's, and a charge of at least `tail_seconds`), or a recovery clock that goes backwards within one boot."""
    p = Path(out) / LEDGER
    led = read_ledger(out)
    if led.last is None or led.last["event"] != "exit" or led.torn:
        raise SystemExit(f"round33 watchdog: {p} does not end with its watchdog's exit row; uncertain accounting")
    prev = None
    for r in led.rows:
        seg = int(r["segment"])
        if r["event"] == "unbounded":
            raise SystemExit(f"round33 watchdog: {p}: segment {seg} found no bound for a crashed tail ({r['note']}); "
                             f"never certified")
        if prev is None or seg != int(prev["segment"]):
            if seg != (int(prev["segment"]) if prev else 0) + 1:
                raise SystemExit(f"round33 watchdog: {p}: segment {seg} follows segment "
                                 f"{prev['segment'] if prev else 0}; uncertain accounting")
            if prev is not None and prev["event"] != "exit" and (
                    prev["event"] == "spawn" or r["event"] != "crash_tail" or not r["boot"]
                    or r["boot"] != prev["boot"] or float(r["clock"]) < float(prev["clock"])
                    or float(r["counted"]) < tail_seconds(prev["clock"], r["clock"])):
                raise SystemExit(f"round33 watchdog: {p}: segment {prev['segment']} ended without its exit row and "
                                 f"its tail is not bounded; uncertain accounting")
        if prev is not None and r["boot"] and r["boot"] == prev["boot"] and float(r["clock"]) < float(prev["clock"]):
            raise SystemExit(f"round33 watchdog: {p}: the recovery clock went backwards at segment {seg} "
                             f"({prev['clock']} -> {r['clock']}); uncertain accounting")
        if prev is not None and r["boot"] != prev["boot"] and prev["event"] != "exit":
            raise SystemExit(f"round33 watchdog: {p}: the boot id changed inside segment {prev['segment']}; uncertain "
                             f"accounting")
        prev = r
    return led.rows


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
        self.segment, self.active, self.child, self.boot = 0, 0.0, 0, ""
        self.signalled, self.request, self.paused = 0, None, False
        self.last: float | None = None                     # active_clock() at the last sample; None before the spawn

    def sample(self, count: bool = True) -> Sample:
        """Advance the active total to now (by the active clock since the last sample, unless `count` is false or no
        child was spawned yet) and read the wall time and the recovery clock at the same instant."""
        now, wall, clock = active_clock(), time.time(), recovery_clock()
        counted = now - self.last if self.last is not None and count else 0.0
        if self.last is not None:
            self.last = now
        self.active += counted
        return Sample(counted, self.active, wall, clock)

    def write(self, event: str, s: Sample, size: int, code: int | str = "", note: str = "") -> None:
        """One ledger row holding sample `s` (taken before any slow work this row waited for)."""
        p = self.out / LEDGER
        new = not p.exists()
        torn = not new and p.stat().st_size > 0 and last_byte(p) != b"\n"
        with open(p, "a") as f:
            if new:
                f.write("\t".join(COLUMNS) + "\n")
            elif torn:
                f.write("\n")                            # close a torn line (a crash mid-write) first
            f.write(f"{utc(s.wall)}\t{s.wall:.3f}\t{self.segment}\t{event}\t{s.counted:.3f}\t{s.active:.3f}\t{size}\t"
                    f"{self.child}\t{self.tick}\t{s.clock:.3f}\t{self.boot}\t{code}\t{note}\n")
            f.flush()
            os.fsync(f.fileno())

    def log(self, event: str, size: int, count: bool = True, code: int | str = "") -> Sample:
        s = self.sample(count)
        self.write(event, s, size, code)
        return s

    def stopped(self, pgid: int) -> bool:
        """Mac rule: the child's group observed stopped now (never consulted under the Linux rule)."""
        return MAC and group_stopped(pgid)

    def pause(self, pgid: int, size: int) -> None:
        kill_group(pgid, signal.SIGSTOP)
        for _ in range(100):                              # the STOP lands asynchronously
            if not MAC or self.stopped(pgid):
                break
            time.sleep(0.01)
        self.log("pause", size)                           # the child ran until the STOP: counted
        self.paused = True

    def resume(self, pgid: int, size: int) -> None:
        self.log("resume", size, count=not self.stopped(pgid))   # still stopped: the pause up to here is not counted
        kill_group(pgid, signal.SIGCONT)
        self.paused = False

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

    def recover(self, led: Ledger, size: int) -> str | None:
        """Charge a crashed segment's unrecorded tail (`crash_tail` row), or log why it has no bound (`unbounded` row)
        and return that reason."""
        last = led.last
        if led.last["event"] == "spawn" or group_alive(int(last["child"])):
            return (f"segment {led.segment} ended without an exit row and its child group {last['child'] or '(not '
                    f'logged)'} may still run; uncertain accounting")
        wall, clock = time.time(), f"{recovery_clock():.3f}"
        if not self.boot or last["boot"] != self.boot:
            why = f"the boot id changed ({last['boot'] or '(unreadable)'} -> {self.boot or '(unreadable)'})"
        elif float(clock) < float(last["clock"]):
            why = f"the recovery clock went backwards ({last['clock']} -> {clock})"
        else:
            tail = tail_seconds(last["clock"], clock)
            self.active += tail
            self.write("crash_tail", Sample(tail, self.active, wall, float(clock)), size)
            return None
        self.write("unbounded", Sample(0.0, self.active, wall, float(clock)), size, note=why)
        return f"segment {led.segment}'s tail has no bound: {why}; this OUT never runs or certifies again"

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
        if bad := [r for r in led.rows if r["event"] == "unbounded"]:
            print(f"round33 watchdog: {out / LEDGER} holds an unbounded tail ({bad[0]['note']}); not started",
                  file=sys.stderr)
            return self.finish(REFUSED_EXIT)
        self.segment, self.active, self.boot = led.segment + 1, led.active, boot_id()
        size = tree_bytes(out)
        if led.last is not None and led.last["event"] != "exit":         # the previous watchdog died mid-segment
            if why := self.recover(led, size):
                print(f"round33 watchdog: {why}; not started", file=sys.stderr)
                return self.finish(REFUSED_EXIT)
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
        self.log("spawn", size)                           # a watchdog lost before `start` leaves this row: refused
        self.last = active_clock()                        # active time starts just before the spawn (Interface v2 G)
        try:
            proc = subprocess.Popen(cmd, start_new_session=True, env=env)
        except OSError as e:                              # nothing ran: close the segment, never leave it at `spawn`
            self.log("exit", size, code=REFUSED_EXIT)
            print(f"round33 watchdog: {cmd[0]} did not start ({e})", file=sys.stderr, flush=True)
            return self.finish(REFUSED_EXIT)
        self.child = proc.pid
        s = self.sample()                                 # the start row's sample precedes watchdog.json's write
        write_json(out / INFO, {"pid": os.getpid(), "child": proc.pid, "segment": self.segment, "tick": self.tick})
        self.write("start", s, size)
        reason, deadline, rc = None, None, None
        while rc is None:
            wait = self.tick if deadline is None else max(0.0, min(self.tick, deadline - time.time()))
            if reason is None and not (MAC and self.paused):
                wait = max(0.0, min(wait, self.time_cap - self.active - (active_clock() - self.last)))
            try:
                rc = proc.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
            stopped = rc is None and self.stopped(proc.pid)
            if self.paused and MAC and not stopped:       # continued by hand, or exited: charged from the last tick
                event, self.paused = "pause_broken", False
            else:
                event = "paused" if self.paused else "oob_pause" if stopped else "tick"
            s = self.sample(count=not (MAC and self.paused))   # before the disk walk: the row is this instant
            size = tree_bytes(out)
            if rc is None:                                # the exit row, with its code, follows the cap verdict
                self.write(event, s, size)
            if reason is None and rc is None and self.request is not None:
                if self.request == "pause" and not self.paused:
                    self.pause(proc.pid, size)
                elif self.request == "resume" and self.paused:
                    self.resume(proc.pid, size)
                self.request = None
            if reason is None and (r := self.over(size, strict=rc is not None)
                                   or ("signal" if self.signalled and rc is None else None)):
                reason = r
                if r != "signal":
                    self.cap(r, size)
                if rc is None:
                    kill_group(proc.pid, signal.SIGTERM)
                    if self.paused:                       # a stopped group takes the TERM once continued
                        self.resume(proc.pid, size)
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
        self.write("exit", s, size, code=code)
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
