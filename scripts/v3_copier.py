"""What Blueprint and Brainstorm would copy: facts for the network's shop and move rows (`--copier-facts`).

Design: notes/decisions/v3/copier_facts/design.md. Facts only: no score, no ranking, no mask, no reward.

Each row names a set of held jokers:
    buy or pick a copier      every held joker that can be copied; a held copier stands for the joker it copies
    sell a held copier        the joker it copies now
    move row, kind 1 and 2    what each held copier copies now
    move row, kind 3          what each held copier would copy after that move
    any other row             none
and gets `IN` = 25 numbers: members / 8, how many copy nothing (or cannot be copied) / 8, the sum of the members' 15-wide
joker rows, and the sum of their key embeddings. The embeddings are read, not trained, through this path.

Everything comes from the observation: `move_jokers` (identity, debuff, order) and the game's own `blueprint_compat` label.
The copy rule is the engine's `resolve_copy_target` (native fast_scorer.rs): Blueprint copies its right neighbour, Brainstorm
the first joker, through chains; a debuffed joker, a loop or an empty neighbour means nothing. A joker that is face down in
the observation is unknown and is counted nowhere. The C++ twin is scripts/v3_copier.h.
"""
from __future__ import annotations

import functools
import hashlib
import json
from pathlib import Path

import numpy as np
import torch as th

from v3_shapes import MOVE_JOKERS_V3

JOKERS, JW = MOVE_JOKERS_V3
FEAT, EMB = 2 + JW, 8
IN = FEAT + EMB
NOTHING, UNKNOWN = -1, -2
BUY, SELL, PICK, KEY, ENTITY = 3, 4, 9, 58, 59          # shop_base columns (shop_view.py)
PARAMS = ("vf_features_extractor.vf_copy.weight", "copy_shop.weight", "copy_move.weight")
HEADER = Path(__file__).with_name("v3_copier.h")


@functools.lru_cache(maxsize=1)
def table() -> tuple[np.ndarray, int, int]:
    """(compat (n_keys + 1,) uint8, Blueprint's key id, Brainstorm's), from jackdaw's centers.json."""
    import jackdaw
    from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id
    centers = json.loads((Path(jackdaw.__file__).parent / "engine/data/centers.json").read_text())
    compat = np.zeros(NUM_CENTER_KEYS + 1, dtype=np.uint8)
    for k, c in centers.items():
        if k.startswith("j_"):
            compat[center_key_id(k)] = c["blueprint_compat"]
    return compat, center_key_id("j_blueprint"), center_key_id("j_brainstorm")


def table_sha256() -> str:
    compat, bp, bs = table()
    return hashlib.sha256(compat.tobytes() + bytes(f"{bp},{bs}", "ascii")).hexdigest()


class Board:
    """The held jokers of a batch of decisions: ids, debuffs (B, 16), count (B,), rows (B, 16, 15)."""

    def __init__(self, obs: dict, n_keys: int) -> None:
        self.rows = obs["move_jokers"].float()
        self.id = th.round(self.rows[..., 0] * n_keys).long().clamp(0, n_keys)
        self.debuff = self.rows[..., 8] > 0.5
        filled = (self.rows != 0).any(-1)
        last = (filled * th.arange(1, JOKERS + 1, device=filled.device)).amax(1)
        self.n = th.maximum(th.round(obs["entity_counts"][:, 1]).long(), last).clamp(max=JOKERS)


def resolve(ids: th.Tensor, debuff: th.Tensor, n: th.Tensor) -> th.Tensor:
    """(R, 16): for every slot the slot it ends up copying (itself when it is no copier), NOTHING or UNKNOWN."""
    compat, bp, bs = table()
    ok = th.from_numpy(compat).bool()
    cur = th.arange(JOKERS).expand_as(ids).clone()
    out = th.full_like(ids, NOTHING)
    live = cur < n[:, None]
    for _ in range(JOKERS + 2):
        k = ids.gather(1, cur)
        live = live & ~debuff.gather(1, cur)
        out = th.where(live & (k == 0), UNKNOWN, out)
        end = live & (k != 0) & (k != bp) & (k != bs)
        out = th.where(end & ok[k], cur, out)
        right, first = live & (k == bp) & (cur + 1 < n[:, None]), live & (k == bs) & (cur > 0)
        cur = th.where(right, cur + 1, th.where(first, 0, cur))
        live = right | first
        if not live.any():
            break
    return out


