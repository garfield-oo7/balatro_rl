"""Independent reproducing tests for Round 33 Step 1 review findings (head 9947fa2ca)."""
from __future__ import annotations

import hashlib
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

import round33_i0 as I
import round33_run as R
import round33_step1 as S1
import round33_watchdog as W
import test_round33_run as TR


def _minimal_ckpt_and_manifest(out: Path, *, kind: str = "fixture", arm: str = "AO1C",
                               time_cap: int = 60, disk_cap: int = 200_000,
                               n_games: int = 1, payload_bytes: int = 1000) -> tuple[dict, str, str]:
    """Write a minimal valid manifest.json, ckpt/*.jsonl, and results.json content (without done.json)."""
    out.mkdir(parents=True, exist_ok=True)
    (out / "ckpt").mkdir(exist_ok=True)
    agent = TR.P1
    deals = [989000 + i for i in range(n_games)]
    lists = {agent: deals}
    man = {
        "tool": R.TOOL, "kind": kind, "arm": arm, "arms": [arm], "agents": [agent],
        "models": {agent: R.MODEL_PINS[agent]},
        "deals": {"lists": lists, "list_sha256": R.list_sha(lists)},
        "allocation_sha256": None, "code": R.code_pins(), "git": R.git_head(), "trees": R.git_trees(),
        "host": R.host(), "workers": 1, "chunk_games": 1,
        "caps": {"time_seconds": time_cap, "disk_bytes": disk_cap},
        "i0_report_sha256": None, "i0_mac_report_sha256": None, "i0_ckpt_set_sha256": {},
    }
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    msha = R.manifest_sha(out)
    pad = "x" * payload_bytes
    lines = [json.dumps({"row": {"seed": d}, "pad": pad}) + "\n" for d in deals]
    ckpt_file = out / "ckpt" / f"{agent}_{arm}.jsonl"
    ckpt_text = "".join(lines)
    res_text = json.dumps({"results": [{"agent": agent, "arm": arm, "rows": [{"seed": d} for d in deals]}],
                           "pad": pad * n_games})
    return man, msha, ckpt_text, res_text, ckpt_file


