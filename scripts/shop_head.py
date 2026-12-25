"""A per-action shop head on a frozen hand player (shop01 P2, notes/decisions/advisor/shop01_plan.md section B).

ShopHeadPolicy is SlotHeadPolicy (slot01, ft01) plus one head for the shop phases. Outside the shop and pack_opening
phases (obs["global"][3], [4]) its action distribution is the SlotHeadPolicy's bit for bit. Inside them the logits of
the first N_ROWS action indices come from the head and every later index gets a large negative logit:

    logit_i = shop_head(row_i of obs["shop_actions"], embedding of row i's center key, context)
              (+ shop_swap_bias * SWAP_i for a 63-column policy, shop08 amendment AM1)

The row input width comes from the observation space: 62 columns for every model before shop08, 63 with the SWAP column
(shop08r). Only a 63-column policy has the learnable scalar `shop_swap_bias`, added to the logit of rows whose SWAP column
is 1 (SwapJokersLeft rows); its value is set at migration (scripts/shop08_migrate.py, scripts/shop08_calibrate.py).

    context = the actor's latent (64), obs["global"] (235), the held-joker rows (5 x 15), the consumable rows (2 x 7),
              the sum of the held jokers' key embeddings (8)

The head is one hidden layer over [row, key embedding] plus a projection of the context (computed once per decision,
the same as one Linear over the concatenation), then 64 -> 64 -> 1 with Tanh; its last layer starts at zero. The center
key embedding (NUM_CENTER_KEYS + 1, 8) is shared by the rows and the held jokers; index 0 (no target, a face-down joker)
is fixed at zero. The base logits there were never trained (ft01's shop belonged to shop C), so nothing is lost by
replacing them, and the action index's shifting meaning (facts section 5) no longer matters: each index is scored from
what it does.

offers=True (shop01b, notes/decisions/shop01b_preregistration.md) adds the offered items to the context: each valid row
of obs["shop_item"] (count obs["entity_counts"][:, 3]; shop cards, vouchers, boosters, 9 features each) becomes
tanh(Linear([key embedding of column 0, columns 1-8])) of width OFFER, and the context gains the sum and the max of
those over the valid rows (zero when there is none). The key embedding is the head's own key_emb. At full joker slots
jackdaw drops the BuyCard row of an offered joker, so the offer is in no shop_actions row; this is how the head sees
what a SellJoker would make room for. offers=False (the default, shop01) builds and scores exactly as before.

sell_rule (shop01c, notes/decisions/shop01c_preregistration.md) changes only a greedy prediction with a mask
(`_predict` with deterministic=True and action_masks given; both panel paths), and only in the shop phase with five or
more jokers held and a legal SellJoker row (the full-slot states the rule was measured on, shop01c_facts.md section 2):
    "mass"  take the best legal SellJoker row when the total probability on the SellJoker rows exceeds every other row's
    "ln3"   argmax after adding ln 3 to the legal SellJoker logits
None (the default) predicts exactly as before. Training (forward, evaluate_actions) and BC never call _predict, so a
rule changes no gradient and no rollout. `sell_rule_changed` counts the greedy decisions a rule changed.

The features extractor flattens every observation key except shop_actions, so the trunk's input is the base's (3875)
and every base parameter copies 1:1 (`build_from`). Models load with MaskablePPO.load as long as this module is
importable as `shop_head` (every script puts scripts/ on sys.path).
"""
from __future__ import annotations

from typing import Any

import math

import gymnasium as gym
import torch as th
from stable_baselines3.common.torch_layers import CombinedExtractor

from shop_view import KEY, N_FEATURES_SWAPS, SELL_JOKER, SHOP_TYPES, SWAP, TYPE
from slot_head import SlotHeadPolicy

G_PHASE_SHOP, G_PHASE_PACK = 3, 4          # obs["global"] phase one-hot (jackdaw observation.py _PHASE_IDX)
E_JOKER = 1                                # obs["entity_counts"]: hand_card, joker, consumable, shop_item, pack_card
E_SHOP_ITEM = 3
EMB, HIDDEN, OFFER = 8, 64, 16
NEG = -1e8                                 # SB3's masked logit; indices past the cap are never chosen
HEAD_MODULES = ("key_emb", "shop_row", "shop_ctx", "shop_mid", "shop_out", "shop_offer")
HEAD_OBS = ("shop_actions", "global", "joker", "consumable", "entity_counts", "shop_item")   # every key shop_logits reads
SELL_COL = TYPE.start + SHOP_TYPES.index(SELL_JOKER)   # obs["shop_actions"] column marking a SellJoker row
SELL_RULES = (None, "mass", "ln3")


