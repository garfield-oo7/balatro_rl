"""Stage 2 step 9, rule-fix candidate `dna_held_copy`: DNA's copy is a held card of the hand being scored (jackdaw 0.2.3,
py-rust023).

* Lua 1.0.1o: DNA in the `before` pass (card.lua:3411 `if context.before then`, DNA at :3501-3509): on the round's
  first hand of one card, `copy_card` and `G.hand:emplace(_card)` at once, so the held-card loop
  (functions/state_events.lua:784-) scores the copy (a Steel copy gives x1.5).
* Rust 0.2.3: `joker/batch_d.rs::dna` (lines 333-349): `Kind::Before`, copy emplaced in the hand.
* 42404f6: the copy is a `joker_creates` entry resolved after `score_hand` (game.py:739-743), so it is not held while
  the hand scores. Upstream G30 ("DNA's copy_card runs in score_hand's before pass and the copy joins the held hand at
  once", cca8384, not an ancestor of 42404f6).

Reproducer (rulefix_py.py `dna_steel_king`): DNA, the round's first hand is one Steel King, another Steel card held.
42404f6 scores 22 (one held Steel); Rust 33 (two). Both after-states hold the same cards (the copy is made on both), so
only the score differs, plus the hand order: Rust keeps the copy where `G.hand:emplace` puts it, at the end
(cardarea.lua:32-37; the hand is full, so no refill draw sorts it), 42404f6's hand has it in sorted position.
Switched off: the same board with DNA debuffed (no copy during scoring) gives 42404f6's total, chips and mult. The 2.1
golden walks hold three more such combos per pass (751043 t=6, 12, 13; notes_54, classifier `dna_held_copy`)."""
from __future__ import annotations

import collections
import copy
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402


def cards(d):
    return collections.Counter((c["front"], c["center"]) for a in ("hand", "deck", "discard") for c in d["areas"][a])


def test_dna_copy_scores_as_held_on_rust_not_on_42404f6():
    r = RS.rec("dna_steel_king")
    pre = RS.plain(r["pre"])
    assert [j["center"] for j in pre["areas"]["jokers"]] == ["j_dna"] and pre["current_round"]["hands_played"] == 0
    assert pre["areas"]["hand"][0]["center"] == "m_steel" and pre["areas"]["hand"][0]["front"].endswith("_K")
    rs_after = RS.run(pre, r["actions"])[0]
    py = RS.py_score(r["py"][0])
    assert py[:3] == (22.0, 15.0, 1.5) and RS.score(rs_after)[:3] == (33.0, 15.0, 2.25)
    # the same cards afterwards (the copy exists on both engines); only score paths and the hand order differ
    assert cards(rs_after) == cards(RS.plain(r["after"][0]))
    # switched off: DNA debuffed on the Rust board
    off = copy.deepcopy(pre)
    off["areas"]["jokers"][0]["debuff"] = True
    assert RS.score(RS.run(off, r["actions"])[0])[:3] == py[:3]


def test_dna_hand_order_after_the_play():
    """Recorded, part of the class: where the copy sits in the hand after the play differs (Rust: last, as emplace
    appends; 42404f6: in sorted position). The next action table's hand indices follow the order."""
    r = RS.rec("dna_steel_king")
    rs_after = RS.run(RS.plain(r["pre"]), r["actions"])[0]
    py_after = RS.plain(r["after"][0])
    rs_hand = [(c["front"], c["center"]) for c in rs_after["areas"]["hand"]]
    py_hand = [(c["front"], c["center"]) for c in py_after["areas"]["hand"]]
    assert sorted(rs_hand) == sorted(py_hand) and rs_hand != py_hand
    copy_card = (RS.plain(r["pre"])["areas"]["hand"][0]["front"], "m_steel")
    assert rs_hand[-1] == copy_card and py_hand[-1] != copy_card                 # Rust: last; 42404f6: sorted in
