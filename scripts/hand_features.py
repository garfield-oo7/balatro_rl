"""Hand-summary features: what a player can read off the table, handed to the agent as numbers.

Notebook entries 14-16: the agent discards as a reflex because nothing in jackdaw's observation
says what the hand it holds is worth. `HandSummaryWrapper` adds one vector per step:

  [0]      best achievable score this hand / chips still needed   (clipped to 0..3; >= 1 clears)
  [1]      1 if that best play clears the blind
  [2:14]   one-hot: hand type of that best play                  (HAND_TYPES order)
  [14:26]  best score per hand type / chips needed               (0 when the type is not makeable)
  [26]     cards short of a straight / 5
  [27]     cards short of a flush / 5
  [28:41]  remaining draw pile: count per rank (2..A) / 4
  [41:45]  remaining draw pile: count per suit / 13
  [45]     remaining draw pile size / 52

Everything is observable by a human: the game previews the hand type and base chips x mult of
any selection, and the deck view shows what is left to draw. The deck ORDER is never used.
Outside the hand-play phase [0:28] are zero. Scores use jackdaw's scorer (jokers and boss
debuffs included) on the structural combo set (best of each hand type), at ~1 ms per step.
"""
from __future__ import annotations

import copy
from collections import defaultdict
from itertools import combinations
from typing import Any

import gymnasium as gym
import numpy as np

from jackdaw.engine.scoring import score_hand

HAND_TYPES = ["High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush",
              "Full House", "Four of a Kind", "Straight Flush", "Five of a Kind", "Flush House", "Flush Five"]
SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]
N_FEATURES = 46
PLAYING_PHASE = "selecting_hand"
MENU_SIZE = 500          # jackdaw's Discrete(500) action space
PLAY_HAND_TYPE = 0       # ActionType.PlayHand


def rank_id(c) -> int:
    return int(c.base.id)  # 2..14, ace = 14


def scoring_view(raw: dict[str, Any]) -> dict[str, Any]:
    """A shallow copy of the live state with the top-level fields score_hand reads (as
    engine/game.py fills them before scoring). Shallow: score_hand's one write
    (last_hand_played) lands in the copy, and jokers/rng are deep-copied per call."""
    gs = dict(raw)
    cr = gs.get("current_round", {})
    gs["hands_left"] = cr.get("hands_left", 0)
    gs["current_round_hands_played"] = cr.get("hands_played", 0)
    gs["discards_left"] = cr.get("discards_left", 0)
    gs["discards_used"] = cr.get("discards_used", 0)
    gs["money"] = gs.get("dollars", 0)
    gs["deck_cards_remaining"] = len(gs.get("deck", []))
    all_cards = gs.get("deck", []) + gs.get("hand", []) + gs.get("discard_pile", [])
    gs["playing_cards_count"] = len(all_cards)
    gs["stone_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_stone")
    gs["steel_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_steel")
    gs["enhanced_card_count"] = sum(1 for c in all_cards if getattr(c, "center_key", "") not in ("", "c_base"))
    gs["mail_card_id"] = cr.get("mail_card", {}).get("id")
    gs["idol_card"] = cr.get("idol_card")
    gs["ancient_suit"] = cr.get("ancient_card", {}).get("suit")
    gs["consumable_usage_tarot"] = gs.get("consumable_usage_total", {}).get("tarot", 0)
    return gs


def score_cards(gs: dict, played: list, held: list) -> tuple[int, str]:
    """(score, hand type) for playing `played` from the view `gs`; the live game is untouched.

    score_hand writes to what it is given (entry 19): hand_levels.record_play on every call, The
    Arm's level-down, Space Joker's level-up, blind.triggered, and the played cards (Vampire and
    Midas Mask call set_ability, lucky_trigger, vampired). Every one of those is copied per call,
    together, so card references inside them stay consistent; jokers and rng as before."""
    played_c, held_c, levels, blind = copy.deepcopy((played, held, gs.get("hand_levels"), gs["blind"]))
    r = score_hand(
        played_cards=played_c, held_cards=held_c, jokers=copy.deepcopy(gs.get("jokers", [])),
        hand_levels=levels, blind=blind, rng=copy.deepcopy(gs["rng"]),
        probabilities_normal=gs.get("probabilities", {}).get("normal", 1), game_state=dict(gs),
        back_key=gs.get("selected_back_key"), blind_chips=blind.chips,
    )
    return int(r.total), str(r.hand_type)


