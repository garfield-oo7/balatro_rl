"""v3.1 policy (notes/decisions/v3/v31/build_plan.md section 3): an entity-centric actor and critic, a hand head that
scores each play and discard from the cards it selects, and V3Policy's shop head.

Observation (obs v3 with hand_cap 32; the hand_card row count N is read from the space):

    hand_card (N, 15), joker (8, 15), consumable (4, 7), shop_item (10, 9), pack_card (5, 15)    the entity sets
    entity_counts (5,)         rows in use per set, in the order above
    global (235), v3 (185), hand_summary (61)                                                    flat keys
    menu, menu_high, menu_hidden, menu_discard, menu_discard_ratio (A,)                          menu channels, A = 2304
    shop_base (64, 63), shop_cards (32, 15), shop_refs (A, 4)                                    shop rows (v3_policy)
    hand_refs (436, 6)         row i describes action i: [kind (1 play, 2 discard, 0 other), c1..c5], c a one-based
                               hand position in ascending order, 0 = absent, N + 1 = a selected card past row N (no
                               visible row: it counts as a card and reads as a zero row)

Each side (actor, critic) has its own V31Extractor; no parameter or gradient is shared (share_features_extractor=False):

    key_emb     Embedding(NUM_CENTER_KEYS + 1, 32, padding 0), shared by the keyed sets (joker, consumable, shop_item:
                column 0 is the center id / NUM_CENTER_KEYS) and the shop rows of that side
    set rows    [row without column 0, key_emb(key)] for a keyed set, the raw row for hand_card and pack_card; a
                consumable row also gets its slot position (row index / 4), so swapping two consumables changes the
                set's representation; then Linear 64 -> SiLU -> Linear 64 -> SiLU -> LayerNorm(64), one MLP per set
                except pack_card, which shares hand_card's (the same playing-card columns)
    pooling     per set, over the rows below entity_counts: sum, max and attention with one learned query (starting at
                zero, so a mean), each zero for an empty set: (B, 3 x 64)
    trunk in    [global, v3, hand_summary, entity_counts, 5 sets x 192]; the critic adds the sum and the max over the
                decision's populated shop rows of SiLU(Linear([row without KEY, key_emb(KEY)], 64)) (zeros when none)
    trunk       LayerNorm -> [256, 256] SiLU (v3_policy.V3Trunk). No menu, shop-row or hand_refs key enters it.

Actor logits (B, A):

    every action   action_net(latent) + menu channels (B, A, 5) @ menu_weights (ScoredMenuPolicy; 0.5, 0.5, 0, 0, 0)
    hand head      hand play, hand_refs kind > 0: menu bias + head(slot), in place of the action_net term
    shop head      shop and pack_opening: the populated shop_refs rows scored as V3Policy scores them (row without KEY
                   + key_emb(KEY), plus a projection of the latent), every other index NEG

Hand head, on the P populated slots (b, a = nonzero; never a (B, S, N, 15) or (P, 5, 64) tensor), one hidden layer as
slot_head's:

    tanh(inp([slot features (65), kind one-hot (2), menu channels (5)]) + sum over the selected cards of
         enc(actor hand_card encoder rows) + ctx(latent)[b]) -> out (1), out zero at the start

The slot features are slot_head.slot_features over the at most five selected cards (`slot_features_n`). `enc` (64 ->
64, no bias) is applied to the (B, N, 64) encoder rows before the five gathers, which is the same as applying the input
layer to the sum of the selected rows. The shop head is V3Policy's layout over [row without KEY, key_emb(KEY)] (P, 139):
tanh(inp + ctx(latent)[b]) -> tanh(mid 64) -> out 1, out zero at the start. Both run on the packed populated rows only.

Two single-change options (notes/decisions/v3/v31_tests/hypothesis.md), both off by default; off, the policy builds,
draws its initial weights and computes exactly as before, and a model saved without them loads unchanged:

    latent_norm    LayerNorm(latent) on the actor trunk's output before every actor use (action_net, the hand head's
                   ctx, the shop head's ctx); the critic path is untouched (arm L)
    shop_direct    the shop head's ctx reads [latent, global, joker rows, consumable rows, the sum of key_emb over the
                   held jokers, offer_pool] as A2's shop_head.shop_context does, built from this actor's key_emb and its
                   own offer encoder `shop_offer` (tanh(Linear([key_emb(key), columns 1-8]), OFFER)), summed and maxed
                   over the valid offers (arm S)

Models load with MaskablePPO.load as long as this module is importable as `v31_policy` (every script puts scripts/ on
sys.path).
"""
from __future__ import annotations

