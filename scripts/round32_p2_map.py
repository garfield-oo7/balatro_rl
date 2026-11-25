"""Round 32 Phase 2 reconstruction map: a shop decision state rebuilt from its public part only.

`rebuild(public, descriptor, draw_seed)` is the frozen map of `notes/decisions/rust_port/round32/phase2_map.md`
(amendment A3 v3 items 1, 2, 4, 5 and 6; A4 v3 items 6 and 9; A5 v3). It reads only its three arguments: the expanded
public record (`round32_capture.split(snapshot)[0]`), the control descriptor (A4 item 9, exact-key allowlist) and the
analysis draw `round32-p2-<BANK>:<draw>`. Every snapshot path it sets comes from a public path, a formula over public
paths, a fixed fresh-run default, or a draw from the analysis seed; the map file names each one.

`EXACT_FIELDS` is the frozen exact list (A3 item 1): the checker (`round32_p2_check.scorable`) compares these paths of
the rebuilt state with the captured hidden part. It equals the map file's `exact-fields` block.

Refusals: `Unsupported(reason)` for a state outside the shop shape (a pack opened from a shop or by a tag, an owned
voucher); `Unscorable(reason)` for private history (A3 item 2 as amended by A5) or a failed import check;
`Malformed(ValueError)` for an unknown or missing key at any level of `public` or `descriptor`, a reference that
does not match exactly one public card, an action whose entity or targets are not in the areas its type acts on, or
RR78 visit facts outside their domain (`round32_rr_bare.decision_failure`, the kind's reroll count, the trade legs'
areas). Each carries its reason as `args[0]`.

The recorded first action must be exactly one legal engine action of the rebuilt state (A3 item 6, code review r1 M1):
its type, its entity resolved by `round32_capture.describe`'s area convention (`ENTITY_AREAS`) and its hand targets
build one `jackdaw.engine.actions` value, which must be among `legal_actions()` or, for a targeted selection the table
lists with default targets, pass the engine's own `Game.check`. The candidate's legality is the arm's (stage 2).
"""
from __future__ import annotations

import copy
import dataclasses
import hashlib
import inspect
import re
from dataclasses import dataclass
from typing import Any

import round32_capture as rc
import round32_rr_bare as rb
import round32_rules as rules

EXACT_FIELDS = [
    "game/hand_size", "game/joker_slots", "game/consumable_slots", "game/bankrupt_at", "game/interest_amount",
    "game/probabilities_normal", "game/round", "game/hands_played", "game/first_shop_buffoon",
    "game/discount_percent", "game/base_reroll_cost", "game/starting_deck_size", "game/shop_joker_max",
    "current_round/voucher", "current_round/reroll_cost_increase", "current_round/most_played_poker_hand",
    "round_resets/hands", "round_resets/discards", "round_resets/blind_ante", "round_resets/reroll_cost",
    "round_resets/temp_handsize", "round_resets/temp_reroll_cost", "round_resets/boss_rerolled",
]
POST_BOSS_ONLY = ("current_round/most_played_poker_hand",)

PRIVATE_JOKERS = ("j_fortune_teller", "j_satellite")
FOOL = "c_fool"
FOOL_USES = ("UseConsumable", "BuyAndUse", "PickPackCard")
DRAW_SEED = re.compile(r"round32-p2-[A-Z]+:(0|[1-9][0-9]*)")
AREA_ORDER = ("jokers", "consumables", "shop_jokers", "shop_booster", "shop_vouchers", "pack_cards", "hand")
POOL_AREAS = ("jokers", "consumables", "shop_jokers", "shop_booster", "shop_vouchers", "pack_cards")
POOL_SETS = ("Joker", "Tarot", "Planet", "Spectral", "Voucher")
SUITS = ("Spades", "Hearts", "Clubs", "Diamonds")                    # jd:round.rs:304 (reset_ancient_card)
PAIRS_ORDER = ("Flush House", "Full House", "Flush", "Pair", "High Card", "Straight Flush", "Straight", "Two Pair",
               "Flush Five", "Five of a Kind", "Three of a Kind", "Four of a Kind")   # jd:hand_eval.rs:67-80
