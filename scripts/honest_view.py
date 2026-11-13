"""run07's observation: the hand summary and scored menu computed only from what a player can know
(notes/decisions/run07_honest_observation.tsv). `HandSummaryWrapper(env, scored_menu=True,
honest=True)` uses this module; the legacy observation (run05r, run06) is untouched.

Three differences from hand_features' legacy pass:

1. Random effects as bounds. Every play is scored twice by `Scorer.bounds`: the
   lowest and the highest total the real play can produce (Lucky cards, Misprint, Bloodstone,
   Space Joker, under any Oops! All 6s). The game's own rng is never read.
2. The state as the engine sees it when it scores. The engine lowers hands_left before scoring,
   so Acrobat and Dusk see the play's own count, and The Tooth takes $1 per played card before
   scoring, which Bootstraps reads; the legacy view did neither. (Found by
   scripts/bounds_field_check.py on run06's games.)
3. Face-down cards hidden. The Wheel, The House, The Mark and The Fish draw cards face down.
   The player view is the state with those cards taken out of the hand: they are not scored,
   not held for held-card effects, and not counted in the deck tallies. Combos containing one get
   no score and are flagged in obs["menu_hidden"]; the real game still scores them when played.
   (A careful player can deduce the hidden cards as a set from the deck view; this view is
   stricter than that, by choice.) The swap test changes a hidden card's rank, suit,
   enhancement, edition and seal and requires an identical observation.

Hand summary, 61 numbers: [0:46] the legacy layout (hand_features docstring) from the LOWER
bound over the face-up cards; [46] best upper-bound score / need (0..3); [47] 1 if that clears;
[48:60] best upper-bound score per hand type / need; [60] face-down cards in hand / 8.
Menus (500 each): "menu" lower bound / need, "menu_high" upper bound / need, "menu_hidden" 1 for
PlayHand slots whose combo contains a face-down card.

jackdaw 0.2.3 (Stage 2 step 7 of the Rust port; the 42404f6 version stays the record in the frozen checkout):
- Input: `live`, the wrapper stack's `StateCache` or a `Game` (hand_features docstring), instead of `raw`.
- The player view is `rust_score.Scorer(live, view="honest")`: the live board with the face-down hand cards removed
  from the hand (not moved to the deck, so the tallies do not count them), no counter edit (the preview's real play
  lowers hands_left and charges The Tooth itself, as 42404f6's honest view had them), The Hook disabled and Cerulean
  Bell's flag cleared. Combos index the face-up cards and map back through `visible`, as before.
- `hide_in_base_obs` (stage2.md decision 2). 42404f6's version recomputed `global[211:235]` and `hand_card` over the
  face-up cards; 42404f6's own encoder already dropped face-down cards from that analysis (py:env/observation.py:
  340-348), and 0.2.3's encoder tests `facing == Back` too, so on every hand-play face-down kind the identity held.
  Follow-up 1 found the one exception, [232] (the debuffed share's denominator), on face-down states that also hold a
  debuffed card (game over after a debuffing boss): the port scatters that column back to 42404f6's value.
- `player_view(live)` returns (the face-up CardViews, their hand indices); `honest_scoring_view` has no Rust
  counterpart (the honest board is `rust_score.VIEWS["honest"]`) and raises with a pointer.
"""
from __future__ import annotations

from typing import Any

import numpy as np

from hand_combos import structural_combos
from hand_features import (HAND_TYPES, MENU_SIZE, N_FEATURES, PLAY_HAND_TYPE, PLAYING_PHASE, _game, any_phase_hand,
                           features_from, live_hand)
from rust_score import Scorer
from rust_view import adapt, blind_name

N_HONEST = N_FEATURES + 15


def is_hidden(card) -> bool:
    """Face down: a CardView's `face_down`, or `facing == "back"` on an adapted card."""
    if hasattr(card, "face_down"):
        return bool(card.face_down)
    return getattr(card, "facing", "front") == "back"


