"""Round 32 shop-records capture (round32_plan.md v4 sections 2, 3.2, 3.3; build brief deliverable 2).

The capture watches one LHF2RR78AOa4 game and records every shop and pack decision point. It never acts: the play loop
(`rust_scripted_shop._play_seed`, parameter `capture`) calls its hooks with what the loop and the helpers already hold
(the table, the masks, the decision snapshot), and asserts `isolation_state` unchanged around every call. The capture
reads only the memoised decision snapshot (`snapshot_of(...).d`), `CompatGymEnv.last_mask`, `Game.state_hash`,
`Game.to_dict` and `Game._g.consumable_target_info`, all `&self` in the engine (phase0_code.md C2). It never calls
`action_table`, `observation`, `Game.check` or `preview_play`, and it never steps anything.

**Decision points** (plan section 2), one row each, keyed (copy, deal, step, order, kind):
- kind "a": every network decision in `shop` or `pack_opening` (a tag's pack too: `visit` None), before its action;
- kind "b": every RR78 post-reroll shelf, the pre-action state of RR78's next resolved step;
- kind "c": the post-scripted exit, after RR78 and AO, before NextRound executes.
`step` is the pre-action engine step (the loop's step counter); `order` counts rows at the same step. Each row's
`resolved` is the next engine action that executed (network, RR78 helper or AO swap), with the `sort_id`s its entity
and cards resolve to.

**Records** (`Capture.finish()["records"]`): `decisions`, `shelves` (entry, after each reroll, proposed exit,
post-scripted exit), `rr_firings` (firing key, stop, reroll count and next decision at each R evaluation k),
`r_pairs` (scalar fields of `q_fired.evals[k].pairs`; never `post` or arrays), `ao_firings`, `executed` (every engine
action at a shop or pack state, resolved), `cashouts` (interest accrued at each CashOut), `offers` (each offer
instance's points, cash at each, and fate).

**Decision-state artifact `round32-state-v1`.** One record per decision row, split into two parts that partition the
snapshot: `public` holds exactly the paths of `PUBLIC_ALLOWLIST` (section 2; the deck and discard as sorted multisets;
a per-round target only while its joker is held); `hidden` holds every other field plus the permutations that restore
the deck and discard order. `reassemble(public, hidden)` restores the snapshot; its engine hash is the pre-action
boundary hash (plan 3.2 item 4), checked by `round32_check`. Within a game every part value is stored once by content
hash (`blobs`). Each decision row carries `public_ref` (its artifact record index) and `public_sha256`.

**Private replay fixtures** (plan 3.2 item 6): for an RR78 firing at an anchor of `lists/rr78_replay20.tsv`, the
lossless pre-firing snapshot, deal, visit, step, pre-step hash and the resolved helper trace, stored apart.
"""
from __future__ import annotations

import copy
import hashlib
import json
from typing import Any

SCHEMA = "round32-state-v1"
RECORDS_SCHEMA = "round32-records-v1"
FIXTURE_SCHEMA = "round32-fixture-v1"

# Action types (jackdaw.env.ActionType).
CASH_OUT, REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_JOKER, SELL_CONS, USE, REDEEM, OPEN, PICK = \
    4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14
SWAP_L, SWAP_R, BUY_AND_USE = 15, 16, 22
ENTITY_AREA = {BUY: "shop_jokers", BUY_AND_USE: "shop_jokers", SELL_JOKER: "jokers", SELL_CONS: "consumables",
               USE: "consumables", REDEEM: "shop_vouchers", OPEN: "shop_booster", PICK: "pack_cards",
               SWAP_L: "jokers", SWAP_R: "jokers"}
SHELF_AREAS = ("shop_jokers", "shop_booster", "shop_vouchers")

# The public allowlist (plan section 2): snapshot path -> the section 2 phrase that names it. A path not named here goes
# to the hidden part (code review r1 B2: the schema tag, the phase, the slot counts and `interest_amount` are hidden; the
# decision rows carry the phase, the slot counts and the interest inputs, and each part file carries its schema tag).
PUBLIC_ALLOWLIST: dict[tuple[str, ...], str] = {
    ("areas", "jokers"): "the board in order with editions, stickers, counters and sale values",
    ("areas", "consumables"): "consumables",
    ("sets", "used_vouchers"): "vouchers owned",
    ("hands",): "hand levels and play counts",
    ("game", "dollars"): "cash",
    ("game", "interest_cap"): "interest cap",
    ("current_round", "reroll_cost"): "reroll price",
    ("current_round", "free_rerolls"): "free rerolls",
    ("areas", "shop_jokers"): "the shelf",
    ("areas", "shop_booster"): "the shelf",
    ("areas", "shop_vouchers"): "the shelf",
    ("areas", "pack_cards"): "an opened pack's contents",
    ("pack",): "an opened pack's contents",
    ("areas", "hand"): "its ordered dealt hand",
    ("areas", "deck"): "the public card pool (deck, hand and discard as an unordered multiset)",
    ("areas", "discard"): "the public card pool (deck, hand and discard as an unordered multiset)",
    ("round_resets", "ante"): "ante",
    ("game", "blind_on_deck"): "blind",
    ("blind",): "blind",
    ("round_resets", "blind_choices"): "the shown blind choices and current boss",
    ("round_resets", "blind_states"): "the shown blind choices and current boss",
    ("round_resets", "blind_tags"): "tags",
    ("tags",): "tags",
}
MULTISET_PATHS = (("areas", "deck"), ("areas", "discard"))
# Per-round targets: public only while the named joker is on the board (plan section 2).
ROUND_TARGETS = {"idol_card": "j_idol", "mail_card": "j_mail", "ancient_card": "j_ancient", "castle_card": "j_castle"}


# ------------------------------------------------------------------------------------------------ canonical values
def jsonable(v: Any) -> Any:
    """The engine's JSON form of a snapshot value (non-finite floats as {"$f": ...}, jackdaw.core.game._to_json)."""
    from jackdaw.core.game import _to_json
    return _to_json(v)


def canon(v: Any) -> str:
    return json.dumps(jsonable(v), sort_keys=True, separators=(",", ":"))


def sha(v: Any) -> str:
    return hashlib.sha256(canon(v).encode()).hexdigest()


def _get(d: dict, path: tuple[str, ...]) -> tuple[bool, Any]:
    cur: Any = d
    for k in path:
        if not isinstance(cur, dict) or k not in cur:
            return False, None
        cur = cur[k]
    return True, cur


def _pop(d: dict, path: tuple[str, ...]) -> None:
    cur = d
    for k in path[:-1]:
        cur = cur[k]
    del cur[path[-1]]


def _put(d: dict, path: tuple[str, ...], v: Any) -> None:
    cur = d
    for k in path[:-1]:
        cur = cur.setdefault(k, {})
    cur[path[-1]] = v


def _key(path: tuple[str, ...]) -> str:
    return "/".join(path)


def _path(key: str) -> tuple[str, ...]:
    return tuple(key.split("/"))


