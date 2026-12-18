"""Per-slot scoring head (slot01 pre-registration, notes/decisions/slot01_preregistration.md).

In the hand-play phase jackdaw's action table is the PlayHand combos of the h cards in hand (sizes 1 to 5, in
itertools.combinations order over range(h)), then the same combos as Discards, then everything else. The Discard
block is absent with no discard left (and the PlayHand block with no hand left); the next block moves up. For h <= 8
that slot-to-cards map is fixed, so SlotHeadPolicy scores every play and discard slot from that slot's own cards:

    logits = action_net(latent) + menu bias (ScoredMenuPolicy) + slot_head(slot features)

Slot features (136): the selected cards' rows of obs["hand_card"] pooled by sum and max (30); one-hot rank (13) and
suit (4) counts of the selected cards and of the cards kept (34; a face-down card counts in neither); the number of
cards (1); play or discard (2); the slot's five menu channels (5); the policy's latent vector (64). slot_head is
136 -> 64 -> 1 with Tanh, shared by every slot; its last layer starts at zero, so an untrained network gives
ScoredMenuPolicy's logits exactly, and it is built after ScoredMenuPolicy's layers, so the trunk of a seed starts
from the same weights as the baseline's.

The term is zero outside hand play (obs["global"][1]), on every slot that is not a play or discard, and when the
hand-size setting (obs["global"][15] * 15) is above 8: jackdaw then keeps a random 218 of the combos, the observation
still shows 8 card rows, and slot k is no longer the k-th combo (advisor review, 28 Oct). Under obs v3 the term is also
zero when more than 8 cards are actually in hand (`obs["v3"][V3_HAND]` * 16; The Serpent draws 3 after a discard of 1
with the setting still 8): jackdaw subsamples those combos too (v3 fix round 1, B1). Models trained with this
policy load with MaskablePPO.load as long as this module is importable as `slot_head` (every script puts scripts/
on sys.path).
"""
from __future__ import annotations

import functools
from itertools import combinations
from typing import Any

import torch as th
import torch.nn.functional as F

from scored_menu import ScoredMenuPolicy
from v3_shapes import V3_HAND

N_CARDS = 8
N_SLOTS = 436                   # the 218 plays and 218 discards of an 8-card hand: every play and discard slot is below
G_PHASE_HAND, G_HANDS, G_DISCARDS, G_HAND_SIZE = 1, 13, 14, 15     # obs["global"] (jackdaw observation.py)
N_CARD_FEATURES = 65            # sum 15, max 15, selected rank/suit 17, kept rank/suit 17, count 1
HIDDEN = 64


@functools.lru_cache(maxsize=1)
def layout_tables() -> tuple[th.Tensor, th.Tensor]:
    """sel[lay, slot, card] (0/1) and kind[lay, slot] (0 none, 1 play, 2 discard) for lay = h * 4 + has_play * 2 +
    has_discard, h = 0..8 cards in hand."""
    sel = th.zeros(9 * 4, N_SLOTS, N_CARDS)
    kind = th.zeros(9 * 4, N_SLOTS, dtype=th.long)
    for h in range(N_CARDS + 1):
        combos = [c for k in range(1, min(h, 5) + 1) for c in combinations(range(h), k)]
        for hp in (0, 1):
            for hd in (0, 1):
                lay, i = h * 4 + hp * 2 + hd, 0
                for kd in [1] * hp + [2] * hd:
                    for c in combos:
                        sel[lay, i, list(c)] = 1.0
                        kind[lay, i] = kd
                        i += 1
    return sel, kind


@functools.lru_cache(maxsize=1)
def _fast_layout_tables() -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """Derived tables from `layout_tables()` for fast 0-ULP slot_features:
    - card_idx (36, 436, 5) int64: up to 5 selected card positions 0..7, 8 = zero pad row
    - sel_cnt  (36, 436, 1) float32: number of selected cards per slot
    - kind_oh  (36, 436, 2) float32: one-hot (play, discard) per slot."""
    sel, kind = layout_tables()
    card_idx = th.full((sel.shape[0], N_SLOTS, 5), N_CARDS, dtype=th.long)
    for lay in range(sel.shape[0]):
        for sl in range(N_SLOTS):
            nz = th.nonzero(sel[lay, sl]).squeeze(1)
            if len(nz):
                card_idx[lay, sl, : len(nz)] = nz
    sel_cnt = sel.sum(-1, keepdim=True)
    kind_oh = F.one_hot(kind, 3)[..., 1:].float()
    return card_idx, sel_cnt, kind_oh


def _slot_layout_idx(obs: dict) -> tuple[th.Tensor, th.Tensor]:
    """(lay, on) for each decision in obs, without materializing full (B, N_SLOTS, 8) tables for off decisions."""
    g = obs["global"]
    h = th.round(obs["entity_counts"][:, 0]).long().clamp(0, N_CARDS)
    lay = h * 4 + (g[:, G_HANDS] > 0).long() * 2 + (g[:, G_DISCARDS] > 0).long()
    on = (g[:, G_PHASE_HAND] > 0.5) & (th.round(g[:, G_HAND_SIZE] * 15) <= 8) & (h > 0)
    if "v3" in obs:                 # obs v3 also gives the actual hand length (The Serpent can leave 10 cards in hand)
        on = on & (th.round(obs["v3"][:, V3_HAND] * 16) <= N_CARDS)
    return lay, on


