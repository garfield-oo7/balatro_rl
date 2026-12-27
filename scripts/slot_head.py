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
SLOT_ACTS = ("tanh", "softsign", "leaky_relu", "hardtanh", "silu")
SLOT_ACT_IDS = {name: i for i, name in enumerate(SLOT_ACTS)}
LEAKY_RELU_SLOPE = 0.1


def make_slot_act(name: str) -> th.nn.Module:
    """Build the validated slot_head activation module for `name`."""
    if name == "tanh":
        return th.nn.Tanh()
    if name == "softsign":
        return th.nn.Softsign()
    if name == "leaky_relu":
        return th.nn.LeakyReLU(LEAKY_RELU_SLOPE)
    if name == "hardtanh":
        return th.nn.Hardtanh(-1.0, 1.0)
    if name == "silu":
        return th.nn.SiLU()
    raise ValueError(f"slot_act {name!r} not in {SLOT_ACTS}")


def slot_act_name(policy: Any) -> str:
    """Return the validated slot_head activation name for a SlotHeadPolicy."""
    act = policy.slot_head[1]
    if isinstance(act, th.nn.Tanh):
        return "tanh"
    if isinstance(act, th.nn.Softsign):
        return "softsign"
    if isinstance(act, th.nn.LeakyReLU) and abs(float(act.negative_slope) - LEAKY_RELU_SLOPE) < 1e-7:
        return "leaky_relu"
    if isinstance(act, th.nn.Hardtanh) and float(act.min_val) == -1.0 and float(act.max_val) == 1.0:
        return "hardtanh"
    if isinstance(act, th.nn.SiLU):
        return "silu"
    raise ValueError(f"Unsupported slot_head activation {act!r}; expected one of {SLOT_ACTS}")


def slot_act_id(policy: Any) -> int:
    """Return integer activation ID (0..4) for C++/Metal backends."""
    return SLOT_ACT_IDS[slot_act_name(policy)]


def is_supported_slot_act(module: th.nn.Module) -> bool:
    """True when `module` is one of the 5 supported slot_head activation modules."""
    if isinstance(module, (th.nn.Tanh, th.nn.Softsign, th.nn.SiLU)):
        return True
    if isinstance(module, th.nn.LeakyReLU):
        return abs(float(module.negative_slope) - LEAKY_RELU_SLOPE) < 1e-7
    if isinstance(module, th.nn.Hardtanh):
        return float(module.min_val) == -1.0 and float(module.max_val) == 1.0
    return False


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


@functools.lru_cache(maxsize=1)
def _dense_preproj_tables() -> tuple[th.Tensor, th.Tensor]:
    """Static layout tensors for `_DensePreProjSlotHead`: lay_static (36, 436, 3) and valid_mask (36, 436)."""
    _, kind = layout_tables()
    _, sel_cnt, kind_oh = _fast_layout_tables()
    return th.cat([sel_cnt, kind_oh], -1), (kind > 0).float()


