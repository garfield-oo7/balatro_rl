"""obs v3 data shapes (`notes/decisions/v3/build_plan.md` section 2): the one place the Python route names them.

Every v3 shape, space and test reads these; change a cap here (and its native twin) and everything follows. The native
twins are in `native/crates/balatro_native/src/types.rs` (`V3_*`, exported as `balatro_native._native.V3_*`);
`tests/test_v3_parity.py` checks that the two agree. The P0 probe (`notes/decisions/v3/p0/report.md`) found worst cases
above 192 shop rows and 640 actions; the owner chose 2,304 actions and reference-stored shop rows (D-caps, 13 Dec).
"""
from __future__ import annotations

import numpy as np

#: entity rows kept per array (hand, jokers, consumables, shop, pack): jokers 5 -> 8, consumables 2 -> 4
MAX_COUNTS_V3 = (8, 8, 4, 10, 5)
#: `v3[V3_HAND]`: the actual hand length / 16, clipped to 1 (fix round 1, B1: above 8 cards jackdaw subsamples the
#: play/discard combos, so `slot_head.slot_layout` turns the slot head off)
V3_HAND = 184
#: the `v3` observation key's length (build plan 2.1)
D_V3 = V3_HAND + 1
#: the shop keys that replace `shop_actions` under v3 (build plan 2.2, owner decision D-caps): `shop_base` (distinct shop
#: entries x v2's 62 columns plus BUYUSE), `shop_cards` (hand cards by position x the 15-wide CARD block) and the width
#: of `shop_refs` (ACTIONS_V3 x [base, t1, t2, t3], one-based, 0 = absent)
SHOP_BASE_V3 = (64, 63)
SHOP_CARDS_V3 = (32, 15)
SHOP_REF_WIDTH_V3 = 4
#: the action-table size (Discrete(n), mask and menu length) of every v3 env (owner decision D-caps, build plan 2.2)
ACTIONS_V3 = 2304


def shop_spaces_v3(actions: int) -> dict:
    """The three v3 shop keys' spaces (both routes build them here), all float32."""
    import gymnasium as gym
    box = gym.spaces.Box
    return {"shop_base": box(-np.inf, np.inf, shape=SHOP_BASE_V3, dtype=np.float32),
            "shop_cards": box(-np.inf, np.inf, shape=SHOP_CARDS_V3, dtype=np.float32),
            "shop_refs": box(0.0, float(max(SHOP_BASE_V3[0], SHOP_CARDS_V3[0])), shape=(actions, SHOP_REF_WIDTH_V3),
                             dtype=np.float32)}
