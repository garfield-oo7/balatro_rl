"""Scored-menu policy (notebook entry 19): PlayHand logits get a learned bias from obs["menu"].

obs["menu"][i] is the score of the combo action slot i plays, divided by the chips still needed
(hand_features.compute_menu; 0 for slots outside the structural combo set and for every
non-PlayHand slot). An MLP would have to learn 500 separate input-to-logit routes through a
64-unit layer to use that alignment, so the policy adds it directly:

    logits = action_net(latent_pi) + w * menu        (w a learned scalar, initialised at 1.0)

Masking is applied after, as before. The menu also stays in the flattened observation the MLP
sees. With the honest observation (run07, scripts/honest_view.py) the observation space also has
"menu_high" and "menu_hidden", and the bias is

    logits = action_net(latent_pi) + w_low * menu + w_high * menu_high + w_hidden * menu_hidden

with w_low = w_high = 0.5 at the start (their sum is run06's starting weight) and w_hidden = 0.
Which form a policy uses is read from its observation space, so run06 models load unchanged. Models trained with this policy load with MaskablePPO.load as long as this module is
importable as `scored_menu` (every script puts scripts/ on sys.path).
"""
from __future__ import annotations

from typing import Any

import torch as th
from sb3_contrib.common.maskable.distributions import MaskableDistribution
from sb3_contrib.common.maskable.policies import MaskableMultiInputActorCriticPolicy

MENU_KEY = "menu"
W_INIT = 1.0
HONEST_KEYS = ("menu", "menu_high", "menu_hidden")
HONEST_W_INIT = (0.5, 0.5, 0.0)
DISCARD_KEYS = ("menu_discard", "menu_discard_ratio")    # run10: the discard menu's two channels, weights start at 0
WEIGHT_NAMES = ("low", "high", "hidden", "discard_p", "discard_ratio")


class ScoredMenuPolicy(MaskableMultiInputActorCriticPolicy):
    def __init__(self, *args: Any, menu_w_init: float | None = None, **kwargs: Any) -> None:
        """menu_w_init (run09 arm B): the starting sum of the menu weights instead of 1.0; the honest
        head splits it over the lower and upper bound, the hidden weight starts at 0. SB3 stores
        policy_kwargs in the saved model, so a loaded model keeps it."""
        super().__init__(*args, **kwargs)
        self.honest = "menu_high" in self.observation_space.spaces
        self.discard = all(k in self.observation_space.spaces for k in DISCARD_KEYS)
        self.menu_keys = HONEST_KEYS + (DISCARD_KEYS if self.discard else ())
        self.menu_w_init = menu_w_init
        if self.honest:
            init = HONEST_W_INIT if menu_w_init is None else (menu_w_init / 2, menu_w_init / 2, 0.0)
            self.menu_weights = th.nn.Parameter(th.tensor(init + (0.0, 0.0) if self.discard else init))
        else:
            self.menu_weight = th.nn.Parameter(th.tensor(W_INIT if menu_w_init is None else float(menu_w_init)))
        self._menu: th.Tensor | None = None
        # _build ran inside super().__init__ before the parameter existed: rebuild the
        # optimizer so menu_weight is trained.
        self.optimizer = self.optimizer_class(self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs)

    # Every path to an action distribution goes through one of these three; each stashes the
    # menu for _get_action_dist_from_latent (get_distribution bypasses self.extract_features).
    def forward(self, obs, deterministic: bool = False, action_masks=None):
        self._menu = self._bias_inputs(obs)
        return super().forward(obs, deterministic=deterministic, action_masks=action_masks)

    def evaluate_actions(self, obs, actions, action_masks=None):
        self._menu = self._bias_inputs(obs)
        return super().evaluate_actions(obs, actions, action_masks=action_masks)

    def get_distribution(self, obs, action_masks=None) -> MaskableDistribution:
        self._menu = self._bias_inputs(obs)
        return super().get_distribution(obs, action_masks=action_masks)

    def _bias_inputs(self, obs) -> th.Tensor:
        if self.honest:
            return th.stack([obs[k] for k in self.menu_keys], dim=-1)   # (batch, actions, 3 or 5)
        return obs[MENU_KEY]

    def _logits_from_latent(self, latent_pi: th.Tensor) -> th.Tensor:
        logits = self.action_net(latent_pi)
        if self._menu is not None:
            if self.honest:
                logits = logits + self._menu @ self.menu_weights
            else:
                logits = logits + self.menu_weight * self._menu
            self._menu = None   # one use per stash: a stale menu can never bias another batch
        return logits

    def _get_action_dist_from_latent(self, latent_pi: th.Tensor) -> MaskableDistribution:
        return self.action_dist.proba_distribution(action_logits=self._logits_from_latent(latent_pi))
