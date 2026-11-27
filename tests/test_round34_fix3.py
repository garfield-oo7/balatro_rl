"""Round 34 build fix round 3 (round34/fix_brief_r3.md; Sol r3 findings 12-14): recovery after an interruption, one
test per property, red before its fix. Sol's three r3 probes (advisor/round34_r3_tests/test_round34_recovery.py) are
mirrored here unchanged in substance. No game is played; the git tests use a scratch checkout with a scratch remote."""
from __future__ import annotations

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import reevaluate  # noqa: E402
import round33_run as R  # noqa: E402
import round33_watchdog as W  # noqa: E402
import round34_check as C  # noqa: E402
import round34_run as D  # noqa: E402
import rust_shop_panel as S  # noqa: E402
from test_round34_run import clean, finished, inputs, receipts, watched  # noqa: E402,F401

on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="the pinned Linux host (its wheel, /proc)")
needs_models = pytest.mark.skipif(any(C.model_failures(a) for a in C.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


# ------------------------------------------------------------------------------------------------ finding 12
def scratch_checkout(tmp_path, monkeypatch) -> Path:
    remote, checkout = tmp_path / "origin.git", tmp_path / "checkout"

    def git(*args, cwd=tmp_path):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    git("init", "--bare", "-b", "round34-run", str(remote))
    git("clone", str(remote), str(checkout))
    git("-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "--allow-empty", "-m", "base",
        cwd=checkout)
    git("push", "origin", "round34-run", cwd=checkout)
    monkeypatch.setattr(D, "LEDGER", checkout / "round34_launches.tsv")
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
    return checkout


def publish(checkout: Path) -> None:
    for args in (["add", D.LEDGER.name], ["-c", "user.name=Test", "-c", "user.email=test@example.test", "commit", "-qm",
                                          "reserve"], ["push", "-q", "origin", "round34-run"]):
        subprocess.run(["git", "-C", str(checkout), *args], check=True, capture_output=True)


def test_r3_probe_retry_manifest_after_a_stop_between_reservation_and_pin(tmp_path, monkeypatch):  # Sol r3, mirrored
    scratch_checkout(tmp_path, monkeypatch)
    out = tmp_path / "smoke_mac"
    doc = {"stage": "smoke", "host_key": "mac"}
    write_text = Path.write_text

    def interrupted(self, *args, **kwargs):
        if self == out / "manifest.json.tmp":
            raise KeyboardInterrupt
        return write_text(self, *args, **kwargs)
    with monkeypatch.context() as m:
        m.setattr(Path, "write_text", interrupted)
        with pytest.raises(KeyboardInterrupt):
            D.write_manifest(out, doc)
    assert not (out / "manifest.json").exists()
    sha = D.write_manifest(out, doc)
    assert D.R.manifest_sha(out) == sha


@pytest.mark.parametrize("stop_at", ["pin", "ledger row"])
def test_a_stopped_manifest_never_admits_and_the_same_retry_completes_it(tmp_path, monkeypatch, stop_at):
    """A stop at either write of `manifest` leaves nothing that admits (a pin alone is no launch row); the retry with
    the same inputs completes it, and only the published row then admits."""
    checkout = scratch_checkout(tmp_path, monkeypatch)
    out = tmp_path / "smoke_mac"
    doc = {"stage": "smoke", "host_key": "mac"}
    target = out / "manifest.json" if stop_at == "pin" else D.LEDGER
    replace = os.replace

    def interrupted(src, dst):
        if Path(dst) == target:
            raise KeyboardInterrupt
        return replace(src, dst)
    with monkeypatch.context() as m:
        m.setattr(os, "replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            D.write_manifest(out, doc)
    with pytest.raises(SystemExit):
        D.admit(out, json_sha(doc))                      # nothing published: never a launch
    sha = D.write_manifest(out, doc)                     # the same inputs
    assert sha == json_sha(doc) == D.R.manifest_sha(out)
    with pytest.raises(SystemExit, match="uncommitted"):
        D.admit(out, sha)                                # reserved, not yet published
    publish(checkout)
    assert D.admit(out, sha) == doc


def json_sha(doc: dict) -> str:
    import hashlib
    return hashlib.sha256((json.dumps(doc, indent=1, sort_keys=True) + "\n").encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ finding 13
def watchdog_once(out: Path, code: str):
    return subprocess.run(
        [sys.executable, W.__file__, "--out", str(out), "--time-cap", "60", "--disk-cap", "500000", "--tick", "0.1",
         "--", sys.executable, "-c", code, str(out)], capture_output=True, text=True, timeout=15)


DONE_THEN = ("from pathlib import Path\n"
             "import json, os, signal, sys\n"
             "out = Path(sys.argv[1])\n"
             "(out / 'ckpt').mkdir()\n"
             "(out / 'ckpt' / 'last.jsonl').write_text('{}\\n')\n"
             "(out / 'done.json').write_text(json.dumps({'segment': 1}))\n")


class ReachedAdmission(Exception):
    pass


def reach_admission(monkeypatch):
    def admit(*args):
        raise ReachedAdmission
    monkeypatch.setenv(W.ENV, json.dumps({"segment": 2}))
    monkeypatch.setattr(D, "admit", admit)


def test_r3_probe_driver_crash_after_done_allows_reverification(tmp_path, monkeypatch):           # Sol r3, mirrored
    out = tmp_path / "smoke"
    result = watchdog_once(out, DONE_THEN + "os.kill(os.getpid(), signal.SIGKILL)\n")
    assert result.returncode == 137, result.stderr
    exit_row = W.read_ledger(out).last
    assert (exit_row["event"], exit_row["code"], exit_row["note"]) == ("exit", "137", "")
    reach_admission(monkeypatch)
    with pytest.raises(ReachedAdmission):
        D.run(out, "synthetic")


def test_a_done_json_whose_segment_exited_0_is_never_run_again(tmp_path, monkeypatch):
    out = tmp_path / "smoke"
    assert watchdog_once(out, DONE_THEN).returncode == 0
    reach_admission(monkeypatch)
    with pytest.raises(SystemExit, match="finished stage is never run again"):
        D.run(out, "synthetic")


@needs_models
@on_linux
def test_a_crash_after_done_certifies_only_by_the_later_segment_that_reverifies(clean, tmp_path):
    out = tmp_path / "jobs" / "smoke_linux"
    doc = D.build_manifest("smoke", inputs(machine_workers=2))
    sha = D.write_manifest(out, doc)
    caps = str(doc["caps"]["time_seconds"]), str(doc["caps"]["disk_bytes"])
    assert watched(out, sha, *caps, code_after="import os; os._exit(9)") == 9    # done.json written, then the crash
    assert json.loads((out / "done.json").read_text())["segment"] == 1
    with pytest.raises(SystemExit, match="did not succeed"):
        D.certify(out)                                   # the failed segment is never the evidence
    assert watched(out, sha, *caps) == 0                 # segment 2 re-verifies the cached games
    got = D.certify(out)
    assert got["done"]["segment"] == 2 and got["segments"] == [1, 2]
    assert len(C.per_game_e2e(got["manifest"], got["done"])) == 24     # every game still timed: the smoke prices


# ------------------------------------------------------------------------------------------------ finding 14
def panel_out(tmp_path, monkeypatch) -> tuple[Path, Path, list[dict]]:
    data, out = tmp_path / "data", tmp_path / "panel"
    out.mkdir()
    results = [
        {"agent": C.agent("candidate", k), "arm": C.ARM, "model": "test",
         "identity": {"model_sha256": "0" * 64, "flags": {}},
         "rows": [{"seed": d, "visits": [], "blinds": 3 + d % 2, "ante": 2, "won": 0} for d in C.PANEL_DEALS],
         **{s: [] for s in ("events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
                            "lh_log", "rr_log", "rr_track")}}
        for k in C.COPIES]
    (out / "results.json").write_text(json.dumps({"results": results, "thresholds": {}}))
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    monkeypatch.setattr(C, "stage_evidence", lambda *_: ({}, {"pass": True}))
    monkeypatch.setattr(S, "summarize", lambda _: {"mean_blinds": 3, "blinds_ci95": 0, "mean_steps": 1})
    return data, out, results


def test_r3_probe_export_retry_repairs_missing_cell_csv(tmp_path, monkeypatch):                  # Sol r3, mirrored
    data, out, results = panel_out(tmp_path, monkeypatch)
    missing = S.baseline_folder(data, results[-1]["agent"], C.ARM) / "runs.csv.gz"
    replace = os.replace
    with monkeypatch.context() as m:                     # a lost unsynced rename, the shared tables intact
        m.setattr(os, "replace", lambda src, dst: None if dst == missing else replace(src, dst))
        C.export_panel(out, "review")
    names = {f"{r['agent']}+shop{r['arm']}" for r in results}
    for name in ("eval_summary.csv", "eval_histogram.csv", "per_seed.csv"):
        with (data / name).open() as f:
            assert names <= {r["agent"].removesuffix(" greedy") for r in csv.DictReader(f)}
    assert not missing.exists()
    C.export_panel(out, "review")
    assert missing.exists()


def snapshot(root: Path) -> dict[str, tuple[bytes, int]]:
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(root.rglob("*"))
            if p.is_file()}


@pytest.mark.parametrize("damage", [
    lambda p: p.unlink(),                                # the rename lost
    lambda p: p.write_bytes(p.read_bytes()[:-9]),        # a torn gzip (no trailer)
    lambda p: p.write_bytes(b""),                        # renamed, its data lost
    lambda p: p.write_bytes(p.read_bytes()[:12] + b"\0" * (len(p.read_bytes()) - 12)),   # garbled
])
@pytest.mark.parametrize("name", ["runs.csv.gz", "identity.json"])
def test_an_incomplete_cell_file_is_repaired_and_a_complete_export_is_left_as_it_is(tmp_path, monkeypatch, damage,
                                                                                     name):
    data, out, results = panel_out(tmp_path, monkeypatch)
    C.export_panel(out, "review")
    whole = snapshot(data)
    p = S.baseline_folder(data, results[1]["agent"], C.ARM) / name
    damage(p)
    C.export_panel(out, "review")                        # repaired from the same certified OUT
    assert {k: v[0] for k, v in snapshot(data).items()} == {k: v[0] for k, v in whole.items()}
    before = snapshot(data)
    with pytest.raises(SystemExit, match="recorded already"):
        C.export_panel(out, "review again")              # complete: never replaced
    assert snapshot(data) == before


def test_a_complete_export_compressed_differently_is_left_as_it_is(tmp_path, monkeypatch):
    """Completeness is the recorded content, not one zlib build's compressed bytes (data/ travels between hosts)."""
    import gzip
    data, out, results = panel_out(tmp_path, monkeypatch)
    C.export_panel(out, "review")
    p = S.baseline_folder(data, results[0]["agent"], C.ARM) / "runs.csv.gz"
    p.write_bytes(gzip.compress(gzip.decompress(p.read_bytes()), compresslevel=1, mtime=0))
    before = snapshot(data)
    with pytest.raises(SystemExit, match="recorded already"):
        C.export_panel(out, "review again")
    assert snapshot(data) == before
