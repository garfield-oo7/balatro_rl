"""v3.0 policy (notes/decisions/v3/build_plan.md 2.6): ShopHeadPolicy built from scratch plus a pooled shop-aware critic.

Actor: exactly ShopHeadPolicy with offers=True (menu bias, slot head, shop head over the first n_rows indices). Its
trunk is LayerNorm over the flattened observation (every key but shop_actions, ShopFreeExtractor), then net_arch
[128, 128] with SiLU.

Critic, with its own features extractor, embedding and layers (no gradient reaches the actor's key_emb or trunk):

    input = the flattened observation without the five menu* keys and shop_actions
            + masked sum and masked max over valid shop_actions rows (VALID column) of
              SiLU(Linear([row without the KEY column, vf_key_emb(KEY)], VF_ROW))   (zeros when no row is valid)
            + masked sum of vf_key_emb over the held jokers (obs joker[..., 0] * NUM_CENTER_KEYS, count entity_counts[:, 1])

then LayerNorm and its own net_arch [128, 128] with SiLU, then SB3's value_net. Every width (rows, columns, joker
rows, key sizes) is read from the observation space, so the same class serves obs v2 (shop_actions (32, 62)) and obs
v3 (shop_actions (192, 93), joker (8, 15), the v3 key). Columns 0-61 keep their meaning in v3 (KEY 58, VALID 61).

Models load with MaskablePPO.load as long as this module is importable as `v3_policy` (every script puts scripts/ on
sys.path).
"""
from __future__ import annotations

from typing import Any

import gymnasium as gym
import torch as th
from stable_baselines3.common.policies import BaseModel
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor

from shop_head import E_JOKER, EMB, ShopHeadPolicy
from shop_view import KEY, VALID

MENU_KEYS = ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio")
VF_ROW = 64                         # width of one encoded shop row in the critic
NET_ARCH = [128, 128]


class V3CriticExtractor(BaseFeaturesExtractor):
    """The critic's input (module docstring): flat keys, pooled shop rows (sum, max), pooled held-joker embeddings."""

    def __init__(self, observation_space: gym.spaces.Dict) -> None:
        from jackdaw.env.observation import NUM_CENTER_KEYS
        sp = observation_space.spaces
        flat_keys = [k for k in sp if k not in MENU_KEYS and k != "shop_actions"]
        flat = sum(int(th.tensor(sp[k].shape).prod()) for k in flat_keys)
        super().__init__(observation_space, flat + 2 * VF_ROW + EMB)
        self.flat_keys = flat_keys
        self.n_keys = NUM_CENTER_KEYS
        self.vf_key_emb = th.nn.Embedding(NUM_CENTER_KEYS + 1, EMB, padding_idx=0)
        self.vf_shop_row = th.nn.Linear(sp["shop_actions"].shape[1] - 1 + EMB, VF_ROW)

    def forward(self, obs: dict) -> th.Tensor:
        flat = th.cat([obs[k].flatten(1) for k in self.flat_keys], 1)
        sa = obs["shop_actions"]
        key = th.round(sa[..., KEY]).long().clamp(0, self.n_keys)
        h = th.nn.functional.silu(self.vf_shop_row(th.cat([sa[..., :KEY], sa[..., KEY + 1:], self.vf_key_emb(key)], -1)))
        valid = (sa[..., VALID] > 0.5).unsqueeze(-1)
        total = (h * valid).sum(1)
        top = th.where(valid.any(1), h.masked_fill(~valid, -1e9).amax(1), 0.0)   # SiLU dips below 0: zero only by mask
        jk = th.round(obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (th.arange(jk.shape[1]) < th.round(obs["entity_counts"][:, E_JOKER]).unsqueeze(1)).unsqueeze(-1)
        return th.cat([flat, total, top, (self.vf_key_emb(jk) * held).sum(1)], 1)


def _mlp(d_in: int, widths: list[int], act: type[th.nn.Module]) -> th.nn.Sequential:
    layers: list[th.nn.Module] = [th.nn.LayerNorm(d_in)]
    for w in widths:
        layers += [th.nn.Linear(d_in, w), act()]
        d_in = w
    return th.nn.Sequential(*layers)


class V3Trunk(th.nn.Module):
    """SB3's MlpExtractor surface with separate input widths for the actor and the critic, LayerNorm on each input."""

    def __init__(self, d_pi: int, d_vf: int, net_arch: list[int] | dict, act: type[th.nn.Module]) -> None:
        super().__init__()
        pi, vf = (net_arch["pi"], net_arch["vf"]) if isinstance(net_arch, dict) else (net_arch, net_arch)
        self.policy_net = _mlp(d_pi, list(pi), act)
        self.value_net = _mlp(d_vf, list(vf), act)
        self.latent_dim_pi = pi[-1] if pi else d_pi
        self.latent_dim_vf = vf[-1] if vf else d_vf

    def forward(self, features: tuple[th.Tensor, th.Tensor]) -> tuple[th.Tensor, th.Tensor]:
        return self.forward_actor(features[0]), self.forward_critic(features[1])

    def forward_actor(self, features: th.Tensor) -> th.Tensor:
        return self.policy_net(features)

    def forward_critic(self, features: th.Tensor) -> th.Tensor:
        return self.value_net(features)


class V3Policy(ShopHeadPolicy):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        if kwargs.get("share_features_extractor", False):
            raise ValueError("V3Policy's critic has its own features extractor (share_features_extractor=False)")
        kwargs["share_features_extractor"] = False
        kwargs.setdefault("offers", True)
        kwargs.setdefault("net_arch", list(NET_ARCH))
        kwargs.setdefault("activation_fn", th.nn.SiLU)
        super().__init__(*args, **kwargs)

    def _build_mlp_extractor(self) -> None:
        # runs inside ActorCriticPolicy._build, before action_net, value_net, the ortho init and the optimizer
        self.vf_features_extractor = V3CriticExtractor(self.observation_space)
        self.mlp_extractor = V3Trunk(self.features_dim, self.vf_features_extractor.features_dim, self.net_arch,
                                     self.activation_fn)

    def extract_latent(self, obs) -> th.Tensor:
        # SlotHeadPolicy's version asks the maskable policy for one extractor, which returns both when not shared
        return self.mlp_extractor.forward_actor(BaseModel.extract_features(self, obs, self.pi_features_extractor))
