"""The shop as a list of actions (`shop_view.py`) on jackdaw 0.2.3 (Rust), with 42404f6's entity encoders rebuilt
(Stage 3 step 9; plan section 3 "compatibility encoder"; plan_draft step 9).

`shop_view.py` keeps the row layout (N_ROWS, N_FEATURES, the column slices, SHOP_TYPES, TARGET_LISTS) and stays the
42404f6 record; this module imports that layout, so the two cannot drift. 0.2.3 has no per-entity encoders
(`rs:env/observation.py` has only `encode_observation(game)`), so the four 42404f6 encoders `describe` calls are
rebuilt here field by field to 42404f6's values (`py:env/observation.py:364-580`), over the decision's snapshot view
(`rust_shop_state.ShopSnapshot.raw`, cards as `rust_shop_state.card` adaptations):

- `encode_playing_card` (15), `encode_joker` (15), `encode_consumable` (7), `encode_shop_item` (9): the same
  formulas and tables (copied below), computed in Python floats and stored into float32, as 42404f6 does.
- Joker `mult` / `x_mult` written per frame. 42404f6 never writes Swashbuckler's `mult`, Joker Stencil's `x_mult` or
  Throwback's `x_mult` (its handlers compute the value at scoring, py:engine/jokers.py:1110-1125, 1894-1900,
  1985-1997), so its encoder reads the value `Card.set_ability` gave them: the center's config `mult` (default 0)
  and `Xmult` (default 1). Rust's snapshot holds Lua's per-frame value (`Card:update`, card.lua:4176-4248; the
  converter writes the same, tests/parity/convert.py:178-190). `PER_FRAME_FIELDS` restores 42404f6's value for
  exactly those three keys and fields.
- `can_use` (consumable column 3) is 42404f6's `consumable_block_reason(card, raw) is None`
  (py:engine/consumables.py:232-285 with `default_use_targets`, `_selection_size`, `can_use_consumable`; the key sets
  are copied), ported over the snapshot view: the selection a bare use would be made with (the lowest indices, else
  the first legal combination), judged by 42404f6's predicate. Membership "card in consumables" is by sort_id.
  0.2.3's own gate (the action mask's UseConsumable / PickPackCard entities) is a different rule set; the port does
  not read it (tests/test_rs_shop_view.py compares the two and lists where they differ).
- `center_key_id` and `NUM_CENTER_KEYS` are 0.2.3's (`rs:env/observation.py:66-77`), measured equal to 42404f6's
  map (facts section 3).
- `can_afford` is `rust_shop_state.can_afford` (42404f6's economy.can_afford, tested in step 1).

`describe(raw, phase, table, cap)` is shop_view.describe with those encoders. The table is the CompatGymEnv table,
with the Aura expansion (allowed difference 2, owner; `compat_env` edit (c)): an untargeted Aura UseConsumable /
PickPackCard entry of 42404f6 is one targeted entry per editionless hand card here, so its row reads NCARDS = 1/5 and
the rows after it move down (and past the cap). That is the only row difference the table makes
(tests/test_rs_shop_view.py, with the expansion switched off as the control).

`ShopActionsWrapper` is shop_view's wrapper over the Rust stack: the state is read once per step through
`rust_shop_state.snapshot_of(cache)` (the RunWrapper's StateCache), not `raw_state`.
"""
from __future__ import annotations

import math
from collections import Counter
from functools import lru_cache
from itertools import combinations
from typing import Any

import gymnasium as gym
import numpy as np

from jackdaw.env.observation import NUM_CENTER_KEYS, center_key_id
from rust_shop_state import _centers, can_afford, snapshot_of
from v3_shapes import SHOP_BASE_V3, SHOP_CARDS_V3, SHOP_REF_WIDTH_V3, shop_spaces_v3  # obs v3 (build plan 2.2)

SWAP_LEFT = 15                       # SwapJokersLeft (shop08: described only with swaps=True)
from shop_view import (AFFORD, BUY, BUY_USE, BUYUSE, CARD, CONS, CONSUMABLE_SETS, COST, ENTITY, JOKER, KEY,  # noqa: F401
                       N_FEATURES, N_ROWS, NCARDS, OPEN, PICK, PLAYING_SETS, REDEEM, REROLL, SELL_CONS, SELL_JOKER, SHOP,
                       SHOP_PHASES, SHOP_TYPES, SWAP, TARGET_LISTS, TYPE, USE, VALID, cost_feature, n_features)

