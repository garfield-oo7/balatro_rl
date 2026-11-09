"""Stage 2 step 9, rule-fix candidate `ox_matador`, with Bull and Bootstraps: The Ox takes the money during scoring,
before the jokers (jackdaw 0.2.3, py-rust023).

* Lua 1.0.1o: `G.FUNCS.evaluate_play` calls `G.GAME.blind:debuff_hand(...)` (functions/state_events.lua:614) before
  the jokers' `before` and main passes; The Ox there sets `triggered` and runs `ease_dollars(-G.GAME.dollars, true)`
  (blind.lua:560-569), instant (`if instant then _mod(mod)`, functions/common_events.lua:98-99). Matador pays when
  `G.GAME.blind.triggered` (card.lua:3719-3725); Bull and Bootstraps read `G.GAME.dollars + dollar_buffer`
  (card.lua:3936-3940, 4046), so they see $0 plus what Matador put in the buffer.
* Rust 0.2.3: `blind.rs:324-333` (The Ox in `blind_debuff_hand`, money set to 0 there; `:269-271` returns at once when
  the blind is disabled); Bull / Bootstraps `joker/batch_b.rs:72-76, 165-170, 199-205` (`dollars_with_buffer`).
* 42404f6: The Ox is applied after `score_hand` (game.py:745-760), so Matador's `triggered` test fails and Bull and
  Bootstraps read the pre-play money. Upstream G09 ("zeroes money after scoring instead of before", 08860da, not an
  ancestor of 42404f6).

Reproducers (rulefix_py.py `ox_*`): The Ox, one card played (High Card, the most played hand on both engines), $20,
jokers Bull, Bootstraps, Matador in two orders. 42404f6: Bull +40 chips, Bootstraps +8 mult, Matador $0, money 0 after.
Rust: Bull and Bootstraps read 0 (or Matador's $8 when Matador comes first), Matador pays $8, money 8 after.
Switched off on Rust: the same board with The Ox disabled during the play, then the money set to 0 (42404f6's order:
the Ox after scoring) gives 42404f6's total, chips, mult, hand dollars and money."""
from __future__ import annotations

import copy
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_rulefix_support as RS  # noqa: E402

CASES = ["ox_bull_bootstraps_matador", "ox_matador_bull_bootstraps"]


@pytest.mark.parametrize("fid", CASES)
def test_the_ox_takes_the_money_before_the_jokers_on_rust(fid):
    r = RS.rec(fid)
    pre = RS.plain(r["pre"])
    assert pre["blind"]["key"] == "bl_ox" and not pre["blind"]["disabled"] and pre["game"]["dollars"] == 20
    assert pre["current_round"]["most_played_poker_hand"] == "High Card"
    rs_after = RS.run(pre, r["actions"])[0]
    py = r["py"][0]
    assert py["score"]["hand_type"] == "High Card" and py["dollars"] == 0 and py["score"]["dollars_earned"] == 0
    assert rs_after["game"]["dollars"] == 8 and RS.score(rs_after)[3] == 8                  # Matador paid on Rust
    assert RS.score(rs_after)[0] < RS.py_score(py)[0]                                        # Bull / Bootstraps read less
    paths = RS.diff_paths(rs_after, r["after"][0])
    hit, rest = RS.matching(paths, [r"\$\.game\.(chips|dollars)", r"\$\.sim\.last_score\.(chips|mult|total|dollars)"])
    assert hit and not rest, rest
    # switched off: The Ox disabled during the play, the money taken after it
    off = copy.deepcopy(pre)
    off["blind"]["disabled"] = True
    o = RS.run(off, r["actions"])[0]
    assert RS.score(o) == RS.py_score(py), (RS.score(o), RS.py_score(py))
    assert o["game"]["dollars"] == 20
    o["game"]["dollars"] = 0
    o["blind"]["disabled"] = False
    hit, rest = RS.matching(RS.diff_paths(o, r["after"][0]), [r"\$\.blind\.triggered"])
    assert not rest, rest                                    # 42404f6 marks the Ox triggered after the play


def test_matador_first_feeds_bull_through_the_buffer():
    """Order matters on Rust as in Lua: with Matador first, Bull and Bootstraps read $0 + Matador's $8 buffer."""
    a = RS.run(RS.plain(RS.rec(CASES[0])["pre"]), RS.rec(CASES[0])["actions"])[0]
    b = RS.run(RS.plain(RS.rec(CASES[1])["pre"]), RS.rec(CASES[1])["actions"])[0]
    assert RS.score(b)[1] > RS.score(a)[1]
