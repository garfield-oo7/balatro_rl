"""CompatGymEnv: jackdaw 0.2.3's Gymnasium env on the Python-table path, with 42404f6's action table.

Stage 1 of the jackdaw Rust port (plan section 4, `notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:338-383`),
promoted from the Stage 0 (vi) prototype `notes/decisions/rust_port/stage0/vi/compat_env.py`. Pinned to the official
0.2.3 wheel; the 42404f6 side is the frozen checkout `pre-rust-port`.

* `PyAdapter` wraps upstream's `DirectAdapter` by composition, so upstream takes the Python-table path
  (`BalatroEnvironment` + `_enumerate_actions` in Python) instead of the Rust fast path.
* `CompatGymEnv(max_free_moves=None, on_refusal="raise")`: 42404f6 had no free-move cap and raised on a refused action.
* `_enumerate_actions` is a full copy of upstream 0.2.3 `gymnasium_wrapper.py:512-571` with five compatibility edits:
    (a) types 21 (RerollBoss) and 22 (BuyAndUse) skipped (42404f6 had no such actions); obs v3 enumerates them
        (v3 build plan 2.4), at their type position after every other type;
    (b) idle types 15-20 enumerated under 42404f6's legality (`action_space.get_action_mask`), not the Rust mask (G206);
    (c) Aura expanded in place: one (t, e, (i,)) per editionless hand card instead of the single untargeted entry,
        before the whole-table budget (allowed difference 2, owner);
    (d) the card budget and the whole-table budget with 42404f6's numpy subsampler (`rng.choice`, sorted) on a
        `np.random.default_rng` made at construction and replaced by `default_rng(seed)` at a seeded reset;
    (e) no SellJoker / SellConsumable at round eval (G203 is never admitted; `stage0.md:218-222`).
* The copy carries its own `_card_combos`, `_cached_card_actions`, `_card_actions`, `_subsample` and
  `CARD_COMBO_BUDGET`; `install_full_card_table` and `set_combo_budget` patch THIS module's globals, never upstream's.
* `set_action_space` rebinds `_jw.MAX_ACTIONS` and `_jw._MASK_TABLE` (upstream's `action_masks` reads both).
* `step` is a copy of upstream's Python-path step (`gymnasium_wrapper.py:360-389`) that also surfaces
  `info["not_ported"]` (upstream drops it, facts F7) and counts it in `not_ported_count` (gate T9: 0 on parity runs).
* The last `GameActionMask` is kept (`last_mask`: `forced_card` for RunWrapper's cache), and the hand view is read at
  most once per reset/step through `hand_view()` (shared by the Aura expansion and RunWrapper's cache, test K2).
* The base observation goes through `obs_compat.ObsCompat` (Stage 1 decision 2): the `global` timing columns are
  rebuilt to 42404f6's values outside a round.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from functools import lru_cache
from itertools import combinations
from typing import Any

import numpy as np

import jackdaw.env.gymnasium_wrapper as _jw
from jackdaw.env.game_interface import DirectAdapter, game_state
from jackdaw.env.game_spec import FactoredAction
from jackdaw.env.rewards import Transition

from obs_compat import ObsCompat

LEGACY_COMBO_BUDGET = 200   # jackdaw's default: random dropout of 18 combos per step
FULL_COMBO_BUDGET = 218     # C(8,1)+...+C(8,5): every combo of an 8-card hand
DEFAULT_ACTIONS = 500       # jackdaw's MAX_ACTIONS; run10 trains with 640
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
SELL_TYPES = frozenset({9, 10})                     # edit (e): SellJoker, SellConsumable
AURA_KEY = "c_aura"
# Edit (c) switch. True in every env; False only in the parity check that the expansion is the sole difference.
AURA_EXPAND = True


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
    """The Bell filter off: every combo, the forced card left to RunWrapper's mask (balatro_wrappers note 6)."""
    return _orig_card_actions(action_type, entity_target, legal_cards, min_select, max_select, rng)


# ---------------------------------------------------------------- the project's settings, pointed at the copy
def install_full_card_table() -> None:
    """Bell filter off (balatro_wrappers note 6), on the copy's global. Upstream's `_jw._card_actions` is untouched."""
    globals()["_card_actions"] = _unfiltered_card_actions


