"""The shop code's view of a jackdaw 0.2.3 (Rust) game, and the 42404f6 helpers it called, reimplemented (Stage 3
steps 1 and 3; plan section 3; notes/decisions/rust_port/stage3.md decision 3).

jackdaw 0.2.3 only: nothing here imports 42404f6's `jackdaw.engine` modules, `pure_score` or the frozen Stage 3 scripts.

The snapshot adapter. 42404f6's shop code (`scripted_shop`, `deck_value`, `shop_view`...) reads a state dict `raw` of
live Python objects. `ShopSnapshot(game)` reads `Game.to_dict()` once and gives `raw`, a dict under 42404f6's key
names: the ten card areas (`deck` (bottom = index 0, the snapshot's `areas.deck` order), `hand`, `discard_pile`,
`played_cards_area`, `jokers`, `consumables`, `shop_cards`, `shop_vouchers`, `shop_boosters`, `pack_cards`) as
`rust_view.RsCard`s; every `game` scalar under its own name (they are 42404f6's names, `tests/parity/convert.py`
GAME_SCALARS); `probabilities` = {"normal": probabilities_normal}; `round_resets`, `current_round`, `modifiers`,
`starting_params`, `blind`, `rng`, `run`, `tags` as the snapshot writes them; `hand_levels` = `HandLevels` over the
snapshot's `hands`; `phase`. Not in the view, as in 42404f6 outside the moments that write them: the top-level
scratch keys (`hands_left`, `discards_left`, which 42404f6 writes only inside a play; `rust_view.DiscardsLeftMemo`
keeps the stale `discards_left` the discard menu reads) and `round_earnings` (`round_interest` recomputes its interest
part; `sim.pending_cashout` holds only the total). `snapshot_of(cache)` is the one read per decision through the
wrappers' `StateCache`: memoised on the cache's state object, which `StateCache.invalidate()` drops at every step.

Cards (`card(d)`): `rust_view.adapt` on the snapshot dict (the Stage 2 adapter, with the cost and sticker fields added
in Stage 3), with the ability keys the snapshot leaves out restored from centers.json as 42404f6's `Card.set_ability`
writes them (`name`, `effect`, `set`, `type`, `order`, and `consumeable` = the center's config for consumables).

Identity. 42404f6 compares cards by object identity; a snapshot rebuilt every step has none, so the shop code keys
cards by `sort_id` (stable in native Rust play; the converter renumbers it per state, which is why identity tests run
natively). `find(cards, sort_id)` is the index lookup (`_pending`). `SeenJokers` is `ShopController._seen`: 42404f6
keeps the live object, so a joker offered, bought, changed in play and sold re-enters the Buffoon-pack estimate with
its changed fields. `refresh(snapshot)` on every decision's snapshot replaces each seen card with its current dict
wherever its sort_id now is (jokers, shop, pack); a card that left the game keeps the last state a refresh saw.

Helpers, from the 0.2.3 data tables (`jackdaw/engine/data/*.json`), each equal to 42404f6's on the step 2 data
(tests/test_rs_shop_state.py): `blind_chips`, `boss_target`, `small_blind_chips`, `HAND_TYPE_ORDER`, `most_played`,
`level_up`, `fresh_hands`, `spendable_dollars`, `can_afford`, `round_interest`, `booster_config`, `tarot_keys`,
`target_size`, `target_spec`.

`passives` (step 3) is below its own header.
"""
from __future__ import annotations

import copy
import dataclasses
import json
import math
import struct
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Any, Iterable

import jackdaw.engine as _engine
from jackdaw.core import Game

import rust_view as rv

__all__ = ["AREAS", "HAND_TYPE_ORDER", "HandLevels", "PassivesError", "SeenJokers", "ShopSnapshot", "blind_chips",
           "FALLBACKS", "ability_of", "booster_config", "boss_target", "can_afford", "card", "find", "fresh_hands",
           "level_up", "most_played",
           "passives", "renumbered", "round_interest", "size_of", "small_blind_chips", "snapshot_of",
           "spendable_dollars", "target_size", "target_spec", "tarot_keys"]

_DATA = Path(_engine.__file__).resolve().parent / "data"
AREAS = (("deck", "deck"), ("hand", "hand"), ("discard_pile", "discard"), ("played_cards_area", "play"),
         ("jokers", "jokers"), ("consumables", "consumables"), ("shop_cards", "shop_jokers"),
         ("shop_vouchers", "shop_vouchers"), ("shop_boosters", "shop_booster"), ("pack_cards", "pack_cards"))