TARGETS = ("idol_card", "mail_card", "ancient_card", "castle_card")   # A3 item 4's processing order
SHAPES, KINDS = ("shop", "pack_shop", "pack_tag"), ("a", "b", "c")
# `round32_capture.describe`'s convention: the areas an action type's entity indexes (SellCard: its `area` field).
ENTITY_AREAS = {"SellCard": ("jokers", "consumables"), "BuyCard": ("shop_jokers",), "BuyAndUse": ("shop_jokers",),
                "UseConsumable": ("consumables",), "RedeemVoucher": ("shop_vouchers",), "OpenBooster": ("shop_booster",),
                "PickPackCard": ("pack_cards",), "SwapJokersLeft": ("jokers",), "SwapJokersRight": ("jokers",),
                "SwapHandLeft": ("hand",), "SwapHandRight": ("hand",)}
TARGET_FIELDS = {"BuyAndUse": "target_indices", "UseConsumable": "target_indices", "PickPackCard": "target_indices",
                 "PlayHand": "card_indices", "Discard": "card_indices"}     # hand targets, by position in `hand`
RR78_LEG_AREAS = {"sell_sid": "jokers", "buy_sid": "shop_jokers"}        # a trade sells off the board, buys the shelf
DESCRIPTOR_KEYS = ("token", "shape", "kind", "visit", "rule", "candidate", "first_action", "rr78")
ACTION_KEYS = ("type", "entity_sid", "target_sids")
RR78_KEYS = ("rerolls", "next", "sell_sid", "buy_sid")
REQUIRED_PUBLIC = tuple(rc._key(p) for p in rc.PUBLIC_ALLOWLIST)
ALWAYS_APPROXIMATED = (
    "deck order: canonical ids permuted by the analysis draw <seed>:deck (A3 item 6)",
    "rng: fresh streams under run seed <seed>:run (A3 item 6)",
    "consumeable_usage empty, game.last_tarot_planet unset (A3 item 2)",
    "sets.pool_flags empty (plan 6.1)",
    "sets.bosses_used, game.orbital_choices: fresh-run defaults",
    "game.unused_discards, game.last_hand_played, current_round.hands_played: fresh-run defaults (A3 item 6)",
    "game.skips, game.ecto_minus, sim.tag_history, sim.hand_last_poll_size: fresh-run defaults",
)


class Unsupported(Exception):
    """A state outside the shop shape the map supports (A3 item 5)."""


class Unscorable(Exception):
    """A state the map refuses on its merits: "private history" (A3 item 2, A5) or "reconstruction gap"."""


class Malformed(ValueError):
    """An unknown or missing key in `public` or `descriptor`, or a reference without exactly one public match.
    `fields` names the missing inputs (the checker's readout)."""

    def __init__(self, message: str, fields=()) -> None:
        super().__init__(message)
        self.fields = list(fields)


@dataclass(frozen=True)
class Rebuilt:
    game: Any                     # jackdaw.core.game.Game
    ids: dict                     # captured sort_id -> canonical sort_id
    approximations: list          # the declared approximations that applied
    descriptor: dict              # the descriptor with every sort id rebound to its canonical id


# ------------------------------------------------------------------------------------------------ analysis draws
def stream(seed: str):
    """The frozen analysis generator: the n-th draw is SHA-256(`<seed>#<n>`) read as a big-endian 256-bit integer."""
    n = 0
    while True:
        yield int.from_bytes(hashlib.sha256(f"{seed}#{n}".encode()).digest(), "big")
        n += 1


def permute(items: list, seed: str) -> list:
    """Fisher-Yates over `items` from the last position down: position i swaps with draw mod (i + 1)."""
    out, draws = list(items), stream(seed)
    for i in range(len(out) - 1, 0, -1):
        j = next(draws) % (i + 1)
        out[i], out[j] = out[j], out[i]
    return out


def card_text(c: dict) -> str:
    """Canonical public card text with the sort id removed (A3 item 6)."""
    return rc.canon({k: v for k, v in c.items() if k != "sort_id"})


def preview_deck(deck: list, draw_seed: str, t: int) -> list:
    """A4 item 6's preview copy of the unseen deck at hand decision t: the deck as a public multiset (sorted by
    `card_text`, ties by sort id), permuted from `<draw seed>/P<t>`. The preview game's run and RNG seed is the same
    string."""
    canon = sorted(deck, key=lambda c: (card_text(c), int(c["sort_id"])))
    return permute(canon, f"{draw_seed}/P{int(t)}")


