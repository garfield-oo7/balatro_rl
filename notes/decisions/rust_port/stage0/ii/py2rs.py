"""Prototype (Stage 0 item ii): minimal edit of a b347a14-exporter snapshot (from a 42404f6 state) so Rust
0.2.3's from_dict accepts it. Not the project's converter (that is Stage 0 item iii / Stage 2). Plain JSON in, JSON out.
Edits: drop `playing_card`; add `added_to_deck` (True in jokers/consumables, else False); add `game.hand_sort`,
`game.orbital_choices` (empty unless given), `sim.hand_last_poll_size`, `sim.shop_free`. Nothing else."""
from __future__ import annotations
import copy


def to_rust(snap: dict, orbital_choices: dict | None = None) -> dict:
    s = copy.deepcopy(snap)
    for area, cards in s["areas"].items():
        for c in cards or []:
            c.pop("playing_card", None)
            c.setdefault("added_to_deck", area in ("jokers", "consumables"))
    s["game"].setdefault("hand_sort", "desc")
    s["game"].setdefault("orbital_choices", orbital_choices or {})
    s["sim"].setdefault("hand_last_poll_size", 0)
    s["sim"].setdefault("shop_free", False)
    return s