_PY_OF = {s: p for p, s in AREAS}


@lru_cache(maxsize=None)
def _table(name: str) -> Any:
    return json.loads((_DATA / f"{name}.json").read_text())


def _centers() -> dict[str, dict[str, Any]]:
    return _table("centers")


# ------------------------------------------------------------------------------------------------ cards
def ability_of(d: dict[str, Any]) -> dict[str, Any]:
    """The snapshot card's ability with the keys 42404f6's `Card.set_ability` derives from the center restored
    (py:engine/card.py:244-271; the converter drops them, tests/parity/convert.py DERIVED_ABILITY_KEYS)."""
    center = _centers().get(d["center"], {})
    cfg = center.get("config")
    cfg = cfg if isinstance(cfg, dict) else {}
    ab = dict(d.get("ability") or {})
    ab.update(name=center.get("name", ""), effect=center.get("effect", ""), set=center.get("set", ""),
              type=cfg.get("type", ""), order=center.get("order"))
    if center.get("consumeable"):
        ab["consumeable"] = copy.deepcopy(cfg)
    return ab


def card(d: dict[str, Any]) -> rv.RsCard:
    """A snapshot card dict as the shop code reads it (module docstring)."""
    return dataclasses.replace(rv.adapt(d), ability=ability_of(d))


def find(cards: Iterable[Any], sort_id: int) -> int | None:
    """Index of the card with `sort_id` (snapshot dicts or RsCards), or None."""
    for i, c in enumerate(cards):
        if int(c["sort_id"] if isinstance(c, dict) else c.sort_id) == int(sort_id):
            return i
    return None