def structural_combos(hand: list) -> list[tuple[int, ...]]:
    """A small set of combos containing the best play for ordinary jokers: best of each hand
    type (pairs, trips, quads, two pair, full house, straights, flushes, high card) plus the five
    highest cards."""
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        by_rank[rank_id(c)].append(i)
        by_suit[c.base.suit].append(i)
    nominal = lambda i: hand[i].base.nominal  # noqa: E731
    out: set[tuple[int, ...]] = set()
    groups = sorted(by_rank.items(), key=lambda kv: (-len(kv[1]), -kv[0]))
    for r, idx in groups:
        idx = sorted(idx, key=lambda i: -nominal(i))
        for k in (2, 3, 4):
            if len(idx) >= k:
                out.add(tuple(sorted(idx[:k])))
    pairs = [sorted(idx, key=lambda i: -nominal(i))[:2] for r, idx in groups if len(idx) >= 2]
    trips = [sorted(idx, key=lambda i: -nominal(i))[:3] for r, idx in groups if len(idx) >= 3]
    for a, b in combinations(pairs, 2):
        out.add(tuple(sorted(a + b)))
    for t in trips:
        for p in pairs:
            if rank_id(hand[p[0]]) != rank_id(hand[t[0]]):
                out.add(tuple(sorted(t + p)))
    ranks_present = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks_present:
        ranks_present[1] = ranks_present[14]
    for low in range(1, 11):
        window = [low + k for k in range(5)]
        if all(r in ranks_present for r in window):
            out.add(tuple(sorted(ranks_present[r] for r in window)))
    for s, idx in by_suit.items():
        if len(idx) >= 5:
            out.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    top = sorted(range(len(hand)), key=lambda i: -nominal(i))
    if top:
        out.add((top[0],))
        out.add(tuple(sorted(top[:5])))
    return sorted(out)


def draw_gaps(hand: list) -> tuple[int, int]:
    """(cards short of a straight, cards short of a flush) for the hand held."""
    ranks = {rank_id(c) for c in hand}
    if 14 in ranks:
        ranks.add(1)
    best_window = max((sum(1 for r in range(low, low + 5) if r in ranks) for low in range(1, 11)), default=0)
    suits: dict[Any, int] = defaultdict(int)
    for c in hand:
        suits[c.base.suit] += 1
    best_suit = max(suits.values(), default=0)
    return max(0, 5 - best_window), max(0, 5 - best_suit)


def score_structural(raw: dict[str, Any], phase: str) -> tuple[int, list[tuple[tuple[int, ...], int, str]]] | None:
    """(chips still needed, [(combo, score, hand type)] over the structural combo set), or None
    outside the hand-play phase. One scoring pass shared by the hand summary and the scored menu."""
    hand = raw.get("hand") or []
    if phase != PLAYING_PHASE or not hand or raw.get("blind") is None:
        return None
    gs = scoring_view(raw)
    need = max(1, int(gs["blind"].chips) - int(gs.get("chips", 0)))
    scored = []
    for combo in structural_combos(hand):
        played = [hand[i] for i in combo]
        held = [hand[i] for i in range(len(hand)) if i not in combo]
        score, htype = score_cards(gs, played, held)
        scored.append((combo, score, htype))
    return need, scored


