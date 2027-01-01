"""v3.0 policy (notes/decisions/v3/build_plan.md 2.2, 2.6): ShopHeadPolicy built from scratch plus a pooled shop-aware critic.

The shop rows come in one of two layouts, read from the observation space:

    reference (obs v3, build plan 2.2): shop_base (64, 63), shop_cards (32, 15), shop_refs (A, 4) with A the action count.
        Action i is a shop entry when shop_refs[i, 0] > 0; its row is rebuilt as
            [shop_base[base - 1] with NCARDS = n_targets / 5, shop_cards[t1 - 1], shop_cards[t2 - 1], shop_cards[t3 - 1]]
        (108 wide, zeros for an absent target). Only these populated (decision, action) pairs are gathered and scored.
    dense (obs v2, and S0's v3 placeholder): shop_actions (n_rows, width), row i describes action i, VALID column 61.

Actor: ShopHeadPolicy with offers=True (menu bias, slot head, shop head). Its trunk is LayerNorm over the flattened
observation without the shop-row keys, then net_arch [128, 128] with SiLU. In the shop and pack_opening phases the
head scores each populated row ([row without KEY, key_emb(KEY)] + context projection, 64-64-1 tanh) and every other
action index gets NEG; the dense layout keeps ShopHeadPolicy's dense scoring of the first n_rows indices.

Critic, with its own features extractor, embedding and layers (no gradient reaches the actor's key_emb or trunk):

    input = the flattened observation without the five menu* keys and the shop-row keys
            + sum and max over the decision's populated shop rows (phase-gated, as the actor's) of
              SiLU(Linear([row without the KEY column, vf_key_emb(KEY)], VF_ROW))   (zeros when there is none)
            + sum of vf_key_emb over the held jokers (obs joker[..., 0] * NUM_CENTER_KEYS, count entity_counts[:, 1])

then LayerNorm and its own net_arch [128, 128] with SiLU, then SB3's value_net. Both the actor head and the critic run
their row layers on the packed populated rows only (gather, then index_add / scatter_reduce back), never on every
action slot, and the observation is preprocessed once for both extractors.

Models load with MaskablePPO.load as long as this module is importable as `v3_policy` (every script puts scripts/ on
sys.path).
"""
from __future__ import annotations

from typing import Any

import gymnasium as gym
import torch as th
import torch.nn.functional as F
from stable_baselines3.common.policies import BaseModel
from stable_baselines3.common.preprocessing import preprocess_obs
from stable_baselines3.common.torch_layers import BaseFeaturesExtractor, CombinedExtractor

import v3_copier
from shop_head import E_JOKER, EMB, G_PHASE_PACK, G_PHASE_SHOP, HIDDEN, NEG, SELL_COL, ShopHeadPolicy
from shop_view import KEY, NCARDS, VALID
from slot_head import G_PHASE_HAND, SlotHeadPolicy
from v3_shapes import HAND_MOVE_SLOTS, HAND_PENDING_DIM, HMOVE_REFS_V3, HMOVE_ROW_IN_W, MOVE_JOKERS_V3, MOVE_ROW_IN_W

G_PHASE_BLIND = 0
MOVE_PHASE_COUNT = 4  # 0=BlindSelect, 1=SelectingHand, 2=Shop, 3=PackOpening

MENU_KEYS = ("menu", "menu_high", "menu_hidden", "menu_discard", "menu_discard_ratio")
REF_KEYS = ("shop_base", "shop_cards", "shop_refs")
MOVE_ROW_KEYS = ("move_jokers", "move_refs")
HMOVE_ROW_KEYS = ("hmove_refs",)
ROW_KEYS = REF_KEYS + ("shop_actions",) + MOVE_ROW_KEYS + HMOVE_ROW_KEYS    # row keys: read by heads/critic pooling, never flattened
VF_ROW = 64                         # default width of one encoded shop row in the critic
NET_ARCH = [128, 128]
SUPPORTED_TRUNK_WIDTHS = (128, 256)
SUPPORTED_HEAD_WIDTHS = (64, 128)


def is_reference(space: gym.spaces.Dict) -> bool:
    """True for the reference layout (shop_base, shop_cards, shop_refs), False for the dense shop_actions key."""
    sp = space.spaces
    if ("shop_refs" in sp) == ("shop_actions" in sp) or ("shop_refs" in sp and not all(k in sp for k in REF_KEYS)):
        raise ValueError(f"V3Policy needs either {REF_KEYS} or shop_actions in the observation space, got {sorted(sp)}")
    return "shop_refs" in sp


def row_shape(space: gym.spaces.Dict) -> tuple[int, int]:
    """(action indices with a row, row width with the KEY column)."""
    sp = space.spaces
    if is_reference(space):
        n_targets = sp["shop_refs"].shape[1] - 1
        return sp["shop_refs"].shape[0], sp["shop_base"].shape[1] + n_targets * sp["shop_cards"].shape[1]
    n_rows, width = sp["shop_actions"].shape
    return n_rows, width


def is_tarot_substep(obs: dict) -> th.Tensor:
    """(B,) bool: the decision is a `--tarot-steps` target-selection sub-step."""
    g = obs["global"]
    if "tarot_pending" in obs:
        return obs["tarot_pending"][:, 0] > 0.5
    return th.zeros(g.shape[0], dtype=th.bool, device=g.device)


def is_move_substep(obs: dict) -> th.Tensor:
    """(B,) bool: the decision is a `--joker-moves` or `--hand-moves` sub-step (`PickFrom`/`PickTo`, excluding Tarot)."""
    g = obs["global"]
    has_p = "pending" in obs
    has_hp = "hand_pending" in obs
    if not has_p and not has_hp:
        return th.zeros(g.shape[0], dtype=th.bool, device=g.device)
    sub = (obs["pending"][:, 0] <= 0.5) if has_p else th.zeros(g.shape[0], dtype=th.bool, device=g.device)
    if has_hp:
        sub = sub | (obs["hand_pending"][:, 0] <= 0.5)
    return sub & (~is_tarot_substep(obs))


def shop_phase(obs: dict) -> th.Tensor:
    """(B,) bool: the decision is in the shop or pack_opening phase (and top-level when sub-step keys are present)."""
    g = obs["global"]
    sh = (g[:, G_PHASE_SHOP] > 0.5) | (g[:, G_PHASE_PACK] > 0.5)
    if "pending" in obs:
        sh = sh & (obs["pending"][:, 0] > 0.5)
    if "hand_pending" in obs:
        sh = sh & (obs["hand_pending"][:, 0] > 0.5)
    if "tarot_pending" in obs:
        sh = sh & (obs["tarot_pending"][:, 0] <= 0.5)
    return sh


def shop_replace_phase(obs: dict) -> th.Tensor:
    """(B,) bool: rows whose non-`shop_refs` logits are replaced with `NEG` (Shop/Pack top-level and Tarot target sub-steps)."""
    sh = shop_phase(obs)
    if "tarot_pending" in obs:
        sh = sh | (obs["tarot_pending"][:, 0] > 0.5)
    return sh


def move_rows(obs: dict, n_keys: int) -> tuple[th.Tensor, th.Tensor, th.Tensor, th.Tensor, th.Tensor]:
    """Populated `--joker-moves` entries across the batch: `(b, a, base_67, from_key_id, to_key_id)`."""
    refs = obs["move_refs"]
    mj = obs["move_jokers"].float()
    dtype = mj.dtype
    device = mj.device
    b, r = th.nonzero(refs[..., 0] > 0.5, as_tuple=True)
    if len(b) == 0:
        empty_i = b.new_empty(0, dtype=th.long)
        return empty_i, empty_i, mj.new_empty((0, 67)), empty_i, empty_i
    row = th.round(refs[b, r]).long()
    kind = row[:, 0]
    a = row[:, 1]
    fr = row[:, 2]
    to = row[:, 3]
    is_undo = row[:, 4].to(dtype)
    n_slots = MOVE_JOKERS_V3[0]
    fr_valid = (fr >= 1) & (fr <= n_slots)
    to_valid = (to >= 1) & (to <= n_slots)
    fr_idx = th.where(fr_valid, fr, fr.new_zeros(()))
    to_idx = th.where(to_valid, to, to.new_zeros(()))
    mj_pad = F.pad(mj, (0, 0, 1, 0))
    fr_row = mj_pad[b, fr_idx]
    to_row = mj_pad[b, to_idx]
    kind_oh = F.one_hot((kind - 1).clamp(0, 2), 3).to(dtype)
    fr_oh = F.one_hot((fr_idx - 1).clamp(0, n_slots - 1), n_slots).to(dtype) * fr_valid.unsqueeze(-1).to(dtype)
    to_oh = F.one_hot((to_idx - 1).clamp(0, n_slots - 1), n_slots).to(dtype) * to_valid.unsqueeze(-1).to(dtype)
    dir_dist = th.where((kind == 3) & fr_valid & to_valid, (to - fr).to(dtype) / float(n_slots),
                        th.zeros(len(b), dtype=dtype, device=device))
    base_67 = th.cat([kind_oh, fr_row, fr_oh, to_row, to_oh, is_undo.unsqueeze(-1), dir_dist.unsqueeze(-1)], dim=1)
    fr_key = th.where(fr_valid, th.round(fr_row[:, 0] * n_keys).long().clamp(0, n_keys), fr.new_zeros(()))
    to_key = th.where(to_valid, th.round(to_row[:, 0] * n_keys).long().clamp(0, n_keys), to.new_zeros(()))
    return b, a, base_67, fr_key, to_key