class _DensePreProjSlotHead(th.autograd.Function):
    """Algebraically exact pre-projected forward and backward for `SlotHeadPolicy.slot_head` during training.

    Computes the same function as `Linear(200, 64) -> Tanh -> Linear(64, 1)` masked by `(kind > 0)` without
    allocating the `(B_hand, 436, 200)` concatenated input or its backward gradient tensor. Differs from the dense
    path only by float32 BLAS reduction order (`< 1e-13` relative error in float64).
    """

    @staticmethod
    def forward(ctx, hc, lay_i, in_hand, menu, latent, w1, b1, w2, b2, act_id: int = 0, slot_center: bool = False):
        dtype, device = w1.dtype, w1.device
        n = hc.shape[0]
        sel_t, _ = layout_tables()
        card_idx_t, _, _ = _fast_layout_tables()
        lay_static_t, valid_mask_t = _dense_preproj_tables()

        s_c = sel_t[lay_i].to(device=device, dtype=dtype)
        m_valid = valid_mask_t[lay_i].to(device=device, dtype=dtype)
        lay_static = lay_static_t.to(device=device, dtype=dtype)

        w_sum, w_max, w_sel, w_kept, w_lay, w_menu, w_lat = (
            w1[:, 0:15], w1[:, 15:30], w1[:, 30:47], w1[:, 47:64], w1[:, 64:67], w1[:, 67:72], w1[:, 72:],
        )
        rank = th.round(hc[..., 0] * 14).long()
        vis = ((rank >= 2) & (hc[..., 7] < 0.5)).to(dtype=dtype) * in_hand
        oh = th.cat(
            [F.one_hot((rank - 2).clamp(0, 12), 13), F.one_hot(th.round(hc[..., 1] * 3).long().clamp(0, 3), 4)],
            dim=-1,
        ).to(dtype=dtype) * vis.unsqueeze(-1)
        oh_sum = oh.sum(1)

        card_proj = F.linear(hc, w_sum) + F.linear(oh, w_sel - w_kept)
        dec_proj = F.linear(latent, w_lat) + F.linear(oh_sum, w_kept)
        lay_proj = F.linear(lay_static, w_lay, b1)

        hc_pad = F.pad(hc, (0, 0, 0, 1))
        idx_c = card_idx_t[lay_i].to(device=device)
        b_ix = th.arange(n, device=device).unsqueeze(1)
        pm = hc_pad[b_ix, idx_c[:, :, 0]]
        for k in range(1, 5):
            pm = th.maximum(pm, hc_pad[b_ix, idx_c[:, :, k]])

        h = th.bmm(s_c, card_proj)
        h.add_(dec_proj.unsqueeze(1))
        h.add_(lay_proj[lay_i])
        h.add_(F.linear(pm, w_max))
        h.add_(F.linear(menu, w_menu))
        if act_id == 0:
            h.tanh_()
            saved_h = h
        elif act_id == 1:
            h.div_(h.abs().add_(1.0))
            saved_h = h
        elif act_id == 2:
            h = F.leaky_relu(h, negative_slope=LEAKY_RELU_SLOPE)
            saved_h = h
        elif act_id == 3:
            h = F.hardtanh(h, -1.0, 1.0)
            saved_h = h
        elif act_id == 4:
            # SiLU is not invertible from h alone; save pre-activation x for exact backward.
            saved_h = h
            h = F.silu(saved_h)
        else:
            raise ValueError(f"Unsupported act_id {act_id}")
        out = F.linear(h, w2, b2).squeeze(-1) * m_valid
        if slot_center:
            cnt = m_valid.sum(dim=-1, keepdim=True).clamp(min=1.0)
            out = (out - out.sum(dim=-1, keepdim=True) / cnt) * m_valid
        ctx.save_for_backward(hc, oh, oh_sum, pm, menu, lay_i, latent, saved_h, w1, w2)
        ctx.act_id = int(act_id)
        ctx.slot_center = bool(slot_center)
        return out

    @staticmethod
    def backward(ctx, grad_out):
        hc, oh, oh_sum, pm, menu, lay_i, latent, saved_h, w1, w2 = ctx.saved_tensors
        dtype, device = w1.dtype, w1.device
        n = hc.shape[0]
        hidden = saved_h.shape[-1]
        sel_t, _ = layout_tables()
        lay_static_t, valid_mask_t = _dense_preproj_tables()

        s_c = sel_t[lay_i].to(device=device, dtype=dtype)
        m_valid = valid_mask_t[lay_i].to(device=device, dtype=dtype)
        go_2d = grad_out * m_valid
        if ctx.slot_center:
            cnt = m_valid.sum(dim=-1, keepdim=True).clamp(min=1.0)
            go_2d = (go_2d - go_2d.sum(dim=-1, keepdim=True) / cnt) * m_valid
        go = go_2d.reshape(-1, 1)
        sh_flat = saved_h.reshape(-1, hidden)
        act_id = ctx.act_id
        if act_id == 4:
            sig = th.sigmoid(sh_flat)
            h_flat = sh_flat * sig
            dact = sig * (1.0 + sh_flat * (1.0 - sig))
        else:
            h_flat = sh_flat
            if act_id == 0:
                dact = h_flat.mul(h_flat).neg_().add_(1.0)
            elif act_id == 1:
                sp = h_flat.abs().neg_().add_(1.0)
                dact = sp.mul_(sp)
            elif act_id == 2:
                dact = th.where(th.isnan(h_flat), h_flat, th.where(h_flat > 0.0, 1.0, LEAKY_RELU_SLOPE))
            elif act_id == 3:
                dact = th.where(th.isnan(h_flat), h_flat, th.where(h_flat.abs() < 1.0, 1.0, 0.0))
            else:
                raise ValueError(f"Unsupported act_id {act_id}")
        gw2 = go.t() @ h_flat
        gb2 = go.sum(0)
        dh = (go @ w2).mul_(dact)
        dh3 = dh.view(n, N_SLOTS, hidden)

        g_dec = dh3.sum(1)
        w_lat = w1[:, 72:]
        g_lat = g_dec @ w_lat
        gw_lat = g_dec.t() @ latent

        g_card = th.bmm(s_c.transpose(1, 2), dh3)
        gc_flat = g_card.reshape(-1, hidden)
        gw_sum = gc_flat.t() @ hc.reshape(-1, 15)
        gw_sel = gc_flat.t() @ oh.reshape(-1, 17)
        gw_kept = g_dec.t() @ oh_sum - gw_sel

        gw_max = dh.t() @ pm.reshape(-1, 15)
        gw_menu = dh.t() @ menu.reshape(-1, 5)
        gw_lay = dh.t() @ lay_static_t[lay_i].to(device=device, dtype=dtype).reshape(-1, 3)
        gb1 = dh.sum(0)
        gw1 = th.cat([gw_sum, gw_max, gw_sel, gw_kept, gw_lay, gw_menu, gw_lat], dim=1)
        return None, None, None, None, g_lat, gw1, gb1, gw2, gb2, None, None