# ------------------------------------------------------------------------------------------------ the lossless split
def split(d: dict) -> tuple[dict[str, Any], dict[str, Any]]:
    """(public, hidden) of one snapshot `d` (JSON form). `public` maps each allowlisted path present in `d` to its
    value (deck and discard sorted by canonical card text; a per-round target only while its joker is held).
    `hidden` holds the rest of the snapshot under "tree" and the order permutations under "perm" (original position i
    holds sorted element perm[i]). Nothing allowlisted is left in the hidden tree; nothing else is public."""
    d = jsonable(d)
    tree = copy.deepcopy(d)
    public: dict[str, Any] = {}
    perm: dict[str, list[int]] = {}
    for path in PUBLIC_ALLOWLIST:
        ok, v = _get(d, path)
        if not ok:
            continue
        _pop(tree, path)
        if path in MULTISET_PATHS:
            texts = [canon(c) for c in v]
            order = sorted(range(len(v)), key=lambda i: texts[i])
            rank = {i: r for r, i in enumerate(order)}
            public[_key(path)] = [v[i] for i in order]
            perm[_key(path)] = [rank[i] for i in range(len(v))]
        else:
            public[_key(path)] = copy.deepcopy(v)
    held = {str(j.get("center")) for j in (d.get("areas") or {}).get("jokers") or []}
    for field, joker in ROUND_TARGETS.items():
        path = ("current_round", field)
        ok, v = _get(d, path)
        if ok and joker in held:
            _pop(tree, path)
            public[_key(path)] = copy.deepcopy(v)
    return public, {"tree": tree, "perm": perm}


# The frozen public schema (plan section 2; code review r2 B2): an allowlist at every level. Each allowlisted path has
# an exact shape mirroring the engine's serializer (jackdaw 0.2.3+scoreapi `crates/jackdaw-core/src/snapshot.rs`:
# `card_json`, `ability_json`, `edition_json`, `blind_json`, `hands_json`, `pack_json`, `export`), whose importer
# itself refuses any unknown key at any level. A dict shape lists its required keys and its optional keys; any other
# key fails. `ability.extra` is the one value whose keys depend on the card: it is resolved against the pinned center's
# config (code review r3 item 2), the rule the engine's own import applies (`snapshot.rs` `extra_from`: the center's
# exact key set), with each value of the center value's kind. An edition's kind is one of the pinned EDITION_KINDS.
NUM, INT, STR, BOOL, NONE = "num", "int", "str", "bool", "none"
CENTERS_SHA256 = "6de51cf3751ad957baf50fbe2ac632644b4f0178e82674e7f2e818e1befb5d71"   # jackdaw 0.2.3 centers.json
EDITION_KINDS = ("foil", "holo", "polychrome", "negative")   # jackdaw-core `card.rs` EditionKind names
_CENTER_EXTRA: dict[str, Any] = {}


def center_extras() -> dict[str, Any]:
    """{center key: its config `extra`} from the installed engine's centers table, refused (SystemExit) unless the
    file's bytes are the pinned CENTERS_SHA256. A center without a config extra maps to None (serialized null)."""
    if not _CENTER_EXTRA:
        from jackdaw.engine import data
        raw = (data.DATA_DIR / "centers.json").read_bytes()
        if hashlib.sha256(raw).hexdigest() != CENTERS_SHA256:
            raise SystemExit("jackdaw centers.json is not the pinned center table (CENTERS_SHA256)")
        for k, c in json.loads(raw).items():
            cfg = c.get("config") if isinstance(c, dict) else None
            _CENTER_EXTRA[k] = cfg.get("extra") if isinstance(cfg, dict) else None
    return _CENTER_EXTRA


def _kind(x: Any) -> str:
    if isinstance(x, bool):
        return BOOL
    if (isinstance(x, (int, float))) or x in NONFINITE:
        return NUM
    return STR if isinstance(x, str) else NONE if x is None else "other"


def extra_failures(center: Any, v: Any, where: str) -> list[str]:
    """A card's `ability.extra` against its pinned center's config extra (code review r3 item 2): null for a center
    with none; a number for a numeric one; the center's own string for a string one; for a table, exactly the
    center's keys, each value of the kind (number, string, bool) of the center's value."""
    ex = center_extras()
    if not isinstance(center, str) or center not in ex:
        return [f"{where}: center {str(center)[:40]!r} is not a pinned center"]
    want = ex[center]
    if isinstance(want, dict):
        if not isinstance(v, dict) or "$f" in v:
            return [f"{where}: not the center's extra table"]
        if set(v) != set(want):
            return [f"{where}: keys {sorted(v)[:6]} are not the center's {sorted(want)[:6]}"]
        return [f"{where}.{k}: {_kind(v[k])} is not the center's {_kind(want[k])}" for k in sorted(want)
                if _kind(v[k]) != _kind(want[k])][:3]
    ok = v is None if want is None else v == want if isinstance(want, str) else _kind(v) == _kind(want)
    return [] if ok else [f"{where}: {_kind(v)} is not the center's {_kind(want)} extra"]


def _shape(req: dict, opt: dict | None = None) -> tuple:
    return ("dict", req, opt or {})


def _list(of) -> tuple:
    return ("list", of)


def _one(*alts) -> tuple:
    return ("one", alts)


_BASE = _shape({"suit": STR, "value": STR, "id": INT, "nominal": NUM, "suit_nominal": NUM,
                "suit_nominal_original": NUM, "face_nominal": NUM, "original_value": _one(STR, NONE),
                "times_played": NUM})
_ABILITY_NUMS = ("mult", "h_mult", "h_x_mult", "h_dollars", "p_dollars", "t_mult", "t_chips", "x_mult", "h_size",
                 "d_size", "extra_value", "perma_bonus", "bonus", "hands_played_at_create")
_ABILITY = _shape({**{k: NUM for k in _ABILITY_NUMS}, "extra": "extra", "forced_selection": _one(("const", True), NONE)},
                  {"invis_rounds": NUM, "caino_xmult": NUM, "yorick_discards": NUM, "burnt_hand": NUM,
                   "loyalty_remaining": NUM, "to_do_poker_hand": STR, "couponed": ("const", True),
                   "played_this_ante": ("const", True), "perma_debuff": ("const", True),
                   "queue_negative_removal": ("const", True)})
CARD = ("card", _shape({"sort_id": INT, "center": STR, "front": _one(STR, NONE), "base": _one(_BASE, NONE),
               "ability": _ABILITY, "edition": _one("edition", NONE), "seal": _one(STR, NONE), "debuff": BOOL,
               "added_to_deck": BOOL, "facing": ("enum", ("front", "back")),
               "costs": _shape({"base_cost": NUM, "extra_cost": NUM, "cost": NUM, "sell_cost": NUM}),
               "stickers": _shape({"eternal": BOOL, "perishable": BOOL, "perish_tally": _one(NUM, NONE),
                                   "rental": BOOL, "pinned": BOOL})}))
HAND_NAMES = ("Flush Five", "Flush House", "Five of a Kind", "Straight Flush", "Four of a Kind", "Full House", "Flush",
              "Straight", "Three of a Kind", "Two Pair", "Pair", "High Card")
