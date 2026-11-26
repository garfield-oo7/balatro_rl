"""Regression probe for Round 33 fix5 review (commit 7d01d02c9).

Uses fixture deals (989000-989001) only; plays no frozen 939xxx deals.
"""
from __future__ import annotations

import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import round33_run as R  # noqa: E402
import round33_watchdog as W  # noqa: E402
import test_round33_run as TR  # noqa: E402
from test_round33_run import pins  # noqa: E402, F401


def test_cgroup_sigterm_after_done_can_resume_and_republish(tmp_path, pins):
    """Tier 2 finding: a cgroup/systemd stop (`systemctl --user stop`, default KillMode=control-group)
    sends SIGTERM to both the watchdog and its child while `proc.wait` is sleeping.

    When the child has already written `done.json` and dies with `-SIGTERM` before the watchdog's tick
    expires, `Watchdog.run` sees `self.signalled == SIGTERM` and `rc == -SIGTERM` (not `None`), so
    `elif reason is None and self.signalled and rc is None:` is skipped, `exit` is logged with
    `code=143, note=""`, and a resumed segment is permanently refused by `round33_run.run`.
    """
    out = tmp_path / "out"
    child = TR.fake_driver(out, after=20, pin_model=True)
    cmd = [
        sys.executable, str(ROOT / "scripts" / "round33_watchdog.py"),
        "--out", str(out),
        "--time-cap", "600",
        "--disk-cap", str(10**8),
        "--tick", "10.0",
        "--grace", "2.0",
        "--", sys.executable, "-c", child,
    ]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        for _ in range(2000):
            if (out / "done.json").exists() or proc.poll() is not None:
                break
            time.sleep(0.01)
        assert (out / "done.json").exists(), "driver did not write done.json"
        child_pid = json.loads((out / W.INFO).read_text())["child"]

        # Simulate systemd's default KillMode=control-group: SIGTERM reaches both watchdog and child
        # while the watchdog is inside `proc.wait(timeout=10.0)`.
        os.kill(proc.pid, signal.SIGTERM)
        time.sleep(0.05)  # ensure watchdog handler records self.signalled before child exits
        os.killpg(child_pid, signal.SIGTERM)

        assert proc.wait(timeout=10) == 128 + signal.SIGTERM
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=10)

    exit_rows = [r for r in W.read_ledger(out).rows if r["event"] == "exit"]
    assert len(exit_rows) == 1
    assert exit_rows[0]["code"] == str(128 + signal.SIGTERM)

    with pytest.raises(SystemExit, match="segment"):
        R.certify(out)

    resumed = TR.watchdog(out, TR.fake_driver(out, pin_model=True), time_cap="600", disk_cap=str(10**8))
    assert resumed.returncode == 0, (
        f"resumed segment refused to republish (exit {resumed.returncode}, seg1 note={exit_rows[0]['note']!r})"
    )
    assert exit_rows[0]["note"] == "signal"
    assert R.certify(out)["segment"] == 2