import math
from typing import Any

import gymnasium as gym
import torch as th
import torch.nn.functional as F
from stable_baselines3.common.preprocessing import preprocess_obs
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor

from scored_menu import ScoredMenuPolicy
from shop_head import E_JOKER, E_SHOP_ITEM, NEG, OFFER
from slot_head import G_PHASE_HAND, N_CARD_FEATURES
from v3_policy import MENU_KEYS, REF_KEYS, V3Trunk, is_reference, key_inputs, row_shape, shop_phase, shop_rows

SETS = ("hand_card", "joker", "consumable", "shop_item", "pack_card")    # obs["entity_counts"] order
KEYED = ("joker", "consumable", "shop_item")                             # column 0: center id / NUM_CENTER_KEYS
POSITIONED = ("consumable",)                                             # + row index / rows
ENCODER = {"pack_card": "hand_card"}                                     # sets that share another set's MLP
FLAT_KEYS = ("global", "v3", "hand_summary", "entity_counts")
HAND_REFS = "hand_refs"
KEYS = frozenset(SETS + FLAT_KEYS + MENU_KEYS + REF_KEYS + (HAND_REFS,))
WIDTH, KEY_EMB = 64, 32
NET_ARCH = [256, 256]


def check_space(space: gym.spaces.Dict) -> None:
    """V31Policy reads exactly KEYS, shop rows in the reference layout, and needs hand_refs."""
    sp = space.spaces
    if HAND_REFS not in sp:
        raise ValueError("V31Policy needs the hand_refs key (obs v3 with hand_cap 32)")
    if set(sp) != KEYS:
        raise ValueError(f"V31Policy reads exactly {sorted(KEYS)}; missing {sorted(KEYS - set(sp))}, "
                         f"unknown {sorted(set(sp) - KEYS)}")
    if not is_reference(space):
        raise ValueError("V31Policy needs the reference shop layout (shop_base, shop_cards, shop_refs)")


def _mlp(d_in: int) -> th.nn.Sequential:
    return th.nn.Sequential(th.nn.Linear(d_in, WIDTH), th.nn.SiLU(), th.nn.Linear(WIDTH, WIDTH), th.nn.SiLU(),
                            th.nn.LayerNorm(WIDTH))


def pool(h: th.Tensor, valid: th.Tensor, query: th.Tensor) -> list[th.Tensor]:
    """Rows h (B, N, W) with valid (B, N, 1): [sum, max, attention], each (B, W) and zero for an empty set. Masked by
    fill, never by multiplying, so a padded row's value reaches no output bit."""
    some = valid.any(1)                                                  # (B, 1)
    kept = th.where(valid, h, 0.0)
    top = th.where(some, th.where(valid, h, -math.inf).amax(1), 0.0)
    score = th.where(valid, h @ query.unsqueeze(-1) / math.sqrt(h.shape[-1]), -math.inf)
    weight = th.where(some.unsqueeze(1), score, 0.0).softmax(1)         # an empty set: uniform over zero rows
    return [kept.sum(1), top, (weight * kept).sum(1)]


