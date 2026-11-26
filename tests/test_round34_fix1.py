"""Round 34 build fix round 1 (round34/fix_brief_r1.md F1-F14): one test per property, red before its fix. Sol's four
probes (advisor/round34_r1_tests/test_review.py) are mirrored here unchanged in substance. No game is played."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict
from fractions import Fraction as F
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

import round33_run as R  # noqa: E402
import round34_check as C  # noqa: E402
import round34_run as D  # noqa: E402
import rust_scripted_shop as S  # noqa: E402
from test_round34_run import clean, inputs, receipt_doc, receipts  # noqa: E402,F401  (fixtures)

on_linux = pytest.mark.skipif(sys.platform != "linux" or R.host_id() != R.HOST_PINS["linux"],
                              reason="the pinned Linux host (its wheel, /proc, fork)")
needs_models = pytest.mark.skipif(any(C.model_failures(a) for a in C.MODEL_PINS),
                                  reason="needs the six final.zip and manifest.json files in runs/")


# ------------------------------------------------------------------------------------------------ F11
@pytest.mark.parametrize("raw", ["{bad", "[]", "1", "null", '"pilot"'])
def test_f11_a_malformed_admission_admits_nothing(monkeypatch, raw):
    monkeypatch.setenv(S.ROUND34_ADMISSION_ENV, raw)
    assert S.round34_admission() is not None                      # never "no admission": that admits every deal
    assert not S.round34_admits(980562, C.ARM, C.agent("parent", 1))
    for deal in (980562, 100000, 5):
        with pytest.raises(S.Round34ReservedDeal):
            S.check_round34_deal(deal, C.ARM, C.agent("parent", 1))


@pytest.mark.parametrize("var", ["BALATRO_SCORE_GUARD", "BALATRO_SCORE_ROUTE", "BALATRO_SCORE_RNG"])
def test_f11_the_driver_refuses_scorer_overrides(monkeypatch, var):
    monkeypatch.setenv(var, "1")
    with pytest.raises(SystemExit, match=var):
        D.check_manifest({})


# ------------------------------------------------------------------------------------------------ F12
def test_f12_panel_without_the_pilot_receipt_refuses(receipts):
    receipts("smoke_mac")
    sha = receipts("fresh", status="HELPS")
    with pytest.raises(SystemExit, match="pilot"):
        D.derive("panel", "mac", inputs(machine_workers=12), sha, D.present_receipts())


def test_f12_panel_binds_the_mac_smoke_whose_rss_sets_w(receipts):
    mac = receipts("smoke_mac")
    receipts("pilot")
    sha = receipts("fresh", status="HELPS")
    got = D.derive("panel", "mac", inputs(machine_workers=8), sha, D.present_receipts())
    assert got["receipts"]["smoke_mac"] == mac and got["workers_rule"]["m_source"] == "the Mac smoke's peak worker RSS"


# ------------------------------------------------------------------------------------------------ F13
def test_f13_code_pins_cover_every_script_a_stage_runs():
    import ao_check  # noqa: F401
    import finalize_panel  # noqa: F401
    import rust_shop_panel  # noqa: F401
    here = ROOT / "scripts"
    loaded = {Path(m.__file__).name for m in list(sys.modules.values())
              if getattr(m, "__file__", None) and Path(m.__file__).resolve().parent == here}
    assert loaded - set(D.code_pins()) == set()


def test_f13_panel_outcome_refuses_a_missing_or_invalid_game(monkeypatch, tmp_path):
    monkeypatch.setattr(C, "scan_output", lambda *a, **k: {"games": {}, "full": {}, "failures": ["x missing"]})
    (tmp_path / "results.json").write_text(json.dumps({"results": []}))
    cert = {"manifest": {"deals": {"lists": {}}, "host_key": "mac"}}
    with pytest.raises(SystemExit, match="unresolved"):
        C.panel_outcome(tmp_path, cert)


def test_f13_ckpt_lines_refuses_jsonl_and_gz_twins(tmp_path):
    import gzip
    (tmp_path / "ckpt").mkdir()
    name = f"{C.agent('parent', 1)}_{C.ARM}_part0of4"
    (tmp_path / "ckpt" / f"{name}.jsonl").write_text('{"a": 1}\n')
    (tmp_path / "ckpt" / f"{name}.jsonl.gz").write_bytes(gzip.compress(b'{"a": 1}\n'))
    with pytest.raises(SystemExit, match="twin"):
        list(C.ckpt_lines(tmp_path))


# ------------------------------------------------------------------------------------------------ F14
def game(**streams) -> dict:
    return {"identity": {"flags": {}}, "row": {"seed": 1, "blinds": 3}, **streams}


def test_f14_a_stream_missing_on_one_side_is_named():
    streams = C.r29.r28.declared_streams(C.CTRL, {})
    full = game(**{s: [] for s in (*streams, "lhf_exec")})
    gone = "hand_events"                                 # an empty declared stream the normalisation does not refill
    short = {k: v for k, v in full.items() if k != gone}
    assert any(f"stream {gone} missing" in m for m in C.r29.c25.compare_games("x", full, short, streams))
    for a, b in ((full, short), (short, full)):
        got = C.first_difference(a, b, False)
        assert got is not None and got["stream"] == gone and "missing" in got["keys"][0]


def test_f14_a_failure_with_no_stream_difference_still_names_one():
    streams = C.r29.r28.declared_streams(C.CTRL, {})
    g = game(**{s: [] for s in (*streams, "lhf_exec")})
    got = C.first_difference(g, g, False, ["copy 1 deal 1: hand event 1 has step None"])
    assert got is not None and got["stream"] and got["keys"] == ["copy 1 deal 1: hand event 1 has step None"]


# ------------------------------------------------------------------------------------------------ F8
def test_f8_publication_is_all_or_nothing_and_a_retry_keeps_or_finishes(tmp_path, monkeypatch):
    p = tmp_path / "receipts" / "pilot.json"
    p.parent.mkdir()
    stale = p.parent / ".pilot.json.99.tmp"                  # an interrupted earlier attempt's temporary file
    stale.write_bytes(b'{"half"')
    real_write = os.write

    def torn(fd, data):                                       # the process stops in the middle of the bytes
        real_write(fd, data[:5])
        raise KeyboardInterrupt
    monkeypatch.setattr(C.os, "write", torn)
    with pytest.raises(KeyboardInterrupt):
        C.publish_once(p, b'{"complete": true}\n')
    assert not p.exists()                                     # no final path, never a torn one
    monkeypatch.setattr(C.os, "write", real_write)
    sha = C.publish_once(p, b'{"complete": true}\n')          # the retry finishes it
    assert p.read_bytes() == b'{"complete": true}\n' and sha == C.sha256(p.read_bytes())
    assert stale.read_bytes() == b'{"half"'                   # evidence of the attempt is not deleted
    assert C.publish_once(p, b'{"complete": true}\n') == sha  # a retry keeps the complete artifact
    with pytest.raises(SystemExit, match="never replaced"):
        C.publish_once(p, b'{"other": true}\n')
    assert p.read_bytes() == b'{"complete": true}\n'