# ------------------------------------------------------------------------------------------------ input allowlists
def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _keys(v: Any, keys: tuple, where: str, optional: tuple = ()) -> None:
    if not isinstance(v, dict):
        raise Malformed(f"descriptor {where}: not an object")
    if extra := sorted(set(v) - set(keys) - set(optional)):
        raise Malformed(f"descriptor {where}: unknown key {extra[0]!r} (keys {extra})")
    if missing := [k for k in keys if k not in v]:
        raise Malformed(f"descriptor {where}: required key {missing[0]!r} is missing (keys {missing})",
                        [f"descriptor/{k}" if where == "top level" else f"descriptor/{where}/{k}" for k in missing])


def _action(v: Any, where: str) -> None:
    _keys(v, ACTION_KEYS, where)
    if v["type"] not in ACTIONS:
        raise Malformed(f"descriptor {where}.type: {v['type']!r} is not a jackdaw.engine.actions class")
    if not (v["entity_sid"] is None or _int(v["entity_sid"])):
        raise Malformed(f"descriptor {where}.entity_sid: not an int or null")
    if not (isinstance(v["target_sids"], list) and all(_int(x) for x in v["target_sids"])):
        raise Malformed(f"descriptor {where}.target_sids: not a list of ints")


def check_descriptor(desc: Any) -> None:
    """A4 item 9's descriptor, exact keys at every level ("cells" optional); refuses anything else."""
    _keys(desc, DESCRIPTOR_KEYS, "top level", optional=("cells",))
    if not isinstance(desc["token"], str) or desc["shape"] not in SHAPES or desc["kind"] not in KINDS:
        raise Malformed("descriptor token, shape or kind: malformed")
    if not _int(desc["visit"]) or desc["visit"] < 1:
        raise Malformed("descriptor visit: not a positive int")
    if not (desc["rule"] is None or isinstance(desc["rule"], str)):
        raise Malformed("descriptor rule: not a string or null")
    _action(desc["first_action"], "first_action")
    if desc["candidate"] is not None:
        _action(desc["candidate"], "candidate")
    if "cells" in desc and not (isinstance(desc["cells"], list) and all(isinstance(x, str) for x in desc["cells"])):
        raise Malformed("descriptor cells: not a list of strings")
    r = desc["rr78"]
    if r is None:
        if desc["kind"] == "b":
            raise Malformed("descriptor rr78: a kind (b) point carries its RR78 visit facts", ["descriptor/rr78"])
        return
    _keys(r, RR78_KEYS, "rr78")
    if why := rb.count_failure(r["rerolls"]) or rb.decision_failure({k: r[k] for k in rb.DECISION_KEYS}):
        raise Malformed(f"descriptor rr78: {why}")
    if desc["kind"] == "c" or (desc["kind"] == "a") != (r["rerolls"] == 0):
        raise Malformed(f"descriptor rr78: reroll count {r['rerolls']} at a kind ({desc['kind']}) point (an exit is "
                        "count 0, a post-reroll point 1 or more, kind (c) has none)")


def _diff(v: dict, req, opt, where: str) -> list[str]:
    out = [f"{where}: unknown key {k!r}" for k in v if k not in req and k not in opt]
    return out + [f"{where}: required key {k!r} is missing" for k in req if k not in v]


def key_failures(v: Any, shape: Any, where: str) -> list[str]:
    """Every unknown or missing key of `v` against a `round32_capture.PUBLIC_SHAPES` shape, each named (the schema's
    own messages do not name a key inside a one-of shape or a card's `ability.extra`)."""
    kind = shape[0] if isinstance(shape, tuple) else shape
    if kind == "one":
        alt = next((a for a in shape[1] if isinstance(v, dict) and (a == "edition" or isinstance(a, tuple)
                                                                    and a[0] in ("dict", "card"))), None)
        return [] if alt is None else key_failures(v, alt, where)
    if kind == "list" and isinstance(v, list):
        return [x for i, c in enumerate(v) for x in key_failures(c, shape[1], f"{where}[{i}]")]
    if not isinstance(v, dict):
        return []
    if kind == "edition":
        return _diff(v, ("type", v.get("type")), ("chips", "mult", "x_mult"), where)
    if kind == "card":
        out = key_failures(v, shape[1], where)
        want, got = rc.center_extras().get(v.get("center")), (v.get("ability") or {}).get("extra")
        if isinstance(want, dict) and isinstance(got, dict):
            out += _diff(got, tuple(want), (), f"{where}.ability.extra")
        return out
    if kind == "dict":
        _, req, opt = shape
        out = _diff(v, tuple(req), tuple(opt), where)
        return out + [x for k, c in v.items() if k in req or k in opt
                      for x in key_failures(c, req.get(k, opt.get(k)), f"{where}.{k}")]
    return []