def player_view(live) -> tuple[list, list[int]]:
    """(the face-up hand cards in order, their hand indices)."""
    hand = live_hand(live)
    visible = [i for i, c in enumerate(hand) if not is_hidden(c)]
    return [hand[i] for i in visible], visible


def honest_scoring_view(view):  # noqa: ARG001
    """42404f6's honest scoring dict. No Rust counterpart: use rust_score.Scorer(live, view="honest")."""
    raise NotImplementedError("honest_scoring_view has no jackdaw 0.2.3 counterpart: use rust_score.Scorer(live, view='honest')")


GLOBAL_HAND_FEATURES = slice(211, 235)     # jackdaw observation.py:269-283, computed from the hand


DEBUFFED_SHARE_COL = 232                   # global[232]: face-up debuffed hand cards / hand size


def hide_in_base_obs(obs: dict, live) -> dict:
    """42404f6's recomputation over the face-up cards, as a scatter of the one column where it differs from 0.2.3's
    encoder (follow-up 1, notes_678.md). Both encoders already analyse only the face-up cards for [211:235] and
    `hand_card`; the one difference is [232], the debuffed share: both count face-up debuffed cards, but 42404f6's
    honest view divided by the face-up count (its `hand` was the view's: py:env/observation.py:937-941 over
    player_view's hand), while 0.2.3's encoder divides by the whole hand (up: observation.rs:835-842). So with a card
    face down: [232] = face-up debuffed / face-up cards (0 when none is face up), in float64 stored to float32."""
    hand = any_phase_hand(live)
    if "global" not in obs or not any(map(is_hidden, hand)):
        return obs
    up = [c for c in hand if not is_hidden(c)]
    g = np.array(obs["global"], dtype=np.float32, copy=True)
    g[DEBUFFED_SHARE_COL] = (sum(1 for c in up if c.debuff) / len(up)) if up else 0.0
    obs["global"] = g
    return obs


def score_bounds(live, phase: str):
    """(chips still needed, [(combo as full-hand indices, low, high, hand type)]) over the
    structural combos of the face-up cards, or None outside the hand-play phase."""
    if phase != PLAYING_PHASE:
        return None
    game = _game(live)
    blind = game.blind
    hand = live_hand(live)
    if not hand or blind is None:
        return None
    _, visible = player_view(live)
    need = max(1, int(blind.chips) - int(game.chips))
    if not visible:
        return need, []
    scorer = Scorer(live, view="honest")              # the board hand is the face-up cards, in order
    tooth = blind.key == "bl_tooth" and not blind.disabled
    money = int(game.dollars)
    out = []
    for combo in structural_combos(scorer.hand):
        patch = None
        if tooth:                                      # $1 per played card, taken before scoring (the engine's own)
            patch = {"dollars": money - len(combo), "money": money - len(combo)}
        low, high = scorer.bounds(combo, patch)
        out.append((tuple(visible[i] for i in combo), int(low.total), int(high.total), str(low.hand_type)))
    return need, out


def score_bounds_v2(live, phase: str):
    """obs v2 (scripts/public_view.py): score_bounds over the v2 candidate policy; the same result as score_bounds when
    the face-up hand holds no Stone."""
    from public_view import structural_combos_v2
    if phase != PLAYING_PHASE:
        return None
    game = _game(live)
    blind = game.blind
    hand = live_hand(live)
    if not hand or blind is None:
        return None
    _, visible = player_view(live)
    need = max(1, int(blind.chips) - int(game.chips))
    if not visible:
        return need, []
    scorer = Scorer(live, view="honest")
    tooth = blind.key == "bl_tooth" and not blind.disabled
    money = int(game.dollars)
    out = []
    for combo in structural_combos_v2(scorer.hand):
        patch = None
        if tooth:
            patch = {"dollars": money - len(combo), "money": money - len(combo)}
        low, high = scorer.bounds(combo, patch)
        out.append((tuple(visible[i] for i in combo), int(low.total), int(high.total), str(low.hand_type)))
    return need, out


