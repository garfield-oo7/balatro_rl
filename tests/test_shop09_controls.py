"""shop09 obs v2 on the evaluation route: H1+ positive controls, gate values, the fail-closed raise, column 13, H3
(nothing-hidden identity with v1 on natural games), H6 (S9 seed contract) and H7 (pure reads change nothing).
Plan `notes/decisions/shop09_plan.md` section 4. Fixtures from test_shop09_h1 / shop09_support."""
from __future__ import annotations

import copy
import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
import test_shop09_h1 as H  # noqa: E402
from shop09_support import SELECT, Fixture, area  # noqa: E402

import public_view as pv  # noqa: E402


def _member(name: str, version: str = "v2", which: str = "a") -> dict:
    return S.member(H._route(version), H.fixtures()[name], which)


# ------------------------------------------------------------------------------------------------ H1+ positive controls
def test_discard_menu_still_on_outside_gates():
    m = _member("L1_pile_order")
    assert m["obs"]["menu_discard"].any() and m["obs"]["menu_discard_ratio"].any()


def test_known_discards_set_histogram_bits_outside_gate_f():
    v1, v2 = _member("L5_stone_hand_single", "v1"), _member("L5_stone_hand_single", "v2")
    # no Stone in the discard pile here: the histogram is the encoder's own
    assert np.array_equal(v1["obs"]["global"][pv.HIST], v2["obs"]["global"][pv.HIST])
    m = S.member(H._route("v2"), Fixture("play", H.DEALS[3], [("step", SELECT), ("step", S.PLAY)]), "a")
    assert m["obs"]["global"][pv.HIST].any()


def test_stone_row_keeps_public_fields_and_previews_stay_on():
    m = _member("L5_stone_hand_single")
    row = m["obs"]["hand_card"][0]
    assert all(row[c] == 0.0 for c in pv.STONE_ROW_COLS)
    assert row[3] > 0.0                                   # the enhancement (Stone) is public
    assert m["obs"]["menu"].any() and m["obs"]["menu_high"].any()


@pytest.mark.parametrize("name", ["L5_stone_vampire", "L5_stone_midas_pareidolia_hand",
                                  "L5_stone_midas_pareidolia_discard_trial"])
def test_stone_suppression_turns_scores_off_keeps_public_channels(name):
    m = _member(name)
    o = m["obs"]
    assert not o["menu"].any() and not o["menu_high"].any()
    assert not o["menu_discard"].any() and not o["menu_discard_ratio"].any()
    assert not o["hand_summary"][0:26].any() and not o["hand_summary"][46:60].any()
    assert o["hand_summary"][28:46].any()                 # tallies and pile size stay


def test_gate_j_turns_scores_off_keeps_gaps_tallies_hidden_menu():
    o = _member("L2_acorn_order")["obs"]
    assert not o["menu"].any() and not o["menu_high"].any() and not o["menu_discard"].any()
    assert not o["hand_summary"][0:26].any() and not o["hand_summary"][46:60].any()
    assert o["hand_summary"][28:46].any()
    # gaps: computed (the v1 value on the same state, which is visible-card only)
    v1 = _member("L2_acorn_order", "v1")["obs"]
    assert np.array_equal(o["hand_summary"][26:28], v1["hand_summary"][26:28])


@pytest.mark.parametrize("name", ["L3_wheel_exchange", "L3_mark_exchange", "L4_house_discard_exchange",
                                  "L4_house_discard_after_luchador"])
def test_gate_f_zeroes_tallies_draws_histogram_keeps_piles_and_interest(name):
    v1, v2 = _member(name, "v1")["obs"], _member(name, "v2")["obs"]
    assert not v2["hand_summary"][28:45].any()
    assert v2["hand_summary"][45] == v1["hand_summary"][45] > 0
    g1, g2 = v1["global"], v2["global"]
    assert not g2[pv.HIST].any() and not g2[pv.PROXIMITY].any() and not g2[pv.OUTS].any()
    assert g2[229] == g1[229]
    keep = np.ones(g1.shape, dtype=bool)
    keep[pv.HIST] = keep[pv.PROXIMITY] = keep[pv.OUTS] = False
    assert np.array_equal(g1[keep], g2[keep])
    assert not v2["menu_discard"].any()


def test_gate_f_keeps_scores_without_tally_jokers():
    o = _member("L3_wheel_exchange")["obs"]
    assert o["menu"].any()


def test_tally_suppression_under_gate_f():
    o = _member("L7_wheel_steel_tally")["obs"]
    assert not o["menu"].any() and not o["hand_summary"][0:26].any()