def check_public(public: Any) -> None:
    """The frozen public schema (`round32_capture.public_schema_failures`), every allowlisted path present, and a
    held per-round target present (A3 item 4: an unavailable held target fails reconstruction)."""
    if not isinstance(public, dict):
        raise Malformed("public: not an object")
    held = _held(public)
    need = list(REQUIRED_PUBLIC) + [f"current_round/{f}" for f, j in rc.ROUND_TARGETS.items() if j in held]
    if missing := [k for k in need if k not in public]:
        raise Malformed(f"public: required path {missing[0]!r} is missing (paths {missing})", missing)
    if bad := rc.public_schema_failures(public):
        named = [x for k in public if k in rc.PUBLIC_SHAPES for x in key_failures(public[k], rc.PUBLIC_SHAPES[k], k)]
        raise Malformed("public: " + "; ".join(named + bad))


def _held(public: dict) -> set[str]:
    jk = public.get("areas/jokers")
    return {str(c.get("center")) for c in jk if isinstance(c, dict)} if isinstance(jk, list) else set()


# ------------------------------------------------------------------------------------------------ derivations
def post_boss(public: dict) -> bool:
    """The shop immediately after a Boss: the next blind is a Small blind of an ante above 1."""
    _, cell = rc.next_blind_of({"round_resets": {"ante": public["round_resets/ante"],
                                                 "blind_states": public["round_resets/blind_states"]}})
    return bool(cell) and cell.endswith("_Small") and int(public["round_resets/ante"]) > 1


def most_played(hands: dict) -> str:
    """The Boss-end rule (jd:round.rs:44-54): over PAIRS_ORDER, a count at or above the best so far replaces it."""
    best, n = "High Card", -1.0
    for h in PAIRS_ORDER:
        if float(hands[h]["played"]) >= n:
            best, n = h, float(hands[h]["played"])
    return best


def _num(c: dict, key: str) -> float:
    e = (c.get("ability") or {}).get("extra")
    return float(e.get(key, 0)) if isinstance(e, dict) else 0.0


def _negative(c: dict) -> bool:
    return (c.get("edition") or {}).get("type") == "negative"


def _derive(d: dict, public: dict, fresh: dict) -> None:
    """The game-level parameters (A3 items 1, 5 and 6), from the public part and the fresh-run defaults."""
    g, rr, cr = d["game"], d["round_resets"], d["current_round"]
    added = [c for a in ("jokers", "consumables") for c in public[f"areas/{a}"] if c["added_to_deck"]]
    by = lambda key: [c for c in added if c["center"] == key]                     # noqa: E731
    nb, _ = rc.next_blind_of({"round_resets": {"ante": public["round_resets/ante"],
                                               "blind_states": public["round_resets/blind_states"]}})
    if nb is None:
        raise Unscorable("reconstruction gap")
    g["round"] = nb - 1
    g["first_shop_buffoon"] = True
    g["hands_played"] = sum(float(h["played"]) for h in public["hands"].values())
    g["hand_size"] = (fresh["game"]["hand_size"] + sum(float(c["ability"]["h_size"]) for c in added)
                      + sum(_num(c, "h_size") for c in by("j_turtle_bean") + by("j_troubadour"))
                      - sum(_num(c, "h_size") for c in by("j_stuntman")))
    g["joker_slots"] = fresh["game"]["joker_slots"] + sum(map(_negative, public["areas/jokers"]))
    g["consumable_slots"] = fresh["game"]["consumable_slots"] + sum(map(_negative, public["areas/consumables"]))
    g["bankrupt_at"] = fresh["game"]["bankrupt_at"] - sum(float(c["ability"]["extra"]) for c in by("j_credit_card"))
    g["interest_amount"] = fresh["game"]["interest_amount"] + sum(float(c["ability"]["extra"])
                                                                  for c in by("j_to_the_moon"))
    g["probabilities_normal"] = fresh["game"]["probabilities_normal"] * 2.0 ** len(by("j_oops"))
    rr["hands"] = fresh["round_resets"]["hands"] + sum(_num(c, "h_plays") for c in by("j_troubadour"))
    rr["discards"] = fresh["round_resets"]["discards"] + sum(max(0.0, float(c["ability"]["d_size"])) for c in added)
    rr["blind_ante"] = public["round_resets/ante"]
    vouchers = public["areas/shop_vouchers"]
    cr["voucher"] = vouchers[0]["center"] if vouchers else None
    base = rr["temp_reroll_cost"] if rr["temp_reroll_cost"] is not None else rr["reroll_cost"]
    free = int(public["current_round/free_rerolls"]) > 0
    cr["reroll_cost_increase"] = 0 if free else int(public["current_round/reroll_cost"]) - int(base)
    cr["most_played_poker_hand"] = most_played(public["hands"])
    d["sets"]["used_jokers"] = sorted({c["center"] for a in POOL_AREAS for c in public[f"areas/{a}"]
                                       if rules.card_set(c["center"]) in POOL_SETS})


