"""The run07/run10 env on the native Rust route (decision 21, `notes/decisions/rust_port/native_obs/plan.md`).

`make_native_env(...)` mirrors `evaluate.make_env(honest_menu=True)` (run07, 500 actions) and
`evaluate.make_env(honest_menu=True, discard_menu=True, actions=640)` (run10), and with `shop_actions=True` (and
`shop_cap`) shop02/shop03's `evaluate.make_env(..., shop_actions=True)` (piece S: `obs["shop_actions"]` as
`rust_shop_view.ShopActionsWrapper` on `jackdaw-rust-upgrade` 9a990be builds it): the same `gymnasium.spaces.Dict`
(keys, shapes, dtypes, Box bounds) and `Discrete(A)`, with the whole stack stepped inside `balatro_native`
(built from `native/`, see `notes/decisions/rust_port/native_obs/pieces/A.md`).

Status: pieces A-E and O are merged (each proven on its fixtures, pieces/*.md); the end-to-end gates
(G2-G9, plan.md section 10) decide whether the env may be used. The shop rows: piece S (pieces/S.md).

Every array `reset`, `step` and `action_masks` return is freshly allocated (no buffer reused across calls).

Usage:
    from native_env import make_native_env
    env = make_native_env(seed_prefix="EVAL", honest_menu=True, discard_menu=True, actions=640)
    obs, info = env.reset(seed=785001)
"""
from __future__ import annotations

import gymnasium as gym
import numpy as np

import balatro_native as bn
from v3_shapes import (
    ACTIONS_V3, D_V3, HAND_ROWS_V31, check_hand_cap, hand_move_spaces_v3, hand_refs_space, max_counts_v3,
    move_spaces_v3, shop_spaces_v3, tarot_spaces_v3,
)

STUB_PIECES: tuple[str, ...] = ()   # every piece (A-E, O) merged; integration gates in plan.md

_MAX_COUNTS = [8, 5, 2, 10, 5]
SHOP_ROWS, SHOP_FEATURES = 32, 62     # shop_view.N_ROWS, N_FEATURES
OBS_VERSIONS = ("v1", "v2", "v3")      # public_view.OBS_VERSIONS (shop09: "v2" = native public.rs; v3 builds on v2)
REWARD_MODES = ("legacy", "v3")        # balatro_wrappers.REWARD_MODES (v3 build plan 2.5)
_WIDTHS = [("hand_card", 15), ("joker", 15), ("consumable", 7), ("shop_item", 9), ("pack_card", 15)]


def native_shop_cap(shop_actions: bool, shop_cap: int | None, obs_version: str) -> int | None:
    """The module's `shop_cap` argument: `evaluate.make_env`'s `shop_cap or N_ROWS` with `shop_actions` (v1/v2), None
    otherwise. Obs v3 has no row cap (its shop keys are references, build plan 2.2) and refuses one."""
    if obs_version == "v3":
        if shop_cap:
            raise ValueError("obs v3 has no shop row cap (shop_base/shop_cards/shop_refs, build plan 2.2); leave shop_cap unset")
        return None
    return (shop_cap or SHOP_ROWS) if shop_actions else None


def observation_space(actions: int, discard_menu: bool, shop_rows: int | None = None,
                      shop_swaps: bool = False, obs_version: str = "v1", v3_shop: bool = False,
                      hand_cap: int = 8, joker_moves: bool = False, tarot_steps: bool = False,
                      hand_moves: bool = False) -> gym.spaces.Dict:
    """The Python stack's observation space: CompatGymEnv's (`jd env/gymnasium_wrapper.py`) plus
    HandSummaryWrapper's keys (`scripts/hand_features.py:209-221`), plus ShopActionsWrapper's `shop_actions`
    (`shop_rows` rows of 62, of 63 with `shop_swaps`, shop08) when `shop_rows` is not None. Under v3: 8 jokers,
    4 consumables and the `v3` key (v3 build plan 2.1); with `v3_shop` the shop keys `shop_base`, `shop_cards`,
    `shop_refs` (2.2) instead of `shop_actions`. `hand_cap=32` (v3.1): 32 hand rows and the `hand_refs` key."""
    v3 = obs_version == "v3"
    caps = max_counts_v3(hand_cap) if v3 else _MAX_COUNTS
    s: dict[str, gym.spaces.Space] = {"global": gym.spaces.Box(-np.inf, np.inf, shape=(235,), dtype=np.float32)}
    for (name, w), n in zip(_WIDTHS, caps):
        s[name] = gym.spaces.Box(-np.inf, np.inf, shape=(n, w), dtype=np.float32)
    s["entity_counts"] = gym.spaces.Box(low=0, high=np.array(caps, dtype=np.float32), shape=(5,),
                                        dtype=np.float32)
    s["hand_summary"] = gym.spaces.Box(low=0.0, high=3.0, shape=(61,), dtype=np.float32)
    s["menu"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    s["menu_high"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    s["menu_hidden"] = gym.spaces.Box(low=0.0, high=1.0, shape=(actions,), dtype=np.float32)
    if discard_menu:
        s["menu_discard"] = gym.spaces.Box(low=0.0, high=1.0, shape=(actions,), dtype=np.float32)
        s["menu_discard_ratio"] = gym.spaces.Box(low=0.0, high=3.0, shape=(actions,), dtype=np.float32)
    if shop_rows is not None:
        s["shop_actions"] = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(shop_rows, SHOP_FEATURES + int(shop_swaps)),
                                          dtype=np.float32)
    if v3_shop:
        s.update(shop_spaces_v3(actions))
    if v3:
        s["v3"] = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(D_V3,), dtype=np.float32)
    if hand_cap == HAND_ROWS_V31:
        s["hand_refs"] = hand_refs_space()
    if joker_moves:
        s.update(move_spaces_v3(actions))
    if tarot_steps:
        s.update(tarot_spaces_v3())
    if hand_moves:
        s.update(hand_move_spaces_v3(actions))
    return gym.spaces.Dict(s)


