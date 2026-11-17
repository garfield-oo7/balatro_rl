# Stage 2 converter: jackdaw 42404f6 state -> jackdaw.snapshot/1 (Rust 0.2.3 Game.from_dict). Runs in py-42404f6 only.
# Lines up to "42404f6 adaptations" are the pinned Stage 0 prototype (notes/decisions/rust_port/stage0/convert.py,
# sha256 9674e4de6e6c36e4...), unchanged; `convert(gs, hist, off=ALL_MAPPINGS)` returns exactly what the prototype
# returns (tests/parity/check_convert.py). The Stage 2 mappings (stage0/field_audit.md "mappings to add",
# stage0/conv_classes/report.md) are applied after it, in `convert`. Base of the prototype: TylerFlar/jackdaw-balatro
# 0ca1802:tests/parity/py_export.py. Every prototype edit for 42404f6 is marked "42404f6:".
"""Export the Python oracle's game state as a canonical snapshot.

The snapshot format is defined in ``docs/snapshot-schema.md``.  It holds the
*semantic* state of a run: everything that can change what happens next, and
nothing that is Python bookkeeping (scratch keys written before scoring,
write-only statistics, aliases).  ``py_import.import_state`` rebuilds a
playable Python state from it; the round-trip tests prove the snapshot is
complete by stepping both states and comparing.
"""

from __future__ import annotations

import enum
import math
from typing import Any

from jackdaw.engine import card as card_module
from jackdaw.engine.actions import GamePhase
from jackdaw.engine.data.hands import HAND_BASE
from jackdaw.engine.data.prototypes import JOKERS, PLANETS, SPECTRALS, TAGS, TAROTS, VOUCHERS

SCHEMA = "jackdaw.snapshot/1"

# Ability keys that set_ability derives from the center; the center key
# carries them, so they are not part of the snapshot.
DERIVED_ABILITY_KEYS = frozenset({"name", "effect", "set", "order", "consumeable", "type"})

# Python area key -> snapshot area name (Lua CardArea names).
AREAS: tuple[tuple[str, str], ...] = (
    ("deck", "deck"),
    ("hand", "hand"),
    ("discard_pile", "discard"),
    ("played_cards_area", "play"),
    ("jokers", "jokers"),
    ("consumables", "consumables"),
    ("shop_cards", "shop_jokers"),
    ("shop_vouchers", "shop_vouchers"),
    ("shop_boosters", "shop_booster"),
    ("pack_cards", "pack_cards"),
)

#: Lua turns every card in these areas face down each frame (CardArea:align_cards,
#: cardarea.lua:410-430), so their facing carries nothing; the snapshot writes them face up.
FACE_DOWN_AREAS = frozenset({"deck", "discard"})

GAME_SCALARS: tuple[str, ...] = (
    "dollars",
    "chips",
    "round",
    "skips",
    "hands_played",
    "unused_discards",
    "interest_cap",
    "interest_amount",
    "discount_percent",
    "inflation",
    "rental_rate",
    "bankrupt_at",
    "base_reroll_cost",
    "edition_rate",
    "joker_rate",
    "tarot_rate",
    "planet_rate",
    "spectral_rate",
    "playing_card_rate",
    "hand_size",
    "hand_sort",
    "joker_slots",
    "consumable_slots",
    "starting_deck_size",
    "last_tarot_planet",
    "last_hand_played",
    "pack_size",
    "ecto_minus",
    "perishable_rounds",
    "blind_on_deck",
)

ROUND_RESETS_KEYS: tuple[str, ...] = (
    "hands",
    "discards",
    "reroll_cost",
    "temp_reroll_cost",
    "temp_handsize",
    "ante",
    "blind_ante",
    "blind_states",
    "blind_choices",
    "blind_tags",
    "boss_rerolled",
)

CURRENT_ROUND_KEYS: tuple[str, ...] = (
    "hands_left",
    "hands_played",
    "discards_left",
    "discards_used",
    "reroll_cost",
    "reroll_cost_increase",
    "free_rerolls",
    "jokers_purchased",
    "voucher",
    "most_played_poker_hand",
    "idol_card",
    "mail_card",
    "ancient_card",
    "castle_card",
)

# Tag context type -> the awarded_tags flag Python sets once a tag of that
# type has triggered.  ``immediate`` tags trigger when awarded; Double Tags
# (``tag_add``) are removed from the list when they trigger.
_TAG_FIRED_FLAG: dict[str, str | None] = {
    "eval": "eval_fired",
    "new_blind_choice": "nbc_fired",
    "round_start_bonus": "rsb_fired",
    "store_joker_create": "shop_fired",
    "store_joker_modify": "shop_fired",
    "shop_start": "shop_fired",
    "shop_final_pass": "shop_fired",
    "voucher_add": "shop_fired",
    "tag_add": None,
}


def tag_type(key: str) -> str:
    proto = TAGS[key]
    config = proto.config if isinstance(proto.config, dict) else {}
    return str(config.get("type", ""))