SLOTS = {"Small": STR, "Big": STR, "Boss": STR}
PUBLIC_SHAPES: dict[str, Any] = {
    "areas/jokers": _list(CARD), "areas/consumables": _list(CARD), "areas/shop_jokers": _list(CARD),
    "areas/shop_booster": _list(CARD), "areas/shop_vouchers": _list(CARD), "areas/pack_cards": _list(CARD),
    "areas/hand": _list(CARD), "areas/deck": _list(CARD), "areas/discard": _list(CARD),
    "sets/used_vouchers": _list(STR),
    "hands": _shape({h: _shape({"level": NUM, "chips": NUM, "mult": NUM, "played": NUM, "played_this_round": NUM,
                                "visible": BOOL}) for h in HAND_NAMES}),
    "game/dollars": INT, "game/interest_cap": INT, "current_round/reroll_cost": INT,
    "current_round/free_rerolls": INT,
    "pack": _one(_shape({"kind": STR, "choices_remaining": NUM, "dealt": _list(INT), "return_phase": STR}), NONE),
    "round_resets/ante": INT, "game/blind_on_deck": _one(("enum", tuple(SLOTS)), NONE),
    "blind": _one(_shape({"key": STR, "chips": NUM, "mult": NUM, "dollars": NUM, "boss": BOOL, "disabled": BOOL,
                          "triggered": BOOL, "prepped": BOOL, "eye_hands": _list(STR),
                          "mouth_hand": _one(STR, NONE), "discards_sub": _one(NUM, NONE),
                          "hands_sub": _one(NUM, NONE)}), NONE),
    "round_resets/blind_choices": _shape({}, SLOTS),
    "round_resets/blind_states": _shape(SLOTS),
    "round_resets/blind_tags": _one(_shape({"Small": _one(STR, NONE), "Big": _one(STR, NONE)}), NONE),
    "tags": _list(_shape({"key": STR})),
    # the four per-round targets, public only while their joker is held
    "current_round/idol_card": _shape({"suit": STR, "rank": STR, "id": INT}),
    "current_round/mail_card": _shape({"rank": STR, "id": INT}),
    "current_round/ancient_card": _shape({"suit": _one(STR, NONE)}),
    "current_round/castle_card": _shape({"suit": STR}),
}
assert set(PUBLIC_SHAPES) == {"/".join(p) for p in PUBLIC_ALLOWLIST} | {f"current_round/{f}" for f in ROUND_TARGETS}
NONFINITE = ({"$f": "nan"}, {"$f": "inf"}, {"$f": "-inf"})


def shape_failures(v: Any, shape: Any, where: str) -> list[str]:
    """`v` against one shape (exact keys at every level); the first few failures, each naming its JSON path."""
    if shape == NUM:
        ok = (isinstance(v, (int, float)) and not isinstance(v, bool)) or v in NONFINITE
    elif shape == INT:
        ok = isinstance(v, int) and not isinstance(v, bool)
    elif shape == STR:
        ok = isinstance(v, str)
    elif shape == BOOL:
        ok = isinstance(v, bool)
    elif shape == NONE:
        ok = v is None
    elif shape == "extra":                  # resolved against the card's center by the enclosing "card" shape
        return []
    elif shape == "edition":                # {"type": kind, kind: true, chips/mult/x_mult optional} (`edition_json`)
        kind = v.get("type") if isinstance(v, dict) else None
        if kind not in EDITION_KINDS:
            return [f"{where}: not an edition of a pinned kind"]
        return shape_failures(v, _shape({"type": STR, kind: ("const", True)},
                                        {"chips": NUM, "mult": NUM, "x_mult": NUM}), where)
    elif shape[0] == "card":                # the card's exact shape, then its extra against its center
        bad = shape_failures(v, shape[1], where)
        return bad or extra_failures(v["center"], v["ability"]["extra"], f"{where}.ability.extra")
    elif shape[0] == "const":
        ok = v is shape[1]
    elif shape[0] == "enum":
        ok = isinstance(v, str) and v in shape[1]
    elif shape[0] == "one":
        for alt in shape[1]:
            if not shape_failures(v, alt, where):
                return []
        return [f"{where}: matches none of its allowed shapes"]
    elif shape[0] == "list":
        if not isinstance(v, list):
            return [f"{where}: not a list"]
        bad: list[str] = []
        for i, x in enumerate(v):
            bad += shape_failures(x, shape[1], f"{where}[{i}]")
            if len(bad) >= 3:
                break
        return bad
    else:                                   # ("dict", required, optional)
        _, req, opt = shape
        if not isinstance(v, dict):
            return [f"{where}: not an object"]
        bad = [f"{where}: key {k!r} is not in the allowlist" for k in sorted(set(v) - set(req) - set(opt))]
        bad += [f"{where}: required key {k!r} is missing" for k in sorted(set(req) - set(v))]
        for k, x in v.items():
            if k in req or k in opt:
                bad += shape_failures(x, req.get(k, opt.get(k)), f"{where}.{k}")
            if len(bad) >= 3:
                break
        return bad
    return [] if ok else [f"{where}: {type(v).__name__} is not {shape if isinstance(shape, str) else shape[0]}"]


def public_schema_failures(public: dict[str, Any]) -> list[str]:
    """One expanded public record against the frozen schema (code review r1 and r2 B2), the same check at write and at
    read: only allowlisted paths; each path's value of its exact shape at every level (`PUBLIC_SHAPES`); deck and
    discard in canonical sorted (unordered) form; a per-round target only while its joker is on the board. Empty when
    it conforms."""
    if not isinstance(public, dict):
        return ["the public record is not an object"]
    targets = {f"current_round/{f}": j for f, j in ROUND_TARGETS.items()}
    bad = [f"public path {k} is not in the allowlist" for k in sorted(set(public) - set(PUBLIC_SHAPES))]
    for k in sorted(set(public) & set(PUBLIC_SHAPES)):
        bad += [f"public path {x}" for x in shape_failures(public[k], PUBLIC_SHAPES[k], k)]
    for path in MULTISET_PATHS:
        v = public.get(_key(path))
        if isinstance(v, list) and [canon(c) for c in v] != sorted(canon(c) for c in v):
            bad.append(f"public {_key(path)} is not in its unordered (sorted) form")
    jokers = public.get("areas/jokers") if isinstance(public.get("areas/jokers"), list) else []
    held = {str(j.get("center")) for j in jokers if isinstance(j, dict)}
    for k, j in targets.items():
        if k in public and j not in held:
            bad.append(f"public {k} while {j} is not held")
    return bad


def reassemble(public: dict[str, Any], hidden: dict[str, Any]) -> dict:
    """The original snapshot (JSON form) from its two parts (the inverse of `split`)."""
    d = copy.deepcopy(hidden["tree"])
    perm = hidden.get("perm") or {}
    for key, v in public.items():
        if key in perm:
            v = [v[r] for r in perm[key]]
        _put(d, _path(key), copy.deepcopy(v))
    return d


def boundary_hash(public: dict[str, Any], hidden: dict[str, Any]) -> str:
    """The engine hash of the reassembled snapshot (`Game.from_dict(...).state_hash()`; offline, checker only)."""
    from jackdaw.core.game import Game, _from_json
    return Game.from_dict(_from_json(reassemble(public, hidden))).state_hash()


class BlobStore:
    """Within-game content dedup: each part value stored once under its sha256."""

    def __init__(self) -> None:
        self.blobs: dict[str, Any] = {}

    def put(self, v: Any) -> str:
        h = sha(v)
        self.blobs.setdefault(h, v)
        return h

    def get(self, h: str) -> Any:
        return self.blobs[h]