def _targets(d: dict, public: dict, pool: list, draw_seed: str) -> list[str]:
    """A3 item 4: a held target keeps its public value; each absent one is drawn once from `<seed>:targets`, in
    TARGETS order, a card sampled uniformly from the non-Stone playing-card pool in canonical sort_id order (with
    replacement), Ancient Joker's suit uniformly from SUITS. Empty pool: the engine's fallbacks (jd:run.rs:146-149)."""
    cr, draws, out = d["current_round"], stream(f"{draw_seed}:targets"), []
    cards = [c for c in pool if c["center"] != "m_stone" and c.get("base")]
    for field in TARGETS:
        key = f"current_round/{field}"
        if key in public:
            cr[field] = copy.deepcopy(public[key])
            continue
        out.append(f"target drawn: current_round.{field} from <seed>:targets (A3 item 4)")
        if field == "ancient_card":
            cr[field] = {"suit": SUITS[next(draws) % 4]}
            out.append("current_round.ancient_card: uniform over four suits, prior suit not excluded (A3 item 4)")
            continue
        b = cards[next(draws) % len(cards)]["base"] if cards else {"suit": "Spades", "value": "Ace", "id": 14}
        cr[field] = {"idol_card": {"suit": b["suit"], "rank": b["value"], "id": int(b["id"])},
                     "mail_card": {"rank": b["value"], "id": int(b["id"])},
                     "castle_card": {"suit": b["suit"]}}[field]
    return out


# ------------------------------------------------------------------------------------------------ canonical ids
def canonical_ids(public: dict) -> dict[int, int]:
    """A3 item 6: consecutive ids from 1 in AREA_ORDER's displayed order, then deck and discard, each sorted by
    `card_text`, ties by the public artifact's order. Refuses a captured sort id that appears twice."""
    order: list[int] = []
    for a in AREA_ORDER:
        order += [int(c["sort_id"]) for c in public[f"areas/{a}"]]
    for a in ("deck", "discard"):
        cs = public[f"areas/{a}"]
        order += [int(cs[i]["sort_id"]) for i in sorted(range(len(cs)), key=lambda i: (card_text(cs[i]), i))]
    if len(set(order)) != len(order):
        dup = next(s for s in order if order.count(s) > 1)
        raise Malformed(f"public: captured sort_id {dup} matches more than one card")
    return {s: n + 1 for n, s in enumerate(order)}


def _rebind(v: Any, ids: dict) -> Any:
    if isinstance(v, dict):
        return {k: (ids[x] if k == "sort_id" and _int(x) else _rebind(x, ids)) for k, x in v.items()}
    if isinstance(v, list):
        return [_rebind(x, ids) for x in v]
    return v


def _ref(sid, ids: dict, where: str):
    if sid is None:
        return None
    if sid not in ids:
        raise Malformed(f"descriptor {where}: sort_id {sid} matches no public card")
    return ids[sid]