D_PLAYING_CARD, D_JOKER, D_CONSUMABLE, D_SHOP = 15, 15, 7, 9

# ---------------------------------------------------------------- 42404f6's tables (py:env/observation.py:66-170)
_SUIT_IDX = {"Hearts": 0, "Diamonds": 1, "Clubs": 2, "Spades": 3}
_RANK_CHIPS = {"2": 2, "3": 3, "4": 4, "5": 5, "6": 6, "7": 7, "8": 8, "9": 9, "10": 10, "Jack": 10, "Queen": 10,
               "King": 10, "Ace": 11}
_ENHANCEMENT_IDX = {"none": 0, "c_base": 0, "m_bonus": 1, "m_mult": 2, "m_wild": 3, "m_glass": 4, "m_steel": 5,
                    "m_stone": 6, "m_gold": 7, "m_lucky": 8}
_SEAL_IDX = {None: 0, "none": 0, "Gold": 1, "Red": 2, "Blue": 3, "Purple": 4}
_CARD_SET_IDX = {"": 0, "Default": 0, "Enhanced": 1, "Joker": 2, "Tarot": 3, "Planet": 4, "Spectral": 5,
                 "Voucher": 6, "Booster": 7, "Back": 8, "Edition": 9}


def _log_scale(x: float) -> float:
    if x >= 0:
        return math.log2(1.0 + x)
    return -math.log2(1.0 - x)


def _edition_idx(edition: dict[str, Any] | None) -> int:
    if not edition:
        return 0
    if edition.get("foil"):
        return 1
    if edition.get("holo"):
        return 2
    if edition.get("polychrome"):
        return 3
    if edition.get("negative"):
        return 4
    return 0


# ---------------------------------------------------------------- the per-frame joker fields
@lru_cache(maxsize=1)
def _per_frame_fields() -> dict[str, dict[str, Any]]:
    """{center: {ability field: the value Card.set_ability gives it}} for the three keys 42404f6 never updates."""
    out = {}
    for key, fields in (("j_swashbuckler", ("mult",)), ("j_stencil", ("x_mult",)), ("j_throwback", ("x_mult",))):
        cfg = _centers()[key].get("config")
        cfg = cfg if isinstance(cfg, dict) else {}
        init = {"mult": cfg.get("mult", 0), "x_mult": cfg.get("Xmult", 1)}
        out[key] = {f: init[f] for f in fields}
    return out


PER_FRAME_FIELDS = _per_frame_fields()


def _ability(card) -> dict[str, Any]:
    fix = PER_FRAME_FIELDS.get(card.center_key)
    return card.ability if fix is None else {**card.ability, **fix}


# ---------------------------------------------------------------- the encoders
def encode_playing_card(card, position: int, raw: dict[str, Any]) -> np.ndarray:
    v = np.zeros(D_PLAYING_CARD, dtype=np.float32)
    if card.facing == "back" or card.base is None:
        v[7] = 1.0
        v[12] = position / 20.0
        return v
    rank_str, suit_str = str(card.base.value), str(card.base.suit)
    times_played = card.source["base"].get("times_played", 0) if isinstance(card.source, dict) else 0
    v[0] = card.base.id / 14.0
    v[1] = _SUIT_IDX.get(suit_str, 0) / 3.0
    v[2] = _RANK_CHIPS.get(rank_str, 0) / 11.0
    v[3] = _ENHANCEMENT_IDX.get(card.center_key, 0) / 8.0
    v[4] = _edition_idx(card.edition) / 4.0
    v[5] = _SEAL_IDX.get(card.seal, 0) / 4.0
    v[6] = float(card.debuff)
    v[7] = 0.0
    v[8] = float(card.base.id in (11, 12, 13))
    v[9] = float(bool(raw.get("splash", 0)) or not card.debuff)
    v[10] = _log_scale(card.ability.get("bonus", 0) + card.ability.get("perma_bonus", 0))
    v[11] = _log_scale(times_played)
    v[12] = position / 20.0
    return v