class ShopFreeExtractor(CombinedExtractor):
    """CombinedExtractor over every key but shop_actions, in the space's own (sorted) order."""

    def __init__(self, observation_space: gym.spaces.Dict, **kwargs: Any) -> None:
        sub = gym.spaces.Dict({k: v for k, v in observation_space.spaces.items() if k != "shop_actions"})
        super().__init__(sub, **kwargs)


class ShopHeadPolicy(SlotHeadPolicy):
    def __init__(self, *args: Any, offers: bool = False, sell_rule: str | None = None, head_width: int = HIDDEN, **kwargs: Any) -> None:
        if sell_rule not in SELL_RULES:
            raise ValueError(f"sell_rule {sell_rule!r} not in {SELL_RULES}")
        kwargs.setdefault("features_extractor_class", ShopFreeExtractor)
        super().__init__(*args, head_width=head_width, **kwargs)
        self.offers = offers
        self.sell_rule = sell_rule
        self.sell_rule_changed = 0
        from jackdaw.env.observation import NUM_CENTER_KEYS
        self.n_keys = NUM_CENTER_KEYS
        sp = self.observation_space.spaces
        latent = self.mlp_extractor.latent_dim_pi
        hw = self.head_width
        ctx = latent + sp["global"].shape[0] + int(th.tensor(sp["joker"].shape).prod()) + int(th.tensor(sp["consumable"].shape).prod()) + EMB + (2 * OFFER if offers else 0)
        n_rows, width = self._shop_row_shape()
        self.key_emb = th.nn.Embedding(NUM_CENTER_KEYS + 1, EMB, padding_idx=0)
        # the row width comes from the space: 62 for every model before shop08, 63 with the SWAP column (shop08r)
        self.shop_row = th.nn.Linear(width - 1 + EMB, hw)
        self.shop_ctx = th.nn.Linear(ctx, hw, bias=False)
        self.shop_mid = th.nn.Linear(hw, hw)
        self.shop_out = th.nn.Linear(hw, 1)
        th.nn.init.zeros_(self.shop_out.weight)
        th.nn.init.zeros_(self.shop_out.bias)
        if offers:
            self.shop_offer = th.nn.Linear(EMB + sp["shop_item"].shape[1] - 1, OFFER)
        self.n_rows = n_rows
        # shop08 amendment AM1 (Sol A3 escalation r1 finding 2): with the SWAP column (63-column rows, shop08r only) one
        # learnable scalar added to the head's logit of every row whose SWAP column is 1; set at migration
        # (scripts/shop08_migrate.py) and trained with the head. 62-column policies have no such parameter.
        self.swaps = width == N_FEATURES_SWAPS
        if self.swaps:
            self.shop_swap_bias = th.nn.Parameter(th.zeros(()))
        self._shop_obs: dict | None = None
        self.optimizer = self.optimizer_class(self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs)

    def _shop_row_shape(self) -> tuple[int, int]:
        """(action indices the head scores, row width with the KEY column), read from the observation space."""
        n_rows, width = self.observation_space.spaces["shop_actions"].shape
        return n_rows, width

    def head_parameters(self):
        out = [p for name in HEAD_MODULES if hasattr(self, name) for p in getattr(self, name).parameters()]
        return out + ([self.shop_swap_bias] if getattr(self, "swaps", False) else [])

    def offer_pool(self, obs: dict) -> th.Tensor:
        """(B, 2 * OFFER): sum and max of the encoded valid offers; zeros where there is none."""
        it = obs["shop_item"].float()
        key = th.round(it[..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        e = th.tanh(self.shop_offer(th.cat([self.key_emb(key), it[..., 1:]], -1)))
        n = th.round(obs["entity_counts"][:, E_SHOP_ITEM].float())
        valid = (th.arange(it.shape[1]) < n.unsqueeze(1)).unsqueeze(-1)
        total = (e * valid).sum(1)
        top = e.masked_fill(~valid, -2.0).amax(1) * (n > 0).unsqueeze(1)    # tanh > -1, so -2 never wins over a valid row
        return th.cat([total, top], -1)

    def _bias_inputs(self, obs) -> th.Tensor:
        self._shop_obs = obs            # stashed beside the menu and the slot obs, consumed once by _logits_from_latent
        return super()._bias_inputs(obs)

    def shop_context(self, obs: dict, latent: th.Tensor) -> th.Tensor:
        """(B, HIDDEN) the context's projection: one per decision, added to every row's hidden layer."""
        jk = th.round(obs["joker"][..., 0].float() * self.n_keys).long().clamp(0, self.n_keys)
        held = (th.arange(jk.shape[1]) < th.round(obs["entity_counts"][:, E_JOKER]).unsqueeze(1)).float()
        pooled = (self.key_emb(jk) * held.unsqueeze(-1)).sum(1)
        ctx = th.cat([latent, obs["global"].float(), obs["joker"].float().flatten(1), obs["consumable"].float().flatten(1), pooled]
                       + ([self.offer_pool(obs)] if self.offers else []), -1)
        return self.shop_ctx(ctx)

    def score_rows(self, rows: th.Tensor, ctx: th.Tensor) -> th.Tensor:
        """Head logits of shop rows (..., width) with the KEY column, given the context projection broadcast to (..., HIDDEN)."""
        key = th.round(rows[..., KEY]).long().clamp(0, self.n_keys)
        x = th.cat([rows[..., :KEY], rows[..., KEY + 1:], self.key_emb(key)], -1)
        h = th.tanh(self.shop_row(x) + ctx)
        return self.shop_out(th.tanh(self.shop_mid(h))).squeeze(-1)

    def shop_logits(self, obs: dict, latent: th.Tensor) -> th.Tensor:
        """(B, n_rows) head logits for every decision in the batch, whatever its phase."""
        sa = obs["shop_actions"].float()
        z = self.score_rows(sa, self.shop_context(obs, latent).unsqueeze(1))
        if self.swaps:                                     # shop08 AM1: the swap-only logit offset
            z = z + self.shop_swap_bias * sa[..., SWAP]
        return z

    def _logits_from_latent(self, latent_pi: th.Tensor) -> th.Tensor:
        obs = self._shop_obs
        self._shop_obs = None
        logits = super()._logits_from_latent(latent_pi)
        if obs is None:
            return logits
        g = obs["global"]
        idx = th.nonzero((g[:, G_PHASE_SHOP] > 0.5) | (g[:, G_PHASE_PACK] > 0.5)).squeeze(1)
        if len(idx) == 0:
            return logits
        sub = {k: obs[k][idx] for k in HEAD_OBS}
        rows = logits.new_full((len(idx), logits.shape[1]), NEG)
        rows[:, :self.n_rows] = self.shop_logits(sub, latent_pi[idx])
        return logits.index_copy(0, idx, rows)

    def _predict(self, observation, deterministic: bool = False, action_masks=None) -> th.Tensor:
        dist = self.get_distribution(observation, action_masks)
        actions = dist.get_actions(deterministic=deterministic)
        if self.sell_rule is None or not deterministic or action_masks is None:
            return actions
        d = dist.distribution
        n = self.n_rows
        sell = th.zeros_like(d.masks)
        sell[:, :n] = (observation["shop_actions"][:, :n, SELL_COL] > 0.5) & d.masks[:, :n]
        g, ec = observation["global"], observation["entity_counts"]
        scope = (g[:, G_PHASE_SHOP] > 0.5) & (th.round(ec[:, E_JOKER].float()) >= 5) & sell.any(1)
        if not scope.any():
            return actions
        if self.sell_rule == "mass":
            p = d.probs
            fire = scope & ((p * sell).sum(1) > p.masked_fill(sell, -1.0).amax(1))
            ruled = th.where(fire, p.masked_fill(~sell, -1.0).argmax(1), actions)
        else:
            ruled = th.where(scope, (d.logits + math.log(3) * sell).argmax(1), actions)
        self.sell_rule_changed += int((ruled != actions).sum())
        return ruled


def build_from(init: str, seed: int, shop_cap: int | None = None, offers: bool = False, sell_rule: str | None = None):
    """A ShopHeadPolicy MaskablePPO whose every base parameter is copied from the SlotHeadPolicy model at `init` (ft01),
    with the base's PPO settings and policy_kwargs (plus offers=True for shop01b). Returns (model, {"missing": head keys, "unexpected": []})."""
    from sb3_contrib import MaskablePPO
    from stable_baselines3.common.vec_env import DummyVecEnv
    from evaluate import make_env
    base = MaskablePPO.load(init, device="cpu")
    env = DummyVecEnv([lambda: make_env(honest_menu=True, discard_menu=True, actions=640, shop_actions=True, shop_cap=shop_cap,
                                        seed_prefix="TRAIN")])
    lr = base.learning_rate if isinstance(base.learning_rate, (int, float)) else 3e-4
    model = MaskablePPO(ShopHeadPolicy, env, seed=seed, learning_rate=lr, n_steps=base.n_steps, batch_size=base.batch_size,
                        ent_coef=base.ent_coef, gamma=base.gamma, n_epochs=base.n_epochs, policy_kwargs=dict(base.policy_kwargs, **({"offers": True} if offers else {}), **({"sell_rule": sell_rule} if sell_rule else {})),
                        device="cpu", verbose=0)
    res = model.policy.load_state_dict(base.policy.state_dict(), strict=False)
    report = {"missing": list(res.missing_keys), "unexpected": list(res.unexpected_keys)}
    if report["unexpected"] or any(k.split(".")[0] not in HEAD_MODULES for k in report["missing"]):
        raise ValueError(f"{init} does not map onto ShopHeadPolicy: {report}")
    return model, report
