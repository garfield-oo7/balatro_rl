"""Scripted shop C inside the training env (run08): the agent never sees a shop.

ScriptedShopWrapper sits outside HandSummaryWrapper. After each agent action, while the game is in
a shop phase ("shop", "pack_opening"), shop C (scripted_shop.ShopController("C"), frozen
thresholds, 32 sampled hands) acts, with the same observe -> act -> record_action -> step loop as
scripted_shop.play_seed, the evaluation path. The agent keeps the phases it keeps at evaluation:
blind selection, hand play, cash-out. Scripted steps carry no step cost and do not count towards the
agent's step cap (RunWrapper note 8; audit items 3 and 10); any blind/ante/terminal component of
their reward is added to the agent's transition.

With pool=N each env worker values sampled hands in N helper processes (hand_pool.py, bit-identical
values); the pool starts at the first shop visit. Episode-end info adds shop/visits,
shop/scripted_steps, shop/fallbacks, run/skips, run/blind_choices, run/sells, run/agent_steps.
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import gymnasium as gym
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import scripted_shop as ss  # noqa: E402
from balatro_wrappers import run_wrapper_of  # noqa: E402

SELECT_BLIND, SKIP_BLIND, SELL_TYPES = 2, 3, (9, 10)   # jackdaw ActionType SelectBlind, SkipBlind; SellJoker, SellConsumable


class ScriptedShopWrapper(gym.Wrapper):
    def __init__(self, env: gym.Env, index: int = 0, arm: str = "C", pool: int = 0) -> None:
        super().__init__(env)
        assert ss.ARMS[arm]["scripted"] and ss.ARMS[arm].get("stage", 1) == 1, "training shop: a stage 1 scripted arm"
        self.ctrl = ss.ShopController(arm)
        self.index, self.pool_size, self.episodes = index, pool, 0
        self._run = run_wrapper_of(env)                 # wrapper note 8: scripted steps cost nothing and are not agent steps
        self._counts: dict[str, int] = {}

    # pass-throughs (gymnasium 1.x wrappers do not forward attributes)
    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def raw_state(self) -> dict[str, Any]:
        return self.env.raw_state

    @property
    def action_table(self) -> list:
        return self.env.action_table

    def _phase(self) -> str:
        return self.env._phase()  # noqa: SLF001

    def _ante(self) -> int:
        return self.env._ante()  # noqa: SLF001

    def forced_card_index(self):
        return self.env.forced_card_index()

    def _ensure_pool(self) -> None:
        if self.pool_size and ss.Valuation.pool is None:
            from hand_pool import HandPool
            ss.Valuation.pool = HandPool(self.pool_size)

    def reset(self, *, seed=None, options=None):
        obs, info = self.env.reset(seed=seed, options=options)
        self.episodes += 1
        # the controller's sampling seed: the given int seed (evaluation, SB3's first reset), else
        # derived from (env index, episode); never a panel seed's game, never process-wide state
        self.ctrl.start(seed if isinstance(seed, int) else self.index * 10_000_000 + self.episodes)
        self._counts = dict(visits=0, scripted_steps=0, fallbacks=0, skips=0, blind_choices=0, sells=0, agent_steps=0)
        self.ctrl.observe(self.raw_state, self._phase())
        return self._drive(obs, 0.0, False, False, info)[0], info

    def step(self, action):
        raw, phase, table = self.raw_state, self._phase(), self.action_table
        a = int(action)
        self._counts["agent_steps"] += 1
        if a < len(table):
            t = int(table[a].action_type)
            self._counts["skips"] += int(t == SKIP_BLIND)
            self._counts["blind_choices"] += int(t in (SELECT_BLIND, SKIP_BLIND))
            self._counts["sells"] += int(t in SELL_TYPES)
            self.ctrl.record_action(raw, phase, table[a], "")
        obs, r, term, trunc, info = self.env.step(a)
        return self._drive(obs, float(r), term, trunc, info)

    def _drive(self, obs, reward: float, term: bool, trunc: bool, info: dict):
        """Let shop C act until the game leaves the shop phases (or the episode ends)."""
        while not (term or trunc):
            raw, phase = self.raw_state, self._phase()
            entering = phase in ss.SHOP_PHASES and self.ctrl._last_phase not in ss.SHOP_PHASES  # noqa: SLF001
            self.ctrl.observe(raw, phase)
            if phase not in ss.SHOP_PHASES:
                break
            self._counts["visits"] += int(entering and phase == "shop")
            self._ensure_pool()
            mask, table = self.action_masks(), self.action_table
            if ss.pure_score.guard_enabled():          # BALATRO_SCORE_GUARD=1: the decision must leave the live game untouched
                with ss.pure_score.score_guard(raw):
                    decision = self.ctrl.act(raw, phase, mask, table)
            else:
                decision = self.ctrl.act(raw, phase, mask, table)
            if decision is None or decision[0] is None or not (0 <= decision[0] < len(table)) or not mask[decision[0]]:
                self._counts["fallbacks"] += 1          # RunWrapper ends the episode as a dead end
                a, rule = len(table), ""
            else:
                a, rule = decision
                self.ctrl.record_action(raw, phase, table[a], rule)
            self._run.scripted = True
            try:
                obs, r, term, trunc, info = self.env.step(int(a))
            finally:
                self._run.scripted = False
            reward += float(r)                           # blind/ante/terminal components only (note 8)
            self._counts["scripted_steps"] += 1
        if term or trunc:
            info = dict(info)
            for k, v in self._counts.items():
                info[("shop/" if k in ("visits", "scripted_steps", "fallbacks") else "run/") + k] = v
        return obs, reward, term, trunc, info

    def close(self):
        if ss.Valuation.pool is not None:
            ss.Valuation.pool.close()
            ss.Valuation.pool = None
        return super().close()