def rebind_descriptor(desc: dict, ids: dict) -> dict:
    out = copy.deepcopy(desc)
    for lvl in ("first_action", "candidate"):
        a = out[lvl]
        if a is not None:
            a["entity_sid"] = _ref(a["entity_sid"], ids, f"{lvl}.entity_sid")
            a["target_sids"] = [_ref(x, ids, f"{lvl}.target_sids") for x in a["target_sids"]]
    if out["rr78"] is not None:
        for f in ("sell_sid", "buy_sid"):
            out["rr78"][f] = _ref(out["rr78"][f], ids, f"rr78.{f}")
    return out


# ------------------------------------------------------------------------------------------------ the rebuild
def _rr78_areas(public: dict, desc: dict) -> None:
    """A trade's legs are a board joker sold for a shelf card (review r1 M2): each leg in its area."""
    r = desc["rr78"]
    for leg, area in RR78_LEG_AREAS.items():
        if r is not None and r[leg] is not None and r[leg] not in {int(c["sort_id"]) for c in public[f"areas/{area}"]}:
            raise Malformed(f"descriptor rr78.{leg}: sort_id {r[leg]} is not in areas/{area}")


def _private_history(public: dict, desc: dict) -> None:
    """A3 item 2 as amended by A5: Fortune Teller or Satellite held, or a recorded first decision (or the rule's
    candidate) that uses The Fool."""
    if _held(public) & set(PRIVATE_JOKERS):
        raise Unscorable("private history")
    centers = {int(c["sort_id"]): c["center"] for k, v in public.items() if k.startswith("areas/") for c in v}
    for a in (desc["first_action"], desc["candidate"]):
        if a is not None and a["type"] in FOOL_USES and centers.get(a["entity_sid"]) == FOOL:
            raise Unscorable("private history")


def _fresh(run_seed: str) -> dict:
    from jackdaw.core.game import Game
    return rc.jsonable(Game.new("b_red", 1, run_seed).to_dict())


def rebuild(public: dict, descriptor: dict, draw_seed: str) -> Rebuilt:
    """The shop state of `public` over a fresh Red Deck run (module docstring; map: phase2_map.md)."""
    from jackdaw.core.game import Game, _from_json
    if not isinstance(draw_seed, str) or not DRAW_SEED.fullmatch(draw_seed):
        raise Malformed(f"draw_seed {draw_seed!r} is not round32-p2-<BANK>:<draw>")
    check_descriptor(descriptor)
    check_public(public)
    public = rc.jsonable(public)
    if descriptor["shape"] != "shop" or public["pack"] is not None:
        where = (public["pack"] or {}).get("return_phase")
        raise Unsupported(f"not a shop anchor (shape {descriptor['shape']}, pack return phase {where})")
    if public["sets/used_vouchers"]:
        raise Unsupported("an owned voucher: the map models no voucher effect")
    _private_history(public, descriptor)
    _rr78_areas(public, descriptor)
    ids = canonical_ids(public)
    desc = rebind_descriptor(descriptor, ids)

    run_seed = f"{draw_seed}:run"
    fresh = _fresh(run_seed)
    d = copy.deepcopy(fresh)
    d["phase"] = "shop"
    d["rng"] = {"seed": run_seed, "hashed_seed": fresh["rng"]["hashed_seed"], "streams": {}}
    pub = _rebind({k: v for k, v in public.items() if not k.startswith("current_round/") or k in
                   ("current_round/reroll_cost", "current_round/free_rerolls")}, ids)
    for key in rc.MULTISET_PATHS:
        k = rc._key(key)
        pub[k] = sorted(pub[k], key=lambda c: c["sort_id"])
    pub["areas/deck"] = permute(pub["areas/deck"], f"{draw_seed}:deck")
    for key, v in pub.items():
        rc._put(d, rc._path(key), copy.deepcopy(v))
    _derive(d, public, fresh)
    pool = sorted(pub["areas/deck"] + pub["areas/hand"] + pub["areas/discard"], key=lambda c: c["sort_id"])
    approximations = list(ALWAYS_APPROXIMATED) + _targets(d, public, pool, draw_seed)
    if not post_boss(public):
        approximations.append("current_round.most_played_poker_hand: Boss-end rule on a shop not right after a Boss "
                              "(A3 item 6; an active Ox blind is unsupported)")
    d["sim"]["next_sort_id"] = max(ids.values(), default=0) + 1
    try:
        game = Game.from_dict(_from_json(d))
    except Exception as e:  # noqa: BLE001 (the engine's import refused the rebuilt snapshot)
        raise Unscorable("reconstruction gap") from e
    _import_check(game, public, ids, desc)
    return Rebuilt(game=game, ids=ids, approximations=approximations, descriptor=desc)