def public_sha(parts: dict[str, str]) -> str:
    """The public record's hash: sha256 of the canonical {path: part sha256} map (a content hash of the whole part)."""
    return sha(parts)


# ------------------------------------------------------------------------------------------------ readers
def card_brief(c: dict) -> dict:
    """The decision-row view of one card: identity, key, set, cost, edition, stickers (and a playing card's rank,
    suit, enhancement and seal)."""
    base = c.get("base") or {}
    costs = c.get("costs") or {}
    out = {"sort_id": int(c["sort_id"]), "key": str(c.get("center") or ""), "set": str(c.get("set") or ""),
           "cost": costs.get("cost"), "sell_cost": costs.get("sell_cost"), "edition": c.get("edition"),
           "stickers": c.get("stickers"), "seal": c.get("seal")}
    if base:
        out.update(rank=base.get("value"), suit=base.get("suit"))
    return out


BLIND_SLOTS = ("Small", "Big", "Boss")


def next_blind_of(d: dict) -> tuple[int | None, str | None]:
    """The next blind played from a state's public blind progression (plan section 2: every decision is keyed to the
    next blind actually played): the ante and the first of Small, Big, Boss not yet defeated or skipped. Returns its
    ordinal (1-24) and cell (`A<ante>_<slot>`); (None, None) when the state names none. The checker joins both to the
    archived blinds stream (coverage field `values`)."""
    rr = d.get("round_resets") or {}
    states, ante = rr.get("blind_states") or {}, rr.get("ante")
    slot = next((s for s in BLIND_SLOTS if states.get(s) not in ("Defeated", "Skipped")), None)
    if slot is None or not isinstance(ante, int) or isinstance(ante, bool) or ante < 1:
        return None, None
    return (ante - 1) * 3 + BLIND_SLOTS.index(slot) + 1, f"A{ante}_{slot}"


def shelf_of(d: dict) -> list[dict]:
    areas = d.get("areas") or {}
    return [{"area": a, "slot": j, **card_brief(c)} for a in SHELF_AREAS for j, c in enumerate(areas.get(a) or [])]


def bits(a) -> str:
    return "".join("1" if bool(x) else "0" for x in a)


def mask_facts(last_mask) -> dict:
    """The engine's GameActionMask as recorded facts (plan 3.3: engine legality comes from these reads only)."""
    if last_mask is None:
        return {}
    em = getattr(last_mask, "entity_masks", None) or {}
    fc = getattr(last_mask, "forced_card", None)
    return {"type_mask": bits(last_mask.type_mask), "card_mask": bits(last_mask.card_mask),
            "entity_masks": {str(int(t)): bits(v) for t, v in sorted(em.items(), key=lambda x: int(x[0]))},
            "min_select": int(last_mask.min_card_select), "max_select": int(last_mask.max_card_select),
            "forced_card": None if fc is None else int(fc)}


def target_info(game, d: dict) -> dict:
    """`consumable_target_info(area, i)` (min, max, needs targets) of every held consumable and every pack card."""
    out: dict[str, list] = {}
    g = game._g  # noqa: SLF001
    for area in ("consumables", "pack_cards"):
        rows = []
        for i, c in enumerate((d.get("areas") or {}).get(area) or []):
            try:
                lo, hi, needs = g.consumable_target_info(area, i)
                rows.append({"i": i, "sort_id": int(c["sort_id"]), "key": str(c.get("center") or ""),
                             "min": int(lo), "max": int(hi), "needs": bool(needs)})
            except Exception as e:  # noqa: BLE001 (a card the engine gives no target info: recorded, not raised)
                rows.append({"i": i, "sort_id": int(c["sort_id"]), "key": str(c.get("center") or ""),
                             "error": str(e)})
        out[area] = rows
    return out


def describe(fa, index: int | None, d: dict | None, rule: str) -> dict:
    """One action resolved against the state it acts on: table index, type, entity, cards, and the sort_ids (and key)
    the entity and the cards resolve to."""
    t = int(fa.action_type)
    e = None if fa.entity_target is None else int(fa.entity_target)
    cards = None if fa.card_target is None else [int(x) for x in fa.card_target]
    out = {"index": index, "type": t, "entity": e, "cards": cards, "rule": rule, "entity_sid": None, "entity_key": "",
           "card_sids": None}
    if d is None:
        return out
    areas = d.get("areas") or {}
    area = ENTITY_AREA.get(t)
    if area is not None and e is not None and e < len(areas.get(area) or []):
        c = areas[area][e]
        out["entity_sid"], out["entity_key"] = int(c["sort_id"]), str(c.get("center") or "")
    if cards is not None:
        hand = areas.get("hand") or []
        out["card_sids"] = [int(hand[i]["sort_id"]) if i < len(hand) else None for i in cards]
    return out


def table_rows(table) -> list:
    return [[int(fa.action_type), None if fa.entity_target is None else int(fa.entity_target),
             None if fa.card_target is None else [int(x) for x in fa.card_target]] for fa in table]


