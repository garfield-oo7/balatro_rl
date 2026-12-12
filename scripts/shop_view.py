"""The shop as a list of actions (shop01 P1, notes/decisions/advisor/shop01_plan.md section B).

In the shop phases jackdaw's action index has no fixed meaning: index 0 is Reroll in one table and NextRound in the
next, and the network sees only the result of masking. Jokers inside a Buffoon pack reach the network as face-down
playing cards (jackdaw encodes every pack card with encode_playing_card, and a Joker has no rank or suit), and a joker's
identity is one float. `ShopActionsWrapper` adds one observation key that describes each action index instead:

    obs["shop_actions"]  (N_ROWS, N_FEATURES) float32, zero outside the shop phases

Row i describes action index i of the live table when it is one of the ten shop types (Reroll .. PickPackCard):

    TYPE    one-hot over SHOP_TYPES (10)
    COST    log(1 + dollars spent): BuyCard / RedeemVoucher / OpenBooster from the item, Reroll from the live reroll
            cost (0 while a free reroll is left); 0 for every other type
    AFFORD  1 when that cost can be paid (jackdaw's can_afford, debt and Credit Card included)
    SHOP    the target's encode_shop_item row (9) for BuyCard / RedeemVoucher / OpenBooster
    JOKER   encode_joker (15) when the target is a Joker: a shop joker, a held joker (SellJoker) or a pack joker
    CONS    encode_consumable (7) when the target is a Tarot, Planet or Spectral card
    CARD    encode_playing_card (15) when the target is a playing card (Standard packs)
    KEY     the target's center_key_id as an integer (0: no target), for a learned embedding
    ENTITY  (entity index + 1) / 10 (0: no target)
    NCARDS  number of card targets / 5 (a targeting Tarot or Spectral used or picked)
    VALID   1

Other action types (the masked swaps) and indices past the table get an all-zero row. Tables longer than the cap are
counted per phase (`shop/table_over_cap/<phase>` in info at episode end); their rows past the cap are not described,
and a policy reading this key gives those indices a large negative logit (shop_head.py). Every other observation key
is passed through untouched, so a model trained without this key sees bit-identical observations
(tests/test_shop_view.py). The pack-joker fix is local to this wrapper; jackdaw is unchanged (owner, 1 Nov).
"""
from __future__ import annotations

from collections import Counter
from typing import Any

import gymnasium as gym
import numpy as np

N_ROWS = 32
SHOP_PHASES = ("shop", "pack_opening")
REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_JOKER, SELL_CONS, USE, REDEEM, OPEN, PICK = range(5, 15)
SHOP_TYPES = (REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_JOKER, SELL_CONS, USE, REDEEM, OPEN, PICK)
TARGET_LISTS = {BUY: "shop_cards", SELL_JOKER: "jokers", SELL_CONS: "consumables", USE: "consumables",
                REDEEM: "shop_vouchers", OPEN: "shop_boosters", PICK: "pack_cards"}
CONSUMABLE_SETS = ("Tarot", "Planet", "Spectral")
PLAYING_SETS = ("Default", "Enhanced")

TYPE = slice(0, 10)
COST, AFFORD = 10, 11
SHOP = slice(12, 21)
JOKER = slice(21, 36)
CONS = slice(36, 43)
CARD = slice(43, 58)
KEY, ENTITY, NCARDS, VALID = 58, 59, 60, 61
N_FEATURES = 62
# shop08 (`shop_swaps=True`, scripts/shop_swap_rule.py): one more column marking a SwapJokersLeft row; the width is 63
# only under the flag (rust_shop_view.describe, native shop.rs `n_features`).
SWAP = 62
N_FEATURES_SWAPS = 63
# obs v3 (notes/decisions/v3/build_plan.md 2.2; rust_shop_view.describe(..., v3=True), native shop.rs `describe_rows`):
# 108 columns (v3_shapes.SHOP_FEATURES_V3). A BuyAndUse row (type 22) is a BuyCard row of the item it buys with BUYUSE
# set instead of a TYPE column; a targeting UseConsumable / PickPackCard row carries its target cards' public hand-card
# rows (hand order; no consumable takes more than 3) in TGT0, TGT1 and TGT2.
BUY_USE = 22
BUYUSE = 62
TGT0 = slice(63, 78)
TGT1 = slice(78, 93)
TGT2 = slice(93, 108)


