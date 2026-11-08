"""Stage 0 (vi) PROTOTYPE (Rust 0.2.3 venv): CompatGymEnv as plan section 4 describes it.

Not the Stage 1 build. What it does:
  * PyAdapter: composition around DirectAdapter (not a DirectAdapter subclass), so upstream takes the
    Python-table path (BalatroEnvironment + _enumerate_actions in Python).
  * CompatGymEnv(max_free_moves=None, on_refusal="raise").
  * _enumerate_actions: a full copy of upstream 0.2.3 gymnasium_wrapper.py:512-571 with edits
      (a) types 21 (RerollBoss) and 22 (BuyAndUse) skipped;
      (b) idle types 15-20 enumerated under 42404f6's legality (action_space.py get_action_mask:
          SELECTING_HAND with >1 hand card: sorts and hand swaps; joker swaps in SELECTING_HAND and SHOP
          with >1 joker; nowhere else), not from the Rust mask. Disagreements are counted in IDLE_DISAGREE;
      (c) Aura expanded in place: one (t, e_idx, (i,)) per editionless hand card instead of the single
          untargeted entry, before the whole-table budget;
      (d) card budget and whole-table budget with 42404f6's numpy subsampler (rng.choice, sorted) on a
          np.random.default_rng made at construction, replaced by default_rng(seed) at a seeded reset.
  * The copy carries its own _card_combos, _cached_card_actions, _card_actions, _subsample and
    CARD_COMBO_BUDGET; install_full_card_table and set_combo_budget patch THIS module's globals.
  * set_action_space rebinds _jw.MAX_ACTIONS and _jw._MASK_TABLE (upstream's action_masks reads both).
"""
from __future__ import annotations

import collections
import math
import operator
from collections.abc import Sequence
from functools import lru_cache
from itertools import combinations
from typing import Any

import numpy as np

import jackdaw.env.gymnasium_wrapper as _jw
from jackdaw.env.game_interface import DirectAdapter
from jackdaw.env.game_spec import FactoredAction

LEGACY_COMBO_BUDGET = 200
FULL_COMBO_BUDGET = 218
DEFAULT_ACTIONS = 500
CARD_COMBO_BUDGET: int = LEGACY_COMBO_BUDGET  # read by the copy's _card_actions at call time

_SIMPLE_TYPES = _jw._SIMPLE_TYPES
_ENTITY_ONLY_TYPES = _jw._ENTITY_ONLY_TYPES
_CARD_ONLY_TYPES = _jw._CARD_ONLY_TYPES
_TARGETED_ENTITY_SOURCES = _jw._TARGETED_ENTITY_SOURCES
_target_action = _jw._target_action
_selection_sizes = _jw._selection_sizes

SKIPPED_TYPES = frozenset({21, 22})                 # edit (a)
IDLE_TYPES = frozenset({15, 16, 17, 18, 19, 20})    # edit (b)
SWAP_J_L, SWAP_J_R, SWAP_H_L, SWAP_H_R, SORT_RANK, SORT_SUIT = 15, 16, 17, 18, 19, 20

import os as _os
# NOT a plan measure: probe only. 0.2.3 offers SellJoker/SellConsumable at round_eval (mask.rs:191-195, G203);
# 42404f6 did not. VI_ROUND_EVAL_NO_SELL=1 drops them there, to show they are the only remaining difference.
ROUND_EVAL_NO_SELL = _os.environ.get("VI_ROUND_EVAL_NO_SELL") == "1"
AURA_EXPAND = True  # edit (c); False only in the parity check that the expansion is the sole difference
# Measured, not corrected: (phase, type) -> count of states where the Rust mask's idle entries differ from 42404f6's.
IDLE_DISAGREE: collections.Counter = collections.Counter()


# ---------------------------------------------------------------- 42404f6's helpers, copied (gymnasium_wrapper.py:72-153)
def _subsample(items: Sequence[Any], budget: int, rng: np.random.Generator) -> Sequence[Any]:
    """42404f6 gymnasium_wrapper.py:72-78: items if within budget, else rng.choice without replacement, sorted."""
    if len(items) <= budget:
        return items
    indices = rng.choice(len(items), size=budget, replace=False)
    indices.sort()
    return [items[i] for i in indices.tolist()]


