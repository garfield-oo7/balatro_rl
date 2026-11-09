"""Stage 2 step 9, G40 (Orbital Tag hand): a probe, not an admission (jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o: the blind-select screen rolls each blind's Orbital hand once per ante from the visible hands
  (`create_UIBox_blind_choice`, functions/UI_definitions.lua:1506-1516, `pseudoseed('orbital')`); the tag reads it
  (`Tag:set_ability`, tag.lua:104-112) and levels it (tag.lua:191-197).
* Rust 0.2.3: `select.rs::blind_select_build` (lines 53-71: three 'orbital' rolls per ante over the visible hands in
  PAIRS_ORDER, stored in `game.orbital_choices`); the tag reads it (tags.rs:168).
* 42404f6: the hand is rolled when the tag is applied, from every hand sorted by order, visible or not
  (engine/tags.py:231-240); no state holds it. Upstream G40 (02c7b2b, not an ancestor of 42404f6).

What a transferred state can show (rulefix_py.py `g40_orbital_skip_small`: the Orbital Tag on the Small blind at
Ante 2, the Small blind skipped): the converter writes `game.orbital_choices` empty (field audit A4, IGNORE), because
42404f6 holds no roll. On that state Rust's skip panics ("an Orbital Tag carries its hand"). With 42404f6's own result
written into `orbital_choices` Rust levels the same hand, so the engines differ only in which roll picks the hand and
when. Decision 8 (stage2.md, option b): the converter refuses that transfer (`convert(..., next_action=SkipBlind)` on a
blind-select state whose skip awards an Orbital Tag raises RefusedTransfer and logs it in `convert.REFUSED`); the
refusal and its controls run on 42404f6 (stage2/build/orbital_refusal_py.py), and the Stage 2 data hold no such
transfer (15 states offer the tag, the tapes skip none). The difference itself: test_rs_rulefix_g40_native.py."""
from __future__ import annotations

import copy
import glob
import gzip
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402


def levels(d):
    return {h: v["level"] for h, v in d["hands"].items() if v["level"] != 1}


def test_transferred_orbital_skip_cannot_be_represented():
    r = RS.rec("g40_orbital_skip_small")
    pre = RS.plain(r["pre"])
    assert pre["phase"] == "blind_select" and pre["round_resets"]["blind_tags"]["Small"] == "tag_orbital"
    assert pre["round_resets"]["ante"] == 2 and pre["game"]["orbital_choices"] == {}
    with pytest.raises(BaseException, match="Orbital Tag carries its hand"):   # pyo3 PanicException (BaseException)
        RS.run(pre, r["actions"])


def test_with_42404f6s_hand_written_in_rust_levels_the_same_hand():
    r = RS.rec("g40_orbital_skip_small")
    py = levels(RS.plain(r["after"][0]))
    assert len(py) == 1 and list(py.values()) == [4]                        # +3 levels on one hand
    (hand,) = py
    other = "Pair" if hand != "Pair" else "Flush"
    for h, want in ((hand, py), (other, {other: 4})):
        d = copy.deepcopy(RS.plain(r["pre"]))
        d["game"]["orbital_choices"] = {"2": {"Small": h, "Big": other, "Boss": other}}
        assert levels(RS.run(d, r["actions"])[0]) == want


PY42 = os.environ.get("JRU_PY42", os.path.expanduser("~/.cache/jdvenvs/py-42404f6/bin/python"))
REFUSAL = RS.S.ROOT / "notes" / "decisions" / "rust_port" / "stage2" / "build" / "orbital_refusal_py.py"


def test_converter_refuses_the_orbital_skip_transfer_and_logs_it():
    """Decision 8: on 42404f6, convert(gs, hist, next_action=SkipBlind) on a blind-select state whose skip awards the
    Orbital Tag raises RefusedTransfer with one REFUSED entry (tape form and action object). Controls: SelectBlind, no
    next action, an Economy Tag on the blind, and the hand-play state after SelectBlind all convert, nothing logged."""
    assert os.path.exists(PY42), f"py-42404f6 is required: {PY42}"
    res = subprocess.run([PY42, "-I", str(REFUSAL)], capture_output=True, text=True, timeout=600,
                         env=dict(os.environ, OMP_NUM_THREADS="1"))
    assert res.returncode == 0, res.stdout[-2000:] + res.stderr[-2000:]
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["ok"] and out["slot"] == "Small"
    assert out["refused"]["refused"] and out["refused"]["entry"]["tag"] == "tag_orbital"
    assert "convert refused" in res.stderr                                  # logged
    for k in ("control_select", "control_none", "control_tag", "control_phase"):
        assert out[k] == {"refused": False, "logged": 0}, (k, out[k])


def test_stage2_data_hold_no_orbital_skip_transfer():
    """The Stage 2 re-exports (every walk sidecar row with its next action): 15 rows offer the Orbital Tag on the blind
    on deck; none is followed by SkipBlind, so the refusal removes nothing from the Stage 2 data."""
    files = glob.glob(os.path.join(RS.S.S2DATA, "s1plain", "*", "w*.jsonl.gz")) + \
        glob.glob(os.path.join(RS.S.S2DATA, "classes", "w*.jsonl.gz"))
    assert len(files) == 360 + 43, len(files)
    offered = skipped = 0
    for p in files:
        with gzip.open(p, "rt") as f:
            for r in map(json.loads, f):
                s = r.get("snap")
                if not s or s["phase"] != "blind_select":
                    continue
                slot = s["game"]["blind_on_deck"]
                if slot in ("Small", "Big") and s["round_resets"]["blind_tags"].get(slot) == "tag_orbital":
                    offered += 1
                    skipped += r["action"] == ["SkipBlind"]
    assert (offered, skipped) == (15, 0), (offered, skipped)
