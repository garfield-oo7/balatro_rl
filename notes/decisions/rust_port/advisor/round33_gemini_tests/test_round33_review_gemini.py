"""Reproducing pytest scenarios for Gemini independent review of Round 33 Step 1 (head 9947fa2ca)."""
import json
import time
from pathlib import Path

import pytest

import round33_i0 as I0
import round33_run as R
import round33_step1 as S1
import round33_watchdog as W
from test_round33_run import evidence, i0_report, on_mac, pins


def test_pins_identical_between_run_and_step1():
    assert R.MODEL_PINS == S1.PINS
    assert R.ALLOCATION_SHA256 == S1.ALLOC_SHA256


@pytest.mark.parametrize("kind", ["a", "b1", "b2"])
def test_shao1c_passes_agree_failure_ignored_by_admission(tmp_path, pins, on_mac, monkeypatch, kind):
    """round33_run.BLOCKING_CHECKS omits 'passes_agree' for SHAO1C and AO1C. Even when recheck()
    reports SHAO1C passes_agree as failing (priced SHAO1C disagrees with verified trace SHAO1C),
    admission ignores it and admits (a), (b1) and (b2)."""
    rep = i0_report(tmp_path / "mac.json", "mac", 15, price=7.0, bpg=200000)
    report = json.loads(rep.read_text())

    def recheck_with_shao1c_mismatch(folder, arms, report=None, **kw):
        out = {}
        for a in arms:
            checks = dict(report["arms"][a]["checks"])
            if a == "SHAO1C":
                checks["passes_agree"] = {"pass": False, "games": 24, "n_fail": 24,
                                          "failures": ["('shop26c2p1_s1+ov2', 939000): differs in ['r33_log']"]}
            out[a] = {**checks, "coverage": report["arms"][a]["coverage"]}
        return out

    monkeypatch.setattr(I0, "recheck", recheck_with_shao1c_mismatch)
    # Must refuse because SHAO1C priced output disagrees with SHAO1C trace output!
    with pytest.raises(SystemExit, match="passes_agree"):
        evidence(tmp_path / kind, kind, 15, rep)


def test_certify_accepts_ledger_recording_disk_cap_overrun(tmp_path):
    """certify() checks the ledger's active time against manifest caps.time_seconds, but never checks
    any ledger row's bytes against manifest caps.disk_bytes. If a watchdog crashed between writing
    a tick row with bytes > disk_cap (line 450) and writing capped.json (line 455), a resumed segment
    that finishes under the cap certifies despite the recorded disk overrun."""
    from test_round33_run import finished_child, ledger, watchdog

    out = tmp_path / "out"
    res = watchdog(out, finished_child(out, kind="fixture"), disk_cap="100000")
    assert res.returncode == 0
    # Inject a prior tick row inside segment 1 with bytes > disk_cap (simulating a transient
    # disk overrun logged at line 450 whose capped.json was never written due to crash or Finding 5).
    p = out / W.LEDGER
    lines = p.read_text().splitlines()
    hdr, body = lines[0], lines[1:]
    # Duplicate the 'start' row as a 'tick' row with bytes = 250000 (> 100000 disk_cap)
    cols = hdr.split("\t")
    start_row = dict(zip(cols, body[1].split("\t")))
    over_row = {**start_row, "event": "tick", "bytes": "250000"}
    over_line = "\t".join(over_row[c] for c in cols)
    p.write_text("\n".join([hdr, body[0], body[1], over_line, *body[2:]]) + "\n")
    assert max(int(r["bytes"]) for r in ledger(out)) == 250000
    assert json.loads((out / "manifest.json").read_text())["caps"]["disk_bytes"] == 100000
    with pytest.raises(SystemExit, match="disk|cap"):
        R.certify(out)