def compute_honest_features_v2(live, phase: str, bounds, *, f_on: bool, allowed: bool) -> np.ndarray:
    """obs v2 hand summary (61): tallies by public_view.deck_tallies (Stones out; zero under gate F), gaps over the
    face-up non-Stone cards in hand play even when scores are off, score fields only when `allowed`. Equal to
    compute_honest_features when F is off, scores are allowed and no Stone is in the hand or the draw pile."""
    from public_view import deck_tallies, draw_gaps_v2
    hand = any_phase_hand(live)
    f = np.zeros(N_HONEST, dtype=np.float32)
    deck_tallies(f, list(_game(live).deck), f_on)
    if bounds is not None:
        view = [adapt(c) for c in hand if not is_hidden(c)]
        if allowed and bounds[1]:      # no candidate (every hand card face down, gate F): score fields stay 0 (Sol code r1.4;
            need, combos = bounds         # v1 wrote best -1 there, below the Box's lower bound)
            best_per_type: dict[str, int] = {}
            best_score, best_type = -1, "High Card"
            for _, lo, _, htype in combos:
                if lo > best_per_type.get(htype, -1):
                    best_per_type[htype] = lo
                if lo > best_score:
                    best_score, best_type = lo, htype
            f[0] = min(3.0, best_score / need)
            f[1] = float(best_score >= need)
            if best_type in HAND_TYPES:
                f[2 + HAND_TYPES.index(best_type)] = 1.0
            for htype, score in best_per_type.items():
                if htype in HAND_TYPES:
                    f[14 + HAND_TYPES.index(htype)] = min(3.0, score / need)
        gs_short, fl_short = draw_gaps_v2(view)
        f[26], f[27] = gs_short / 5, fl_short / 5
    f[60] = sum(map(is_hidden, hand)) / 8
    if not allowed or not bounds or not bounds[1]:
        return f
    need, combos = bounds
    best_per_type = {}
    for _, _, high, htype in combos:
        best_per_type[htype] = max(high, best_per_type.get(htype, -1))
    best = max(best_per_type.values())
    f[46] = min(3.0, best / need)
    f[47] = float(best >= need)
    for htype, high in best_per_type.items():
        if htype in HAND_TYPES:
            f[48 + HAND_TYPES.index(htype)] = min(3.0, high / need)
    return f


def compute_honest_menus_v2(table: list, bounds, hand: list, size: int = MENU_SIZE, *, allowed: bool):
    """obs v2 menus: menu_hidden whenever hand play has bounds; the score menus only when `allowed`."""
    low, high, hidden = compute_honest_menus(table, bounds, hand, size)
    if not allowed:
        low[:] = 0.0
        high[:] = 0.0
    return low, high, hidden


def compute_honest_features(live, phase: str, bounds) -> np.ndarray:
    hand = any_phase_hand(live)                       # [60] counts face-down cards in every phase, as 42404f6 did
    f = np.zeros(N_HONEST, dtype=np.float32)
    low = None if bounds is None else (bounds[0], [(c, lo, t) for c, lo, _, t in bounds[1]])
    view = [adapt(c) for c in hand if not is_hidden(c)] if low is not None else []
    f[:N_FEATURES] = features_from(_game(live).deck, view, low)
    f[60] = sum(map(is_hidden, hand)) / 8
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


def honest_mismatch_reasons(live) -> list[str]:
    """Why the engine's score may fall outside the bounds, read before the play: "the_hook"
    (two held cards discarded before scoring), "hidden" (face-down cards left out of the view)."""
    reasons = []
    blind = _game(live).blind
    if blind is not None and blind_name(blind.key) == "The Hook" and not blind.disabled:
        reasons.append("the_hook")
    if any(map(is_hidden, live_hand(live))):
        reasons.append("hidden")
    return reasons


__all__: list[Any] = ["GLOBAL_HAND_FEATURES", "N_HONEST", "compute_honest_features", "compute_honest_menus",
                      "hide_in_base_obs", "honest_mismatch_reasons", "honest_scoring_view", "is_hidden", "player_view",
                      "score_bounds"]