def _slot_layout_idx(obs: dict) -> tuple[th.Tensor, th.Tensor]:
    """(lay, on) for each decision in obs, without materializing full (B, N_SLOTS, 8) tables for off decisions."""
    g = obs["global"]
    h = th.round(obs["entity_counts"][:, 0]).long().clamp(0, N_CARDS)
    lay = h * 4 + (g[:, G_HANDS] > 0).long() * 2 + (g[:, G_DISCARDS] > 0).long()
    on = (g[:, G_PHASE_HAND] > 0.5) & (th.round(g[:, G_HAND_SIZE] * 15) <= 8) & (h > 0)
    if "v3" in obs:                 # obs v3 also gives the actual hand length (The Serpent can leave 10 cards in hand)
        on = on & (th.round(obs["v3"][:, V3_HAND] * 16) <= N_CARDS)
    if "pending" in obs:            # --joker-moves: slot head off on sub-steps (PickFrom / PickTo)
        on = on & (obs["pending"][:, 0] > 0.5)
    if "hand_pending" in obs:       # --hand-moves: slot head off on hand-move sub-steps (PickFrom / PickTo)
        on = on & (obs["hand_pending"][:, 0] > 0.5)
    if "tarot_pending" in obs:      # --tarot-steps: slot head off on Tarot/Spectral target sub-steps
        on = on & (obs["tarot_pending"][:, 0] <= 0.5)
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
    def __init__(self, *args: Any, slot_act: str = "tanh", head_width: int = HIDDEN, slot_center: bool = False, **kwargs: Any) -> None:
        if slot_act not in SLOT_ACTS:
            raise ValueError(f"slot_act {slot_act!r} not in {SLOT_ACTS}")
        if not isinstance(head_width, int) or isinstance(head_width, bool) or head_width <= 0:
            raise ValueError(f"head_width must be a positive int, got {head_width!r}")
        if not isinstance(slot_center, bool):
            raise ValueError(f"slot_center must be bool, got {slot_center!r}")
        super().__init__(*args, **kwargs)
        if not self.discard:
            raise ValueError("SlotHeadPolicy needs the run10 encoding (honest and discard menus: five menu channels)")
        self.slot_act = slot_act
        self.head_width = int(head_width)
        self.slot_center = bool(slot_center)
        latent = self.mlp_extractor.latent_dim_pi
        self.slot_head = th.nn.Sequential(
            th.nn.Linear(N_CARD_FEATURES + 2 + len(self.menu_keys) + latent, self.head_width),
            make_slot_act(slot_act),
            th.nn.Linear(self.head_width, 1),
        )
        th.nn.init.zeros_(self.slot_head[-1].weight)
        th.nn.init.zeros_(self.slot_head[-1].bias)
        self._slot_obs: dict | None = None
        self._fast_slot_head: bool = True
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
        sc = bool(getattr(self, "slot_center", False))
        if getattr(self, "_fast_slot_head", True) and self.training and th.is_grad_enabled():
            lin1, lin2 = self.slot_head[0], self.slot_head[2]
            dtype = lin1.weight.dtype
            in_hand = (th.arange(N_CARDS, device=latent_pi.device) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).to(dtype=dtype)
            term = _DensePreProjSlotHead.apply(
                obs["hand_card"][idx].to(dtype=dtype),
                lay_i,
                in_hand,
                menu[idx, :N_SLOTS].to(dtype=dtype),
                latent_pi[idx],
                lin1.weight,
                lin1.bias,
                lin2.weight,
                lin2.bias,
                slot_act_id(self),
                sc,
            )
            return out.index_copy(0, idx, F.pad(term, (0, out.shape[1] - N_SLOTS)))
        sel_t, kind_t = layout_tables()
        _, _, kind_oh_t = _fast_layout_tables()
        kind, sel = kind_t[lay_i], sel_t[lay_i]
        in_hand = (th.arange(N_CARDS, device=latent_pi.device) < th.round(obs["entity_counts"][idx, 0]).unsqueeze(1)).float()
        sf = _slot_features_fast(obs["hand_card"][idx].float(), sel, in_hand, lay_i)
        x = th.cat([sf, kind_oh_t[lay_i], menu[idx, :N_SLOTS], latent_pi[idx].unsqueeze(1).expand(-1, N_SLOTS, -1)], -1)
        m_valid = (kind > 0).float()
        term = self.slot_head(x).squeeze(-1) * m_valid
        if sc:
            cnt = m_valid.sum(dim=-1, keepdim=True).clamp(min=1.0)
            term = (term - term.sum(dim=-1, keepdim=True) / cnt) * m_valid
        return out.index_copy(0, idx, F.pad(term, (0, out.shape[1] - N_SLOTS)))