# ------------------------------------------------------------------------------------------------ Finding 1
def test_f1_disk_cap_exceeded_during_sigterm_grace_not_capped_and_certifies(tmp_path):
    """During a SIGTERM grace period, Watchdog.run skips self.over() because reason == 'signal', so a disk-cap
    breach is logged in active_time.tsv without writing capped.json; after the transient file disappears and a
    resumed segment exits 0, certify() certifies the run because certify() never checks disk_bytes."""
    out = tmp_path / "run_f1"
    disk_cap = 100_000
    man, msha, ckpt_text, res_text, ckpt_file = _minimal_ckpt_and_manifest(
        out, time_cap=60, disk_cap=disk_cap, n_games=1, payload_bytes=500,
    )
    ready = tmp_path / "ready"
    # Segment 1 child: catches SIGTERM, writes a 250 KB temp file (> 100 KB disk_cap) during grace, waits for a
    # watchdog tick to observe and log it, unlinks the temp file, and exits cleanly.
    child1 = tmp_path / "child1.py"
    child1.write_text(f"""
import os, signal, time
from pathlib import Path
out = Path({str(out)!r})
got_term = [False]
signal.signal(signal.SIGTERM, lambda *_: got_term.__setitem__(0, True))
Path({str(ready)!r}).write_text("ready")
while not got_term[0]:
    time.sleep(0.05)
big = out / "results.json.tmp"
big.write_bytes(b"A" * 250_000)
time.sleep(0.6)
big.unlink()
raise SystemExit(143)
""")
    wd_script = str(Path(W.__file__).resolve())
    p1 = subprocess.Popen(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", str(disk_cap),
         "--tick", "0.1", "--grace", "5", "--", sys.executable, str(child1)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    for _ in range(100):
        if ready.exists():
            break
        time.sleep(0.05)
    assert ready.exists()
    p1.send_signal(signal.SIGTERM)
    p1.wait(timeout=15)

    # Bug part A: watchdog observed bytes > disk_cap in active_time.tsv, yet wrote no capped.json and exited 143.
    assert p1.returncode == 143, f"expected 143, got {p1.returncode}"
    assert not (out / W.CAPPED).exists(), "capped.json was unexpectedly written"
    led1 = W.read_ledger(out)
    max_bytes = max(int(r["bytes"]) for r in led1.rows)
    assert max_bytes > disk_cap, f"expected ledger to record bytes > {disk_cap}, got {max_bytes}"

    # Segment 2 resumes, writes ckpt + results.json + done.json under disk_cap, and exits 0.
    child2 = tmp_path / "child2.py"
    child2.write_text(f"""
import hashlib, json, os, sys
from pathlib import Path
sys.path.insert(0, {str(Path(R.__file__).resolve().parent)!r})
import round33_run as R
out = Path({str(out)!r})
(out / "ckpt" / {ckpt_file.name!r}).write_text({ckpt_text!r})
res_text = {res_text!r}
(out / "results.json").write_text(res_text)
ck = R.ckpt_sha256(out)
seg = json.loads(os.environ["ROUND33_WATCHDOG"])["segment"]
done = {{
    "manifest_sha256": {msha!r}, "kind": "fixture", "arm": "AO1C", "games": 1, "played": 1,
    "results_sha256": hashlib.sha256(res_text.encode()).hexdigest(),
    "validity": [], "ao_check": "pass", "ckpt_sha256": ck, "ckpt_set_sha256": R.ckpt_set_sha256(ck),
    "segment": seg,
}}
(out / "done.json").write_text(json.dumps(done, indent=1, sort_keys=True) + "\\n")
""")
    p2 = subprocess.run(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", str(disk_cap),
         "--tick", "0.1", "--grace", "5", "--", sys.executable, str(child2)],
        capture_output=True, text=True, timeout=15,
    )
    assert p2.returncode == 0, p2.stderr

    # Bug part B: certify() certifies OUT even though active_time.tsv recorded bytes > disk_cap!
    done = R.certify(out)
    assert done["segment"] == 2
    assert max(int(r["bytes"]) for r in W.audit(out)) > disk_cap


# ------------------------------------------------------------------------------------------------ Finding 2
def test_f2_lost_watchdog_finalization_resume_caps_on_results_tmp_spike(tmp_path):
    """On the documented 'lost watchdog at finalization' recovery path, OUT already holds ckpt + results.json.
    When the resumed segment re-runs write_atomic('results.json'), results.json.tmp coexists with results.json,
    spiking tree_bytes(out) to ~1.5x (> the 1.25x disk cap of b1/b2) and causing the watchdog to cap the run."""
    out = tmp_path / "run_f2"
    # ckpt ~ 200 KB, results.json ~ 200 KB => steady-state ~ 400 KB.
    # Prereg 7 disk cap for (b1)/(b2) = 1.25 * (ckpt + results) ~ 500 KB.
    man, msha, ckpt_text, res_text, ckpt_file = _minimal_ckpt_and_manifest(
        out, time_cap=60, disk_cap=500_000, n_games=1, payload_bytes=200_000,
    )
    ckpt_file.write_text(ckpt_text)
    (out / "results.json").write_text(res_text)
    steady = W.tree_bytes(out)
    disk_cap = int(steady * 5 // 4)  # exact 1.25x margin from prereg section 7
    assert steady < disk_cap

    # Simulate segment 1 whose watchdog died right after results.json was written (no exit row).
    boot = W.boot_id()
    clk = f"{W.recovery_clock():.3f}"
    rule = "mac" if W.MAC else "linux"
    (out / W.LEDGER).write_text(
        "\t".join(W.COLUMNS) + "\n"
        + f"2026-11-26T00:00:00.000000Z\t1.000\t1\tspawn\t0.000\t0.000\t0\t0\t0\t0.1\t{clk}\t{boot}\t{rule}\t\t\n"
        + f"2026-11-26T00:00:01.000000Z\t2.000\t1\tstart\t0.010\t0.010\t{steady}\t\t999999\t0.1\t{clk}\t{boot}\t{rule}\t\t\n"
    )
    # Segment 2 runs write_atomic(out, "results.json", res_text) with a brief fsync latency (like a 1.5 GB write).
    resumer = tmp_path / "resumer.py"
    resumer.write_text(f"""
import os, sys, time
from pathlib import Path
sys.path.insert(0, {str(Path(R.__file__).resolve().parent)!r})
import round33_run as R
real_fsync = os.fsync
def slow_fsync(fd):
    time.sleep(0.5)  # represents flushing a multi-hundred-MB / 1.5-GB results.json.tmp
    return real_fsync(fd)
os.fsync = slow_fsync
R.write_atomic(Path({str(out)!r}), "results.json", {res_text!r})
""")
    wd_script = str(Path(W.__file__).resolve())
    p = subprocess.run(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", str(disk_cap),
         "--tick", "0.05", "--grace", "2", "--", sys.executable, str(resumer)],
        capture_output=True, text=True, timeout=15,
    )
    assert p.returncode == W.CAPPED_EXIT, f"expected CAPPED_EXIT (3), got {p.returncode}: {p.stderr}"
    capped = json.loads((out / W.CAPPED).read_text())
    assert capped["reason"] == "disk"
    assert capped["bytes"] > disk_cap


