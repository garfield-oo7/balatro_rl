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
42404f6 holds no roll. On that state Rust's skip panics ("an Orbital Tag carries its hand"): the transfer cannot
represent the case at all. With 42404f6's own result written into `orbital_choices` Rust levels the same hand, so the
two engines differ only in which roll picks the hand and when. The difference itself needs a native fixture (a run on
both engines from reset); G40 stays unadmitted (notes_9_10.md)."""
from __future__ import annotations

import copy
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
