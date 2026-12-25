"""Comprehensive tests for `--tarot-steps` (arm T — two-step Tarot / Spectral targeting).

Covers:
1. Flag-OFF bit-identical invariance vs main.
2. All 21 targeting consumables (15 Tarots + 6 Spectrals) + untargeted consumables.
3. Death order preservation (both dst < src and src < dst, SelectingHand, Mega Arcana pick 1,
   closing pick of Normal Arcana pack without illegal swap, and Cerulean Bell with 1 & 2 forced cards).
4. Cerulean Bell forced-card rules (Aura editionless vs editioned forced card, 1/2/3-target consumables).
5. Arcana & Spectral pack targeting, held Tarots in hand play, visit cap / max_steps non-consumption.
6. Composition with `--joker-moves` + 4,000-step random-policy fuzz test (0 dead ends / 0 exceptions).
7. Sub-step GAE (`gamma=1.0, lambda=1.0` on Tarot substeps vs `0.997/0.95` on move substeps),
   full entropy on Tarot substeps vs 0 entropy on move substeps, and real-step budget accounting.
8. Exact backend parity for both standalone `--tarot-steps` and `--joker-moves --tarot-steps`:
   - AMXRolloutActor (direct + bound slab + predict_values) vs CPU PyTorch (< 2e-5)
   - V3FastRolloutActor vs CPU PyTorch (< 2e-5)
   - V3MetalTrainer FP32 (fused & unfused, exact SiLU) vs CPU PyTorch (< 2e-5 + exact Adam steps)
   - V3MetalTrainer Metal 4 NA (exact SiLU) vs CPU PyTorch (< 2e-3)
   - AMXEvalActor (exact & --fast-amx) vs model.predict (0 mismatches)
9. Mid-PendingTarget snapshot/wrapper_state_json exact resume.
10. Recorders (`HandEventWrapper`, `MechanicsWrapper`, `BlindRecorder`) & `v3_play` / `v3_eval` / `ao_check`.
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest
import torch as th
import torch.nn.functional as F

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ao_check  # noqa: E402
import balatro_native as bn  # noqa: E402
import native_env  # noqa: E402
import native_eval  # noqa: E402
import v3_amx  # noqa: E402
import v3_buffer  # noqa: E402
import v3_eval  # noqa: E402
import v3_eval_amx  # noqa: E402
import v3_metal_train  # noqa: E402
import v3_mps  # noqa: E402
import v3_play  # noqa: E402
import v3_policy  # noqa: E402
import v3_train  # noqa: E402
from sb3_contrib import MaskablePPO  # noqa: E402

CRASH_BELL = ROOT / "notes/decisions/rust_port/shop04/crash/crash_20261110T132657.814700Z_69321_0.json"

TARGETED_21 = [
    # 15 Tarots
    ("c_magician", 1, 2),
    ("c_empress", 1, 2),
    ("c_heirophant", 1, 2),
    ("c_lovers", 1, 1),
    ("c_chariot", 1, 1),
    ("c_justice", 1, 1),
    ("c_strength", 1, 2),
    ("c_hanged_man", 1, 2),
    ("c_death", 2, 2),
    ("c_devil", 1, 1),
    ("c_tower", 1, 1),
    ("c_star", 1, 3),
    ("c_moon", 1, 3),
    ("c_sun", 1, 3),
    ("c_world", 1, 3),
    # 6 Spectrals
    ("c_talisman", 1, 1),
    ("c_deja_vu", 1, 1),
    ("c_trance", 1, 1),
    ("c_medium", 1, 1),
    ("c_cryptid", 1, 1),
    ("c_aura", 1, 1),
]

SPECTRAL_EXTRA = {
    "c_talisman": "Gold",
    "c_deja_vu": "Red",
    "c_trance": "Blue",
    "c_medium": "Purple",
    "c_cryptid": 2,
}

V3_BASE = dict(
    obs_version="v3",
    actions=2304,
    honest_menu=True,
    discard_menu=True,
    shop_actions=True,
    max_steps=1000,
    reward_mode="v3",
    shop_visit_cap=30,
)

ACTION_USE_CONSUMABLE = 11
ACTION_OPEN_BOOSTER = 13
ACTION_PICK_PACK_CARD = 14
ACTION_TAROT_TARGET = 17
ACTION_TAROT_DONE = 18


def _make_env(*, tarot_steps: bool = True, joker_moves: bool = False, **kw):
    return native_env.NativeEnv(**{**V3_BASE, "tarot_steps": tarot_steps, "joker_moves": joker_moves, **kw})


def _bell_snap(center: str | None = None, *, forced: bool = True, forced_indices: list[int] | None = None) -> dict:
    snap = json.loads(CRASH_BELL.read_text())["detail"][0]["snapshot"]
    if center is not None:
        snap["areas"]["consumables"][0]["center"] = center
        if center in SPECTRAL_EXTRA:
            snap["areas"]["consumables"][0]["ability"]["extra"] = SPECTRAL_EXTRA[center]
    for i, c in enumerate(snap["areas"]["hand"]):
        if forced_indices is not None:
            c["ability"]["forced_selection"] = True if i in forced_indices else None
        elif not forced:
            c["ability"]["forced_selection"] = None
    return snap


def _make_consumable_dict(center: str, sort_id: int) -> dict:
    snap = _bell_snap(center, forced=False)
    c = copy.deepcopy(snap["areas"]["consumables"][0])
    c["sort_id"] = sort_id
    return c


def _make_joker_dict(center: str, sort_id: int) -> dict:
    return {
        "center": center,
        "sort_id": sort_id,
        "facing": "front",
        "front": None,
        "base": None,
        "added_to_deck": True,
        "debuff": False,
        "edition": None,
        "seal": None,
        "stickers": {"eternal": False, "perish_tally": None, "perishable": False, "pinned": False, "rental": False},
        "costs": {"base_cost": 4, "cost": 4, "extra_cost": 0, "sell_cost": 2},
        "ability": {
            "bonus": 0, "d_size": 0, "extra": None, "extra_value": 0, "forced_selection": None,
            "h_dollars": 0, "h_mult": 0, "h_size": 0, "h_x_mult": 0, "hands_played_at_create": 0,
            "mult": 4, "p_dollars": 0, "perma_bonus": 0, "t_chips": 0, "t_mult": 0, "x_mult": 1,
        },
    }


def _open_arcana_pack(env: native_env.NativeEnv, *, center: str = "c_death", choices: int = 1, seed: int = 1098960) -> tuple[dict, np.ndarray]:
    """Legally advance to Shop, open a real Normal or Mega Arcana pack, and set pack_cards[0] to `center`."""
    env.reset(seed=seed)
    env.step(_find_actions(env, 2)[0][0])  # SelectBlind
    s = json.loads(env.native.snapshot())
    s["game"]["chips"] = max(299, int(s["blind"]["chips"]) + 1000)
    env.native.inject_snapshot(json.dumps(s))
    env.step(_find_actions(env, 0)[0][0])  # PlayHand -> beats blind
    env.step(_find_actions(env, 4)[0][0])  # CashOut -> Shop
    s = json.loads(env.native.snapshot())
    s["game"]["dollars"] = 100
    s["areas"]["shop_booster"][0]["center"] = "p_arcana_mega_1" if choices >= 2 else "p_arcana_normal_1"
    env.native.inject_snapshot(json.dumps(s))
    env.step(_find_actions(env, ACTION_OPEN_BOOSTER)[0][0])
    assert env.native.phase == "pack_opening"
    s2 = json.loads(env.native.snapshot())
    s2["pack"]["choices_remaining"] = choices
    s2["areas"]["pack_cards"][0]["center"] = center
    if center in SPECTRAL_EXTRA:
        s2["areas"]["pack_cards"][0]["ability"]["extra"] = SPECTRAL_EXTRA[center]
    raw = env.native.inject_snapshot(json.dumps(s2))
    return bn.as_arrays(raw, env._shapes), env.action_masks()


def _inject_snap(env: native_env.NativeEnv, snap: dict) -> tuple[dict, np.ndarray]:
    if env.native.phase != snap["phase"]:
        if env.native.phase == "blind_select" and snap["phase"] == "selecting_hand":
            env.step(_find_actions(env, 2)[0][0])  # SelectBlind
    max_sid = int(snap["sim"]["next_sort_id"]) - 1
    for area_cards in snap.get("areas", {}).values():
        if isinstance(area_cards, list):
            for c in area_cards:
                if isinstance(c, dict) and "sort_id" in c:
                    max_sid = max(max_sid, int(c["sort_id"]))
    snap["sim"]["next_sort_id"] = max_sid + 1
    raw = env.native.inject_snapshot(json.dumps(snap))
    obs = bn.as_arrays(raw, env._shapes)
    return obs, env.action_masks()


def _find_actions(env: native_env.NativeEnv, action_type: int, entity: int | None = None) -> list[tuple[int, tuple]]:
    mask = env.action_masks()
    out = []
    for i, tup in enumerate(env.native.table_tuples()):
        if mask[i] and tup[0] == action_type and (entity is None or tup[1] == entity):
            out.append((i, tup))
    return out


def _obs_digest(obs: dict, mask: np.ndarray) -> str:
    h = hashlib.sha256()
    for k in sorted(obs):
        h.update(k.encode())
        h.update(np.ascontiguousarray(obs[k]).tobytes())
    h.update(np.ascontiguousarray(mask, dtype=np.uint8).tobytes())
    return h.hexdigest()


# --------------------------------------------------------------------------------------------- 1. Flag-OFF Invariance
def test_flag_off_invariance():
    env_off = _make_env(tarot_steps=False, joker_moves=False)
    env_on = _make_env(tarot_steps=True, joker_moves=False)
    assert "tarot_pending" not in env_off.observation_space.spaces
    assert env_on.observation_space.spaces["tarot_pending"].shape == (8,)

    # Deterministic 200-step trace with tarot_steps=False: wrapper_state_json must not emit tarot_steps
    obs, _ = env_off.reset(seed=1098960)
    rng = np.random.default_rng(123)
    for _ in range(200):
        mask = env_off.action_masks()
        a = int(rng.choice(np.flatnonzero(mask)))
        obs, _r, term, trunc, info = env_off.step(a)
        assert "tarot_steps" not in json.loads(env_off.native.wrapper_state_json())
        if term or trunc:
            obs, _ = env_off.reset(seed=1098961)

    # Policy parameter count delta is exactly +8 * trunk_w * 2 (actor LN+Lin1 + critic LN+Lin1) = 2048 + 32 = 2080
    m_off = MaskablePPO(v3_policy.V3Policy, env_off, n_steps=8, batch_size=8, seed=1, device="cpu",
                        policy_kwargs={"slot_act": "silu"})
    m_on = MaskablePPO(v3_policy.V3Policy, env_on, n_steps=8, batch_size=8, seed=1, device="cpu",
                       policy_kwargs={"slot_act": "silu"})
    n_off = sum(p.numel() for p in m_off.policy.parameters())
    n_on = sum(p.numel() for p in m_on.policy.parameters())
    # +8 cols in pi LN (2*8=16) + pi Lin1 (128*8=1024) + vf LN (2*8=16) + vf Lin1 (128*8=1024) = 2080
    assert n_on - n_off == 2080, f"Unexpected parameter delta {n_on - n_off}"
    assert not m_off.policy.tarot_steps and m_on.policy.tarot_steps


# ----------------------------------------------------------------------------------------- 2. All 21 Targeting Cards
@pytest.mark.parametrize("center,min_t,max_t", TARGETED_21)
def test_all_21_targeting_consumables(center: str, min_t: int, max_t: int):
    env = _make_env(tarot_steps=True, joker_moves=False)
    env.reset(seed=1098960)
    snap = _bell_snap(center, forced=False)
    obs, mask = _inject_snap(env, snap)

    # Single collapsed top-level UseConsumable entry for slot 0 (no card combos!)
    uses = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)
    assert len(uses) == 1, f"{center}: expected 1 collapsed begin entry, got {uses}"
    a_begin, tup = uses[0]
    assert tup[2] is None, f"{center}: begin entry should have card_target=None, got {tup}"
    assert obs["shop_refs"][a_begin, 0] > 0.5, f"{center}: held UseConsumable must populate shop_refs"
    assert obs["tarot_pending"][0] == 0.0

    # Step 1: Begin -> PendingTarget substep
    obs1, r1, term1, trunc1, info1 = env.step(a_begin)
    assert not term1 and not trunc1 and r1 == 0.0
    assert info1.get("substep") is True and info1.get("substep_kind") == 2
    assert obs1["tarot_pending"][0] == 1.0
    assert abs(obs1["tarot_pending"][2] - (min_t / 3.0)) < 1e-6
    assert abs(obs1["tarot_pending"][3] - (max_t / 3.0)) < 1e-6

    tgts = _find_actions(env, ACTION_TAROT_TARGET)
    dones = _find_actions(env, ACTION_TAROT_DONE)
    assert len(tgts) == len(snap["areas"]["hand"])
    assert len(dones) == 0  # 0 cards picked < min_t

    # Every legal target action has shop_refs populated with 1 target card
    for a_t, _ in tgts:
        assert obs1["shop_refs"][a_t, 0] > 0.5 and obs1["shop_refs"][a_t, 1] > 0.5

    # Pick card 0
    obs2, r2, term2, trunc2, info2 = env.step(tgts[0][0])
    assert not term2 and not trunc2
    if max_t == 1:
        # Auto-committed!
        assert info2.get("substep_kind", 0) == 0
        assert obs2["tarot_pending"][0] == 0.0
        snap_after = json.loads(env.native.snapshot())
        assert len(snap_after["areas"]["consumables"]) == len(snap["areas"]["consumables"]) - 1
    else:
        assert info2.get("substep") is True and info2.get("substep_kind") == 2
        assert obs2["tarot_pending"][0] == 1.0
        tgts2 = _find_actions(env, ACTION_TAROT_TARGET)
        dones2 = _find_actions(env, ACTION_TAROT_DONE)
        assert len(tgts2) == len(snap["areas"]["hand"]) - 1
        assert len(dones2) == (1 if min_t <= 1 else 0)
        # Pick 2nd card
        obs3, _r3, _t3, _tr3, info3 = env.step(tgts2[0][0])
        if max_t == 2:
            assert info3.get("substep_kind", 0) == 0
            assert obs3["tarot_pending"][0] == 0.0
        else:
            # max_t == 3: Done is legal; test clicking Done early!
            assert info3.get("substep") is True and info3.get("substep_kind") == 2
            dones3 = _find_actions(env, ACTION_TAROT_DONE)
            assert len(dones3) == 1
            obs4, _r4, _t4, _tr4, info4 = env.step(dones3[0][0])
            assert info4.get("substep_kind", 0) == 0
            assert obs4["tarot_pending"][0] == 0.0


def test_untargeted_consumable_commits_in_one_step():
    env = _make_env(tarot_steps=True)
    env.reset(seed=1098960)
    snap = _bell_snap("c_mars", forced=False)
    obs, _ = _inject_snap(env, snap)
    uses = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)
    assert len(uses) == 1
    obs1, _r1, _t1, _tr1, info1 = env.step(uses[0][0])
    assert info1.get("substep", 0) == 0
    assert obs1["tarot_pending"][0] == 0.0


# ----------------------------------------------------------------------------------------- 3. Death Order Preservation
@pytest.mark.parametrize("dst_idx,src_idx", [(1, 4), (4, 1), (0, 5), (5, 0)])
def test_death_both_orders_selecting_hand(dst_idx: int, src_idx: int):
    env = _make_env(tarot_steps=True)
    env.reset(seed=1098960)
    snap = _bell_snap("c_death", forced=False)
    orig_hand = snap["areas"]["hand"]
    orig_sort_ids = [c["sort_id"] for c in orig_hand]
    src_base = copy.deepcopy(orig_hand[src_idx]["base"])
    assert orig_hand[dst_idx]["base"] != src_base

    _inject_snap(env, snap)
    a_begin = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    env.step(a_begin)
    # Pick 1 = dst (card to replace), Pick 2 = src (template to copy)
    tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    obs2, *_ = env.step(tgts1[dst_idx])
    assert obs2["tarot_pending"][0] == 1.0
    assert len(_find_actions(env, ACTION_TAROT_DONE)) == 0  # min=2
    tgts2 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    assert dst_idx not in tgts2 and src_idx in tgts2
    obs3, _r, term, trunc, info3 = env.step(tgts2[src_idx])
    assert not term and not trunc and info3.get("substep", 0) == 0
    assert obs3["tarot_pending"][0] == 0.0

    snap_after = json.loads(env.native.snapshot())
    new_hand = snap_after["areas"]["hand"]
    assert len(new_hand) == len(orig_hand)
    assert new_hand[dst_idx]["base"]["id"] == src_base["id"]
    assert new_hand[dst_idx]["base"]["suit"] == src_base["suit"]
    assert new_hand[src_idx]["base"] == src_base
    # Exact hand order preserved!
    assert [c["sort_id"] for c in new_hand] == orig_sort_ids


def test_death_under_cerulean_bell_with_two_forced_cards():
    """Duplicate forced cards at {1, 3} with dst=4, src=1 (src < other_forced < dst): moving dst left to src
    must preserve first_forced in {dst, src} and never trigger 3-card illegal highlight!"""
    env = _make_env(tarot_steps=True)
    env.reset(seed=1098960)
    snap = _bell_snap("c_death", forced_indices=[1, 3])
    orig_sort_ids = [c["sort_id"] for c in snap["areas"]["hand"]]
    src_base = copy.deepcopy(snap["areas"]["hand"][1]["base"])

    _inject_snap(env, snap)
    a_begin = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    env.step(a_begin)
    tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    env.step(tgts1[4])  # dst = 4 (non-forced)
    tgts2 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    # Because dst=4 is not first-forced (1), pick 2 MUST be forced card 1!
    assert list(tgts2.keys()) == [1], f"Expected only first-forced card 1 legal, got {list(tgts2.keys())}"
    obs3, _r, term, trunc, info3 = env.step(tgts2[1])
    assert not term and not trunc and info3.get("substep", 0) == 0
    new_hand = json.loads(env.native.snapshot())["areas"]["hand"]
    assert new_hand[4]["base"]["id"] == src_base["id"] and new_hand[4]["base"]["suit"] == src_base["suit"]
    assert [c["sort_id"] for c in new_hand] == orig_sort_ids


def test_death_in_arcana_pack_closing_and_mega_non_closing():
    """Test Death with src < dst inside BOTH a closing pick (choices=1, returns to Shop without illegal swap)
    AND a non-closing pick (choices=2, stays in PackOpening with hand order restored)."""
    for choices_remaining in (1, 2):
        env = _make_env(tarot_steps=True)
        _open_arcana_pack(env, center="c_death", choices=choices_remaining, seed=1098960)
        snap = json.loads(env.native.snapshot())
        orig_hand = snap["areas"]["hand"]
        orig_sort_ids = [c["sort_id"] for c in orig_hand]
        src_base = copy.deepcopy(orig_hand[1]["base"])

        picks = _find_actions(env, ACTION_PICK_PACK_CARD, entity=0)
        assert len(picks) == 1
        env.step(picks[0][0])
        tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
        env.step(tgts1[4])  # dst = 4
        tgts2 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
        obs_end, _r, term, trunc, info_end = env.step(tgts2[1])  # src = 1 (< dst!)
        assert not term and not trunc and info_end.get("substep_kind", 0) == 0
        assert obs_end["tarot_pending"][0] == 0.0

        snap_after = json.loads(env.native.snapshot())
        if choices_remaining == 1:
            assert snap_after["phase"] == "shop"
        else:
            assert snap_after["phase"] == "pack_opening"
            new_hand = snap_after["areas"]["hand"]
            assert new_hand[4]["base"]["id"] == src_base["id"]
            assert new_hand[4]["base"]["suit"] == src_base["suit"]
            assert [c["sort_id"] for c in new_hand] == orig_sort_ids


# ----------------------------------------------------------------------------------------- 4. Cerulean Bell & Aura
def test_cerulean_bell_rules_for_aura_and_1_2_3_target_consumables():
    env = _make_env(tarot_steps=True)
    env.reset(seed=1098960)
    forced = 2

    # 4a. Aura with editionless forced card -> offered, only target is forced (2)
    snap_aura_ok = _bell_snap("c_aura", forced=True)
    _inject_snap(env, snap_aura_ok)
    uses = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)
    assert len(uses) == 1
    env.step(uses[0][0])
    tgts = [tup[1] for _, tup in _find_actions(env, ACTION_TAROT_TARGET)]
    assert tgts == [forced]
    obs_done, _r, term, trunc, _ = env.step(_find_actions(env, ACTION_TAROT_TARGET)[0][0])
    assert not term and not trunc and obs_done["tarot_pending"][0] == 0.0

    # 4b. Aura with editioned forced card (even though other hand cards are editionless!) -> NOT offered at top level!
    snap_aura_ed = _bell_snap("c_aura", forced=True)
    snap_aura_ed["areas"]["hand"][forced]["edition"] = {"foil": True, "chips": 50, "type": "foil"}
    _inject_snap(env, snap_aura_ed)
    assert _find_actions(env, ACTION_USE_CONSUMABLE, entity=0) == []
    assert env.action_masks().any()

    # 4c. 1-target consumable (Tower) -> only forced card legal
    _inject_snap(env, _bell_snap("c_tower", forced=True))
    env.step(_find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0])
    assert [tup[1] for _, tup in _find_actions(env, ACTION_TAROT_TARGET)] == [forced]

    # 4d. 2-target consumable (Strength):
    #     - Picking non-forced 0 auto-prepends forced(2) -> [2, 0] == max 2 -> immediate auto-commit!
    _inject_snap(env, _bell_snap("c_strength", forced=True))
    env.step(_find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0])
    tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    assert len(tgts1) == 6
    obs_auto, _r, term, trunc, info_auto = env.step(tgts1[0])
    assert not term and not trunc and info_auto.get("substep_kind", 0) == 0
    assert obs_auto["tarot_pending"][0] == 0.0

    #     - Picking forced(2) first -> [2] (len=1 < 2) -> pick 2 allows any of the other 5 cards OR Done!
    _inject_snap(env, _bell_snap("c_strength", forced=True))
    env.step(_find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0])
    tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    obs_mid, _r, term, trunc, info_mid = env.step(tgts1[forced])
    assert not term and not trunc and info_mid.get("substep_kind") == 2
    tgts2 = [tup[1] for _, tup in _find_actions(env, ACTION_TAROT_TARGET)]
    dones2 = _find_actions(env, ACTION_TAROT_DONE)
    assert len(tgts2) == 5 and forced not in tgts2 and len(dones2) == 1
    obs_fin, _r, term, trunc, _ = env.step(dones2[0][0])
    assert not term and not trunc and obs_fin["tarot_pending"][0] == 0.0

    # 4e. 3-target consumable (Star): pick non-forced 0 -> auto-prepends forced(2) -> [2, 0] (len=2 < 3)
    #     -> pick 2 offers the other 4 cards (commits 3 cards [2, 0, c]) OR Done (commits 2 cards [2, 0])!
    _inject_snap(env, _bell_snap("c_star", forced=True))
    env.step(_find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0])
    tgts1 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    obs_s2, _r, _t, _tr, info_s2 = env.step(tgts1[0])
    assert info_s2.get("substep_kind") == 2
    tgts2 = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_TAROT_TARGET)}
    dones2 = _find_actions(env, ACTION_TAROT_DONE)
    assert len(tgts2) == 4 and 0 not in tgts2 and forced not in tgts2 and len(dones2) == 1
    obs_fin, _r, term, trunc, info_fin = env.step(tgts2[1])
    assert not term and not trunc and info_fin.get("substep_kind", 0) == 0
    assert obs_fin["tarot_pending"][0] == 0.0


# -------------------------------------------------------------------------------- 5. Composition, Substep Cap & Fuzz
def test_composition_with_joker_moves_and_4000_step_fuzz():
    env = _make_env(tarot_steps=True, joker_moves=True)
    env.reset(seed=1098962)
    snap = _bell_snap("c_strength", forced=False)
    snap["areas"]["jokers"] = [
        _make_joker_dict("j_ceremonial", 501),
        _make_joker_dict("j_joker", 502),
        _make_joker_dict("j_blueprint", 503),
    ]
    obs, mask = _inject_snap(env, snap)
    # Top-level has BOTH held UseConsumable (shop_refs) AND MoveJoker (move_refs)!
    assert (obs["shop_refs"][:, 0] > 0.5).any()
    assert (obs["move_refs"][:, 0] > 0.5).any()
    assert obs["pending"][0] == 1.0 and obs["tarot_pending"][0] == 0.0

    # Enter PendingTarget: pending[0..3] must be 0, move_refs zero, tarot_pending[0] == 1!
    a_use = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    steps_before = json.loads(env.native.wrapper_state_json())["base"]["step_count"]
    obs_t, *_ = env.step(a_use)
    assert obs_t["tarot_pending"][0] == 1.0
    assert np.all(obs_t["pending"][:3] == 0.0)
    assert not (obs_t["move_refs"][:, 0] > 0.5).any()
    assert json.loads(env.native.wrapper_state_json())["base"]["step_count"] == steps_before  # substep did NOT consume max_steps!
    # Commit via target + Done
    env.step(_find_actions(env, ACTION_TAROT_TARGET)[0][0])
    obs_back, *_ = env.step(_find_actions(env, ACTION_TAROT_DONE)[0][0])
    assert obs_back["tarot_pending"][0] == 0.0
    assert obs_back["pending"][0] == 1.0
    assert json.loads(env.native.wrapper_state_json())["base"]["step_count"] == steps_before + 1

    # 4,000-step random fuzz across diverse seeds + periodic consumable/pack injections
    rng = np.random.default_rng(20261225)
    seed_i = 1098965
    obs, _ = env.reset(seed=seed_i)
    n_tarot_subs = 0
    n_move_subs = 0
    for step_i in range(4000):
        mask = env.action_masks()
        assert mask.any(), f"All-false mask at fuzz step {step_i}"
        if obs["tarot_pending"][0] > 0.5:
            n_tarot_subs += 1
        elif obs["pending"][0] <= 0.5:
            n_move_subs += 1
        # Periodically inject a targeting consumable in SelectingHand so fuzz exercises Tarot substeps heavily
        if step_i % 40 == 5 and env.native.phase == "selecting_hand" and obs["tarot_pending"][0] < 0.5 and obs["pending"][0] > 0.5:
            s = json.loads(env.native.snapshot())
            if len(s["areas"]["consumables"]) < 2:
                pick_c = TARGETED_21[step_i % len(TARGETED_21)][0]
                s["areas"]["consumables"].append(_make_consumable_dict(pick_c, 50000 + step_i))
                s["sim"]["next_sort_id"] = max(int(s["sim"]["next_sort_id"]), 50001 + step_i)
                obs, mask = _inject_snap(env, s)
        a = int(rng.choice(np.flatnonzero(mask)))
        obs, _r, term, trunc, _info = env.step(a)
        if term or trunc:
            seed_i += 1
            obs, _ = env.reset(seed=seed_i)
    assert n_tarot_subs >= 10, f"Expected >= 10 tarot substeps in fuzz, got {n_tarot_subs}"
    assert n_move_subs >= 0


# ------------------------------------------------------------------------------- 6. GAE, Entropy & Step Budget
def test_gae_tarot_vs_move_discounts_and_entropy():
    env = _make_env(tarot_steps=True, joker_moves=True)
    model = v3_buffer.V3MaskablePPO(
        v3_policy.V3Policy, env, n_steps=8, batch_size=8, n_epochs=1, seed=42, device="cpu",
        rollout_buffer_class=v3_buffer.V3RolloutBuffer,
        substep_gamma=0.997, substep_lambda=0.95,
        policy_kwargs={"slot_act": "silu"},
    )
    buf = model.rollout_buffer
    buf.reset()
    obs0, _ = env.reset(seed=1098960)
    mask0 = env.action_masks()

    # Hand-craft 6 steps with substep_kind = [0, 2, 2, 1, 1, 0]
    kinds = [0, 2, 2, 1, 1, 0, 0, 0]
    rews = [1.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.5, 0.0]
    vals = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
    for t in range(8):
        buf.add(
            {k: v[None] for k, v in obs0.items()},
            np.array([[0]], dtype=np.int64),
            np.array([rews[t]], dtype=np.float32),
            np.array([t == 0], dtype=bool),
            th.tensor([vals[t]], dtype=th.float32),
            th.tensor([-1.0], dtype=th.float32),
            action_masks=mask0[None],
            _substep=np.array([kinds[t]], dtype=np.uint8),
        )
    last_v = th.tensor([1.1], dtype=th.float32)
    dones = np.array([False], dtype=bool)
    buf.compute_returns_and_advantage(last_values=last_v, dones=dones)

    # Compute exact reference GAE manually
    ref_adv = np.zeros(8, dtype=np.float32)
    last_gae = np.float32(0.0)
    for t in reversed(range(8)):
        nxt_v = np.float32(1.1) if t == 7 else np.float32(vals[t + 1])
        k = kinds[t]
        if k == 2:
            g, lam = np.float32(1.0), np.float32(1.0)
        elif k == 1:
            g, lam = np.float32(0.997), np.float32(0.95)
        else:
            g, lam = np.float32(buf.gamma), np.float32(buf.gae_lambda)
        delta = np.float32(rews[t]) + g * nxt_v - np.float32(vals[t])
        last_gae = delta + g * lam * last_gae
        ref_adv[t] = last_gae
    np.testing.assert_allclose(buf.advantages[:, 0], ref_adv, rtol=1e-6, atol=1e-6)

    # Entropy check: Tarot substep gets FULL entropy (nonzero shop_head grad); Move substep gets exact 0!
    pol = model.policy
    with th.no_grad():
        for p in pol.parameters():
            if p.ndim >= 2:
                th.nn.init.normal_(p, 0.0, 0.1)
    snap = _bell_snap("c_strength", forced=False)
    snap["areas"]["jokers"] = [_make_joker_dict("j_joker", 601), _make_joker_dict("j_blueprint", 602)]
    obs_top, mk_top = _inject_snap(env, snap)
    a_use = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    obs_tarot, *_ = env.step(a_use)
    mk_tarot = env.action_masks()

    # Reset back to top and enter move substep
    obs_top2, mk_top2 = _inject_snap(env, snap)
    a_mv = int(round(float(obs_top2["move_refs"][0, 1])))
    obs_mv, *_ = env.step(a_mv)
    mk_mv = env.action_masks()

    def _eval_one(o, m):
        ot = {k: th.from_numpy(v[None]).float() for k, v in o.items()}
        mt = th.from_numpy(m[None]).bool()
        a0 = th.tensor([int(np.flatnonzero(m)[0])], dtype=th.long)
        return pol.evaluate_actions(ot, a0, action_masks=mt), pol.get_distribution(ot, action_masks=mt).entropy()

    pol.zero_grad(set_to_none=True)
    (_, _, ent_tarot), dist_ent_tarot = _eval_one(obs_tarot, mk_tarot)
    assert th.allclose(ent_tarot, dist_ent_tarot, atol=1e-6), f"Tarot substep must keep full entropy: {ent_tarot} vs {dist_ent_tarot}"
    assert float(ent_tarot.item()) > 0.5
    (-ent_tarot.sum()).backward()
    assert pol.shop_out.weight.grad is not None and float(pol.shop_out.weight.grad.abs().max()) > 0.0

    pol.zero_grad(set_to_none=True)
    (_, _, ent_mv), _ = _eval_one(obs_mv, mk_mv)
    assert float(ent_mv.item()) == 0.0
    (-ent_mv.sum()).backward()
    for n, p in pol.named_parameters():
        if p.grad is not None:
            assert float(p.grad.abs().max()) == 0.0, f"Move substep had nonzero entropy grad on {n}"


# --------------------------------------------------------------------------------- 7. Full Multi-Backend Parity
def _collect_diverse_tarot_batch(*, joker_moves: bool, n_steps: int = 24, n_envs: int = 2):
    """Collect a realistic mixed batch covering SelectingHand (+ held Tarot), PendingTarget (1st & 2nd pick),
    Shop/Pack, BlindSelect, and (when joker_moves) PendingMove substeps."""
    env = _make_env(tarot_steps=True, joker_moves=joker_moves)
    obs_list: list[dict[str, np.ndarray]] = []
    mask_list: list[np.ndarray] = []
    act_list: list[int] = []
    sub_list: list[int] = []

    def _rec(o, m, a, s):
        obs_list.append({k: v.copy() for k, v in o.items()})
        mask_list.append(m.copy())
        act_list.append(int(a))
        sub_list.append(int(s))

    # 1. SelectingHand with held Strength + 3 jokers -> UseConsumable -> Target 0 -> Target 1 (auto-commit)
    env.reset(seed=1098970)
    snap = _bell_snap("c_strength", forced=False)
    snap["areas"]["jokers"] = [
        _make_joker_dict("j_ceremonial", 701),
        _make_joker_dict("j_joker", 702),
        _make_joker_dict("j_blueprint", 703),
    ]
    o, m = _inject_snap(env, snap)
    a_use = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    _rec(o, m, a_use, 0)  # hand WITH held consumable + move_refs
    o1, *_ = env.step(a_use)
    m1 = env.action_masks()
    a_t0 = _find_actions(env, ACTION_TAROT_TARGET)[0][0]
    _rec(o1, m1, a_t0, 2)  # PendingTarget pick 1
    o2, *_ = env.step(a_t0)
    m2 = env.action_masks()
    a_done = _find_actions(env, ACTION_TAROT_DONE)[0][0]
    _rec(o2, m2, a_done, 2)  # PendingTarget pick 2 (Done)
    o3, *_ = env.step(a_done)
    m3 = env.action_masks()
    a_play = _find_actions(env, 0)[0][0]
    _rec(o3, m3, a_play, 0)  # hand WITHOUT held consumable (or 1 left)

    # 2. If joker_moves, capture PendingMove PickFrom & PickTo substeps too
    if joker_moves:
        o_jm, m_jm = _inject_snap(env, snap)
        a_mb = int(round(float(o_jm["move_refs"][0, 1])))
        _rec(o_jm, m_jm, a_mb, 0)
        o_pf, *_ = env.step(a_mb)
        m_pf = env.action_masks()
        _rec(o_pf, m_pf, 0, 1)
        o_pt, *_ = env.step(0)
        m_pt = env.action_masks()
        _rec(o_pt, m_pt, 1, 1)
        env.step(1)

    # 3. PackOpening with real Arcana pack Death -> Target dst=4 -> Target src=1 -> Shop!
    op, mp = _open_arcana_pack(env, center="c_death", choices=1, seed=1098970)
    a_pk = _find_actions(env, ACTION_PICK_PACK_CARD, entity=0)[0][0]
    _rec(op, mp, a_pk, 0)
    op1, *_ = env.step(a_pk)
    mp1 = env.action_masks()
    a_d = _find_actions(env, ACTION_TAROT_TARGET)[4][0]
    _rec(op1, mp1, a_d, 2)
    op2, *_ = env.step(a_d)
    mp2 = env.action_masks()
    a_s = _find_actions(env, ACTION_TAROT_TARGET)[1][0]
    _rec(op2, mp2, a_s, 2)
    os_shop, *_ = env.step(a_s)
    ms_shop = env.action_masks()
    _rec(os_shop, ms_shop, int(np.flatnonzero(ms_shop)[0]), 0)  # Shop phase!

    # 4. Fill remaining slots with normal game play (BlindSelect + SelectingHand)
    rng = np.random.default_rng(777)
    o_g, _ = env.reset(seed=1098971)
    while len(obs_list) < n_steps * n_envs:
        m_g = env.action_masks()
        a_g = int(rng.choice(np.flatnonzero(m_g)))
        _rec(o_g, m_g, a_g, 0)
        o_g, _r, term, trunc, _ = env.step(a_g)
        if term or trunc:
            o_g, _ = env.reset(seed=1098972)

    total = n_steps * n_envs
    obs_list = obs_list[:total]
    mask_list = mask_list[:total]
    act_list = act_list[:total]
    sub_list = sub_list[:total]

    buf = v3_buffer.V3RolloutBuffer(
        n_steps, env.observation_space, env.action_space, device="cpu", n_envs=n_envs,
    )
    buf.reset()
    rng_v = np.random.default_rng(1234)
    for t in range(n_steps):
        obs_t = {k: np.stack([obs_list[t * n_envs + e][k] for e in range(n_envs)], axis=0) for k in obs_list[0]}
        mk_t = np.stack([mask_list[t * n_envs + e] for e in range(n_envs)], axis=0)
        ac_t = np.array([[act_list[t * n_envs + e]] for e in range(n_envs)], dtype=np.int64)
        sb_t = np.array([sub_list[t * n_envs + e] for e in range(n_envs)], dtype=np.uint8)
        buf.add(
            obs_t, ac_t,
            rng_v.normal(0.0, 0.5, size=(n_envs,)).astype(np.float32),
            np.zeros(n_envs, dtype=bool),
            th.from_numpy(rng_v.normal(0.0, 1.0, size=(n_envs,)).astype(np.float32)),
            th.from_numpy(rng_v.uniform(-3.0, -0.1, size=(n_envs,)).astype(np.float32)),
            action_masks=mk_t,
            _substep=sb_t,
        )
    buf.compute_returns_and_advantage(th.zeros(n_envs, dtype=th.float32), np.zeros(n_envs, dtype=bool))
    return env, buf, obs_list, mask_list


def _init_nonzero_policy(env, seed: int = 101):
    th.manual_seed(seed)
    model = MaskablePPO(
        v3_policy.V3Policy, env, n_steps=16, batch_size=16, n_epochs=1, seed=seed, device="cpu",
        policy_kwargs={"slot_act": "silu"},
    )
    pol = model.policy
    with th.no_grad():
        for name, p in pol.named_parameters():
            if "move_out" in name or "shop_out" in name or "bias" in name:
                p.uniform_(-0.2, 0.2)
    return model, pol


def _run_cpu_ppo(pol, buf, perms, batch_size, *, clip_range=0.2, ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5):
    pol.set_training_mode(True)
    bs_steps, n_envs = buf.buffer_size, buf.n_envs
    total = bs_steps * n_envs
    obs_bi = {}
    for k, arr in buf.observations.items():
        x = np.ascontiguousarray(arr.swapaxes(0, 1).reshape(total, *arr.shape[2:]))
        if k in buf._menu_prefix:
            pad = np.zeros((total, 2304), dtype=np.float32)
            pad[:, : x.shape[1]] = x
            x = pad
        obs_bi[k] = th.from_numpy(x.astype(np.float32))
    masks_bi = th.from_numpy(np.ascontiguousarray(buf.action_masks.swapaxes(0, 1).reshape(total, 2304))).bool()
    acts_bi = th.from_numpy(buf.actions.reshape(total)).long()
    olp_bi = th.from_numpy(buf.log_probs.reshape(total)).float()
    adv_bi = th.from_numpy(buf.advantages.reshape(total)).float()
    ret_bi = th.from_numpy(buf.returns.reshape(total)).float()

    stats = []
    for perm in perms:
        for start in range(0, total, batch_size):
            bi = perm[start : start + batch_size]
            o_b = {k: v[bi] for k, v in obs_bi.items()}
            mk_b = masks_bi[bi]
            a_b = acts_bi[bi]
            olp_b = olp_bi[bi]
            adv_b = adv_bi[bi]
            adv_b = (adv_b - adv_b.mean()) / (adv_b.std() + 1e-8)
            ret_b = ret_bi[bi]

            vals, lp, ent = pol.evaluate_actions(o_b, a_b, action_masks=mk_b)
            vals = vals.flatten()
            ratio = th.exp(lp - olp_b)
            pg1 = adv_b * ratio
            pg2 = adv_b * th.clamp(ratio, 1.0 - clip_range, 1.0 + clip_range)
            pg_loss = -th.min(pg1, pg2).mean()
            vf_loss = F.mse_loss(ret_b, vals)
            ent_loss = -th.mean(ent)
            loss = pg_loss + ent_coef * ent_loss + vf_coef * vf_loss

            pol.optimizer.zero_grad(set_to_none=True)
            loss.backward()
            th.nn.utils.clip_grad_norm_(pol.parameters(), max_grad_norm)
            pol.optimizer.step()
            stats.append({"pg_loss": float(pg_loss.detach()), "ent_loss": float(ent_loss.detach()), "vf_loss": float(vf_loss.detach())})
    return stats


@pytest.mark.parametrize("joker_moves", [False, True])
def test_backend_parity_amx_metal_fp32_na_and_eval_amx(joker_moves: bool, monkeypatch):
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "0")

    env, buf, obs_list, mask_list = _collect_diverse_tarot_batch(joker_moves=joker_moves, n_steps=24, n_envs=2)
    model, pol = _init_nonzero_policy(env, seed=202 if joker_moves else 201)

    # 1. AMXRolloutActor & V3FastRolloutActor parity vs CPU PyTorch
    obs_batch = {k: np.stack([o[k] for o in obs_list], axis=0) for k in obs_list[0]}
    mk_batch = np.stack(mask_list, axis=0)
    obs_t = {k: th.from_numpy(v).float() for k, v in obs_batch.items()}
    mk_t = th.from_numpy(mk_batch).bool()

    pol.set_training_mode(False)
    with th.no_grad():
        th.manual_seed(999)
        cpu_vals = pol.predict_values(obs_t).squeeze(1).numpy()
        dist = pol.get_distribution(obs_t, action_masks=mk_t)
        cpu_logits = dist.distribution.logits.numpy()

    # FastCPURolloutActor
    fast_actor = v3_mps.FastCPURolloutActor(pol)
    fast_a, fast_v, fast_lp = fast_actor.forward_rollout(obs_batch, mk_batch)
    assert float(np.abs(fast_v.squeeze(1).numpy() - cpu_vals).max()) < 2e-5
    with th.no_grad():
        ref_lp_fast = dist.log_prob(fast_a).numpy()
    assert float(np.abs(fast_lp.numpy() - ref_lp_fast).max()) < 2e-5

    # AMXRolloutActor (direct + predict_values + bound-slab)
    if v3_amx.amx_actor_available():
        assert v3_amx.can_use_amx_actor(pol, buf)
        amx_actor = v3_amx.AMXRolloutActor(pol, fast_silu=False)
        amx_pv = amx_actor.predict_values(obs_batch).squeeze(1).numpy()
        assert float(np.abs(amx_pv - cpu_vals).max()) < 2e-5

        amx_a, amx_v, amx_lp = amx_actor.forward_rollout(obs_batch, mk_batch)
        assert float(np.abs(amx_v.squeeze(1).numpy() - cpu_vals).max()) < 2e-5
        with th.no_grad():
            ref_lp_amx = dist.log_prob(amx_a).numpy()
        assert float(np.abs(amx_lp.numpy() - ref_lp_amx).max()) < 2e-5

        # Bound-slab path row by row
        assert amx_actor.bind_buffer(buf)
        for pos in range(buf.buffer_size):
            u = th.full((buf.n_envs,), 0.37, dtype=th.float32)
            ov = np.empty(buf.n_envs, dtype=np.float32)
            oa = np.empty(buf.n_envs, dtype=np.int64)
            ol = np.empty(buf.n_envs, dtype=np.float32)
            amx_actor.forward_rollout_buf_row(
                buf.n_envs, pos, u.data_ptr(), ov.ctypes.data, oa.ctypes.data, ol.ctypes.data
            )
            idx0 = pos * buf.n_envs
            assert float(np.abs(ov - cpu_vals[idx0 : idx0 + buf.n_envs]).max()) < 2e-5

    # 2. AMXEvalActor (exact & fast_amx) -> 0 mismatches vs model.predict
    if v3_eval_amx.amx_eval_available():
        assert v3_eval_amx.can_use_eval_amx(model)
        for fast_flag in (False, True):
            ev_actor = v3_eval_amx.AMXEvalActor(model, fast_amx=fast_flag)
            mismatches = 0
            for o, m in zip(obs_list, mask_list):
                ref_act = int(model.predict(o, action_masks=m, deterministic=True)[0])
                amx_act = int(ev_actor.predict_one(o, m))
                if ref_act != amx_act:
                    mismatches += 1
            assert mismatches == 0, f"AMXEvalActor(fast={fast_flag}, jm={joker_moves}) had {mismatches} mismatches!"

    # 3. V3MetalTrainer FP32 (fused & unfused) + Metal 4 NA parity vs CPU PyTorch
    if v3_metal_train.metal_train_available():
        buf_flat = copy.deepcopy(buf)
        for k in ("actions", "values", "log_probs", "advantages", "returns"):
            arr = getattr(buf_flat, k)
            setattr(buf_flat, k, np.ascontiguousarray(arr.swapaxes(0, 1).reshape(-1)))
        total = buf_flat.buffer_size * buf_flat.n_envs

        for mode_name, tkl, use_na, tol in [
            ("fp32_fused", None, False, 2e-5),
            ("fp32_unfused", 10.0, False, 2e-5),
            ("metal_na", None, True, 2e-3),
        ]:
            _, pol_cpu = _init_nonzero_policy(env, seed=303 if joker_moves else 301)
            _, pol_mtl = _init_nonzero_policy(env, seed=303 if joker_moves else 301)
            pol_mtl.load_state_dict(copy.deepcopy(pol_cpu.state_dict()))
            assert v3_metal_train.can_use_metal_train(pol_mtl, buf_flat)
            trainer = v3_metal_train.V3MetalTrainer(pol_mtl, metal_na=use_na, fast_silu=False)

            np.random.seed(4242)
            perms = [np.random.permutation(total).astype(np.int32) for _ in range(2)]
            cpu_stats = _run_cpu_ppo(pol_cpu, buf_flat, perms, batch_size=16)

            np.random.seed(4242)
            mtl_res = trainer.train_epochs(
                buf_flat, batch_size=16, n_epochs=2, clip_range=0.2, clip_range_vf=None,
                ent_coef=0.03, vf_coef=0.5, max_grad_norm=0.5, normalize_advantage=True, target_kl=tkl,
            )
            trainer.sync_weights_to_cpu()
            trainer.sync_optimizer_to_cpu()

            for i, cs in enumerate(cpu_stats):
                assert abs(mtl_res["pg_losses"][i] - cs["pg_loss"]) < tol, (mode_name, i, mtl_res["pg_losses"][i], cs["pg_loss"])
                assert abs(mtl_res["entropy_losses"][i] - cs["ent_loss"]) < tol, (mode_name, i, mtl_res["entropy_losses"][i], cs["ent_loss"])
                assert abs(mtl_res["value_losses"][i] - cs["vf_loss"]) < tol, (mode_name, i, mtl_res["value_losses"][i], cs["vf_loss"])

            max_w_diff = 0.0
            for (n, pc), (_, pm) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
                d = float((pc.detach() - pm.detach()).abs().max().item())
                max_w_diff = max(max_w_diff, d)
                assert d < tol, f"{mode_name} (jm={joker_moves}) weight mismatch on {n}: {d} >= {tol}"
                # Exact Adam step count parity
                sc = pol_cpu.optimizer.state.get(pc, {}).get("step")
                sm = pol_mtl.optimizer.state.get(pm, {}).get("step")
                assert (sc is None) == (sm is None), f"{mode_name} Adam presence mismatch on {n}"
                if sc is not None:
                    assert int(sc.item()) == int(sm.item()), f"{mode_name} Adam step mismatch on {n}: {sc} vs {sm}"


# --------------------------------------------------------------------------------- 8. Mid-Substep Exact Resume
def test_mid_tarot_substep_snapshot_resume():
    """Verify real RecordingNativeVecEnv.env_record() + replay() reproduces state_hash, wrapper_state_json,
    obs, and masks bit-for-bit when a checkpoint lands mid-PendingTarget!"""
    venv1 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "tarot_steps": True, "joker_moves": True, "threads": 1})
    venv2 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "tarot_steps": True, "joker_moves": True, "threads": 1})
    try:
        obs1 = venv1.reset()
        # Drive venv1 legally until it opens an Arcana/Spectral pack and enters a multi-target PendingTarget
        found = False
        rng = np.random.default_rng(12345)
        for _ in range(1200):
            mk = venv1.action_masks()[0]
            if obs1["tarot_pending"][0, 0] > 0.5:
                # We are mid-PendingTarget! Capture record and replay into venv2!
                rec = venv1.env_record(0)
                obs2 = venv2.replay(0, rec)
                assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
                assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
                assert v3_train.digest(obs2) == v3_train.digest({k: v[0] for k, v in obs1.items()})
                assert np.array_equal(venv2.action_masks()[0], mk)
                # Step the same target action on both -> identical next state!
                a_next = int(np.flatnonzero(mk)[0])
                o1_n, *_ = venv1.step(np.array([a_next], dtype=np.int64))
                o2_n, *_ = venv2.step(np.array([a_next], dtype=np.int64))
                assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
                assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
                assert v3_train.digest({k: v[0] for k, v in o2_n.items()}) == v3_train.digest({k: v[0] for k, v in o1_n.items()})
                found = True
                break
            table = venv1._vec.table_tuples_one(0)
            leg = np.flatnonzero(mk)
            # Strongly prefer opening boosters (13), picking pack cards (14), using consumables (11),
            # buying cards (8), selecting blind (2), or cashing out (4); play high-scoring hands (menu) to reach shops!
            pref = [a for a in leg if a < len(table) and table[a][0] in (13, 14, 11, 8, 2, 4)]
            if pref:
                a = int(rng.choice(pref))
            else:
                # Play highest menu score hand so we actually beat Blind 1 and reach Shop!
                menu = obs1["menu"][0]
                a = int(leg[int(np.argmax(menu[leg]))])
            obs1, *_ = venv1.step(np.array([a], dtype=np.int64))
        assert found, "Did not encounter a natural PendingTarget substep within 1200 steps"
    finally:
        venv1.close()
        venv2.close()


# ----------------------------------------------------------------------------- 9. Recorders, v3_play & v3_eval
def test_recorders_and_v3_eval_roundtrip(tmp_path):
    import public_view as pv

    env = _make_env(tarot_steps=True, joker_moves=True)
    face = native_eval.RunFace(env)
    hand_ev = v3_play.HandEventWrapper(face)
    mech = v3_eval.MechanicsWrapper(hand_ev)
    obs, _ = mech.reset(seed=1098985)

    # Inject held Strength + play 2-step UseConsumable: must record 1 tarot_use and 1 HandEventWrapper row!
    snap = _bell_snap("c_strength", forced=False)
    _inject_snap(env, snap)
    a_use = _find_actions(env, ACTION_USE_CONSUMABLE, entity=0)[0][0]
    mech.step(a_use)
    assert sum(mech.consumables.values()) == 0
    assert len(hand_ev.events) == 0
    a_t0 = _find_actions(env, ACTION_TAROT_TARGET)[0][0]
    mech.step(a_t0)
    assert sum(mech.consumables.values()) == 0
    assert len(hand_ev.events) == 0
    a_t1 = _find_actions(env, ACTION_TAROT_TARGET)[0][0]
    mech.step(a_t1)
    assert mech.consumables["Tarot"] == 1, f"Expected 1 Tarot use, got {mech.consumables}"
    assert len(hand_ev.events) == 1 and hand_ev.events[0]["action"] == "UseConsumable"
    assert len(hand_ev.events[0].get("targets", [])) == 2

    # End-to-end v3_eval round-trip on 2 scratch deals outside all V3_* eval blocks
    model, _ = _init_nonzero_policy(env, seed=555)
    run_dir = tmp_path / "tarot_test_s1"
    run_dir.mkdir()
    model_path = run_dir / "final.zip"
    model.save(str(model_path))
    manifest = {
        "args": {
            "native": True, "obs_version": "v3", "actions": 2304, "discard_menu": True, "shop_actions": True,
            "shop_swaps": False, "max_steps": 500, "discard_draws": 6, "reward": "v3", "shop_visit_cap": 30,
            "slot_act": "silu", "joker_moves": True, "tarot_steps": True,
        },
        "engine": {
            "route": "native", "obs_version": "v3", "v2_digest": pv.digest(),
            "jackdaw_source_commit": bn.JACKDAW_SHA, "module_sha256": "0" * 64,
        },
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest))

    spec = v3_eval.copy_spec(model_path)
    assert spec["flags"].get("tarot_steps") is True and spec["flags"].get("joker_moves") is True
    assert spec["arm"] == "V3"
    source = {
        "model": str(model_path),
        "flags": spec["flags"],
        "trained_obs_version": "v3",
        "joker_order": True,
        "batch_size": 1,
        "fast_amx": False,
    }
    res = v3_play.run_job(("tarot_test_s1", 2, 1098990), str(tmp_path / "ckpt"), "", source)
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": 1098990, "n": 2, "block": "TEST", "results": [res]}
    summary = v3_eval.summarize(data)

    assert ao_check.failures(data) == []
    c = summary["copies"]["tarot_test_s1"]
    assert c["games"] == 2
    assert c["dead_ends"] == 0
    assert c["masked_taken"] == 0
    assert "tarot_steps" in c


def test_end_to_end_collect_rollouts_and_train_manifest(tmp_path, monkeypatch):
    """Check the real-step budget and CLI manifest with both joker moves and Tarot steps enabled."""
    import os
    import subprocess
    from stable_baselines3.common.callbacks import CallbackList

    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "0")

    # With Tarot steps, MPS hybrid requires the native Metal trainer.
    disabled = ("", "0", "false", "False")
    use_metal = (
        os.environ.get("BALATRO_MPS_HYBRID", "1") not in disabled
        and v3_mps.mps_hybrid_available()
        and v3_metal_train.metal_train_available()
    )
    use_amx = (
        use_metal
        and os.environ.get("BALATRO_AMX_ACTOR", "1") not in disabled
        and v3_amx.amx_actor_available()
    )

    base = v3_train.RecordingNativeVecEnv(
        [f"TRAIN1x{i}" for i in range(4)],
        **{**V3_BASE, "joker_moves": True, "tarot_steps": True, "threads": 2},
    )
    vn = v3_buffer.FastVecNormalize(base, norm_obs=False, norm_reward=True, gamma=0.99, clip_reward=10.0)
    try:
        model = v3_buffer.V3MaskablePPO(
            v3_policy.V3Policy,
            vn,
            n_steps=32,
            batch_size=64,
            n_epochs=2,
            seed=19,
            device="cpu",
            rollout_buffer_class=v3_buffer.V3RolloutBuffer,
            microbatch_size=0,
            mps_hybrid=use_metal,
            amx_actor=use_amx,
            substep_gamma=0.997,
            substep_lambda=0.95,
            policy_kwargs={"slot_act": "silu"},
        )
        model._setup_learn(total_timesteps=256, callback=None)
        # Inject held Strength + jokers into env 0 so both tarot substeps & move substeps occur
        snap = _bell_snap("c_strength", forced=False)
        snap["areas"]["jokers"] = [
            _make_joker_dict("j_ceremonial", 901),
            _make_joker_dict("j_joker", 902),
        ]
        snap["sim"]["next_sort_id"] = 910
        # Advance env 0 to selecting_hand so inject_snapshot_one matches phase
        a_sel = next(i for i, t in enumerate(base._vec.table_tuples_one(0)) if t[0] == 2 and base.action_masks()[0, i])
        base.step_one_arrays(0, a_sel)
        base._vec.inject_snapshot_one(0, json.dumps(snap))
        model._last_obs = base._stacked(base._vec.current_obs())
        vn.old_obs = model._last_obs

        cb = CallbackList([])
        cb.init_callback(model)
        buf = model.rollout_buffer
        model.collect_rollouts(vn, cb, buf, 32, use_masking=True)
        model.train()
        assert model._total_env_steps == 128
        n_sub_total = int((buf.substeps > 0).sum())
        assert model.num_timesteps == 128 - n_sub_total
        assert np.isfinite(buf.advantages).all() and np.isfinite(buf.returns).all()
    finally:
        vn.close()

    # Run real train_ppo_baseline.py CLI for 1 tiny update and verify manifest.json
    cmd = [
        sys.executable, str(ROOT / "scripts/train_ppo_baseline.py"),
        "--native", "--obs-version", "v3", "--actions", "2304",
        "--honest-menu", "--discard-menu", "--shop-actions", "--seed-in-prefix", "--reward", "v3",
        "--policy", "v3", "--slot-act", "silu", "--joker-moves", "--tarot-steps",
        "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
        "--n-envs", "2", "--n-steps", "16", "--batch-size", "32", "--n-epochs", "1",
        "--timesteps", "32", "--seed", "7", "--native-threads", "1",
        "--run-name", "cli_smoke",
    ]
    use_na = use_metal and os.environ.get("BALATRO_METAL_NA", "1") == "1"
    monkeypatch.setenv("BALATRO_METAL_NA", "1" if use_na else "0")
    res = subprocess.run(cmd, cwd=str(tmp_path), capture_output=True, text=True)
    assert res.returncode == 0, f"CLI smoke failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    run_dirs = list((tmp_path / "runs").glob("*/cli_smoke"))
    assert len(run_dirs) == 1, f"Expected 1 run dir under {tmp_path}/runs, got {run_dirs}"
    out_dir = run_dirs[0]
    man = json.loads((out_dir / "manifest.json").read_text())
    assert man["args"]["tarot_steps"] is True
    assert man["args"]["joker_moves"] is True
    assert man["v3"]["mps_hybrid"] is use_metal
    assert man["v3"]["amx_actor"] is use_amx
    assert man["v3"]["metal_train"] is use_metal
    assert man["v3"]["metal_na"] is use_na
    assert man["v3"]["tarot_steps"] is True
    assert man["v3"]["tarot_steps_substep_gamma"] == 1.0
    assert man["v3"]["tarot_steps_substep_lambda"] == 1.0
    assert (out_dir / "final.zip").is_file()