def _card_combos(legal_cards, first, stop, required=None):
    result = []
    for k in range(first, stop):
        result.extend(combinations(legal_cards, k))
    if required is not None:
        result = [combo for combo in result if required in combo]
    return result


_CACHE_MAX_COMBOS = 1024
_CARD_ACTIONS_CACHE = 128


@lru_cache(maxsize=_CARD_ACTIONS_CACHE)
def _cached_card_actions(action_type, entity_target, legal_cards, first, stop, required):
    return tuple(
        FactoredAction(action_type=action_type, entity_target=entity_target, card_target=combo)
        for combo in _card_combos(legal_cards, first, stop, required)
    )


def _card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng, required=None):
    n = len(legal_cards)
    first, stop = _selection_sizes(n, min_select, max_select)
    if sum(math.comb(n, k) for k in range(max(first, 0), stop)) <= _CACHE_MAX_COMBOS:
        actions = _cached_card_actions(action_type, entity_target, legal_cards, first, stop, required)
        return _subsample(actions, CARD_COMBO_BUDGET, rng)
    combos = _subsample(_card_combos(legal_cards, first, stop, required), CARD_COMBO_BUDGET, rng)
    return [FactoredAction(action_type=action_type, entity_target=entity_target, card_target=combo) for combo in combos]


_orig_card_actions = _card_actions


def _unfiltered_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng, required=None):
    return _orig_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng)


# ---------------------------------------------------------------- the project's settings, pointed at the copy
def install_full_card_table() -> None:
    """Bell filter off (balatro_wrappers.py install_full_card_table), on the copy's global."""
    globals()["_card_actions"] = _unfiltered_card_actions


def set_combo_budget(full_combos: bool) -> None:
    global CARD_COMBO_BUDGET
    CARD_COMBO_BUDGET = FULL_COMBO_BUDGET if full_combos else LEGACY_COMBO_BUDGET


def set_action_space(actions: int) -> None:
    n = int(actions)
    _jw.MAX_ACTIONS = n
    _jw._MASK_TABLE = np.tri(n + 1, n, -1, dtype=np.bool_)


# ---------------------------------------------------------------- adapter
class PyAdapter:
    """Composition around DirectAdapter: upstream's isinstance/type checks see a non-DirectAdapter."""

    def __init__(self) -> None:
        self._inner = DirectAdapter()

    def reset(self, back_key, stake, seed, *, challenge=None):
        return self._inner.reset(back_key, stake, seed, challenge=challenge)

    def step(self, action):
        return self._inner.step(action)

    def get_legal_actions(self):
        return self._inner.get_legal_actions()

    @property
    def game(self):
        return self._inner.game

    @property
    def done(self):
        return self._inner.done

    @property
    def won(self):
        return self._inner.won


def py_idle_entries(phase: str, n_hand: int, n_jokers: int) -> dict[int, list[int] | None]:
    """42404f6 action_space.get_action_mask's idle legality: {type: entity indices, or None for untargeted}."""
    out: dict[int, list[int] | None] = {}
    if phase == "selecting_hand" and n_hand > 1:
        out[SORT_RANK] = None
        out[SORT_SUIT] = None
        out[SWAP_H_L] = list(range(1, n_hand))
        out[SWAP_H_R] = list(range(0, n_hand - 1))
    if phase in ("selecting_hand", "shop") and n_jokers > 1:
        out[SWAP_J_L] = list(range(1, n_jokers))
        out[SWAP_J_R] = list(range(0, n_jokers - 1))
    return out


def _phase_str(game) -> str:
    ph = game.phase
    return ph.value if hasattr(ph, "value") else str(ph)


