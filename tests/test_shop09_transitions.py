"""shop09 H1 gate transitions on the evaluation route (plan section 4): expected gate values, pile counts and the public
channels that reopen, across the lifecycle of a gated blind (won, cash-out, a pack opened and closed in the shop, a
loss), disables (Luchador sold, Chicot held), The House after its first play and discard, The Mark with Pareidolia,
consumable mutation, removal and copy during a gated blind, and Amber Acorn active, disabled and defeated. obs v2,
seeded non-panel deals (S9H). No transition may raise the fail-closed error."""
from __future__ import annotations

import json

import numpy as np
import pytest

pytest.importorskip("jackdaw._core")

import shop09_support as S  # noqa: E402
from shop09_support import CASH, DISCARD, OPEN, PLAY, SELECT, SELLJ, SKIPPACK, Fixture  # noqa: E402

import public_view as pv  # noqa: E402

USE = 11


def _route(deal, prefix):
    r = S.PyRoute("v2")
    obs = S.run_prefix(r, Fixture("t", deal, prefix))
    return r, obs


def _gates(r):
    return pv.gate_f(r.game), pv.gate_j(r.game)


def _f_channels_off(obs):
    g = obs["global"]
    return not obs["hand_summary"][28:45].any() and not g[pv.HIST].any() and not g[pv.PROXIMITY].any() \
        and not g[pv.OUTS].any() and not obs["menu_discard"].any()


def _refresh(r):
    return r.inject(json.dumps(r.snap()))


@pytest.mark.parametrize("boss", ["bl_wheel", "bl_house", "bl_mark", "bl_fish"])
def test_won_gated_blind_then_cashout_and_shop_pack(boss):
    r, obs = _route(909480, [("boss", boss), ("step", SELECT)])
    assert _gates(r) == (True, False) and _f_channels_off(obs)
    assert obs["hand_summary"][45] > 0
    r.game._g.debug_set("chips", float(r.game.blind.chips) + 1)  # noqa: SLF001
    obs = r.step_type(PLAY)[0]
    assert "round_eval" in str(r.game.phase) and _gates(r) == (False, False)
    assert obs["hand_summary"][45] == np.float32(52 / 52)            # every card back in the pile
    assert obs["hand_summary"][28:45].sum() > 0                      # tallies reopen
    obs = r.step_type(CASH)[0]
    assert "shop" in str(r.game.phase) and _gates(r) == (False, False)
    r.game._g.debug_set("money", 50.0)  # noqa: SLF001
    _refresh(r)
    obs = r.step_type(OPEN)[0]
    assert "pack" in str(r.game.phase) and _gates(r) == (False, False)
    obs = r.step_type(SKIPPACK)[0]
    assert "shop" in str(r.game.phase) and _gates(r) == (False, False)


@pytest.mark.parametrize("boss", ["bl_wheel", "bl_house", "bl_mark", "bl_fish"])
def test_loss_under_gated_boss_keeps_gate_f_at_the_terminal(boss):
    r, _ = _route(909481, [("boss", boss), ("step", SELECT)])
    r.game._g.debug_set("hands", 1.0)  # noqa: SLF001
    _refresh(r)
    obs, _rew, term, _trunc, _info = r.step_type(PLAY)
    assert term and "game_over" in str(r.game.phase)
    assert _gates(r) == (True, False) and _f_channels_off(obs)


@pytest.mark.parametrize("boss", ["bl_wheel", "bl_house", "bl_mark", "bl_fish"])
def test_luchador_disable_keeps_gate_f_and_flips_hand_up(boss):
    r, obs = _route(909482, [("boss", boss), ("add", "j_luchador"), ("step", SELECT)])
    if boss == "bl_fish":
        obs = r.step_type(PLAY)[0]
    obs = r.step_type(SELLJ, lambda e: e[1] == 0)[0]
    assert r.game.blind.disabled and _gates(r) == (True, False)
    assert not any(c.face_down for c in r.game.hand) and _f_channels_off(obs)
    assert obs["menu"].any()                                         # scores stay on under F