def config_kwargs(obs_version: str = "v1", reward_mode: str = "legacy", shop_visit_cap: int | None = None,
                  hand_cap: int = 8, joker_moves: bool = False, tarot_steps: bool = False,
                  hand_moves: bool = False) -> dict:
    """The keyword arguments the native constructors get beyond the pre-shop09 ones: only the non-default values, so a
    v1/v2 legacy env makes exactly the old call. Checks each value as the Python route does."""
    if obs_version not in OBS_VERSIONS:
        raise ValueError(f"obs_version must be one of {OBS_VERSIONS}, got {obs_version!r}")
    if reward_mode not in REWARD_MODES:
        raise ValueError(f"reward_mode must be one of {REWARD_MODES}, got {reward_mode!r}")
    if shop_visit_cap is not None and (isinstance(shop_visit_cap, bool) or not isinstance(shop_visit_cap, int)
                                       or shop_visit_cap < 1):
        raise ValueError("shop_visit_cap must be None or at least 1")
    check_hand_cap(hand_cap, obs_version)
    if joker_moves and obs_version != "v3":
        raise ValueError("joker_moves needs obs v3")
    if tarot_steps and obs_version != "v3":
        raise ValueError("tarot_steps needs obs v3")
    if hand_moves and obs_version != "v3":
        raise ValueError("hand_moves needs obs v3")
    kw: dict = {}
    if obs_version != "v1":
        kw["obs_version"] = obs_version
    if reward_mode != "legacy":
        kw["reward_mode"] = reward_mode
    if shop_visit_cap is not None:
        kw["shop_visit_cap"] = shop_visit_cap
    if hand_cap != 8:
        kw["hand_cap"] = hand_cap
    if joker_moves:
        kw["joker_moves"] = True
    if tarot_steps:
        kw["tarot_steps"] = True
    if hand_moves:
        kw["hand_moves"] = True
    return kw


