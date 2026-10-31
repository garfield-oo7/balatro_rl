"""Wrappers around jackdaw's BalatroGymnasiumEnv used by our scripts.

RunWrapper fixes three things found in run01 (see site/lab_notebook.html, entry 7):

1. Idle actions. SortHandRank/Suit and SwapHand/Jokers change nothing in the game but are
   always legal; the agent learned to spam them forever. We mask them out.
2. Reward. jackdaw's shaped table makes stalling (-0.001/step) cheaper than losing (-0.2).
   Ours: +1 per blind beaten, +1 per new ante, +10 win, -1 loss, -0.02 per step, so that an
   infinite stall (discounted sum = -2 at gamma 0.99) is strictly worse than losing.
3. Metrics. jackdaw's `balatro/rounds_beaten` counts rounds *reached* and is only tracked
   with reward_shaping=True. We count blinds actually beaten from the game state and report
   `run/blinds_beaten`, `run/ante`, `run/won` at episode end.
4. Dead ends (found in run03 at 3.19M steps). jackdaw can enumerate zero legal actions in a
   mid-episode state. sb3-contrib masks with -1e8 rather than -inf, so an all-false mask is a
   uniform draw over 500 indices and jackdaw's step() raises IndexError. We end the episode as
   truncated instead, with the honest metrics so far, no terminal reward, and a
   `run/dead_end` record (phase, ante, hand, jokers, consumables, shop) for diagnosis.
5. Full combo table (notebook entries 14-16). jackdaw keeps only CARD_COMBO_BUDGET = 200 of the
   218 play (and 218 discard) combos of an 8-card hand, dropping 18 at random on every step,
   which shifts the meaning of every later action index and nothing in the observation says
   how. With the budget at 218 an 8-card hand's 452 actions fit the 500 slots and index k is
   always the k-th combo in lexicographic order. The engine already keeps the hand sorted by
   rank after every draw, so straights are contiguous slots without any action of ours.
   `full_combos=False` reproduces the encoding runs 01-03 were trained with.
7. Wins (found when run05_s3 beat the Ante 8 boss on a panel seed and was scored as a loss).
   jackdaw sets won=True at the Ante 8 boss, keeps playing (endless) and sets won=False at the
   eventual game over. The wrapper ends the episode at the win, with +10 and run/won=True.
6. Cerulean Bell (found when run05 crashed three times in Ante 8). The boss forces one hand
   card into every play and discard; the engine raises on a combo without it, but jackdaw's
   action table and mask do not know about it (upstream bug, notes/upstream). action_masks()
   masks every play/discard combo that leaves the forced card out.
   jackdaw 42404f6 fixed the bug upstream (issue #31) by dropping those combos from the action table itself,
   which moves every later index: our networks read index k as the k-th combo of the hand and the slot head
   assumes full blocks. install_full_card_table keeps the full table on any jackdaw (the mask decides legality,
   as before); the engine's part of that fix, clearing stale forced flags, is kept.
8. Episode endings and scripted steps (training-process audit, 19 Oct 2026, items 2, 3 and 10).
   A game over gets r_loss (or r_win); a step-cap truncation gets r_truncation (0 by default:
   SB3 bootstraps the value of the last observation, so "you lost" and "this continues" must not
   both be said); a dead end keeps note 4's treatment. Steps a scripted controller takes while
   `scripted` is set (run08's shop C, scripts/shop_in_loop.py) carry no step cost and do not count
   towards `max_agent_steps`, the cap on the agent's own decisions; the base env's step cap is
   then only a safety net. Every agent step is counted by action type (run/action_counts), so the
   training log can show per-phase action shares.
"""
from __future__ import annotations

import functools
import inspect
import os
from collections import Counter
from typing import Any

import gymnasium as gym
import numpy as np

import jackdaw.env.gymnasium_wrapper as _jw
from jackdaw.env import ActionType, BalatroGymnasiumEnv, DirectAdapter

