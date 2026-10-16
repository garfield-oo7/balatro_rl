"""run07's observation: the hand summary and scored menu computed only from what a player can know
(notes/decisions/run07_honest_observation.tsv). `HandSummaryWrapper(env, scored_menu=True,
honest=True)` uses this module; the legacy observation (run05r, run06) is untouched.

Three differences from hand_features' legacy pass:

1. Random effects as bounds. Every play is scored twice by pure_score's `Scorer.bounds`: the
   lowest and the highest total the real play can produce (Lucky cards, Misprint, Bloodstone,
   Space Joker, under any Oops! All 6s). The game's own rng is never read.
2. The state as the engine sees it when it scores. The engine lowers hands_left before scoring
   (jackdaw game.py:632), so Acrobat and Dusk see the play's own count, and The Tooth takes $1
   per played card before scoring (game.py _press_play), which Bootstraps reads; the legacy
   view did neither. (Found by scripts/bounds_field_check.py on run06's games.)
3. Face-down cards hidden. The Wheel, The House, The Mark and The Fish draw cards face down.
   The player view is the state with those cards taken out of the hand: they are not scored,
   not held for held-card effects, and not counted in the deck tallies. Combos containing one get
   no score and are flagged in obs["menu_hidden"]; the real game still scores them when played.
   (A careful player can deduce the hidden cards as a set from the deck view; this view is
   stricter than that, by choice.) tests/test_honest_view.py's swap test changes a hidden card's
   rank, suit, enhancement, edition and seal and requires an identical observation.
   jackdaw's own encoder blanks a face-down card's row but detects the best poker hand over the
   whole hand, face-down cards included, so the hidden card leaked through the other cards'
   "in the best hand" flag (hand_card[:, 13]) and the global context's hand features
   ([211:235]: hand types present, base score, draws, outs, urgency). `hide_in_base_obs`
   recomputes those from the face-up cards when any card is face down (an upstream bug).

Hand summary, 61 numbers: [0:46] the legacy layout (hand_features docstring) from the LOWER
bound over the face-up cards; [46] best upper-bound score / need (0..3); [47] 1 if that clears;
[48:60] best upper-bound score per hand type / need; [60] face-down cards in hand / 8.
Menus (500 each): "menu" lower bound / need, "menu_high" upper bound / need, "menu_hidden" 1 for
PlayHand slots whose combo contains a face-down card.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from hand_features import (HAND_TYPES, MENU_SIZE, N_FEATURES, PLAY_HAND_TYPE, PLAYING_PHASE, compute_features,
                           structural_combos)
from pure_score import Scorer, scoring_view

N_HONEST = N_FEATURES + 15


def is_hidden(card) -> bool:
    return getattr(card, "facing", "front") == "back"


def player_view(raw: dict[str, Any]) -> tuple[dict[str, Any], list[int]]:
    """(a shallow copy of the state without the face-down hand cards, hand indices of the face-up
    cards in order)."""
    hand = raw.get("hand") or []
    visible = [i for i, c in enumerate(hand) if not is_hidden(c)]
    view = dict(raw)
    view["hand"] = [hand[i] for i in visible]
    return view, visible


GLOBAL_HAND_FEATURES = slice(211, 235)     # jackdaw observation.py:269-283, computed from the hand


def hide_in_base_obs(obs: dict, raw: dict[str, Any]) -> dict:
    """jackdaw's observation with its hand-detection features recomputed over the face-up cards."""
    hand = raw.get("hand") or []
    if not any(map(is_hidden, hand)):
        return obs
    from jackdaw.env.observation import _compute_hand_analysis, encode_global_context, encode_playing_cards_batch
    view, _ = player_view(raw)
    analysis = _compute_hand_analysis(view["hand"], raw.get("jokers", []), raw.get("hand_levels"))
    g = np.array(obs["global"], dtype=np.float32, copy=True)
    g[GLOBAL_HAND_FEATURES] = encode_global_context(view, hand_analysis=analysis)[GLOBAL_HAND_FEATURES]
    rows = np.array(encode_playing_cards_batch(hand, raw, hand_analysis=analysis), dtype=np.float32, copy=True)
    hc = np.array(obs["hand_card"], dtype=np.float32, copy=True)
    n = min(len(rows), hc.shape[0])
    hc[:n] = rows[:n]
    obs["global"], obs["hand_card"] = g, hc
    return obs