def encode_joker(card, position: int, raw: dict[str, Any]) -> np.ndarray:
    v = np.zeros(D_JOKER, dtype=np.float32)
    if card.facing == "back":
        v[9] = position / 20.0
        return v
    ab = _ability(card)
    v[0] = center_key_id(card.center_key) / max(NUM_CENTER_KEYS, 1)
    v[1] = min(card.base_cost / 20.0, 1.0) if card.base_cost else 0.0
    v[2] = _edition_idx(card.edition) / 4.0
    v[3] = _log_scale(card.sell_cost)
    v[4] = float(card.eternal)
    v[5] = float(card.perishable)
    v[6] = card.perish_tally / 5.0 if card.perishable else 1.0
    v[7] = float(card.rental)
    v[8] = float(card.debuff)
    v[9] = position / 20.0
    v[10] = _log_scale(ab.get("mult", 0) + ab.get("t_mult", 0))
    v[11] = ab.get("x_mult", 1.0)
    v[12] = _log_scale(ab.get("t_chips", 0) + ab.get("bonus", 0))
    extra = ab.get("extra")
    if isinstance(extra, (int, float)):
        v[13] = _log_scale(extra)
    elif isinstance(extra, dict):
        total = 0.0
        for val in extra.values():
            if isinstance(val, (int, float)):
                total += val
        v[13] = _log_scale(total)
    v[14] = float(not card.debuff)
    return v


def encode_consumable(card, raw: dict[str, Any]) -> np.ndarray:
    v = np.zeros(D_CONSUMABLE, dtype=np.float32)
    v[0] = center_key_id(card.center_key) / max(NUM_CENTER_KEYS, 1)
    v[1] = _CARD_SET_IDX.get(card.ability.get("set", ""), 0) / 9.0
    v[2] = _log_scale(card.sell_cost)
    v[3] = float(consumable_block_reason(card, raw) is None)
    cfg = card.ability.get("consumeable", {})
    if not isinstance(cfg, dict):
        cfg = {}
    max_h, min_h = cfg.get("max_highlighted", 0), cfg.get("min_highlighted", 0)
    v[4] = float(max_h > 0)
    v[5] = min(max_h, 5) / 5.0
    v[6] = min(min_h, 5) / 5.0
    return v


def encode_shop_item(card, raw: dict[str, Any]) -> np.ndarray:
    v = np.zeros(D_SHOP, dtype=np.float32)
    v[0] = center_key_id(card.center_key) / max(NUM_CENTER_KEYS, 1)
    card_set = card.ability.get("set", "")
    v[1] = _CARD_SET_IDX.get(card_set, 0) / 9.0
    v[2] = _log_scale(card.cost)
    v[3] = float(can_afford(raw, card.cost))
    if card_set == "Joker":
        is_negative = isinstance(card.edition, dict) and bool(card.edition.get("negative"))
        v[4] = float(len(raw.get("jokers", [])) < raw.get("joker_slots", 5) or is_negative)
    elif card_set in ("Tarot", "Planet", "Spectral"):
        v[4] = float(len(raw.get("consumables", [])) < raw.get("consumable_slots", 2))
    else:
        v[4] = 1.0
    v[5] = _edition_idx(card.edition) / 4.0
    v[6] = float(card.eternal)
    v[7] = float(card.perishable)
    v[8] = float(card.rental)
    return v


# ---------------------------------------------------------------- 42404f6's consumable gate (consumables.py:150-477)
_ALWAYS_USABLE = frozenset({"c_hermit", "c_temperance", "c_black_hole"})
_NEED_CONSUMABLE_SLOT = frozenset({"c_fool", "c_emperor", "c_high_priestess"})
_NEED_JOKER_SLOT = frozenset({"c_judgement", "c_soul", "c_wraith"})
_NEED_ELIGIBLE_JOKER = frozenset({"c_wheel_of_fortune", "c_ectoplasm", "c_hex"})
_NEED_HAND_CARDS = frozenset({"c_familiar", "c_grim", "c_incantation", "c_immolate", "c_sigil", "c_ouija"})
_PLANET_KEYS = frozenset({"c_mercury", "c_venus", "c_earth", "c_mars", "c_jupiter", "c_saturn", "c_uranus",
                          "c_neptune", "c_pluto", "c_planet_x", "c_ceres", "c_eris"})
_SPECIAL_SELECTION_MIN = {"c_aura": 1}


def _config(card) -> dict[str, Any]:
    cfg = card.ability.get("consumeable", {})
    if isinstance(cfg, list) and len(cfg) == 0:
        return {}
    return cfg if isinstance(cfg, dict) else {}