# ------------------------------------------------------------------------------------------------ Finding 3
def test_f3_sigterm_around_done_json_permanently_bricks_run(tmp_path):
    """If an operator SIGTERM hits the watchdog right after done.json is written (e.g. during post-done print /
    interpreter teardown), the watchdog writes an exit row with code 143. Now certify() refuses (code != 0),
    round33_run.run() refuses to resume (segment 1 has an exit row), and the launch registry blocks a new OUT."""
    out = tmp_path / "run_f3"
    man, msha, ckpt_text, res_text, ckpt_file = _minimal_ckpt_and_manifest(
        out, time_cap=60, disk_cap=200_000, n_games=1, payload_bytes=500,
    )
    # Driver writes valid ckpt, results.json, and done.json (while watchdog is still parent!), then spends 0.5s
    # printing/tearing down Python when SIGTERM arrives.
    driver = tmp_path / "driver_f3.py"
    driver.write_text(f"""
import hashlib, json, os, sys, time
from pathlib import Path
sys.path.insert(0, {str(Path(R.__file__).resolve().parent)!r})
import round33_run as R
out = Path({str(out)!r})
wd_pid = os.getppid()
(out / "ckpt" / {ckpt_file.name!r}).write_text({ckpt_text!r})
res_text = {res_text!r}
R.write_atomic(out, "results.json", res_text)
ck = R.ckpt_sha256(out)
seg = json.loads(os.environ["ROUND33_WATCHDOG"])["segment"]
done = {{
    "manifest_sha256": {msha!r}, "kind": "fixture", "arm": "AO1C", "games": 1, "played": 1,
    "results_sha256": hashlib.sha256(res_text.encode()).hexdigest(),
    "validity": [], "ao_check": "pass", "ckpt_sha256": ck, "ckpt_set_sha256": R.ckpt_set_sha256(ck),
    "segment": seg,
}}
R.write_atomic(out, "done.json", json.dumps(done, indent=1, sort_keys=True) + "\\n", wd_pid)
time.sleep(2.0)  # simulates post-done print / torch+jackdaw teardown window
""")
    wd_script = str(Path(W.__file__).resolve())
    p = subprocess.Popen(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", "200000",
         "--tick", "0.1", "--grace", "5", "--", sys.executable, str(driver)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    for _ in range(100):
        if (out / "done.json").exists():
            break
        time.sleep(0.05)
    assert (out / "done.json").exists()
    p.send_signal(signal.SIGTERM)
    p.wait(timeout=15)
    assert p.returncode == 143
    assert not (out / W.CAPPED).exists()
    assert not (out / "invalid.json").exists()

    # 1. Cannot certify (exit code is 143 != 0)
    with pytest.raises(SystemExit, match="no exit row with code 0"):
        R.certify(out)

    # 2. Cannot resume under watchdog segment 2 (round33_run.run refuses because segment 1 has an exit row!)
    p2 = subprocess.run(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", "200000",
         "--tick", "0.1", "--grace", "5", "--", sys.executable, str(Path(R.__file__).resolve()),
         "run", "--out", str(out)],
        capture_output=True, text=True, timeout=15,
    )
    assert p2.returncode != 0
    assert "closed with its exit row" in p2.stderr

    # 3. For an evidence run, launch registry already binds kind -> out, so a fresh OUT2 is also refused:
    R.register(out, "a", msha, launch=True)
    with pytest.raises(SystemExit, match="launched already"):
        R.register(tmp_path / "run_f3_retry", "a", msha, launch=True)