def honest_scoring_view(view: dict[str, Any]) -> dict[str, Any]:
    gs = scoring_view(view)
    gs["hands_left"] = max(0, gs["hands_left"] - 1)    # lowered before score_hand (game.py:632)
    return gs


def score_bounds(raw: dict[str, Any], phase: str):
    """(chips still needed, [(combo as full-hand indices, low, high, hand type)]) over the
    structural combos of the face-up cards, or None outside the hand-play phase."""
    hand = raw.get("hand") or []
    if phase != PLAYING_PHASE or not hand or raw.get("blind") is None:
        return None
    view, visible = player_view(raw)
    gs = honest_scoring_view(view)
    need = max(1, int(gs["blind"].chips) - int(gs.get("chips", 0)))
    if not visible:
        return need, []
    scorer = Scorer(gs, view["hand"])
    blind = gs["blind"]
    tooth = getattr(blind, "name", "") == "The Tooth" and not getattr(blind, "disabled", False)
    out = []
    for combo in structural_combos(view["hand"]):
        patch = None
        if tooth:                                      # $1 per played card, taken before scoring
            money = gs.get("dollars", 0) - len(combo)
            patch = {"dollars": money, "money": money}
        low, high = scorer.bounds(combo, patch)
        out.append((tuple(visible[i] for i in combo), int(low.total), int(high.total), str(low.hand_type)))
    return need, out


def compute_honest_features(raw: dict[str, Any], phase: str, bounds) -> np.ndarray:
    view, _ = player_view(raw)
    f = np.zeros(N_HONEST, dtype=np.float32)
    low = None if bounds is None else (bounds[0], [(c, lo, t) for c, lo, _, t in bounds[1]])
    f[:N_FEATURES] = compute_features(view, phase, low)
    f[60] = sum(map(is_hidden, raw.get("hand") or [])) / 8
    if not bounds or not bounds[1]:
        return f
    need, combos = bounds
    best_per_type: dict[str, int] = {}
    for _, _, high, htype in combos:
        best_per_type[htype] = max(high, best_per_type.get(htype, -1))
    best = max(best_per_type.values())
    f[46] = min(3.0, best / need)
    f[47] = float(best >= need)
    for htype, high in best_per_type.items():
        if htype in HAND_TYPES:
            f[48 + HAND_TYPES.index(htype)] = min(3.0, high / need)
    return f


def compute_honest_menus(table: list, bounds, hand: list, size: int = MENU_SIZE) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    low, high, hidden = (np.zeros(size, dtype=np.float32) for _ in range(3))
    if bounds is None:
        return low, high, hidden
    need, combos = bounds
    hidden_idx = {i for i, c in enumerate(hand) if is_hidden(c)}
    slot = {}
    for i, fa in enumerate(table[:size]):
        if fa.action_type == PLAY_HAND_TYPE:
            slot[tuple(fa.card_target)] = i
            if hidden_idx and hidden_idx.intersection(fa.card_target):
                hidden[i] = 1.0
    for combo, lo, hi, _ in combos:
        i = slot.get(combo)
        if i is not None:
            low[i], high[i] = min(3.0, lo / need), min(3.0, hi / need)
    return low, high, hidden


def honest_mismatch_reasons(raw: dict[str, Any]) -> list[str]:
    """Why the engine's score may fall outside the bounds, read before the play: "the_hook"
    (two held cards discarded before scoring), "hidden" (face-down cards left out of the view)."""
    reasons = []
    if getattr(raw.get("blind"), "name", "") == "The Hook" and not getattr(raw.get("blind"), "disabled", False):
        reasons.append("the_hook")
    if any(map(is_hidden, raw.get("hand") or [])):
        reasons.append("hidden")
    return reasons