class V31Extractor(BaseFeaturesExtractor):
    """One side's encoder (module docstring): the flat keys and the pooled entity sets; critic=True adds the pooled
    shop rows."""

    def __init__(self, observation_space: gym.spaces.Dict, critic: bool = False) -> None:
        from jackdaw.env.observation import NUM_CENTER_KEYS
        check_space(observation_space)
        sp = observation_space.spaces
        flat = sum(math.prod(sp[k].shape) for k in FLAT_KEYS)
        super().__init__(observation_space, flat + len(SETS) * 3 * WIDTH + (2 * WIDTH if critic else 0))
        self.n_keys = NUM_CENTER_KEYS
        self.critic = critic
        self.key_emb = th.nn.Embedding(NUM_CENTER_KEYS + 1, KEY_EMB, padding_idx=0)
        self.sets = th.nn.ModuleDict({k: _mlp(sp[k].shape[1] + (KEY_EMB - 1 if k in KEYED else 0) + (k in POSITIONED))
                                      for k in SETS if k not in ENCODER})
        self.queries = th.nn.Parameter(th.zeros(len(SETS), WIDTH))
        if critic:
            self.shop_row = th.nn.Linear(row_shape(observation_space)[1] - 1 + KEY_EMB, WIDTH)

    def encode(self, name: str, rows: th.Tensor) -> th.Tensor:
        """(B, N, W) set-MLP outputs of every row of one set, padded rows included (masked later)."""
        if name in KEYED:
            key = th.round(rows[..., 0] * self.n_keys).long().clamp(0, self.n_keys)
            rows = th.cat([rows[..., 1:], self.key_emb(key)], -1)
        if name in POSITIONED:
            n = rows.shape[-2]
            rows = th.cat([rows, (th.arange(n, dtype=rows.dtype) / n).expand(*rows.shape[:-1]).unsqueeze(-1)], -1)
        return self.sets[ENCODER.get(name, name)](rows)

    def forward(self, obs: dict) -> th.Tensor:
        parts = [obs[k].flatten(1) for k in FLAT_KEYS]
        counts = th.round(obs["entity_counts"])
        for j, name in enumerate(SETS):
            h = self.encode(name, obs[name])
            valid = (th.arange(h.shape[1]) < counts[:, j:j + 1]).unsqueeze(-1)
            parts += pool(h, valid, self.queries[j])
        if self.critic:
            b, _, rows = shop_rows(obs)
            h = F.silu(self.shop_row(key_inputs(rows, self.key_emb)))
            zero = h.new_zeros(parts[0].shape[0], WIDTH)
            parts += [zero.index_add(0, b, h), zero.scatter_reduce(0, b.unsqueeze(1).expand_as(h), h, "amax", include_self=False)]
        return th.cat(parts, 1)


def slot_features_n(hc: th.Tensor, n: th.Tensor, b: th.Tensor, cards: th.Tensor) -> th.Tensor:
    """slot_head.slot_features for P slots, over card rows hc (B, N, 15) of which the first n (B,) are in hand: slot p
    belongs to decision b[p] and selects the one-based hand positions cards[p] (P, k <= 5, 0 = absent, N + 1 = a card
    past row N, which counts as a card and reads as a zero row; larger values are clamped to N + 1). (P, 65): sum
    and max of the selected rows (the max starts at 0, as the old sel * row max does), one-hot rank and suit counts of
    the selected and of the kept cards (face-down cards in neither), the card count. Gathers the k selected rows."""
    in_hand = (th.arange(hc.shape[1]) < n.unsqueeze(1)).float()
    rank = th.round(hc[..., 0] * 14).long()                               # 2..14 when visible, 0 face down or empty
    visible = ((rank >= 2) & (hc[..., 7] < 0.5)).float() * in_hand
    onehot = th.cat([F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)], -1)
    onehot = onehot.float() * visible.unsqueeze(-1)                       # (B, N, 17)
    table = pad_rows(th.cat([hc, onehot], -1))
    cards = cards.clamp(0, hc.shape[1] + 1)
    total, top = table.new_zeros(len(b), table.shape[2]), table.new_zeros(len(b), hc.shape[2])
    for j in range(cards.shape[1]):
        row = table[b, cards[:, j]]
        total, top = total + row, th.maximum(top, row[:, :hc.shape[2]])
    d = hc.shape[2]
    return th.cat([total[:, :d], top, total[:, d:], onehot.sum(1)[b] - total[:, d:], (cards > 0).sum(1, keepdim=True).float()], 1)