# ------------------------------------------------------------------------------------------------ Finding 4
def test_f4_i0_derived_refuses_non_code_commit_during_i0(monkeypatch, tmp_path):
    """Under A1.1 and build_design.md ('Head bound by tree'), round33_i0 allows a non-code commit during I0
    (checking git_trees(), not git_head()). Yet round33_run.i0_derived compares raw man['git'] == rep['git_head'],
    wrongly refusing admission when an arm's priced output recorded the earlier commit with identical trees."""
    monkeypatch.setattr(R, "model_sha", lambda a: R.MODEL_PINS[a])
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: True)
    monkeypatch.setattr(R, "host_id", lambda: R.HOST_PINS["mac"])
    monkeypatch.setattr(I, "recheck", lambda folder, arms, report, **k: {
        a: {**report["arms"][a]["checks"], "coverage": report["arms"][a]["coverage"]} for a in arms})

    head_now = R.git_head()
    prev_commit = "0" * 40  # represents a commit with identical scripts/, native/, tests/ trees (e.g. a notes commit)
    trees_now = R.git_trees()
    monkeypatch.setattr(R, "git_trees", lambda rev="HEAD": trees_now)

    # Build a passing Mac I0 report whose git_head is head_now (end of I0 batch), while AO1C's priced manifest
    # recorded prev_commit (same git_trees and code_pins, as happens when a log/notes commit lands mid-I0).
    rep = TR.i0_report(tmp_path / "mac.json", "mac", 15)
    ao_man_path = rep.parent / "AO1C" / "manifest.json"
    ao_man = json.loads(ao_man_path.read_text())
    ao_man["git"] = prev_commit
    ao_man["trees"] = trees_now
    ao_man_path.write_text(json.dumps(ao_man, indent=1, sort_keys=True) + "\n")
    # Rebind AO1C's done.json manifest_sha256 so AO1C stays a certified priced output from prev_commit.
    ao_done_path = rep.parent / "AO1C" / "done.json"
    ao_done = json.loads(ao_done_path.read_text())
    ao_done["manifest_sha256"] = R.manifest_sha(rep.parent / "AO1C")
    ao_done_path.write_text(json.dumps(ao_done, indent=1, sort_keys=True) + "\n")

    # Sanity: AO1C's priced output has identical trees and code_pins and certifies cleanly.
    assert ao_man["trees"] == trees_now
    assert R.certify(rep.parent / "AO1C")["manifest_sha256"] == R.manifest_sha(rep.parent / "AO1C")

    # Bug: admission refuses all three evidence arms solely on raw man["git"] != rep["git_head"]!
    for kind, arm in (("a", "SHAO1C"), ("b1", "RAO1C"), ("b2", "RR78AO1C")):
        with pytest.raises(SystemExit, match="git head"):
            R.build_manifest(kind, arm, 15, i0={"report": rep})