def test_times_played_zero_in_rows():
    o = _member("L6_twin_play_counters")["obs"]
    assert not o["hand_card"][:, pv.TIMES_PLAYED_COL].any()


def test_all_stone_hand_marks_first_visible_stone_and_has_candidates():
    o = _member("L5_stone_hand_all")["obs"]
    col = o["hand_card"][:, pv.SCORING_COL]
    assert col[0] == 1.0 and col[1:].sum() == 0.0
    assert o["menu"].any()                               # candidate set non-empty: the all-Stone play is scored


def test_stone_candidate_policy_expected_outputs():
    """Frozen expected outputs of the v2 candidate policy and keep sets (plan section 2; pre-registration)."""
    from rust_view import adapt
    r = H._route("v2")
    S.run_prefix(r, Fixture("p", H.DEALS[3], [("step", SELECT)]))
    d = r.snap()
    hand = area(d, "hand")
    for i in (1, 4):
        hand[i]["center"] = "m_stone"
    cards = [adapt(c) for c in hand]
    combos = pv.structural_combos_v2(cards)
    stones = [1, 4]
    assert (1, 4) in combos                              # the all-Stone candidate
    ns = [i for i in range(len(cards)) if i not in stones]
    base = [tuple(ns[i] for i in c) for c in __import__("hand_combos").structural_combos([cards[i] for i in ns])]
    base_set = {tuple(sorted(c)) for c in base}
    for c in combos:                                     # each candidate: all-Stone, or a v1 combo unfilled or filled
        st_part = tuple(i for i in c if i in stones)
        ns_part = tuple(i for i in c if i not in stones)
        if not ns_part:
            assert c == (1, 4), c
        else:
            assert ns_part in base_set, c
            assert st_part in ((), tuple(stones[:5 - len(ns_part)])), c
    for c in base:
        assert tuple(sorted(c)) in combos
        if len(c) < 5:
            assert tuple(sorted(c + tuple(stones[:5 - len(c)]))) in combos
    expected = base_set | {tuple(sorted(c + tuple(stones[:5 - len(c)]))) for c in base if len(c) < 5} | {(1, 4)}
    assert combos == sorted(expected)                    # nothing else, sorted and deduplicated
    keeps = pv.keep_sets_v2(cards, combos[0])
    for k in keeps:
        assert 1 <= len(cards) - len(k) <= 5
    pri = pv.keep_priority(cards)
    assert pri[-2:] == [1, 4]                            # Stones last, visible order
    allst = [adapt(dict(c, center="m_stone")) for c in hand]
    assert pv.structural_combos_v2(allst) == [(0, 1, 2, 3, 4)]
    ks = pv.keep_sets_v2(allst, (0, 1, 2, 3, 4))
    assert ks and all(len(allst) - len(k) <= 5 for k in ks)


# ------------------------------------------------------------------------------------------------ fail closed
def test_face_down_hand_card_outside_gate_f_raises():
    r = H._route("v2")
    S.run_prefix(r, Fixture("p", H.DEALS[3], [("step", SELECT)]))
    d = r.snap()
    area(d, "hand")[2]["facing"] = "back"
    with pytest.raises(pv.FaceDownOutsideGate):
        r.inject(json.dumps(d))


# ------------------------------------------------------------------------------------------------ H3 nothing-hidden identity
H3_EXEMPT = {"menu_discard", "menu_discard_ratio"}


def _h3_compare(o1: dict, o2: dict) -> list[str]:
    bad = []
    for k in sorted(o1):
        a, b = np.asarray(o1[k]), np.asarray(o2[k])
        if k in H3_EXEMPT:
            continue
        if k in ("hand_card", "pack_card"):
            a, b = a.copy(), b.copy()
            a[:, pv.TIMES_PLAYED_COL] = b[:, pv.TIMES_PLAYED_COL] = 0
        if k == "shop_actions":
            a, b = a.copy(), b.copy()
            a[:, 43 + pv.TIMES_PLAYED_COL] = b[:, 43 + pv.TIMES_PLAYED_COL] = 0
        if a.tobytes() != b.tobytes():
            bad.append(k)
    return bad