def set_combo_budget(full_combos: bool) -> None:
    """Process-wide, on the copy's global (upstream's `_jw.CARD_COMBO_BUDGET` is untouched)."""
    global CARD_COMBO_BUDGET
    CARD_COMBO_BUDGET = FULL_COMBO_BUDGET if full_combos else LEGACY_COMBO_BUDGET


def set_action_space(actions: int) -> None:
    """Process-wide: upstream reads MAX_ACTIONS at construction (the Discrete space), in `_enumerate_actions` and in
    `action_masks`, which indexes the precomputed `_MASK_TABLE` built at import for 500 (facts F2). Both are rebound."""
    n = int(actions)
    _jw.MAX_ACTIONS = n
    if _jw._MASK_TABLE.shape != (n + 1, n):
        _jw._MASK_TABLE = np.tri(n + 1, n, -1, dtype=np.bool_)


# ---------------------------------------------------------------- adapter
class PyAdapter:
    """Composition around DirectAdapter: upstream's isinstance/type checks see a non-DirectAdapter, so the env takes
    the Python-table path and `BalatroEnvironment.step` calls `adapter.step(engine action)`."""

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


def phase_str(game) -> str:
    ph = game.phase
    return ph.value if hasattr(ph, "value") else str(ph)


class CompatGymEnv(_jw.BalatroGymnasiumEnv):
    """Upstream's env with 42404f6's action table (module docstring). Python-table path only."""

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("adapter_factory", PyAdapter)
        kwargs.setdefault("max_free_moves", None)
        kwargs.setdefault("on_refusal", "raise")
        from public_view import check_version
        self.obs_version = check_version(kwargs.pop("obs_version", "v1"))   # shop09 S9: v2/v3 reseed the table RNG per reset
        from v3_shapes import check_hand_cap, max_counts_v3
        self.hand_cap = check_hand_cap(kwargs.pop("hand_cap", 8), self.obs_version)   # v3.1: 16 hand rows (v3 only)
        self.max_counts_v3 = max_counts_v3(self.hand_cap)
        self._np_rng = np.random.default_rng()       # 42404f6 gymnasium_wrapper.py:238
        self._hand_memo: tuple | None = None
        self.last_mask = None                         # the last GameActionMask (reset or step)
        self.not_ported_count = 0                     # gate T9
        self.table_subsampled = 0                     # obs v3: states whose table was subsampled this episode
        self.hand_reads = 0                           # Game.hand reads through hand_view (test K2)
        self.obs_compat = ObsCompat()
        super().__init__(**kwargs)
        if self._core is not None:
            raise TypeError("CompatGymEnv needs the Python-table path (an adapter that is not a DirectAdapter)")
        if self.obs_version == "v3":                  # v3 build plan 2.1: 8 jokers, 4 consumables (see _build_obs)
            if not self.copy:
                raise ValueError("obs v3 needs copy=True (the wheel's copy=False buffers have the v1 entity caps)")
            self.observation_space = v3_base_space(self.observation_space, self.max_counts_v3)

    # --- per-step reads -------------------------------------------------
    @property
    def live_game(self):
        """The live run (jackdaw.core.Game); a new object after every reset (facts F6)."""
        return self._inner._adapter.game  # noqa: SLF001

    def hand_view(self) -> tuple:
        """`Game.hand` (a JSON view, about 185 us), read at most once per reset/step."""
        if self._hand_memo is None:
            self.hand_reads += 1
            self._hand_memo = tuple(self.live_game.hand)
        return self._hand_memo

    # --- gym API ----------------------------------------------------------
    def reset(self, *, seed=None, options=None):
        if self.obs_version in ("v2", "v3"):            # shop09 S9: one constant at every reset, never the deal
            from public_view import S9_SEED
            self._np_rng = np.random.default_rng(S9_SEED)
        elif seed is not None:
            self._np_rng = np.random.default_rng(seed)  # 42404f6 :254; an unseeded reset keeps the generator
        self._hand_memo = None
        self.obs_compat.new_episode()
        self.table_subsampled = 0
        obs, info = super().reset(seed=seed, options=options)  # calls _enumerate_actions, which keeps the mask
        self.obs_compat.apply(obs["global"], self.live_game)
        return obs, info

    def step(self, action: int):
        """Upstream 0.2.3 gymnasium_wrapper.py:360-389 (Python path), plus `info["not_ported"]` and the compat
        observation. On a refused action under on_refusal="raise" the engine's IllegalActionError leaves this method
        before anything changed."""
        assert self._inner is not None
        factored = self._action_table[action]
        game_obs, terminated, truncated, game_mask, info = self._inner.step(factored)
        self._hand_memo = None
        self.last_mask = game_mask

        transition = Transition.from_step(factored, terminated, truncated, info)
        reward = self._compute_reward(transition)

        self._episode_max_ante = max(self._episode_max_ante, transition.curr.ante)
        if transition.blind_beaten:
            self._episode_blinds_beaten += 1

        if not (terminated or truncated):
            self._action_table = self._enumerate_actions(game_mask, info)
        else:
            self._action_table = []

        obs = self._output(self._build_obs(game_obs))
        self.obs_compat.apply(obs["global"], self.live_game, prev_state=info.get("prev_state"),
                              action_type=int(factored.action_type))
        step_info: dict[str, Any] = {"action_mask": self._output_mask()}
        if "not_ported" in info:                      # facts F7: upstream's Python path drops it
            step_info["not_ported"] = info["not_ported"]
            self.not_ported_count += 1
        if terminated or truncated:
            step_info["balatro/ante_reached"] = self._episode_max_ante
            step_info["balatro/rounds_beaten"] = self._episode_blinds_beaten
            step_info["balatro/won"] = self._inner.episode_won
            if "refused" in info:
                step_info["balatro/refused"] = info["refused"]
        return obs, reward, terminated, truncated, step_info

    def _build_obs(self, game_obs):
        """Upstream's `_build_obs`; under v3 the joker and consumable arrays keep `MAX_COUNTS_V3` rows (the hand
        `hand_cap`, v3.1). The wheel's encoder (`env_view`, `Encoder::encode`) returns every row of every area, so the
        extra rows are the wheel's own encoding; upstream's caps (8 hand cards, 5 jokers, 2 consumables) are only the
        padding here."""
        if self.obs_version != "v3":
            return super()._build_obs(game_obs)
        obs: dict[str, np.ndarray] = {"global": game_obs.global_context.astype(np.float32)}
        counts: list[int] = []
        for (name, _, feat_dim), cap in zip(_jw._ENTITY_INFO, self.max_counts_v3):
            arr = game_obs.entities.get(name)
            padded = np.zeros((cap, feat_dim), dtype=np.float32)
            n = 0 if arr is None else min(arr.shape[0], cap)
            if n:
                padded[:n] = arr[:n]
            counts.append(n)
            obs[name] = padded
        obs["entity_counts"] = np.array(counts, dtype=np.float32)
        return obs

    # --- the action table -------------------------------------------------
    def _enumerate_actions(self, mask, info):
        self.last_mask = mask
        actions: list[FactoredAction] = []
        type_mask = mask.type_mask
        legal_cards: tuple[int, ...] | None = None
        game = info["game"]
        rng = self._np_rng
        phase = phase_str(game)
        py_idle = py_idle_entries(phase, len(mask.card_mask), len(game.jokers))  # edit (b)

        for t in range(len(type_mask)):
            if t in SKIPPED_TYPES and self.obs_version != "v3":    # edit (a); v3 build plan 2.4 enumerates them
                continue
            if t in IDLE_TYPES:                       # edit (b)
                ents = py_idle.get(t, False)
                if ents is None:
                    actions.append(_target_action(t))
                elif ents:
                    actions.extend(_target_action(t, idx) for idx in ents)
                continue
            if not type_mask[t]:
                continue
            if t in SELL_TYPES and phase == "round_eval":   # edit (e)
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
                actions.extend(_card_actions(t, None, legal_cards, min_select, max_select, rng, mask.forced_card))

            elif t in _TARGETED_ENTITY_SOURCES:
                if t in mask.entity_masks:
                    legal_entities = np.nonzero(mask.entity_masks[t])[0].tolist()
                    area = _TARGETED_ENTITY_SOURCES[t]
                    for e_idx in legal_entities:
                        try:
                            target_info = game._g.consumable_target_info(area, e_idx)  # noqa: SLF001 (as upstream)
                        except ValueError:
                            continue
                        min_cards, max_cards, needs = target_info
                        if needs:
                            if legal_cards is None:
                                legal_cards = tuple(np.nonzero(mask.card_mask)[0].tolist())
                            actions.extend(_card_actions(t, e_idx, legal_cards, min_cards, max_cards, rng))
                        elif AURA_EXPAND and _is_aura(game, area, e_idx):    # edit (c)
                            for i, c in enumerate(self._hand_for(game)):
                                if c.edition is None:
                                    actions.append(FactoredAction(action_type=t, entity_target=e_idx, card_target=(i,)))
                        else:
                            actions.append(_target_action(t, e_idx))

        if len(actions) > _jw.MAX_ACTIONS and self.obs_version == "v3":
            # v3 build plan 2.2: PlayHand/Discard (the first entries, in type order) never move; only the rest is
            # subsampled (native twin: table.rs `enumerate_v3`)
            keep = sum(1 for a in actions if int(a.action_type) <= 1)
            actions = list(actions[:keep]) + list(_subsample(actions[keep:], _jw.MAX_ACTIONS - keep, rng))
            self.table_subsampled += 1
        elif len(actions) > _jw.MAX_ACTIONS:
            actions = _subsample(actions, _jw.MAX_ACTIONS, rng)
        return actions

    def _hand_for(self, game) -> tuple:
        """The hand of `game`: through the per-step memo when it is the live run."""
        try:
            live = self.live_game
        except RuntimeError:
            live = None
        return self.hand_view() if game is live else tuple(game.hand)