def _import_check(game, public: dict, ids: dict, desc: dict) -> None:
    """A3 item 6: the visible areas split back to the rebound public part, and the recorded first action is exactly
    one legal engine action of the rebuilt state (module docstring)."""
    want = _rebind(public, ids)
    for key in rc.MULTISET_PATHS:
        k = rc._key(key)
        want[k] = sorted(want[k], key=rc.canon)
    d = game.to_dict()
    if rc.canon(rc.split(d)[0]) != rc.canon(want):
        raise Unscorable("reconstruction gap")
    action = engine_action(desc["first_action"], d["areas"], "first_action")
    legal = game.legal_actions()
    selection = TARGET_FIELDS.get(type(action).__name__)
    if any(_same(a, action, selection, True) for a in legal):
        return
    if selection and getattr(action, selection) and game.check(action) is None and \
            any(_same(a, action, selection, False) for a in legal):
        return                        # a selection the table lists once, with default targets (`legal_actions`)
    raise Unscorable("reconstruction gap")


def _same(a, b, selection: str | None, with_targets: bool) -> bool:
    """Same type and entity fields; with `with_targets`, the same hand targets too (the engine decodes an untargeted
    use as None, the descriptor as an empty list)."""
    if type(a) is not type(b):
        return False
    x, y = dataclasses.asdict(a), dataclasses.asdict(b)
    if selection:
        tx, ty = tuple(x.pop(selection) or ()), tuple(y.pop(selection) or ())
        if with_targets and tx != ty:
            return False
    return x == y


def engine_action(a: dict, areas: dict, where: str):
    """The `jackdaw.engine.actions` value of a rebound descriptor action on a state's areas: the entity found in the
    areas its type indexes (`ENTITY_AREAS`), each target in `hand`. Malformed when the entity is missing, spurious or in
    another area, a target is not a hand card, or the type has a field the descriptor cannot carry (SortHand's mode)."""
    import jackdaw.engine.actions as acts
    t, e, targets = a["type"], a["entity_sid"], a["target_sids"]
    where_is = lambda sid, area: [i for i, c in enumerate(areas[area]) if int(c["sort_id"]) == sid]   # noqa: E731
    fields: dict[str, Any] = {}
    homes = ENTITY_AREAS.get(t, ())
    if homes:
        hits = [(area, i) for area in homes for i in where_is(e, area)] if e is not None else []
        if len(hits) != 1:
            raise Malformed(f"descriptor {where}: {t} needs its entity in {'/'.join(homes)} (entity {e})")
        area, i = hits[0]
        index = {"SellCard": "card_index", "BuyCard": "shop_index", "BuyAndUse": "shop_index"}.get(t, "card_index")
        fields.update({"idx": i} if t.startswith("Swap") else {index: i})
        if t == "SellCard":
            fields["area"] = area
    elif e is not None:
        raise Malformed(f"descriptor {where}: {t} carries no entity (entity {e})")
    selection = TARGET_FIELDS.get(t)
    if selection:
        pos = [where_is(x, "hand") for x in targets]
        if any(len(p) != 1 for p in pos) or len(set(targets)) != len(targets):
            raise Malformed(f"descriptor {where}: {t} targets {targets} are not distinct hand cards")
        fields[selection] = tuple(p[0] for p in pos)
    elif targets:
        raise Malformed(f"descriptor {where}: {t} carries no targets (targets {targets})")
    cls = getattr(acts, t)
    if set(f.name for f in dataclasses.fields(cls)) != set(fields):
        raise Malformed(f"descriptor {where}: {t} has fields the descriptor does not carry")
    return cls(**fields)


def _actions() -> tuple[str, ...]:
    import jackdaw.engine.actions as acts
    return tuple(n for n, o in vars(acts).items() if inspect.isclass(o) and o.__module__ == acts.__name__
                 and n != "GamePhase")


ACTIONS = _actions()