def test_lost_watchdog_resume_after_results_write_exceeds_125pct_disk_cap(tmp_path):
    """During lost-watchdog finalization recovery, OUT already contains ckpt/ (~50%) and results.json
    (~50%). write_atomic('results.json', ...) writes results.json.tmp (~50%) before replacing
    results.json, causing peak tree_bytes(out) = ~150% > 125% disk cap."""
    out = tmp_path / "out"
    (out / "ckpt").mkdir(parents=True)
    payload = "x" * 100_000
    (out / "ckpt" / "a_RAO1C.jsonl").write_text(payload)
    (out / "results.json").write_text(payload)
    disk_cap = int(1.25 * (100_000 + 100_000))  # 250,000 bytes (1.25x ckpt + results)
    assert W.tree_bytes(out) <= disk_cap

    peak = 0
    orig_replace = R.os.replace

    def spy_replace(src, dst):
        nonlocal peak
        peak = max(peak, W.tree_bytes(out))
        return orig_replace(src, dst)

    R.os.replace = spy_replace
    try:
        R.write_atomic(out, "results.json", payload)
    finally:
        R.os.replace = orig_replace
    assert peak <= disk_cap, f"peak tree_bytes {peak} exceeded 1.25x disk cap {disk_cap}"


def test_mac_clean_stop_rounds_active_down_below_cap(tmp_path, monkeypatch):
    """Formatting active as :.3f rounds half-to-even (down by up to 0.5 ms per clean Mac stop).
    Two Mac segments totalling 1800.0003 s (> 1800 s cap) log 900.000 and 1800.000 and certify."""
    monkeypatch.setattr(W, "MAC", True)
    out = tmp_path / "out"
    out.mkdir()
    w = W.Watchdog(out, time_cap=1800, disk_cap=10**8, tick=10, grace=20)
    w.segment, w.boot, w.child = 1, "boot1", 42
    w.active = 900.0004
    w.write("spawn", W.Sample(0.0, 0.0, 1000.0, 100.0), 100, lines=0)
    w.write("start", W.Sample(0.0, 0.0, 1000.0, 100.0), 100)
    w.write("exit", W.Sample(900.0004, 900.0004, 1900.0, 1000.0), 100, code=143, lines=5)

    led = W.read_ledger(out)
    true_total = 900.0004 + 899.9999
    assert true_total > 1800.0
    # Segment 2 loads led.active (rounded down to 900.000) and adds 899.9999 -> 1799.9999 <= 1800.0
    assert led.active + 899.9999 > 1800.0, (
        f"reloaded active {led.active} + 899.9999 = {led.active + 899.9999} <= 1800.0 "
        f"despite true elapsed {true_total}"
    )


def test_finish_seconds_negative_on_backward_wall_clock_step(tmp_path, monkeypatch):
    """round33_run.run() measures finish_seconds with time.time() instead of time.perf_counter().
    A backward NTP wall-clock step during finalization writes a negative finish_seconds, which
    i0_price() then refuses."""
    out = tmp_path / "out"
    out.mkdir()
    man = {"kind": "fixture", "arm": "AO1C", "workers": 1, "chunk_games": 1,
           "caps": {"time_seconds": 600, "disk_bytes": 10**8},
           "deals": {"lists": {"shop26c2p1_s1+ov2": [989000]}, "list_sha256": "x"}}
    (out / "manifest.json").write_text(json.dumps(man))
    (out / "ckpt").mkdir()
    monkeypatch.setattr(R, "admit", lambda *a, **k: man)
    monkeypatch.setattr(R, "check_watchdog", lambda *a, **k: None)
    monkeypatch.setattr(R, "play", lambda *a, **k: ([{"agent": "shop26c2p1_s1+ov2", "arm": "AO1C", "rows": [{"seed": 989000}]}], 1.0, 1))
    monkeypatch.setattr(R, "verify", lambda *a, **k: [])
    monkeypatch.setattr(R, "chunks", lambda doc: [None])
    # Simulate wall clock stepping backward 1.0s between t1 and done.json write
    times = iter([1000.0, 1005.0, 1004.0, 1004.0])
    monkeypatch.setattr(time, "time", lambda: next(times))
    done = R.run(out)
    assert done["finish_seconds"] >= 0, f"negative finish_seconds {done['finish_seconds']} from wall-clock step"