@pytest.mark.parametrize("deal", list(range(909600, 909612)))
def test_h3_nothing_hidden_identity_natural_games(deal):
    """Outside gates F and J, with no Stone owned, v2 equals v1 except the declared columns (discard channels, column 11
    of card rows and shop CARD rows). Same random-legal actions on both; a table difference ends the comparison
    (oversized tables are compared by semantic action in the dedicated test)."""
    r1, r2 = S.PyRoute("v1"), S.PyRoute("v2")
    o1, _ = r1.reset(deal)
    o2, _ = r2.reset(deal)
    rng = np.random.default_rng(deal)
    compared = 0
    for _t in range(400):
        g = r1.game
        hand = list(g.hand) if "selecting_hand" in str(g.phase) else []
        clean = not pv.gate_f(g) and not pv.gate_j(g) and not pv.owns_stone(g, hand)
        if r1.table() != r2.table():
            break
        if clean:
            assert _h3_compare(o1, o2) == [], f"deal {deal} t {_t}: {_h3_compare(o1, o2)}"
            compared += 1
        m = r1.mask()
        assert np.array_equal(m, r2.mask())
        if not m.any():
            break
        a = int(rng.choice(np.flatnonzero(m)))
        o1, _, t1, tr1, _ = r1.env.step(a)
        o2, _, t2, tr2, _ = r2.env.step(a)
        if t1 or tr1:
            assert t2 or tr2
            break
    assert compared >= 2


# ------------------------------------------------------------------------------------------------ H6 seed contract
def test_s9_seed_is_deal_independent_and_per_reset():
    r = S.PyRoute("v2")
    r1 = S.PyRoute("v1")
    ref = np.random.default_rng(pv.S9_SEED).bit_generator.state
    v1_states = []
    for deal in (909650, 909651):
        r.env.reset(seed=deal)
        st = r.base._np_rng.bit_generator.state  # noqa: SLF001  (8-card tables draw nothing at reset)
        assert st == ref
        assert st != np.random.default_rng(deal).bit_generator.state     # not the deal's seed
        r1.env.reset(seed=deal)                        # control: v1 follows the deal
        v1_states.append(r1.base._np_rng.bit_generator.state)  # noqa: SLF001
        assert v1_states[-1] == np.random.default_rng(deal).bit_generator.state
    assert v1_states[0] != v1_states[1]
    r.env.reset()                                      # unseeded: the same constant
    assert r.base._np_rng.bit_generator.state == ref  # noqa: SLF001


def test_s9_oversized_table_independent_of_deal():
    """The same oversized-hand state (11 cards, beyond the 8-card enumeration) installed right after resets on two deals,
    each with the generator its reset left: v2 gives the same table, mask and menus; v1 (the deal's generator) does not."""
    def run(version):
        r = S.PyRoute(version)
        S.run_prefix(r, Fixture("p", 909660, [("step", SELECT)]))
        d = r.snap()
        deck, hand = area(d, "deck"), area(d, "hand")
        hand.extend(deck[:3])
        del deck[:3]
        text = json.dumps(d)
        out = []
        for deal in (909660, 909661):
            r.env.reset(seed=deal)
            r.step_type(SELECT)                          # 8 cards: the enumeration draws nothing
            o = r.inject(text, table_seed=None)
            out.append((json.dumps(r.table()), r.mask().tobytes(), o["menu"].tobytes()))
        return out
    v2 = run("v2")
    assert v2[0] == v2[1]
    v1 = run("v1")
    assert v1[0][0] != v1[1][0]                          # red evidence: the v1 table follows the deal


# ------------------------------------------------------------------------------------------------ H7 hygiene
@pytest.mark.parametrize("name", ["L1_pile_order", "L5_stone_hand_single", "L2_acorn_order", "L3_wheel_exchange"])
def test_pure_reread_is_idempotent_and_changes_nothing(name):
    r = H._route("v2")
    fx = H.fixtures()[name]
    S.run_prefix(r, fx)
    obs = r.inject(json.dumps(fx.edit_a(copy.deepcopy(r.snap()))))
    sh = r.game._g.state_hash()  # noqa: SLF001
    rng = copy.deepcopy(r.base._np_rng.bit_generator.state)  # noqa: SLF001
    memo, table, scored = r.hs.memo.value, r.table(), dict(r.hs._scored)  # noqa: SLF001
    base_obs = r.rw._last_obs  # noqa: SLF001
    again = r.sw._augment(r.hs._augment(base_obs))  # noqa: SLF001
    for k in obs:
        assert np.asarray(obs[k]).tobytes() == np.asarray(again[k]).tobytes(), k
    assert r.game._g.state_hash() == sh  # noqa: SLF001
    assert r.base._np_rng.bit_generator.state == rng  # noqa: SLF001
    assert r.hs.memo.value == memo and r.table() == table and dict(r.hs._scored) == scored  # noqa: SLF001
    for k, v in obs.items():
        a = np.asarray(v)
        assert a.dtype == np.float32 and np.isfinite(a).all(), k