@pytest.mark.parametrize("boss", ["bl_wheel", "bl_house", "bl_mark", "bl_fish"])
def test_chicot_disable_at_selection(boss):
    r, obs = _route(909483, [("boss", boss), ("add", "j_chicot"), ("step", SELECT)])
    assert r.game.blind.disabled and _gates(r) == (True, False) and _f_channels_off(obs)


def test_house_after_first_play_and_discard():
    r, obs = _route(909484, [("boss", "bl_house"), ("step", SELECT)])
    assert sum(c.face_down for c in r.game.hand) == len(list(r.game.hand))
    obs = r.step_type(DISCARD, lambda e: len(e[2]) == 2)[0]
    assert _gates(r) == (True, False) and _f_channels_off(obs)
    obs = r.step_type(PLAY, lambda e: len(e[2]) == 1)[0]
    assert _gates(r) == (True, False) and _f_channels_off(obs)
    assert obs["hand_summary"][45] > 0 and obs["hand_summary"][60] > 0


def test_mark_with_pareidolia_all_face_down():
    r, obs = _route(909485, [("boss", "bl_mark"), ("add", "j_pareidolia"), ("step", SELECT)])
    assert _gates(r) == (True, False) and _f_channels_off(obs)
    assert sum(c.face_down for c in r.game.hand) >= 1


@pytest.mark.parametrize("card,n", [("c_strength", 1), ("c_hanged_man", 1), ("c_death", 2)])
def test_consumable_mutation_removal_copy_during_gated_blind(card, n):
    """Strength (mutation), The Hanged Man (removal), Death (copy) used on face-up cards under The Wheel."""
    for deal in range(909486, 909520):
        r, obs = _route(deal, [("boss", "bl_wheel"), ("step", SELECT)])
        up = [i for i, c in enumerate(r.game.hand) if not c.face_down]
        if len(up) < len(list(r.game.hand)) and len(up) >= 2:
            break
    else:
        pytest.skip("no Wheel deal with face-down and face-up cards")
    r.game._g.debug_add(card, None, None, None)  # noqa: SLF001
    _refresh(r)
    tgt = tuple(up[:n])
    obs = r.step_type(USE, lambda e: e[2] is not None and tuple(e[2]) == tgt)[0]
    assert _gates(r) == (True, False) and _f_channels_off(obs)


def test_amber_acorn_active_disabled_defeated():
    r, obs = _route(909490, [("boss", "bl_final_acorn"), ("add", "j_joker"), ("add", "j_luchador"), ("step", SELECT)])
    assert _gates(r) == (False, True) and not obs["menu"].any()
    j = list(r.game.jokers)
    li = next(i for i, x in enumerate(j) if x.key == "j_luchador")
    obs = r.step_type(SELLJ, lambda e: e[1] == li)[0]
    assert r.game.blind.disabled and _gates(r) == (False, False) and obs["menu"].any()
    r2, obs = _route(909491, [("boss", "bl_final_acorn"), ("add", "j_joker"), ("step", SELECT)])
    assert _gates(r2) == (False, True)
    r2.game._g.debug_set("chips", float(r2.game.blind.chips) + 1)  # noqa: SLF001
    obs = r2.step_type(PLAY)[0]
    assert "round_eval" in str(r2.game.phase) and _gates(r2) == (False, False)


def test_ao_fire_refuses_a_face_down_joker():
    """Blast decision 6: AO reads only public joker order, so `fire` raises if any joker is face down."""
    import joker_order_rule as jor
    from balatro_wrappers import run_wrapper_of
    r, _ = _route(909492, [("boss", "bl_final_acorn"), ("add", "j_joker"), ("add", "j_joker"), ("step", SELECT)])
    assert any(j.face_down for j in r.game.jokers)
    with pytest.raises(AssertionError, match="face down"):
        jor.fire(r.env, run_wrapper_of(r.env), 909492, 0, 0)