def slot_layout(obs: dict) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """kind (B, N_SLOTS), sel (B, N_SLOTS, 8) for each decision's hand, and on (B,): hand play, a hand-size setting of
    8 or less, at least one card and, under obs v3, at most 8 cards actually in hand. kind and sel are filled whether
    or not the head is on."""
    lay, on = _slot_layout_idx(obs)
    sel, kind = layout_tables()
    return kind[lay], sel[lay], on


def _slot_features_fast(hc: th.Tensor, sel: th.Tensor, in_hand: th.Tensor, lay: th.Tensor) -> th.Tensor:
    """Bit-identical (0 ULP) version of `slot_features` that avoids the (B, 436, 8, 15) 4D broadcast tensor."""
    card_idx, sel_cnt, _ = _fast_layout_tables()
    hc_pad = F.pad(hc, (0, 0, 0, 1))
    idx_b = card_idx[lay]
    b_ix = th.arange(hc.shape[0], device=hc.device).unsqueeze(1)
    pooled_max = hc_pad[b_ix, idx_b[:, :, 0]]
    for k in range(1, 5):
        pooled_max = th.maximum(pooled_max, hc_pad[b_ix, idx_b[:, :, k]])
    rank = th.round(hc[..., 0] * 14).long()
    visible = ((rank >= 2) & (hc[..., 7] < 0.5)).float() * in_hand
    onehot = th.cat([F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)], -1)
    onehot = onehot.float() * visible.unsqueeze(-1)
    sel_oh = sel @ onehot
    kept_oh = onehot.sum(1, keepdim=True) - sel_oh
    return th.cat([sel @ hc, pooled_max, sel_oh, kept_oh, sel_cnt[lay]], -1)


def slot_features(hc: th.Tensor, sel: th.Tensor, in_hand: th.Tensor) -> th.Tensor:
    """(B, S, 65) from card rows hc (B, 8, 15), selections sel (B, S, 8) and the cards in hand in_hand (B, 8).
    Card features are non-negative, so the max over the selected cards is the max of sel * row."""
    pooled_sum = sel @ hc
    pooled_max = (sel.unsqueeze(-1) * hc.unsqueeze(1)).amax(2)
    rank = th.round(hc[..., 0] * 14).long()                               # 2..14 when visible, 0 face down or empty
    visible = ((rank >= 2) & (hc[..., 7] < 0.5)).float() * in_hand
    onehot = th.cat([F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)], -1)
    onehot = onehot.float() * visible.unsqueeze(-1)                       # (B, 8, 17)
    kept = in_hand.unsqueeze(1) - sel
    return th.cat([pooled_sum, pooled_max, sel @ onehot, kept @ onehot, sel.sum(-1, keepdim=True)], -1)


class SlotHeadPolicy(ScoredMenuPolicy):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        if not self.discard:
            raise ValueError("SlotHeadPolicy needs the run10 encoding (honest and discard menus: five menu channels)")
        latent = self.mlp_extractor.latent_dim_pi
        self.slot_head = th.nn.Sequential(th.nn.Linear(N_CARD_FEATURES + 2 + len(self.menu_keys) + latent, HIDDEN), th.nn.Tanh(),
                                          th.nn.Linear(HIDDEN, 1))
        th.nn.init.zeros_(self.slot_head[-1].weight)
        th.nn.init.zeros_(self.slot_head[-1].bias)
        self._slot_obs: dict | None = None
        self.optimizer = self.optimizer_class(self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs)

    def _bias_inputs(self, obs) -> th.Tensor:
        self._slot_obs = obs            # stashed beside the menu, consumed once by _logits_from_latent
        return super()._bias_inputs(obs)

    def _logits_from_latent(self, latent_pi: th.Tensor) -> th.Tensor:
        obs, menu = self._slot_obs, self._menu
        self._slot_obs = None
        logits = super()._logits_from_latent(latent_pi)
        if obs is not None:
            logits = logits + self.slot_term(obs, latent_pi, menu)
        return logits

    def extract_latent(self, obs) -> th.Tensor:
        return self.mlp_extractor.forward_actor(self.extract_features(obs, self.pi_features_extractor))

    def slot_term(self, obs: dict, latent_pi: th.Tensor, menu: th.Tensor | None = None) -> th.Tensor:
        """The head's extra logit per action slot, (B, n_actions); zero wherever the head is off."""
        if menu is None:
            menu = ScoredMenuPolicy._bias_inputs(self, obs)
        lay, on = _slot_layout_idx(obs)
        out = latent_pi.new_zeros(latent_pi.shape[0], int(self.action_space.n))
        idx = th.nonzero(on).squeeze(1)
        if len(idx) == 0:
            return out
        lay_i = lay[idx]
        sel_t, kind_t = layout_tables()
        _, _, kind_oh_t = _fast_layout_tables()
        kind, sel = kind_t[lay_i], sel_t[lay_i]
        in_hand = (th.arange(N_CARDS, device=latent_pi.device) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
        sf = _slot_features_fast(obs["hand_card"][idx].float(), sel, in_hand, lay_i)
        x = th.cat([sf, kind_oh_t[lay_i], menu[idx, :N_SLOTS], latent_pi[idx].unsqueeze(1).expand(-1, N_SLOTS, -1)], -1)
        term = self.slot_head(x).squeeze(-1) * (kind > 0).float()
        return out.index_copy(0, idx, F.pad(term, (0, out.shape[1] - N_SLOTS)))
