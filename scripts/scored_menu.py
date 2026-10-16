"""Scored-menu policy (notebook entry 19): PlayHand logits get a learned bias from obs["menu"].

obs["menu"][i] is the score of the combo action slot i plays, divided by the chips still needed
(hand_features.compute_menu; 0 for slots outside the structural combo set and for every
non-PlayHand slot). An MLP would have to learn 500 separate input-to-logit routes through a
64-unit layer to use that alignment, so the policy adds it directly:

    logits = action_net(latent_pi) + w * menu        (w a learned scalar, initialised at 1.0)

Masking is applied after, as before. The menu also stays in the flattened observation the MLP
sees. Models trained with this policy load with MaskablePPO.load as long as this module is
importable as `scored_menu` (every script puts scripts/ on sys.path).
"""
from __future__ import annotations

from typing import Any

import torch as th
from sb3_contrib.common.maskable.distributions import MaskableDistribution
from sb3_contrib.common.maskable.policies import MaskableMultiInputActorCriticPolicy

MENU_KEY = "menu"
W_INIT = 1.0


class ScoredMenuPolicy(MaskableMultiInputActorCriticPolicy):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.menu_weight = th.nn.Parameter(th.tensor(W_INIT))
        self._menu: th.Tensor | None = None
        # _build ran inside super().__init__ before the parameter existed: rebuild the
        # optimizer so menu_weight is trained.
        self.optimizer = self.optimizer_class(self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs)

    # Every path to an action distribution goes through one of these three; each stashes the
    # menu for _get_action_dist_from_latent (get_distribution bypasses self.extract_features).
    def forward(self, obs, deterministic: bool = False, action_masks=None):
        self._menu = obs[MENU_KEY]
        return super().forward(obs, deterministic=deterministic, action_masks=action_masks)

    def evaluate_actions(self, obs, actions, action_masks=None):
        self._menu = obs[MENU_KEY]
        return super().evaluate_actions(obs, actions, action_masks=action_masks)

    def get_distribution(self, obs, action_masks=None) -> MaskableDistribution:
        self._menu = obs[MENU_KEY]
        return super().get_distribution(obs, action_masks=action_masks)

    def _get_action_dist_from_latent(self, latent_pi: th.Tensor) -> MaskableDistribution:
        logits = self.action_net(latent_pi)
        if self._menu is not None:
            logits = logits + self.menu_weight * self._menu
            self._menu = None   # one use per stash: a stale menu can never bias another batch
        return self.action_dist.proba_distribution(action_logits=logits)