class NativeEnv(gym.Env):
    """One native env. `reset(seed=None)`: a seeded reset plays game seed `str(seed)` with the table RNG
    `default_rng(seed)`; an unseeded one plays `f"{seed_prefix}_{n}"` (n counts every reset) and keeps the RNG."""

    metadata = {"render_modes": []}

    def __init__(self, seed_prefix: str = "EVAL", honest_menu: bool = True, discard_menu: bool = False,
                 actions: int = 500, max_steps: int = 600, discard_draws: int = 6, rng_seed: int | None = None,
                 shop_actions: bool = False, shop_cap: int | None = None, shop_swaps: bool = False, *,
                 obs_version: str = "v1", reward_mode: str = "legacy", shop_visit_cap: int | None = None,
                 hand_cap: int = 8, joker_moves: bool = False, tarot_steps: bool = False,
                 hand_moves: bool = False):
        super().__init__()
        kw = config_kwargs(obs_version, reward_mode, shop_visit_cap, hand_cap, joker_moves, tarot_steps, hand_moves)   # v1 legacy: the pre-shop09 call
        if tarot_steps and not shop_actions:
            raise ValueError("tarot_steps needs obs v3 with shop_actions=True")
        if hand_moves and not shop_actions:
            raise ValueError("hand_moves needs obs v3 with shop_actions=True")
        if obs_version == "v3" and shop_swaps:
            raise ValueError("obs v3 refuses shop_swaps (column 62 is BUYUSE under v3; swaps stay masked)")
        if obs_version == "v3" and actions != ACTIONS_V3:
            raise ValueError(f"obs v3 needs actions={ACTIONS_V3} (v3_shapes.ACTIONS_V3), got {actions}")
        if shop_swaps and not shop_actions:
            raise ValueError("shop_swaps needs shop_actions (the SWAP column lives in the shop rows)")
        if shop_swaps and (shop_cap or SHOP_ROWS) != SHOP_ROWS:   # the rule's MAX_INDEX is the head's 32 rows
            raise ValueError("shop_swaps needs the default 32 shop rows")
        if not honest_menu:
            raise ValueError("only honest_menu=True (the run07/run10 envs) is ported")
        rows = native_shop_cap(shop_actions, shop_cap, obs_version)    # evaluate.make_env's cap (v1/v2)
        v3_shop = shop_actions and obs_version == "v3"
        self._env = bn.NativeEnv(seed_prefix, actions, max_steps, honest_menu, discard_menu, discard_draws, rng_seed,
                                 shop_actions, rows, shop_swaps, **kw)
        self.observation_space = observation_space(actions, discard_menu, rows, shop_swaps, obs_version, v3_shop,
                                                   hand_cap, joker_moves, tarot_steps, hand_moves)
        self.action_space = gym.spaces.Discrete(actions)
        self._shapes = bn.shapes(actions, discard_menu, rows, shop_swaps, obs_version, v3_shop, hand_cap,
                                 joker_moves, tarot_steps, hand_moves)
        self.shop_swaps = shop_swaps
        self.seed_prefix = seed_prefix
        self.obs_version = obs_version
        self.reward_mode = reward_mode
        self.shop_visit_cap = shop_visit_cap
        self.hand_cap = hand_cap
        self.joker_moves = bool(joker_moves)
        self.tarot_steps = bool(tarot_steps)
        self.hand_moves = bool(hand_moves)

    def reset(self, *, seed: int | None = None, options=None):
        super().reset(seed=seed)
        raw, info = self._env.reset(None if seed is None else int(seed))
        return bn.as_arrays(raw, self._shapes), bn.as_info(info)

    def step(self, action):
        raw, reward, term, trunc, info = self._env.step(int(action))
        return bn.as_arrays(raw, self._shapes), float(reward), bool(term), bool(trunc), bn.as_info(info)

    def action_masks(self) -> np.ndarray:
        return np.frombuffer(self._env.action_masks(), dtype=np.uint8).astype(bool)

    def inject_snapshot(self, text: str) -> dict:
        """G9 injection only (`notes/decisions/rust_port/native_obs/build/inject_steps.py`): `replace_state(text)` on the
        live game, then the stack's refresh (`NativeEnv::inject_snapshot`); returns the refreshed observation."""
        return bn.as_arrays(self._env.inject_snapshot(text), self._shapes)

    def table_tuples(self) -> list:
        return [[t, e, None if c is None else list(c)] for t, e, c in self._env.table_tuples()]

    @property
    def episode_count(self) -> int:
        """Resets so far; the next unseeded reset plays `f"{seed_prefix}_{episode_count}"`."""
        return self._env.episode_count

    @episode_count.setter
    def episode_count(self, n: int) -> None:
        """v3 build plan 2.7 (exact resume): set the counter, so the next unseeded reset plays deal `n`."""
        self._env.episode_count = int(n)

    # read-outs for tests and the oracle
    @property
    def native(self):
        return self._env


def make_native_env(seed_prefix: str = "EVAL", honest_menu: bool = True, discard_menu: bool = False,
                    actions: int = 500, max_steps: int = 600, shop_actions: bool = False,
                    shop_cap: int | None = None, shop_swaps: bool = False, *, obs_version: str = "v1",
                    reward_mode: str = "legacy", shop_visit_cap: int | None = None, hand_cap: int = 8,
                    joker_moves: bool = False, tarot_steps: bool = False, hand_moves: bool = False) -> NativeEnv:
    return NativeEnv(seed_prefix=seed_prefix, honest_menu=honest_menu, discard_menu=discard_menu, actions=actions,
                     max_steps=max_steps, shop_actions=shop_actions, shop_cap=shop_cap, shop_swaps=shop_swaps,
                     obs_version=obs_version, reward_mode=reward_mode, shop_visit_cap=shop_visit_cap, hand_cap=hand_cap,
                     joker_moves=joker_moves, tarot_steps=tarot_steps, hand_moves=hand_moves)