# ------------------------------------------------------------------------------------------------ Finding 5
def test_f5_admission_ignores_failing_passes_agree_for_shao1c_and_ao1c(monkeypatch, tmp_path):
    """round33_run.BLOCKING_CHECKS omits 'passes_agree' for AO1C and SHAO1C, even though round33_i0 treats
    passes_agree as gating for all 4 arms and check_ii never inspects SHAO1C's priced output. Running the REAL
    round33_i0.recheck on an I0 folder where SHAO1C's priced pass disagrees with its trace pass (different blinds
    and r33_log) and AO1C's trace ckpt is empty, recheck computes passes_agree=False for both, yet admission
    admits (a), (b1), and (b2)."""
    monkeypatch.setattr(R, "model_sha", lambda a: R.MODEL_PINS[a])
    monkeypatch.setattr(R, "tree_clean", lambda *a, **k: True)
    monkeypatch.setattr(R, "host_id", lambda: R.HOST_PINS["mac"])

    rep_path = TR.i0_report(tmp_path / "mac.json", "mac", 15)
    folder = rep_path.parent
    doc = json.loads(rep_path.read_text())

    # Build real trace/ files for AO1C, SHAO1C, RAO1C, RR78AO1C matching the 24 base games in the priced outputs.
    rows = I.committed_rows()[:24]
    arch = {}
    for arm in R.ALL_ARMS:
        done = json.loads((folder / arm / "done.json").read_text())
        priced_games = {(a, d): g for a, d, g in S1.iter_certified(folder / arm, done["ckpt_sha256"])}
        tdir = folder / "trace" / arm / "b00"
        (tdir / "ckpt").mkdir(parents=True)
        (tdir / "traces").mkdir(parents=True)
        ckpt_p = tdir / "ckpt" / f"{arm}.jsonl"
        tr_p = tdir / "traces" / f"{arm}.jsonl"
        ckpt_lines, tr_lines = [], []
        for _, a, d, _ in rows:
            g = json.loads(json.dumps(priced_games[(a, d)]))
            g.setdefault("events", [])
            g.setdefault("blinds", [])
            g.setdefault("hands", [])
            g.setdefault("ao_log", [])
            g["row"].setdefault("visits", [])
            g["thresholds"] = {}
            if arm == "AO1C":
                arch[(a, d)] = g
                # Intentionally leave AO1C trace ckpt empty (0 lines!) while keeping its trace records intact:
                # check_i will still pass on the 24 priced lines alone, while passes_agree fails!
            elif arm == "SHAO1C":
                # Make SHAO1C's trace line differ from its priced line (e.g. different r33_calls / blinds):
                g["row"]["r33_calls"] = 5
                g["row"]["r33_swaps"] = 1
                g["row"]["blinds"] = 99
                ckpt_lines.append(json.dumps(g) + "\n")
            elif arm == "RAO1C":
                g["rao_log"] = [{"outcome": "swap"}] if g["row"].get("rao_swaps") else []
                # Put matching events/blinds/rao_log into both priced and trace? Even simpler: keep no swaps
                # on games without swaps, and for swap games keep matching priced/trace below.
                ckpt_lines.append(json.dumps(g) + "\n")
            else:
                g["rr_log"] = [{"kind": "reroll"}] if g["row"].get("rr_rerolls") else []
                ckpt_lines.append(json.dumps(g) + "\n")
            tr_lines.append(json.dumps({"agent": a, "deal": d, "reset_hash": "rh0", "trace": [[0, 1, "h0"]],
                                        "trades": [], "rule_idx": []}) + "\n")
        ckpt_p.write_text("".join(ckpt_lines))
        tr_p.write_text("".join(tr_lines))
        doc["arms"][arm]["trace_sha256"] = {
            str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in (ckpt_p, tr_p)
        }

    # For RAO1C and RR78AO1C, align priced checkpoints with trace checkpoints and patch check_iii/check_iv/coverage
    # cleanly? Even cleaner: test AO1C + SHAO1C directly with real I.recheck for ("AO1C", "SHAO1C")!
    monkeypatch.setattr(I, "archive_records", lambda _rows, _arch: arch)
    # Also add thresholds/streams to each AO1C priced ckpt file (one file per agent) so check_i passes against arch:
    for p in sorted((folder / "AO1C" / "ckpt").iterdir()):
        ag = p.name.removesuffix("_AO1C.jsonl")
        p.write_text("".join(json.dumps(arch[(a, d)]) + "\n" for _, a, d, _ in rows if a == ag))
    ao_done = json.loads((folder / "AO1C" / "done.json").read_text())
    ao_done["ckpt_sha256"] = R.ckpt_sha256(folder / "AO1C")
    ao_done["ckpt_set_sha256"] = R.ckpt_set_sha256(ao_done["ckpt_sha256"])
    (folder / "AO1C" / "done.json").write_text(json.dumps(ao_done, indent=1, sort_keys=True) + "\n")
    doc["arms"]["AO1C"]["bytes_per_game"] = R.i0_measure(folder / "AO1C")["bytes_per_game"]

    # Run the REAL round33_i0.recheck on AO1C and SHAO1C (no mocking of recheck, check_i, check_ii, passes_agree!):
    again = I.recheck(folder, ("AO1C", "SHAO1C"), report=doc)
    assert again["AO1C"]["i"]["pass"] is True and again["AO1C"]["i"]["games"] == 24      # missed empty trace ckpt!
    assert again["AO1C"]["passes_agree"]["pass"] is False                                 # real failure!
    assert again["SHAO1C"]["ii"]["pass"] is True                                          # never checked priced pass!
    assert again["SHAO1C"]["passes_agree"]["pass"] is False                               # real failure!

    # Now put the recomputed check_i / check_ii into i0_report.json while keeping pass=True, and run i0_price
    # (delegating AO1C/SHAO1C to the real recheck and keeping RAO1C/RR78AO1C passing):
    doc["arms"]["AO1C"]["checks"]["i"] = again["AO1C"]["i"]
    doc["arms"]["SHAO1C"]["checks"]["ii"] = again["SHAO1C"]["ii"]
    rep_path.write_text(json.dumps(doc, indent=1))

    real_recheck = I.recheck

    def hybrid_recheck(fld, arms, report, **kw):
        real_got = real_recheck(fld, ("AO1C", "SHAO1C"), report=report, **kw)
        for a in arms:
            if a not in real_got:
                real_got[a] = {**report["arms"][a]["checks"], "coverage": report["arms"][a]["coverage"]}
        return real_got

    monkeypatch.setattr(I, "recheck", hybrid_recheck)
    # Bug: admission accepts all three evidence arms even though real recheck returned passes_agree=False for
    # both AO1C and SHAO1C!
    for kind, arm in (("a", "SHAO1C"), ("b1", "RAO1C"), ("b2", "RR78AO1C")):
        m = R.build_manifest(kind, arm, 15, i0={"report": rep_path})
        R.check_manifest(m, {"report": rep_path})
        assert m["kind"] == kind