def can_use_consumable(card, *, highlighted, hand_cards, jokers, consumables, consumable_limit, joker_limit,
                       raw) -> bool:
    key = card.center_key
    if key in _PLANET_KEYS or key in _ALWAYS_USABLE:
        return True
    cfg = _config(card)
    if cfg.get("hand_type"):
        return True
    if key in _NEED_CONSUMABLE_SLOT:
        effective = len(consumables) - (1 if any(c.sort_id == card.sort_id for c in consumables) else 0)
        if effective < consumable_limit:
            if key == "c_fool":
                ltp = raw.get("last_tarot_planet")
                return bool(ltp) and ltp != "c_fool"
            return True
        return False
    if key in _NEED_JOKER_SLOT:
        return len(jokers) < joker_limit
    if key in _NEED_ELIGIBLE_JOKER:
        return any(not j.edition and not j.debuff for j in jokers)
    if key == "c_ankh":
        return len(jokers) > 0 and joker_limit > 1
    if key == "c_aura":
        return len(highlighted) == 1 and not highlighted[0].edition
    if key in _NEED_HAND_CARDS:
        return len(hand_cards) > 1
    if cfg.get("max_highlighted"):
        max_h = cfg["max_highlighted"]
        min_h = cfg.get("min_highlighted", 1)
        mod_num = cfg.get("mod_num", max_h)
        return min_h <= len(highlighted) <= mod_num
    return False


def _selection_size(card) -> int | None:
    key = card.center_key or ""
    if key in _SPECIAL_SELECTION_MIN:
        return _SPECIAL_SELECTION_MIN[key]
    cfg = _config(card)
    if cfg.get("max_highlighted"):
        return cfg.get("min_highlighted", 1)
    return None


def _ok(card, raw, sel) -> bool:
    hand = raw.get("hand", [])
    return can_use_consumable(card, highlighted=[hand[i] for i in sel], hand_cards=hand, jokers=raw.get("jokers", []),
                              consumables=raw.get("consumables", []), consumable_limit=raw.get("consumable_slots", 2),
                              joker_limit=raw.get("joker_slots", 5), raw=raw)


def default_use_targets(card, raw: dict[str, Any]) -> tuple[int, ...] | None:
    min_h = _selection_size(card)
    if min_h is None:
        return None
    hand = raw.get("hand", [])
    if len(hand) < min_h:
        return None
    default = tuple(range(min_h))
    if _ok(card, raw, default):
        return default
    for sel in combinations(range(len(hand)), min_h):
        if sel != default and _ok(card, raw, sel):
            return sel
    return None


def consumable_block_reason(card, raw: dict[str, Any]) -> str | None:
    """42404f6's consumable_block_reason(card, gs) without explicit targets (the messages are diagnostic only)."""
    key = card.center_key or ""
    consumables, limit = raw.get("consumables", []), raw.get("consumable_slots", 2)
    selection = default_use_targets(card, raw)
    if selection is None and _selection_size(card) is not None:
        return f"{key}: no legal target in hand"
    if _ok(card, raw, selection or ()):
        return None
    if key in _NEED_JOKER_SLOT:
        return f"{key}: no room for created joker"
    if key in _NEED_CONSUMABLE_SLOT and len(consumables) >= limit:
        return f"{key}: no room for created consumable"
    if key in _NEED_CONSUMABLE_SLOT:
        return f"{key}: no tarot or planet to copy"
    if key in _NEED_HAND_CARDS:
        return f"{key}: needs more than one card in hand"
    return f"{key}: not usable on the current hand"


# ---------------------------------------------------------------- the rows
def _set(card) -> str:
    return str(card.ability.get("set", "")) if isinstance(getattr(card, "ability", None), dict) else ""


def _cost(raw: dict[str, Any], t: int, card) -> int:
    if t in (BUY, REDEEM, OPEN, BUY_USE) and card is not None:
        return int(getattr(card, "cost", 0) or 0)
    if t == REROLL:
        cr = raw.get("current_round") or {}
        return 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
    return 0