def hmove_rows(obs: dict) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """Populated `--hand-moves` entries across the batch: `(b, a, x_99)` reading scrubbed `shop_cards`."""
    refs = obs["hmove_refs"]
    sc = obs["shop_cards"].float()
    dtype = sc.dtype
    device = sc.device
    b, r = th.nonzero(refs[..., 0] > 0.5, as_tuple=True)
    if len(b) == 0:
        empty_i = b.new_empty(0, dtype=th.long)
        return empty_i, empty_i, sc.new_empty((0, HMOVE_ROW_IN_W))
    row = th.round(refs[b, r]).long()
    kind = row[:, 0]
    a = row[:, 1]
    fr = row[:, 2]
    to = row[:, 3]
    is_undo = row[:, 4].to(dtype)
    n_slots = HAND_MOVE_SLOTS
    fr_valid = (fr >= 1) & (fr <= n_slots)
    to_valid = (to >= 1) & (to <= n_slots)
    fr_idx = th.where(fr_valid, fr, fr.new_zeros(()))
    to_idx = th.where(to_valid, to, to.new_zeros(()))
    sc_pad = F.pad(sc, (0, 0, 1, 0))
    fr_row = sc_pad[b, fr_idx]
    to_row = sc_pad[b, to_idx]
    kind_oh = F.one_hot((kind - 1).clamp(0, 2), 3).to(dtype)
    fr_oh = F.one_hot((fr_idx - 1).clamp(0, n_slots - 1), n_slots).to(dtype) * fr_valid.unsqueeze(-1).to(dtype)
    to_oh = F.one_hot((to_idx - 1).clamp(0, n_slots - 1), n_slots).to(dtype) * to_valid.unsqueeze(-1).to(dtype)
    dir_dist = th.where((kind == 3) & fr_valid & to_valid, (to - fr).to(dtype) / float(n_slots),
                        th.zeros(len(b), dtype=dtype, device=device))
    x_99 = th.cat([kind_oh, fr_row, fr_oh, to_row, to_oh, is_undo.unsqueeze(-1), dir_dist.unsqueeze(-1)], dim=1)
    return b, a, x_99


def shop_rows(obs: dict) -> tuple[th.Tensor, th.Tensor, th.Tensor]:
    """The populated shop entries of the shop and pack_opening decisions (plus Tarot target sub-steps and held
    UseConsumable entries when `--tarot-steps` is on), packed: (b, a, rows) with b the decision, a the action index
    and rows (P, width) each entry's row with the KEY column. Reference layout: shop_refs[b, a, 0] > 0, row rebuilt
    from shop_base and shop_cards; dense layout: shop_actions[b, a, VALID] > 0.5. Rows keep the obs dtype."""
    if "shop_refs" in obs:
        refs = obs["shop_refs"]
        if "tarot_pending" in obs:
            allow = ~is_move_substep(obs)
        else:
            allow = shop_phase(obs)
        b, a = th.nonzero((refs[..., 0] > 0.5) & allow.unsqueeze(1), as_tuple=True)
        r = th.round(refs[b, a]).long()
        base = obs["shop_base"][b, r[:, 0] - 1]
        cards = F.pad(obs["shop_cards"], (0, 0, 1, 0))[b.unsqueeze(1), r[:, 1:]]     # index 0: a zero row
        n = (r[:, 1:] > 0).sum(1, keepdim=True).to(base.dtype) / 5
        return b, a, th.cat([base[:, :NCARDS], n, base[:, NCARDS + 1:], cards.flatten(1)], 1)
    shop = shop_phase(obs)
    sa = obs["shop_actions"]
    b, a = th.nonzero((sa[..., VALID] > 0.5) & shop.unsqueeze(1), as_tuple=True)
    return b, a, sa[b, a]


def key_inputs(rows: th.Tensor, emb: th.nn.Embedding) -> th.Tensor:
    """A row's layer input: the row without its KEY column, then the embedding of that center key."""
    key = th.round(rows[..., KEY]).long().clamp(0, emb.num_embeddings - 1)
    return th.cat([rows[..., :KEY], rows[..., KEY + 1:], emb(key)], -1)