def n_features(swaps: bool = False) -> int:
    return N_FEATURES_SWAPS if swaps else N_FEATURES


def cost_feature(dollars: float) -> np.float32:
    return np.float32(np.log1p(max(float(dollars), 0.0)))


def _set(card) -> str:
    return str(card.ability.get("set", "")) if isinstance(getattr(card, "ability", None), dict) else ""


def _cost(raw: dict[str, Any], t: int, card) -> int:
    if t in (BUY, REDEEM, OPEN) and card is not None:
        return int(getattr(card, "cost", 0) or 0)
    if t == REROLL:
        cr = raw.get("current_round") or {}
        return 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
    return 0


def describe(raw: dict[str, Any], phase: str, table: list, cap: int = N_ROWS) -> np.ndarray:
    """The (cap, N_FEATURES) array for this state and action table."""
    from jackdaw.engine.economy import can_afford
    from jackdaw.env.observation import center_key_id, encode_consumable, encode_joker, encode_playing_card, encode_shop_item
    out = np.zeros((cap, N_FEATURES), dtype=np.float32)
    if phase not in SHOP_PHASES:
        return out
    for i, fa in enumerate(table[:cap]):
        t = int(fa.action_type)
        if t not in SHOP_TYPES:
            continue
        row = out[i]
        row[TYPE.start + SHOP_TYPES.index(t)] = 1.0
        lst, e = TARGET_LISTS.get(t), fa.entity_target
        pool = (raw.get(lst) or []) if lst else []
        card = pool[e] if e is not None and e < len(pool) else None
        cost = _cost(raw, t, card)
        row[COST] = cost_feature(cost)
        row[AFFORD] = float(can_afford(raw, cost)) if cost > 0 else 1.0
        if card is not None:
            s = _set(card)
            if t in (BUY, REDEEM, OPEN):
                row[SHOP] = encode_shop_item(card, raw)
            if s == "Joker":
                row[JOKER] = encode_joker(card, e, raw)
            elif s in CONSUMABLE_SETS:
                row[CONS] = encode_consumable(card, raw)
            elif s in PLAYING_SETS:
                row[CARD] = encode_playing_card(card, e, raw)
            row[KEY] = float(center_key_id(card.center_key))
        row[ENTITY] = 0.0 if e is None else (e + 1) / 10
        row[NCARDS] = len(fa.card_target or ()) / 5
        row[VALID] = 1.0
    return out


class ShopActionsWrapper(gym.Wrapper):
    """Adds obs["shop_actions"] to a RunWrapper (or HandSummaryWrapper) env; see the module docstring."""

    def __init__(self, env: gym.Env, cap: int = N_ROWS) -> None:
        super().__init__(env)
        self.cap = cap
        self.over_cap: Counter[str] = Counter()
        spaces = dict(env.observation_space.spaces)
        spaces["shop_actions"] = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(cap, N_FEATURES), dtype=np.float32)
        self.observation_space = gym.spaces.Dict(spaces)

    # pass-throughs the scripts rely on (gymnasium 1.x wrappers do not forward attributes)
    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def raw_state(self) -> dict[str, Any]:
        return self.env.raw_state

    @property
    def action_table(self) -> list:
        return self.env.action_table

    def _ante(self) -> int:
        return self.env._ante()  # noqa: SLF001

    def _phase(self) -> str:
        return self.env._phase()  # noqa: SLF001

    def forced_card_index(self):
        return self.env.forced_card_index()

    def _augment(self, obs: dict) -> dict:
        obs = dict(obs)
        phase, table = self.env._phase(), self.env.action_table  # noqa: SLF001
        if phase in SHOP_PHASES and len(table) > self.cap:
            self.over_cap[phase] += 1
        obs["shop_actions"] = describe(self.env.raw_state, phase, table, self.cap)
        return obs

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.over_cap = Counter()
        return self._augment(obs), info

    def step(self, action: int):
        obs, reward, term, trunc, info = self.env.step(action)
        obs = self._augment(obs)
        if term or trunc:
            for ph in SHOP_PHASES:
                info[f"shop/table_over_cap/{ph}"] = int(self.over_cap[ph])
        return obs, reward, term, trunc, info
