"""shop09 exposure readout (plan `notes/decisions/shop09_plan.md` section 6, descriptive): per game, on obs v2, how
many decisions had a hidden-information condition present, and how many decisions' inputs differ from a shadow obs v1
computed at the same step.

`ExposureWrapper(env)` wraps an obs v2 `evaluate.make_env` stack (ShopActionsWrapper outermost). After every reset and
non-terminal step it counts ("decisions" below means these observations):
- `exposure_decisions`: non-terminal observations the stack returned (the reset and every non-terminal step: the
  agent's decisions and, on arm AO, the rule's swap steps, which also go through `step`);
- `exposure_conditions`: decisions with gate F on, gate J on, or a score suppression (Stone or tally) active;
- `exposure_diff_any`: decisions whose v2 observation differs from the shadow v1 observation in any key;
- `exposure_diff_core`: the same, ignoring the discard channels (L1's sample differs by construction) and column 11 of
  card rows and shop CARD rows (L6).
The shadow v1 is the v1 honest pass (`HandSummaryWrapper._augment_honest`) and the v1 shop rows applied to the same
base observation, with the same table, memo and live game; it never acts, and `_scored` and the shop wrapper's
`over_cap` are restored after it (H7: shadow on or off leaves the v2 trajectory identical, tested). The causes overlap
and a different input is not a different action; no per-leak attribution is claimed.
"""
from __future__ import annotations

import copy

import gymnasium as gym
import numpy as np
from shop_view import CARD as SHOP_CARD

CARD_TP = 11
SHOP_CARD_TP = SHOP_CARD.start + CARD_TP   # times_played inside the shop CARD block (a card row)
DISCARD_KEYS = ("menu_discard", "menu_discard_ratio")
FIELDS = ("exposure_decisions", "exposure_conditions", "exposure_diff_any", "exposure_diff_core")


class ExposureWrapper(gym.Wrapper):
    def __init__(self, env: gym.Env, shadow: bool = True) -> None:
        super().__init__(env)
        self.shadow = shadow
        self.counts = dict.fromkeys(FIELDS, 0)

    # pass-throughs (gymnasium 1.x wrappers do not forward attributes), as ShopActionsWrapper's
    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def cache(self):
        return self.env.cache

    @property
    def action_table(self) -> list:
        return self.env.action_table

    def _ante(self) -> int:
        return self.env._ante()  # noqa: SLF001

    def _phase(self) -> str:
        return self.env._phase()  # noqa: SLF001

    def forced_card_index(self):
        return self.env.forced_card_index()

    def game_fields(self) -> dict[str, int]:
        return dict(self.counts)

    def _wrappers(self):
        from balatro_wrappers import run_wrapper_of
        sw = self.env
        hs = sw.env
        return sw, hs, run_wrapper_of(sw)

    def _count(self, obs: dict) -> None:
        import public_view as pv
        from hand_features import any_phase_hand
        sw, hs, rw = self._wrappers()
        cache = rw.cache
        game = cache.game
        hand = list(any_phase_hand(cache))
        f_on, j_on = pv.gate_f(game), pv.gate_j(game)
        cond = f_on or j_on or not pv.scores_allowed(game, hand, f_on, j_on)
        self.counts["exposure_decisions"] += 1
        self.counts["exposure_conditions"] += int(cond)
        if not self.shadow:
            return
        v1 = self.shadow_v1()
        diff_any = diff_core = False
        for k, a in obs.items():
            b = v1.get(k)
            a = np.asarray(a)
            b = None if b is None else np.asarray(b)
            if b is None or a.shape != b.shape or a.tobytes() != b.tobytes():
                diff_any = True
                if k in DISCARD_KEYS:
                    continue
                if b is not None and a.shape == b.shape and k in ("hand_card", "pack_card", "shop_actions"):
                    a, b = a.copy(), b.copy()
                    col = SHOP_CARD_TP if k == "shop_actions" else CARD_TP
                    a[:, col] = b[:, col] = 0
                    if a.tobytes() == b.tobytes():
                        continue
                diff_core = True
        self.counts["exposure_diff_any"] += int(diff_any)
        self.counts["exposure_diff_core"] += int(diff_core)

    def shadow_v1(self) -> dict:
        """The v1 observation of the current step (a pure read: wrapper state restored)."""
        sw, hs, rw = self._wrappers()
        base = rw._last_obs  # noqa: SLF001
        scored, over = dict(hs._scored), copy.copy(sw.over_cap)  # noqa: SLF001
        public = sw.public
        try:
            o = hs._augment_honest(dict(base), rw.cache, rw.cache.phase)  # noqa: SLF001
            sw.public = False
            o = sw._augment(o)  # noqa: SLF001
        finally:
            hs._scored, sw.over_cap, sw.public = scored, over, public  # noqa: SLF001
        return o

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.counts = dict.fromkeys(FIELDS, 0)
        self._count(obs)
        return obs, info

    def step(self, action: int):
        obs, reward, term, trunc, info = self.env.step(action)
        if not (term or trunc):
            self._count(obs)
        return obs, reward, term, trunc, info