class V3ActorExtractor(CombinedExtractor):
    """CombinedExtractor over every key but the shop-row keys, in the space's own (sorted) order.

    When `compact_actor=True`, strips `MENU_KEYS` (already read directly by `slot_head` and `menu_weights`) and
    appends positional held-joker embeddings `(8 * EMB = 64)` via `pi_key_emb` (zero-masked by `entity_counts`).
    """

    def __init__(self, observation_space: gym.spaces.Dict, compact_actor: bool = False, **kwargs: Any) -> None:
        self.compact_actor = bool(compact_actor)
        exclude = (ROW_KEYS + MENU_KEYS) if self.compact_actor else ROW_KEYS
        super().__init__(gym.spaces.Dict({k: v for k, v in observation_space.spaces.items() if k not in exclude}), **kwargs)
        self._flat_only = all(isinstance(m, th.nn.Flatten) for m in self.extractors.values())
        self._keys = tuple(self.extractors.keys())
        if self.compact_actor:
            from jackdaw.env.observation import NUM_CENTER_KEYS
            self.n_keys = NUM_CENTER_KEYS
            self.pi_key_emb = th.nn.Embedding(NUM_CENTER_KEYS + 1, EMB, padding_idx=0)
            self._features_dim = int(self._features_dim) + 8 * EMB

    def forward(self, observations: dict[str, th.Tensor]) -> th.Tensor:
        if self._flat_only:
            flat = th.cat([observations[k].flatten(1) for k in self._keys], dim=1)
        else:
            flat = super().forward(observations)
        if not self.compact_actor:
            return flat
        jk = th.round(observations["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (
            th.arange(jk.shape[1], device=jk.device) < th.round(observations["entity_counts"][:, E_JOKER]).unsqueeze(1)
        ).unsqueeze(-1)
        return th.cat([flat, (self.pi_key_emb(jk) * held).flatten(1)], dim=1)


def _masked_real_entropy(logits: th.Tensor, ent_mask: th.Tensor) -> th.Tensor:
    """Exact Shannon entropy over `ent_mask`, returning 0 with exact zero gradient on rows with no legal entries."""
    return _masked_entropy_lse(logits, ent_mask)[0]


def _masked_entropy_lse(logits: th.Tensor, ent_mask: th.Tensor) -> tuple[th.Tensor, th.Tensor]:
    """(entropy, log-sum-exp) over `ent_mask`; both 0 with exact zero gradient on rows with no legal entries."""
    any_legal = ent_mask.any(dim=-1, keepdim=True)
    with th.no_grad():
        max_v = logits.masked_fill(~ent_mask, -float("inf")).amax(dim=-1, keepdim=True)
        max_v = th.where(any_legal, max_v, th.zeros_like(max_v))
    shifted = th.where(ent_mask, logits - max_v, th.zeros_like(logits))
    exp_s = th.where(ent_mask, th.exp(shifted), th.zeros_like(logits))
    sum_e = exp_s.sum(dim=-1, keepdim=True)
    safe_sum = th.where(any_legal, sum_e, th.ones_like(sum_e))
    log_sum = th.log(safe_sum)
    lsm = th.where(ent_mask, shifted - log_sum, th.zeros_like(logits))
    p = th.where(ent_mask, exp_s / safe_sum, th.zeros_like(logits))
    ent = -(p * lsm).sum(dim=-1)
    any_row = any_legal.squeeze(-1)
    return th.where(any_row, ent, th.zeros_like(ent)), (max_v + log_sum).squeeze(-1)


def _masked_lse(logits: th.Tensor, mask: th.Tensor) -> th.Tensor:
    """Log-sum-exp over `mask`; 0 with exact zero gradient on rows with no entry."""
    any_legal = mask.any(dim=-1, keepdim=True)
    with th.no_grad():
        max_v = logits.masked_fill(~mask, -float("inf")).amax(dim=-1, keepdim=True)
        max_v = th.where(any_legal, max_v, th.zeros_like(max_v))
    exp_s = th.where(mask, th.exp(th.where(mask, logits - max_v, th.zeros_like(logits))), th.zeros_like(logits))
    sum_e = exp_s.sum(dim=-1, keepdim=True)
    return (max_v + th.log(th.where(any_legal, sum_e, th.ones_like(sum_e)))).squeeze(-1)


# The joker-moves entropy bonus this code trains with, recorded in the manifest and checked on --resume: "real" was Fix A
# (4704d762, unweighted H_real, 21 Dec 2026), "weighted_real" is H_eff below.
JM_ENT_MODE = "weighted_real"


def _move_phase_idx(obs: dict) -> th.Tensor:
    """(B,) long in {-1, 0, 1, 2, 3}: 0=BlindSelect, 1=SelectingHand, 2=Shop, 3=PackOpening, -1=other."""
    g = obs["global"]
    ph = th.full((g.shape[0],), -1, dtype=th.long, device=g.device)
    ph = th.where(g[:, G_PHASE_BLIND] > 0.5, ph.new_full((), 0), ph)
    ph = th.where(g[:, G_PHASE_HAND] > 0.5, ph.new_full((), 1), ph)
    ph = th.where(g[:, G_PHASE_SHOP] > 0.5, ph.new_full((), 2), ph)
    ph = th.where(g[:, G_PHASE_PACK] > 0.5, ph.new_full((), 3), ph)
    return ph


def _safe_softplus(x: th.Tensor) -> th.Tensor:
    """Overflow-free exact softplus `log(1 + exp(x))` without PyTorch's `threshold=20` discontinuity."""
    return th.where(x > 0.0, x + th.log1p(th.exp(-x.clamp(min=0.0))), th.log1p(th.exp(x.clamp(max=0.0))))


MOVE_PRIOR_MODES = ("two_sided", "floor")


def _move_prior_kl(
    logits: th.Tensor,
    obs: dict,
    legal: th.Tensor,
    real: th.Tensor,
    jm_prior: float,
    hm_prior: float,
    *,
    repeat_zero: bool = True,
    mode: str = "two_sided",
) -> th.Tensor:
    """Reverse-KL exploration prior over legal top-level action families.

    `mode="two_sided"` (default): exact 3-way `D_KL(pi_0 || g)` over `g = (r, p_J, p_H)`.
    `mode="floor"`: per-family one-sided floor Reverse-KL over conditional odds `p_tilde_m = sigmoid(z_m - lse_R)`,
    active for first-entry moves ONLY when `p_tilde_m < pi_{0,m}` (C^1-smooth with zero gradient and zero upper brake
    whenever `p_tilde_m >= pi_{0,m}`), while keeping the repeat brake `softplus(z_m - lse_R)` (gradient `+p_tilde_m`)
    active on repeat moves (`pending[:, 3] > 0` / `hand_pending[:, 3] > 0`) when `repeat_zero=True`.

    Computed strictly in log-space with zero contribution on sub-steps or rows lacking either a legal real action or
    a legal move entry.
    """
    import math
    if mode not in MOVE_PRIOR_MODES:
        raise ValueError(f"Unsupported move prior mode {mode!r}; expected one of {MOVE_PRIOR_MODES}")
    bsz = logits.shape[0]
    device = logits.device
    top = (~is_move_substep(obs)) & (~is_tarot_substep(obs))
    has_real = real.any(dim=-1)
    row_idx = th.arange(bsz, device=device)

    has_jm = th.zeros(bsz, dtype=th.bool, device=device)
    jm_a = th.zeros(bsz, dtype=th.long, device=device)
    if "move_refs" in obs:
        mr = obs["move_refs"]
        is_ent = (th.round(mr[..., 0]).long() == 1) & top.unsqueeze(1)
        if is_ent.any():
            be, re = is_ent.nonzero(as_tuple=True)
            ae = th.round(mr[be, re, 1]).long()
            leg_e = legal[be, ae]
            if leg_e.any():
                has_jm[be[leg_e]] = True
                jm_a[be[leg_e]] = ae[leg_e]

    has_hm = th.zeros(bsz, dtype=th.bool, device=device)
    hm_a = th.zeros(bsz, dtype=th.long, device=device)
    if "hmove_refs" in obs:
        hr = obs["hmove_refs"]
        is_ent = (th.round(hr[..., 0]).long() == 1) & top.unsqueeze(1)
        if is_ent.any():
            be, re = is_ent.nonzero(as_tuple=True)
            ae = th.round(hr[be, re, 1]).long()
            leg_e = legal[be, ae]
            if leg_e.any():
                has_hm[be[leg_e]] = True
                hm_a[be[leg_e]] = ae[leg_e]

    active = top & has_real & (has_jm | has_hm)
    if not active.any():
        return logits.new_zeros(bsz)

    jm_rep = (obs["pending"][:, 3] > 0.0) if (repeat_zero and "pending" in obs) else th.zeros(bsz, dtype=th.bool, device=device)
    hm_rep = (obs["hand_pending"][:, 3] > 0.0) if (repeat_zero and "hand_pending" in obs) else th.zeros(bsz, dtype=th.bool, device=device)

    p0_j_val = float(jm_prior)
    p0_h_val = float(hm_prior)
    lse_real = _masked_lse(logits, real)
    z_j = logits[row_idx, jm_a]
    z_h = logits[row_idx, hm_a]

    if mode == "floor":
        out = logits.new_zeros(bsz)
        if p0_j_val > 0.0 and has_jm.any():
            delta_j = z_j - lse_real
            thresh_j = math.log(p0_j_val / (1.0 - p0_j_val))
            h_j = -(p0_j_val * math.log(p0_j_val) + (1.0 - p0_j_val) * math.log(1.0 - p0_j_val))
            act_jf = active & has_jm & (~jm_rep) & (delta_j < thresh_j)
            act_jr = active & has_jm & jm_rep
            dj_f = th.where(act_jf, delta_j, logits.new_zeros(bsz))
            dj_r = th.where(act_jr, delta_j, logits.new_zeros(bsz))
            kl_jf = p0_j_val * _safe_softplus(-dj_f) + (1.0 - p0_j_val) * _safe_softplus(dj_f) - h_j
            kl_jr = _safe_softplus(dj_r)
            out = out + th.where(act_jf, kl_jf, logits.new_zeros(bsz)) + th.where(act_jr, kl_jr, logits.new_zeros(bsz))
        if p0_h_val > 0.0 and has_hm.any():
            delta_h = z_h - lse_real
            thresh_h = math.log(p0_h_val / (1.0 - p0_h_val))
            h_h = -(p0_h_val * math.log(p0_h_val) + (1.0 - p0_h_val) * math.log(1.0 - p0_h_val))
            act_hf = active & has_hm & (~hm_rep) & (delta_h < thresh_h)
            act_hr = active & has_hm & hm_rep
            dh_f = th.where(act_hf, delta_h, logits.new_zeros(bsz))
            dh_r = th.where(act_hr, delta_h, logits.new_zeros(bsz))
            kl_hf = p0_h_val * _safe_softplus(-dh_f) + (1.0 - p0_h_val) * _safe_softplus(dh_f) - h_h
            kl_hr = _safe_softplus(dh_r)
            out = out + th.where(act_hf, kl_hf, logits.new_zeros(bsz)) + th.where(act_hr, kl_hr, logits.new_zeros(bsz))
        return out

    pi0_j = th.where(active & has_jm & (~jm_rep), logits.new_full((bsz,), p0_j_val), logits.new_zeros(bsz))
    pi0_h = th.where(active & has_hm & (~hm_rep), logits.new_full((bsz,), p0_h_val), logits.new_zeros(bsz))
    pi0_r = th.where(active, 1.0 - pi0_j - pi0_h, logits.new_ones(bsz))

    lse_legal = _masked_lse(logits, legal)
    log_r = th.where(active, lse_real - lse_legal, logits.new_zeros(bsz))
    pos_j = pi0_j > 0.0
    pos_h = pi0_h > 0.0
    log_pj = th.where(pos_j, z_j - lse_legal, logits.new_zeros(bsz))
    log_ph = th.where(pos_h, z_h - lse_legal, logits.new_zeros(bsz))

    safe_r = th.where(active, pi0_r, logits.new_ones(bsz))
    safe_j = th.where(pos_j, pi0_j, logits.new_ones(bsz))
    safe_h = th.where(pos_h, pi0_h, logits.new_ones(bsz))
    h_pi0 = -(pi0_r * th.log(safe_r) + pi0_j * th.log(safe_j) + pi0_h * th.log(safe_h))
    ce = -(pi0_r * log_r + pi0_j * log_pj + pi0_h * log_ph)
    return th.where(active, ce - h_pi0, logits.new_zeros(bsz))


def _sell_prior_kl(
    logits: th.Tensor,
    obs: dict,
    real: th.Tensor,
    sell_prior: float,
    shop_rows_tuple: tuple[th.Tensor, th.Tensor, th.Tensor] | None = None,
    *,
    return_active: bool = False,
) -> th.Tensor | tuple[th.Tensor, th.Tensor]:
    """One-sided floor Reverse-KL on full-board top-level shop SellJoker probability:

        D_KL(Bern(pi_0) || Bern(p_tilde_S)) * 1[delta_S < logit(pi_0)]

    where S = legal SellJoker real actions, O = legal non-sell real shop actions,
    delta_S = logsumexp(z_S) - logsumexp(z_O), and p_tilde_S = sigmoid(delta_S).
    Active only on top-level shop rows (not move/tarot sub-steps, G_PHASE_SHOP > 0.5) with
    round(entity_counts[:, E_JOKER]) >= 5 and at least one legal action in both S and O.
    Zero loss and zero gradient once delta_S >= logit(pi_0); zero gradient on move-entry logits.
    When `return_active=True`, returns `(kl, active)` where `active` is the `(B,)` bool mask of
    eligible rows (both below-floor and above-floor).
    """
    import math
    bsz = logits.shape[0]
    p0 = float(sell_prior)
    no_active = th.zeros(bsz, dtype=th.bool, device=logits.device)
    if p0 <= 0.0:
        z = logits.new_zeros(bsz)
        return (z, no_active) if return_active else z
    top = (~is_move_substep(obs)) & (~is_tarot_substep(obs))
    in_shop = obs["global"][:, G_PHASE_SHOP] > 0.5
    full_jokers = th.round(obs["entity_counts"][:, E_JOKER]) >= 5.0
    eligible = top & in_shop & full_jokers
    if not eligible.any():
        z = logits.new_zeros(bsz)
        return (z, no_active) if return_active else z

    b, a, rows = shop_rows(obs) if shop_rows_tuple is None else shop_rows_tuple
    sell_mask = th.zeros_like(real)
    if b.numel() > 0:
        is_sell = rows[:, SELL_COL] > 0.5
        if is_sell.any():
            sell_mask[b[is_sell], a[is_sell]] = True
    sell_legal = real & sell_mask
    other_legal = real & (~sell_mask)
    active = eligible & sell_legal.any(dim=-1) & other_legal.any(dim=-1)
    if not active.any():
        z = logits.new_zeros(bsz)
        return (z, active) if return_active else z

    lse_sell = _masked_lse(logits, sell_legal)
    lse_other = _masked_lse(logits, other_legal)
    delta_s = lse_sell - lse_other
    thresh_s = math.log(p0 / (1.0 - p0))
    h_s = -(p0 * math.log(p0) + (1.0 - p0) * math.log(1.0 - p0))
    below = active & (delta_s < thresh_s)
    ds = th.where(below, delta_s, logits.new_zeros(bsz))
    kl = p0 * _safe_softplus(-ds) + (1.0 - p0) * _safe_softplus(ds) - h_s
    out = th.where(below, kl, logits.new_zeros(bsz))
    return (out, active) if return_active else out


def _jm_effective_entropy(
    logits: th.Tensor,
    legal: th.Tensor,
    real: th.Tensor,
    move_tax_scale: float = 1.0,
) -> th.Tensor:
    """Joker-moves entropy bonus: `(1 - move_tax_scale * p_M) * H_real(q)` on top-level rows with a legal move.

    When `move_tax_scale == 1.0` (default), this is `H_eff = (1 - p_M) * H_real(q) = H_full - H_2(p_M)`.
    When decoupled (`--jm-ent-move`, `move_tax_scale = jm_ent_move / ent_coef`), the PPO entropy term becomes
    `-ent_coef * H_real + jm_ent_move * p_M * H_real` while rows without a legal move keep `H_real` and sub-steps get 0.
    """
    h_real, lse_real = _masked_entropy_lse(logits, real)
    weighted = (legal & ~real).any(dim=-1) & real.any(dim=-1)
    # Mask the exponent, not exp's output: on an unweighted row lse_real - lse_legal can exceed 88 (a sub-step whose
    # legal logits sit below -88), exp overflows to inf and where()'s zero upstream gradient times inf is NaN.
    log_s = th.where(weighted, lse_real - _masked_lse(logits, legal), th.zeros_like(h_real))
    h_eff = h_real * th.exp(log_s)
    if move_tax_scale == 1.0:
        return h_eff
    s = float(move_tax_scale)
    return (1.0 - s) * h_real + s * h_eff


class V3CriticExtractor(BaseFeaturesExtractor):
    """The critic's input (module docstring): flat keys, pooled shop rows (sum, max), held-joker embeddings."""

    def __init__(self, observation_space: gym.spaces.Dict, vf_row: int = VF_ROW, pos_joker_emb: bool = False) -> None:
        from jackdaw.env.observation import NUM_CENTER_KEYS
        if not isinstance(vf_row, int) or isinstance(vf_row, bool) or vf_row <= 0:
            raise ValueError(f"vf_row must be a positive int, got {vf_row!r}")
        sp = observation_space.spaces
        flat_keys = [k for k in sp if k not in MENU_KEYS and k not in ROW_KEYS]
        flat = sum(int(th.tensor(sp[k].shape).prod()) for k in flat_keys)
        self.vf_row = int(vf_row)
        self.pos_joker_emb = bool(pos_joker_emb)
        jk_dim = 8 * EMB if self.pos_joker_emb else EMB
        super().__init__(observation_space, flat + 2 * self.vf_row + jk_dim)
        self.flat_keys = flat_keys
        self.n_keys = NUM_CENTER_KEYS
        self.vf_key_emb = th.nn.Embedding(NUM_CENTER_KEYS + 1, EMB, padding_idx=0)
        self.vf_shop_row = th.nn.Linear(row_shape(observation_space)[1] - 1 + EMB, self.vf_row)
        self._precomputed_rows: tuple[th.Tensor, th.Tensor, th.Tensor] | None = None
        self.vf_copy: th.nn.Linear | None = None        # --copier-facts (V3Policy adds it, all zero)

    def pool_rows(self, obs: dict, n: int) -> tuple[th.Tensor, th.Tensor]:
        """(n, vf_row) sum and max of the encoded populated rows per decision; zeros where a decision has none
        (SiLU dips below 0, so an empty max is zero by construction, not by clamping)."""
        rows_tuple = self._precomputed_rows
        self._precomputed_rows = None
        b, _, rows = shop_rows(obs) if rows_tuple is None else rows_tuple
        z = self.vf_shop_row(key_inputs(rows, self.vf_key_emb))
        if self.vf_copy is not None:
            z = z + self.vf_copy(v3_copier.inputs(v3_copier.shop_facts(obs, b, rows, self.n_keys), self.vf_key_emb))
        h = F.silu(z)
        zero = h.new_zeros(n, self.vf_row)
        total = zero.index_add(0, b, h)
        top = zero.scatter_reduce(0, b.unsqueeze(1).expand_as(h), h, "amax", include_self=False)
        return total, top

    def forward(self, obs: dict) -> th.Tensor:
        flat = th.cat([obs[k].flatten(1) for k in self.flat_keys], 1)
        total, top = self.pool_rows(obs, flat.shape[0])
        jk = th.round(obs["joker"][..., 0] * self.n_keys).long().clamp(0, self.n_keys)
        held = (
            th.arange(jk.shape[1], device=jk.device) < th.round(obs["entity_counts"][:, E_JOKER]).unsqueeze(1)
        ).unsqueeze(-1)
        jk_emb = (self.vf_key_emb(jk) * held).flatten(1) if self.pos_joker_emb else (self.vf_key_emb(jk) * held).sum(1)
        return th.cat([flat, total, top, jk_emb], 1)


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
    def __init__(
        self,
        *args: Any,
        head_width: int = HIDDEN,
        jmove_anchor: bool = False,
        jmove_init_bias: float = 0.0,
        hmove_anchor: bool = False,
        hmove_init_bias: float = 0.0,
        move_phase_bias: bool = False,
        compact_actor: bool = False,
        copier_facts: bool = False,
        **kwargs: Any,
    ) -> None:
        if kwargs.get("share_features_extractor", False):
            raise ValueError("V3Policy's critic has its own features extractor (share_features_extractor=False)")
        if kwargs.get("sell_rule") is not None:
            raise ValueError("V3Policy plays every decision itself: no sell_rule")
        if not isinstance(head_width, int) or isinstance(head_width, bool) or head_width <= 0:
            raise ValueError(f"head_width must be a positive int, got {head_width!r}")
        import math
        if not isinstance(jmove_anchor, bool):
            raise ValueError(f"jmove_anchor must be bool, got {jmove_anchor!r}")
        if not (isinstance(jmove_init_bias, (int, float)) and not isinstance(jmove_init_bias, bool) and math.isfinite(float(jmove_init_bias))):
            raise ValueError(f"jmove_init_bias must be a finite float, got {jmove_init_bias!r}")
        if not isinstance(hmove_anchor, bool):
            raise ValueError(f"hmove_anchor must be bool, got {hmove_anchor!r}")
        if not (isinstance(hmove_init_bias, (int, float)) and not isinstance(hmove_init_bias, bool) and math.isfinite(float(hmove_init_bias))):
            raise ValueError(f"hmove_init_bias must be a finite float, got {hmove_init_bias!r}")
        if not isinstance(move_phase_bias, bool):
            raise ValueError(f"move_phase_bias must be bool, got {move_phase_bias!r}")
        if not isinstance(compact_actor, bool):
            raise ValueError(f"compact_actor must be bool, got {compact_actor!r}")
        if not isinstance(copier_facts, bool):
            raise ValueError(f"copier_facts must be bool, got {copier_facts!r}")
        self._init_head_width = int(head_width)
        self.jmove_anchor = bool(jmove_anchor)
        self.jmove_init_bias = float(jmove_init_bias)
        self.hmove_anchor = bool(hmove_anchor)
        self.hmove_init_bias = float(hmove_init_bias)
        self.use_move_phase_bias = bool(move_phase_bias)
        self.compact_actor = bool(compact_actor)
        kwargs["share_features_extractor"] = False
        kwargs.setdefault("offers", True)
        kwargs.setdefault("net_arch", list(NET_ARCH))
        kwargs.setdefault("activation_fn", th.nn.SiLU)
        kwargs.setdefault("features_extractor_class", V3ActorExtractor)
        if self.compact_actor:
            fek = dict(kwargs.get("features_extractor_kwargs") or {})
            fek["compact_actor"] = True
            kwargs["features_extractor_kwargs"] = fek
        super().__init__(*args, head_width=head_width, **kwargs)
        self.reference = is_reference(self.observation_space)
        if self.swaps:
            raise ValueError("V3Policy has no shop08 swap column (shop_actions width 63)")
        self.joker_moves = "move_refs" in self.observation_space.spaces
        self.tarot_steps = "tarot_pending" in self.observation_space.spaces
        self.hand_moves = "hmove_refs" in self.observation_space.spaces
        if (self.jmove_anchor or self.jmove_init_bias != 0.0) and not self.joker_moves:
            raise ValueError("jmove_anchor / jmove_init_bias require joker_moves (move_refs in observation space)")
        if (self.hmove_anchor or self.hmove_init_bias != 0.0) and not self.hand_moves:
            raise ValueError("hmove_anchor / hmove_init_bias require hand_moves (hmove_refs in observation space)")
        if self.use_move_phase_bias and not (self.joker_moves or self.hand_moves):
            raise ValueError("move_phase_bias requires joker_moves or hand_moves")
        if self.joker_moves:
            latent = self.mlp_extractor.latent_dim_pi
            hw = self.head_width
            self.move_row = th.nn.Linear(MOVE_ROW_IN_W, hw)
            self.move_ctx = th.nn.Linear(latent, hw, bias=False)
            self.move_mid = th.nn.Linear(hw, hw)
            self.move_out = th.nn.Linear(hw, 1)
            th.nn.init.zeros_(self.move_out.weight)
            th.nn.init.constant_(self.move_out.bias, self.jmove_init_bias)
            if self.use_move_phase_bias:
                self.move_phase_bias = th.nn.Parameter(th.zeros(MOVE_PHASE_COUNT))
        if self.hand_moves:
            latent = self.mlp_extractor.latent_dim_pi
            hw = self.head_width
            self.hmove_row = th.nn.Linear(HMOVE_ROW_IN_W, hw)
            self.hmove_ctx = th.nn.Linear(latent, hw, bias=False)
            self.hmove_mid = th.nn.Linear(hw, hw)
            self.hmove_out = th.nn.Linear(hw, 1)
            th.nn.init.zeros_(self.hmove_out.weight)
            th.nn.init.constant_(self.hmove_out.bias, self.hmove_init_bias)
            if self.use_move_phase_bias:
                self.hmove_phase_bias = th.nn.Parameter(th.zeros(MOVE_PHASE_COUNT))
        self.copier_facts = copier_facts
        if copier_facts:
            if not (self.reference and self.joker_moves and self.tarot_steps and self.compact_actor):
                raise ValueError("copier_facts is built for obs v3 with joker_moves, tarot_steps and compact_actor")
            hw = self.head_width
            self.vf_features_extractor.vf_copy = th.nn.Linear(v3_copier.IN, hw, bias=False)
            self.copy_shop = th.nn.Linear(v3_copier.IN, hw, bias=False)
            self.copy_move = th.nn.Linear(v3_copier.IN, hw, bias=False)
            for m in (self.vf_features_extractor.vf_copy, self.copy_shop, self.copy_move):
                th.nn.init.zeros_(m.weight)
        if self.joker_moves or self.hand_moves:
            self.optimizer = self.optimizer_class(
                self.parameters(), lr=self.optimizer.param_groups[0]["lr"], **self.optimizer_kwargs
            )
        self._mode_synced: bool | None = None
        self._cache_shop_rows: bool = False
        self._cached_shop_rows: tuple[th.Tensor, th.Tensor, th.Tensor] | None = None
        self._capture_raw_logits: bool = False
        self._last_raw_logits: th.Tensor | None = None
        self._cur_action_masks: Any = None
        self._jm_ent_move_scale: float = 1.0
        self._move_prior_coef: float = 0.0
        self._move_prior_mode: str = "two_sided"
        self._jm_prior: float = 0.0
        self._hm_prior: float = 0.0
        self._last_move_prior_kl: th.Tensor | None = None
        self._sell_prior_coef: float = 0.0
        self._sell_prior: float = 0.0
        self._last_sell_prior_kl: th.Tensor | None = None
        self._last_sell_prior_active: th.Tensor | None = None

    def get_distribution(self, obs, action_masks=None):
        self._cur_action_masks = action_masks
        try:
            return super().get_distribution(obs, action_masks=action_masks)
        finally:
            self._cur_action_masks = None

    def train(self, mode: bool = True):
        self._mode_synced = mode
        return super().train(mode)

    def set_training_mode(self, mode: bool) -> None:
        if self._mode_synced is mode and self.training is mode:
            return
        self.train(mode)

    def _bias_inputs(self, obs) -> th.Tensor:
        self._cached_shop_rows = None
        return super()._bias_inputs(obs)

    def forward(self, obs, deterministic: bool = False, action_masks=None):
        self._cache_shop_rows = True
        self._cached_shop_rows = None
        self._cur_action_masks = action_masks
        self.vf_features_extractor._precomputed_rows = None
        try:
            return super().forward(obs, deterministic=deterministic, action_masks=action_masks)
        finally:
            self._cache_shop_rows = False
            self._cached_shop_rows = None
            self._cur_action_masks = None
            self.vf_features_extractor._precomputed_rows = None

    def evaluate_actions(self, obs, actions, action_masks=None):
        self._cache_shop_rows = True
        self._cached_shop_rows = None
        any_move = bool(self.joker_moves or getattr(self, "hand_moves", False))
        sell_prior_coef = float(getattr(self, "_sell_prior_coef", 0.0))
        need_raw = any_move or (sell_prior_coef > 0.0)
        self._capture_raw_logits = need_raw
        self._last_raw_logits = None
        self._last_move_prior_kl = None
        self._last_sell_prior_kl = None
        self._last_sell_prior_active = None
        self._cur_action_masks = action_masks
        self.vf_features_extractor._precomputed_rows = None
        try:
            values, log_prob, entropy = super().evaluate_actions(obs, actions, action_masks=action_masks)
            if need_raw and self._last_raw_logits is not None:
                raw_logits = self._last_raw_logits
                if action_masks is not None:
                    ent_mask = th.as_tensor(action_masks, device=raw_logits.device, dtype=th.bool).clone()
                else:
                    ent_mask = th.ones_like(raw_logits, dtype=th.bool)
                # Only zero entropy on move sub-steps (joker or hand PickFrom/PickTo); Tarot target sub-steps keep full entropy.
                mv_sub = is_move_substep(obs)
                legal = ent_mask.clone()
                if mv_sub.any():
                    ent_mask[mv_sub] = False
                if self.joker_moves and "move_refs" in obs:
                    mr_kind = obs["move_refs"][:, :, 0]
                    has_mv = mr_kind > 0.5
                    if has_mv.any():
                        bm_e, rm_e = has_mv.nonzero(as_tuple=True)
                        am_e = obs["move_refs"][bm_e, rm_e, 1].round().long()
                        ent_mask[bm_e, am_e] = False
                if getattr(self, "hand_moves", False) and "hmove_refs" in obs:
                    hmr_kind = obs["hmove_refs"][:, :, 0]
                    has_hmv = hmr_kind > 0.5
                    if has_hmv.any():
                        bhm_e, rhm_e = has_hmv.nonzero(as_tuple=True)
                        ahm_e = obs["hmove_refs"][bhm_e, rhm_e, 1].round().long()
                        ent_mask[bhm_e, ahm_e] = False
                if any_move:
                    scale = float(getattr(self, "_jm_ent_move_scale", 1.0))
                    entropy = (
                        _jm_effective_entropy(raw_logits, legal, ent_mask)
                        if scale == 1.0
                        else _jm_effective_entropy(raw_logits, legal, ent_mask, move_tax_scale=scale)
                    )
                    prior_coef = float(getattr(self, "_move_prior_coef", 0.0))
                    if prior_coef > 0.0:
                        self._last_move_prior_kl = _move_prior_kl(
                            raw_logits, obs, legal, ent_mask,
                            float(getattr(self, "_jm_prior", 0.0)),
                            float(getattr(self, "_hm_prior", 0.0)),
                            mode=str(getattr(self, "_move_prior_mode", "two_sided")),
                        )
                if sell_prior_coef > 0.0:
                    self._last_sell_prior_kl, self._last_sell_prior_active = _sell_prior_kl(
                        raw_logits, obs, ent_mask,
                        float(getattr(self, "_sell_prior", 0.0)),
                        shop_rows_tuple=self._cached_shop_rows,
                        return_active=True,
                    )
            return values, log_prob, entropy
        finally:
            self._cache_shop_rows = False
            self._cached_shop_rows = None
            self._capture_raw_logits = False
            self._last_raw_logits = None
            self._cur_action_masks = None
            self.vf_features_extractor._precomputed_rows = None

    def _shop_row_shape(self) -> tuple[int, int]:
        return row_shape(self.observation_space)

    def _build_mlp_extractor(self) -> None:
        # runs inside ActorCriticPolicy._build, before action_net, value_net, the ortho init and the optimizer
        self.vf_features_extractor = V3CriticExtractor(
            self.observation_space, vf_row=self._init_head_width,
            pos_joker_emb=bool(getattr(self, "compact_actor", False)),
        )
        self.mlp_extractor = V3Trunk(self.features_dim, self.vf_features_extractor.features_dim, self.net_arch,
                                     self.activation_fn)

    def extract_features(self, obs, features_extractor=None) -> tuple[th.Tensor, th.Tensor]:
        # sb3-contrib's version preprocesses the observation once per extractor; one pass feeds both
        pre = preprocess_obs(obs, self.observation_space, normalize_images=self.normalize_images)
        if self._cache_shop_rows and self.reference:
            rows = shop_rows(pre)
            self._cached_shop_rows = rows
            self.vf_features_extractor._precomputed_rows = rows
        return self.pi_features_extractor(pre), self.vf_features_extractor(pre)

    def extract_latent(self, obs) -> th.Tensor:
        # SlotHeadPolicy's version asks the maskable policy for one extractor, which returns both when not shared
        return self.mlp_extractor.forward_actor(BaseModel.extract_features(self, obs, self.pi_features_extractor))

    def _logits_from_latent(self, latent_pi: th.Tensor) -> th.Tensor:
        if not self.reference:
            return super()._logits_from_latent(latent_pi)
        obs = self._shop_obs
        self._shop_obs = None
        cached_rows = self._cached_shop_rows
        self._cached_shop_rows = None
        logits = SlotHeadPolicy._logits_from_latent(self, latent_pi)
        if obs is None:
            return logits
        if getattr(self, "tarot_steps", False):
            replace = shop_replace_phase(obs)
            b, a, rows = shop_rows(obs) if cached_rows is None else cached_rows
            if replace.any():
                logits = th.where(replace.unsqueeze(1), NEG, logits)
            if len(b) > 0:
                ctx = self.shop_context(obs, latent_pi)[b]
                if self.copier_facts:
                    ctx = ctx + self.copy_shop(v3_copier.inputs(v3_copier.shop_facts(obs, b, rows, self.n_keys), self.key_emb))
                logits = logits.index_put((b, a), self.score_rows(rows, ctx))
            if self.joker_moves or getattr(self, "hand_moves", False):
                mv_sub = is_move_substep(obs)
                if mv_sub.any():
                    logits = th.where(mv_sub.unsqueeze(1), NEG, logits)
                if self.joker_moves:
                    bm, am, base67, fk, tk = move_rows(obs, self.n_keys)
                    if len(bm) > 0:
                        xm = th.cat([base67, self.key_emb(fk), self.key_emb(tk)], dim=1)
                        ctx = self.move_ctx(latent_pi)[bm]
                        if self.copier_facts:
                            ctx = ctx + self.copy_move(v3_copier.inputs(v3_copier.move_facts(obs, self.n_keys), self.key_emb))
                        hm = th.tanh(self.move_row(xm) + ctx)
                        zm = self.move_out(th.tanh(self.move_mid(hm))).squeeze(-1)
                        zm = self._add_move_phase_bias(zm, obs, bm, base67[:, 0] > 0.5, is_hand=False)
                        logits = logits.index_put((bm, am), zm)
                if getattr(self, "hand_moves", False):
                    bhm, ahm, xhm = hmove_rows(obs)
                    if len(bhm) > 0:
                        hhm = th.tanh(self.hmove_row(xhm) + self.hmove_ctx(latent_pi)[bhm])
                        zhm = self.hmove_out(th.tanh(self.hmove_mid(hhm))).squeeze(-1)
                        zhm = self._add_move_phase_bias(zhm, obs, bhm, xhm[:, 0] > 0.5, is_hand=True)
                        logits = logits.index_put((bhm, ahm), zhm)
        elif getattr(self, "hand_moves", False):
            shop = shop_phase(obs)
            if shop.any():
                b, a, rows = shop_rows(obs) if cached_rows is None else cached_rows
                z = self.score_rows(rows, self.shop_context(obs, latent_pi)[b])
                logits = th.where(shop.unsqueeze(1), NEG, logits).index_put((b, a), z)
            mv_sub = is_move_substep(obs)
            if mv_sub.any():
                logits = th.where(mv_sub.unsqueeze(1), NEG, logits)
            if self.joker_moves:
                bm, am, base67, fk, tk = move_rows(obs, self.n_keys)
                if len(bm) > 0:
                    xm = th.cat([base67, self.key_emb(fk), self.key_emb(tk)], dim=1)
                    hm = th.tanh(self.move_row(xm) + self.move_ctx(latent_pi)[bm])
                    zm = self.move_out(th.tanh(self.move_mid(hm))).squeeze(-1)
                    zm = self._add_move_phase_bias(zm, obs, bm, base67[:, 0] > 0.5, is_hand=False)
                    logits = logits.index_put((bm, am), zm)
            bhm, ahm, xhm = hmove_rows(obs)
            if len(bhm) > 0:
                hhm = th.tanh(self.hmove_row(xhm) + self.hmove_ctx(latent_pi)[bhm])
                zhm = self.hmove_out(th.tanh(self.hmove_mid(hhm))).squeeze(-1)
                zhm = self._add_move_phase_bias(zhm, obs, bhm, xhm[:, 0] > 0.5, is_hand=True)
                logits = logits.index_put((bhm, ahm), zhm)
        else:
            shop = shop_phase(obs)
            if shop.any():
                b, a, rows = shop_rows(obs) if cached_rows is None else cached_rows
                z = self.score_rows(rows, self.shop_context(obs, latent_pi)[b])
                logits = th.where(shop.unsqueeze(1), NEG, logits).index_put((b, a), z)
            if self.joker_moves:
                substep = obs["pending"][:, 0] <= 0.5
                if substep.any():
                    logits = th.where(substep.unsqueeze(1), NEG, logits)
                bm, am, base67, fk, tk = move_rows(obs, self.n_keys)
                if len(bm) > 0:
                    xm = th.cat([base67, self.key_emb(fk), self.key_emb(tk)], dim=1)
                    hm = th.tanh(self.move_row(xm) + self.move_ctx(latent_pi)[bm])
                    zm = self.move_out(th.tanh(self.move_mid(hm))).squeeze(-1)
                    zm = self._add_move_phase_bias(zm, obs, bm, base67[:, 0] > 0.5, is_hand=False)
                    logits = logits.index_put((bm, am), zm)
        jm_anc = bool(getattr(self, "jmove_anchor", False) and self.joker_moves)
        hm_anc = bool(getattr(self, "hmove_anchor", False) and getattr(self, "hand_moves", False))
        if jm_anc or hm_anc:
            logits = _apply_move_anchors(
                logits, obs, getattr(self, "_cur_action_masks", None),
                jmove_anchor=jm_anc, hmove_anchor=hm_anc,
            )
        if self._capture_raw_logits:
            self._last_raw_logits = logits
        return logits

    def _add_move_phase_bias(
        self,
        z: th.Tensor,
        obs: dict,
        b_idx: th.Tensor,
        is_entry: th.Tensor,
        *,
        is_hand: bool,
    ) -> th.Tensor:
        pb = getattr(self, "hmove_phase_bias" if is_hand else "move_phase_bias", None)
        if pb is None:
            return z
        ph = _move_phase_idx(obs)[b_idx]
        top = (~is_move_substep(obs)) & (~is_tarot_substep(obs))
        sel = is_entry & top[b_idx] & (ph >= 0)
        if not sel.any():
            return z
        out = z.clone()
        out[sel] = out[sel] + pb[ph[sel]]
        return out


def _apply_move_anchors(
    logits: th.Tensor,
    obs: dict,
    action_masks: Any,
    *,
    jmove_anchor: bool = False,
    hmove_anchor: bool = False,
) -> th.Tensor:
    """Anchor top-level `MoveJoker` and/or `MoveCard` entry (`kind == 1`) logits to `lse_real` across
    legal non-move actions (with exact gradient flowing through `lse_real` to preserve shift invariance in `z_R`).

    Makes `p(Move) / p(real_actions) = exp(z_raw)` invariant to state-dependent additive offsets in
    `slot_head(SiLU)` (`+30..+350` in `SelectingHand`) vs `shop_head(Tanh)` (`-25..+25` in `Shop`/`PackOpening`)
    vs `action_net` (`+20` in `BlindSelect`). Sub-steps (`PickFrom`/`PickTo`/Tarot) are untouched.
    """
    if not jmove_anchor and not hmove_anchor:
        return logits
    top = (~is_move_substep(obs)) & (~is_tarot_substep(obs))
    if not top.any():
        return logits
    mr = obs.get("move_refs") if jmove_anchor else None
    hr = obs.get("hmove_refs") if hmove_anchor else None
    is_jm_entry = (th.round(mr[..., 0]).long() == 1) & top.unsqueeze(1) if mr is not None else None
    is_hm_entry = (th.round(hr[..., 0]).long() == 1) & top.unsqueeze(1) if hr is not None else None
    has_jm_e = bool(is_jm_entry is not None and is_jm_entry.any())
    has_hm_e = bool(is_hm_entry is not None and is_hm_entry.any())
    if not has_jm_e and not has_hm_e:
        return logits
    if action_masks is None:
        raise RuntimeError("jmove_anchor/hmove_anchor=True requires action_masks (cannot anchor over illegal actions)")
    legal = th.as_tensor(action_masks, device=logits.device, dtype=th.bool)
    if legal.ndim == 1:
        legal = legal.unsqueeze(0)
    real_mask = legal.clone()
    if "move_refs" in obs:
        mr_all = obs["move_refs"]
        has_mv = mr_all[..., 0] > 0.5
        if has_mv.any():
            bm, rm = has_mv.nonzero(as_tuple=True)
            am = th.round(mr_all[bm, rm, 1]).long()
            real_mask[bm, am] = False
    if "hmove_refs" in obs:
        hr_all = obs["hmove_refs"]
        has_hm = hr_all[..., 0] > 0.5
        if has_hm.any():
            bh, rh = has_hm.nonzero(as_tuple=True)
            ah = th.round(hr_all[bh, rh, 1]).long()
            real_mask[bh, ah] = False
    any_real = real_mask.any(dim=-1)
    # Keep gradient through lse_real so pi(real) = softmax_R(z_R) * s_r(z_mv) is exactly shift-invariant in z_R;
    # detaching lse_real creates a positive-feedback shift gradient (+ent_coef * s_r * p_m * H_real) into z_R.
    lse_real = _masked_lse(logits, real_mask)
    if has_jm_e:
        be, re = is_jm_entry.nonzero(as_tuple=True)
        ok = any_real[be]
        if ok.any():
            be_ok = be[ok]
            ae_ok = th.round(mr[be_ok, re[ok], 1]).long()
            logits = logits.index_put((be_ok, ae_ok), logits[be_ok, ae_ok] + lse_real[be_ok])
    if has_hm_e:
        be, re = is_hm_entry.nonzero(as_tuple=True)
        ok = any_real[be]
        if ok.any():
            be_ok = be[ok]
            ae_ok = th.round(hr[be_ok, re[ok], 1]).long()
            logits = logits.index_put((be_ok, ae_ok), logits[be_ok, ae_ok] + lse_real[be_ok])
    return logits


def _apply_hmove_anchor(logits: th.Tensor, obs: dict, action_masks: Any) -> th.Tensor:
    """Backward-compatible wrapper anchoring top-level `MoveCard` entry (`kind == 1`) logit to `lse_real`."""
    return _apply_move_anchors(logits, obs, action_masks, jmove_anchor=False, hmove_anchor=True)


HMOVE_NEW_PARAMS = frozenset({
    "hmove_row.weight",
    "hmove_row.bias",
    "hmove_ctx.weight",
    "hmove_mid.weight",
    "hmove_mid.bias",
    "hmove_out.weight",
    "hmove_out.bias",
})
_ACTOR_EXPAND_PARAMS = (
    "mlp_extractor.policy_net.0.weight",
    "mlp_extractor.policy_net.0.bias",
    "mlp_extractor.policy_net.1.weight",
)
_CRITIC_EXPAND_PARAMS = (
    "mlp_extractor.value_net.0.weight",
    "mlp_extractor.value_net.0.bias",
    "mlp_extractor.value_net.1.weight",
)


def _norm_net_arch(arch: Any) -> dict[str, list[int]]:
    if arch is None:
        return {"pi": list(NET_ARCH), "vf": list(NET_ARCH)}
    if isinstance(arch, dict):
        return {"pi": [int(x) for x in arch["pi"]], "vf": [int(x) for x in arch["vf"]]}
    return {"pi": [int(x) for x in arch], "vf": [int(x) for x in arch]}


def _expand_flat_key_slices(
    obs_space: gym.spaces.Dict,
    keys: tuple[str, ...] | list[str],
    inserted_key: str,
    tail_dim: int = 0,
) -> tuple[list[tuple[int, int, int, int]], tuple[int, int], int, int]:
    """Compute `(old_start, old_end, new_start, new_end)` copy slices and `(ins_start, ins_end)` for `inserted_key`."""
    slices: list[tuple[int, int, int, int]] = []
    ins_slice: tuple[int, int] | None = None
    old_off = 0
    new_off = 0
    for k in keys:
        dim = int(th.tensor(obs_space.spaces[k].shape).prod().item())
        if k == inserted_key:
            if ins_slice is not None:
                raise ValueError(f"Duplicate key {inserted_key!r} in extractor keys")
            ins_slice = (new_off, new_off + dim)
            new_off += dim
        else:
            slices.append((old_off, old_off + dim, new_off, new_off + dim))
            old_off += dim
            new_off += dim
    if ins_slice is None:
        raise ValueError(f"Inserted key {inserted_key!r} not found in extractor keys {list(keys)}")
    if tail_dim > 0:
        slices.append((old_off, old_off + tail_dim, new_off, new_off + tail_dim))
        old_off += tail_dim
        new_off += tail_dim
    return slices, ins_slice, old_off, new_off


def _expand_ln_and_linear(
    parent_sd: dict[str, th.Tensor],
    child_sd: dict[str, th.Tensor],
    ln_w_key: str,
    ln_b_key: str,
    lin_w_key: str,
    slices: list[tuple[int, int, int, int]],
    old_dim: int,
    new_dim: int,
) -> dict[str, th.Tensor]:
    """Map parent LayerNorm(old_dim) + Linear1(old_dim -> W) into LayerNorm(new_dim) + Linear1(new_dim -> W).

    Inserted columns get LayerNorm weight=1.0, bias=0.0 and Linear1 column=0.0 so the inserted feature contributes
    zero to the first hidden pre-activation at step 0 while keeping non-zero LayerNorm output for gradient flow.
    """
    pw_ln = parent_sd[ln_w_key]
    pb_ln = parent_sd[ln_b_key]
    pw_lin = parent_sd[lin_w_key]
    cw_ln = child_sd[ln_w_key]
    cb_ln = child_sd[ln_b_key]
    cw_lin = child_sd[lin_w_key]
    if pw_ln.shape != (old_dim,) or pb_ln.shape != (old_dim,):
        raise ValueError(f"Parent {ln_w_key}/{ln_b_key} shape {tuple(pw_ln.shape)}/{tuple(pb_ln.shape)} != ({old_dim},)")
    if cw_ln.shape != (new_dim,) or cb_ln.shape != (new_dim,):
        raise ValueError(f"Child {ln_w_key}/{ln_b_key} shape {tuple(cw_ln.shape)}/{tuple(cb_ln.shape)} != ({new_dim},)")
    if pw_lin.ndim != 2 or cw_lin.ndim != 2 or pw_lin.shape != (cw_lin.shape[0], old_dim) or cw_lin.shape[1] != new_dim:
        raise ValueError(f"Incompatible Linear1 shapes for {lin_w_key}: parent {tuple(pw_lin.shape)} vs child {tuple(cw_lin.shape)} (expected (*, {old_dim}) -> (*, {new_dim}))")
    out_ln_w = th.ones_like(cw_ln)
    out_ln_b = th.zeros_like(cb_ln)
    out_lin_w = th.zeros_like(cw_lin)
    for os_, oe, ns, ne in slices:
        out_ln_w[ns:ne] = pw_ln[os_:oe].to(device=cw_ln.device, dtype=cw_ln.dtype)
        out_ln_b[ns:ne] = pb_ln[os_:oe].to(device=cb_ln.device, dtype=cb_ln.dtype)
        out_lin_w[:, ns:ne] = pw_lin[:, os_:oe].to(device=cw_lin.device, dtype=cw_lin.dtype)
    return {ln_w_key: out_ln_w, ln_b_key: out_ln_b, lin_w_key: out_lin_w}


def expand_v3_policy_for_hand_moves(
    parent_obs_space: gym.spaces.Dict,
    parent_action_space: gym.Space,
    parent_policy_class: type,
    parent_policy_kwargs: dict[str, Any] | None,
    parent_state_dict: dict[str, th.Tensor],
    child_policy: V3Policy,
) -> dict[str, Any]:
    """Surgically transfer a no-`hand_moves` V3Policy checkpoint into a `hand_moves=True` V3Policy.

    Strictly validates that:
    - parent and child are both `V3Policy` with identical architecture (`net_arch`, `slot_act`, `head_width`,
      `activation_fn`, `offers`, `sell_rule=None`) and identical `action_space`;
    - the ONLY observation-space change is adding `hand_pending (16,)` and `hmove_refs (32, 5)`;
    - every shared parameter copies 1:1 except actor/critic trunk LayerNorm + Linear1, which map existing feature
      indices around the 16 inserted `hand_pending` slots (LayerNorm weight=1, bias=0; Linear1 columns=0);
    - the 7 `hmove_*` parameters stay freshly initialized with `hmove_out` strictly zero-initialized.
    """
    import slot_head

    if type(child_policy) is not V3Policy or not getattr(child_policy, "hand_moves", False):
        raise ValueError("Target policy must be a V3Policy with hand_moves=True")
    if parent_policy_class is not V3Policy:
        raise ValueError(f"Parent checkpoint policy_class must be V3Policy, got {parent_policy_class!r}")
    if parent_action_space != child_policy.action_space:
        raise ValueError(f"Action space mismatch: parent {parent_action_space!r} != child {child_policy.action_space!r}")
    if not isinstance(parent_obs_space, gym.spaces.Dict) or not isinstance(child_policy.observation_space, gym.spaces.Dict):
        raise ValueError("Both parent and child observation spaces must be gym.spaces.Dict")

    p_spaces = parent_obs_space.spaces
    c_spaces = child_policy.observation_space.spaces
    added = set(c_spaces) - set(p_spaces)
    removed = set(p_spaces) - set(c_spaces)
    if added != {"hand_pending", "hmove_refs"} or removed:
        raise ValueError(
            f"Unsupported observation-space diff for hand_moves expansion: added={sorted(added)}, removed={sorted(removed)}"
        )
    for k in sorted(p_spaces):
        ps, cs = p_spaces[k], c_spaces[k]
        if ps.shape != cs.shape or ps.dtype != cs.dtype:
            raise ValueError(f"Observation key {k!r} changed: parent {(ps.shape, ps.dtype)} != child {(cs.shape, cs.dtype)}")
    if c_spaces["hand_pending"].shape != (HAND_PENDING_DIM,):
        raise ValueError(f"Unexpected hand_pending shape {c_spaces['hand_pending'].shape}")
    if c_spaces["hmove_refs"].shape != HMOVE_REFS_V3:
        raise ValueError(f"Unexpected hmove_refs shape {c_spaces['hmove_refs'].shape}")

    pkw = dict(parent_policy_kwargs or {})
    if pkw.get("sell_rule") is not None or child_policy.sell_rule is not None:
        raise ValueError("Refusing warm-start involving a sell_rule policy")
    if _norm_net_arch(pkw.get("net_arch")) != _norm_net_arch(child_policy.net_arch):
        raise ValueError(f"net_arch mismatch: parent {pkw.get('net_arch')!r} != child {child_policy.net_arch!r}")
    p_slot_act = pkw.get("slot_act", "tanh")
    c_slot_act = slot_head.slot_act_name(child_policy)
    if p_slot_act != c_slot_act:
        raise ValueError(f"slot_act mismatch: parent {p_slot_act!r} != child {c_slot_act!r}")
    p_hw = int(pkw.get("head_width", HIDDEN))
    if p_hw != int(child_policy.head_width):
        raise ValueError(f"head_width mismatch: parent {p_hw} != child {child_policy.head_width}")
    p_act = pkw.get("activation_fn", th.nn.SiLU)
    if p_act is not child_policy.activation_fn:
        raise ValueError(f"activation_fn mismatch: parent {p_act!r} != child {child_policy.activation_fn!r}")
    if bool(pkw.get("offers", True)) != bool(child_policy.offers):
        raise ValueError(f"offers mismatch: parent {pkw.get('offers', True)!r} != child {child_policy.offers!r}")

    child_sd = child_policy.state_dict()
    p_keys = set(parent_state_dict.keys())
    c_keys = set(child_sd.keys())
    unexpected = sorted(p_keys - c_keys)
    missing = sorted(c_keys - p_keys)
    if unexpected:
        raise ValueError(f"Parent checkpoint has unexpected parameters not in child: {unexpected}")
    if set(missing) != HMOVE_NEW_PARAMS:
        raise ValueError(f"Expected only {sorted(HMOVE_NEW_PARAMS)} new parameters, got {missing}")

    actor_slices, actor_hp_slice, actor_old_d, actor_new_d = _expand_flat_key_slices(
        child_policy.observation_space, child_policy.pi_features_extractor._keys, "hand_pending", tail_dim=0,
    )
    critic_tail = 2 * int(child_policy.vf_features_extractor.vf_row) + EMB
    critic_slices, critic_hp_slice, critic_old_d, critic_new_d = _expand_flat_key_slices(
        child_policy.observation_space, child_policy.vf_features_extractor.flat_keys, "hand_pending", tail_dim=critic_tail,
    )

    new_sd: dict[str, th.Tensor] = {}
    expanded_keys = set(_ACTOR_EXPAND_PARAMS) | set(_CRITIC_EXPAND_PARAMS)
    new_sd.update(_expand_ln_and_linear(
        parent_state_dict, child_sd, *_ACTOR_EXPAND_PARAMS, actor_slices, actor_old_d, actor_new_d,
    ))
    new_sd.update(_expand_ln_and_linear(
        parent_state_dict, child_sd, *_CRITIC_EXPAND_PARAMS, critic_slices, critic_old_d, critic_new_d,
    ))
    for k in sorted(HMOVE_NEW_PARAMS):
        new_sd[k] = child_sd[k].clone()
    want_bias = float(getattr(child_policy, "hmove_init_bias", 0.0))
    if float(new_sd["hmove_out.weight"].abs().max().item()) != 0.0 or abs(float(new_sd["hmove_out.bias"].item()) - want_bias) > 1e-7:
        raise ValueError(f"hmove_out must have zero weight and bias={want_bias} on hand_moves warm-start")

    copied_keys: list[str] = []
    for k in sorted(p_keys - expanded_keys):
        pt, ct = parent_state_dict[k], child_sd[k]
        if pt.shape != ct.shape or pt.dtype != ct.dtype:
            raise ValueError(f"Parameter {k!r} shape/dtype mismatch: parent {(tuple(pt.shape), pt.dtype)} != child {(tuple(ct.shape), ct.dtype)}")
        new_sd[k] = pt.to(device=ct.device, dtype=ct.dtype)
        copied_keys.append(k)

    child_policy.load_state_dict(new_sd, strict=True)
    return {
        "actor_dim": [actor_old_d, actor_new_d],
        "actor_hand_pending_slice": list(actor_hp_slice),
        "critic_dim": [critic_old_d, critic_new_d],
        "critic_hand_pending_slice": list(critic_hp_slice),
        "copied_params": len(copied_keys),
        "expanded_params": sorted(expanded_keys),
        "fresh_params": sorted(HMOVE_NEW_PARAMS),
    }
