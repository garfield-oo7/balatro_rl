"""balatro_native: the project's run07/run10 env in Rust (decision 21). The gymnasium wrapper is
`scripts/native_env.py` in the balatro_rl repo; this package holds the extension and array helpers."""
from __future__ import annotations

import numpy as np

from balatro_native import _native
from balatro_native._native import (  # noqa: F401
    BELL_GUARD_VERSION,
    JACKDAW_SHA,
    JACKDAW_TURBO,
    IllegalActionError,
    NativeBase,
    NativeEnv,
    NotPortedError,
    UnsupportedError,
    __version__,
    _np_choices,
)

# Observation shapes (gymnasium Dict keys of `evaluate.make_env(honest_menu=True[, discard_menu=True, actions=640])`).
BASE_SHAPES = {
    "global": (235,),
    "hand_card": (8, 15),
    "joker": (5, 15),
    "consumable": (2, 7),
    "shop_item": (10, 9),
    "pack_card": (5, 15),
    "entity_counts": (5,),
}


#: obs v3 (notes/decisions/v3/build_plan.md 2.1-2.2), from the module (`types.rs` is the native route's one place):
#: entity caps, the `v3` key's length, the default shop rows, the shop row width and the action-table size
V3_MAX_COUNTS, D_V3, SHOP_BASE_V3, SHOP_CARDS_V3, SHOP_REF_WIDTH_V3, ACTIONS_V3 = _native.v3_shapes()
#: v3.1 `hand_cap=32` (notes/decisions/v3/v31/build_plan.md section 2): the hand rows and the `hand_refs` shape
HAND_ROWS_V31, HAND_REFS_V3 = _native.v31_hand_shapes()
#: `--joker-moves` (arm J): `pending` dim, `move_jokers` (16, 15), `move_refs` (32, 5)
PENDING_DIM, MOVE_JOKERS_V3, MOVE_REFS_V3 = _native.v3_move_shapes()
#: `--tarot-steps` (arm T): `tarot_pending` dim (8)
TAROT_PENDING_DIM = _native.v3_tarot_shapes()
#: `--hand-moves` (`MoveCard`): `hand_pending` dim (16), `hmove_refs` (32, 5)
HAND_PENDING_DIM, HMOVE_REFS_V3 = _native.v3_hand_move_shapes()


def shapes(actions: int, discard_menu: bool, shop_rows: int | None = None, shop_swaps: bool = False,
           obs_version: str = "v1", v3_shop: bool = False, hand_cap: int = 8,
           joker_moves: bool = False, tarot_steps: bool = False,
           hand_moves: bool = False) -> dict[str, tuple[int, ...]]:
    """`shop_rows`: the shop_actions cap when the env has the key (piece S, v1/v2), else None. `shop_swaps` (shop08):
    rows of 63 (the SWAP column), else 62. `obs_version` "v3": the v3 entity caps and the `v3` key; `v3_shop`: the v3
    shop keys `shop_base`, `shop_cards`, `shop_refs` (build plan 2.2). `hand_cap=32` (v3.1): 32 hand rows and
    `hand_refs`. `joker_moves=True`: `pending`, `move_jokers`, `move_refs`."""
    s = dict(BASE_SHAPES)
    v3 = obs_version == "v3"
    if v3:
        for k, n in zip(("hand_card", "joker", "consumable", "shop_item", "pack_card"), V3_MAX_COUNTS):
            s[k] = (n, BASE_SHAPES[k][1])
        if hand_cap == HAND_ROWS_V31:
            s["hand_card"], s["hand_refs"] = (HAND_ROWS_V31, BASE_SHAPES["hand_card"][1]), tuple(HAND_REFS_V3)
    s["hand_summary"] = (61,)
    for k in ("menu", "menu_high", "menu_hidden") + (("menu_discard", "menu_discard_ratio") if discard_menu else ()):
        s[k] = (actions,)
    if shop_rows is not None:
        s["shop_actions"] = (shop_rows, 63 if shop_swaps else 62)
    if v3_shop:
        s["shop_base"], s["shop_cards"], s["shop_refs"] = tuple(SHOP_BASE_V3), tuple(SHOP_CARDS_V3), (actions, SHOP_REF_WIDTH_V3)
    if v3:
        s["v3"] = (D_V3,)
    if joker_moves:
        s["pending"] = (PENDING_DIM,)
        s["move_jokers"] = tuple(MOVE_JOKERS_V3)
        s["move_refs"] = tuple(MOVE_REFS_V3)
    if tarot_steps:
        s["tarot_pending"] = (TAROT_PENDING_DIM,)
    if hand_moves:
        s["hand_pending"] = (HAND_PENDING_DIM,)
        s["hmove_refs"] = tuple(HMOVE_REFS_V3)
    return s


def as_arrays(raw: dict, shape_of: dict) -> dict[str, np.ndarray]:
    """Each fresh bytearray as a float32 array of its shape (np.frombuffer: no copy, the bytearray is new per call)."""
    return {k: np.frombuffer(v, dtype=np.float32).reshape(shape_of[k]) for k, v in raw.items()}


def as_info(info: dict) -> dict:
    """bytearray values (masks) as numpy bool arrays, recursively."""
    out = {}
    for k, v in info.items():
        if isinstance(v, bytearray):
            out[k] = np.frombuffer(v, dtype=np.uint8).astype(bool)
        elif isinstance(v, dict):
            out[k] = as_info(v)
        else:
            out[k] = v
    return out
