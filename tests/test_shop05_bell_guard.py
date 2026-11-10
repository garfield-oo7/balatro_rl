"""shop05 crash guard, Python route (shop05 plan section 3; RunWrapper.action_masks).

Under a forced-selection boss (The Cerulean Bell) the engine prepends the forced card to a consumable's targets,
skips repeats and accepts `min <= count <= max` (jd action.rs:255-278, consumables.rs:276-287). The guard masks a
card-targeted UseConsumable entry when the forced card is not among its targets and len(targets) + 1 > max (Aura:
max 1). Untargeted entries are never touched; masks without a forced card are unchanged.

The states are the shop04 crash snapshot (Ante 8, bl_final_bell, forced card at hand index 2, six editionless hand
cards; consumables The Tower and Justice), with consumable 0's center swapped for the probes, as
notes/decisions/rust_port/shop04/crash/bell_rule_probe.py does. The central check: for every card-targeted
UseConsumable entry in the table, the mask bit equals the engine's acceptance of that action on a copy of the game.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rs_support as S  # noqa: E402
from balatro_wrappers import CARD_SELECT_TYPES, IDLE_ACTION_TYPES, RunWrapper, make_base_env  # noqa: E402
from jackdaw._core import Game as CoreGame  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
CRASH = ROOT / "notes/decisions/rust_port/shop04/crash/crash_20261110T132657.814700Z_69321_0.json"
USE = 11
EXTRA = {"c_talisman": "Gold", "c_deja_vu": "Red", "c_trance": "Blue", "c_medium": "Purple", "c_cryptid": 2}
FORCED = 2


def snapshot(center: str | None = None, forced: bool = True) -> dict:
    snap = json.loads(CRASH.read_text())["detail"][0]["snapshot"]
    if center is not None:
        snap["areas"]["consumables"][0]["center"] = center
        if center in EXTRA:   # the swapped card keeps The Tower's ability block; these read ability.extra
            snap["areas"]["consumables"][0]["ability"]["extra"] = EXTRA[center]
    if not forced:
        for c in snap["areas"]["hand"]:
            c["ability"]["forced_selection"] = None
    return snap


def env_at(snap: dict) -> RunWrapper:
    env = RunWrapper(make_base_env())
    env.reset(seed=710002)
    env.unwrapped._np_rng = np.random.default_rng(4)  # noqa: SLF001
    S.install_game(env, S.game_from_snap(snap))
    return env


def accepted(snap: dict, fa) -> bool:
    g = CoreGame.from_snapshot(json.dumps(snap))
    targets = None if fa.card_target is None else [int(i) for i in fa.card_target]
    try:
        g.step(json.dumps(["UseConsumable", int(fa.entity_target), targets]))
        return True
    except Exception:  # noqa: BLE001  (IllegalActionError)
        return False


def use_entries(env) -> list[tuple[int, object]]:
    return [(i, fa) for i, fa in enumerate(env.action_table) if int(fa.action_type) == USE]


def old_mask(env) -> np.ndarray:
    """RunWrapper.action_masks before the guard (idle filter, idle fallback, Bell filter for play and discard)."""
    mask = np.array(env.env.action_masks(), dtype=bool)
    table = env.action_table
    for i, fa in enumerate(table):
        if fa.action_type in IDLE_ACTION_TYPES:
            mask[i] = False
    if not mask.any():
        mask = np.array(env.env.action_masks(), dtype=bool)
    forced = env.forced_card_index()
    if forced is not None:
        for i, fa in enumerate(table):
            if fa.action_type in CARD_SELECT_TYPES and forced not in tuple(fa.card_target or ()):
                mask[i] = False
    return mask


TARGETED = ["c_magician", "c_empress", "c_heirophant", "c_lovers", "c_chariot", "c_justice", "c_strength",
            "c_hanged_man", "c_death", "c_devil", "c_tower", "c_star", "c_moon", "c_sun", "c_world",
            "c_talisman", "c_deja_vu", "c_trance", "c_medium", "c_cryptid", "c_aura"]


@pytest.mark.parametrize("center", [None, "c_mars", *TARGETED])
def test_mask_bit_equals_engine_acceptance_for_every_use_entry(center):
    snap = snapshot(center)
    env = env_at(snap)
    assert env.forced_card_index() == FORCED
    mask = env.action_masks()
    entries = use_entries(env)
    assert entries
    for i, fa in entries:
        assert bool(mask[i]) == accepted(snap, fa), (center, fa, bool(mask[i]))


def test_the_crash_state_has_no_refused_entry_left():
    snap = snapshot()
    env = env_at(snap)
    mask = env.action_masks()
    legal = [fa for i, fa in use_entries(env) if mask[i]]
    assert legal and all(tuple(fa.card_target) == (FORCED,) for fa in legal)     # Tower [2], Justice [2]
    refused = [fa for i, fa in use_entries(env) if not mask[i]]
    assert refused and all(not accepted(snap, fa) for fa in refused)


def _bit(env, entity: int, targets: tuple[int, ...] | None) -> bool:
    mask = env.action_masks()
    hits = [i for i, fa in use_entries(env) if fa.entity_target == entity
            and (None if fa.card_target is None else tuple(fa.card_target)) == targets]
    assert len(hits) == 1, (entity, targets, hits)
    return bool(mask[hits[0]])


def test_named_cases():
    tower = env_at(snapshot())
    assert _bit(tower, 0, (1,)) is False                    # one-target consumable without the forced card: refused
    assert _bit(tower, 0, (FORCED,)) is True
    strength = env_at(snapshot("c_strength"))
    assert _bit(strength, 0, (1,)) is True                  # max 2, one non-forced target: below max, accepted
    assert _bit(strength, 0, (1, 3)) is False               # max 2, two non-forced targets: at max, refused
    assert _bit(strength, 0, (1, FORCED)) is True           # contains the forced card
    death = env_at(snapshot("c_death"))
    assert _bit(death, 0, (1, 3)) is False
    assert _bit(death, 0, (1, FORCED)) is True
    aura = env_at(snapshot("c_aura"))
    assert _bit(aura, 0, (1,)) is False                     # Aura: max 1 by special case
    assert _bit(aura, 0, (FORCED,)) is True
    mars = env_at(snapshot("c_mars"))
    assert _bit(mars, 0, None) is True                      # untargeted: never touched


@pytest.mark.parametrize("center", [None, "c_strength", "c_aura", "c_mars"])
def test_without_a_forced_card_masks_and_table_are_unchanged(center):
    snap = snapshot(center, forced=False)
    env = env_at(snap)
    assert env.forced_card_index() is None
    np.testing.assert_array_equal(env.action_masks(), old_mask(env))
    ref = env_at(snapshot(center, forced=False))
    assert [S.fa(a) for a in env.action_table] == [S.fa(a) for a in ref.action_table]


def test_guard_changes_only_use_consumable_bits():
    env = env_at(snapshot("c_strength"))
    new, old = env.action_masks(), old_mask(env)
    diff = np.flatnonzero(new != old)
    assert len(diff) and all(int(env.action_table[i].action_type) == USE for i in diff)
    assert not (new & ~old).any()                           # the guard only removes