def pad_rows(table: th.Tensor) -> th.Tensor:
    """(B, N + 2, D): a zero row before (position 0, absent) and after (position N + 1, a card past row N)."""
    return F.pad(table, (0, 0, 1, 1))


def gather_sum(table: th.Tensor, b: th.Tensor, cards: th.Tensor) -> th.Tensor:
    """(P, D): per slot, the sum of the rows of table (B, N, D) at its one-based positions cards (P, k), 0 = absent,
    N + 1 (or more) a card past row N; both read as zero rows."""
    t = pad_rows(table)
    cards = cards.clamp(0, table.shape[1] + 1)
    return sum(t[b, cards[:, j]] for j in range(cards.shape[1]))


def _head(d_in: int, latent: int) -> th.nn.ModuleDict:
    """The shop head: tanh(inp(x) + ctx(latent)) -> tanh(mid) -> out, out zero at the start."""
    head = th.nn.ModuleDict({"inp": th.nn.Linear(d_in, WIDTH), "ctx": th.nn.Linear(latent, WIDTH, bias=False),
                             "mid": th.nn.Linear(WIDTH, WIDTH), "out": th.nn.Linear(WIDTH, 1)})
    th.nn.init.zeros_(head["out"].weight)
    th.nn.init.zeros_(head["out"].bias)
    return head


def _score(head: th.nn.ModuleDict, x: th.Tensor, latent: th.Tensor, b: th.Tensor) -> th.Tensor:
    h = th.tanh(head["inp"](x) + head["ctx"](latent)[b])
    return head["out"](th.tanh(head["mid"](h))).squeeze(-1)


