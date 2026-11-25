"""Round 33 Step 1 cap watchdog (round33/step1_prereg.md section 7; build_design.md "Driver and watchdog").

    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick 10] [--grace 20] -- COMMAND...

Runs COMMAND as a child in its own process group and enforces the run's caps through the child's last write, across
every resumed segment:
- Every tick (default 10 s) it appends a line to OUT/active_time.tsv (flushed). Active seconds are the sum of the tick
  increments over every segment; an increment longer than 3 ticks counts 0 (the watchdog was paused with kill -STOP
  or the machine slept). A new segment reads the ledger and continues the sum from its own start.
- Pause a run by stopping the watchdog and the child's group together; a stopped child under a running watchdog is
  counted.
- At the time cap, or when the bytes under OUT (`tree_bytes`) exceed the disk cap, it writes OUT/capped.json with
  the reason, sends TERM to the child's group, then KILL after the grace period, and exits 3. A child that exits with
  OUT over the disk cap, or after the time cap, is capped the same way. A capped OUT never starts again.
- When the child has exited it sends KILL to the group once more (no orphan worker keeps playing), then writes OUT.exit
  (a sibling of OUT) holding the child's exit code. A stale OUT.exit is renamed aside at start.
The child sees ROUND33_WATCHDOG = {"out", "time_seconds", "disk_bytes"} (JSON), which round33_run.py checks against
its manifest. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ENV = "ROUND33_WATCHDOG"
LEDGER = "active_time.tsv"
CAPPED = "capped.json"
COLUMNS = ("utc", "epoch", "segment", "event", "counted", "active", "bytes", "child")
GAP_TICKS = 3
CAPPED_EXIT = 3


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


def read_ledger(out: Path) -> tuple[int, float]:
    """(last segment, active seconds so far) from OUT/active_time.tsv; a torn last line is skipped."""
    seg, active = 0, 0.0
    p = out / LEDGER
    if p.exists():
        for line in p.read_text().splitlines()[1:]:
            parts = line.split("\t")
            if len(parts) == len(COLUMNS):
                try:
                    seg, active = max(seg, int(parts[2])), max(active, float(parts[5]))
                except ValueError:
                    continue
    return seg, active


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


class Watchdog:
    def __init__(self, out: Path, time_cap: float, disk_cap: int, tick: float, grace: float):
        self.out, self.time_cap, self.disk_cap, self.tick, self.grace = out, time_cap, disk_cap, tick, grace
        self.segment, self.active = read_ledger(out)
        self.segment += 1
        self.child = 0
        self.signalled = 0

    def log(self, event: str, counted: float, size: int) -> None:
        p = self.out / LEDGER
        new = not p.exists()
        with open(p, "a") as f:
            if new:
                f.write("\t".join(COLUMNS) + "\n")
            f.write(f"{utc()}\t{time.time():.3f}\t{self.segment}\t{event}\t{counted:.3f}\t{self.active:.3f}\t{size}\t"
                    f"{self.child}\n")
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

    def run(self, cmd: list[str]) -> int:
        out, ex = self.out, exit_path(self.out)
        out.mkdir(parents=True, exist_ok=True)
        if ex.exists():                                   # a monitor waits on this file: never a stale one
            os.replace(ex, ex.with_name(f"{ex.name}.{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')}"))
        if (out / CAPPED).exists():
            print(f"round33 watchdog: {out / CAPPED} exists; a capped run never starts again", file=sys.stderr)
            ex.write_text("refused: capped\n")
            return CAPPED_EXIT
        size = tree_bytes(out)
        if reason := self.over(size, strict=False):
            self.cap(reason, size)
            ex.write_text("refused: capped\n")
            return CAPPED_EXIT
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            if signal.getsignal(s) is not signal.SIG_IGN:      # nohup's ignored hangup stays ignored
                signal.signal(s, lambda n, _f: setattr(self, "signalled", n))
        env = {**os.environ, ENV: json.dumps({"out": str(out.resolve()), "time_seconds": self.time_cap,
                                              "disk_bytes": self.disk_cap})}
        proc = subprocess.Popen(cmd, start_new_session=True, env=env)
        self.child = proc.pid
        self.log("start", 0.0, size)
        last, reason, deadline, rc = time.time(), None, None, None
        while rc is None:
            wait = self.tick if deadline is None else max(0.0, min(self.tick, deadline - time.time()))
            if reason is None:
                wait = max(0.0, min(wait, self.time_cap - self.active))
            try:
                rc = proc.wait(timeout=wait)
            except subprocess.TimeoutExpired:
                pass
            now = time.time()
            dt, last = now - last, now
            counted = dt if 0 <= dt <= GAP_TICKS * self.tick else 0.0
            self.active += counted
            size = tree_bytes(out)
            self.log("exit" if rc is not None else "tick", counted, size)
            if reason is None and (r := self.over(size, strict=rc is not None)
                                   or ("signal" if self.signalled and rc is None else None)):
                reason = r
                if r != "signal":
                    self.cap(r, size)
                if rc is None:
                    kill_group(proc.pid, signal.SIGTERM)
                    deadline = time.time() + self.grace
            elif deadline is not None and rc is None and time.time() >= deadline:
                kill_group(proc.pid, signal.SIGKILL)
        kill_group(proc.pid, signal.SIGKILL)               # orphans of the child's group (pool workers)
        ex.write_text(f"{rc}\n")
        if reason == "signal":
            return 128 + int(self.signalled)
        if reason is not None:
            return CAPPED_EXIT
        return rc if rc >= 0 else 128 - rc


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if "--" not in argv:
        raise SystemExit("usage: round33_watchdog.py --out OUT --time-cap S --disk-cap B [--tick T] [--grace G] -- CMD...")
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
