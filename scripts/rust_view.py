"""What the Rust port's scoring stack reads about cards, names and the stale `discards_left` (Stage 2 step 5).

jackdaw 0.2.3 only; nothing here imports 42404f6's `jackdaw.engine` modules, `pure_score` or the Stage 3 scripts.

Card adapter. 42404f6's helpers read `c.base.id` (`rank_id`), `c.base.suit`, `c.base.nominal`, `c.ability["name"]`,
`c.center_key`, `c.card_key`, `c.facing` and `c.sort_id` off its `Card` objects. `adapt(card)` gives the same attribute
names over a Rust card: a `CardView` (`Game.hand`, `Game.deck`...) or a snapshot card dict (`Game.to_dict()`).
- From a CardView: `base.id` and `base.nominal` are derived from the rank (`RANK_ID`, `RANK_NOMINAL`; CardView drops
  them), `base.suit` is the view's suit. A Stone card keeps its base rank and suit, as in 42404f6.
- From a snapshot dict: `base` is read as the snapshot writes it (the converter copies 42404f6's base verbatim).
tests/test_rs_score_cards.py checks both against 42404f6's base on every card of the 2.1 states and after Strength and
Death (transferred and used natively on Rust). `ability` is the card's ability plus `"name"` from centers.json, which
42404f6 keeps inside the ability dict (`Card.set_ability`). Stage 3 adds the cost and sticker fields (`cost`,
`sell_cost`, `base_cost`, `extra_cost`, `edition`, `eternal`, `perishable`, `perish_tally`, `rental`, `pinned`,
`added_to_deck`) with defaults, so Stage 2 callers are unchanged; `rust_shop_state.card` restores the other derived
ability keys (`set`, `consumeable`, ...) for the shop code.

Names. `center_name(key)` / `center_set(key)` from the installed `jackdaw/engine/data/centers.json` (equal to 42404f6's
`ability["name"]` for every center, tested); `blind_name(key)` from blinds.json ("The Hook" for `bl_hook`).

The `discards_left` memo (plan_draft R3; stage2.md "Finding for the owner"). 42404f6 writes the top-level
`discards_left` only inside a play (py:engine/game.py:671): absent before an episode's first play, then the counter as
it stood at the last play. `DiscardsLeftMemo` keeps that value per episode: `before_step(game, action)` writes
`Game.discards_left` when the action is a PlayHand (a table entry with `action_type == 0`, or a PlayHand dataclass);
`reset()` clears it at every env reset. It reads only `Game.discards_left` (no hand read, Stage 1 rule K2). The
wrappers (steps 6-8) own one memo per env and call it from `step` and `reset`.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import jackdaw.engine as _engine
from jackdaw.engine.actions import PlayHand

__all__ = ["CardBase", "DiscardsLeftMemo", "RANK_ID", "RANK_NOMINAL", "RsCard", "adapt", "blind_name", "center_name",
           "center_set", "rank_id"]

RANK_ID = {**{str(r): r for r in range(2, 11)}, "Jack": 11, "Queen": 12, "King": 13, "Ace": 14}
RANK_NOMINAL = {**{str(r): r for r in range(2, 11)}, "Jack": 10, "Queen": 10, "King": 10, "Ace": 11}
PLAY_HAND_TYPE = 0       # ActionType.PlayHand, as hand_features.PLAY_HAND_TYPE

_DATA = Path(_engine.__file__).resolve().parent / "data"


@lru_cache(maxsize=1)
def _centers() -> dict[str, dict[str, Any]]:
    return json.loads((_DATA / "centers.json").read_text())


@lru_cache(maxsize=1)
def _blinds() -> dict[str, dict[str, Any]]:
    return json.loads((_DATA / "blinds.json").read_text())


def center_name(key: str) -> str:
    """42404f6's `ability["name"]` for a center key ("j_misprint" -> "Misprint", "m_lucky" -> "Lucky Card"); "" for the
    three unnamed centers (soul, undiscovered_joker, undiscovered_tarot), as 42404f6's set_ability writes."""
    return _centers()[key].get("name", "")


def center_set(key: str) -> str:
    """The center's set ("Joker", "Tarot", "Spectral", "Planet", "Enhanced", "Default"...)."""
    return _centers()[key].get("set", "")


def blind_name(key: str) -> str:
    """42404f6's `Blind.name` for a blind key ("bl_hook" -> "The Hook")."""
    return _blinds()[key]["name"]