# ------------------------------------------------------------------------------------------------ Finding 6
def test_f6_tail_seconds_float_undercharges_integer_decimal_gap():
    """tail_seconds uses binary float subtraction, returning 60 instead of 61 for '100.003' -> '160.003',
    undercharging a true advance up to 60.000999 s."""
    assert W.tail_seconds("100.003", "160.003") == 60  # should be 61 to cover up to 60.000999 s


# ------------------------------------------------------------------------------------------------ Finding 7
def test_f7_torn_first_ledger_row_runs_to_completion_then_fails_certify(tmp_path):
    """When segment 1's initial spawn line is torn (led.last is None, led.torn is True), Watchdog.run does not
    refuse up front: it runs the child to exit 0, writing a ledger that audit() then refuses."""
    out = tmp_path / "run_f7"
    out.mkdir()
    (out / W.LEDGER).write_text("\t".join(W.COLUMNS) + "\n2026-11-26T00:00:00Z\t1.000\t1\tspawn")  # torn, no newline
    wd_script = str(Path(W.__file__).resolve())
    p = subprocess.run(
        [sys.executable, wd_script, "--out", str(out), "--time-cap", "60", "--disk-cap", "1000000",
         "--tick", "0.1", "--", sys.executable, "-c", "pass"],
        capture_output=True, text=True, timeout=15,
    )
    assert p.returncode == 0  # ran the child instead of refusing up front
    with pytest.raises(SystemExit, match="unreadable"):
        W.audit(out)