def plain(v: Any) -> Any:
    """Convert a Python value into a snapshot tree value."""
    if v is None or isinstance(v, (bool, str)):
        return v
    if isinstance(v, enum.Enum):
        return plain(v.value)
    if isinstance(v, int):
        return v
    if isinstance(v, float):
        return v
    if isinstance(v, dict):
        return {str(plain(k)): plain(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [plain(x) for x in v]
    if isinstance(v, (set, frozenset)):
        return sorted(plain(x) for x in v)
    raise TypeError(f"export: unsupported value {type(v).__qualname__}: {v!r}")


# The centers whose `used_jokers` mark some rule reads: the Joker, Tarot, Planet, Spectral and
# Voucher pools (common_events.lua:1987) and the Soul / Black Hole rolls (2090, 2096). Lua marks
# every created center, playing cards' `c_base` and enhancements included; those marks are
# never read, so the snapshot leaves them out.
_POOL_READ = frozenset(JOKERS) | frozenset(TAROTS) | frozenset(PLANETS) | frozenset(SPECTRALS)
_POOL_READ |= frozenset(VOUCHERS)


def _truthy_keys(d: Any) -> list[str]:
    if not d:
        return []
    if isinstance(d, dict):
        return sorted(str(k) for k, v in d.items() if v)
    return sorted(str(k) for k in d)


# ---------------------------------------------------------------------------
# Cards
# ---------------------------------------------------------------------------


def _per_frame(c: Any, gs: dict[str, Any] | None) -> dict[str, Any]:
    """The ability values ``Card:update`` writes every frame (card.lua:4176-4248).

    The oracle computes them when a joker scores; the snapshot holds Lua's
    stored value.
    """
    if gs is None:
        return {}
    name = c.ability.get("name")
    jokers = gs.get("jokers", []) or []
    if name == "Throwback":
        return {"x_mult": 1 + gs.get("skips", 0) * c.ability.get("extra", 0)}
    if name == "Joker Stencil":
        stencils = sum(1 for j in jokers if j.ability.get("name") == "Joker Stencil")
        return {"x_mult": gs.get("joker_slots", 5) - len(jokers) + stencils}
    if name == "Swashbuckler":
        return {"mult": sum(j.sell_cost for j in jokers if j is not c)}
    return {}


def export_ability(c: Any, gs: dict[str, Any] | None = None) -> dict[str, Any]:
    out = {k: plain(v) for k, v in c.ability.items() if k not in DERIVED_ABILITY_KEYS}
    out.update(_per_frame(c, gs))
    # Once a perishable's countdown runs, Python mirrors the tally into
    # ability.perish_tally (round_lifecycle._set_perish_tally).  The snapshot
    # carries the tally once, under stickers; a mirror that disagrees stays
    # visible.
    if c.perishable and "perish_tally" in out and out["perish_tally"] == c.perish_tally:
        del out["perish_tally"]
    return out


def _export_area(cards: list[Any], name: str, gs: dict[str, Any]) -> list[dict[str, Any]]:
    out = [export_card(c, gs) for c in cards]
    if name in FACE_DOWN_AREAS:
        for card in out:
            card["facing"] = "front"
    return out


def export_card(c: Any, gs: dict[str, Any] | None = None) -> dict[str, Any]:
    base = c.base
    return {
        "sort_id": c.sort_id,
        "center": c.center_key,
        "front": c.card_key,
        "base": None
        if base is None
        else {
            "suit": plain(base.suit),
            "value": plain(base.rank),
            "id": base.id,
            "nominal": base.nominal,
            "suit_nominal": base.suit_nominal,
            "suit_nominal_original": base.suit_nominal_original,
            "face_nominal": base.face_nominal,
            "original_value": plain(base.original_value),
            "times_played": base.times_played,
        },
        "ability": export_ability(c, gs),
        "edition": plain(c.edition) if c.edition else None,
        "seal": c.seal,
        "debuff": bool(c.debuff),
        # 42404f6: no added_to_deck attribute; set per area in export_state (field_audit.md A1).
        "added_to_deck": False,
        "facing": c.facing,
        "costs": {
            "base_cost": c.base_cost,
            "extra_cost": c.extra_cost,
            "cost": c.cost,
            "sell_cost": c.sell_cost,
        },
        "stickers": {
            "eternal": bool(c.eternal),
            "perishable": bool(c.perishable),
            "perish_tally": c.perish_tally if c.perishable else None,
            "rental": bool(c.rental),
            "pinned": bool(getattr(c, "pinned", False)),
        },
    }


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


def _export_blind(blind: Any) -> dict[str, Any] | None:
    if blind is None:
        # 42404f6: no blind before the first select and after a defeat; Rust's empty blind (field_audit.md A2).
        return {"key": "", "chips": 0, "mult": 0, "dollars": 0, "boss": False, "disabled": False,
                "triggered": False, "prepped": True, "eye_hands": [], "mouth_hand": None,
                "discards_sub": None, "hands_sub": None}
    return {
        "key": blind.key,
        "chips": blind.chips,
        "mult": blind.mult,
        "dollars": blind.dollars,
        "boss": bool(blind.boss),
        "disabled": bool(blind.disabled),
        "triggered": bool(blind.triggered),
        # 42404f6: Blind has no prepped flag (field_audit.md A3).
        "prepped": bool(getattr(blind, "prepped", False)),
        "eye_hands": sorted(str(h) for h, used in blind.hands_used.items() if used),
        "mouth_hand": blind.only_hand,
        "discards_sub": blind.discards_sub,
        "hands_sub": blind.hands_sub,
    }


def _export_hands(hand_levels: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for ht in HAND_BASE:
        h = hand_levels.get_state(ht)
        out[ht.value] = {
            "level": h.level,
            "chips": h.chips,
            "mult": h.mult,
            "played": h.played,
            "played_this_round": h.played_this_round,
            "visible": bool(h.visible),
        }
    return out


def pending_tags(awarded: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for entry in awarded:
        key = entry.get("key", "")
        ttype = tag_type(key)
        if ttype == "immediate":
            continue
        flag = _TAG_FIRED_FLAG.get(ttype)
        if flag is not None and entry.get(flag):
            continue
        out.append({"key": key})
    return out


def _export_rng(rng: Any) -> dict[str, Any]:
    state = rng.state
    return {
        "seed": state["seed"],
        "hashed_seed": state["hashed_seed"],
        "streams": {k: v for k, v in state.items() if k not in ("seed", "hashed_seed")},
    }


def _export_pack(gs: dict[str, Any]) -> dict[str, Any] | None:
    if gs.get("phase") != GamePhase.PACK_OPENING:
        return None
    # Dealt cards destroyed by a pick (e.g. The Hanged Man) stay in
    # pack_hand but have left the hand; only those still held return to
    # the deck when the pack closes.
    in_hand = {id(c) for c in gs.get("hand", [])}
    return {
        "kind": gs.get("pack_type", ""),
        "choices_remaining": gs.get("pack_choices_remaining", 0),
        "dealt": sorted(c.sort_id for c in gs.get("pack_hand", []) or [] if id(c) in in_hand),
        "return_phase": plain(gs.get("shop_return_phase", GamePhase.SHOP)),
    }


def _export_last_score(res: Any) -> dict[str, Any] | None:
    if res is None:
        return None
    return {
        "hand_type": plain(res.hand_type),
        "chips": res.chips,
        "mult": res.mult,
        "total": res.total,
        "dollars": res.dollars_earned,
        "debuffed": bool(res.debuffed),
    }


def export_state(gs: dict[str, Any]) -> dict[str, Any]:
    """Canonical snapshot of a Python engine state (read-only)."""
    phase = gs.get("phase")
    earnings = gs.get("round_earnings")
    usage = gs.get("consumable_usage") or {}
    return {
        "schema": SCHEMA,
        "phase": plain(phase),
        "run": {
            "seed": gs["rng"].seed_str,
            "back": gs.get("selected_back_key"),
            "stake": gs.get("stake", 1),
            "challenge": gs.get("challenge"),
            "win_ante": gs.get("win_ante", 8),
            "won": bool(gs.get("won", False)),
        },
        "game": {
            **{k: plain(gs.get(k)) for k in GAME_SCALARS},
            "probabilities_normal": gs.get("probabilities", {}).get("normal", 1),
            "shop_joker_max": gs.get("shop", {}).get("joker_max", 2),
            "first_shop_buffoon": bool(gs.get("first_shop_buffoon", False)),
            # 42404f6: Orbital hands rolled at tag use, not at blind select (G40; field_audit.md A4).
            "orbital_choices": plain(gs.get("orbital_choices") or {}),
        },
        "starting_params": plain(gs.get("starting_params", {})),
        "modifiers": plain(gs.get("modifiers", {})),
        "round_resets": {k: plain(gs["round_resets"].get(k)) for k in ROUND_RESETS_KEYS},
        "current_round": {k: plain(gs["current_round"].get(k)) for k in CURRENT_ROUND_KEYS},
        "round_bonus": plain(gs.get("round_bonus", {})),
        "blind": _export_blind(gs.get("blind")),
        "hands": _export_hands(gs["hand_levels"]),
        "tags": pending_tags(gs.get("awarded_tags", [])),
        "sets": {
            "used_jokers": [k for k in _truthy_keys(gs.get("used_jokers")) if k in _POOL_READ],
            "used_vouchers": _truthy_keys(gs.get("used_vouchers")),
            "banned_keys": _truthy_keys(gs.get("banned_keys")),
            "pool_flags": plain(gs.get("pool_flags", {})),
            "bosses_used": plain(gs.get("bosses_used", {})),
        },
        "consumeable_usage": {
            "by_key": {k: v.get("count", 0) for k, v in usage.items()},
            "totals": plain(gs.get("consumable_usage_total") or {}),
        },
        "areas": {name: _export_area(gs.get(key, []) or [], name, gs) for key, name in AREAS},
        "pack": _export_pack(gs),
        "rng": _export_rng(gs["rng"]),
        "sim": {
            "next_sort_id": card_module._sort_id_counter + 1,
            "pending_tag_packs": list(gs.get("pending_tag_packs") or []),
            "pending_deck_bottom": [
                export_card(c, gs) for c in gs.get("pending_deck_bottom") or []
            ],
            "shop_d6ed": bool(gs.get("shop_d6ed", False)),
            "shop_free": bool(gs.get("shop_free", False)),
            "hand_last_poll_size": gs.get("hand_last_poll_size", 0),
            "last_blind_was_boss": bool(gs.get("last_blind_was_boss", False)),
            "pending_cashout": earnings.total
            if earnings is not None and phase == GamePhase.ROUND_EVAL
            else 0,
            "last_score": _export_last_score(gs.get("last_score_result")),
            "tag_history": [e.get("key", "") for e in gs.get("awarded_tags", [])],
        },
    }


def is_finite_tree(obj: Any) -> bool:
    """True when no float in the tree is inf/NaN (useful in assertions)."""
    if isinstance(obj, float):
        return math.isfinite(obj)
    if isinstance(obj, dict):
        return all(is_finite_tree(v) for v in obj.values())
    if isinstance(obj, list):
        return all(is_finite_tree(v) for v in obj)
    return True


# ---- 42404f6 adaptations applied after the upstream export -------------------------------------
_OWNED_AREAS = ("jokers", "consumables")


def py_state_to_snapshot(gs: dict[str, Any]) -> dict[str, Any]:
    """jackdaw 42404f6 state dict -> jackdaw.snapshot/1 (PROTOTYPE; field_audit.md)."""
    snap = export_state(gs)
    # A5: 42404f6 keeps the sort mode under gs["sort"].
    snap["game"]["hand_sort"] = gs.get("sort", "desc")
    # A1: owned jokers and consumables went through add_to_deck in 42404f6 (it never turned
    # passives off for a debuffed joker); playing cards, shop and pack cards carry false.
    for area in _OWNED_AREAS:
        for card in snap["areas"][area]:
            card["added_to_deck"] = True
    return snap


# =====================================================================================================================
# Stage 2: the converter mappings (stage0/field_audit.md "mappings to add"; evidence stage0/conv_classes/report.md).
# B, C, D, H, L, I, U, P, R are stage0/conv_classes/analyze.py `mapped()` (the run that cut differing transfer steps
# from 207 to 90), applied to one state. T and A replace analyze.py's tape look-ahead / look-back by 42404f6's own
# reset_round_targets on a copy (targets_check_py.py: 41/41) and by the exporter's history. M, F and shop_free come
# from the history (tests/parity/exporter.py). Z is closed by B; A6/K, S, J, BT are kept as 42404f6 writes them (no
# reader, AUDIT). `off` switches mappings off one by one (the class tests' controls); off=ALL_MAPPINGS is the prototype.
# =====================================================================================================================
import copy as _copy
import re as _re
from pathlib import Path as _Path

PROTOTYPE = _Path(__file__).resolve().parents[2] / "notes" / "decisions" / "rust_port" / "stage0" / "convert.py"
S0 = PROTOTYPE.parent

ALL_MAPPINGS = frozenset({"B", "C", "D", "H", "T", "A", "L", "I", "U", "R", "P", "M", "F", "SF", "E", "SORT", "CHIPS"})
HISTORY_MAPPINGS = frozenset({"A", "M", "F", "SF"})

# The snapshot paths each mapping may write ([*] for list indices); check_convert.py asserts a switched-off mapping
# changes nothing else.
MAPPING_PATHS = {
    "B": r"\$\.blind\..*",
    "C": r"\$\.game\.chips",
    "D": r"\$\.(game\.blind_on_deck|round_resets\.blind_states\..*)",
    "H": r"\$\.current_round\.(hands_left|discards_left)",
    "T": r"\$\.(current_round\.(idol_card|mail_card|ancient_card|castle_card)(\..*)?|rng\.streams\.(idol|mail|anc|cas)\d+)",
    "A": (r"\$\.(round_resets\.(blind_ante|blind_choices|blind_tags|boss_rerolled|blind_states)(\..*)?|"
          r"sets\.bosses_used(\..*)?|rng\.streams\.(boss|Tag\d+))"),
    "L": r"\$\.sim\.last_blind_was_boss",
    "I": r"\$\.(sim\.pending_cashout|tags(\[\*\].*)?)",
    "U": r"\$\.sets\.used_jokers(\[\*\])?",
    "R": r"\$\.rng\.streams\.(pack)?ssjr\d+",
    "P": r"\$\.areas\.(shop_vouchers|shop_booster|pack_cards)\[\*\]\.ability\.hands_played_at_create",
    "M": r"\$\.current_round\.most_played_poker_hand",
    "F": r"\$\.(areas\.(deck|hand|discard|play)\[\*\]|sim\.pending_deck_bottom\[\*\])\.added_to_deck",
    "SF": r"\$\.sim\.shop_free",
    "E": r"\$\.(areas\.\w+\[\*\]|sim\.pending_deck_bottom\[\*\])\.edition(\..*)?",
    "CHIPS": r"\$\.game\.chips",
}
EDITION_KINDS = ("foil", "holo", "polychrome", "negative")

EMPTY_BLIND = {"key": "", "chips": 0, "mult": 0, "dollars": 0, "boss": False, "disabled": False, "triggered": False,
               "prepped": True, "eye_hands": [], "mouth_hand": None, "discards_sub": None, "hands_sub": None}
_BACK = {"Big": "Small", "Boss": "Big", "Small": "Boss"}
TARGET_STREAMS = _re.compile(r"^(idol|mail|anc|cas)\d+$")
BOSS_STREAMS = _re.compile(r"^(boss|Tag\d+)$")
TARGET_FIELDS = ("idol_card", "mail_card", "ancient_card", "castle_card")
PLAYING_AREAS = ("deck", "hand", "discard", "play")
# Rust's most-played rule at a boss defeat (up: crates/jackdaw-core/src/round.rs:43-54): every tie replaces the pick,
# in `pairs` order (up: crates/jackdaw-core/src/hand_eval.rs:67-80).
PAIRS_ORDER = ("Flush House", "Full House", "Flush", "Pair", "High Card", "Straight Flush", "Straight", "Two Pair",
               "Flush Five", "Five of a Kind", "Three of a Kind", "Four of a Kind")


class UnauditedField(KeyError):
    """A 42404f6 state key or attribute that AUDIT does not list: a converter finding, never silently dropped."""


class RefusedTransfer(ValueError):
    """A 42404f6 state the converter will not transfer (Stage 2 decision 8: G40). Logged in REFUSED first."""


# Every refusal, in order: {"reason", "phase", "ante", "slot", "tag", "next_action"} (stage2.md decision 8).
REFUSED: list[dict] = []
_log = __import__("logging").getLogger("convert")


def orbital_skip_tag(gs: dict[str, Any]) -> str | None:
    """G40: the blind-select slot whose skip would award an Orbital Tag (Small or Big on deck, its tag `tag_orbital`),
    else None. Rust levels the hand it rolled when the blind-select screen was built (select.rs:53-71, read at
    tags.rs:168); 42404f6 rolls at tag use (tags.py:231-240) and holds no roll, so `game.orbital_choices` is written
    empty and Rust's skip panics ("an Orbital Tag carries its hand")."""
    phase = gs.get("phase")
    phase = phase.value if hasattr(phase, "value") else str(phase)
    slot = gs.get("blind_on_deck")
    if phase != "blind_select" or slot not in ("Small", "Big"):
        return None
    return slot if (gs["round_resets"].get("blind_tags") or {}).get(slot) == "tag_orbital" else None


def _is_skip(action) -> bool:
    if action is None:
        return False
    name = action[0] if isinstance(action, (list, tuple)) else type(action).__name__
    return name == "SkipBlind"


def in_round(snap: dict) -> bool:
    return "Current" in snap["round_resets"]["blind_states"].values()


class History:
    """What the converter needs from earlier states of the same run (filled by exporter.Replay / exporter.Recorder).

    last_sh: the converted round_resets / bosses_used / boss streams of the last selecting_hand state (A);
    most_played: the most-played hand frozen at the last boss defeat, Rust's rule (M); None before the first;
    added: 42404f6 sort_ids of playing cards that came in through add_to_deck (Standard pick, purchase, DNA, Cryptid) (F);
    shop_free: Rust's G.GAME.shop_free (SF): set at a cash out where a Coupon Tag fired, kept until the next cash out
      (tags.rs:320-321, shop.rs:54); None before the history saw a cash out;
    complete: False when the history did not start at the run's reset (a hand-built state)."""

    def __init__(self, complete: bool = True) -> None:
        self.last_sh: dict | None = None
        self.most_played: str | None = None
        self.added: set[int] = set()
        self.shop_free: bool | None = None
        self.complete = complete

    def copy(self) -> "History":
        return _copy.deepcopy(self)


def coupons_fired(gs: dict) -> int:
    return sum(1 for e in gs.get("awarded_tags") or [] if e.get("key") == "tag_coupon" and e.get("shop_fired"))


def rust_most_played(gs: dict) -> str:
    best, n = "High Card", -1.0
    levels = gs["hand_levels"]
    for h in PAIRS_ORDER:
        played = levels.get_state(next(ht for ht in HAND_BASE if ht.value == h)).played
        if played >= n:
            best, n = h, played
    return best


def _targets_after_cash_out(gs: dict) -> tuple[dict, dict]:
    """T: 42404f6's own reset_round_targets (round_lifecycle.py:177, run at cash out) on a deep copy of the round_eval
    state. The live state and the process-wide sort_id counter are left as they were."""
    from jackdaw.engine.round_lifecycle import reset_round_targets
    saved = card_module._sort_id_counter  # noqa: SLF001
    try:
        cp = _copy.deepcopy(gs)
        reset_round_targets(cp["rng"], cp["round_resets"]["ante"], cp)
        fields = {f: plain(cp["current_round"].get(f)) for f in TARGET_FIELDS}
        streams = {k: v for k, v in cp["rng"].state.items() if TARGET_STREAMS.fullmatch(str(k))}
    finally:
        card_module._sort_id_counter = saved  # noqa: SLF001
    return fields, streams


def _renumber(s: dict) -> None:
    """SORT: every card's sort_id becomes its rank + 1 (only order is read, stage0/conv_classes b347a14 check 1;
    import refuses ids >= 2^24 and 42404f6's counter is process-wide); next_sort_id = n + 1; pack.dealt follows."""
    cards = [c for a in s["areas"].values() for c in a] + list(s["sim"]["pending_deck_bottom"])
    rank = {sid: i + 1 for i, sid in enumerate(sorted({c["sort_id"] for c in cards}))}
    for c in cards:
        c["sort_id"] = rank[c["sort_id"]]
    if s.get("pack"):
        s["pack"]["dealt"] = sorted(rank[x] for x in s["pack"]["dealt"])
    s["sim"]["next_sort_id"] = len(rank) + 1


def convert(gs: dict[str, Any], hist: History | None = None, off=frozenset(), next_action=None) -> dict[str, Any]:
    """jackdaw 42404f6 state -> jackdaw.snapshot/1 with the Stage 2 mappings. `hist` None = an empty history (the
    history mappings then write what a state with no earlier states gives); `off` = mappings to leave out.
    `next_action` (an engine action or its tape form, optional): the action the caller will play on the transferred
    state. A SkipBlind from a blind-select state whose skip awards an Orbital Tag is refused (RefusedTransfer, logged
    in REFUSED; Stage 2 decision 8, G40): the transfer cannot carry Rust's pre-rolled hand. Any other action, or none,
    converts as before (the state itself is exact; only that skip cannot be played on it)."""
    bad = unaudited(gs)
    if bad:
        raise UnauditedField(bad)
    slot = orbital_skip_tag(gs)
    if slot is not None and _is_skip(next_action):
        entry = {"reason": "G40: SkipBlind would award an Orbital Tag; the transfer holds no Orbital hand",
                 "phase": "blind_select", "ante": gs["round_resets"].get("ante"), "slot": slot, "tag": "tag_orbital",
                 "next_action": "SkipBlind"}
        REFUSED.append(entry)
        _log.warning("convert refused: %s", entry)
        raise RefusedTransfer(entry["reason"])
    s = py_state_to_snapshot(gs)
    off = frozenset(off)
    h = hist if hist is not None else History(complete=False)
    on = lambda m: m not in off  # noqa: E731
    ph = s["phase"]
    inr = in_round(s)
    if on("L"):     # Rust's flag is G.GAME.last_blind.boss, set at set_blind (blind.rs:111); false once the blind resets
        s["sim"]["last_blind_was_boss"] = bool(s["blind"]["boss"]) if inr else False
    if on("B") and not inr:          # B (and Z): Rust empties the blind at defeat (blind.rs:543-545)
        s["blind"] = dict(EMPTY_BLIND)
    if ph in ("shop", "blind_select") or (ph == "pack_opening" and not inr):
        if on("C"):                  # C: Rust resets chips at cash out (shop.rs:33)
            s["game"]["chips"] = 0
        if on("H"):                  # H: Rust refills hands and discards at cash out (shop.rs:44-52)
            rr, rb = s["round_resets"], s["round_bonus"]
            s["current_round"]["hands_left"] = max(1, rr["hands"] + rb.get("next_hands", 0))
            s["current_round"]["discards_left"] = max(0, rr["discards"] + rb.get("discards", 0))
    if ph in ("shop", "pack_opening"):
        if on("U"):                  # U: Rust marks the shop voucher in used_jokers (shop.rs:88-92)
            for c in s["areas"]["shop_vouchers"]:
                if c["center"] not in s["sets"]["used_jokers"]:
                    s["sets"]["used_jokers"] = sorted(s["sets"]["used_jokers"] + [c["center"]])
        if on("P"):                  # P: hands_played_at_create on non-joker cards (pools.rs:315, card.rs:827)
            for a in ("shop_vouchers", "shop_booster", "pack_cards"):
                for c in s["areas"][a]:
                    c["ability"]["hands_played_at_create"] = s["game"]["hands_played"]
    shop_visit = ph == "shop" or (ph == "pack_opening" and not inr and s["pack"]["return_phase"] == "shop")
    if shop_visit and on("D"):
        # D: Rust moves blind_on_deck when the blind-select screen opens (select.rs:41-52); after a boss its cash_out
        # sets Small and every blind "Upcoming" (select.rs:147-152).
        rr, bod = s["round_resets"], s["game"]["blind_on_deck"]
        if bod in ("Big", "Boss") and rr["blind_states"].get(_BACK[bod]) == "Defeated":
            s["game"]["blind_on_deck"] = _BACK[bod]
        rr["blind_states"] = {k: ("Upcoming" if v == "Select" else v) for k, v in rr["blind_states"].items()}
    if on("R") and not s["modifiers"].get("enable_rentals_in_shop"):   # R: ssjr drawn only with rentals on (G33)
        for k in [k for k in s["rng"]["streams"] if _re.fullmatch(r"(pack)?ssjr\d+", k)]:
            del s["rng"]["streams"][k]
    if ph == "round_eval":
        if on("D"):
            s["game"]["blind_on_deck"] = _BACK[s["game"]["blind_on_deck"]]
        if on("T"):
            fields, streams = _targets_after_cash_out(gs)
            s["current_round"].update(fields)
            for k in [k for k in s["rng"]["streams"] if TARGET_STREAMS.fullmatch(k)]:
                del s["rng"]["streams"][k]
            s["rng"]["streams"].update(streams)
        after_boss = bool(gs.get("last_blind_was_boss"))     # 42404f6 game.py:2194, written at the defeat
        if after_boss and on("A") and h.last_sh is not None:
            # A: after a boss 42404f6 already rolled the next ante's blinds (game.py:2214, 2243); Rust rolls them at
            # cash out (shop.rs:34-40). Pre-defeat values from the last selecting_hand state.
            before = h.last_sh
            rr = s["round_resets"]
            for f in ("blind_ante", "blind_choices", "blind_tags", "boss_rerolled"):
                rr[f] = _copy.deepcopy(before["round_resets"][f])
            rr["blind_states"] = {k: ("Defeated" if v == "Current" else v)
                                  for k, v in before["round_resets"]["blind_states"].items()}
            s["sets"]["bosses_used"] = _copy.deepcopy(before["bosses_used"])
            for k in [k for k in s["rng"]["streams"] if BOSS_STREAMS.fullmatch(k)]:
                del s["rng"]["streams"][k]
            s["rng"]["streams"].update(_copy.deepcopy(before["boss_streams"]))
        if after_boss and on("I"):
            # I: Rust pays the Investment Tag inside evaluate_round (round.rs:349, tags.rs:120-133).
            keep = []
            for t in s["tags"]:
                if t["key"] == "tag_investment":
                    s["sim"]["pending_cashout"] += 25
                else:
                    keep.append(t)
            s["tags"] = keep
    if on("M") and h.most_played is not None:          # M: frozen at the last boss defeat (round.rs:43-54)
        s["current_round"]["most_played_poker_hand"] = h.most_played
    if on("F") and h.added:                            # F: add_to_deck flag (schema :164; cards.rs:81-92)
        for c in [c for a in PLAYING_AREAS for c in s["areas"][a]] + list(s["sim"]["pending_deck_bottom"]):
            if c["sort_id"] in h.added:
                c["added_to_deck"] = True
    if on("SF") and h.shop_free is not None:           # SF: G.GAME.shop_free (tags.rs:320-321, shop.rs:54)
        s["sim"]["shop_free"] = h.shop_free
    if on("E"):
        # E (Stage 2 finding): 42404f6's Wheel of Fortune, Aura and Ectoplasm write a bare edition dict
        # (`target.edition = {"polychrome": True}`, py:game.py:2707) instead of set_edition's table (py:card.py:376-400),
        # so the card scores no edition value (get_edition reads chips / mult / x_mult only, py:card.py:684-701).
        # The schema needs `type` (snapshot.rs:437-455); Rust scores the stored values too (scoring.rs:164-166), so
        # writing `type` and keeping the missing value keys missing gives the same score.
        for c in [c for a in s["areas"].values() for c in a] + list(s["sim"]["pending_deck_bottom"]):
            ed = c.get("edition")
            if ed and "type" not in ed:
                kinds = [k for k in EDITION_KINDS if ed.get(k)]
                if len(kinds) != 1:
                    raise UnauditedField([f"edition:{ed}"])
                c["edition"] = {**ed, "type": kinds[0]}
    if on("SORT"):
        _renumber(s)
    if on("CHIPS"):
        s["game"]["chips"] = float(s["game"]["chips"])
    return s


def history_parts(snap: dict) -> dict:
    """What History.last_sh keeps from a converted selecting_hand state (the A mapping's inputs)."""
    return {"round_resets": _copy.deepcopy(snap["round_resets"]), "bosses_used": _copy.deepcopy(snap["sets"]["bosses_used"]),
            "boss_streams": {k: v for k, v in snap["rng"]["streams"].items() if BOSS_STREAMS.fullmatch(k)}}


# =====================================================================================================================
# The field audit (plan:403-405; stage0/field_audit.md). Every 42404f6 key the converter can meet, with what happens
# to it: "mapped" (the snapshot path it becomes), "derived" (recomputed by Rust or carried by another field), or
# "unread" (no reader that can change a later step, with the citation). py: = 42404f6 jackdaw/engine/.
# =====================================================================================================================
_SCRATCH = "scratch: written by play_hand before score_hand from current_round / the areas (py:game.py:664-692); Rust derives it per frame"
AUDIT_TOP = {
    "STOP_USE": ("unread", "constant 0 (py:run_init.py:97); the only reader game.py:1317 guards on > 0, never written"),
    "ancient_suit": ("derived", _SCRATCH), "consumable_usage_tarot": ("derived", _SCRATCH),
    "current_round_hands_played": ("derived", _SCRATCH), "deck_cards_remaining": ("derived", _SCRATCH),
    "discards_left": ("derived", _SCRATCH + "; the stale top-level value is the discard menu's memo, exported beside the snapshot (exporter)"),
    "discards_used": ("derived", _SCRATCH), "enhanced_card_count": ("derived", _SCRATCH), "hands_left": ("derived", _SCRATCH),
    "idol_card": ("derived", _SCRATCH), "mail_card_id": ("derived", _SCRATCH), "money": ("derived", _SCRATCH),
    "playing_cards_count": ("derived", _SCRATCH), "steel_tally": ("derived", _SCRATCH), "stone_tally": ("derived", _SCRATCH),
    "awarded_tags": ("mapped", "$.tags (pending_tags), $.sim.tag_history; SF counts fired Coupon Tags"),
    "bankrupt_at": ("mapped", "$.game.bankrupt_at"), "base_reroll_cost": ("mapped", "$.game.base_reroll_cost"),
    "banned_keys": ("mapped", "$.sets.banned_keys"), "blind": ("mapped", "$.blind (B: empty outside a round)"),
    "blind_on_deck": ("mapped", "$.game.blind_on_deck (D)"), "bosses_used": ("mapped", "$.sets.bosses_used (A)"),
    "challenge": ("mapped", "$.run.challenge"), "chips": ("mapped", "$.game.chips (C, CHIPS)"),
    "consumable_slots": ("mapped", "$.game.consumable_slots"),
    "consumable_usage": ("mapped", "$.consumeable_usage.by_key"),
    "consumable_usage_total": ("mapped", "$.consumeable_usage.totals"), "consumables": ("mapped", "$.areas.consumables"),
    "consumeable_buffer": ("unread", "constant 0 (py:run_init.py:104), no reader in jackdaw 42404f6 (grep)"),
    "consumeable_usage": ("unread", "constant {} (py:run_init.py:81), no reader (grep); the live tally is consumable_usage"),
    "current_boss_streak": ("unread", "constant 0 (py:run_init.py:119), no reader (grep)"),
    "current_round": ("mapped", "$.current_round (CURRENT_ROUND_KEYS; AUDIT_CURRENT_ROUND)"),
    "deck": ("mapped", "$.areas.deck"), "discard_pile": ("mapped", "$.areas.discard"),
    "discount_percent": ("mapped", "$.game.discount_percent"), "dollars": ("mapped", "$.game.dollars"),
    "ecto_minus": ("mapped", "$.game.ecto_minus"), "edition_rate": ("mapped", "$.game.edition_rate"),
    "first_shop_buffoon": ("mapped", "$.game.first_shop_buffoon"), "hand": ("mapped", "$.areas.hand"),
    "hand_levels": ("mapped", "$.hands"), "hand_size": ("mapped", "$.game.hand_size"),
    "hand_usage": ("unread", "constant {} (py:run_init.py:82), no reader (grep); play counts live in hand_levels"),
    "hands_played": ("mapped", "$.game.hands_played"),
    "has_omen_globe": ("derived", "from used_vouchers v_omen_globe at pack open (py:packs.py:85-88)"),
    "has_telescope": ("derived", "from used_vouchers v_telescope at pack open (py:packs.py:84)"),
    "inflation": ("mapped", "$.game.inflation"), "interest_amount": ("mapped", "$.game.interest_amount"),
    "interest_cap": ("mapped", "$.game.interest_cap"),
    "joker_buffer": ("unread", "constant 0 (py:run_init.py:105), no reader (grep)"),
    "joker_rate": ("mapped", "$.game.joker_rate"), "joker_slots": ("mapped", "$.game.joker_slots"),
    "joker_usage": ("unread", "constant {} (py:run_init.py:80), no reader (grep)"), "jokers": ("mapped", "$.areas.jokers"),
    "last_blind_was_boss": ("mapped", "$.sim.last_blind_was_boss (L); also the A/I round_eval test"),
    "last_hand_played": ("mapped", "$.game.last_hand_played"),
    "last_score_result": ("mapped", "$.sim.last_score; its total is also exported beside the snapshot"),
    "last_tarot_planet": ("mapped", "$.game.last_tarot_planet"),
    "max_jokers": ("unread", "constant 0 (py:run_init.py:117), no reader (grep)"),
    "modifiers": ("mapped", "$.modifiers"), "pack_cards": ("mapped", "$.areas.pack_cards"),
    "pack_choices_remaining": ("mapped", "$.pack.choices_remaining"),
    "pack_hand": ("mapped", "$.pack.dealt (the dealt cards still in the hand)"), "pack_size": ("mapped", "$.game.pack_size"),
    "pack_type": ("mapped", "$.pack.kind"), "perishable_rounds": ("mapped", "$.game.perishable_rounds"),
    "phase": ("mapped", "$.phase"), "planet_rate": ("mapped", "$.game.planet_rate"),
    "played_cards_area": ("mapped", "$.areas.play"),
    "played_hand_types": ("derived", "from hand_levels played counts (py:game.py:2811-2828)"),
    "playing_card_rate": ("mapped", "$.game.playing_card_rate"), "pool_flags": ("mapped", "$.sets.pool_flags"),
    "previous_round": ("unread", "written at cash out (py:game.py:1191), no reader (grep)"),
    "probabilities": ("mapped", "$.game.probabilities_normal"),
    "pseudorandom": ("unread", "constant {} (py:run_init.py:92), no reader (grep); the streams live in rng"),
    "rental_rate": ("mapped", "$.game.rental_rate"), "rng": ("mapped", "$.rng, $.run.seed"), "round": ("mapped", "$.game.round"),
    "round_bonus": ("mapped", "$.round_bonus"), "round_earnings": ("mapped", "$.sim.pending_cashout at round_eval"),
    "round_resets": ("mapped", "$.round_resets (ROUND_RESETS_KEYS; AUDIT_ROUND_RESETS)"),
    "round_scores": ("unread", "statistics, written py:game.py:1066-1067, 1789-1790, 3301; no reader"),
    "seeded": ("unread", "written py:run_init.py:316, no reader (grep)"),
    "selected_back_key": ("mapped", "$.run.back"), "shop": ("mapped", "$.game.shop_joker_max"),
    "shop_boosters": ("mapped", "$.areas.shop_booster"), "shop_cards": ("mapped", "$.areas.shop_jokers"),
    "shop_d6ed": ("mapped", "$.sim.shop_d6ed"), "shop_return_phase": ("mapped", "$.pack.return_phase"),
    "shop_vouchers": ("mapped", "$.areas.shop_vouchers"), "skips": ("mapped", "$.game.skips"),
    "sort": ("mapped", "$.game.hand_sort (A5)"), "spectral_rate": ("mapped", "$.game.spectral_rate"),
    "stake": ("mapped", "$.run.stake"),
    "starting_consumables": ("unread", "read only at run start by challenges (py:challenges.py:578)"),
    "starting_deck_size": ("mapped", "$.game.starting_deck_size"), "starting_params": ("mapped", "$.starting_params"),
    "tag_tally": ("unread", "constant 0 (py:run_init.py:125), no reader (grep)"),
    "tags": ("unread", "phantom key nothing reads (py:game.py:424, 3368)"), "tarot_rate": ("mapped", "$.game.tarot_rate"),
    "unused_discards": ("mapped", "$.game.unused_discards"), "used_jokers": ("mapped", "$.sets.used_jokers (U)"),
    "used_vouchers": ("mapped", "$.sets.used_vouchers"), "win_ante": ("mapped", "$.run.win_ante"),
    "won": ("mapped", "$.run.won"),
    "orbital_choices": ("mapped", "$.game.orbital_choices (A4)"), "pending_tag_packs": ("mapped", "$.sim.pending_tag_packs"),
    "pending_deck_bottom": ("mapped", "$.sim.pending_deck_bottom"), "shop_free": ("mapped", "$.sim.shop_free (SF)"),
    "hand_last_poll_size": ("mapped", "$.sim.hand_last_poll_size"),
    "most_played_hand": ("derived", "Telescope scratch, recomputed from hand_levels at each Celestial pack open "
                         "(py:packs.py:95-106) and read only by that pack's generation (py:packs.py:172)"),
    "boss_blind_rerolls": ("unread", "written by Director's Cut / Retcon (py:vouchers.py:324-336), no reader (grep: "
                           "only state.py:289 docs); 42404f6 has no boss-reroll action (G45); Rust reads used_vouchers"),
    "boss_blind_reroll_cost": ("unread", "as boss_blind_rerolls (py:vouchers.py:325, 334)"),
}
AUDIT_CURRENT_ROUND = {k: ("mapped", f"$.current_round.{k}") for k in CURRENT_ROUND_KEYS}
AUDIT_CURRENT_ROUND.update({
    "hands_left": ("mapped", "$.current_round.hands_left (H)"), "discards_left": ("mapped", "$.current_round.discards_left (H)"),
    "most_played_poker_hand": ("mapped", "$.current_round.most_played_poker_hand (M; 42404f6 never writes it)"),
    "cards_flipped": ("unread", "written by the face-down bosses' flip count (py:run_init.py:135), no reader in scoring or legality (grep)"),
    "current_hand": ("unread", "display scratch {chips, mult, handname, hand_level} (py:run_init.py:130-135)"),
    "dollars": ("unread", "round earnings scratch; cash out reads round_earnings ($.sim.pending_cashout)"),
    "round_dollars": ("unread", "constant 0 (py:run_init.py:156), no reader (grep)"),
    "used_packs": ("unread", "constant [] (py:run_init.py:136), no reader (grep)"),
})
AUDIT_ROUND_RESETS = {k: ("mapped", f"$.round_resets.{k}") for k in ROUND_RESETS_KEYS}
AUDIT_ROUND_RESETS["blind"] = ("derived", "alias of gs['blind'] (py:game.py:182), no other reader (grep)")
AUDIT_BLIND = {
    "key": ("mapped", "$.blind.key"), "chips": ("mapped", "$.blind.chips"), "mult": ("mapped", "$.blind.mult"),
    "dollars": ("mapped", "$.blind.dollars"), "boss": ("mapped", "$.blind.boss"), "disabled": ("mapped", "$.blind.disabled"),
    "triggered": ("mapped", "$.blind.triggered"), "prepped": ("mapped", "$.blind.prepped (A3)"),
    "hands_used": ("mapped", "$.blind.eye_hands"), "only_hand": ("mapped", "$.blind.mouth_hand"),
    "discards_sub": ("mapped", "$.blind.discards_sub"), "hands_sub": ("mapped", "$.blind.hands_sub"),
    "hands": ("unread", "The Eye's table written at its set (py:game.py:2472-2483); the Eye reads hands_used (py:blind.py:253)"),
    "name": ("derived", "from key (blinds prototype)"), "debuff_config": ("derived", "from key (py:blind.py:59, 110)"),
}
AUDIT_CARD = {
    "ability": ("mapped", "$.ability (less DERIVED_ABILITY_KEYS; per-frame values)"), "base": ("mapped", "$.base"),
    "base_cost": ("mapped", "$.costs.base_cost"), "card_key": ("mapped", "$.front"), "center_key": ("mapped", "$.center"),
    "cost": ("mapped", "$.costs.cost (A6/K: playing-card costs kept, no reader)"), "debuff": ("mapped", "$.debuff"),
    "edition": ("mapped", "$.edition"), "eternal": ("mapped", "$.stickers.eternal"),
    "extra_cost": ("mapped", "$.costs.extra_cost"), "facing": ("mapped", "$.facing"),
    "perish_tally": ("mapped", "$.stickers.perish_tally"), "perishable": ("mapped", "$.stickers.perishable"),
    "rental": ("mapped", "$.stickers.rental"), "seal": ("mapped", "$.seal"), "sell_cost": ("mapped", "$.costs.sell_cost"),
    "sort_id": ("mapped", "$.sort_id (SORT: rank + 1)"), "pinned": ("mapped", "$.stickers.pinned"),
    "lucky_trigger": ("unread", "scoring scratch, reset per hand (py:scoring.py:294, 767), read by Lucky Cat in the same hand (jokers.py:1672)"),
    "playing_card": ("unread", "creation index (py:card_factory.py:103), no reader (grep)"),
    "vampired": ("unread", "Vampire scratch set in the before context (py:jokers.py:1810-1813) and set back to None in "
                 "the same hand (py:scoring.py:682-683)"),
}
_CARD_AREAS = ("deck", "hand", "discard_pile", "played_cards_area", "jokers", "consumables", "shop_cards", "shop_vouchers",
               "shop_boosters", "pack_cards", "pack_hand", "pending_deck_bottom")


def unaudited(gs: dict[str, Any]) -> list[str]:
    """Every key or attribute of `gs` that AUDIT does not list (an empty list = fully audited)."""
    out = [f"top:{k}" for k in gs if k not in AUDIT_TOP]
    out += [f"current_round:{k}" for k in gs.get("current_round") or {} if k not in AUDIT_CURRENT_ROUND]
    out += [f"round_resets:{k}" for k in gs.get("round_resets") or {} if k not in AUDIT_ROUND_RESETS]
    if gs.get("blind") is not None:
        out += [f"blind:{k}" for k in vars(gs["blind"]) if k not in AUDIT_BLIND]
    seen = set()
    for a in _CARD_AREAS:
        for c in gs.get(a) or []:
            for k in vars(c):
                if k not in AUDIT_CARD and k not in seen:
                    seen.add(k)
                    out.append(f"card:{k}")
    return out