class V31Policy(ScoredMenuPolicy):
    def __init__(self, *args: Any, latent_norm: bool = False, shop_direct: bool = False, **kwargs: Any) -> None:
        if kwargs.get("share_features_extractor", False):
            raise ValueError("V31Policy's critic has its own encoder (share_features_extractor=False)")
        kwargs["share_features_extractor"] = False
        kwargs.setdefault("net_arch", list(NET_ARCH))
        kwargs.setdefault("activation_fn", th.nn.SiLU)
        kwargs.setdefault("features_extractor_class", V31Extractor)
        super().__init__(*args, **kwargs)
        if not self.discard:
            raise ValueError("V31Policy needs the five menu channels (honest and discard menus)")
        latent = self.mlp_extractor.latent_dim_pi
        self.hand_head = th.nn.ModuleDict({"inp": th.nn.Linear(N_CARD_FEATURES + 2 + len(self.menu_keys), WIDTH),
                                           "enc": th.nn.Linear(WIDTH, WIDTH, bias=False),
                                           "ctx": th.nn.Linear(latent, WIDTH, bias=False), "out": th.nn.Linear(WIDTH, 1)})
        th.nn.init.zeros_(self.hand_head["out"].weight)
        th.nn.init.zeros_(self.hand_head["out"].bias)
        self.latent_norm, self.shop_direct = latent_norm, shop_direct
        sp = self.observation_space.spaces
        ctx = latent + (sp["global"].shape[0] + math.prod(sp["joker"].shape) + math.prod(sp["consumable"].shape)
                        + KEY_EMB + 2 * OFFER if shop_direct else 0)
        self.shop_head = _head(row_shape(self.observation_space)[1] - 1 + KEY_EMB, ctx)
        if latent_norm:
            self.latent_ln = th.nn.LayerNorm(latent)
        if shop_direct:
            self.shop_offer = th.nn.Linear(KEY_EMB + sp["shop_item"].shape[1] - 1, OFFER)
        self._obs: dict | None = None
        self.optimizer = self.optimizer_class(self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs)

    def _build_mlp_extractor(self) -> None:
        # runs inside ActorCriticPolicy._build, before action_net, value_net, the ortho init and the optimizer
        self.vf_features_extractor = V31Extractor(self.observation_space, critic=True)
        self.mlp_extractor = V3Trunk(self.features_dim, self.vf_features_extractor.features_dim, self.net_arch,
                                     self.activation_fn)

    def extract_features(self, obs, features_extractor=None) -> tuple[th.Tensor, th.Tensor]:
        # one preprocessing pass feeds both extractors (sb3-contrib's version runs it once per extractor)
        pre = preprocess_obs(obs, self.observation_space, normalize_images=self.normalize_images)
        return self.pi_features_extractor(pre), self.vf_features_extractor(pre)

    def _bias_inputs(self, obs) -> th.Tensor:
        self._obs = obs                 # stashed beside the menu, consumed once by _logits_from_latent
        return super()._bias_inputs(obs)

    def hand_logits(self, obs: dict, latent: th.Tensor, menu: th.Tensor) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
        """(b, a, head logits) of the populated play and discard slots of the hand-play decisions."""
        refs = obs[HAND_REFS]
        on = (refs[..., 0] > 0.5) & (obs["global"][:, G_PHASE_HAND] > 0.5).unsqueeze(1)
        b, a = th.nonzero(on, as_tuple=True)
        if len(b) == 0:
            return b, a, latent.new_zeros(0)
        hc = obs["hand_card"].float()
        r = th.round(refs[b, a]).long()
        cards = r[:, 1:]
        head = self.hand_head
        enc = head["enc"](self.pi_features_extractor.encode("hand_card", hc))            # (B, N, 64), before the gather
        x = th.cat([slot_features_n(hc, th.round(obs["entity_counts"][:, 0]), b, cards),
                    F.one_hot((r[:, 0] - 1).clamp(0, 1), 2).float(), menu[b, a]], 1)
        h = th.tanh(head["inp"](x) + gather_sum(enc, b, cards) + head["ctx"](latent)[b])
        return b, a, head["out"](h).squeeze(-1)

    def shop_context(self, obs: dict, latent: th.Tensor) -> th.Tensor:
        """(B, ctx) the shop head's ctx input: the latent, plus with shop_direct A2's direct reads (module docstring),
        each set masked by fill below its entity count."""
        if not self.shop_direct:
            return latent
        emb, n_keys = self.pi_features_extractor.key_emb, self.pi_features_extractor.n_keys
        counts = th.round(obs["entity_counts"].float())
        jk = th.round(obs["joker"][..., 0].float() * n_keys).long().clamp(0, n_keys)
        held = (th.arange(jk.shape[1]) < counts[:, E_JOKER:E_JOKER + 1]).unsqueeze(-1)
        it = obs["shop_item"].float()
        key = th.round(it[..., 0] * n_keys).long().clamp(0, n_keys)
        e = th.tanh(self.shop_offer(th.cat([emb(key), it[..., 1:]], -1)))
        valid = (th.arange(it.shape[1]) < counts[:, E_SHOP_ITEM:E_SHOP_ITEM + 1]).unsqueeze(-1)
        top = th.where(valid.any(1), th.where(valid, e, -math.inf).amax(1), 0.0)
        return th.cat([latent, obs["global"].float(), obs["joker"].float().flatten(1), obs["consumable"].float().flatten(1),
                       th.where(held, emb(jk), 0.0).sum(1), th.where(valid, e, 0.0).sum(1), top], 1)

    def _logits_from_latent(self, latent_pi: th.Tensor) -> th.Tensor:
        obs, menu = self._obs, self._menu
        self._obs = self._menu = None
        if self.latent_norm:
            latent_pi = self.latent_ln(latent_pi)
        bias = menu @ self.menu_weights
        logits = self.action_net(latent_pi) + bias
        b, a, z = self.hand_logits(obs, latent_pi, menu)
        logits = logits.index_put((b, a), bias[b, a] + z)
        shop = shop_phase(obs)
        if shop.any():
            b, a, rows = shop_rows(obs)
            z = _score(self.shop_head, key_inputs(rows, self.pi_features_extractor.key_emb), self.shop_context(obs, latent_pi), b)
            logits = th.where(shop.unsqueeze(1), NEG, logits).index_put((b, a), z)
        return logits
