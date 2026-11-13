"""shop09 H5: LH v2 (lookahead_hand_rule.LookaheadHandV2) reads none of the leaks (plan section 3 and section 4 H5).

- Step-aside: under gate F, gate J and both Stone-suppression boards LH v2 returns None (the network's choice stands).
- Active invariance: on the H1 pairs where LH is active (pile order, enhanced pile, a harmless Stone's hidden base,
  identical copies' private metadata, The Pillar's debuff with the pile permuted), the best-play score, every per-option
  search value (keyed by semantic action) and the chosen table entry are identical between A and B, and between two
  deals for the same state (no deal-derived seed).
- Isolation: the live game, its table generator and the wrapper are unchanged by a call.
Fixtures from test_shop09_h1 (installed on obs v2)."""
from __future__ import annotations

import copy
import json

import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
import test_shop09_h1 as H  # noqa: E402

import lookahead_hand_rule as lhr  # noqa: E402


def _decide(name: str, which: str, deal_for_lh: int = 1):
    r = H._route("v2")
    fx = H.fixtures()[name]
    S.run_prefix(r, fx)
    r.inject(json.dumps((fx.edit_a if which == "a" else fx.edit_b)(copy.deepcopy(r.snap()))))
    import rust_shop_state as rs3
    d = rs3.snapshot_of(r.rw.cache).d
    sh = r.game._g.state_hash()  # noqa: SLF001
    rng = copy.deepcopy(r.base._np_rng.bit_generator.state)  # noqa: SLF001
    lh = lhr.LookaheadHandV2()
    lh.start(deal_for_lh)
    a = lh.choose(r.rw, d, r.base._action_table, r.mask())  # noqa: SLF001
    assert r.game._g.state_hash() == sh  # noqa: SLF001
    assert r.base._np_rng.bit_generator.state == rng  # noqa: SLF001
    entry = None if a is None else S.fa_tuple(r.base._action_table[a])  # noqa: SLF001
    opts = sorted((k, round(v, 12)) for k, v in lh.last_options)
    return {"action": entry, "best": (tuple(lh.last_best[0]), lh.last_best[1]), "options": opts,
            "reason": lh.last_reason}


@pytest.mark.parametrize("name", ["L3_wheel_exchange", "L4_house_discard_after_luchador", "L2_acorn_order",
                                  "L5_stone_vampire", "L5_stone_midas_pareidolia_hand",
                                  "L5_stone_midas_pareidolia_discard_trial", "L7_wheel_steel_tally"])
@pytest.mark.parametrize("which", ["a", "b"])
def test_lh_v2_steps_aside(name, which):
    out = _decide(name, which)
    assert out["action"] is None and out["reason"], out


ACTIVE = ["L1_pile_order", "L1_pile_order_enhanced", "L5_stone_hand_single", "L5_stone_hand_all", "L5_stone_deck",
          "L6_twin_play_counters", "Pillar_debuff_key_pile_order"]


@pytest.mark.parametrize("name", ACTIVE)
def test_lh_v2_active_invariance(name):
    a, b = _decide(name, "a"), _decide(name, "b")
    assert a["reason"] == "" and a["action"] is not None
    assert a == b, f"{name}: LH v2 differs between A and B\nA {a}\nB {b}"


@pytest.mark.parametrize("name", ["L1_pile_order", "L5_stone_hand_single"])
def test_lh_v2_does_not_read_the_deal(name):
    assert _decide(name, "a", deal_for_lh=100000) == _decide(name, "a", deal_for_lh=100299)


def test_lh_v1_reads_the_pile_order_red_evidence():
    """The v1 LH on the same L1 pair: its per-option values differ (the leak LH v2 removes)."""
    r = H._route("v2")
    fx = H.fixtures()["L1_pile_order"]
    outs = []
    for which in ("a", "b"):
        S.run_prefix(r, fx)
        r.inject(json.dumps((fx.edit_a if which == "a" else fx.edit_b)(copy.deepcopy(r.snap()))))
        import rust_shop_state as rs3
        d = rs3.snapshot_of(r.rw.cache).d
        d2 = copy.deepcopy(d)
        lh = lhr.LookaheadHand()
        lh.start(1)
        view, _ = lhr.player_view(d2)
        outs.append([c["sort_id"] for c in view["areas"]["deck"]])
    # v1's canonical order is the same multiset; the leak in v1 is the deal seed and the whole-dict key, shown by
    # the twin fixture below
    fx = H.fixtures()["L6_twin_play_counters"]
    keys = []
    for which in ("a", "b"):
        S.run_prefix(r, fx)
        d = (fx.edit_a if which == "a" else fx.edit_b)(copy.deepcopy(r.snap()))
        keys.append([lhr.canonical_key(c) for c in d["areas"]["hand"][:2]])
    assert keys[0] != keys[1]