class CompatGymEnv(_jw.BalatroGymnasiumEnv):
    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("adapter_factory", PyAdapter)
        kwargs.setdefault("max_free_moves", None)
        kwargs.setdefault("on_refusal", "raise")
        self._np_rng = np.random.default_rng()       # 42404f6 :238
        super().__init__(**kwargs)
        assert self._core is None, "PyAdapter must take the Python-table path"

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self._np_rng = np.random.default_rng(seed)  # 42404f6 :254; unseeded reset keeps the generator
        return super().reset(seed=seed, options=options)

    @property
    def live_game(self):
        return self._inner._adapter.game

    def _enumerate_actions(self, mask, info):
        actions: list[FactoredAction] = []
        type_mask = mask.type_mask
        legal_cards: tuple[int, ...] | None = None
        game = info["game"]
        rng = self._np_rng
        # edit (b): 42404f6's idle legality
        n_hand = len(mask.card_mask)
        py_idle = py_idle_entries(_phase_str(game), n_hand, len(game.jokers))
        rs_idle = {}
        for t in IDLE_TYPES:
            if t < len(type_mask) and type_mask[t]:
                if t in mask.entity_masks:
                    rs_idle[t] = np.nonzero(mask.entity_masks[t])[0].tolist()
                elif t in _SIMPLE_TYPES:
                    rs_idle[t] = None
        if rs_idle != py_idle:
            IDLE_DISAGREE[(_phase_str(game), tuple(sorted(set(rs_idle) ^ set(py_idle))) or "entities")] += 1

        for t in range(len(type_mask)):
            if t in SKIPPED_TYPES:                    # edit (a)
                continue
            if t in IDLE_TYPES:                       # edit (b)
                if t not in py_idle:
                    continue
                ents = py_idle[t]
                if ents is None:
                    actions.append(_target_action(t))
                else:
                    for idx in ents:
                        actions.append(_target_action(t, idx))
                continue
            if not type_mask[t]:
                continue
            if ROUND_EVAL_NO_SELL and t in (9, 10) and _phase_str(game) == "round_eval":
                continue

            if t in _SIMPLE_TYPES:
                actions.append(_target_action(t))

            elif t in _ENTITY_ONLY_TYPES:
                if t in mask.entity_masks:
                    for idx in np.nonzero(mask.entity_masks[t])[0].tolist():
                        actions.append(_target_action(t, idx))

            elif t in _CARD_ONLY_TYPES:
                if legal_cards is None:
                    legal_cards = tuple(np.nonzero(mask.card_mask)[0].tolist())
                min_select, max_select = mask.min_card_select, mask.max_card_select
                actions.extend(
                    _card_actions(t, None, legal_cards, min_select, max_select, rng, mask.forced_card)
                )

            elif t in _TARGETED_ENTITY_SOURCES:
                if t in mask.entity_masks:
                    legal_entities = np.nonzero(mask.entity_masks[t])[0].tolist()
                    area = _TARGETED_ENTITY_SOURCES[t]
                    for e_idx in legal_entities:
                        try:
                            target_info = game._g.consumable_target_info(area, e_idx)
                        except ValueError:
                            continue
                        min_cards, max_cards, needs = target_info
                        if needs:
                            if legal_cards is None:
                                legal_cards = tuple(np.nonzero(mask.card_mask)[0].tolist())
                            actions.extend(_card_actions(t, e_idx, legal_cards, min_cards, max_cards, rng))
                        elif AURA_EXPAND and _is_aura(game, area, e_idx):    # edit (c)
                            for i, c in enumerate(game.hand):
                                if c.edition is None:
                                    actions.append(FactoredAction(action_type=t, entity_target=e_idx, card_target=(i,)))
                        else:
                            actions.append(_target_action(t, e_idx))

        if len(actions) > _jw.MAX_ACTIONS:
            actions = _subsample(actions, _jw.MAX_ACTIONS, rng)
        return actions


def _is_aura(game, area: str, e_idx: int) -> bool:
    cards = game.consumables if area == "consumables" else game.pack_cards
    return e_idx < len(cards) and cards[e_idx].key == "c_aura"


def make_base_env(max_steps: int = 600, seed_prefix: str = "TRAIN", full_combos: bool = True,
                  actions: int = DEFAULT_ACTIONS) -> CompatGymEnv:
    """The prototype's make_base_env: project settings applied to the copy's globals."""
    set_combo_budget(full_combos)
    set_action_space(actions)
    install_full_card_table()
    return CompatGymEnv(back_keys=["b_red"], stakes=[1], max_steps=max_steps, seed_prefix=seed_prefix,
                        reward_shaping=False)


def table_for_game(env: CompatGymEnv, game, rng: np.random.Generator):
    """The prototype's table for an arbitrary (e.g. transferred) Game, with the given numpy generator.
    Mask built exactly as BalatroEnvironment.reset does (env_view, vanilla legality, free moves allowed)."""
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
    _obs, mask, _state, _splits = _rust_view(game._g.env_view("vanilla", True))
    gmask = _action_mask_to_game(mask)
    env._np_rng = rng
    return env._enumerate_actions(gmask, {"game": game}), gmask