def v3_base_space(space, caps: tuple[int, ...] | None = None):
    """The base observation space with the v3 entity caps (`v3_shapes.MAX_COUNTS_V3`, or `caps`, e.g.
    `max_counts_v3(16)`): joker (8, 15), consumable (4, 7), entity_counts high [8, 8, 4, 10, 5]; every other key as
    upstream builds it."""
    import gymnasium as gym
    from v3_shapes import MAX_COUNTS_V3
    caps = MAX_COUNTS_V3 if caps is None else caps
    s = dict(space.spaces)
    for (name, _, feat_dim), cap in zip(_jw._ENTITY_INFO, caps):
        s[name] = gym.spaces.Box(-np.inf, np.inf, shape=(cap, feat_dim), dtype=np.float32)
    s["entity_counts"] = gym.spaces.Box(low=0, high=np.array(caps, dtype=np.float32), shape=(len(caps),),
                                        dtype=np.float32)
    return gym.spaces.Dict(s)


def _is_aura(game, area: str, e_idx: int) -> bool:
    cards = game.consumables if area == "consumables" else game.pack_cards
    return e_idx < len(cards) and cards[e_idx].key == AURA_KEY


def table_for_game(env: CompatGymEnv, game, rng: np.random.Generator):
    """Test and diagnostic tool: the table CompatGymEnv builds for an arbitrary (e.g. transferred) Game with the given
    numpy generator, the mask built as BalatroEnvironment.reset does (env_view, vanilla legality, free moves allowed).
    Leaves the env's own run alone (its generator is restored afterwards)."""
    from jackdaw.env.balatro_env import _action_mask_to_game, _rust_view
    _obs, mask, _state, _splits = _rust_view(game._g.env_view("vanilla", True))  # noqa: SLF001
    gmask = _action_mask_to_game(mask)
    saved, saved_mask = env._np_rng, env.last_mask  # noqa: SLF001
    env._np_rng = rng  # noqa: SLF001
    try:
        table = env._enumerate_actions(gmask, {"game": game})  # noqa: SLF001
    finally:
        env._np_rng, env.last_mask = saved, saved_mask  # noqa: SLF001
    return table, gmask


__all__ = ["CompatGymEnv", "PyAdapter", "set_action_space", "set_combo_budget", "install_full_card_table",
           "table_for_game", "game_state", "LEGACY_COMBO_BUDGET", "FULL_COMBO_BUDGET", "DEFAULT_ACTIONS"]
