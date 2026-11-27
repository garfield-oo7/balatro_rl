"""Round 34 recovery probes. Every write is to pytest's scratch directory."""

import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

import reevaluate
import round33_watchdog as W
import round34_check as C
import round34_run as D
import rust_shop_panel as S


def test_retry_manifest_after_a_stop_between_reservation_and_pin(tmp_path, monkeypatch):
    remote = tmp_path / "origin.git"
    checkout = tmp_path / "checkout"

    def git(*args, cwd=tmp_path):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)

    git("init", "--bare", "-b", "round34-run", str(remote))
    git("clone", str(remote), str(checkout))
    git("-c", "user.name=Test", "-c", "user.email=test@example.test",
        "commit", "--allow-empty", "-m", "base", cwd=checkout)
    git("push", "origin", "round34-run", cwd=checkout)
    ledger = checkout / "round34_launches.tsv"
    out = tmp_path / "smoke_mac"
    monkeypatch.setattr(D, "LEDGER", ledger)
    monkeypatch.setattr(D, "check_manifest", lambda *_: None)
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


def test_driver_crash_after_done_allows_reverification(tmp_path, monkeypatch):
    out = tmp_path / "smoke"

    def watchdog(code):
        return subprocess.run(
            [sys.executable, W.__file__, "--out", str(out), "--time-cap", "60",
             "--disk-cap", "500000", "--tick", "0.1", "--", sys.executable, "-c", code, str(out)],
            capture_output=True, text=True, timeout=15,
        )

    result = watchdog(
        "from pathlib import Path\n"
        "import json, os, signal, sys\n"
        "out = Path(sys.argv[1])\n"
        "(out / 'ckpt').mkdir()\n"
        "(out / 'ckpt' / 'last.jsonl').write_text('{}\\n')\n"
        "(out / 'done.json').write_text(json.dumps({'segment': 1}))\n"
        "os.kill(os.getpid(), signal.SIGKILL)\n"
    )
    assert result.returncode == 137, result.stderr
    exit_row = W.read_ledger(out).last
    assert (exit_row["event"], exit_row["code"], exit_row["note"]) == ("exit", "137", "")

    class ReachedAdmission(Exception):
        pass

    def admit(*args):
        raise ReachedAdmission

    monkeypatch.setenv(W.ENV, json.dumps({"segment": 2}))
    monkeypatch.setattr(D, "admit", admit)
    with pytest.raises(ReachedAdmission):
        D.run(out, "synthetic")


def test_export_retry_repairs_missing_cell_csv(tmp_path, monkeypatch):
    data = tmp_path / "data"
    out = tmp_path / "panel"
    out.mkdir()
    results = [
        {"agent": C.agent("candidate", k), "arm": C.ARM, "model": "test",
         "identity": {"model_sha256": "0" * 64, "flags": {}},
         "rows": [{"seed": d, "visits": [], "blinds": 3, "ante": 2, "won": 0}
                  for d in C.PANEL_DEALS],
         **{s: [] for s in ("events", "hand_events", "blinds", "hands", "game_end", "af_changes",
                            "af_sales", "ao_log", "lh_log", "rr_log", "rr_track")}}
        for k in C.COPIES
    ]
    (out / "results.json").write_text(json.dumps({"results": results, "thresholds": {}}))
    monkeypatch.setattr(reevaluate, "data_dir", lambda: data)
    monkeypatch.setattr(C, "stage_evidence", lambda *_: ({}, {"pass": True}))
    monkeypatch.setattr(S, "summarize", lambda _: {"mean_blinds": 3, "blinds_ci95": 0, "mean_steps": 1})

    cell = S.baseline_folder(data, results[-1]["agent"], C.ARM)
    missing = cell / "runs.csv.gz"
    # Model a lost unsynced rename (or an incomplete copy) with the three shared
    # tables and every other cell write intact.
    replace = os.replace
    with monkeypatch.context() as m:
        m.setattr(os, "replace", lambda src, dst: None if dst == missing else replace(src, dst))
        C.export_panel(out, "review")

    names = {f"{r['agent']}+shop{r['arm']}" for r in results}
    for name in ("eval_summary.csv", "eval_histogram.csv", "per_seed.csv"):
        with (data / name).open() as f:
            assert names <= {r["agent"].removesuffix(" greedy") for r in csv.DictReader(f)}
    assert not missing.exists()
    C.export_panel(out, "review")
    assert missing.exists()
