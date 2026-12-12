"""balatro_native: the project's run07/run10 env in Rust (decision 21). The gymnasium wrapper is
`scripts/native_env.py` in the balatro_rl repo; this package holds the extension and array helpers."""
from __future__ import annotations

import numpy as np

from balatro_native import _native
from balatro_native._native import (  # noqa: F401
    BELL_GUARD_VERSION,
    JACKDAW_SHA,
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
V3_MAX_COUNTS, D_V3, SHOP_ROWS_V3, SHOP_FEATURES_V3, ACTIONS_V3 = _native.v3_shapes()


def shapes(actions: int, discard_menu: bool, shop_rows: int | None = None, shop_swaps: bool = False,
           obs_version: str = "v1") -> dict[str, tuple[int, ...]]:
    """`shop_rows`: the shop_actions cap when the env has the key (piece S), else None. `shop_swaps` (shop08): rows of
    63 (the SWAP column), else 62. `obs_version` "v3": the v3 entity caps, the `v3` key and 93-column shop rows."""
    s = dict(BASE_SHAPES)
    v3 = obs_version == "v3"
    if v3:
        for k, n in zip(("hand_card", "joker", "consumable", "shop_item", "pack_card"), V3_MAX_COUNTS):
            s[k] = (n, BASE_SHAPES[k][1])
    s["hand_summary"] = (61,)
    for k in ("menu", "menu_high", "menu_hidden") + (("menu_discard", "menu_discard_ratio") if discard_menu else ()):
        s[k] = (actions,)
    if shop_rows is not None:
        s["shop_actions"] = (shop_rows, SHOP_FEATURES_V3 if v3 else 63 if shop_swaps else 62)
    if v3:
        s["v3"] = (D_V3,)
    return s


def as_arrays(raw: dict, shape_of: dict, dtype_of: dict | None = None) -> dict[str, np.ndarray]:
    """Each fresh bytearray as a float32 array of its shape (np.frombuffer: no copy, the bytearray is new per call); a
    key in `dtype_of` is cast to that storage dtype (obs v3 `shop_actions`, v3_shapes.SHOP_ACTIONS_DTYPE_V3)."""
    out = {k: np.frombuffer(v, dtype=np.float32).reshape(shape_of[k]) for k, v in raw.items()}
    for k, dt in (dtype_of or {}).items():
        if k in out:
            out[k] = out[k].astype(dt)
    return out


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