@dataclass(frozen=True, slots=True)
class CardBase:
    """42404f6's `Card.base` fields the helpers read."""

    id: int
    suit: str
    nominal: int
    value: str


@dataclass(frozen=True, slots=True)
class RsCard:
    """A Rust card with 42404f6's `Card` attribute names (module docstring). `source` is the CardView or dict."""

    sort_id: int
    center_key: str
    card_key: str | None
    base: CardBase | None
    ability: dict[str, Any]
    facing: str
    seal: str | None
    debuff: bool
    source: Any
    # Stage 3 (additive, defaults keep every Stage 2 caller unchanged): the cost and sticker fields the shop code reads.
    # Filled from a snapshot dict by `adapt`; from a CardView where the view has them (base_cost / extra_cost: None).
    cost: int | None = None
    sell_cost: int | None = None
    base_cost: int | None = None
    extra_cost: int | None = None
    edition: dict[str, Any] | None = None
    eternal: bool = False
    perishable: bool = False
    perish_tally: int | None = None
    rental: bool = False
    pinned: bool = False
    added_to_deck: bool = False


def _base_from_rank(rank: str | None, suit: str | None) -> CardBase | None:
    if rank is None:
        return None
    return CardBase(id=RANK_ID[rank], suit=suit, nominal=RANK_NOMINAL[rank], value=rank)


def adapt(card: Any) -> RsCard:
    """The adapter over a CardView or a snapshot card dict (an RsCard is returned unchanged)."""
    if isinstance(card, RsCard):
        return card
    if isinstance(card, dict):
        b = card.get("base")
        base = None if not b else CardBase(id=int(b["id"]), suit=b["suit"], nominal=b["nominal"], value=b["value"])
        key = card["center"]
        costs, st = card.get("costs") or {}, card.get("stickers") or {}
        return RsCard(sort_id=int(card["sort_id"]), center_key=key, card_key=card.get("front"), base=base,
                      ability={**(card.get("ability") or {}), "name": center_name(key)},
                      facing="back" if card.get("facing") == "back" else "front", seal=card.get("seal"),
                      debuff=bool(card.get("debuff")), source=card,
                      cost=costs.get("cost"), sell_cost=costs.get("sell_cost"), base_cost=costs.get("base_cost"),
                      extra_cost=costs.get("extra_cost"), edition=card.get("edition"), eternal=bool(st.get("eternal")),
                      perishable=bool(st.get("perishable")), perish_tally=st.get("perish_tally"),
                      rental=bool(st.get("rental")), pinned=bool(st.get("pinned")),
                      added_to_deck=bool(card.get("added_to_deck")))
    return RsCard(sort_id=int(card.sort_id), center_key=card.key, card_key=card.front,
                  base=_base_from_rank(card.rank, card.suit), ability={**dict(card.ability), "name": center_name(card.key)},
                  facing="back" if card.face_down else "front", seal=card.seal, debuff=bool(card.debuff), source=card,
                  cost=getattr(card, "cost", None), sell_cost=getattr(card, "sell_cost", None),
                  edition=getattr(card, "edition", None), eternal=bool(getattr(card, "eternal", False)),
                  perishable=bool(getattr(card, "perishable", False)), perish_tally=getattr(card, "perish_tally", None),
                  rental=bool(getattr(card, "rental", False)), pinned=bool(getattr(card, "pinned", False)))


def rank_id(c) -> int:
    """hand_features.rank_id: `int(c.base.id)`, 2..14, ace = 14 (on an adapted card)."""
    return int(c.base.id)


class DiscardsLeftMemo:
    """42404f6's top-level `discards_left`, per episode (module docstring). `value` is None while absent."""

    def __init__(self) -> None:
        self.value: int | None = None

    def reset(self) -> None:
        self.value = None

    def get(self, default: int = 0) -> int:
        """`raw.get("discards_left", default)` as 42404f6's readers call it (discard_menu.py:83)."""
        return default if self.value is None else self.value

    def before_step(self, game: Any, action: Any) -> None:
        """Call just before the env steps `action` (a table entry or an engine action) on the live `game`."""
        is_play = isinstance(action, PlayHand) or int(getattr(action, "action_type", -1)) == PLAY_HAND_TYPE
        if is_play:
            self.value = int(game.discards_left)