def compute_features(raw: dict[str, Any], phase: str, scored=None) -> np.ndarray:
    """The 46-number hand summary; `scored` is score_structural's result when the caller has it."""
    f = np.zeros(N_FEATURES, dtype=np.float32)
    deck = raw.get("deck") or []
    for c in deck:
        r = rank_id(c) - 2
        if 0 <= r < 13:
            f[28 + r] += 0.25
        s = str(getattr(c.base.suit, "value", c.base.suit))
        if s in SUITS:
            f[41 + SUITS.index(s)] += 1 / 13
    f[45] = len(deck) / 52
    if scored is None:
        scored = score_structural(raw, phase)
    if scored is None:
        return f
    need, combos = scored
    best_per_type: dict[str, int] = {}
    best_score, best_type = -1, "High Card"
    for _, score, htype in combos:
        if score > best_per_type.get(htype, -1):
            best_per_type[htype] = score
        if score > best_score:
            best_score, best_type = score, htype
    f[0] = min(3.0, best_score / need)
    f[1] = float(best_score >= need)
    if best_type in HAND_TYPES:
        f[2 + HAND_TYPES.index(best_type)] = 1.0
    for htype, score in best_per_type.items():
        if htype in HAND_TYPES:
            f[14 + HAND_TYPES.index(htype)] = min(3.0, score / need)
    gs_short, fl_short = draw_gaps(raw.get("hand") or [])
    f[26], f[27] = gs_short / 5, fl_short / 5
    return f


def compute_menu(table: list, scored, size: int = MENU_SIZE) -> np.ndarray:
    """The scored menu (notebook entry 19): menu[i] = score / chips needed (clipped to 0..3) when
    action slot i plays a structural combo, else 0. Slots come from the live action table, so a
    hand of any size, and jackdaw's subsample past 500 actions, are both handled."""
    menu = np.zeros(size, dtype=np.float32)
    if scored is None:
        return menu
    need, combos = scored
    slot = {tuple(fa.card_target): i for i, fa in enumerate(table) if fa.action_type == PLAY_HAND_TYPE}
    for combo, score, _ in combos:
        i = slot.get(tuple(combo))
        if i is not None and i < size:
            menu[i] = min(3.0, score / need)
    return menu


class HandSummaryWrapper(gym.Wrapper):
    """Adds obs["hand_summary"] (shape (46,)) to a RunWrapper-wrapped jackdaw env; with
    scored_menu=True also obs["menu"] (shape (500,)), from the same scoring pass."""

    def __init__(self, env: gym.Env, scored_menu: bool = False) -> None:
        super().__init__(env)
        self.scored_menu = scored_menu
        spaces = dict(env.observation_space.spaces)
        spaces["hand_summary"] = gym.spaces.Box(low=0.0, high=3.0, shape=(N_FEATURES,), dtype=np.float32)
        if scored_menu:
            spaces["menu"] = gym.spaces.Box(low=0.0, high=3.0, shape=(MENU_SIZE,), dtype=np.float32)
        self.observation_space = gym.spaces.Dict(spaces)

    # pass-throughs the scripts rely on (gymnasium 1.x wrappers do not forward attributes)
    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def raw_state(self) -> dict[str, Any]:
        return self.env.raw_state

    def _ante(self) -> int:
        return self.env._ante()  # noqa: SLF001

    def forced_card_index(self):
        return self.env.forced_card_index()

    def _phase(self) -> str:
        return self.env._phase()  # noqa: SLF001

    def _augment(self, obs: dict) -> dict:
        obs = dict(obs)
        raw, phase = self.env.raw_state, self.env._phase()  # noqa: SLF001
        scored = score_structural(raw, phase)
        obs["hand_summary"] = compute_features(raw, phase, scored)
        if self.scored_menu:
            obs["menu"] = compute_menu(self.action_table, scored)
        return obs

    @property
    def action_table(self) -> list:
        return self.env.env._action_table  # noqa: SLF001 (RunWrapper -> BalatroGymnasiumEnv)

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        return self._augment(obs), info

    def step(self, action: int):
        obs, reward, term, trunc, info = self.env.step(action)
        return self._augment(obs), reward, term, trunc, info
