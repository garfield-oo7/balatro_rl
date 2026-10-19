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
debuffs included) on the structural combo set (best of each hand type), at ~1 ms per step,
through pure_score (copies of everything the scorer writes; BALATRO_SCORE_GUARD=1 checks).

Score check (entry 19 follow-up): when the agent plays a combo the summary scored, the wrapper
compares that score with the engine's result and counts `score/checks`, `score/matches`,
`score/mismatch_random` (Misprint, Bloodstone, Space Joker, a played Lucky card),
`score/mismatch_view` (Acrobat/Dusk read hands_left, which the view has pre-play; The Hook
discards held cards before scoring) and `score/mismatch_unexplained`, in info at every checked
step and at episode end. The observation is not changed by the check.
"""
from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Any

import gymnasium as gym
import numpy as np

from pure_score import Scorer, mismatch_reasons, score_total, scoring_view  # noqa: F401 (scoring_view re-exported)

HAND_TYPES = ["High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush",
              "Full House", "Four of a Kind", "Straight Flush", "Five of a Kind", "Flush House", "Flush Five"]
SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]
N_FEATURES = 46
PLAYING_PHASE = "selecting_hand"
MENU_SIZE = 500          # jackdaw's Discrete(500) action space
PLAY_HAND_TYPE = 0       # ActionType.PlayHand


def rank_id(c) -> int:
    return int(c.base.id)  # 2..14, ace = 14


# Scoring lives in scripts/pure_score.py (entry 19): one function, copies of everything
# score_hand writes, an opt-in guard. These names stay for the scripts and tests that use them.
score_cards = score_total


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
    scorer = Scorer(gs, hand)                        # the state is frozen once, thawed per combo
    scored = []
    for combo in structural_combos(hand):
        r = scorer.score(combo)
        scored.append((combo, int(r.total), str(r.hand_type)))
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
    scored_menu=True also obs["menu"] (shape (500,)), from the same scoring pass. honest=True
    (run07) builds both from scripts/honest_view.py instead: a 61-number summary and the menus
    "menu" (lower bound), "menu_high" and "menu_hidden"; the score check then counts a play as a
    match when the engine's score falls inside the bounds."""

    SCORE_KEYS = ("checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained")

    def __init__(self, env: gym.Env, scored_menu: bool = False, honest: bool = False, discard_menu: bool = False,
                 discard_draws: int = 6) -> None:
        super().__init__(env)
        self.scored_menu, self.honest = scored_menu, honest
        self.discard_menu, self.discard_draws = discard_menu, discard_draws   # run10 (scripts/discard_menu.py)
        if discard_menu and not (honest and scored_menu):
            raise ValueError("the discard menu needs the honest scored menu (--honest-menu)")
        self.menu_size = int(env.action_space.n)       # jackdaw's Discrete(MAX_ACTIONS); 500 before run10
        self._scored: dict[tuple[int, ...], Any] = {}   # combo -> score (honest: (low, high)) behind the current observation
        self.score_check = dict.fromkeys(self.SCORE_KEYS, 0)
        spaces = dict(env.observation_space.spaces)
        n = N_FEATURES
        if honest:
            from honest_view import N_HONEST
            n = N_HONEST
        spaces["hand_summary"] = gym.spaces.Box(low=0.0, high=3.0, shape=(n,), dtype=np.float32)
        if scored_menu:
            spaces["menu"] = gym.spaces.Box(low=0.0, high=3.0, shape=(self.menu_size,), dtype=np.float32)
            if honest:
                spaces["menu_high"] = gym.spaces.Box(low=0.0, high=3.0, shape=(self.menu_size,), dtype=np.float32)
                spaces["menu_hidden"] = gym.spaces.Box(low=0.0, high=1.0, shape=(self.menu_size,), dtype=np.float32)
            if discard_menu:
                spaces["menu_discard"] = gym.spaces.Box(low=0.0, high=1.0, shape=(self.menu_size,), dtype=np.float32)
                spaces["menu_discard_ratio"] = gym.spaces.Box(low=0.0, high=3.0, shape=(self.menu_size,), dtype=np.float32)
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
        if self.honest:
            return self._augment_honest(obs, raw, phase)
        scored = score_structural(raw, phase)
        self._scored = {combo: score for combo, score, _ in scored[1]} if scored else {}
        obs["hand_summary"] = compute_features(raw, phase, scored)
        if self.scored_menu:
            obs["menu"] = compute_menu(self.action_table, scored, self.menu_size)
        return obs

    @property
    def action_table(self) -> list:
        return self.env.env._action_table  # noqa: SLF001 (RunWrapper -> BalatroGymnasiumEnv)

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.score_check = dict.fromkeys(self.SCORE_KEYS, 0)
        return self._augment(obs), info

    def _pending_check(self, action: int):
        """(predicted score, reasons a mismatch would be legitimate) when `action` plays a combo the
        current observation scored, else None. Read before the step: the table and hand change."""
        table = self.action_table
        if not self._scored or action >= len(table):
            return None
        fa = table[action]
        if fa.action_type != PLAY_HAND_TYPE:
            return None
        combo = tuple(fa.card_target)
        if combo not in self._scored:
            return None
        hand = self.raw_state.get("hand") or []
        if self.honest:
            from honest_view import honest_mismatch_reasons
            return self._scored[combo], honest_mismatch_reasons(self.raw_state)
        return self._scored[combo], mismatch_reasons(self.raw_state, [hand[i] for i in combo])

    def _record_check(self, pending, info: dict) -> None:
        predicted, reasons = pending
        result = self.raw_state.get("last_score_result")
        if result is None:
            return
        sc = self.score_check
        sc["checks"] += 1
        actual = int(result.total)
        if self.honest:
            low, high = predicted
            if low <= actual <= high:
                sc["matches"] += 1
            elif reasons:
                sc["mismatch_view"] += 1
            else:
                sc["mismatch_unexplained"] += 1
            info["score/last"] = (predicted, actual, ",".join(reasons))
            for k, v in sc.items():
                info[f"score/{k}"] = v
            return
        if int(result.total) == predicted:
            sc["matches"] += 1
        elif "random" in reasons:
            sc["mismatch_random"] += 1
        elif reasons:
            sc["mismatch_view"] += 1
        else:
            sc["mismatch_unexplained"] += 1
        info["score/last"] = (predicted, int(result.total), ",".join(reasons))
        for k, v in sc.items():
            info[f"score/{k}"] = v

    def step(self, action: int):
        pending = self._pending_check(int(action))
        obs, reward, term, trunc, info = self.env.step(action)
        if pending is not None:
            self._record_check(pending, info)
        elif term or trunc:
            for k, v in self.score_check.items():
                info[f"score/{k}"] = v
        return self._augment(obs), reward, term, trunc, info

    def _augment_honest(self, obs: dict, raw: dict, phase: str) -> dict:
        from honest_view import compute_honest_features, compute_honest_menus, hide_in_base_obs, score_bounds
        if "global" in obs:
            obs = hide_in_base_obs(obs, raw)
        bounds = score_bounds(raw, phase)
        self._scored = {combo: (low, high) for combo, low, high, _ in bounds[1]} if bounds else {}
        obs["hand_summary"] = compute_honest_features(raw, phase, bounds)
        if self.scored_menu:
            obs["menu"], obs["menu_high"], obs["menu_hidden"] = compute_honest_menus(self.action_table, bounds, raw.get("hand") or [], self.menu_size)
            if self.discard_menu:
                from discard_menu import compute_discard_menu
                obs["menu_discard"], obs["menu_discard_ratio"] = compute_discard_menu(raw, phase, bounds, self.action_table, self.menu_size, self.discard_draws)
        return obs
