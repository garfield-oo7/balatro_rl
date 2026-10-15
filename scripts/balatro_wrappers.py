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
"""
from __future__ import annotations

from typing import Any

import gymnasium as gym
import numpy as np

from jackdaw.env import BalatroGymnasiumEnv, DirectAdapter

# Action types (jackdaw spec order) that never change the game outcome.
IDLE_ACTION_TYPES = frozenset({15, 16, 17, 18, 19, 20})
PLAYING_PHASE = "selecting_hand"
GAME_OVER_PHASE = "game_over"


def make_base_env(max_steps: int = 600, seed_prefix: str = "TRAIN", reward_shaping: bool = False) -> BalatroGymnasiumEnv:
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
    ) -> None:
        super().__init__(env)
        self.mask_idle = mask_idle
        self.r_blind, self.r_ante, self.r_win, self.r_loss, self.r_step = r_blind, r_ante, r_win, r_loss, r_step
        self._blinds = 0
        self._max_ante = 1
        self._prev_phase = ""

    # --- state helpers -------------------------------------------------
    @property
    def raw_state(self) -> dict[str, Any]:
        return self.env._inner._adapter.raw_state  # noqa: SLF001 (jackdaw internals)

    def _ante(self) -> int:
        rr = self.raw_state.get("round_resets") or {}
        return int(rr.get("ante", 1))

    def _phase(self) -> str:
        ph = self.raw_state.get("phase")
        return ph.value if hasattr(ph, "value") else str(ph)

    # --- gym API -------------------------------------------------------
    def action_masks(self) -> np.ndarray:
        mask = np.array(self.env.action_masks(), dtype=bool)
        if self.mask_idle:
            table = self.env._action_table  # noqa: SLF001
            for i, fa in enumerate(table):
                if fa.action_type in IDLE_ACTION_TYPES:
                    mask[i] = False
            if not mask.any():  # never leave the agent with no legal move
                mask = np.array(self.env.action_masks(), dtype=bool)
        return mask

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self._blinds = 0
        self._max_ante = self._ante()
        self._prev_phase = self._phase()
        return obs, info

    def step(self, action: int):
        obs, _, terminated, truncated, info = self.env.step(action)
        phase, ante = self._phase(), self._ante()
        reward = self.r_step
        if self._prev_phase == PLAYING_PHASE and phase not in (PLAYING_PHASE, GAME_OVER_PHASE):
            self._blinds += 1
            reward += self.r_blind
        if ante > self._max_ante:
            reward += self.r_ante * (ante - self._max_ante)
            self._max_ante = ante
        won = bool(self.raw_state.get("won", False))
        if terminated or truncated:
            reward += self.r_win if won else self.r_loss
            info["run/blinds_beaten"] = self._blinds
            info["run/ante"] = self._max_ante
            info["run/won"] = won
        self._prev_phase = phase
        return obs, float(reward), terminated, truncated, info


def make_env(seed_prefix: str = "TRAIN", max_steps: int = 600, **wrapper_kwargs) -> RunWrapper:
    return RunWrapper(make_base_env(max_steps=max_steps, seed_prefix=seed_prefix), **wrapper_kwargs)
