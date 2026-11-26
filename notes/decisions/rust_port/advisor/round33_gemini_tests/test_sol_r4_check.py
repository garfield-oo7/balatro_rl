import json
import os
from pathlib import Path

import pytest

import round33_run as R
import round33_watchdog as W
from test_round33_run import evidence, i0_report, on_mac, pins


@pytest.mark.parametrize("kind", ["a", "b1", "b2"])
def test_notes_commit_during_i0_preserves_admission(tmp_path, pins, on_mac, kind):
    # Distinct real commits with the exact reviewed code trees.
    before, after = "9947fa2ca", "cdd3ce731"
    assert R.git_trees(before) == R.git_trees(after)
    rep = i0_report(tmp_path / "mac.json", "mac", 15, git_head=before)
    report = json.loads(rep.read_text())
    report["git_head"] = after
    rep.write_text(json.dumps(report))
    assert evidence(tmp_path / kind, kind, 15, rep)["kind"] == kind


def test_i0_final_write_price_cannot_be_changed_by_editing_receipt(tmp_path, pins, on_mac):
    # The original final write makes b1 too slow. Leave all measured results
    # and checkpoint bytes untouched, including their hashes in the receipt.
    rep = i0_report(tmp_path / "mac.json", "mac", 15, finish=4)
    report = json.loads(rep.read_text())
    with pytest.raises(SystemExit, match="does not fit"):
        evidence(tmp_path / "before", "b1", 15, rep)
    receipt = rep.parent / "RAO1C" / "done.json"
    done = R.certify(receipt.parent)
    done["finish_seconds"] = 0
    receipt.write_text(json.dumps(done))
    report["arms"]["RAO1C"]["finish_seconds"] = 0
    rep.write_text(json.dumps(report))
    with pytest.raises(SystemExit):
        evidence(tmp_path / "after", "b1", 15, rep)


def test_watchdog_lost_during_admission_prevents_play(tmp_path, monkeypatch):
    # Use the real admission boundary with a fixture manifest returned by the
    # stub. Reparent the driver while admit is executing, before any game.
    out = tmp_path / "out"
    out.mkdir()
    before, after = 321, 1
    parent = before
    monkeypatch.setattr(os, "getppid", lambda: parent)
    monkeypatch.setenv(W.ENV, json.dumps({"out": str(out), "time_seconds": 600, "disk_bytes": 10**8, "segment": 1}))

    def admit(*args):
        nonlocal parent
        parent = after
        return {"kind": "fixture", "arm": "AO1C", "caps": {"time_seconds": 600, "disk_bytes": 10**8},
                "workers": 1, "deals": {"lists": {"shop26c2p1_s1+ov2": [989000]}}}

    (out / "manifest.json").write_text("{}")
    monkeypatch.setattr(R, "admit", admit)
    played = []
    monkeypatch.setattr(R, "play", lambda *args: played.append(True) or pytest.fail("play began after watchdog loss"))
    with pytest.raises(SystemExit, match="watchdog"):
        R.run(out)
    assert not played


def test_rounded_recovery_tail_upper_bounds_true_elapsed():
    # Ledger serialization rounds both values to milliseconds. Cancellation
    # in binary arithmetic rounds a whole logged second below that integer.
    start, end = 1023.100 - 0.0004, 1024.100 + 0.0004
    assert end - start > 1
    assert W.tail_seconds(f"{start:.3f}", f"{end:.3f}") >= end - start


def test_disk_budget_still_applies_during_watchdog_stop(tmp_path):
    import signal
    import time

    from test_round33_run import finished_child, ledger, watchdog

    out, ready = tmp_path / "out", tmp_path / "ready"
    child = f"""
import signal, time
from pathlib import Path
payload = Path({str(out / 'pending.tmp')!r})
def stop(signum, frame):
    payload.write_bytes(b'x' * 200_000)
    time.sleep(0.65)
    payload.unlink()
    raise SystemExit(0)
signal.signal(signal.SIGTERM, stop)
Path({str(ready)!r}).touch()
while True:
    time.sleep(0.01)
"""
    proc = watchdog(out, child, disk_cap="100000", wait=False)
    try:
        for _ in range(500):
            if ready.exists():
                break
            time.sleep(0.01)
        assert ready.exists()
        proc.send_signal(signal.SIGTERM)
        stop_code = proc.wait(timeout=30)
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=30)

    observed = max(int(row["bytes"]) for row in ledger(out))
    assert observed > 100_000
    if stop_code == W.CAPPED_EXIT:
        assert (out / W.CAPPED).exists()
        return

    resumed = watchdog(out, finished_child(out, kind="fixture"), disk_cap="100000")
    assert resumed.returncode == 0
    # Even after the temporary write disappears, this is a capped OUT.
    with pytest.raises(SystemExit, match="capped|disk"):
        R.certify(out)