# Action types (jackdaw spec order) that never change the game outcome.
IDLE_ACTION_TYPES = frozenset({15, 16, 17, 18, 19, 20})
CARD_SELECT_TYPES = frozenset({0, 1})  # PlayHand, Discard
PLAYING_PHASE = "selecting_hand"
GAME_OVER_PHASE = "game_over"
LEGACY_COMBO_BUDGET = 200   # jackdaw's default: random dropout of 18 combos per step
FULL_COMBO_BUDGET = 218     # C(8,1)+...+C(8,5): every combo of an 8-card hand


def set_combo_budget(full_combos: bool) -> None:
    """Process-wide: jackdaw reads the budget from its module global at every enumeration."""
    _jw.CARD_COMBO_BUDGET = FULL_COMBO_BUDGET if full_combos else LEGACY_COMBO_BUDGET


_orig_card_combos = _jw._card_combos  # noqa: SLF001
_orig_factored_action = _jw.FactoredAction


@functools.lru_cache(maxsize=4096)
def _cached_card_combos(legal: tuple[int, ...], lo: int, hi: int) -> list[tuple[int, ...]]:
    return _orig_card_combos(np.array(legal, dtype=np.int64), lo, hi)


def _fast_card_combos(legal_cards, min_select, max_select):
    return _cached_card_combos(tuple(int(c) for c in legal_cards), int(min_select), int(max_select))


@functools.lru_cache(maxsize=65536)
def _interned_factored_action(action_type, card_target=None, entity_target=None):
    return _orig_factored_action(action_type=action_type, card_target=card_target, entity_target=entity_target)


def install_fast_enumeration() -> None:
    """Speed audit, 19 Oct 2026: jackdaw rebuilds its action table after every step, and for the two
    card-select types (PlayHand, Discard) it re-enumerates the 218 combinations of the hand's indices
    with itertools and then builds 452 FactoredAction objects, about 0.6 ms of a 1.6 ms env step on the
    Linux box. Both are pure functions of their inputs: the combination list of (legal card indices,
    min, max), and FactoredAction a frozen dataclass. This caches the first and interns the second,
    process-wide, in jackdaw's module namespace. The tables are identical element for element (checked
    over 3,000 random steps and by a bit-identical 16,384-step training run); the legacy 200-combo
    dropout still draws from the same list with the same rng. BALATRO_FAST_ENUM=0 switches it off.
    jackdaw 42404f6 and later cache the card actions themselves (`_cached_card_actions`, upstream PR #27) and call
    `_card_combos` with a different signature, so there the patch is not installed (tests/test_fast_enumeration.py)."""
    if os.environ.get("BALATRO_FAST_ENUM", "1") in ("", "0") or hasattr(_jw, "_cached_card_actions"):
        return
    _jw._card_combos = _fast_card_combos  # noqa: SLF001
    _jw.FactoredAction = _interned_factored_action


_orig_card_actions = getattr(_jw, "_card_actions", None)  # 42404f6+ only


def _unfiltered_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng, required=None):
    return _orig_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng)


def install_full_card_table() -> None:
    """Wrapper note 6: build PlayHand/Discard blocks without jackdaw's Cerulean Bell filter (issue #31, 42404f6+), so
    action index k keeps meaning the k-th combo of the hand; RunWrapper.action_masks masks the combos without the
    forced card. jackdaw looks `_card_actions` up by module global at every enumeration. No-op on ca0c061, which
    has no filter (tests/test_forced_card.py)."""
    if _orig_card_actions is not None and "required" in inspect.signature(_orig_card_actions).parameters:
        _jw._card_actions = _unfiltered_card_actions  # noqa: SLF001


DEFAULT_ACTIONS = 500       # jackdaw's MAX_ACTIONS; run10 trains with 640 (audit item 1: no subsample past 500)


def set_action_space(actions: int) -> None:
    """Process-wide, like set_combo_budget: jackdaw reads MAX_ACTIONS at env construction (the Discrete
    space), at every action_masks() and at every enumeration. Envs of different sizes must not be used
    in the same process at the same time; RunWrapper.action_masks checks the size it was built with."""
    _jw.MAX_ACTIONS = int(actions)


