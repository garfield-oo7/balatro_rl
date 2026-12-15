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
debuffs included) on the structural combo set (best of each hand type).

Score check (entry 19 follow-up): when the agent plays a combo the summary scored, the wrapper
compares that score with the engine's result and counts `score/checks`, `score/matches`,
`score/mismatch_random` (Misprint, Bloodstone, Space Joker, a played Lucky card),
`score/mismatch_view` (Acrobat/Dusk read hands_left, which the view has pre-play; The Hook
discards held cards before scoring) and `score/mismatch_unexplained`, in info at every checked
step and at episode end. The observation is not changed by the check.

jackdaw 0.2.3 (Stage 2 step 6 of the Rust port, `notes/decisions/rust_port/stage2.md`). The 42404f6 version stays the
record in the frozen checkout. What changed, and only this:
- Input. Every function that took 42404f6's state dict `raw` takes `live`: the wrapper stack's `StateCache`
  (`RunWrapper.cache`: phase, `game`, the hand read at most once per step and only in hand play) or a
  `jackdaw.core.Game`. `raw_state` is gone (Stage 1 decision 3); `HandSummaryWrapper.cache` passes the cache through.
- Scoring. `score_structural` builds one `rust_score.Scorer(live, view="legacy")` per decision (copy mode: the live
  RNG, unadvanced; the legacy board: hands_left + 1, The Tooth's charge cancelled before the preview, The Hook
  disabled, Cerulean Bell's flag cleared; plan:240-246) and scores the structural combos of its hand (the snapshot's,
  so the step makes no second `Game.hand` read). Cards are read through `rust_view.adapt` (42404f6's attribute names).
- The helpers `structural_combos`, `draw_gaps` and `rank_id` live in `hand_combos` (byte-identical bodies) and are
  re-exported here.
- The `discards_left` memo. 42404f6's discard menu reads the top-level `discards_left`, which 42404f6 writes only
  inside a play (absent before an episode's first play, stale after). `HandSummaryWrapper.memo`
  (`rust_view.DiscardsLeftMemo`) keeps that value: written before every PlayHand stepped through this wrapper, cleared
  at reset. It sees only the plays stepped through this wrapper (42404f6 wrote the key inside `play_hand` for any
  caller).
- `scoring_view` has no Rust counterpart (the views are `rust_score.VIEWS`); the name raises with a pointer.
- The honest pass's face-down count ([60]) reads the hand in every phase, as 42404f6 did (`any_phase_hand`): outside
  hand play `StateCache.hand` is empty (Stage 1 rule K2), so it goes through the env's per-step hand memo, still one
  `Game.hand` read per step (follow-up 1, notes_678.md; found by step 11's T at a game over under The Fish).
The A gate against 42404f6: tests/test_rs_feat_legacy.py (notes_678.md).
"""
from __future__ import annotations

from typing import Any

import gymnasium as gym
import numpy as np

from hand_combos import draw_gaps, rank_id, structural_combos  # noqa: F401 (re-exported: 42404f6's names)
from rust_score import Scorer, mismatch_reasons, score_total
from rust_view import RANK_ID, DiscardsLeftMemo, adapt

HAND_TYPES = ["High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush",
              "Full House", "Four of a Kind", "Straight Flush", "Five of a Kind", "Flush House", "Flush Five"]
SUITS = ["Spades", "Hearts", "Clubs", "Diamonds"]
N_FEATURES = 46
PLAYING_PHASE = "selecting_hand"
MENU_SIZE = 500          # jackdaw's Discrete(500) action space
PLAY_HAND_TYPE = 0       # ActionType.PlayHand


# Scoring lives in scripts/rust_score.py. These names stay for the scripts and tests that use them.
score_cards = score_total


def scoring_view(raw):  # noqa: ARG001
    """42404f6's `pure_score.scoring_view` (a shallow state dict for score_hand). No Rust counterpart: the frozen
    scoring context is a `rust_score.View` on a board (`Scorer(live, view=...)`)."""
    raise NotImplementedError("scoring_view has no jackdaw 0.2.3 counterpart: use rust_score.Scorer(live, view=...)")


def _game(live):
    """The live `Game` of a StateCache (or the Game itself)."""
    return getattr(live, "game", live)


def live_hand(live) -> tuple:
    """The live hand's CardViews: `StateCache.hand` (one memoised read per step, () outside hand play) or `Game.hand`."""
    return tuple(live.hand)


def any_phase_hand(live) -> tuple:
    """The live hand in any phase, for the honest summary's face-down count ([60]), which 42404f6 read from
    `raw["hand"]` in every phase. Through the env's per-step hand memo (`CompatGymEnv.hand_view`, the read
    `StateCache.hand` makes in hand play), so a step still makes at most one `Game.hand` read."""
    env = getattr(live, "_env", None)                # StateCache (balatro_wrappers): its env's memoised hand view
    if env is not None:
        return tuple(env.hand_view())
    return tuple(live.hand)


def score_structural(live, phase: str) -> tuple[int, list[tuple[tuple[int, ...], int, str]]] | None:
    """(chips still needed, [(combo, score, hand type)] over the structural combo set), or None
    outside the hand-play phase. One scoring pass shared by the hand summary and the scored menu."""
    if phase != PLAYING_PHASE:
        return None
    game = _game(live)
    blind = game.blind
    if blind is None or not live_hand(live):
        return None
    need = max(1, int(blind.chips) - int(game.chips))
    scorer = Scorer(live, view="legacy")             # one board per decision, one preview per combo
    scored = []
    for combo in structural_combos(scorer.hand):
        r = scorer.score(combo)
        scored.append((combo, int(r.total), str(r.hand_type)))
    return need, scored


def _rank_suit(c) -> tuple[int, str]:
    """rank_id and suit of a deck card: a CardView (rank derived as rust_view.adapt does) or an adapted card."""
    if hasattr(c, "base"):
        return rank_id(c), str(getattr(c.base.suit, "value", c.base.suit))
    return RANK_ID[c.rank], str(c.suit)


def deck_features(f: np.ndarray, deck) -> None:
    """[28:46]: the draw pile's rank and suit counts and its size (42404f6 compute_features' deck loop)."""
    for c in deck:
        rid, s = _rank_suit(c)
        r = rid - 2
        if 0 <= r < 13:
            f[28 + r] += 0.25
        if s in SUITS:
            f[41 + SUITS.index(s)] += 1 / 13
    f[45] = len(deck) / 52


def features_from(deck, hand: list, scored) -> np.ndarray:
    """The 46 numbers from the draw pile, the (adapted) hand the gaps are read from, and a scoring result (None:
    outside hand play). The body after the deck loop is 42404f6's compute_features unchanged."""
    f = np.zeros(N_FEATURES, dtype=np.float32)
    deck_features(f, deck)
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
    gs_short, fl_short = draw_gaps(hand or [])
    f[26], f[27] = gs_short / 5, fl_short / 5
    return f


def compute_features(live, phase: str, scored=None) -> np.ndarray:
    """The 46-number hand summary; `scored` is score_structural's result when the caller has it."""
    if scored is None:
        scored = score_structural(live, phase)
    hand = [adapt(c) for c in live_hand(live)] if scored is not None else []
    return features_from(_game(live).deck, hand, scored)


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
                 discard_draws: int = 6, *, obs_version: str = "v1", hand_cap: int = 8) -> None:
        super().__init__(env)
        from public_view import check_version, is_public
        from v3_shapes import HAND_ROWS_V31, check_hand_cap
        self.obs_version = check_version(obs_version)            # shop09: "v2" = scripts/public_view.py; v3 builds on it
        self.hand_refs = check_hand_cap(hand_cap, self.obs_version) == HAND_ROWS_V31   # v3.1: the `hand_refs` key
        self.hand_ref_overflow = 0                      # v3.1: observations with a play/discard card past row 32
        if is_public(self.obs_version) and not honest:
            raise ValueError(f"obs {self.obs_version} needs the honest stack (honest_menu)")
        self.scored_menu, self.honest = scored_menu, honest
        self.discard_menu, self.discard_draws = discard_menu, discard_draws   # run10 (scripts/discard_menu.py)
        if discard_menu and not (honest and scored_menu):
            raise ValueError("the discard menu needs the honest scored menu (--honest-menu)")
        self.menu_size = int(env.action_space.n)       # jackdaw's Discrete(MAX_ACTIONS); 500 before run10
        self._scored: dict[tuple[int, ...], Any] = {}   # combo -> score (honest: (low, high)) behind the current observation
        self.score_check = dict.fromkeys(self.SCORE_KEYS, 0)
        self.memo = DiscardsLeftMemo()                  # 42404f6's top-level discards_left (module docstring)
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
        if self.obs_version == "v3":                     # v3 build plan 2.1: the `v3` key (public_view.v3_key)
            from v3_shapes import D_V3
            spaces["v3"] = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(D_V3,), dtype=np.float32)
        if self.hand_refs:                               # v3.1 build plan 2 (`public_view.hand_refs_v31`)
            from v3_shapes import hand_refs_space
            spaces["hand_refs"] = hand_refs_space()
        self.observation_space = gym.spaces.Dict(spaces)

    # pass-throughs the scripts rely on (gymnasium 1.x wrappers do not forward attributes)
    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def cache(self):
        """The RunWrapper's per-step StateCache (42404f6's `raw_state` pass-through is gone, Stage 1 decision 3)."""
        from balatro_wrappers import run_wrapper_of
        return run_wrapper_of(self.env).cache

    def _ante(self) -> int:
        return self.env._ante()  # noqa: SLF001

    def forced_card_index(self):
        return self.env.forced_card_index()

    def _phase(self) -> str:
        return self.env._phase()  # noqa: SLF001

    def _augment(self, obs: dict) -> dict:
        obs = dict(obs)
        cache = self.cache
        phase = cache.phase
        if self.obs_version in ("v2", "v3"):
            return self._augment_v2(obs, cache, phase)
        if self.honest:
            return self._augment_honest(obs, cache, phase)
        scored = score_structural(cache, phase)
        self._scored = {combo: score for combo, score, _ in scored[1]} if scored else {}
        obs["hand_summary"] = compute_features(cache, phase, scored)
        if self.scored_menu:
            obs["menu"] = compute_menu(self.action_table, scored, self.menu_size)
        return obs

    @property
    def action_table(self) -> list:
        return self.env.env._action_table  # noqa: SLF001 (RunWrapper -> CompatGymEnv)

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.score_check = dict.fromkeys(self.SCORE_KEYS, 0)
        self.memo.reset()
        self.hand_ref_overflow = 0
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
        cache = self.cache
        if self.honest:
            from honest_view import honest_mismatch_reasons
            return self._scored[combo], honest_mismatch_reasons(cache)
        hand = live_hand(cache)
        return self._scored[combo], mismatch_reasons(cache, [hand[i] for i in combo])

    def _record_check(self, pending, info: dict) -> None:
        predicted, reasons = pending
        result = self.cache.game.last_score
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
        if actual == predicted:
            sc["matches"] += 1
        elif "random" in reasons:
            sc["mismatch_random"] += 1
        elif reasons:
            sc["mismatch_view"] += 1
        else:
            sc["mismatch_unexplained"] += 1
        info["score/last"] = (predicted, actual, ",".join(reasons))
        for k, v in sc.items():
            info[f"score/{k}"] = v

    def step(self, action: int):
        pending = self._pending_check(int(action))
        table = self.action_table
        if int(action) < len(table):                   # the memo: as 42404f6's play_hand wrote it (game.py:671)
            self.memo.before_step(self.cache.game, table[int(action)])
        obs, reward, term, trunc, info = self.env.step(action)
        if pending is not None:
            self._record_check(pending, info)
        elif term or trunc:
            for k, v in self.score_check.items():
                info[f"score/{k}"] = v
        obs = self._augment(obs)
        if self.hand_refs and (term or trunc):
            info["hand/ref_overflow"] = int(self.hand_ref_overflow)
        return obs, reward, term, trunc, info

    def _augment_v2(self, obs: dict, cache, phase: str) -> dict:
        """obs v2 (shop09; scripts/public_view.py): the honest pass with gates F and J, the fail-closed check, the
        base-observation scatter (global, hand_card, pack_card) and the v2 helpers. The one state update is `_scored`,
        as in the honest pass (H7)."""
        import public_view as pv
        from honest_view import (compute_honest_features_v2, compute_honest_menus_v2, hide_in_base_obs,
                                 score_bounds_v2)
        obs = hide_in_base_obs(obs, cache)
        game = cache.game
        hand = list(any_phase_hand(cache))
        f_on, j_on = pv.gate_f(game), pv.gate_j(game)
        pv.check_fail_closed(game, hand, f_on)
        allowed = pv.scores_allowed(game, hand, f_on, j_on)
        d = mode = None
        if self.obs_version == "v3":                # build plan 2.3: the gates key on hidden cards actually present
            from rust_shop_state import snapshot_of
            d = snapshot_of(cache).d
            mode = pv.hidden_mode(d)
        if "global" in obs:
            g = np.array(obs["global"], dtype=np.float32, copy=True)
            if mode is None:
                pv.scatter_global(g, game, hand, f_on)
            else:
                pv.scatter_global_v3(g, game, hand, d, mode)
            obs["global"] = g
        if "hand_card" in obs:
            obs["hand_card"] = pv.scrub_card_rows(obs["hand_card"], hand)
        if "pack_card" in obs:
            obs["pack_card"] = pv.scrub_card_rows(obs["pack_card"], list(game.pack_cards))
        bounds = score_bounds_v2(cache, phase)
        self._scored = {combo: (low, high) for combo, low, high, _ in bounds[1]} if (bounds and allowed) else {}
        obs["hand_summary"] = compute_honest_features_v2(cache, phase, bounds, f_on=f_on, allowed=allowed)
        if mode is not None:
            pv.tallies_v3(obs["hand_summary"], game, d, mode)
        if self.scored_menu:
            obs["menu"], obs["menu_high"], obs["menu_hidden"] = compute_honest_menus_v2(
                self.action_table, bounds, live_hand(cache), self.menu_size, allowed=allowed)
            if self.discard_menu:
                # v3: the menu runs when no card is hidden, gated on the live discards_left (the memo is kept, unread)
                open_, memo = (not f_on, self.memo) if mode is None else (mode == pv.OPEN, int(game.discards_left))
                if allowed and open_:
                    obs["menu_discard"], obs["menu_discard_ratio"] = pv.compute_discard_menu_v2(
                        cache, phase, bounds, self.action_table, self.menu_size, self.discard_draws, memo=memo)
                else:
                    obs["menu_discard"] = np.zeros(self.menu_size, dtype=np.float32)
                    obs["menu_discard_ratio"] = np.zeros(self.menu_size, dtype=np.float32)
        if mode is not None:
            obs["v3"] = pv.v3_key(d, mode)
        if self.hand_refs:
            obs["hand_refs"], overflow = pv.hand_refs_v31(self.action_table, phase)
            self.hand_ref_overflow += int(overflow)
        return obs

    def _augment_honest(self, obs: dict, cache, phase: str) -> dict:
        from honest_view import compute_honest_features, compute_honest_menus, hide_in_base_obs, score_bounds
        obs = hide_in_base_obs(obs, cache)
        bounds = score_bounds(cache, phase)
        self._scored = {combo: (low, high) for combo, low, high, _ in bounds[1]} if bounds else {}
        obs["hand_summary"] = compute_honest_features(cache, phase, bounds)
        if self.scored_menu:
            obs["menu"], obs["menu_high"], obs["menu_hidden"] = compute_honest_menus(self.action_table, bounds, live_hand(cache), self.menu_size)
            if self.discard_menu:
                from discard_menu import compute_discard_menu
                obs["menu_discard"], obs["menu_discard_ratio"] = compute_discard_menu(
                    cache, phase, bounds, self.action_table, self.menu_size, self.discard_draws, memo=self.memo)
        return obs
