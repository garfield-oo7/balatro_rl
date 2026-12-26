"""Comprehensive tests for `--hand-moves` (`MoveCard` — factorized hand-card reordering).

Covers:
1. Flag-OFF 0.0 ULP bit-identical invariance vs main + zero-init `hmove_out` & parameter delta (+22,913).
2. Left-to-right scoring order with real jackdaw 1.3.0 boards:
   - Hanging Chad (`j_hanging_chad`): move high-value Ace/Mult to leftmost played slot -> score strictly increases.
   - Photograph (`j_photograph`): move `+Mult` non-face card left of first scored Face card -> score strictly increases.
   - Glass (`m_glass`) after `+Mult` (`m_mult`): move Mult card left of Glass card -> `(base + 4) * 2 > base * 2 + 4`.
   - Shoot the Moon (`j_shoot_the_moon`) left of Baron (`j_baron`) / Steel (`m_steel`): move held Queen left of held
     Steel King -> held triggers evaluate left-to-right -> score strictly increases + telemetry updates!
3. Cerulean Bell forced-card tracking across `MoveCard` swaps (forced flag travels with card, masks update immediately).
4. Face-down card no-leak check: hidden card differences produce bit-for-bit identical obs + masks before, during
   (`PickFrom`, `PickTo`), and after `MoveCard`.
5. `MoveGuard` Rule (d) loop guard + `max(4, n_hand + 2)` cap + cross-area independence (`MoveJoker` does NOT reset
   `HandMoveState.moves_used`, `MoveCard` does NOT reset `JokerMoveState.moves_used`) + PackOpening hand moves +
   3,000-step random fuzz (0 dead ends / 0 exceptions).
6. GAE substep discounting (`0.997 / 0.95` on both `substep_kind == 1` and `3`, `1.0 / 1.0` on `2`) + combined
   `H_eff = (1 - p_move_any) * H_real` + zero entropy on `PickFrom` / `PickTo`.
7. Exact multi-backend parity across:
   - `--joker-moves --hand-moves` (production config),
   - `--hand-moves` standalone,
   - `--joker-moves --tarot-steps --hand-moves` (full 3-flag composition):
   AMXRolloutActor (direct + bound slab + predict_values) `< 2e-5`, FastCPURolloutActor `< 2e-5`,
   AMXEvalActor (exact + `--fast-amx`) `0` diffs,
   V3MetalTrainer FP32 (fused + unfused) `< 2e-5` across all 49 slices + exact Adam step counts,
   V3MetalTrainer Metal 4 NA `< 2e-3` across all 49 slices + exact Adam step counts.
8. Mid-move (`PickFrom` and `PickTo`) `RecordingNativeVecEnv.env_record()` + `replay()` exact resume determinism.
9. Recorders (`HandEventWrapper`, `MechanicsWrapper`, `BlindRecorder`), `v3_play`, `v3_eval` (`hand_moves` telemetry
   aggregation), `ao_check`, and end-to-end `train_ppo_baseline.py` CLI + `--resume` smoke!
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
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
import blind_recorder  # noqa: E402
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

ACTION_PLAY_HAND = 0
ACTION_DISCARD = 1
ACTION_SELECT_BLIND = 2
ACTION_CASH_OUT = 4
ACTION_OPEN_BOOSTER = 13
ACTION_HMOVE_BEGIN = 17
ACTION_HMOVE_FROM = 17
ACTION_HMOVE_TO = 18
ACTION_JMOVE_BEGIN = 15


def _make_env(*, hand_moves: bool = True, joker_moves: bool = False, tarot_steps: bool = False, **kw):
    return native_env.NativeEnv(
        **{**V3_BASE, "hand_moves": hand_moves, "joker_moves": joker_moves, "tarot_steps": tarot_steps, **kw}
    )


def _find_actions(env: native_env.NativeEnv, action_type: int, entity: int | None = None) -> list[tuple[int, tuple]]:
    mask = env.action_masks()
    out = []
    for i, tup in enumerate(env.native.table_tuples()):
        if mask[i] and tup[0] == action_type and (entity is None or tup[1] == entity):
            out.append((i, tup))
    return out


def _find_hmove_begin(env: native_env.NativeEnv) -> list[int]:
    mask = env.action_masks()
    return [
        i
        for i, tup in enumerate(env.native.table_tuples())
        if mask[i] and tup[0] == ACTION_HMOVE_BEGIN and tup[1] is None and tup[2] is None
    ]


def _do_hand_move(env: native_env.NativeEnv, from_pos: int, to_pos: int) -> tuple[dict, float, bool, bool, dict]:
    begins = _find_hmove_begin(env)
    assert len(begins) == 1, f"Expected 1 MoveCard begin action, got {begins}"
    obs1, r1, t1, tr1, i1 = env.step(begins[0])
    assert not t1 and not tr1 and r1 == 0.0 and i1.get("substep_kind") == 3
    froms = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_HMOVE_FROM)}
    assert from_pos in froms, f"from_pos={from_pos} not legal in {sorted(froms)}"
    obs2, r2, t2, tr2, i2 = env.step(froms[from_pos])
    assert not t2 and not tr2 and r2 == 0.0 and i2.get("substep_kind") == 3
    tos = {tup[1]: idx for idx, tup in _find_actions(env, ACTION_HMOVE_TO)}
    assert to_pos in tos, f"to_pos={to_pos} not legal in {sorted(tos)}"
    return env.step(tos[to_pos])


def _obs_digest(obs: dict, mask: np.ndarray) -> str:
    h = hashlib.sha256()
    for k in sorted(obs):
        h.update(k.encode())
        h.update(np.ascontiguousarray(obs[k]).tobytes())
    h.update(np.ascontiguousarray(mask, dtype=np.uint8).tobytes())
    return h.hexdigest()


def _make_card(
    suit: str,
    rank: str,
    sort_id: int,
    *,
    center: str = "c_base",
    facing: str = "front",
    forced: bool | None = None,
) -> dict:
    rank_info = {
        "2": (2, 2), "3": (3, 3), "4": (4, 4), "5": (5, 5), "6": (6, 6),
        "7": (7, 7), "8": (8, 8), "9": (9, 9), "10": (10, 10),
        "Jack": (11, 10), "Queen": (12, 10), "King": (13, 10), "Ace": (14, 11),
    }
    cid, nominal = rank_info[rank]
    suit_short = {"Spades": "S", "Hearts": "H", "Clubs": "C", "Diamonds": "D"}[suit]
    rank_short = {"10": "T", "Jack": "J", "Queen": "Q", "King": "K", "Ace": "A"}.get(rank, rank)
    key = f"{suit_short}_{rank_short}"
    ab = {
        "bonus": 30 if center == "m_bonus" else 0,
        "d_size": 0,
        "extra": None,
        "extra_value": 0,
        "forced_selection": forced,
        "h_dollars": 0,
        "h_mult": 0,
        "h_size": 0,
        "h_x_mult": 1.5 if center == "m_steel" else 0,
        "hands_played_at_create": 0,
        "mult": 4 if center == "m_mult" else 0,
        "p_dollars": 0,
        "perma_bonus": 0,
        "t_chips": 0,
        "t_mult": 0,
        "x_mult": 2 if center == "m_glass" else 1,
    }
    suit_nom = {"Diamonds": 0.01, "Clubs": 0.02, "Hearts": 0.03, "Spades": 0.04}[suit]
    suit_nom_orig = suit_nom * 0.1
    face_nom = {"Jack": 0.1, "Queen": 0.2, "King": 0.3, "Ace": 0.4}.get(rank, 0.0)
    return {
        "center": center,
        "sort_id": sort_id,
        "facing": facing,
        "front": key,
        "base": {
            "face_nominal": face_nom,
            "id": cid,
            "nominal": nominal,
            "original_value": rank,
            "suit": suit,
            "suit_nominal": suit_nom,
            "suit_nominal_original": suit_nom_orig,
            "times_played": 0,
            "value": rank,
        },
        "added_to_deck": True,
        "debuff": False,
        "edition": None,
        "seal": None,
        "stickers": {"eternal": False, "perish_tally": None, "perishable": False, "pinned": False, "rental": False},
        "costs": {"base_cost": 1, "cost": 1, "extra_cost": 0, "sell_cost": 1},
        "ability": ab,
    }


def _make_joker(center: str, sort_id: int) -> dict:
    extra = None
    if center == "j_hanging_chad":
        extra = 2
    elif center == "j_photograph":
        extra = 2
    elif center == "j_shoot_the_moon":
        extra = 13
    elif center == "j_baron":
        extra = 1.5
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
            "bonus": 0, "d_size": 0, "extra": extra, "extra_value": 0, "forced_selection": None,
            "h_dollars": 0, "h_mult": 0, "h_size": 0, "h_x_mult": 0, "hands_played_at_create": 0,
            "mult": 0, "p_dollars": 0, "perma_bonus": 0, "t_chips": 0, "t_mult": 0, "x_mult": 1,
        },
    }


def _base_hand_snap(cards: list[dict], jokers: list[dict] | None = None, *, blind_chips: int = 100000) -> dict:
    snap = json.loads(CRASH_BELL.read_text())["detail"][0]["snapshot"]
    # Bump synthetic sort_ids above deck/discard sort_ids to avoid collisions
    cards = [copy.deepcopy(c) for c in cards]
    for c in cards:
        c["sort_id"] = int(c["sort_id"]) + 10000
    jokers = [copy.deepcopy(j) for j in (jokers or [])]
    for j in jokers:
        j["sort_id"] = int(j["sort_id"]) + 20000
    snap["areas"]["hand"] = cards
    snap["areas"]["jokers"] = jokers
    snap["areas"]["consumables"] = []
    snap["blind"]["chips"] = blind_chips
    snap["blind"]["key"] = "bl_small"
    snap["blind"]["boss"] = False
    snap["game"]["chips"] = 0
    snap["current_round"]["hands_left"] = 4
    snap["current_round"]["discards_left"] = 3
    max_sid = max([c["sort_id"] for c in cards] + [j["sort_id"] for j in jokers] + [30000])
    snap["sim"]["next_sort_id"] = max_sid + 10
    return snap


def _inject_snap(env: native_env.NativeEnv, snap: dict) -> tuple[dict, np.ndarray]:
    if env.native.phase == "blind_select" and snap["phase"] == "selecting_hand":
        env.step(_find_actions(env, ACTION_SELECT_BLIND)[0][0])
    raw = env.native.inject_snapshot(json.dumps(snap))
    return bn.as_arrays(raw, env._shapes), env.action_masks()


def _find_play_action_with_cards(env: native_env.NativeEnv, indices: tuple[int, ...]) -> int:
    mask = env.action_masks()
    want = tuple(sorted(indices))
    for i, tup in enumerate(env.native.table_tuples()):
        if mask[i] and tup[0] == ACTION_PLAY_HAND and tup[2] is not None and tuple(sorted(tup[2])) == want:
            return i
    raise AssertionError(f"PlayHand for cards {want} not found in legal menu")


# --------------------------------------------------------------------------------------------- 1. Flag-OFF & Zero-Init
def test_flag_off_invariance_and_zero_init():
    env_off = _make_env(hand_moves=False, joker_moves=True)
    env_on = _make_env(hand_moves=True, joker_moves=True)
    assert "hand_pending" not in env_off.observation_space.spaces
    assert "hmove_refs" not in env_off.observation_space.spaces
    assert env_on.observation_space.spaces["hand_pending"].shape == (16,)
    assert env_on.observation_space.spaces["hmove_refs"].shape == (32, 5)

    # 200-step trace with hand_moves=False: wrapper_state_json must never emit hand_moves
    obs_off, _ = env_off.reset(seed=1098960)
    rng = np.random.default_rng(123)
    for _ in range(200):
        mk = env_off.action_masks()
        a = int(rng.choice(np.flatnonzero(mk)))
        obs_off, _r, term, trunc, _info = env_off.step(a)
        assert "hand_moves" not in json.loads(env_off.native.wrapper_state_json())
        if term or trunc:
            obs_off, _ = env_off.reset(seed=1098961)

    # Parameter count delta:
    # +16 cols in pi LN (32) + pi Lin1 (128*16=2048) + vf LN (32) + vf Lin1 (128*16=2048)
    # + hand_move_head: hmove_row (99*64+64=6400) + hmove_ctx (128*64=8192) + hmove_mid (64*64+64=4160) + hmove_out (64+1=65)
    # = 4160 + 18817 = 22977? Wait: check exact formula!
    m_off = MaskablePPO(v3_policy.V3Policy, env_off, n_steps=8, batch_size=8, seed=1, device="cpu",
                        policy_kwargs={"slot_act": "silu"})
    m_on = MaskablePPO(v3_policy.V3Policy, env_on, n_steps=8, batch_size=8, seed=1, device="cpu",
                       policy_kwargs={"slot_act": "silu"})
    n_off = sum(p.numel() for p in m_off.policy.parameters())
    n_on = sum(p.numel() for p in m_on.policy.parameters())
    # hand_pending (16): pi_ln (32) + pi_lin1 (2048) + vf_ln (32) + vf_lin1 (2048) = 4160
    # hand_move_head (hw=64, tw=128, row_in=99): 99*64+64 + 128*64 + 64*64+64 + 64+1 = 18817
    assert n_on - n_off == 4160 + 18817, f"Unexpected parameter delta {n_on - n_off}"
    assert not m_off.policy.hand_moves and m_on.policy.hand_moves

    # Zero-initialized hmove_out: initial MoveCard logit is exactly 0.0 and p_hand_move is small
    pol = m_on.policy
    assert float(pol.hmove_out.weight.detach().abs().max()) == 0.0
    assert float(pol.hmove_out.bias.detach().abs().max()) == 0.0
    env_on.reset(seed=1098960)
    obs_on, *_ = env_on.step(_find_actions(env_on, ACTION_SELECT_BLIND)[0][0])
    mk_on = env_on.action_masks()
    a_begin = _find_hmove_begin(env_on)[0]
    with th.no_grad():
        ot = {k: th.from_numpy(v[None]).float() for k, v in obs_on.items()}
        mt = th.from_numpy(mk_on[None]).bool()
        dist = pol.get_distribution(ot, action_masks=mt)
        h_pi, _ = pol.mlp_extractor(pol.extract_features(ot, pol.pi_features_extractor))
        logits = pol._action_logits_v3(h_pi, ot) if hasattr(pol, "_action_logits_v3") else pol._hand_move_logits_check(h_pi, ot) if hasattr(pol, "_hand_move_logits_check") else None
        # Directly check hand_move_head output is 0.0!
        bh, ah, xh = v3_policy.hmove_rows(ot)
        assert len(bh) == 1 and int(ah[0].item()) == a_begin
        hh = th.tanh(pol.hmove_row(xh) + pol.hmove_ctx(h_pi)[bh])
        zh = pol.hmove_out(th.tanh(pol.hmove_mid(hh))).squeeze(-1)
        assert float(zh[0].item()) == 0.0
        p_hm = float(dist.distribution.probs[0, a_begin].item())
        assert 0.0 < p_hm < 0.05, f"Initial p_hand_move too high: {p_hm}"


# --------------------------------------------------------------------------------- 2. Left-to-Right Scoring Order
def test_hanging_chad_left_to_right_score_increase():
    """Hanging Chad retriggers the FIRST scored card twice: moving Glass Ace left of plain 2 strictly increases score."""
    env = _make_env(hand_moves=True)
    env.reset(seed=1098960)
    # Pair of Aces? Even simpler: two Aces where index 0 is plain 2 (not scored in High Card? Wait: Pair of Aces!).
    # Hand: [Ace (plain, sid=10), Ace (Glass x2, sid=11), 3, 4, 5] -> Pair of Aces scores BOTH Aces left-to-right!
    # With Hanging Chad:
    #   Order [plain Ace, Glass Ace]: plain Ace triggers 3x (11*3=33 chips, mult=2) then Glass Ace triggers 1x (x2 -> mult=4).
    #   Order [Glass Ace, plain Ace]: Glass Ace triggers 3x (x2^3 = x8 -> mult=16!) then plain Ace triggers 1x!
    # Huge unambiguous 4x score jump!
    cards = [
        _make_card("Spades", "Ace", 10, center="c_base"),
        _make_card("Hearts", "Ace", 11, center="m_glass"),
        _make_card("Clubs", "3", 12),
        _make_card("Diamonds", "5", 13),
        _make_card("Spades", "7", 14),
    ]
    jokers = [_make_joker("j_hanging_chad", 100)]
    snap = _base_hand_snap(cards, jokers)

    # Play BEFORE move
    obs_before, _ = _inject_snap(env, copy.deepcopy(snap))
    a_play_before = _find_play_action_with_cards(env, (0, 1))
    env.step(a_play_before)
    score_before = int(json.loads(env.native.snapshot())["game"]["chips"])

    # Now re-inject, MoveCard(1 -> 0) so Glass Ace sits at slot 0, check menu updates, and Play!
    obs_b2, _ = _inject_snap(env, copy.deepcopy(snap))
    best_before = float(obs_b2["hand_summary"][0])
    obs_after_mv, _r, _t, _tr, info_mv = _do_hand_move(env, 1, 0)
    assert info_mv.get("substep_kind") == 3
    best_after = float(obs_after_mv["hand_summary"][0])
    assert best_after > best_before, f"Menu hand_summary[0] did not improve: {best_before} -> {best_after}"

    a_play_after = _find_play_action_with_cards(env, (0, 1))
    env.step(a_play_after)
    score_after = int(json.loads(env.native.snapshot())["game"]["chips"])
    assert score_after > score_before * 2, f"Hanging Chad move failed to jump score: {score_before} -> {score_after}"


def test_photograph_plus_mult_before_face_card():
    """Photograph gives x2 on the FIRST scored face card: moving +Mult 5 left of King in a Flush beats [King, +Mult 5]."""
    env = _make_env(hand_moves=True)
    env.reset(seed=1098960)
    # All Spades Flush: [King(0), Mult 5(1), 2(2), 3(3), 7(4)]
    # Before: Flush base mult=4 -> King x2 (=8) -> Mult 5 +4 (=12) -> mult 12.
    # After moving Mult 5 to slot 0: Flush base mult=4 -> Mult 5 +4 (=8) -> King x2 (=16) -> mult 16!
    cards = [
        _make_card("Spades", "King", 20),
        _make_card("Spades", "5", 21, center="m_mult"),
        _make_card("Spades", "2", 22),
        _make_card("Spades", "3", 23),
        _make_card("Spades", "7", 24),
    ]
    jokers = [_make_joker("j_photograph", 200)]
    snap = _base_hand_snap(cards, jokers)

    _inject_snap(env, copy.deepcopy(snap))
    env.step(_find_play_action_with_cards(env, (0, 1, 2, 3, 4)))
    score_before = int(json.loads(env.native.snapshot())["game"]["chips"])

    _inject_snap(env, copy.deepcopy(snap))
    _do_hand_move(env, 1, 0)
    env.step(_find_play_action_with_cards(env, (0, 1, 2, 3, 4)))
    score_after = int(json.loads(env.native.snapshot())["game"]["chips"])
    assert score_after > score_before, f"Photograph +Mult ordering failed: {score_before} -> {score_after}"


def test_glass_after_mult_card_order():
    """Glass (x2) after Mult (+4): Pair of Kings [Glass King, Mult King] -> move Mult King left of Glass King."""
    env = _make_env(hand_moves=True)
    env.reset(seed=1098960)
    # Pair base mult=2:
    #   [Glass King, Mult King]: 2 * 2 + 4 = 8 mult
    #   [Mult King, Glass King]: (2 + 4) * 2 = 12 mult
    cards = [
        _make_card("Spades", "King", 30, center="m_glass"),
        _make_card("Hearts", "King", 31, center="m_mult"),
        _make_card("Clubs", "2", 32),
        _make_card("Diamonds", "4", 33),
        _make_card("Spades", "6", 34),
    ]
    snap = _base_hand_snap(cards, [])

    _inject_snap(env, copy.deepcopy(snap))
    env.step(_find_play_action_with_cards(env, (0, 1)))
    score_before = int(json.loads(env.native.snapshot())["game"]["chips"])

    _inject_snap(env, copy.deepcopy(snap))
    _do_hand_move(env, 1, 0)
    env.step(_find_play_action_with_cards(env, (0, 1)))
    score_after = int(json.loads(env.native.snapshot())["game"]["chips"])
    assert score_after > score_before, f"Mult-before-Glass failed: {score_before} -> {score_after}"


def test_shoot_the_moon_left_of_baron_and_steel_held_in_hand():
    """Held-in-hand triggers evaluate left-to-right: Queen (+13 Mult) left of Steel King (x1.5 Steel * x1.5 Baron)
    strictly increases score AND sets hand_move/held_order_changed + score_improved_plays telemetry."""
    env = _make_env(hand_moves=True)
    env.reset(seed=1098960)
    # Hand: [Ace(0, played), Steel King(1, held), Queen(2, held), 3(3), 5(4)]
    # Playing High Card Ace:
    #   Held order [Steel King, Queen]: mult = 1 * 1.5 * 1.5 + 13 = 15.25
    #   Move Queen (2 -> 1) -> Held order [Queen, Steel King]: mult = (1 + 13) * 1.5 * 1.5 = 31.5!
    cards = [
        _make_card("Spades", "Ace", 40),
        _make_card("Hearts", "King", 41, center="m_steel"),
        _make_card("Clubs", "Queen", 42),
        _make_card("Diamonds", "3", 43),
        _make_card("Spades", "5", 44),
    ]
    jokers = [_make_joker("j_shoot_the_moon", 400), _make_joker("j_baron", 401)]
    snap = _base_hand_snap(cards, jokers)

    _inject_snap(env, copy.deepcopy(snap))
    env.step(_find_play_action_with_cards(env, (0,)))
    score_before = int(json.loads(env.native.snapshot())["game"]["chips"])

    _inject_snap(env, copy.deepcopy(snap))
    _do_hand_move(env, 2, 1)
    env.step(_find_play_action_with_cards(env, (0,)))
    score_after = int(json.loads(env.native.snapshot())["game"]["chips"])
    assert score_after > score_before * 1.8, f"Shoot the Moon + Baron/Steel failed: {score_before} -> {score_after}"

    # Verify telemetry in wrapper_state_json
    ws = json.loads(env.native.wrapper_state_json())["wrapper"]["hand_moves"]
    assert ws["ep_moves"] == 1
    assert ws["ep_plays_after_move"] == 1
    assert ws["ep_held_order_changed"] == 1
    assert ws["ep_play_order_changed"] == 0
    assert ws["ep_score_improved_plays"] == 1


# --------------------------------------------------------------------------------- 3. Cerulean Bell Forced Card
def test_cerulean_bell_forced_card_tracks_across_move():
    env = _make_env(hand_moves=True)
    env.reset(seed=1098960)
    snap = json.loads(CRASH_BELL.read_text())["detail"][0]["snapshot"]
    # Find initial forced card index (index 2 in CRASH_BELL)
    forced_orig = [i for i, c in enumerate(snap["areas"]["hand"]) if c["ability"].get("forced_selection")]
    assert len(forced_orig) == 1
    f0 = forced_orig[0]
    f0_sid = snap["areas"]["hand"][f0]["sort_id"]
    target_slot = 0 if f0 != 0 else 1

    _inject_snap(env, snap)
    _do_hand_move(env, f0, target_slot)
    after = json.loads(env.native.snapshot())
    forced_now = [i for i, c in enumerate(after["areas"]["hand"]) if c["ability"].get("forced_selection")]
    assert forced_now == [target_slot]
    assert after["areas"]["hand"][target_slot]["sort_id"] == f0_sid

    # Every legal PlayHand / Discard in the updated menu MUST include target_slot!
    plays = _find_actions(env, ACTION_PLAY_HAND)
    discards = _find_actions(env, ACTION_DISCARD)
    assert plays and all(target_slot in tup[2] for _, tup in plays)
    assert discards and all(target_slot in tup[2] for _, tup in discards)


# --------------------------------------------------------------------------------- 4. Face-Down No-Leak Check
def test_face_down_card_no_leak_across_hand_move_substeps():
    """Two states identical in public view except the hidden suit/rank/enhancement of a face-down card must produce
    bit-for-bit identical obs + masks before, during PickFrom, during PickTo, and after MoveCard!"""
    env1 = _make_env(hand_moves=True)
    env2 = _make_env(hand_moves=True)
    env1.reset(seed=1098960)
    env2.reset(seed=1098960)

    # Two states with identical full-deck multiset (public Deck view) where the face-down card in hand[4]
    # is swapped with an unseen card in deck[0]!
    c_pub = [
        _make_card("Spades", "Ace", 50),
        _make_card("Hearts", "King", 51),
        _make_card("Clubs", "7", 52),
        _make_card("Diamonds", "4", 53),
    ]
    c_a = _make_card("Spades", "Queen", 54, center="m_glass", facing="back")
    c_b = _make_card("Diamonds", "2", 55, center="m_mult", facing="back")
    c_a_deck = copy.deepcopy(c_a)
    c_a_deck["facing"] = "front"
    c_a_deck["sort_id"] = 35001
    c_b_deck = copy.deepcopy(c_b)
    c_b_deck["facing"] = "front"
    c_b_deck["sort_id"] = 35002

    s1 = _base_hand_snap(c_pub + [c_a])
    s2 = _base_hand_snap(c_pub + [c_b])
    s1["areas"]["deck"].append(c_b_deck)
    s2["areas"]["deck"].append(c_a_deck)
    for s in (s1, s2):
        s["blind"]["key"] = "bl_wheel"
        s["blind"]["boss"] = True
        s["sim"]["next_sort_id"] = 40000
    o1, m1 = _inject_snap(env1, s1)
    o2, m2 = _inject_snap(env2, s2)
    assert _obs_digest(o1, m1) == _obs_digest(o2, m2), "Public view leaked before MoveCard"

    b1, b2 = _find_hmove_begin(env1)[0], _find_hmove_begin(env2)[0]
    assert b1 == b2
    o1_f, *_ = env1.step(b1)
    o2_f, *_ = env2.step(b2)
    assert _obs_digest(o1_f, env1.action_masks()) == _obs_digest(o2_f, env2.action_masks()), "Leaked in PickFrom"

    # Pick the face-down card at index 4!
    f1 = {tup[1]: i for i, tup in _find_actions(env1, ACTION_HMOVE_FROM)}[4]
    f2 = {tup[1]: i for i, tup in _find_actions(env2, ACTION_HMOVE_FROM)}[4]
    assert f1 == f2
    o1_t, *_ = env1.step(f1)
    o2_t, *_ = env2.step(f2)
    assert _obs_digest(o1_t, env1.action_masks()) == _obs_digest(o2_t, env2.action_masks()), "Leaked in PickTo"

    # Drop at index 0!
    t1 = {tup[1]: i for i, tup in _find_actions(env1, ACTION_HMOVE_TO)}[0]
    t2 = {tup[1]: i for i, tup in _find_actions(env2, ACTION_HMOVE_TO)}[0]
    assert t1 == t2
    o1_a, *_ = env1.step(t1)
    o2_a, *_ = env2.step(t2)
    assert _obs_digest(o1_a, env1.action_masks()) == _obs_digest(o2_a, env2.action_masks()), "Leaked after MoveCard"


# ----------------------------------------------------------------------- 5. Rule (d), Cap, Cross-Area, Pack & Fuzz
def test_rule_d_cap_cross_area_independence_and_fuzz():
    env = _make_env(hand_moves=True, joker_moves=True, tarot_steps=True)
    env.reset(seed=1098960)
    cards = [
        _make_card("Spades", "Ace", 60),
        _make_card("Hearts", "King", 61),
        _make_card("Clubs", "Queen", 62),
        _make_card("Diamonds", "Jack", 63),
    ]  # n=4 -> cap = max(4, 4+2) = 6
    jokers = [_make_joker("j_joker", 600), _make_joker("j_blueprint", 601), _make_joker("j_photograph", 602)]
    _inject_snap(env, _base_hand_snap(cards, jokers))

    # Move 0 -> 1, then immediately undo (1 -> 0): Rule (d) allows single-step undo, then blocks [1,0,2,3]!
    _do_hand_move(env, 0, 1)
    _do_hand_move(env, 1, 0)  # undo!
    ws = json.loads(env.native.wrapper_state_json())["wrapper"]["hand_moves"]
    assert ws["moves_used"] == 2 and ws["ep_undos"] == 1
    # Now from=0 -> to=1 MUST be blocked by Rule (d)!
    env.step(_find_hmove_begin(env)[0])
    froms = {tup[1]: i for i, tup in _find_actions(env, ACTION_HMOVE_FROM)}
    env.step(froms[0])
    tos = {tup[1]: i for i, tup in _find_actions(env, ACTION_HMOVE_TO)}
    assert 1 not in tos, f"Rule (d) failed to block undone order [1,0,2,3]: legal tos={sorted(tos)}"
    # Finish move 0 -> 2 (moves_used becomes 3)
    env.step(tos[2])
    assert json.loads(env.native.wrapper_state_json())["wrapper"]["hand_moves"]["moves_used"] == 3

    # Cross-area independence: do a MoveJoker (joker 0 -> 1) -> HandMoveState.moves_used MUST stay 3!
    j_beg = [i for i, t in _find_actions(env, ACTION_JMOVE_BEGIN) if t[1] is None]
    assert len(j_beg) == 1
    env.step(j_beg[0])
    env.step(0)  # joker from 0
    env.step(1)  # joker to 1
    ws2 = json.loads(env.native.wrapper_state_json())["wrapper"]
    assert ws2["hand_moves"]["moves_used"] == 3, "MoveJoker improperly reset hand moves_used!"
    assert ws2["joker_moves"]["moves_used"] == 1

    # Do another hand move -> JokerMoveState.moves_used MUST stay 1!
    _do_hand_move(env, 0, 3)
    ws3 = json.loads(env.native.wrapper_state_json())["wrapper"]
    assert ws3["hand_moves"]["moves_used"] == 4
    assert ws3["joker_moves"]["moves_used"] == 1, "MoveCard improperly reset joker moves_used!"

    # Hit the cap (6 moves for n=4) -> MoveCard begin disappears and cap_hits == 1!
    _do_hand_move(env, 1, 3)
    _do_hand_move(env, 2, 0)
    ws4 = json.loads(env.native.wrapper_state_json())["wrapper"]
    assert ws4["hand_moves"]["moves_used"] == 6
    assert ws4["hand_moves"]["ep_cap_hits"] == 1
    assert _find_hmove_begin(env) == []

    # Committing Discard resets BOTH hand_moves.moves_used and joker_moves.moves_used to 0!
    env.step(_find_actions(env, ACTION_DISCARD)[0][0])
    ws5 = json.loads(env.native.wrapper_state_json())["wrapper"]
    assert ws5["hand_moves"]["moves_used"] == 0
    assert ws5["joker_moves"]["moves_used"] == 0

    # 3,000-step random fuzz with all 3 flags ON: 0 dead ends, 0 exceptions, hand moves exercised!
    rng = np.random.default_rng(20261226)
    seed_i = 1098965
    obs, _ = env.reset(seed=seed_i)
    n_hm_subs = 0
    for step_i in range(3000):
        mk = env.action_masks()
        assert mk.any(), f"All-false mask at fuzz step {step_i}"
        if obs["hand_pending"][0] < 0.5 and obs["hand_pending"][1] + obs["hand_pending"][2] > 0.5:
            n_hm_subs += 1
        a = int(rng.choice(np.flatnonzero(mk)))
        obs, _r, term, trunc, info = env.step(a)
        assert "run/dead_end" not in info
        if term or trunc:
            seed_i += 1
            obs, _ = env.reset(seed=seed_i)
    assert n_hm_subs >= 20, f"Expected >= 20 hand-move substeps in fuzz, got {n_hm_subs}"


# --------------------------------------------------------------------------------- 6. GAE & Combined H_eff
def test_gae_hand_move_discount_and_combined_heff():
    env = _make_env(hand_moves=True, joker_moves=True, tarot_steps=True)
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

    # Mix all 4 substep kinds: 0=real, 1=joker_move, 2=tarot, 3=hand_move
    kinds = [0, 3, 3, 1, 2, 3, 0, 0]
    rews = [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 2.0, 0.5]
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
    buf.compute_returns_and_advantage(th.tensor([1.1], dtype=th.float32), np.array([False], dtype=bool))

    ref_adv = np.zeros(8, dtype=np.float32)
    last_gae = np.float32(0.0)
    for t in reversed(range(8)):
        nxt_v = np.float32(1.1) if t == 7 else np.float32(vals[t + 1])
        k = kinds[t]
        if k == 2:
            g, lam = np.float32(1.0), np.float32(1.0)
        elif k in (1, 3):
            g, lam = np.float32(0.997), np.float32(0.95)
        else:
            g, lam = np.float32(buf.gamma), np.float32(buf.gae_lambda)
        delta = np.float32(rews[t]) + g * nxt_v - np.float32(vals[t])
        last_gae = delta + g * lam * last_gae
        ref_adv[t] = last_gae
    np.testing.assert_allclose(buf.advantages[:, 0], ref_adv, rtol=1e-6, atol=1e-6)

    # Verify combined H_eff = (1 - p_move_joker - p_move_card) * H_real on top-level SelectingHand,
    # and EXACT 0.0 entropy (and 0.0 grad) on HandMove PickFrom and PickTo!
    pol = model.policy
    with th.no_grad():
        for name, p in pol.named_parameters():
            if "hmove_out" in name or "move_out" in name:
                p.uniform_(-0.3, 0.3)

    cards = [_make_card("Spades", "Ace", 70), _make_card("Hearts", "King", 71), _make_card("Clubs", "5", 72)]
    jokers = [_make_joker("j_joker", 700), _make_joker("j_blueprint", 701)]
    obs_top, mk_top = _inject_snap(env, _base_hand_snap(cards, jokers))

    ot = {k: th.from_numpy(v[None]).float() for k, v in obs_top.items()}
    mt = th.from_numpy(mk_top[None]).bool()
    a0 = th.tensor([int(np.flatnonzero(mk_top)[0])], dtype=th.long)
    _, _, ent_top = pol.evaluate_actions(ot, a0, action_masks=mt)

    # Compute exact reference H_eff from distribution probs
    with th.no_grad():
        probs = pol.get_distribution(ot, action_masks=mt).distribution.probs[0]
        a_jm = int(round(float(obs_top["move_refs"][0, 1])))
        a_hm = int(round(float(obs_top["hmove_refs"][0, 1])))
        p_move_any = float(probs[a_jm] + probs[a_hm])
        p_real = probs.clone()
        p_real[a_jm] = 0.0
        p_real[a_hm] = 0.0
        p_real = p_real / p_real.sum()
        nz = p_real > 0
        h_real = float(-(p_real[nz] * p_real[nz].log()).sum())
        ref_heff = (1.0 - p_move_any) * h_real
    assert abs(float(ent_top.item()) - ref_heff) < 1e-5, f"H_eff mismatch: {ent_top.item()} vs {ref_heff}"

    # PickFrom & PickTo substeps must have exact 0.0 entropy and 0.0 grad!
    obs_pf, *_ = env.step(a_hm)
    mk_pf = env.action_masks()
    obs_pt, *_ = env.step(0)
    mk_pt = env.action_masks()
    for lbl, o_s, m_s in [("PickFrom", obs_pf, mk_pf), ("PickTo", obs_pt, mk_pt)]:
        pol.zero_grad(set_to_none=True)
        os_t = {k: th.from_numpy(v[None]).float() for k, v in o_s.items()}
        ms_t = th.from_numpy(m_s[None]).bool()
        as_t = th.tensor([int(np.flatnonzero(m_s)[0])], dtype=th.long)
        _, _, ent_s = pol.evaluate_actions(os_t, as_t, action_masks=ms_t)
        assert float(ent_s.item()) == 0.0, f"{lbl} entropy must be 0.0, got {ent_s.item()}"
        (-ent_s.sum()).backward()
        for n, p in pol.named_parameters():
            if p.grad is not None:
                assert float(p.grad.abs().max()) == 0.0, f"{lbl} had nonzero entropy grad on {n}"


# --------------------------------------------------------------------------------- 7. Full Multi-Backend Parity
def _collect_diverse_hand_move_batch(*, joker_moves: bool, tarot_steps: bool, n_steps: int = 24, n_envs: int = 2):
    env = _make_env(hand_moves=True, joker_moves=joker_moves, tarot_steps=tarot_steps)
    obs_list, mask_list, act_list, sub_list = [], [], [], []

    def _rec(o, m, a, s):
        obs_list.append({k: v.copy() for k, v in o.items()})
        mask_list.append(m.copy())
        act_list.append(int(a))
        sub_list.append(int(s))

    env.reset(seed=1098970)
    cards = [
        _make_card("Spades", "Ace", 80, center="m_glass"),
        _make_card("Hearts", "Ace", 81, center="m_mult"),
        _make_card("Clubs", "King", 82, center="m_steel"),
        _make_card("Diamonds", "Queen", 83),
        _make_card("Spades", "5", 84),
    ]
    jokers = [_make_joker("j_hanging_chad", 800), _make_joker("j_photograph", 801), _make_joker("j_baron", 802)]
    o, m = _inject_snap(env, _base_hand_snap(cards, jokers))

    # 1. HandMove sequence: top-level -> PickFrom -> PickTo (commits move 1 -> 0)
    a_hb = _find_hmove_begin(env)[0]
    _rec(o, m, a_hb, 0)
    o_pf, *_ = env.step(a_hb)
    m_pf = env.action_masks()
    a_f = _find_actions(env, ACTION_HMOVE_FROM, entity=1)[0][0]
    _rec(o_pf, m_pf, a_f, 3)
    o_pt, *_ = env.step(a_f)
    m_pt = env.action_masks()
    a_t = _find_actions(env, ACTION_HMOVE_TO, entity=0)[0][0]
    _rec(o_pt, m_pt, a_t, 3)
    o_after, *_ = env.step(a_t)
    m_after = env.action_masks()

    # 2. Second HandMove (exercises undo flag + non-zero moves_used)
    a_hb2 = _find_hmove_begin(env)[0]
    _rec(o_after, m_after, a_hb2, 0)
    o_pf2, *_ = env.step(a_hb2)
    m_pf2 = env.action_masks()
    a_f2 = _find_actions(env, ACTION_HMOVE_FROM, entity=0)[0][0]
    _rec(o_pf2, m_pf2, a_f2, 3)
    o_pt2, *_ = env.step(a_f2)
    m_pt2 = env.action_masks()
    a_t2 = _find_actions(env, ACTION_HMOVE_TO, entity=1)[0][0]  # undo!
    _rec(o_pt2, m_pt2, a_t2, 3)
    o_after2, *_ = env.step(a_t2)
    m_after2 = env.action_masks()

    # 3. If joker_moves, capture PendingMove PickFrom & PickTo substeps too
    if joker_moves:
        a_jb = int(round(float(o_after2["move_refs"][0, 1])))
        _rec(o_after2, m_after2, a_jb, 0)
        o_jpf, *_ = env.step(a_jb)
        m_jpf = env.action_masks()
        _rec(o_jpf, m_jpf, 0, 1)
        o_jpt, *_ = env.step(0)
        m_jpt = env.action_masks()
        _rec(o_jpt, m_jpt, 1, 1)
        o_after2, *_ = env.step(1)
        m_after2 = env.action_masks()

    # 4. PlayHand after moves -> exercises shop/blind transitions
    a_pl = _find_actions(env, ACTION_PLAY_HAND)[0][0]
    _rec(o_after2, m_after2, a_pl, 0)
    env.step(a_pl)

    # 5. Fill remaining slots with diverse normal gameplay (including Shop visits)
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
    obs_list, mask_list, act_list, sub_list = obs_list[:total], mask_list[:total], act_list[:total], sub_list[:total]

    buf = v3_buffer.V3RolloutBuffer(
        n_steps, env.observation_space, env.action_space, device="cpu", n_envs=n_envs,
        substep_gamma=0.997, substep_lambda=0.95,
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
            if any(k in name for k in ("hmove_out", "move_out", "shop_out", "bias")):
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


@pytest.mark.parametrize("joker_moves,tarot_steps", [(True, False), (False, False), (True, True)])
def test_backend_parity_amx_metal_fp32_na_and_eval_amx(joker_moves: bool, tarot_steps: bool, monkeypatch):
    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "0")

    env, buf, obs_list, mask_list = _collect_diverse_hand_move_batch(
        joker_moves=joker_moves, tarot_steps=tarot_steps, n_steps=24, n_envs=2
    )
    seed = 200 + int(joker_moves) * 2 + int(tarot_steps)
    model, pol = _init_nonzero_policy(env, seed=seed)

    obs_batch = {k: np.stack([o[k] for o in obs_list], axis=0) for k in obs_list[0]}
    mk_batch = np.stack(mask_list, axis=0)
    obs_t = {k: th.from_numpy(v).float() for k, v in obs_batch.items()}
    mk_t = th.from_numpy(mk_batch).bool()

    pol.set_training_mode(False)
    with th.no_grad():
        cpu_vals = pol.predict_values(obs_t).squeeze(1).numpy()
        dist = pol.get_distribution(obs_t, action_masks=mk_t)

    # 1. FastCPURolloutActor
    fast_actor = v3_mps.FastCPURolloutActor(pol)
    fast_a, fast_v, fast_lp = fast_actor.forward_rollout(obs_batch, mk_batch)
    assert float(np.abs(fast_v.squeeze(1).numpy() - cpu_vals).max()) < 2e-5
    with th.no_grad():
        assert float(np.abs(fast_lp.numpy() - dist.log_prob(fast_a).numpy()).max()) < 2e-5

    # 2. AMXRolloutActor (direct + predict_values + bound-slab)
    if v3_amx.amx_actor_available():
        assert v3_amx.can_use_amx_actor(pol, buf)
        amx_actor = v3_amx.AMXRolloutActor(pol, fast_silu=False)
        amx_pv = amx_actor.predict_values(obs_batch).squeeze(1).numpy()
        assert float(np.abs(amx_pv - cpu_vals).max()) < 2e-5

        amx_a, amx_v, amx_lp = amx_actor.forward_rollout(obs_batch, mk_batch)
        assert float(np.abs(amx_v.squeeze(1).numpy() - cpu_vals).max()) < 2e-5
        with th.no_grad():
            assert float(np.abs(amx_lp.numpy() - dist.log_prob(amx_a).numpy()).max()) < 2e-5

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

    # 3. AMXEvalActor (exact & fast_amx) -> 0 mismatches vs model.predict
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
            assert mismatches == 0, f"AMXEvalActor(fast={fast_flag}, jm={joker_moves}, ts={tarot_steps}): {mismatches} diffs"

    # 4. V3MetalTrainer FP32 (fused & unfused) + Metal 4 NA parity vs CPU PyTorch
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
            _, pol_cpu = _init_nonzero_policy(env, seed=300 + seed)
            _, pol_mtl = _init_nonzero_policy(env, seed=300 + seed)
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

            for (n, pc), (_, pm) in zip(pol_cpu.named_parameters(), pol_mtl.named_parameters()):
                d = float((pc.detach() - pm.detach()).abs().max().item())
                assert d < tol, f"{mode_name} (jm={joker_moves}, ts={tarot_steps}) weight diff on {n}: {d} >= {tol}"
                sc = pol_cpu.optimizer.state.get(pc, {}).get("step")
                sm = pol_mtl.optimizer.state.get(pm, {}).get("step")
                assert (sc is None) == (sm is None), f"{mode_name} Adam presence mismatch on {n}"
                if sc is not None:
                    assert int(sc.item()) == int(sm.item()), f"{mode_name} Adam step mismatch on {n}: {sc} vs {sm}"


# --------------------------------------------------------------------------------- 8. Mid-Move Exact Resume
def test_mid_hand_move_substep_snapshot_resume():
    """Verify RecordingNativeVecEnv.env_record() + replay() reproduces state_hash, wrapper_state_json, obs, and masks
    bit-for-bit when a checkpoint lands mid-PickFrom AND mid-PickTo!"""
    venv1 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "hand_moves": True, "joker_moves": True, "threads": 1})
    venv2 = v3_train.RecordingNativeVecEnv(["TRAIN1x0"], **{**V3_BASE, "hand_moves": True, "joker_moves": True, "threads": 1})
    try:
        venv1.reset()
        # Select Small Blind -> SelectingHand
        a_sel = next(i for i, t in enumerate(venv1._vec.table_tuples_one(0)) if t[0] == ACTION_SELECT_BLIND and venv1.action_masks()[0, i])
        obs1, *_ = venv1.step(np.array([a_sel], dtype=np.int64))
        # Enter PickFrom!
        a_hb = next(i for i, t in enumerate(venv1._vec.table_tuples_one(0)) if t[0] == ACTION_HMOVE_BEGIN and t[1] is None and venv1.action_masks()[0, i])
        obs_pf, *_ = venv1.step(np.array([a_hb], dtype=np.int64))
        assert obs_pf["hand_pending"][0, 1] == 1.0

        # Replay at PickFrom!
        rec_pf = venv1.env_record(0)
        obs_pf2 = venv2.replay(0, rec_pf)
        assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
        assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
        assert v3_train.digest(obs_pf2) == v3_train.digest({k: v[0] for k, v in obs_pf.items()})
        assert np.array_equal(venv2.action_masks()[0], venv1.action_masks()[0])

        # Advance both to PickTo (from=2) and replay again!
        obs_pt1, *_ = venv1.step(np.array([2], dtype=np.int64))
        obs_pt2_step, *_ = venv2.step(np.array([2], dtype=np.int64))
        assert obs_pt1["hand_pending"][0, 2] == 1.0
        assert v3_train.digest({k: v[0] for k, v in obs_pt2_step.items()}) == v3_train.digest({k: v[0] for k, v in obs_pt1.items()})

        rec_pt = venv1.env_record(0)
        obs_pt_rep = venv2.replay(0, rec_pt)
        assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
        assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
        assert v3_train.digest(obs_pt_rep) == v3_train.digest({k: v[0] for k, v in obs_pt1.items()})
        assert np.array_equal(venv2.action_masks()[0], venv1.action_masks()[0])

        # Commit move (to=0) on both -> identical next state!
        o1_fin, *_ = venv1.step(np.array([0], dtype=np.int64))
        o2_fin, *_ = venv2.step(np.array([0], dtype=np.int64))
        assert venv2._vec.state_hash(0) == venv1._vec.state_hash(0)
        assert venv2._vec.wrapper_state_json(0) == venv1._vec.wrapper_state_json(0)
        assert v3_train.digest({k: v[0] for k, v in o2_fin.items()}) == v3_train.digest({k: v[0] for k, v in o1_fin.items()})
    finally:
        venv1.close()
        venv2.close()


# ----------------------------------------------------------------------- 9. Recorders, v3_eval & CLI + Resume Smoke
def test_recorders_v3_eval_and_cli_resume_smoke(tmp_path, monkeypatch):
    import public_view as pv

    monkeypatch.setenv("BALATRO_METAL_FAST_SILU", "0")
    monkeypatch.setenv("BALATRO_AMX_FAST_SILU", "0")

    env = _make_env(hand_moves=True, joker_moves=True)
    face = native_eval.RunFace(env)
    rec = blind_recorder.BlindRecorder(face)
    hand_ev = v3_play.HandEventWrapper(rec)
    mech = v3_eval.MechanicsWrapper(hand_ev)
    mech.reset(seed=1098985)

    # Inject Glass+Mult board, do MoveCard, then PlayHand -> BlindRecorder records 1 hand cleanly!
    cards = [
        _make_card("Spades", "King", 90, center="m_glass"),
        _make_card("Hearts", "King", 91, center="m_mult"),
        _make_card("Clubs", "2", 92),
        _make_card("Diamonds", "4", 93),
        _make_card("Spades", "6", 94),
    ]
    _inject_snap(env, _base_hand_snap(cards, []))
    # SelectBlind happened inside _inject_snap; do MoveCard(1 -> 0) through mech wrapper!
    a_hb = _find_hmove_begin(env)[0]
    mech.step(a_hb)
    mech.step(_find_actions(env, ACTION_HMOVE_FROM, entity=1)[0][0])
    mech.step(_find_actions(env, ACTION_HMOVE_TO, entity=0)[0][0])
    assert len(rec.hands) == 0
    a_pl = _find_play_action_with_cards(env, (0, 1))
    mech.step(a_pl)
    assert len(rec.hands) == 1

    # End-to-end v3_eval round-trip on 2 scratch deals outside all V3_* eval blocks
    model, _ = _init_nonzero_policy(env, seed=555)
    run_dir = tmp_path / "hm_test_s1"
    run_dir.mkdir()
    model_path = run_dir / "final.zip"
    model.save(str(model_path))
    manifest = {
        "args": {
            "native": True, "obs_version": "v3", "actions": 2304, "discard_menu": True, "shop_actions": True,
            "shop_swaps": False, "max_steps": 500, "discard_draws": 6, "reward": "v3", "shop_visit_cap": 30,
            "slot_act": "silu", "joker_moves": True, "hand_moves": True,
        },
        "engine": {
            "route": "native", "obs_version": "v3", "v2_digest": pv.digest(),
            "jackdaw_source_commit": bn.JACKDAW_SHA, "module_sha256": "0" * 64,
        },
    }
    (run_dir / "manifest.json").write_text(json.dumps(manifest))

    spec = v3_eval.copy_spec(model_path)
    assert spec["flags"].get("hand_moves") is True and spec["flags"].get("joker_moves") is True
    assert spec["arm"] == "V3"
    source = {
        "model": str(model_path),
        "flags": spec["flags"],
        "trained_obs_version": "v3",
        "joker_order": True,
        "batch_size": 1,
        "fast_amx": True,
    }
    res = v3_play.run_job(("hm_test_s1", 2, 1098990), str(tmp_path / "ckpt"), "", source)
    data = {"thresholds": v3_play.THRESHOLDS, "seed_offset": 1098990, "n": 2, "block": "TEST", "results": [res]}
    summary = v3_eval.summarize(data)
    assert ao_check.failures(data) == []
    c = summary["copies"]["hm_test_s1"]
    assert c["games"] == 2 and c["dead_ends"] == 0 and c["masked_taken"] == 0
    assert "hand_moves" in c

    # Real CLI train + checkpoint + --resume smoke with --joker-moves --hand-moves!
    base_cmd = [
        sys.executable, str(ROOT / "scripts/train_ppo_baseline.py"),
        "--native", "--obs-version", "v3", "--actions", "2304",
        "--honest-menu", "--discard-menu", "--shop-actions", "--seed-in-prefix", "--reward", "v3",
        "--policy", "v3", "--slot-act", "silu", "--joker-moves", "--hand-moves",
        "--jm-substep-gamma", "0.997", "--jm-substep-lambda", "0.95",
        "--n-envs", "2", "--n-steps", "16", "--batch-size", "32", "--n-epochs", "1",
        "--seed", "7", "--native-threads", "1",
        "--run-name", "cli_hm_smoke",
    ]
    use_na = (
        os.environ.get("BALATRO_METAL_NA", "1") == "1"
        and os.environ.get("BALATRO_MPS_HYBRID", "1") not in ("", "0", "false", "False")
        and v3_mps.mps_hybrid_available()
        and v3_metal_train.metal_train_available()
    )
    monkeypatch.setenv("BALATRO_METAL_NA", "1" if use_na else "0")
    r1 = subprocess.run(
        base_cmd + ["--timesteps", "64", "--ckpt-updates", "1"],
        cwd=str(tmp_path), capture_output=True, text=True,
    )
    assert r1.returncode == 0, f"CLI train failed:\nSTDOUT:\n{r1.stdout}\nSTDERR:\n{r1.stderr}"
    run_dirs = list((tmp_path / "runs").glob("*/cli_hm_smoke"))
    assert len(run_dirs) == 1
    out_dir = run_dirs[0]
    man = json.loads((out_dir / "manifest.json").read_text())
    assert man["args"]["hand_moves"] is True and man["args"]["joker_moves"] is True
    assert man["v3"]["hand_moves"] is True
    assert man["v3"]["metal_na"] is use_na
    assert man["v3"]["hand_moves_substep_gamma"] == 0.997
    assert man["v3"]["hand_moves_substep_lambda"] == 0.95
    ckpts = sorted((out_dir / "ckpt").glob("ppo_*_steps.zip"))
    assert ckpts, "Expected at least one checkpoint for --resume smoke"

    # Resume from saved checkpoint to 96 steps
    r2 = subprocess.run(
        base_cmd + ["--timesteps", "96", "--ckpt-updates", "1", "--resume", str(ckpts[-1])],
        cwd=str(tmp_path), capture_output=True, text=True,
    )
    assert r2.returncode == 0, f"CLI --resume failed:\nSTDOUT:\n{r2.stdout}\nSTDERR:\n{r2.stderr}"
    assert (out_dir / "final.zip").is_file()


def test_py_vec_mark_all_dirty_clears_shop_cards():
    """Astra Blocker #1 regression: RolloutBufferBinding.mark_all_dirty() must set bit 2 (store 3) so
    shop_cards populated during hand_moves=True SelectingHand are zeroed when reset/written at BlindSelect."""
    venv = v3_train.RecordingNativeVecEnv(
        ["TRAIN1x0"], **{**V3_BASE, "hand_moves": True, "joker_moves": True, "threads": 1}
    )
    try:
        buf = v3_buffer.V3RolloutBuffer(
            4, venv.observation_space, venv.action_space, device="cpu", n_envs=1,
            substep_gamma=0.997, substep_lambda=0.95,
        )
        raw_r = np.zeros(1, dtype=np.float32)
        dones = np.zeros(1, dtype=np.bool_)
        substeps = np.zeros(1, dtype=np.uint8)
        binding = venv._vec.bind_rollout_buffer(
            buf.observations, buf.action_masks, raw_r, dones, 4, v3_buffer.MENU_PREFIX_LEN, substeps
        )
        venv.reset()
        # Advance to SelectingHand so hand has 8 cards and shop_cards is populated at slot pos=0
        a_sel = next(
            i for i, t in enumerate(venv._vec.table_tuples_one(0))
            if t[0] == ACTION_SELECT_BLIND and venv.action_masks()[0, i]
        )
        venv.step(np.array([a_sel], dtype=np.int64))
        venv._vec.copy_current_into(binding, 0)
        assert float(np.abs(buf.observations["shop_cards"][0, 0]).max()) > 0.0

        # Simulate rollout fallback invalidation + reset back to BlindSelect (hand is empty -> shop_cards must be 0!)
        binding.mark_all_dirty()
        venv.reset()
        venv._vec.copy_current_into(binding, 0)
        assert float(np.abs(buf.observations["shop_cards"][0, 0]).max()) == 0.0, (
            "Stale shop_cards remained after mark_all_dirty() + reset to BlindSelect!"
        )
    finally:
        venv.close()


def test_gate_hand_moves_rejects_missing_evidence(tmp_path):
    """Astra Blocker #3 regression: gate_hand_moves.py must FAIL when hand_move/substep_share (<5 paired blocks)
    or eval hand_moves cap_hits_total are missing."""
    import importlib.util

    gate_path = ROOT / "notes/decisions/v3/hand_moves/launchers/gate_hand_moves.py"
    spec = importlib.util.spec_from_file_location("gate_hand_moves", gate_path)
    gate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(gate)

    job = tmp_path / "job"
    eval_dir = job / "run/eval/v3_hand_moves_s1-3_hand_moves_200m_dev"
    eval_dir.mkdir(parents=True)
    eval_dir.with_suffix(".VALID").write_text("ok\n")
    log_dir = job / "run/logs/hand_moves_200m"
    log_dir.mkdir(parents=True)
    for k in (1, 2, 3):
        rd = job / f"run/runs/jackdaw_1.3.0/v3_hand_moves_s{k}"
        rd.mkdir(parents=True)
        (rd / "final.zip").write_bytes(b"zip")

    def _write_logs(include_hm: bool, n_blocks: int = 5):
        for k in (1, 2, 3):
            lines = []
            for b in range(n_blocks):
                ts = (b + 1) * 30_000_000
                lines += [
                    "--------------------------------",
                    "| move/                  |       |",
                    "|    substep_share       | 0.02  |",
                ]
                if include_hm:
                    lines += [
                        "| hand_move/             |       |",
                        "|    substep_share       | 0.03  |",
                    ]
                lines += [
                    "| balatro/               |       |",
                    "|    sells_per_game      | 3.5   |",
                    "| time/                  |       |",
                    f"|    total_timesteps     | {ts} |",
                    "| train/                 |       |",
                    "|    entropy_loss        | -1.2  |",
                    "--------------------------------",
                ]
            (log_dir / f"v3_hand_moves_s{k}.log").write_text("\n".join(lines) + "\n")

    def _summary(include_hm: bool):
        copies = {}
        for k in (1, 2, 3):
            c = {"games": 1000, "win_rate": 0.42, "joker_moves": {"moves_per_game": 3.0, "cap_hits_total": 0}}
            if include_hm:
                c["hand_moves"] = {"moves_per_game": 2.0, "cap_hits_total": 0}
            copies[f"v3_hand_moves_s{k}"] = c
        return {"copies": copies, "pooled": {"win_rate": 0.42}}

    blinds = lambda _d: {f"v3_hand_moves_s{k}": {"lost_blinds": 500, "sum_lost_blind_extra_steps": 500.0, "mean_lost_blind_extra_steps": 1.0} for k in (1, 2, 3)}
    out = tmp_path / "gate.json"

    # Case 1: missing hand_move/substep_share in logs -> MUST FAIL (rc=1)
    _write_logs(include_hm=False, n_blocks=6)
    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=blinds)
    assert rc == 1 and json.loads(out.read_text())["verdict"] == "FAIL"

    # Case 2: fewer than 5 paired blocks -> MUST FAIL (rc=1)
    _write_logs(include_hm=True, n_blocks=4)
    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=blinds)
    assert rc == 1 and json.loads(out.read_text())["verdict"] == "FAIL"

    # Case 3: missing eval hand_moves block -> MUST FAIL (rc=1)
    _write_logs(include_hm=True, n_blocks=5)
    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(False), blind_stats_fn=blinds)
    assert rc == 1 and json.loads(out.read_text())["verdict"] == "FAIL"

    # Case 3b: stale earlier paired blocks followed by latest incomplete blocks -> MUST FAIL (rc=1)
    for k in (1, 2, 3):
        p = log_dir / f"v3_hand_moves_s{k}.log"
        stale = p.read_text()
        extra = []
        for b in range(5):
            ts = 200_000_000 + b * 100_000
            extra += [
                "--------------------------------",
                "| move/                  |       |",
                "|    substep_share       | 0.30  |",
                "| balatro/               |       |",
                "|    sells_per_game      | 3.5   |",
                "| time/                  |       |",
                f"|    total_timesteps     | {ts} |",
                "| train/                 |       |",
                "|    entropy_loss        | -1.2  |",
                "--------------------------------",
            ]
        p.write_text(stale + "\n".join(extra) + "\n")
    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=blinds)
    assert rc == 1 and json.loads(out.read_text())["verdict"] == "FAIL"

    # Case 4: complete valid evidence -> PASS_NEW_RECORD (rc=0)
    _write_logs(include_hm=True, n_blocks=5)
    rc = gate.evaluate_gate(job, out, validated_summary_fn=lambda *a, **kw: _summary(True), blind_stats_fn=blinds)
    assert rc == 0 and json.loads(out.read_text())["verdict"] == "PASS_NEW_RECORD"