def renumbered(d: dict[str, Any]) -> dict[str, Any]:
    """A copy of snapshot `d` with sort_ids renumbered by rank, as tests/parity/convert.py `_renumber` writes a
    transferred state (a test control: native sort_ids are stable, renumbered ones are not)."""
    s = copy.deepcopy(d)
    cards = [c for a in s["areas"].values() for c in a] + list(s["sim"]["pending_deck_bottom"])
    rank = {sid: i + 1 for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = rank[c["sort_id"]]
    return s


# ------------------------------------------------------------------------------------------------ hand levels
@lru_cache(maxsize=1)
def _hand_order() -> tuple[str, ...]:
    hands = _table("hands")
    return tuple(sorted(hands, key=lambda h: hands[h]["order"]))


HAND_TYPE_ORDER = _hand_order()     # 42404f6's HandType order (Flush Five first, High Card last); hands.json `order`


def fresh_hands() -> dict[str, dict[str, Any]]:
    """A run's starting `hands` section (hands.json), in the snapshot's key form."""
    return {k: dict(v) for k, v in copy.deepcopy(_table("hands")).items()}


class _HandState:
    __slots__ = ("level", "chips", "mult", "played", "played_this_round", "visible")

    def __init__(self, h: dict[str, Any]) -> None:
        for k in self.__slots__:
            setattr(self, k, h.get(k, 0 if k != "visible" else True))


class HandLevels:
    """42404f6's `HandLevels` interface over a snapshot `hands` section (its own deep copy): `get(ht)` = (chips, mult),
    `get_state(ht)`, `most_played()`, `level_up(ht)` (mutates this copy; copy first, as 42404f6's callers do)."""

    def __init__(self, hands: dict[str, dict[str, Any]]) -> None:
        self.hands = copy.deepcopy(hands)

    def get(self, ht: str) -> tuple[int, int]:
        h = self.hands[str(ht)]
        return h["chips"], h["mult"]

    def get_state(self, ht: str) -> _HandState:
        return _HandState(self.hands[str(ht)])

    def most_played(self) -> str:
        return most_played(self.hands)

    def level_up(self, ht: str, amount: int = 1) -> None:
        self.hands = level_up(self.hands, ht, amount)

    def __deepcopy__(self, memo):
        return HandLevels(self.hands)

    def __eq__(self, other) -> bool:
        return isinstance(other, HandLevels) and self.hands == other.hands


def _hands_dict(hands) -> dict[str, dict[str, Any]]:
    return hands.hands if isinstance(hands, HandLevels) else hands


def most_played(hands) -> str:
    """py:engine/hand_levels.py:97-109: strict `>` over HandType order, High Card when nothing was played. The
    snapshot's `hands` dict is alphabetical, so its order is never used."""
    hands = _hands_dict(hands)
    best, n = "High Card", 0
    for ht in HAND_TYPE_ORDER:
        p = hands[ht]["played"]
        if p > n:
            best, n = ht, p
    return best


def level_up(hands, ht: str, amount: int = 1) -> dict[str, dict[str, Any]]:
    """A copy of `hands` with `ht` levelled (py:engine/hand_levels.py:64-80): level = max(0, level + amount), chips =
    max(0, s_chips + l_chips x (level - 1)), mult = max(1, s_mult + l_mult x (level - 1)), visible once above 1."""
    out = copy.deepcopy(_hands_dict(hands))
    base = _table("hands")[str(ht)]
    h = out[str(ht)]
    h["level"] = max(0, h["level"] + amount)
    h["chips"] = max(0, base["s_chips"] + base["l_chips"] * (h["level"] - 1))
    h["mult"] = max(1, base["s_mult"] + base["l_mult"] * (h["level"] - 1))
    if h["level"] > 1:
        h["visible"] = True
    return out


# ------------------------------------------------------------------------------------------------ blinds and money
def _amount(ante: int, scaling: int) -> float:
    if ante < 1:
        return 100.0
    rows = _table("blind_amounts").get(str(scaling)) or _table("blind_amounts")["1"]
    row = next((r for r in rows if r["ante"] == ante), None)
    if row is None:
        raise ValueError(f"no blind amount for ante {ante}")
    return struct.unpack(">d", bytes.fromhex(row["bits"]))[0]


def blind_chips(key: str, ante: int, scaling: int = 1, ante_scaling: float = 1.0) -> int | float:
    """42404f6's `Blind.create(key, ante, scaling, ante_scaling).chips` (py:engine/blind.py:75-111): the ante's amount
    (blind_amounts.json, exact doubles) x the blind's mult x ante_scaling, truncated to int when finite. Checked on
    antes 1-8 (the run's antes; 42404f6 computes ante 9+ by formula, the table holds Lua's rounded values)."""
    v = _amount(int(ante), int(scaling)) * float(_table("blinds")[key]["mult"]) * float(ante_scaling)
    return int(v) if math.isfinite(v) else v


def _scaling(raw: dict[str, Any]) -> int:
    return int((raw.get("modifiers") or {}).get("scaling", 1))


def _ante_scaling(raw: dict[str, Any]) -> float:
    return float((raw.get("starting_params") or {}).get("ante_scaling", 1.0))


def boss_target(raw: dict[str, Any]) -> float:
    """scripted_shop.boss_target: the chips of the ante's boss (round_resets.blind_choices.Boss)."""
    rr = raw["round_resets"]
    return float(blind_chips(rr["blind_choices"]["Boss"], rr["ante"], _scaling(raw), _ante_scaling(raw)))


def small_blind_chips(raw: dict[str, Any]) -> float:
    """The chips of the neutral Small Blind scripted_shop.Valuation scores against (`bl_small` at the current ante)."""
    rr = raw["round_resets"]
    return float(blind_chips("bl_small", rr["ante"], _scaling(raw), _ante_scaling(raw)))


def spendable_dollars(raw: dict[str, Any]) -> int:
    """py:engine/economy.py:117-125: dollars - bankrupt_at."""
    return raw.get("dollars", 0) - raw.get("bankrupt_at", 0)


def can_afford(raw: dict[str, Any], cost: int) -> bool:
    """py:engine/economy.py:128-142: free items always, else cost <= spendable."""
    return cost <= 0 or cost <= spendable_dollars(raw)


def round_interest(raw: dict[str, Any], rental_paid: bool) -> int:
    """The interest part of 42404f6's `calculate_round_earnings` (py:engine/economy.py:268-276) on a round_eval state:
    interest_amount x min(money // 5, interest_cap // 5) when money >= 5 and no `no_interest` modifier.

    `money` is the money before the payout less the rentals. 42404f6 charges rentals inside the earnings
    (`effective_money = money - rental_cost`, non-debuffed rental jokers, py:economy.py:210-211), so a transferred
    42404f6 state (`rental_paid=False`) still holds them; Rust charges them at the round end (`calculate_rental`,
    round.rs:30, 158-162; no debuff test) and computes interest on `dollars` (round.rs:349-351), so a native Rust
    round_eval state is `rental_paid=True`. White Stake has no rental jokers (no `enable_rentals_in_shop`)."""
    money = raw.get("dollars", 0)
    if not rental_paid:
        money -= sum(int(raw.get("rental_rate", 3)) for j in raw.get("jokers") or [] if not j.debuff and j.rental)
    if money < 5 or (raw.get("modifiers") or {}).get("no_interest"):
        return 0
    return int(raw.get("interest_amount", 1)) * int(min(money // 5, raw.get("interest_cap", 25) // 5))


# ------------------------------------------------------------------------------------------------ data tables
def booster_config(key: str) -> dict[str, Any]:
    """42404f6's `BOOSTERS[key].config` (centers.json `config`)."""
    return dict(_centers()[key]["config"])


def tarot_keys() -> list[str]:
    """deck_value.tarot_keys: sorted(TAROTS)."""
    return sorted(k for k, v in _centers().items() if v.get("set") == "Tarot")


def target_spec(key: str) -> tuple[int, int, bool]:
    """(min, max, needs) from 0.2.3's `get_consumable_target_spec(key)` (rs:env/consumable_targets.py:111-151)."""
    from jackdaw.env.consumable_targets import get_consumable_target_spec
    s = get_consumable_target_spec(key)
    return int(s.min_targets), int(s.max_targets), bool(s.needs_card_targets)


def target_size(key: str) -> tuple[int, bool]:
    """deck_value.target_size: (max(hi, lo, 1) if the consumable needs targets else 0, needs)."""
    lo, hi, needs = target_spec(key)
    return (max(hi, lo, 1) if needs else 0), bool(needs)


# ------------------------------------------------------------------------------------------------ the adapter
class ShopSnapshot:
    """One `to_dict()` of a game (or a snapshot dict) and its 42404f6-shaped view `raw` (module docstring)."""

    def __init__(self, game: Game | dict[str, Any]) -> None:
        self.d = game if isinstance(game, dict) else game.to_dict()
        self._raw: dict[str, Any] | None = None

    @property
    def raw(self) -> dict[str, Any]:
        if self._raw is None:
            d = self.d
            raw: dict[str, Any] = {k: v for k, v in d["game"].items()}
            raw["probabilities"] = {"normal": d["game"]["probabilities_normal"]}
            for py, sn in AREAS:
                raw[py] = [card(c) for c in d["areas"][sn]]
            for k in ("round_resets", "current_round", "modifiers", "starting_params", "blind", "rng", "run", "tags",
                      "pack", "round_bonus"):
                raw[k] = d.get(k)
            raw["hand_levels"] = HandLevels(d["hands"])
            raw["phase"] = d["phase"]
            self._raw = raw
        return self._raw

    def where(self, sort_id: int) -> tuple[str, int] | None:
        """(42404f6 area name, index) of the card with `sort_id`, or None."""
        for py, sn in AREAS:
            i = find(self.d["areas"][sn], sort_id)
            if i is not None:
                return py, i
        return None


_memo: dict[str, Any] = {"cache": None, "state": None, "snap": None}


def snapshot_of(cache: Any) -> ShopSnapshot:
    """The decision's one snapshot read through a `StateCache` (balatro_wrappers.py:112): memoised on the identity of
    `cache.state`, the object `StateCache.invalidate()` drops at every reset and step (the memo holds a reference, so
    the identity cannot be reused while it is cached)."""
    st = cache.state
    if _memo["cache"] is cache and _memo["state"] is st:
        return _memo["snap"]
    snap = ShopSnapshot(cache.game.to_dict())
    _memo.update(cache=cache, state=st, snap=snap)
    return snap


class SeenJokers:
    """`ShopController._seen` keyed by sort_id (module docstring): `offer(card)` on each offered joker, `refresh(snap)`
    on every decision's snapshot, `cards(exclude)` = the seen jokers in offer order, held ones excluded."""

    AREAS = ("jokers", "shop_jokers", "pack_cards")

    def __init__(self, leave_rule: bool = True) -> None:
        self._order: list[int] = []
        self._last: dict[int, rv.RsCard] = {}
        self._held: set[int] = set()         # seen jokers in the jokers area at the last refresh
        self._pre: list[dict[str, Any]] = []  # every joker dict at the last refresh (the next step's pre-step board)
        self.leave_rule = leave_rule         # False: tests' control only

    def offer(self, c: rv.RsCard) -> None:
        if c.sort_id not in self._last:
            self._order.append(c.sort_id)
            self._last[c.sort_id] = c

    # Seen jokers destroyed in a step that also changed them (Sol r1, stage3_sol.md point 1). 0.2.3 returns no dict of a
    # destroyed joker, so the held value is the pre-step one; these rules replay 42404f6's same-step changes on it.
    # Every 42404f6 self-destroying joker tests before it decrements and the removing call changes nothing (Seltzer
    # jokers.py:955-972, Ice Cream 1582-1599, Popcorn 1602-1618, Ramen 2571-2583, Turtle Bean 2618-2640; Gros Michel,
    # Cavendish 2220-2258 and Mr. Bones 2595-2605 only roll or save), so the pre-step value is 42404f6's except where
    # the same step ran the handler more than once or ran another of its changes first:
    # - Ramen, Discard of n cards: the discard handler per card (x_mult -= extra while x_mult - extra > 1); the same on a
    #   PlayHand against an active The Hook, whose forced discard runs that handler per hooked card before scoring
    #   (game.py:3306-3340 -> `_fire_discard_effects(hook=True)` 3232-3295; Lua blind.lua:482, state_events.lua:379-410);
    #   n = the cards the engine hooked (`hook_discards`);
    # - blind select: 42404f6 runs every `setting_blind` handler before it applies any destruction (game.py:2303-2360;
    #   `getting_sliced` is never set), so a destroyed Madness took +extra x_mult on a non-boss blind
    #   (jokers.py:1857-1866) and a destroyed Ceremonial Dagger took +2x its right neighbour's sell cost
    #   (jokers.py:1930-1955; the neighbour not eternal). Debuffed jokers run no handler.
    # The full sweep (every removal site, action type and boss blind): notes_4567 section 7.
    PLAY, DISCARD, SELECT_BLIND = 0, 1, 2  # jackdaw.env.action_space.ActionType
    HOOK_PROBE_X = 1000.0                  # the clone's Ramen x_mult: no hook count can eat it

    def holds_seen_ramen(self) -> bool:
        return any(self._last[s].source.get("center") == "j_ramen" for s in self._held
                   if isinstance(self._last[s].source, dict))

    def hook_discards(self, game: Any, fa: Any) -> int:
        """Cards The Hook discards on the PlayHand `fa` about to be stepped on `game` (0 when the blind is not an active
        Hook or no seen Ramen is held). Read from the engine's own post-step state, not a re-roll: a clone of the game
        (snapshot round trip, RNG included) whose held seen Ramen hold x_mult HOOK_PROBE_X steps the same engine action;
        Ramen's discard handler runs once per hooked card (Rust, as Lua: test, then decrement) and cannot eat it, so the
        hooked count is the clone's decrement over `extra`. The Hook draws its cards in `press_play` before scoring
        (blind.lua:482), so Ramen's value cannot change which cards it takes. The live areas cannot give the count:
        a play that ends the round returns every card to the deck in the same step."""
        b = game.blind
        if b.key != "bl_hook" or b.disabled or not self.holds_seen_ramen():
            return 0
        from jackdaw.core import Game
        from jackdaw.env.rust_env import factored_to_engine_action
        d = game.to_dict()
        probe = [j for j in d["areas"]["jokers"] if j["center"] == "j_ramen" and int(j["sort_id"]) in self._held]
        for j in probe:
            j["ability"]["x_mult"] = self.HOOK_PROBE_X
        gc = Game.from_dict(d)
        gc.step(factored_to_engine_action(fa, gc))
        after = {int(j["sort_id"]): j for j in gc.to_dict()["areas"]["jokers"]}
        j = probe[0]
        x = after[int(j["sort_id"])]["ability"]["x_mult"]
        return int(round((self.HOOK_PROBE_X - x) / float(j["ability"]["extra"])))

    def _removal_value(self, c: rv.RsCard, step: tuple[int, int] | None, game: Any, snap: Any) -> rv.RsCard:
        if step is None or not isinstance(c.source, dict) or c.source.get("debuff"):
            return c
        kind, n = step
        d = c.source
        ab = dict(d.get("ability") or {})
        if kind in (self.DISCARD, self.PLAY) and d["center"] == "j_ramen":     # PLAY: n = the hooked cards
            x, loss = ab.get("x_mult", 2), ab.get("extra", 0.01)
            for _ in range(int(n)):
                if x - loss <= 1:
                    break
                x = x - loss
            ab["x_mult"] = x
        elif kind == self.SELECT_BLIND and d["center"] == "j_madness":
            boss = bool(snap.d["blind"].get("boss")) if snap is not None else bool(game.blind.boss)
            if boss:
                return c
            ab["x_mult"] = ab.get("x_mult", 1) + ab.get("extra", 0.5)
        elif kind == self.SELECT_BLIND and d["center"] == "j_ceremonial":
            i = find(self._pre, c.sort_id)
            if i is None or i + 1 >= len(self._pre) or (self._pre[i + 1].get("stickers") or {}).get("eternal"):
                return c
            ab["mult"] = ab.get("mult", 0) + self._pre[i + 1]["costs"]["sell_cost"] * 2
        else:
            return c
        return card(dict(d, ability=ab))

    def _left(self, sids: Iterable[int], step: tuple[int, int] | None = None, game: Any = None,
              snap: Any = None) -> None:
        """Seen jokers that were held and left the game (sold, or destroyed in play): 42404f6's `remove_from_deck`
        clears `added_to_deck` on the live object (notes_4567 open point 4: C/s790324, C/s790330, Gros Michel); a joker
        the same step changed before destroying it gets 42404f6's value at removal (`_removal_value`)."""
        for sid in sids:
            if self.leave_rule:
                self._last[sid] = self._removal_value(self._last[sid], step, game, snap)
            c = self._last[sid]
            if self.leave_rule and c.added_to_deck:
                self._last[sid] = dataclasses.replace(c, added_to_deck=False,
                                                      source=dict(c.source, added_to_deck=False))
        self._held -= set(sids)

    def refresh(self, snap: ShopSnapshot, step: tuple[int, int] | None = None) -> None:
        """Every decision's snapshot: each seen card's current dict wherever its sort_id now is. `step` = (action type,
        cards) of the step that led here, None when unknown (transferred states)."""
        found = set()
        for a in self.AREAS:
            for d in snap.d["areas"][a]:
                sid = int(d["sort_id"])
                if sid in self._last:
                    self._last[sid] = card(d)
                    found.add(sid)
        self._left(self._held - found, step, snap=snap)
        self._held = {int(d["sort_id"]) for d in snap.d["areas"]["jokers"] if int(d["sort_id"]) in self._last}
        self._pre = list(snap.d["areas"]["jokers"])

    def refresh_held(self, joker_dicts: list[dict[str, Any]], step: tuple[int, int] | None = None,
                     game: Any = None) -> None:
        """Every step in native play (hand play included), from the jokers view (`Game._g.view("jokers")`): the held
        seen jokers' current dicts, so a joker destroyed in play keeps its state up to the step before its removal, as
        42404f6's live object does (the jokers that are eaten test before they decrement, as Lua), plus the same-step
        changes `_removal_value` replays from `step` = (action type, cards) of the step just taken; `game` the live
        game (the selected blind). Cheap when no seen joker is held: the caller skips the view (`holds_seen`)."""
        now = {int(d["sort_id"]): d for d in joker_dicts}
        for sid in [s for s in self._held if s in now]:
            self._last[sid] = card(now[sid])
        self._left(self._held - set(now), step, game=game)
        self._held |= {s for s in now if s in self._last}
        self._pre = list(joker_dicts)

    @property
    def holds_seen(self) -> bool:
        return bool(self._held)

    def get(self, sort_id: int) -> rv.RsCard | None:
        return self._last.get(int(sort_id))

    def cards(self, exclude: Iterable[int] = ()) -> list[rv.RsCard]:
        ex = {int(x) for x in exclude}
        return [self._last[s] for s in self._order if s not in ex]

    def __len__(self) -> int:
        return len(self._order)


# ------------------------------------------------------------------------------------------------ _passives (step 3)
class PassivesError(RuntimeError):
    """The throwaway step failed and the caller asked for no fallback."""


FALLBACKS: Counter = Counter()      # times the fallback fired, by (add, center); 42404f6's fired for no card (s0 (iii))


def _snapshot_dict(snap: Any) -> dict[str, Any]:
    if isinstance(snap, ShopSnapshot):
        return snap.d
    if isinstance(snap, Game):
        return snap.to_dict()
    return snap


def _card_dict(c: Any) -> dict[str, Any]:
    return c.source if isinstance(c, rv.RsCard) else c


def _throwaway(d: dict[str, Any], hand_size: int | None) -> dict[str, Any]:
    """A shallow copy of snapshot `d` with fresh `game`, `areas` and `sim` sections: phase shop, no pack, dollars high,
    joker slots raised (the Stage 0 (iii) route); the caller's dict is never written."""
    t = dict(d)
    t["phase"], t["pack"] = "shop", None
    t["game"] = dict(d["game"], dollars=10 ** 6, joker_slots=len(d["areas"]["jokers"]) + 6)
    if hand_size is not None:
        t["game"]["hand_size"] = int(hand_size)
    t["areas"] = dict(d["areas"], pack_cards=[])
    t["sim"] = dict(d["sim"])
    return t


def passives(snap: Any, c: Any, add: bool, hand_size: int | None = None, *, fallback: bool = True,
             _keep_flag: bool = False, _keep_eternal: bool = False, _report: bool = False, _sell_copy: bool = False):
    """scripted_shop._passives (ss:124-136) on Rust: (hand size, {"normal": probabilities}) after adding the candidate
    `c` (add=True: a snapshot card dict or RsCard placed alone in the throwaway's shop and bought) or removing the held
    joker `c` (add=False: found in `jokers` by sort_id, Eternal stripped on the throwaway, sold in place). `hand_size`
    is the caller's override (42404f6 passes `{**raw, "hand_size": ...}` from `_size_of`, `add_parts`, `crosses`).
    On a failed step the result is 42404f6's fallback (the input's hand size and probabilities), counted in FALLBACKS.
    The underscored arguments are test controls (tests/test_rs_shop_passives.py) and a report of the sale."""
    d = _snapshot_dict(snap)
    t = _throwaway(d, hand_size)
    cd = _card_dict(c)
    if add:
        x = copy.deepcopy(cd)
        if not _keep_flag:
            x["added_to_deck"] = False       # the throwaway copy is a fresh shop card: Rust's BuyCard skips a flagged one
        x["sort_id"] = t["sim"]["next_sort_id"]
        t["sim"]["next_sort_id"] += 1
        t["areas"]["shop_jokers"] = [x]
        action = ["BuyCard", 0]
    else:
        jokers = list(t["areas"]["jokers"])
        i = find(jokers, cd["sort_id"])
        if i is None:
            raise ValueError(f"joker {cd['sort_id']} ({cd.get('center')}) is not held")
        j = dict(jokers[i], stickers=dict(jokers[i]["stickers"]))
        if not _keep_eternal:
            j["stickers"]["eternal"] = False
        jokers[i] = j
        if _sell_copy:                       # control: a second copy appended and sold instead of the held joker
            j2 = dict(j, sort_id=t["sim"]["next_sort_id"])
            t["sim"]["next_sort_id"] += 1
            jokers.append(j2)
            i = len(jokers) - 1
        t["areas"]["jokers"] = jokers
        action = ["SellCard", "jokers", i]
    try:
        g = Game.from_dict(t)
        g.step(action)
        out = g.to_dict()
    except Exception as e:  # noqa: BLE001 (42404f6's fallback: value the card without its passive)
        if not fallback:
            raise PassivesError(f"{action} on {cd.get('center')}: {e}") from e
        FALLBACKS[(bool(add), cd.get("center"))] += 1
        res = (int(t["game"]["hand_size"]), {"normal": d["game"]["probabilities_normal"]})
        return (*res, {"fallback": True}) if _report else res
    res = (int(out["game"]["hand_size"]), {"normal": out["game"]["probabilities_normal"]})
    if _report:
        left = [x["sort_id"] for x in out["areas"]["jokers"]]
        sold = None if add else next((s for s in (x["sort_id"] for x in t["areas"]["jokers"]) if s not in left), None)
        return (*res, {"sold": sold, "left": left})
    return res


def size_of(snap: Any, keep: Iterable[int], hand_size: int | None = None) -> int:
    """Valuation._size_of (ss:308-315): the hand size of the sub-board `keep` (sort_ids of held jokers): the live size
    with each other held joker's passive removed in turn, each removal on the size the previous one gave."""
    d = _snapshot_dict(snap)
    keep = {int(s) for s in keep}
    size = int(d["game"]["hand_size"]) if hand_size is None else int(hand_size)
    for j in d["areas"]["jokers"]:
        if int(j["sort_id"]) not in keep:
            size = passives(d, j, add=False, hand_size=size)[0]
    return size