def _pool(rows: th.Tensor, ids: th.Tensor, targets: th.Tensor, used: th.Tensor) -> tuple[th.Tensor, th.Tensor]:
    """feat (R, 17) and member keys (R, 16; 0 = none) from target slots (R, 16) where `used`."""
    member = th.zeros(targets.shape[0], JOKERS + 1, dtype=th.bool)
    member.scatter_(1, th.where(used & (targets >= 0), targets, JOKERS), True)
    member = member[:, :JOKERS]
    nothing = (used & (targets == NOTHING)).sum(1, keepdim=True)
    feat = th.cat([member.sum(1, keepdim=True) / 8, nothing / 8, (rows * member[..., None]).sum(1)], 1)
    return feat, ids * member


def shop_facts(obs: dict, b: th.Tensor, rows: th.Tensor, n_keys: int) -> tuple[th.Tensor, th.Tensor]:
    """Facts of the packed shop rows (`v3_policy.shop_rows`): feat (P, 17), keys (P, 16)."""
    _, bp, bs = table()
    feat, keys = rows.new_zeros(len(b), FEAT), b.new_zeros(len(b), JOKERS)
    k = th.round(rows[:, KEY]).long()
    buy = (rows[:, BUY] > 0.5) | (rows[:, PICK] > 0.5)
    at = th.nonzero(((k == bp) | (k == bs)) & (buy | (rows[:, SELL] > 0.5))).squeeze(1)
    if len(at) == 0:
        return feat, keys
    bd = Board({x: obs[x][b[at]] for x in ("move_jokers", "entity_counts")}, n_keys)
    slots = th.arange(JOKERS)[None]
    held = slots < bd.n[:, None]
    sold = slots == (th.round(rows[at, ENTITY] * 10).long() - 1)[:, None]
    feat[at], keys[at] = _pool(bd.rows, bd.id, resolve(bd.id, bd.debuff, bd.n), held & (buy[at, None] | sold))
    return feat, keys


def move_facts(obs: dict, n_keys: int) -> tuple[th.Tensor, th.Tensor]:
    """Facts of the packed move rows, in `v3_policy.move_rows` order: feat (M, 17), keys (M, 16)."""
    _, bp, bs = table()
    b, r = th.nonzero(obs["move_refs"][..., 0] > 0.5, as_tuple=True)
    feat, keys = obs["move_jokers"].new_zeros(len(b), FEAT).float(), b.new_zeros(len(b), JOKERS)
    if len(b) == 0:
        return feat, keys
    all_ids = th.round(obs["move_jokers"][..., 0].float() * n_keys).long()
    at = th.nonzero(((all_ids == bp) | (all_ids == bs)).any(1)[b]).squeeze(1)
    if len(at) == 0:
        return feat, keys
    bd = Board({x: obs[x][b[at]] for x in ("move_jokers", "entity_counts")}, n_keys)
    ref = th.round(obs["move_refs"][b[at], r[at]]).long()
    kind, fr, to, n = ref[:, 0, None], ref[:, 2, None] - 1, ref[:, 3, None] - 1, bd.n[:, None]
    moving = kind == 3
    ok = ~moving | ((fr >= 0) & (fr < n) & (to >= 0) & (to < n))
    s = th.arange(JOKERS).expand(len(at), -1)
    # slot s after the move holds the joker that was at src[s]
    src = th.where((fr < to) & (s >= fr) & (s < to), s + 1, th.where((to < fr) & (s > to) & (s <= fr), s - 1, s))
    src = th.where(s == to, fr.expand_as(s), src)
    src = th.where(moving & ok, src, s)
    ids, debuff = bd.id.gather(1, src), bd.debuff.gather(1, src)
    t = resolve(ids, debuff, bd.n)
    t = th.where(t >= 0, src.gather(1, t.clamp(min=0)), t)
    used = ((ids == bp) | (ids == bs)) & (s < n) & ok
    feat[at], keys[at] = _pool(bd.rows, bd.id, t, used)
    return feat, keys


def inputs(facts: tuple[th.Tensor, th.Tensor], emb: th.nn.Embedding) -> th.Tensor:
    """(R, 25) the input of one copier table, from the actor's or the critic's key embedding."""
    feat, keys = facts
    return th.cat([feat, emb.weight.detach()[keys].sum(1)], 1)
