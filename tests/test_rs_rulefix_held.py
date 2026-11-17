"""Stage 2 step 9, rule-fix candidate `red_seal_held` and its sibling Mime: a held card is retriggered only if it had an
effect on its first pass (jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o, the held-card loop of `G.FUNCS.evaluate_play` (functions/state_events.lua:784-830): `effects` = the card's
  own eval plus every joker's `individual` eval that returned something (:797-806); the Red seal repeats only
  `if next(eval) and (next(effects[1]) or #effects > 1)` (:813-818); Mime returns repetitions only
  `if ... (next(context.card_effects[1]) or #context.card_effects > 1)` (card.lua:3386-3394). Reserved Parking returns
  an effect only when its roll hits (card.lua:3302-3315, held cards).
* Rust 0.2.3: `scoring.rs:461-466` (`has_effect` gates `red_seal_repetitions`), `joker/batch_c.rs:453-466` (Mime, the
  same condition; comment "G20").
* 42404f6: the Red seal repeats always (`calculate_seal(repetition=True)`, scoring.py:779-784); `_mime` always returns
  repetitions (jokers.py:973-978). Upstream G20 ("the first pass's effects gate Red Seal and Mime retriggers",
  b8b7d79, not an ancestor of 42404f6).

Reproducers (rulefix_py.py `red_seal_parking`, `mime_parking`): Reserved Parking, one held King (Red seal, or Mime held),
every other held card a Stone card, one card played; seeds chosen so that the board's two `parking` rolls are a miss
then a hit. 42404f6 rolls twice and pays $1; Rust rolls once (the miss: no effect, no repeat) and pays $0. The states
after the play differ in exactly the money, the hand's dollars and the `parking` stream. Switched off on Rust: the King
repeated by hand (the Red seal or Mime removed, an unsealed copy of the King held next to it), so Rust rolls twice:
42404f6's money, dollars and `parking` stream."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402
import rust_rng as rr  # noqa: E402

CASES = ["red_seal_parking", "mime_parking"]
PATHS = [r"\$\.game\.dollars", r"\$\.sim\.last_score\.dollars", r"\$\.rng\.streams\.parking"]


def king(d):
    return next(i for i, c in enumerate(d["areas"]["hand"]) if c["front"].endswith("_K") and i != 0)


def repeated_by_hand(pre: dict) -> dict:
    d = copy.deepcopy(pre)
    i = king(d)
    k = copy.deepcopy(d["areas"]["hand"][i])
    k.pop("seal", None)
    d["areas"]["hand"][i] = dict(k)
    k["sort_id"] = max(c["sort_id"] for a in d["areas"].values() for c in a) + 1
    d["areas"]["hand"].insert(i + 1, k)
    d["sim"]["next_sort_id"] = k["sort_id"] + 1
    d["areas"]["jokers"] = [j for j in d["areas"]["jokers"] if j["center"] != "j_mime"]
    return d


def advances(pre: dict, after: dict) -> int | None:
    s0 = rr.stream_start("parking", pre["rng"]["streams"].get("parking"), pre["rng"]["seed"])
    return rr.count_advances(s0, after["rng"]["streams"]["parking"], 10)


@pytest.mark.parametrize("fid", CASES)
def test_held_retrigger_needs_an_effect_on_rust_not_on_42404f6(fid):
    r = RS.rec(fid)
    pre = RS.plain(r["pre"])
    r1, r2 = r["rolls"]
    assert r1 >= 0.5 > r2 and pre["game"]["probabilities_normal"] == 1
    hand = pre["areas"]["hand"]
    held = [c for i, c in enumerate(hand) if i != 0]
    assert [c["center"] for c in held].count("m_stone") == len(held) - 1          # one face card held: the King
    assert (hand[king(pre)].get("seal") == "Red") == (fid == "red_seal_parking")
    assert ("j_mime" in [j["center"] for j in pre["areas"]["jokers"]]) == (fid == "mime_parking")
    rs_after = RS.run(pre, r["actions"])[0]
    py_after = RS.plain(r["after"][0])
    assert (r["py"][0]["dollars"], r["py"][0]["score"]["dollars_earned"]) == (pre["game"]["dollars"] + 1, 1)
    assert (rs_after["game"]["dollars"], RS.score(rs_after)[3]) == (pre["game"]["dollars"], 0)
    hit, rest = RS.matching(RS.diff_paths(rs_after, py_after), PATHS)
    assert len(hit) == 3 and not rest, (hit, rest)
    assert (advances(pre, rs_after), advances(pre, py_after)) == (1, 2)
    # switched off: the King repeated by hand
    off = RS.run(repeated_by_hand(pre), r["actions"])[0]
    assert off["game"]["dollars"] == py_after["game"]["dollars"] and RS.score(off)[3] == 1
    assert off["rng"]["streams"]["parking"] == py_after["rng"]["streams"]["parking"]
    assert RS.score(off)[:3] == RS.py_score(r["py"][0])[:3]


def test_control_with_the_first_roll_a_hit_both_engines_repeat():
    """The condition is the first pass's effect: on the Rust board with the first roll made a hit (normal 2: every
    roll < 1 hits), the Red seal repeats and the stream advances twice, as 42404f6 always does."""
    r = RS.rec("red_seal_parking")
    pre = RS.plain(r["pre"])
    pre["game"]["probabilities_normal"] = 2
    after = RS.run(pre, r["actions"])[0]
    assert advances(pre, after) == 2 and RS.score(after)[3] == 2