# ------------------------------------------------------------------------------------------------ the capture
class Capture:
    """One game's capture. Hooks (called by `_play_seed` under an isolation assert): `decision` (kind a),
    `helper_step` (each RR78 helper step), `before_rr` / `after_rr` (around `fire_rr`), `after_ao`, `post_scripted`
    (kind c), `executed` (the main loop's step), `cashout`. `finish()` returns the records, both artifact parts and
    the fixtures."""

    def __init__(self, copy_: int, deal: int, anchors: dict[int, dict] | None = None) -> None:
        self.copy, self.deal = int(copy_), int(deal)
        self.anchors = dict(anchors or {})          # visit -> the anchor row of rr78_replay20.tsv
        self.rows: list[dict] = []
        self.shelves: list[dict] = []
        self.firings: list[dict] = []
        self.r_pairs: list[dict] = []
        self.ao: list[dict] = []
        self.executed_rows: list[dict] = []
        self.cashouts: list[dict] = []
        self.fixtures: list[dict] = []
        self.pub_store, self.hid_store = BlobStore(), BlobStore()
        self.pub_records: list[dict] = []
        self.hid_records: list[dict] = []
        self._order: dict[int, int] = {}
        self._pending: list[dict] = []
        self._rr: dict | None = None                  # the firing in progress
        self._last_shop_visit = -1
        self._after_reroll = False                    # the last executed shop action was a network Reroll
        self._reads: dict | None = None               # the loop's mask reads (bind_reads)

    def bind_reads(self, *, base) -> None:
        """The play loop's pure table-prefix read (amendment A2 item 2): `base()` is the engine base mask that RR78 and
        AO hold (`CompatGymEnv.action_masks`, the table prefix), called inside the hook's isolation assert. The
        recorder makes no wrapper or network mask call: those masks come from the loop, only when it has already
        computed them for the same engine state."""
        self._reads = {"base": base}

    # -------------------------------------------------------------------------------- rows
    def _row(self, kind: str, rw, step: int, phase: str, visit: int | None, d: dict, table, wrapper_mask, net_mask,
             proposal: dict | None) -> dict:
        game = rw.cache.game
        dj = jsonable(d)
        order = self._order.get(step, 0)
        self._order[step] = order + 1
        public, hidden = split(dj)
        schema_bad = public_schema_failures(public)
        if schema_bad:                                # refused at the write boundary: nothing goes public
            public, hidden = {}, {"tree": dj, "perm": {}}
        pparts = {k: self.pub_store.put(v) for k, v in public.items()}
        hparts = {"tree": {k: self.hid_store.put(v) for k, v in hidden["tree"].items()},
                  "perm": self.hid_store.put(hidden["perm"])}
        key = [self.copy, self.deal, int(step), order, kind]
        ref = len(self.pub_records)
        self.pub_records.append({"key": key, "parts": pparts})
        self.hid_records.append({"key": key, "parts": hparts})
        g, cr, areas = dj.get("game") or {}, dj.get("current_round") or {}, dj.get("areas") or {}
        pack = dj.get("pack")
        dollars, cap, amount = int(g.get("dollars", 0)), int(g.get("interest_cap", 0)), int(g.get("interest_amount", 1))
        no_int = bool((dj.get("modifiers") or {}).get("no_interest"))
        n_tab = len(table)
        masks = self._masks(kind, n_tab, wrapper_mask, net_mask)
        next_blind, next_cell = next_blind_of(dj)
        row = {"copy": self.copy, "deal": self.deal, "row": len(self.rows), "kind": kind, "phase": phase,
               "visit": visit, "step": int(step), "order": order,
               "ante": int((dj.get("round_resets") or {}).get("ante", 0) or 0), "blind_on_deck": g.get("blind_on_deck"),
               "blinds_beaten": int(getattr(rw, "_blinds", -1)),
               "dollars": dollars, "interest_cap": cap, "interest_amount": amount,
               "interest_now": 0 if (dollars < 5 or no_int) else amount * min(dollars // 5, cap // 5),
               "interest_next_cashout": "unavailable",
               "reroll_cost": cr.get("reroll_cost"), "free_rerolls": cr.get("free_rerolls"),
               "joker_slots": int(g.get("joker_slots", 0)), "jokers_held": len(areas.get("jokers") or []),
               "consumable_slots": int(g.get("consumable_slots", 0)),
               "consumables_held": len(areas.get("consumables") or []),
               "joker_sale_values": [(c.get("costs") or {}).get("sell_cost") for c in areas.get("jokers") or []],
               "consumable_sale_values": [(c.get("costs") or {}).get("sell_cost") for c in areas.get("consumables") or []],
               "board": [card_brief(c) for c in areas.get("jokers") or []],
               "consumables": [card_brief(c) for c in areas.get("consumables") or []],
               "shelf": shelf_of(dj),
               "pack": None if pack is None else {
                   "kind": pack.get("kind"), "choices_remaining": pack.get("choices_remaining"),
                   "return_phase": pack.get("return_phase"), "dealt": pack.get("dealt"),
                   "contents": [card_brief(c) for c in areas.get("pack_cards") or []],
                   "dealt_hand": [card_brief(c) for c in areas.get("hand") or []]},
               "proposal": proposal, "resolved": None,
               "targeting": {**mask_facts(getattr(rw.env, "last_mask", None)), **target_info(game, dj)},
               "table": table_rows(table), "base_mask": masks["base"],
               "wrapper_mask": None if wrapper_mask is None else bits(wrapper_mask[:n_tab]),
               "net_mask": None if net_mask is None else bits(net_mask[:n_tab]),
               "masks": masks, "scripted_exclusions": None,
               "next_blind": next_blind, "next_cell": next_cell,
               "public_ref": ref, "public_sha256": public_sha(pparts)}
        if schema_bad:
            row["public_schema_failures"] = schema_bad
        self.rows.append(row)
        self._pending.append(row)
        return row

    def _masks(self, kind: str, n_tab: int, wrapper_mask, net_mask) -> dict:
        """The three mask layers as separate facts (plan 3.3; amendment A2 item 2): `base` the engine base mask at this
        boundary, copied through the loop's pure table-prefix read (every table entry is engine-legal); `wrapper` the
        wrapper's mask only when the loop already computed it for this engine state (kind a; the last kind b row after
        RR78's steps; kind c), else None (not applicable: the rules read None as no such layer); `network` the policy
        mask `m` used for the decision at kind a and "not_applicable" at the scripted kinds b and c. `base_prefix` is
        True when the base mask read is exactly the table prefix; `base_read` False only when no read was bound (a
        hand-made row in a test)."""
        reads = self._reads
        if reads is not None:
            raw = [bool(x) for x in reads["base"]()]
            base, prefix = bits(raw[:n_tab]), (not any(raw[n_tab:]) and len(raw) >= n_tab)
        else:
            base, prefix = "1" * n_tab, True
        return {"base": base, "base_prefix": bool(prefix), "base_read": reads is not None,
                "wrapper": None if wrapper_mask is None else bits(wrapper_mask[:n_tab]),
                "network": bits(net_mask[:n_tab]) if (kind == "a" and net_mask is not None) else "not_applicable"}

    def _shelf_row(self, row: dict, reason: str) -> None:
        self.shelves.append({"row": row["row"], "step": row["step"], "order": row["order"], "kind": row["kind"],
                             "visit": row["visit"], "reason": reason, "dollars": row["dollars"],
                             "offers": row["shelf"]})

    def _resolve(self, step: int, desc: dict) -> None:
        for r in self._pending:
            assert r["step"] == int(step), \
                f"capture: row {r['row']} (step {r['step']}) resolved by an action at step {step} (deal {self.deal})"
            r["resolved"] = desc
        self._pending = []
        self.executed_rows.append({"step": int(step), **desc})

    # -------------------------------------------------------------------------------- hooks
    def decision(self, rw, *, step: int, phase: str, visit: int, d: dict, table, wrapper_mask, net_mask,
                 proposal: int) -> None:
        """Kind a: a network decision in `shop` or `pack_opening`, before its action."""
        pack = d.get("pack")
        in_visit = phase == "shop" or (pack is not None and pack.get("return_phase") == "shop")
        fa = table[int(proposal)] if int(proposal) < len(table) else None
        prop = None if fa is None else describe(fa, int(proposal), d, "")
        row = self._row("a", rw, step, phase, visit if in_visit else None, d, table, wrapper_mask, net_mask, prop)
        if phase == "shop":
            if visit != self._last_shop_visit:
                self._shelf_row(row, "entry")
                self._last_shop_visit = visit
            elif self._after_reroll:
                self._shelf_row(row, "after_network_reroll")
            if prop is not None and prop["type"] == NEXT_ROUND:
                self._shelf_row(row, "proposed_exit")
        self._after_reroll = False

    def before_rr(self, rw, *, step: int, visit: int, d: dict) -> None:
        """Before `fire_rr`: the firing's key, and the lossless pre-firing snapshot when this visit is an anchor."""
        last = self.rows[-1]
        assert last["kind"] == "a" and last["step"] == int(step), f"capture: RR78 fired without its exit row (deal {self.deal})"
        self._rr = {"visit": int(visit), "step": int(step), "helpers": [], "last_reroll": False, "k": 0,
                    "rows": {0: last["row"]}}
        if int(visit) in self.anchors:
            self._rr["fixture"] = {"schema": FIXTURE_SCHEMA, "copy": self.copy, "deal": self.deal, "visit": int(visit),
                                   "step": int(step), "anchor": self.anchors[int(visit)],
                                   "pre_hash": rw.cache.game.state_hash(), "snapshot": jsonable(d)}

    def helper_step(self, rw, *, step: int, d: dict, fa, label: str) -> None:
        """Before each RR78 helper step (reroll, sale, buy): a kind b row first when the previous step was a reroll."""
        rr = self._rr
        assert rr is not None, "capture: an RR78 helper step outside a firing"
        table = rw.action_table
        if rr["last_reroll"]:
            row = self._row("b", rw, step, "shop", rr["visit"], d, table, None, None, None)
            row["rr_k"] = rr["k"]
            rr["rows"][rr["k"]] = row["row"]
            self._shelf_row(row, "after_rr78_reroll")
        index = next((i for i, x in enumerate(table) if x is fa), None)
        if index is None:
            index = next((i for i, x in enumerate(table) if x == fa), None)
        desc = describe(fa, index, d, label)
        rr["helpers"].append({"step": int(step), **desc})
        self._resolve(step, desc)
        rr["last_reroll"] = int(fa.action_type) == REROLL
        if rr["last_reroll"]:
            rr["k"] += 1

    def after_rr(self, rw, *, step: int, d: dict, fired, wrapper_mask=None) -> None:
        """After `fire_rr` returns (`step`: the step counter after the firing): the last post-reroll shelf (with the
        wrapper mask the loop computed after RR78's steps, A2 item 2), the firing record with each evaluation's reroll
        count and next decision, R's scalar pair rows, the fixture."""
        rr = self._rr
        assert rr is not None
        if rr["last_reroll"]:
            row = self._row("b", rw, step, "shop", rr["visit"], d, rw.action_table, wrapper_mask, None, None)
            row["rr_k"] = rr["k"]
            rr["rows"][rr["k"]] = row["row"]
            self._shelf_row(row, "after_rr78_reroll")
        key = f"{self.copy}:{self.deal}:{rr['visit']}:{rr['step']}"
        n_rr = len(fired.rerolls)
        evals = []
        for k, ev in enumerate(fired.evals):
            nxt = "reroll" if k < n_rr else ("trade" if fired.swap_k == k else f"stop:{fired.stop}")
            erow = {c: v for c, v in (ev.row or {}).items()
                    if (isinstance(v, (int, float, str, bool)) or v is None) and c not in EVAL_TIMING}
            evals.append({"k": k, "rerolls_before": k, "outcome": ev.outcome, "next": nxt,
                          "decision_row": rr["rows"].get(k), "pairs": len(ev.pairs), "eval": erow})
            if rr["rows"].get(k) is not None:            # R's ineligible classes and RR78's next decision (plan 3.3)
                self.rows[rr["rows"][k]]["scripted_exclusions"] = {
                    "rule": "RR78", "firing": key, "k": k, "outcome": ev.outcome, "next": nxt,
                    "inel": {c[len("inel_"):]: erow.get(c) for c in sorted(erow) if c.startswith("inel_")}}
            for p in ev.pairs:
                self.r_pairs.append({"firing": key, "k": k, **{c: p.get(c) for c in R_PAIR_FIELDS}})
        hashes = [h for _, h in fired.trace]
        assert len(hashes) == len(rr["helpers"]), \
            f"capture: {len(rr['helpers'])} helper steps but {len(hashes)} trace entries (deal {self.deal})"
        helpers = [{**h, "hash_after": hashes[i], "trace_index": fired.trace[i][0]} for i, h in enumerate(rr["helpers"])]
        for r in self.rows:
            if r["kind"] == "b" and r.get("rr_firing") is None and r["row"] in rr["rows"].values():
                r["rr_firing"] = key
                k = r["rr_k"]
                r["rr_next"] = evals[k]["next"] if k < len(evals) else None
        self.rows[rr["rows"][0]]["rr_firing"] = key
        self.firings.append({"key": key, "copy": self.copy, "deal": self.deal, "visit": rr["visit"],
                             "step": rr["step"], "stop": fired.stop, "evaluations": len(fired.evals),
                             "rerolls": n_rr, "swap_k": fired.swap_k, "spend": fired.spend, "steps": fired.steps,
                             "evals": evals, "helpers": helpers})
        if "fixture" in rr:
            self.fixtures.append({**rr["fixture"], "firing": key, "stop": fired.stop, "rerolls": n_rr,
                                  "helper_trace": helpers})
        self._rr = None

    def after_ao(self, rw, *, step: int, visit: int, table_before, d_before: dict, d_after: dict, fired) -> None:
        """After `jor.fire` (`step`: the step counter before its swaps): each swap resolved by the pre-AO table (a swap
        leaves the table's entries unchanged: their count depends on the number of jokers only) and the moving
        joker's id on the board as the swaps go."""
        sids = [int(c["sort_id"]) for c in (d_before.get("areas") or {}).get("jokers") or []]
        for n, (a, _h) in enumerate(fired.trace):
            fa = table_before[int(a)]
            t, e = int(fa.action_type), int(fa.entity_target)
            assert t in (SWAP_L, SWAP_R), f"capture: AO step {t} is not a swap (deal {self.deal})"
            desc = {"index": int(a), "type": t, "entity": e, "cards": None, "rule": "AO", "entity_sid": sids[e],
                    "entity_key": "", "card_sids": None}
            self._resolve(step + n, desc)
            j = e - 1 if t == SWAP_L else e + 1
            sids[e], sids[j] = sids[j], sids[e]
        after = [int(c["sort_id"]) for c in (d_after.get("areas") or {}).get("jokers") or []]
        assert sids == after, f"capture: AO swaps do not reproduce the board (deal {self.deal}, step {step})"
        self.ao.append({"step": int(step), "visit": int(visit), "reason": fired.reason, "swaps": fired.swaps,
                        "changed": bool(fired.changed)})

    def post_scripted(self, rw, *, step: int, visit: int, d: dict, table, wrapper_mask) -> None:
        """Kind c: the state after RR78 and AO, before NextRound executes."""
        row = self._row("c", rw, step, "shop", visit, d, table, wrapper_mask, None, None)
        self._shelf_row(row, "post_scripted_exit")

    def executed(self, *, step: int, phase: str, table, a: int, rule: str, d: dict | None) -> None:
        """The main loop's step, before `env.step`: resolves the pending rows; notes a CashOut's step."""
        fa = table[int(a)] if int(a) < len(table) else None
        if fa is None:
            return
        if self._pending or phase in ("shop", "pack_opening"):
            self._resolve(step, describe(fa, int(a), d, rule))
        if phase == "shop":
            self._after_reroll = int(fa.action_type) == REROLL

    def cashout(self, *, step: int, interest: int) -> None:
        self.cashouts.append({"step": int(step), "interest": int(interest)})

    # -------------------------------------------------------------------------------- finish
    def finish(self) -> dict:
        """The game's records, the two artifact parts and the fixtures (each a JSON-ready dict)."""
        for r in self.rows:
            nxt = next((c for c in self.cashouts if c["step"] > r["step"]), None)
            r["interest_next_cashout"] = "unavailable" if nxt is None else nxt["interest"]
        records = {"schema": RECORDS_SCHEMA, "copy": self.copy, "deal": self.deal, "decisions": self.rows,
                   "shelves": self.shelves, "rr_firings": self.firings, "r_pairs": self.r_pairs, "ao_firings": self.ao,
                   "executed": self.executed_rows, "cashouts": self.cashouts, "offers": offer_fates(self)}
        public = {"schema": SCHEMA + "/public", "copy": self.copy, "deal": self.deal, "records": self.pub_records,
                  "blobs": self.pub_store.blobs}
        bad = public_doc_failures(jsonable(public))   # the write boundary runs the reader's validator (r2 B2)
        assert not bad, f"capture: the public part fails its schema at write (deal {self.deal}): {bad[:3]}"
        hidden = {"schema": SCHEMA + "/hidden", "copy": self.copy, "deal": self.deal, "records": self.hid_records,
                  "blobs": self.hid_store.blobs}
        return {"records": records, "public": public, "hidden": hidden, "fixtures": self.fixtures}


EVAL_TIMING = ("seconds",)          # wall-clock fields of an R evaluation: never recorded (code review r1 point 19)
R_PAIR_FIELDS = ("i", "slot", "sell_key", "sell_sid", "buy_key", "buy_sid", "cost", "sell_value", "a", "status",
                 "mean_old", "mean_new", "wins", "r", "lb", "passes")
# R's best pair as its archived rr_log evaluation row reports it (replacement_rule.py `evaluate`): rr_log field -> pair
# field. The means are rounded to R_MEAN_PLACES there; every other scalar is the pair's own value.
R_BEST_FIELDS = {"sell_key": "sell_key", "buy_key": "buy_key", "sell_index": "i", "buy_slot": "slot",
                 "sell_sid": "sell_sid", "buy_sid": "buy_sid", "cost": "cost", "sell_value": "sell_value", "a": "a",
                 "mean_old": "mean_old", "mean_new": "mean_new", "r": "r", "lb": "lb", "wins": "wins"}
R_MEAN_PLACES = 6
R_STATS = ("cost", "sell_value", "a", "mean_old", "mean_new", "wins", "r", "lb")   # finite on every scored pair
R_RANK_STATS = ("mean_new", "lb")                  # the ranking's statistics: present on every scored pair


def r_rank(p: dict):
    """R's ranking of scored pairs (replacement_rule.py `rank`): the highest mean score, then the lower bound, then
    the joker index and shelf slot."""
    return (-float(p["mean_new"]), -float(p["lb"]), p.get("i") or 0, p.get("slot") or 0)


def best_pair_failures(ev: dict, pairs: list[dict]) -> tuple[dict | None, list[str]]:
    """R's best pair of one evaluation's captured pair rows, reconciled with the archived rr_log row `ev` (code review
    r3 item 11): every scored pair (status pass or fail) has its ranking statistics (R_RANK_STATS), every statistic
    it holds finite (R_STATS), and `passes` equal to status "pass";
    the best (the best passing pair by `r_rank`, else the best scored pair) has the archived identity (sell index,
    buy slot, both sort IDs and keys) and every best-pair scalar the row reports (the means at R_MEAN_PLACES).
    Returns (best pair or None, failures)."""
    import math
    bad: list[str] = []
    scored = [p for p in pairs if p.get("status") in ("pass", "fail")]
    for p in scored:
        if not all(c in p for c in R_RANK_STATS) or not all(
                isinstance(p[c], (int, float)) and not isinstance(p[c], bool) and math.isfinite(p[c])
                for c in R_STATS if c in p):
            bad.append(f"pair {p.get('i')}/{p.get('slot')}: a statistic is missing or not finite")
        if p.get("passes") is not (p.get("status") == "pass"):
            bad.append(f"pair {p.get('i')}/{p.get('slot')}: status {p.get('status')!r} disagrees with passes")
    if bad:
        return None, bad
    passing = sorted((p for p in scored if p["passes"]), key=r_rank)
    best = passing[0] if passing else (sorted(scored, key=r_rank)[0] if scored else None)
    want = {c: ev.get(c) for c in R_BEST_FIELDS if ev.get(c) not in ("", None)}
    if best is None:
        return None, ([f"the archive names a best pair ({sorted(want)[:3]}) and no pair is scored"] if want else [])
    for c, v in want.items():
        got = best.get(R_BEST_FIELDS[c])
        if c in ("sell_key", "buy_key"):
            same = str(got) == str(v)
        else:
            try:
                g = round(float(got), R_MEAN_PLACES) if c in ("mean_old", "mean_new") else float(got)
                same = g == float(v)
            except (TypeError, ValueError):
                same = False
        if not same:
            bad.append(f"best pair {c}: {str(got)[:24]} is not the archived {str(v)[:24]}")
    return best, bad


def offer_fates(cap: Capture) -> list[dict]:
    """Every offer instance (shelf card, pack, voucher, pack card) by sort_id: the decision rows where it was shown,
    the cash at each, its fate events in order, and its fate (the last event): bought, opened, redeemed, picked,
    rerolled_away, left_at_exit (a voucher or pack shown again in a later visit takes its later event), not_picked, or
    unknown. A fate is a retrospective label, never a trigger input."""
    seen: dict[int, dict] = {}
    rows_at: dict[int, list[dict]] = {}
    for r in cap.rows:
        rows_at.setdefault(r["step"], []).append(r)
        items = [(o["area"], o) for o in r["shelf"]] + \
                [("pack_cards", c) for c in ((r["pack"] or {}).get("contents") or [])]
        for area, o in items:
            e = seen.setdefault(o["sort_id"], {"sort_id": o["sort_id"], "area": area, "key": o["key"], "set": o["set"],
                                               "points": [], "events": []})
            e["points"].append({"row": r["row"], "step": r["step"], "order": r["order"], "kind": r["kind"],
                                "visit": r["visit"], "slot": o.get("slot"), "dollars": r["dollars"]})
    act_fate = {BUY: "bought", BUY_AND_USE: "bought", OPEN: "opened", REDEEM: "redeemed", PICK: "picked"}
    for x in cap.executed_rows:
        t, sid = x["type"], x["entity_sid"]
        if t in act_fate:
            if sid in seen:
                seen[sid]["events"].append([x["step"], act_fate[t]])
            continue
        if t not in (REROLL, NEXT_ROUND, SKIP_PACK) or not rows_at.get(x["step"]):
            continue
        last = rows_at[x["step"]][-1]
        if t == REROLL:
            gone, fate = [o["sort_id"] for o in last["shelf"] if o["area"] == "shop_jokers"], "rerolled_away"
        elif t == NEXT_ROUND:
            gone, fate = [o["sort_id"] for o in last["shelf"]], "left_at_exit"
        else:
            gone, fate = [c["sort_id"] for c in ((last["pack"] or {}).get("contents") or [])], "not_picked"
        for sid in gone:
            if sid in seen:
                seen[sid]["events"].append([x["step"], fate])
    for e in seen.values():
        if not e["events"] and e["area"] == "pack_cards":
            e["events"].append([None, "not_picked"])          # the pack closed after its last pick
        e["fate"] = e["events"][-1][1] if e["events"] else "unknown"
        e["fate_step"] = e["events"][-1][0] if e["events"] else None
    return sorted(seen.values(), key=lambda e: e["sort_id"])


# ------------------------------------------------------------------------------------------------ anchors, files
def anchors_for(copy_: int, deal: int) -> dict[int, dict]:
    """The RR78 replay anchors of one game (lists/rr78_replay20.tsv, pinned sha256), keyed by visit."""
    import rust_scripted_shop as rss
    return {int(r["visit"]): dict(r) for r in rss.round32_list("rr78_replay20")
            if int(r["copy"]) == int(copy_) and int(r["deal"]) == int(deal)}


def copy_of(agent: str) -> int:
    import re
    m = re.fullmatch(r"shop13c_s([123])\+ov2", agent)
    if m is None:
        raise SystemExit(f"Round 32: {agent} is not a shop13c copy")
    return int(m.group(1))


PART_DIRS = {"records": "records", "public": "public", "hidden": "hidden", "fixtures": "fixtures"}


def write_parts(base, agent: str, deal: int, out: dict) -> dict[str, dict]:
    """Write one game's capture to `base/<part>/<agent>_<deal>.json.gz` (each part in its own directory: the scorer's
    loader reads `public/` only; `fixtures/` only when the game has a fixture), atomically, before the game's line.
    Returns {part: {"file", "sha256", "bytes"}} for the line."""
    import gzip
    import os
    from pathlib import Path
    got = {}
    for part, sub in PART_DIRS.items():
        v = out[part]
        if part == "fixtures" and not v:
            continue
        d = Path(base) / sub
        d.mkdir(parents=True, exist_ok=True)
        name = f"{agent}_{int(deal)}.json.gz"
        tmp = d / f".{name}.tmp"
        raw = gzip.compress(json.dumps(v, separators=(",", ":")).encode(), mtime=0)   # reproducible bytes
        tmp.write_bytes(raw)
        os.replace(tmp, d / name)
        got[part] = {"file": f"{sub}/{name}", "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw)}
    return got


def load_public(path) -> dict:
    """The scorer's loader: a public part only. Refuses a file under another directory, and any document that fails
    `public_doc_failures` (the same validator the capture runs at write), so it never returns a byte outside the
    allowlist."""
    import gzip
    from pathlib import Path
    p = Path(path)
    if p.parent.name != PART_DIRS["public"]:
        raise PermissionError(f"{p}: the scorer reads public parts only")
    try:
        doc = json.loads(gzip.decompress(p.read_bytes()))
    except (OSError, ValueError, EOFError) as e:
        raise PermissionError(f"{p}: not a gzip JSON part ({type(e).__name__})") from None
    if not isinstance(doc, dict) or doc.get("schema") != SCHEMA + "/public":
        raise PermissionError(f"{p}: not a public part ({doc.get('schema') if isinstance(doc, dict) else doc!r:.40})")
    if bad := public_doc_failures(doc):              # the read boundary (code review r1 and r2 B2)
        raise PermissionError(f"{p}: the public part does not conform to the frozen schema: {bad[0]}")
    return doc


PUBLIC_DOC_KEYS = ("schema", "copy", "deal", "records", "blobs")
RECORD_KEYS = ("key", "parts")
KINDS = ("a", "b", "c")


def _hex64(h) -> bool:
    return isinstance(h, str) and len(h) == 64 and all(c in "0123456789abcdef" for c in h)


def public_doc_failures(doc: dict) -> list[str]:
    """A public part document against the frozen schema, at every level (code review r2 B2): exactly the keys
    `PUBLIC_DOC_KEYS`; integer copy and deal; every record exactly `{"key", "parts"}` with the key
    `[copy, deal, step, order, kind]` of this game and `parts` mapping allowlisted paths to stored blob hashes; the
    blob store exactly the referenced hashes (an unreferenced blob is refused), each blob's key the sha256 of its value;
    and every expanded record conforming to `public_schema_failures`. Empty when the document conforms."""
    if not isinstance(doc, dict):
        return ["the public part is not an object"]
    bad = [f"top-level key {k!r} is not in the allowlist" for k in sorted(set(doc) - set(PUBLIC_DOC_KEYS))]
    bad += [f"top-level key {k!r} is missing" for k in PUBLIC_DOC_KEYS if k not in doc]
    if bad:
        return bad
    if doc["schema"] != SCHEMA + "/public" or not all(
            isinstance(doc[k], int) and not isinstance(doc[k], bool) for k in ("copy", "deal")):
        bad.append("the schema tag, copy or deal is malformed")
    blobs, records = doc["blobs"], doc["records"]
    if not isinstance(blobs, dict) or not isinstance(records, list):
        return bad + ["no blob store or record list"]
    bad += [f"blob {str(h)[:12]} does not hash to its key" for h, v in blobs.items() if not _hex64(h) or sha(v) != h]
    used: set[str] = set()
    for i, r in enumerate(records):
        if not isinstance(r, dict) or set(r) != set(RECORD_KEYS):
            bad.append(f"record {i}: its envelope is not exactly {list(RECORD_KEYS)}")
            continue
        key, parts = r["key"], r["parts"]
        if not (isinstance(key, list) and len(key) == 5 and key[:2] == [doc["copy"], doc["deal"]] and
                all(isinstance(x, int) and not isinstance(x, bool) and x >= 0 for x in key[2:4]) and key[4] in KINDS):
            bad.append(f"record {i}: its key {str(key)[:80]} is not [copy, deal, step, order, kind] of this game")
        if not isinstance(parts, dict) or not all(isinstance(h, str) and h in blobs for h in parts.values()):
            bad.append(f"record {i} names a part that is not stored")
            continue
        used |= set(parts.values())
        bad += [f"record {i}: {x}" for x in public_schema_failures({k: blobs[h] for k, h in parts.items()})]
        if len(bad) > 20:
            break
    if extra := sorted(set(blobs) - used):
        bad.append(f"{len(extra)} stored blobs are referenced by no record (first {str(extra[0])[:12]})")
    return bad


def load_part(path) -> dict:
    """A records, hidden or fixtures part (checker and rules). A public part is read only through `load_public`."""
    import gzip
    from pathlib import Path
    if Path(path).parent.name == PART_DIRS["public"]:
        raise PermissionError(f"{path}: a public part is read through load_public (its schema is enforced there)")
    return json.loads(gzip.open(path, "rt").read())


def record_state(public_doc: dict, hidden_doc: dict | None, i: int) -> tuple[dict, dict | None]:
    """Record i's public part (and hidden part, checker only) expanded from the blob stores."""
    pr = public_doc["records"][i]
    pub = {k: public_doc["blobs"][h] for k, h in pr["parts"].items()}
    if hidden_doc is None:
        return pub, None
    hr = hidden_doc["records"][i]
    assert hr["key"] == pr["key"], f"artifact record {i}: public key {pr['key']} != hidden key {hr['key']}"
    hid = {"tree": {k: hidden_doc["blobs"][h] for k, h in hr["parts"]["tree"].items()},
           "perm": hidden_doc["blobs"][hr["parts"]["perm"]]}
    return pub, hid
