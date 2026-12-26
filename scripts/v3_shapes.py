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
#: v3.1 (`notes/decisions/v3/v31/build_plan.md` section 2): the env option `hand_cap` (8 = v3.0, the default; 32 under obs
#: v3 only) and the hand rows `hand_cap=32` keeps (`hand_card` (32, 15), `entity_counts[0]` up to 32)
HAND_CAPS = (8, 32)
HAND_ROWS_V31 = 32
#: `hand_refs` (`hand_cap=32` only): row i describes action i, `[kind, c1, c2, c3, c4, c5]`, kind 1 PlayHand, 2 Discard,
#: 0 anything else; c the one-based hand positions of the selected cards, ascending, 0 = absent; all zero outside hand
#: play. 436 rows: every play/discard entry sits below 436 by the table rule (218 plays + 218 discards at most)
HAND_REFS_V3 = (436, 6)
#: a selected card past the 32 hand rows (no visible row) is written as 33 in `hand_refs`, so a row's card count and
#: order stay right; each observation holding one counts in `hand/ref_overflow`
HAND_REF_SENTINEL = 33
#: `--joker-moves` (arm J) observation shapes: `pending` (16 floats), `move_jokers` (16 x 15 joker rows),
#: `move_refs` (32 x 5 packed `[kind, action_idx, from_1based, to_1based, is_undo]`, kind 0 terminates)
PENDING_DIM = 16
MOVE_JOKERS_V3 = (16, 15)
MOVE_REFS_V3 = (32, 5)
MOVE_SLOT_SENTINEL = 17
MOVE_ROW_BASE_W = 67
MOVE_ROW_IN_W = 83
#: `--tarot-steps` (arm T) observation shape and sub-step kind codes (`0=commit, 1=move_substep, 2=tarot_substep, 3=hand_move_substep`)
TAROT_PENDING_DIM = 8
#: `--hand-moves` (`MoveCard`) observation shapes: `hand_pending` (16 floats), `hmove_refs` (32 x 5),
#: reusing `shop_cards` (32 x 15) for scrubbed public hand cards.
HAND_PENDING_DIM = 16
HAND_MOVE_SLOTS = SHOP_CARDS_V3[0]
HMOVE_REFS_V3 = (32, 5)
HMOVE_SLOT_SENTINEL = 33
HMOVE_ROW_IN_W = 3 + 15 + HAND_MOVE_SLOTS + 15 + HAND_MOVE_SLOTS + 2  # 99
SUBSTEP_NONE = 0
SUBSTEP_MOVE = 1
SUBSTEP_TAROT = 2
SUBSTEP_HAND_MOVE = 3


def check_hand_cap(hand_cap: int, obs_version: str) -> int:
    """`hand_cap` as both routes accept it: 8 or 32, and 32 only under obs v3 (native twin: `EnvConfig::check`)."""
    if isinstance(hand_cap, bool) or hand_cap not in HAND_CAPS:
        raise ValueError(f"hand_cap must be one of {list(HAND_CAPS)}, got {hand_cap!r}")
    if hand_cap != 8 and obs_version != "v3":
        raise ValueError(f"hand_cap={hand_cap} needs obs v3 (v3.1 build plan 2)")
    return int(hand_cap)


def max_counts_v3(hand_cap: int = 8) -> tuple[int, ...]:
    """The v3 entity rows kept per array with the hand at `hand_cap` (`MAX_COUNTS_V3` at 8)."""
    return (hand_cap,) + MAX_COUNTS_V3[1:]


def hand_refs_space():
    """The `hand_refs` key's space (`hand_cap=32`), float32."""
    import gymnasium as gym
    return gym.spaces.Box(0.0, float(HAND_REF_SENTINEL), shape=HAND_REFS_V3, dtype=np.float32)


def shop_spaces_v3(actions: int) -> dict:
    """The three v3 shop keys' spaces (both routes build them here), all float32."""
    import gymnasium as gym
    box = gym.spaces.Box
    return {"shop_base": box(-np.inf, np.inf, shape=SHOP_BASE_V3, dtype=np.float32),
            "shop_cards": box(-np.inf, np.inf, shape=SHOP_CARDS_V3, dtype=np.float32),
            "shop_refs": box(0.0, float(max(SHOP_BASE_V3[0], SHOP_CARDS_V3[0])), shape=(actions, SHOP_REF_WIDTH_V3),
                             dtype=np.float32)}


def move_spaces_v3(actions: int = ACTIONS_V3) -> dict:
    """The three `--joker-moves` keys' spaces, all float32."""
    import gymnasium as gym
    box = gym.spaces.Box
    return {"pending": box(-np.inf, np.inf, shape=(PENDING_DIM,), dtype=np.float32),
            "move_jokers": box(-np.inf, np.inf, shape=MOVE_JOKERS_V3, dtype=np.float32),
            "move_refs": box(0.0, float(actions), shape=MOVE_REFS_V3, dtype=np.float32)}


def tarot_spaces_v3() -> dict:
    """The `--tarot-steps` `tarot_pending` key's space, float32."""
    import gymnasium as gym
    return {"tarot_pending": gym.spaces.Box(-np.inf, np.inf, shape=(TAROT_PENDING_DIM,), dtype=np.float32)}


def hand_move_spaces_v3(actions: int = ACTIONS_V3) -> dict:
    """The two `--hand-moves` keys' spaces (`hand_pending`, `hmove_refs`), float32."""
    import gymnasium as gym
    box = gym.spaces.Box
    return {"hand_pending": box(-np.inf, np.inf, shape=(HAND_PENDING_DIM,), dtype=np.float32),
            "hmove_refs": box(0.0, float(actions), shape=HMOVE_REFS_V3, dtype=np.float32)}