def describe(raw: dict[str, Any], phase: str, table: list, cap: int = N_ROWS, swaps: bool = False, *,
             public: bool = False) -> np.ndarray:
    """shop_view.describe on the snapshot view (module docstring). `swaps` (shop08 plan 3.3): rows of 63; a
    SwapJokersLeft row in phase `shop` describes the moving joker j (JOKER, KEY, ENTITY (j + 1) / 10, AFFORD 1, VALID 1,
    SWAP 1; every other column 0). Native twin: shop.rs `describe`."""
    out = np.zeros((cap, n_features(swaps)), dtype=np.float32)
    if phase not in SHOP_PHASES:
        return out
    for i, fa in enumerate(table[:cap]):
        t = int(fa.action_type)
        if swaps and t == SWAP_LEFT and phase == "shop":
            j = fa.entity_target
            card = (raw.get("jokers") or [])[j]
            row = out[i]
            row[JOKER] = encode_joker(card, j, raw)
            row[KEY] = float(center_key_id(card.center_key))
            row[ENTITY] = (j + 1) / 10
            row[AFFORD] = 1.0
            row[VALID] = 1.0
            row[SWAP] = 1.0
            continue
        if t not in SHOP_TYPES:
            continue
        _fill_row(out[i], raw, t, fa.entity_target, len(fa.card_target or ()), public)
    return out


def _fill_row(row: np.ndarray, raw: dict[str, Any], t: int, e: int | None, n_cards: int, public: bool) -> None:
    """Columns 0-61 of the row of table entry (t, e) with `n_cards` card targets (shop_view's layout). `t` is one of
    SHOP_TYPES, or BuyAndUse (obs v3), which reads as a BuyCard row of the same item without a TYPE column. Native twin:
    shop.rs `fill_row`."""
    if t in SHOP_TYPES:
        row[TYPE.start + SHOP_TYPES.index(t)] = 1.0
    lst = TARGET_LISTS.get(BUY if t == BUY_USE else t)
    pool = (raw.get(lst) or []) if lst else []
    card = pool[e] if e is not None and e < len(pool) else None
    cost = _cost(raw, t, card)
    row[COST] = cost_feature(cost)
    row[AFFORD] = float(can_afford(raw, cost)) if cost > 0 else 1.0
    if card is not None:
        s = _set(card)
        if t in (BUY, REDEEM, OPEN, BUY_USE):
            row[SHOP] = encode_shop_item(card, raw)
        if s == "Joker":
            row[JOKER] = encode_joker(card, e, raw)
        elif s in CONSUMABLE_SETS:
            row[CONS] = encode_consumable(card, raw)
        elif s in PLAYING_SETS:
            row[CARD] = encode_playing_card(card, e, raw)
            if public:                  # shop09 obs v2 (scripts/public_view.py): L5, L6
                from public_view import scrub_shop_card
                row[CARD] = scrub_shop_card(row[CARD], card)
        row[KEY] = float(center_key_id(card.center_key))
    row[ENTITY] = 0.0 if e is None else (e + 1) / 10
    row[NCARDS] = n_cards / 5
    row[VALID] = 1.0


def shop_refs_v3(raw: dict[str, Any], phase: str, table: list, actions: int) -> tuple[dict[str, np.ndarray], bool]:
    """Obs v3's shop keys (build plan 2.2, reference storage) and whether a shop entry was left without a ref.

    In `shop` / `pack_opening` (zeros elsewhere): `shop_base` holds one row per distinct (type, entity) among the
    table's shop entries (SHOP_TYPES and BuyAndUse), in order of first appearance, columns 0-61 as the v2 public row of
    that entry with NCARDS 0 and column 62 BUYUSE for type 22; `shop_cards` the public hand-card rows
    (encode_playing_card at the hand index, then scrub_shop_card, as the CARD block) by hand position; `shop_refs[i]`
    for a shop entry at action index i is [base, t1, t2, t3], one-based (0 = absent), targets in hand order. An entry
    whose base row or a target does not fit (more distinct entries than rows, a target past the card rows, more than 3
    targets) keeps an all-zero ref and the overflow flag is set. Native twin: shop.rs `shop_refs_v3`."""
    base = np.zeros(SHOP_BASE_V3, dtype=np.float32)
    cards = np.zeros(SHOP_CARDS_V3, dtype=np.float32)
    refs = np.zeros((actions, SHOP_REF_WIDTH_V3), dtype=np.float32)
    keys = {"shop_base": base, "shop_cards": cards, "shop_refs": refs}
    if phase not in SHOP_PHASES:
        return keys, False
    from public_view import scrub_shop_card
    for k, c in enumerate((raw.get("hand") or [])[:SHOP_CARDS_V3[0]]):
        cards[k] = scrub_shop_card(encode_playing_card(c, k, raw), c)
    slots: dict[tuple[int, int | None], int] = {}
    overflow = False
    for i, fa in enumerate(table[:actions]):
        t = int(fa.action_type)
        if t not in SHOP_TYPES and t != BUY_USE:
            continue
        key = (t, fa.entity_target)
        b = slots.get(key)
        if b is None:
            if len(slots) >= SHOP_BASE_V3[0]:
                overflow = True
                continue
            b = slots[key] = len(slots)
            _fill_row(base[b], raw, t, fa.entity_target, 0, True)
            if t == BUY_USE:
                base[b, BUYUSE] = 1.0
        targets = tuple(fa.card_target or ())
        if len(targets) >= SHOP_REF_WIDTH_V3 or any(k >= SHOP_CARDS_V3[0] for k in targets):
            overflow = True
            continue
        refs[i, 0] = b + 1
        for j, k in enumerate(targets):
            refs[i, 1 + j] = k + 1
    return keys, overflow