def make_base_env(max_steps: int = 600, seed_prefix: str = "TRAIN", reward_shaping: bool = False,
                  full_combos: bool = True, actions: int = DEFAULT_ACTIONS) -> BalatroGymnasiumEnv:
    set_combo_budget(full_combos)
    set_action_space(actions)
    install_fast_enumeration()
    install_full_card_table()
    return BalatroGymnasiumEnv(
        adapter_factory=DirectAdapter,
        back_keys=["b_red"],
        stakes=[1],
        max_steps=max_steps,
        seed_prefix=seed_prefix,
        reward_shaping=reward_shaping,
    )


class RunWrapper(gym.Wrapper):
    """Idle-action masking + our reward + honest episode metrics."""

    def __init__(
        self,
        env: BalatroGymnasiumEnv,
        mask_idle: bool = True,
        r_blind: float = 1.0,
        r_ante: float = 1.0,
        r_win: float = 10.0,
        r_loss: float = -1.0,
        r_step: float = -0.02,
        r_truncation: float = 0.0,
        max_agent_steps: int | None = None,
    ) -> None:
        super().__init__(env)
        self.mask_idle = mask_idle
        self.r_blind, self.r_ante, self.r_win, self.r_loss, self.r_step = r_blind, r_ante, r_win, r_loss, r_step
        self.r_truncation = r_truncation              # note 8: the step cap is not a loss
        self.max_agent_steps = max_agent_steps        # note 8: cap on the agent's own decisions (None: the base env's cap)
        self.scripted = False                         # note 8: set by a controller around the steps it takes for the agent
        self._blinds = 0
        self._max_ante = 1
        self._prev_phase = ""
        self._won = False
        self._last_obs = None
        self._agent_steps = 0
        self._action_counts: Counter[str] = Counter()

    # --- state helpers -------------------------------------------------
    @property
    def raw_state(self) -> dict[str, Any]:
        return self.env._inner._adapter.raw_state  # noqa: SLF001 (jackdaw internals)

    def _ante(self) -> int:
        rr = self.raw_state.get("round_resets") or {}
        return int(rr.get("ante", 1))

    @property
    def action_table(self) -> list:
        return self.env._action_table  # noqa: SLF001 (jackdaw's live table; HandSummaryWrapper forwards the same)

    def _phase(self) -> str:
        ph = self.raw_state.get("phase")
        return ph.value if hasattr(ph, "value") else str(ph)

    # --- gym API -------------------------------------------------------
    def forced_card_index(self) -> int | None:
        """Cerulean Bell forces one hand card into every play/discard (engine _require_forced_card).
        jackdaw's action table ignores it, so a combo without that card raises inside step()."""
        for i, c in enumerate(self.raw_state.get("hand") or []):
            ability = getattr(c, "ability", None)
            if isinstance(ability, dict) and ability.get("forced_selection"):
                return i
        return None

    def action_masks(self) -> np.ndarray:
        mask = np.array(self.env.action_masks(), dtype=bool)
        if len(mask) != int(self.action_space.n):      # another env of a different size changed jackdaw's MAX_ACTIONS
            raise RuntimeError(f"action mask of size {len(mask)} for a Discrete({self.action_space.n}) env: set_action_space was changed under it")
        table = self.env._action_table  # noqa: SLF001
        if self.mask_idle:
            for i, fa in enumerate(table):
                if fa.action_type in IDLE_ACTION_TYPES:
                    mask[i] = False
            if not mask.any():  # never leave the agent with no legal move
                mask = np.array(self.env.action_masks(), dtype=bool)
        forced = self.forced_card_index()
        if forced is not None:  # wrapper note 6: only combos that include the forced card are legal
            for i, fa in enumerate(table):
                if fa.action_type in CARD_SELECT_TYPES and forced not in tuple(fa.card_target or ()):
                    mask[i] = False
        return mask

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self._blinds = 0
        self._max_ante = self._ante()
        self._prev_phase = self._phase()
        self._last_obs = obs
        self._won = False
        self._agent_steps = 0
        self._action_counts = Counter()
        return obs, info

    def _episode_end_info(self, info: dict[str, Any], won: bool) -> dict[str, Any]:
        info["run/blinds_beaten"] = self._blinds
        info["run/ante"] = self._max_ante
        info["run/won"] = won
        info["run/agent_steps"] = self._agent_steps
        info["run/action_counts"] = dict(self._action_counts)   # agent steps by jackdaw action type name
        return info

    def _dead_end_record(self, action: int) -> dict[str, Any]:
        rs, inner = self.raw_state, self.env._inner  # noqa: SLF001
        names = lambda key: [str(getattr(c, "key", None) or getattr(c, "name", None) or c) for c in (rs.get(key) or [])]  # noqa: E731
        return {
            "action": int(action), "table_len": len(self.env._action_table),  # noqa: SLF001
            "phase": self._phase(), "ante": self._ante(), "blind_on_deck": str(rs.get("blind_on_deck")),
            "blind": str(getattr(rs.get("blind"), "name", rs.get("blind"))), "dollars": rs.get("dollars"),
            "hand": len(rs.get("hand") or []), "hand_size": rs.get("hand_size"),
            "jokers": names("jokers"), "consumables": names("consumables"), "shop": len(rs.get("shop") or []),
            "seed_prefix": getattr(inner, "_seed_prefix", None), "episode_count": getattr(inner, "_episode_count", None),
            "step_count": getattr(inner, "_step_count", None),
        }

    def step(self, action: int):
        if int(action) >= len(self.env._action_table):  # noqa: SLF001
            # No legal action exists (or the policy picked an index past the table): the
            # simulator cannot continue, so end the episode here rather than crash.
            info = self._episode_end_info({"run/dead_end": self._dead_end_record(int(action))}, False)
            return self._last_obs, float(self.r_step), False, True, info
        if not self.scripted:                          # note 8: the agent's own decision
            self._agent_steps += 1
            self._action_counts[ActionType(int(self.env._action_table[int(action)].action_type)).name] += 1  # noqa: SLF001
        obs, _, terminated, truncated, info = self.env.step(action)
        self._last_obs = obs
        phase, ante = self._phase(), self._ante()
        reward = 0.0 if self.scripted else self.r_step
        if self.max_agent_steps is not None and self._agent_steps >= self.max_agent_steps and not terminated:
            truncated = True
        if self._prev_phase == PLAYING_PHASE and phase not in (PLAYING_PHASE, GAME_OVER_PHASE):
            self._blinds += 1
            reward += self.r_blind
        if ante > self._max_ante:
            reward += self.r_ante * (ante - self._max_ante)
            self._max_ante = ante
        # Wrapper note 7: jackdaw sets won=True when the Ante 8 boss falls, lets the run continue
        # (endless mode) and then overwrites won=False at the eventual game over, so a win was
        # invisible at episode end. The run is won at Ante 8: end the episode there, +10.
        if bool(self.raw_state.get("won", False)) and not terminated:
            terminated = True
            self._won = True
        won = self._won or bool(self.raw_state.get("won", False))
        if terminated:
            reward += self.r_win if won else self.r_loss
            self._episode_end_info(info, won)
        elif truncated:                                # note 8: cut by a step cap, not lost
            reward += self.r_truncation
            self._episode_end_info(info, won)
        self._prev_phase = phase
        return obs, float(reward), terminated, truncated, info


def run_wrapper_of(env: gym.Env) -> "RunWrapper":
    """The RunWrapper inside a wrapper stack (gymnasium 1.x wrappers do not forward attributes)."""
    e = env
    while not isinstance(e, RunWrapper):
        e = e.env
    return e


def make_env(seed_prefix: str = "TRAIN", max_steps: int = 600, full_combos: bool = True, hand_features: bool = False,
             actions: int = DEFAULT_ACTIONS, **wrapper_kwargs) -> gym.Env:
    env = RunWrapper(make_base_env(max_steps=max_steps, seed_prefix=seed_prefix, full_combos=full_combos, actions=actions), **wrapper_kwargs)
    if hand_features:
        from hand_features import HandSummaryWrapper  # scripts/hand_features.py (notebook entry 17)
        env = HandSummaryWrapper(env)
    return env
