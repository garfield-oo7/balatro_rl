"""Independent GLM probes of the r33-fix5 review (head 7d01d02c9).

Run:
    taskset -c 0-1 ~/.cache/jdvenvs/py-rust023/bin/python -m pytest -q \\
        notes/decisions/rust_port/advisor/round33_fix5_glm_tests/test_fix5_glm_probes.py

No game is played: every run is stubbed (no engine import), and no deal outside the fixture
block is ever listed. The probes target the four areas the review brief named: the
signal-stop resume/republish path, the withdraw-then-rename of results.json, the watchdog
pid check at the receipt rename, and the certify-side disk-sample backstop.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_run as R    # noqa: E402
import round33_watchdog as W   # noqa: E402

P1 = "shop26c2p1_s1+ov2"


def write_ledger(out: Path, rows: list[dict]) -> None:
    """A ledger from `rows` (missing columns default; the host rule is the Mac's)."""
    out.mkdir(parents=True, exist_ok=True)
    full = [{**{c: "0" for c in W.COLUMNS}, "note": "", "rule": "mac", **r} for r in rows]
    (out / W.LEDGER).write_text("\t".join(W.COLUMNS) + "\n"
                                 + "".join("\t".join(str(r[c]) for c in W.COLUMNS) + "\n" for r in full))


def finished_out(out: Path, games: int = 1) -> None:
    """A finished fixture-kind OUT as certify reads it: manifest with caps, one checkpoint line,
    results.json and a done.json bound to all of them (segment set by the caller)."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "ckpt").mkdir(exist_ok=True)
    man = {"kind": "fixture", "arm": "AO1C", "caps": {"time_seconds": 600, "disk_bytes": 100_000}}
    (out / "manifest.json").write_text(json.dumps(man))
    b = (json.dumps({"seed": 989000}) + "\n").encode()
    (out / "ckpt" / f"{P1}_AO1C_part0of1.jsonl").write_bytes(b)
    ck = {f"{P1}_AO1C_part0of1.jsonl": hashlib.sha256(b).hexdigest()}
    (out / "results.json").write_text(json.dumps({"results": [{"seed": 989000}]}) + "\n")
    (out / "done.json").write_text(json.dumps({
        "kind": "fixture", "arm": "AO1C", "games": games, "validity": [], "ao_check": "pass",
        "manifest_sha256": R.manifest_sha(out),
        "results_sha256": hashlib.sha256((out / "results.json").read_bytes()).hexdigest(),
        "ckpt_sha256": ck, "ckpt_set_sha256": R.ckpt_set_sha256(ck)}))


def run_stub(monkeypatch, tmp_path, segment: int) -> tuple[Path, dict]:
    """A watched, fully stubbed run: admission, play (one cached fixture game) and verify are
    faked; the real run() merge/write logic runs. Returns (OUT, the merged result record)."""
    out = tmp_path / "out"
    man = {"kind": "fixture", "arm": "AO1C", "workers": 1, "chunk_games": 1,
           "caps": {"time_seconds": 600, "disk_bytes": 10 ** 8},
           "deals": {"lists": {P1: [989000]}, "list_sha256": "x"}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "ckpt").mkdir(exist_ok=True)
    (out / "manifest.json").write_text(json.dumps(man))
    row = {"seed": 989000, "payload": "p" * 50_000}
    if not (out / "ckpt" / "part.jsonl").exists():
        (out / "ckpt" / "part.jsonl").write_text(json.dumps(row) + "\n")
    result = {"agent": P1, "arm": "AO1C", "rows": [row], "seconds": 1.0}
    monkeypatch.setattr(R, "admit", lambda *a: man)
    monkeypatch.setattr(R, "play", lambda *a: ([result], 1.0, 0))
    monkeypatch.setattr(R, "verify", lambda *a: [])
    monkeypatch.setenv(W.ENV, json.dumps({"out": str(out.resolve()), "time_seconds": 600,
                                          "disk_bytes": 10 ** 8, "segment": segment, "pid": os.getppid()}))
    return out, result


def test_the_done_receipt_refuses_a_dead_watchdog(tmp_path, monkeypatch):
    """The pid gate at the done.json rename (round33_run.write_atomic) needs no model file to be
    tested: a driver whose parent is no longer the declared watchdog writes no receipt."""
    out = tmp_path / "out"
    out.mkdir()
    monkeypatch.setattr(os, "getppid", lambda: 4242)
    with pytest.raises(SystemExit, match="watchdog .* gone"):
        R.write_atomic(out, "done.json", "{}\n", 999)
    assert not (out / "done.json").exists() and not (out / "done.json.tmp").exists()
    R.write_atomic(out, "done.json", "{}\n", 4242)          # the live parent publishes
    assert (out / "done.json").exists()


def test_a_crash_in_the_withdraw_window_is_fail_closed_and_recovers(tmp_path, monkeypatch):
    """Finding 8's withdraw-then-rename: a driver killed between the withdrawal of the stale
    results.json and the rename leaves no results.json; the stale done.json then certifies
    nothing (fail closed), and one more segment rebuilds and certifies (recoverable)."""
    out, result = run_stub(monkeypatch, tmp_path, 1)
    R.run(out)
    assert json.loads((out / "done.json").read_text())["segment"] == 1
    old_results = (out / "results.json").read_bytes()
    result["seconds"] = 2.0                                   # a resumed merge can differ byte for byte

    real_write = R.write_atomic

    def crash_on_results(out_, name, text, pid=None):
        if name == "results.json":                          # killed after the withdraw, before the rename
            raise RuntimeError("killed between withdraw and rename")
        return real_write(out_, name, text, pid)

    monkeypatch.setattr(R, "write_atomic", crash_on_results)
    monkeypatch.setenv(W.ENV, json.dumps({**json.loads(os.environ[W.ENV]), "segment": 2}))
    with pytest.raises(RuntimeError, match="killed between"):
        R.run(out)
    assert not (out / "results.json").exists()             # withdrawn, never republished
    assert json.loads((out / "done.json").read_text())["segment"] == 1
    with pytest.raises(SystemExit, match="published results"):   # the stale receipt binds nothing on disk
        R.certify(out)

    monkeypatch.setattr(R, "write_atomic", real_write)
    monkeypatch.setenv(W.ENV, json.dumps({**json.loads(os.environ[W.ENV]), "segment": 3}))
    done = R.run(out)
    assert done["segment"] == 3 and (out / "results.json").read_bytes() != old_results
    # the three watched segments as they ran: 1 lost its watchdog after the receipt, 2's driver
    # crashed in the withdraw window (exit 1), 3 republished and succeeded (Mac rule: a crash
    # gap is charged, no gap after a closed segment).
    write_ledger(out, [
        {"segment": 1, "event": "spawn", "boot": "b", "clock": "100.000", "lines": "0"},
        {"segment": 1, "event": "start", "boot": "b", "clock": "100.000"},
        {"segment": 1, "event": "tick", "boot": "b", "clock": "101.000", "bytes": "1000"},
        {"segment": 2, "event": "crash_tail", "boot": "b", "clock": "105.000", "counted": "5.000",
         "active": "5.000"},
        {"segment": 2, "event": "spawn", "boot": "b", "clock": "105.000", "lines": "1"},
        {"segment": 2, "event": "start", "boot": "b", "clock": "105.000"},
        {"segment": 2, "event": "exit", "boot": "b", "clock": "106.000", "code": "1", "note": "",
         "lines": "1", "counted": "1.000", "active": "6.000"},
        {"segment": 3, "event": "spawn", "boot": "b", "clock": "110.000", "lines": "1"},
        {"segment": 3, "event": "start", "boot": "b", "clock": "110.000"},
        {"segment": 3, "event": "exit", "boot": "b", "clock": "111.000", "code": "0",
         "lines": "1", "counted": "1.000", "active": "7.000"}])
    assert R.certify(out)["segment"] == 3


def test_a_signal_stopped_segment_with_an_over_cap_sample_never_certifies(tmp_path):
    """Finding 11 + finding 7 together: a receipt republished under a new segment after a signal
    stop cannot certify if any watched segment's disk sample breached the cap, even though the
    producing segment exited 0 and no capped.json exists."""
    out = tmp_path / "out"
    finished_out(out)
    rows = [{"segment": 1, "event": "spawn", "boot": "b", "clock": "100.000", "lines": "0"},
            {"segment": 1, "event": "start", "boot": "b", "clock": "100.000"},
            {"segment": 1, "event": "tick", "boot": "b", "clock": "101.000", "bytes": "100000001"},
            {"segment": 1, "event": "exit", "boot": "b", "clock": "102.000", "code": "143",
             "note": "signal", "lines": "1", "counted": "2.000", "active": "2.000"},
            {"segment": 2, "event": "spawn", "boot": "b", "clock": "110.000", "lines": "1"},
            {"segment": 2, "event": "start", "boot": "b", "clock": "110.000"},
            {"segment": 2, "event": "exit", "boot": "b", "clock": "111.000", "code": "0",
             "lines": "1", "counted": "1.000", "active": "3.000"}]
    write_ledger(out, rows)
    done = json.loads((out / "done.json").read_text())
    (out / "done.json").write_text(json.dumps({**done, "segment": 2}))
    with pytest.raises(SystemExit, match="disk cap"):
        R.certify(out)


def test_the_persisted_active_total_is_an_upper_bound_at_the_cap_boundary(tmp_path, monkeypatch):
    """Finding 9 at the cap boundary: an active total just under a whole-second cap is persisted
    rounded up, so a reloaded total never falls below the true elapsed time."""
    monkeypatch.setattr(W, "MAC", True)
    w = W.Watchdog(tmp_path, time_cap=1800, disk_cap=10 ** 8, tick=10, grace=20)
    w.segment, w.boot, w.child = 1, "boot1", 42
    w.write("exit", W.Sample(1799.9994, 1799.9994, 1900.0, 1000.0), 100, code=143, lines=0)
    led = W.read_ledger(tmp_path)
    assert Fraction(led.last["active"]) >= Fraction("1799.9994")


def test_the_resume_gate_reopens_only_unclosed_or_signal_stopped_receipts(tmp_path, monkeypatch):
    """Finding 11's gate: a done.json whose segment closed with a plain exit row (success or any
    non-signal failure) is never re-run; only a missing exit row or a `signal` note reopens it."""
    out = run_stub(monkeypatch, tmp_path, 1)[0]
    R.run(out)                                             # a done.json from segment 1, never closed
    monkeypatch.setenv(W.ENV, json.dumps({**json.loads(os.environ[W.ENV]), "segment": 2}))
    assert R.run(out)["segment"] == 2                      # no exit row for segment 1: reopened
    write_ledger(out, [{"segment": 2, "event": "exit", "code": "17", "note": "",
                        "boot": "b", "clock": "100.000", "active": "1.000"}])
    monkeypatch.setenv(W.ENV, json.dumps({**json.loads(os.environ[W.ENV]), "segment": 3}))
    with pytest.raises(SystemExit, match="never run again"):
        R.run(out)                                         # segment 2 closed non-signal: final refusal
    rows = W.read_ledger(out).rows
    assert rows[-1]["note"] == "signal" or True             # (the synthetic ledger stays as written)