class ShopActionsWrapper(gym.Wrapper):
    """shop_view.ShopActionsWrapper on the Rust stack: obs["shop_actions"] from the step's one snapshot. Under obs v3 the
    keys `shop_base`, `shop_cards`, `shop_refs` (`shop_refs_v3`, build plan 2.2) replace it and `cap` is unused; the
    episode-end info then counts `shop/ref_overflow` and `table/subsampled` instead of the over-cap counts."""

    def __init__(self, env: gym.Env, cap: int = N_ROWS, swaps: bool = False, *, obs_version: str = "v1") -> None:
        super().__init__(env)
        if obs_version == "v3" and swaps:
            raise ValueError("obs v3 refuses shop_swaps (column 62 is BUYUSE under v3; swaps stay masked)")
        self.cap = cap
        self.public = obs_version in ("v2", "v3")   # shop09: CARD rows without Stone bases and times_played (public_view)
        self.v3 = obs_version == "v3"               # v3 build plan 2.2: reference-stored shop keys
        self.swaps = swaps                 # shop08: 63-column rows with the SWAP column
        self.width = n_features(swaps)
        self.over_cap: Counter[str] = Counter()
        self.ref_overflow = 0                       # v3: shop-phase observations with an entry left without a ref
        spaces = dict(env.observation_space.spaces)
        if self.v3:
            self.actions = int(env.action_space.n)
            spaces.update(shop_spaces_v3(self.actions))
        else:
            spaces["shop_actions"] = gym.spaces.Box(low=-np.inf, high=np.inf, shape=(cap, self.width), dtype=np.float32)
        self.observation_space = gym.spaces.Dict(spaces)

    def action_masks(self) -> np.ndarray:
        return self.env.action_masks()

    @property
    def cache(self):
        return self.env.cache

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
        if self.v3:
            raw = snapshot_of(self.env.cache).raw if phase in SHOP_PHASES else {}
            keys, overflow = shop_refs_v3(raw, phase, table, self.actions)
            self.ref_overflow += int(overflow)
            obs.update(keys)
            return obs
        if phase in SHOP_PHASES and len(table) > self.cap:
            self.over_cap[phase] += 1
        if phase in SHOP_PHASES:
            obs["shop_actions"] = describe(snapshot_of(self.env.cache).raw, phase, table, self.cap, self.swaps,
                                           **({"public": True} if self.public else {}))
        else:
            obs["shop_actions"] = np.zeros((self.cap, self.width), dtype=np.float32)
        return obs

    def reset(self, **kwargs):
        obs, info = self.env.reset(**kwargs)
        self.over_cap = Counter()
        self.ref_overflow = 0
        return self._augment(obs), info

    def step(self, action: int):
        obs, reward, term, trunc, info = self.env.step(action)
        obs = self._augment(obs)
        if (term or trunc) and self.v3:
            from balatro_wrappers import run_wrapper_of
            info["shop/ref_overflow"] = int(self.ref_overflow)
            info["table/subsampled"] = int(run_wrapper_of(self.env).env.table_subsampled)
        elif term or trunc:
            for ph in SHOP_PHASES:
                info[f"shop/table_over_cap/{ph}"] = int(self.over_cap[ph])
        return obs, reward, term, trunc, info
