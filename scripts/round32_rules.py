"""Round 32 rules (round32_plan.md v4 sections 3.3, 3.4, 4, 6.5 and 7; build brief deliverable 5).

Pure functions of recorded facts. A trigger or choice reads only a decision row (`round32_capture` records) and that
row's public artifact part (section 2's allowlist); offer fates and the K13 exit label are retrospective labels, read
only by the qualifying walk, never by a trigger. Nothing here plays, simulates or reads a hidden part.

- **Shared terms (4.2):** T* (`t_star`), preferred rank and suit (`preferred`), fits T* (`fits`), the targeted-tuple
  resolver U_T (`resolve`, from the captured card mask, target counts and forced card), L_T, L_S, L_V.
- **Rules K1-K13 (4.3):** `evaluate(rule, row, state)` -> an `Eval` (selects an offer or a pick, does not apply, or
  unknown).
- **The qualifying walk (4.1):** `walk(rule, window, game)` -> the certain and possible qualifying points of a game.
- **Phase 1 (3.4, 6.5, 7):** the conversion table recomputed from the world's outcomes (`conversion_table`), exposure
  counts and E_max within the horizon (provisional) and over all later cells with certain/possible bounds, appearance,
  recurrence, the winner ledger and W_1 (the roster test), the early rows and the statuses (`phase1_table`).
- **Mask facts (3.3):** `action_facts(row, type, entity, cards)` (legality, table, base and network
  membership, the scripted decision, each separately) and `mask_class`, derived from them.
- **Readouts (3.4):** `readouts(games)` by scope (the 1,500-game sample as rates, the Ante 8 Boss census as exact
  counts), copy, next-blind ante and comparison group; `phase1_estimates` (E_max at the design weights, the 2.0236
  ratio sensitivity, the deal-cluster bootstrap, K11's voucher-list share).

A game here is {"copy", "deal", "records" (the capture's records part), "states" (row id -> the row's public part),
"label" (its sample.tsv row)}; `load_game` builds one from a Round 32 output.
"""
from __future__ import annotations

import functools
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable

import round32_capture as rc

FLOOR = 0.363029                      # win-rate points (plan section 7)
WORLD_GAMES = 3000
MIN_DEALS = 10
CELLS = ("Small", "Big", "Boss")
A8_BOSS = 23                          # the 24th blind's ordinal
WINDOWS = {"early": (2, 3), "mid": (4, 6), "late": (7, 8)}
RULES = tuple(f"K{i}" for i in range(1, 14))
PURCHASE = ("K1", "K2", "K4", "K5", "K7", "K9", "K11", "K13")
PACK = ("K3", "K6", "K8", "K10")
K11_ANY = "K11_any"                   # K11 with any voucher: a readout (the list's share), never a rule
# jd@v0.2.3 crates/jackdaw-core/src/hand_eval.rs:16-29 (enum HandType): the canonical engine hand order.
HAND_ORDER = ("Flush Five", "Flush House", "Five of a Kind", "Straight Flush", "Four of a Kind", "Full House", "Flush",
              "Straight", "Three of a Kind", "Two Pair", "Pair", "High Card")
PLANET = {"High Card": "c_pluto", "Pair": "c_mercury", "Two Pair": "c_uranus", "Three of a Kind": "c_venus",
          "Straight": "c_saturn", "Flush": "c_jupiter", "Full House": "c_earth", "Four of a Kind": "c_mars",
          "Straight Flush": "c_neptune", "Five of a Kind": "c_planet_x", "Flush House": "c_ceres",
          "Flush Five": "c_eris"}
SUIT_ORDER = ("Spades", "Hearts", "Diamonds", "Clubs")
RANK_GROUP = ("High Card", "Pair", "Two Pair", "Three of a Kind", "Full House", "Four of a Kind", "Five of a Kind")
ENHANCERS = ("c_magician", "c_empress", "c_heirophant", "c_lovers", "c_chariot", "c_justice", "c_devil", "c_tower")
SUIT_TAROT = {"c_star": "Diamonds", "c_moon": "Clubs", "c_sun": "Hearts", "c_world": "Spades"}
L_T = ("c_magician", "c_empress", "c_heirophant", "c_lovers", "c_chariot", "c_justice", "c_strength", "c_hanged_man",
       "c_death", "c_devil", "c_tower", "c_star", "c_moon", "c_sun", "c_world")
L_S = ("c_black_hole", "c_familiar", "c_grim", "c_incantation", "c_talisman", "c_deja_vu", "c_trance", "c_medium",
       "c_cryptid", "c_aura")
SEAL_SPECTRALS = ("c_talisman", "c_deja_vu", "c_trance", "c_medium")
L_V = ("v_grabber", "v_wasteful", "v_paint_brush", "v_crystal_ball", "v_seed_money", "v_reroll_surplus",
       "v_clearance_sale", "v_overstock_norm", "v_telescope", "v_planet_merchant", "v_tarot_merchant", "v_hone",
       "v_magic_trick")
PACK_KINDS = ("Celestial", "Arcana", "Standard", "Spectral", "Buffoon")
STONE = "m_stone"
UNKNOWN_SET = "unknown"


# ------------------------------------------------------------------------------------------------ card sets
@functools.lru_cache(maxsize=1)
def center_sets() -> dict[str, str]:
    """{center key: its set} from the installed engine's centers.json, refused (ValueError) unless the file's bytes
    are the pinned table the capture checks (`round32_capture.CENTERS_SHA256`). The Rust public snapshot carries no
    card set, so the capture's briefs leave it blank (fix brief F); the center key it does carry names it."""
    import hashlib
    import json
    from jackdaw.engine import data
    raw = (data.DATA_DIR / "centers.json").read_bytes()
    if hashlib.sha256(raw).hexdigest() != rc.CENTERS_SHA256:
        raise ValueError("jackdaw centers.json is not the pinned center table (round32_capture.CENTERS_SHA256)")
    return {k: str(c.get("set") or UNKNOWN_SET) for k, c in json.loads(raw).items() if isinstance(c, dict)}


def card_set(key) -> str:
    """A card's set from its center key; `unknown` for an empty key or a center the table gives no set."""
    return center_sets().get(str(key or ""), UNKNOWN_SET)


def with_sets(rec: dict) -> dict:
    """Fills `set` on every card brief of a records part (decision rows' board, consumables, shelf and pack cards; the
    shelves log; the offer ledger) from its center key, in place. A captured non-empty set that is not the table's is
    refused (ValueError)."""
    def briefs():
        for r in rec.get("decisions") or []:
            yield from (*(r.get("board") or []), *(r.get("consumables") or []), *(r.get("shelf") or []))
            pk = r.get("pack") or {}
            yield from (*(pk.get("contents") or []), *(pk.get("dealt_hand") or []))
        for s in rec.get("shelves") or []:
            yield from s.get("offers") or []
        yield from rec.get("offers") or []
    for c in briefs():
        want = card_set(c.get("key"))
        if c.get("set") not in (None, "", want):
            raise ValueError(f"card {c.get('sort_id')} ({c.get('key')!r}): captured set {c['set']!r} is not the "
                             f"center table's {want!r}")
        c["set"] = want
    return rec


# ------------------------------------------------------------------------------------------------ public facts
def pack_kind(key: str) -> str:
    """A booster's kind from its key (p_<kind>_<size>_<n>)."""
    k = str(key).split("_")[1] if str(key).startswith("p_") else ""
    return {"celestial": "Celestial", "arcana": "Arcana", "standard": "Standard", "spectral": "Spectral",
            "buffoon": "Buffoon"}.get(k, k)


def card_rank(c: dict) -> int | None:
    base = c.get("base") or {}
    if not base or c.get("center") == STONE:
        return None
    return int(base["id"]) if base.get("id") is not None else None


def card_suit(c: dict) -> str | None:
    base = c.get("base") or {}
    if not base or c.get("center") == STONE:
        return None
    return base.get("suit")


def pool(state: dict) -> list[dict]:
    """The public card pool: deck, hand and discard (an unordered multiset)."""
    return [*(state.get("areas/deck") or []), *(state.get("areas/hand") or []), *(state.get("areas/discard") or [])]


def t_star(state: dict) -> str | None:
    """T*: the hand type with the most `played` in the displayed hand table; ties by higher level, then canonical
    engine hand order."""
    hands = state.get("hands") or {}
    if not hands:
        return None
    return max(hands, key=lambda h: (int(hands[h].get("played", 0)), int(hands[h].get("level", 0)),
                                     -HAND_ORDER.index(h)))


def preferred(state: dict) -> tuple[int | None, str | None]:
    """(preferred rank id, preferred suit) from the non-Stone public pool: the most common rank (ties to the higher)
    and suit (ties Spades, Hearts, Diamonds, Clubs); (None, None) without a ranked card."""
    ranks, suits = {}, {}
    for c in pool(state):
        r, s = card_rank(c), card_suit(c)
        if r is not None:
            ranks[r] = ranks.get(r, 0) + 1
        if s is not None:
            suits[s] = suits.get(s, 0) + 1
    if not ranks:
        return None, None
    rank = max(ranks, key=lambda r: (ranks[r], r))
    suit = max(suits, key=lambda s: (suits[s], -SUIT_ORDER.index(s))) if suits else None
    return rank, suit


def straight_window(state: dict) -> tuple[int, ...] | None:
    """The five-rank window (ace-low allowed) with the highest distinct-rank coverage in the pool, ties to the higher
    closing rank; None without a ranked card."""
    present = {card_rank(c) for c in pool(state)} - {None}
    if not present:
        return None
    best = None
    for close in range(5, 15):
        win = tuple(14 if r == 1 else r for r in range(close - 4, close + 1))
        cov = len(set(win) & present)
        if best is None or (cov, close) > (best[0], best[1]):
            best = (cov, close, win)
    return best[2]


def fits(c: dict, state: dict, ctx: dict | None = None) -> bool:
    """Fits T* (a playing card; plan 4.2)."""
    ctx = ctx or context(state)
    t, rank, suit, win = ctx["t_star"], ctx["rank"], ctx["suit"], ctx["window"]
    r, s = card_rank(c), card_suit(c)
    if t is None or r is None:
        return False
    if t == "High Card":
        ranks = [x for x in (card_rank(y) for y in pool(state)) if x is not None]
        return bool(ranks) and r == max(ranks)
    rank_test = rank is not None and r == rank
    suit_test = suit is not None and s == suit
    win_test = win is not None and r in win
    if t in RANK_GROUP:
        return rank_test
    if t == "Straight":
        return win_test
    if t == "Flush":
        return suit_test
    if t == "Straight Flush":
        return win_test or suit_test
    return rank_test or suit_test                      # Flush House, Flush Five


def context(state: dict) -> dict:
    rank, suit = preferred(state)
    return {"t_star": t_star(state), "rank": rank, "suit": suit, "window": straight_window(state)}


# ------------------------------------------------------------------------------------------------ legality facts
def entity_legal(row: dict, t: int, e: int) -> bool | None:
    """Engine legality of (type, entity) from the row's captured GameActionMask (None: the facts are missing)."""
    tg = row.get("targeting") or {}
    tm = tg.get("type_mask")
    if tm is None:
        return None
    if t >= len(tm) or tm[t] != "1":
        return False
    em = (tg.get("entity_masks") or {}).get(str(t))
    if em is None:
        return None
    return e < len(em) and em[e] == "1"


def in_table(row: dict, t: int, e: int | None, cards=None) -> int | None:
    for i, (tt, ee, cc) in enumerate(row.get("table") or []):
        if tt == t and ee == e and (cards is None or (cc or []) == list(cards)):
            return i
    return None


@dataclass(frozen=True)
class Tuple_:
    status: str                       # "tuple" (a legal preferred tuple), "untargeted", "unavailable", "unknown"
    cards: tuple[int, ...] = ()


def legal_tuples(row: dict, area: str, e: int) -> list[tuple[int, ...]] | None:
    """Every engine-legal target tuple of the consumable at `area`[e], from captured facts only: the hand positions
    the card mask allows, the consumable's min and max targets, the forced card. Aura reports no targets to
    `consumable_target_info`, and the project's table (`compat_env` AURA_EXPAND) offers it on each hand card without
    an edition; its tuples are those. None when the facts are missing."""
    tg = row.get("targeting") or {}
    info = next((x for x in tg.get(area) or [] if x.get("i") == e), None)
    cm = tg.get("card_mask")
    if info is None or "error" in info or cm is None:
        return None
    hand = ((row.get("pack") or {}).get("dealt_hand")) or []
    if not info["needs"]:
        if info.get("key") == "c_aura":                 # compat_env AURA_EXPAND (edit c): one entry per unedited card
            return [(i,) for i, c in enumerate(hand) if not c.get("edition")]
        return [()]
    lo, hi = max(int(info["min"]), 1), int(info["max"])
    if len(cm) != len(hand):
        return None
    sel = [i for i, b in enumerate(cm) if b == "1"]
    forced = tg.get("forced_card")
    out = []
    for n in range(lo, hi + 1):
        for comb in itertools.combinations(sel, n):
            if forced is not None and forced not in comb:
                continue
            out.append(comb)
    return out


def next_rank(r: int) -> int:
    return 2 if r == 14 else r + 1


def resolve(key: str, row: dict, area: str, e: int, ctx: dict) -> Tuple_:
    """U_T (plan 4.2, Sol r2 R2-4) for the consumable `key` at `area`[e] on the row's visible dealt hand. Only
    engine-legal tuples (`legal_tuples`); a requirement no legal tuple meets is "unavailable" when the facts prove
    it, "unknown" when the facts are missing. Ties by the tuple of displayed hand positions."""
    tuples = legal_tuples(row, area, e)
    if tuples is None:
        return Tuple_("unknown")
    if tuples == [()]:
        return Tuple_("untargeted")
    hand = ((row.get("pack") or {}).get("dealt_hand")) or []
    rank, suit = ctx["rank"], ctx["suit"]
    rk = [_rank_of_brief(x) for x in hand]

    def pick(cands, score):
        """The best-scoring tuple; equal scores go to the smallest tuple of displayed positions (max keeps the
        first maximum of the sorted list)."""
        cands = sorted(t for t in cands if score(t) is not None)
        if not cands:
            return Tuple_("unavailable")
        return Tuple_("tuple", tuple(max(cands, key=score)))
    if key in ENHANCERS or key == "c_strength":
        if rank is None:
            return Tuple_("unavailable")
        want = (lambda i: rk[i] == rank) if key in ENHANCERS else (lambda i: rk[i] is not None and next_rank(rk[i]) == rank)
        return pick(tuples, lambda t: (n if (n := sum(1 for i in t if want(i))) >= 1 else None))
    if key == "c_hanged_man":                          # amendment A1 v2 item 2
        if rank is None:
            return Tuple_("unavailable")
        ok = [t for t in tuples if all(rk[i] is not None and rk[i] != rank for i in t)]
        # the most cards, then the smallest ascending list of base ranks (Ace high; max of the negated list)
        return pick(ok, lambda t: (len(t), tuple(-x for x in sorted(rk[i] for i in t))))
    if key in SUIT_TAROT:                               # amendment A1 v2 item 1 (base suit; a Wild Card's own)
        if suit is None or SUIT_TAROT[key] != suit:
            return Tuple_("unavailable")
        ok = [t for t in tuples if all(rk[i] is not None and _suit_of_brief(hand[i]) != suit for i in t)]
        return pick(ok, lambda t: len(t))
    if key == "c_death":
        if rank is None:
            return Tuple_("unavailable")
        # the rightmost selected card is the engine's donor (jackdaw v0.2.3 consumables/hand.rs:24-35); any ranked
        # receiver, a card of the preferred rank included (review r1 point 5)
        ok = [t for t in tuples if len(t) == 2 and rk[max(t)] == rank and rk[min(t)] is not None]
        if not ok:
            return Tuple_("unavailable")
        donor = max(max(t) for t in ok)                 # the rightmost donor of the preferred rank
        ok = [t for t in ok if max(t) == donor]
        return pick(ok, lambda t: -rk[min(t)])          # the lowest-rank eligible receiver
    if key in ("c_aura", "c_cryptid"):
        if rank is None:
            return Tuple_("unavailable")
        ok = [t for t in tuples if all(rk[i] == rank and (key != "c_aura" or not hand[i].get("edition")) for i in t)]
        return pick(ok, lambda t: 0)
    if key in SEAL_SPECTRALS:                           # no U_T requirement: the first legal tuple by position
        return pick(tuples, lambda t: 0)
    return Tuple_("unknown")


def _rank_of_brief(c: dict) -> int | None:
    names = {"Jack": 11, "Queen": 12, "King": 13, "Ace": 14}
    v = c.get("rank")
    if v is None or c.get("key") == STONE:
        return None
    return names.get(v, None) if v in names else int(v)


def _suit_of_brief(c: dict) -> str | None:
    return None if c.get("key") == STONE else c.get("suit")


# ------------------------------------------------------------------------------------------------ the rules
@dataclass(frozen=True)
class Eval:
    status: str                       # "select", "no", "unknown"
    offer: int | None = None          # the named offer's sort_id (purchase and open rules) or pick (pack rules)
    action: tuple | None = None       # (type, entity, cards) the rule would take
    legal: bool | None = None         # the action's engine legality from the captured masks


NO = Eval("no")


def _affordable(o: dict, row: dict) -> bool:
    return o.get("cost") is not None and int(o["cost"]) <= int(row["dollars"])


def _shelf(row: dict, area: str) -> list[dict]:
    """One shelf area in displayed order (by slot): plan 4.2's last tie break."""
    return sorted((o for o in row["shelf"] if o["area"] == area), key=lambda o: o["slot"])


def _shop_point(row: dict) -> bool:
    return row["phase"] == "shop"


def evaluate(rule: str, row: dict, state: dict, ctx: dict | None = None) -> Eval:
    """One rule at one decision point (plan 4.3). Purchase and open rules apply at shop points of every kind; the
    opened-pack rules at pack decisions; K12 at the network's own shop actions (kind a)."""
    ctx = ctx or context(state)
    if rule in PURCHASE or rule == K11_ANY:
        return _purchase(rule, row, state, ctx) if _shop_point(row) else NO
    if rule in PACK:
        return _pack(rule, row, state, ctx) if row["phase"] == "pack_opening" and row["kind"] == "a" else NO
    if rule == "K12":
        return _k12(row)
    raise KeyError(rule)


def _buy(row: dict, o: dict, t: int) -> Eval:
    return Eval("select", o["sort_id"], (t, o["slot"], None), entity_legal(row, t, o["slot"]))


def _purchase(rule: str, row: dict, state: dict, ctx: dict) -> Eval:
    free_cons = int(row["consumables_held"]) < int(row["consumable_slots"])
    if rule == "K1":
        t = ctx["t_star"]
        if t is None:
            return Eval("unknown")
        hit = [o for o in _shelf(row, "shop_jokers") if o["key"] == PLANET[t]]
        return _buy(row, hit[0], rc.BUY) if hit and _affordable(hit[0], row) and free_cons else NO
    if rule in ("K2", "K5", "K7", "K9"):
        kind = {"K2": "Celestial", "K5": "Arcana", "K7": "Standard", "K9": "Spectral"}[rule]
        hit = [o for o in _shelf(row, "shop_booster") if pack_kind(o["key"]) == kind and _affordable(o, row)]
        return _buy(row, hit[0], rc.OPEN) if hit else NO
    if rule == "K4":
        hit = [o for o in _shelf(row, "shop_jokers") if o["key"] in L_T and _affordable(o, row)]
        return _buy(row, hit[0], rc.BUY) if hit and free_cons else NO
    if rule in ("K11", K11_ANY):
        hit = [o for o in _shelf(row, "shop_vouchers") if (o["key"] in L_V or rule == K11_ANY) and o.get("cost") is not None
               and int(o["cost"]) <= int(row["dollars"]) - 25]
        if rule == K11_ANY:                            # code review r3 item 9: legality before the displayed slot
            for o in hit:
                lg = entity_legal(row, rc.REDEEM, o["slot"])
                if lg is None:                         # an earlier voucher may be legal: the selection is unresolved
                    return Eval("unknown")
                if lg:
                    return _buy(row, o, rc.REDEEM)
            return NO
        return _buy(row, hit[0], rc.REDEEM) if hit else NO
    if rule == "K13":
        if int(row["jokers_held"]) >= int(row["joker_slots"]):
            return NO
        for o in _shelf(row, "shop_jokers"):
            if o["set"] == "Joker" and _affordable(o, row) and entity_legal(row, rc.BUY, o["slot"]) is not False:
                return _buy(row, o, rc.BUY)
        return NO
    raise KeyError(rule)


def _pack(rule: str, row: dict, state: dict, ctx: dict) -> Eval:
    pk = row.get("pack") or {}
    contents = pk.get("contents") or []
    kind = pk.get("kind")
    want = {"K3": "Celestial", "K6": "Arcana", "K8": "Standard", "K10": "Spectral"}[rule]
    if str(kind) != want:
        return NO
    unknown = False

    def pick(e: int, cards=()) -> Eval:
        return Eval("select", contents[e]["sort_id"], (rc.PICK, e, list(cards) or None), entity_legal(row, rc.PICK, e))
    if rule == "K3":
        t = ctx["t_star"]
        if t is None:
            return Eval("unknown")
        for e, c in enumerate(contents):
            if c["key"] == PLANET[t] and entity_legal(row, rc.PICK, e) is not False:
                return pick(e)
        return NO
    if rule == "K8":
        for e, c in enumerate(contents):
            special = (c.get("key") not in (None, "", "c_base")) or c.get("seal") or c.get("edition")
            if special and c.get("rank") is not None and fits_brief(c, state, ctx) and \
                    entity_legal(row, rc.PICK, e) is not False:
                return pick(e)
        return NO
    order = [(e, c) for e, c in enumerate(contents) if c["key"] in L_T] if rule == "K6" else \
        [(e, c) for k in L_S for e, c in enumerate(contents) if c["key"] == k]
    for e, c in order:
        if entity_legal(row, rc.PICK, e) is False:
            continue
        u = resolve(c["key"], row, "pack_cards", e, ctx)
        if u.status == "unknown":
            unknown = True
            continue
        if u.status == "tuple" or (rule == "K10" and u.status == "untargeted"):
            if unknown:
                return Eval("unknown")
            return pick(e, u.cards)
    return Eval("unknown") if unknown else NO


def fits_brief(c: dict, state: dict, ctx: dict) -> bool:
    """`fits` for a decision row's card brief (rank name, suit, key as enhancement)."""
    return fits({"base": {"id": _rank_of_brief(c), "suit": c.get("suit")}, "center": c.get("key")}, state, ctx)


def debit(row: dict) -> int | None:
    res = row.get("resolved") or {}
    if res.get("type") == rc.REROLL:
        return 0 if int(row.get("free_rerolls") or 0) > 0 else int(row["reroll_cost"])
    if res.get("type") in (rc.BUY, rc.BUY_AND_USE):
        o = next((o for o in row["shelf"] if o["sort_id"] == res.get("entity_sid")), None)
        return None if o is None or o.get("cost") is None else int(o["cost"])
    return None


def _k12(row: dict) -> Eval:
    res = row.get("resolved") or {}
    if row["kind"] != "a" or row["phase"] != "shop" or res.get("rule") != "" or \
            res.get("type") not in (rc.REROLL, rc.BUY):
        return NO
    d = debit(row)
    if d is None:
        return Eval("unknown")
    cash = int(row["dollars"])
    if cash >= 25 and cash - d < 25:
        return Eval("select", None, (rc.NEXT_ROUND, None, None), True)
    return NO


# ------------------------------------------------------------------------------------------------ the walk
def next_blind(row: dict) -> int | None:
    """The ordinal (0-23) of the next blind actually played: the capture's `next_cell` (checked against the archived
    blinds by the `values` coverage field) when the row has it, else the blinds beaten so far (no blind is ever skipped
    in this arm, phase0_data.md D1), checked against the row's ante."""
    if row.get("next_cell"):
        return cell_index(row["next_cell"])
    n = row.get("blinds_beaten")
    if n is None or n < 0 or n > A8_BOSS:
        return None
    return n if n // 3 + 1 == int(row.get("ante") or 0) else None


def cell_name(i: int) -> str:
    return f"A{i // 3 + 1}_{CELLS[i % 3]}"


def cell_index(name: str) -> int:
    a, c = name.split("_")
    return (int(a[1:]) - 1) * 3 + CELLS.index(c)


def horizon(i: int) -> tuple[int, int]:
    """From the qualifying point's next blind through the following ante's Boss, capped at the Ante 8 Boss."""
    return i, min(3 * (i // 3 + 2) - 1, A8_BOSS)


def window_cells(window: str) -> tuple[int, int]:
    lo, hi = WINDOWS[window]
    return (lo - 1) * 3, hi * 3 - 1


def terminal_cell(label: dict) -> int:
    """The archived terminal cell: the loss cell, or the Ante 8 Boss for a win (no next blind lies beyond it)."""
    if str(label.get("won")) == "1" or not label.get("end_cell"):
        return A8_BOSS
    return cell_index(label["end_cell"])


# Purchase rules' shelf areas (the offers an unresolved row could select), and offer fates.
AREAS = {"K1": "shop_jokers", "K4": "shop_jokers", "K13": "shop_jokers", "K2": "shop_booster", "K5": "shop_booster",
         "K7": "shop_booster", "K9": "shop_booster", "K11": "shop_vouchers", K11_ANY: "shop_vouchers"}
TAKEN = ("bought", "opened", "redeemed", "picked")
LEFT = ("rerolled_away", "left_at_exit", "not_picked")


def coalesce(rows: list[dict]) -> list[dict]:
    """Plan 4.1: duplicate points with the same state and resolved action are one logical decision (the first in
    engine order; for example a kind c exit with no scripted step repeats its kind a exit proposal). Row ids are
    kept."""
    import json
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: r["row"]):
        sha = r.get("public_sha256")
        k = (r.get("step"), sha, json.dumps(r.get("resolved"), sort_keys=True)) if sha else ("row", r["row"])
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def spans(rows: list[dict], terminal: int) -> dict[int, tuple[int, int]]:
    """Each row's possible next-blind cells: its own when established, else between the nearest established rows
    before and after it in engine order, capped at the archived terminal cell (plan 4.1)."""
    known = [next_blind(r) for r in rows]
    lo, out = 0, {}
    for r, b in zip(rows, known):
        if b is not None:
            lo = b
        out[r["row"]] = (b, b) if b is not None else (lo, None)
    hi = terminal
    for r, b in zip(reversed(rows), reversed(known)):
        if b is not None:
            hi = min(b, terminal)
        else:
            lo_r = out[r["row"]][0]
            out[r["row"]] = (min(lo_r, hi), max(lo_r, hi))     # inconsistent neighbours: the wider span
    return out


@dataclass(frozen=True)
class Candidate:
    """One qualifying point the walk may have found: an offer's last legal selection (purchase and open rules) or one
    pick, skip or K12 point. `rows`: the decision rows that could be it (several when unresolved records leave it
    open: the last certain legal selection and every unresolved row after it that could select the offer);
    `certain`: the point certainly exists."""
    rows: tuple[int, ...]
    certain: bool
    offer: int | None = None


@dataclass
class Walk:
    window: tuple[int, int]
    candidates: list[Candidate] = field(default_factory=list)
    span: dict[int, tuple[int, int]] = field(default_factory=dict)
    keys: dict[int, list] = field(default_factory=dict)          # row id -> [step, order, kind]

    @property
    def exists(self) -> bool:
        """A qualifying point certainly exists in the window."""
        return any(c.certain for c in self.candidates)

    @property
    def first_rows(self) -> list[int]:
        """Every row that could be the first actionable decision (code review r2 B6). A decision selects at most one
        offer, so each row serves at most one candidate. Row x is feasible when some candidate c lists x and every
        other certain candidate whose head lies before x can claim its own later row (a bipartite matching over the
        rows after x, x excluded). A non-certain candidate may not exist (an unknown fate or no certain selection)."""
        return sorted({x for c in self.candidates for x in c.rows if _feasible_first(self.candidates, c, x)})

    @property
    def anchors(self) -> set[int]:
        """F: every next-blind cell the first actionable decision could key to (within the window)."""
        lo_w, hi_w = self.window
        out: set[int] = set()
        for r in self.first_rows:
            lo, hi = self.span[r]
            out.update(range(max(lo, lo_w), min(hi, hi_w) + 1))
        return out

    @property
    def first(self) -> int | None:
        """The first actionable decision's row when the records settle it."""
        fr = self.first_rows
        return fr[0] if self.exists and len(fr) == 1 else None

    @property
    def certain(self) -> list[int]:
        """Rows of certain points settled to one row."""
        return sorted(c.rows[0] for c in self.candidates if c.certain and len(c.rows) == 1)

    @property
    def possible(self) -> list[int]:
        """Rows that may be qualifying points, other than `certain`."""
        return sorted({r for c in self.candidates for r in c.rows} - set(self.certain))


def _feasible_first(cands: list[Candidate], c: Candidate, x: int) -> bool:
    """Whether row x can be the first point with x serving candidate c: every other certain candidate whose head
    (its certain selection) lies before x claims a distinct row after x (Kuhn's augmenting paths)."""
    need = [d for d in cands if d is not c and d.certain and d.rows[0] < x]
    claim: dict[int, int] = {}                         # row -> index into need

    def augment(i: int, seen: set[int]) -> bool:
        for y in need[i].rows:
            if y <= x or y in seen:
                continue
            seen.add(y)
            if y not in claim or augment(claim[y], seen):
                claim[y] = i
                return True
        return False
    return all(augment(i, set()) for i in range(len(need)))


def k13_exit_free(rows: list[dict]) -> dict[Any, bool]:
    """K13's retrospective label: per shop visit, whether the baseline left it with a joker slot free (the visit's
    post-scripted exit row)."""
    return {r["visit"]: int(r["jokers_held"]) < int(r["joker_slots"]) for r in rows if r["kind"] == "c"}


def _applies(rule: str, row: dict) -> bool:
    """Where a rule can act, from the decision row alone (evaluate's own point test)."""
    if rule in AREAS:
        return row.get("phase") == "shop"
    if rule in PACK:
        return row.get("phase") == "pack_opening" and row.get("kind") == "a"
    return row.get("kind") == "a" and row.get("phase") == "shop"


def _buys_joker(row: dict) -> bool | None:
    res = row.get("resolved")
    if res is None:
        return None
    return res.get("type") == rc.BUY and any(o["sort_id"] == res.get("entity_sid") and o["set"] == "Joker"
                                             for o in row.get("shelf") or [])


def walk(rule: str, window: str, game: dict) -> Walk:
    """The qualifying walk of one rule in one window over one game's logical decisions in engine order (plan 4.1).
    A row is unresolved when its public state is missing, its next blind may lie outside the window, or its legality
    or label is unknown; unresolved rows widen the candidates, never drop them."""
    raw = game["records"]["decisions"]
    rows = coalesce(raw)
    states = game.get("states") or {}
    w = Walk(window_cells(window), span=spans(rows, terminal_cell(game.get("label") or {})),
             keys={r["row"]: [r.get("step"), r.get("order"), r.get("kind")] for r in rows})
    lo_w, hi_w = w.window
    fate = {o["sort_id"]: o.get("fate", "unknown") for o in game["records"].get("offers") or []}
    exit_free = k13_exit_free(raw) if rule == "K13" else {}
    sel: dict[int, list[tuple[int, bool]]] = {}
    for r in rows:
        lo, hi = w.span[r["row"]]
        if hi < lo_w or lo > hi_w or not _applies(rule, r):
            continue
        sure = lo_w <= lo and hi <= hi_w
        st = states.get(r["row"])
        ev = Eval("unknown") if st is None and rule != "K12" else evaluate(rule, r, st or {})
        if ev.status == "no" or ev.legal is False:
            continue
        if rule in AREAS:
            ok = True
            if rule == "K13":
                buys, free = _buys_joker(r), exit_free.get(r["visit"])
                if buys or free is False:
                    continue
                ok = buys is False and free is True
            if ev.status == "unknown":                  # it could select any offer on its shelf not taken later
                for o in r.get("shelf") or []:
                    if o["area"] == AREAS[rule] and fate.get(o["sort_id"], "unknown") not in TAKEN:
                        sel.setdefault(o["sort_id"], []).append((r["row"], False))
                continue
            sel.setdefault(ev.offer, []).append((r["row"], sure and ok and ev.legal is True))
        elif rule in PACK:
            res = r.get("resolved")
            if res is not None and res.get("type") not in (rc.PICK, rc.SKIP_PACK):
                continue                                 # a sell or a use is not a qualifying point
            if res is None or ev.status == "unknown" or ev.legal is None:
                w.candidates.append(Candidate((r["row"],), False))
                continue
            same = res.get("type") == rc.PICK and res.get("entity_sid") == ev.offer and \
                list(res.get("card_sids") or []) == _sids(r, ev.action[2])
            if not same:
                w.candidates.append(Candidate((r["row"],), sure))
        else:                                            # K12
            w.candidates.append(Candidate((r["row"],), sure and ev.status == "select"))
    for sid, pts in sel.items():
        f = fate.get(sid, "unknown")
        if f in TAKEN:
            continue
        last = max((i for i, (_, c) in enumerate(pts) if c), default=None)
        tail = pts if last is None else pts[last:]
        w.candidates.append(Candidate(tuple(r for r, _ in tail), last is not None and f in LEFT, sid))
    w.candidates.sort(key=lambda c: (min(c.rows), c.rows))
    return w


def _sids(row: dict, cards) -> list:
    hand = ((row.get("pack") or {}).get("dealt_hand")) or []
    return [hand[i]["sort_id"] for i in (cards or [])]


# ------------------------------------------------------------------------------------------------ Phase 1 numbers
def conversion_table(outcomes: list[tuple[int, int]]) -> dict[str, dict]:
    """Per cell from the world's (blinds beaten, won) outcomes (phase0_data.md D2, recomputed): arrivals, clears,
    losses, wins after a clear, conversion (half the clear-to-win fraction; 1 at the Ante 8 Boss) and the ceiling
    100 x losses / 3,000 x conversion."""
    n = len(outcomes)
    out = {}
    for i in range(A8_BOSS + 1):
        arr = sum(1 for b, w in outcomes if b >= i)
        clr = sum(1 for b, w in outcomes if b >= i + 1)
        win = sum(1 for b, w in outcomes if b >= i + 1 and w)
        loss = sum(1 for b, w in outcomes if b == i and not w)
        conv = 1.0 if i == A8_BOSS else (0.5 * win / clr if clr else 0.0)
        out[cell_name(i)] = {"arrivals": arr, "clears": clr, "wins_after": win, "losses": loss, "conversion": conv,
                             "ceiling": 100.0 * loss / n * conv if n else 0.0}
    return out


def world_outcomes() -> list[tuple[int, int]]:
    """The Round 29 world's 3,000 outcomes (`round30_check.world()`, pinned)."""
    import round30_check as r30
    W, _ = r30.world()
    return [(int(g["row"]["blinds"]), int(g["row"]["won"])) for g in W.values()]


def loss_cell(label: dict) -> int | None:
    return None if str(label.get("won")) == "1" else cell_index(label["end_cell"])


# ------------------------------------------------------------------------------------------------ acceptance
# The coverage fields (round32_check.COVERAGE_FIELDS) each rule reads: every rule reads decision rows and their public
# states; purchase rules the shelves, offer ids and fates; pack rules the packs and the reconciled picks.
COVERAGE_FIELDS = ("decisions", "offer_ids", "shelves", "packs", "reconcile", "hidden", "boundary", "firings",
                   "fixtures", "masks", "values")       # round32_check.COVERAGE_FIELDS (a test pins the equality)
COMMON_FIELDS = ("decisions", "hidden", "boundary", "masks", "values")
# The fields a mask class reads (code review r2 B7: classify only after they pass): the table and resolved action
# (decisions), the mask layers and targeting facts (masks), the dealt hand a tuple is checked on (packs), and RR78's
# recorded decision (firings).
MASK_FIELDS = ("decisions", "masks", "packs", "firings")
RULE_FIELDS = {**{r: (*COMMON_FIELDS, "offer_ids", "shelves", "reconcile") for r in PURCHASE},
               **{r: (*COMMON_FIELDS, "packs", "reconcile") for r in PACK},
               "K12": (*COMMON_FIELDS, "offer_ids", "reconcile"),
               "readouts": (*COMMON_FIELDS, "offer_ids", "shelves", "packs", "reconcile", "firings")}


def _arrival(label: dict) -> bool:
    return str(label.get("a8_boss_arrival")) == "1"


@dataclass(frozen=True)
class ArchivePrefix:
    """A2 item 3's archive-checked prefix for one rule: the longest prefix of complete deals (of the 500, hash order)
    whose games are all accepted (completed and archive-checked), whatever their coverage. `weights`: the census at 1
    and each non-arrival of those k deals that passes the rule's fields at 1,000 / k; `blocked`: each non-arrival of
    those deals that fails one (key -> sample.tsv label), at 1,000 / k in the scenarios."""
    k: int
    deals: tuple
    weights: dict
    blocked: dict


@dataclass(frozen=True)
class Acceptance:
    """What the checked capture supports for one rule (plan 3.1, 5(c), A2 item 3), built by `rule_acceptance` from
    each accepted game's coverage receipt:
    - `weights`: (copy, deal) -> design weight of every accepted game whose rule fields all pass (census arrivals 1,
      prefix non-arrivals 1,000 / k);
    - `blocked`: (copy, deal) -> (design weight, sample.tsv label) of each census arrival without usable fields; it
      keeps its weight in the upper bounds, never counts as zero exposure;
    - `census_complete`, `k`: the census flag and the complete-deal prefix length (None while the census is
      incomplete); `prefix_deals`: those k deals (the deals the bootstrap resamples and the sample readout covers);
    - `archive`: the archive-checked prefix for the coverage test (`ArchivePrefix`);
    - `ledger`: the coverage ledger, each accepted non-arrival failing a rule field -> {design_weight, fields, label}
      (reported apart, never added to the prefix weights);
    - `checked`: False for weights no coverage check produced (one-off reads): every gate is then withheld."""
    weights: dict
    blocked: dict
    census_complete: bool
    k: int | None
    labels: dict = field(default_factory=dict)          # (copy, deal) -> sample.tsv label
    prefix_deals: tuple = ()
    checked: bool = True
    archive: ArchivePrefix | None = None
    ledger: dict = field(default_factory=dict)

    def withheld(self) -> str:
        """Why the combined gate is withheld ("" when it is not): plan 3.1, A2 item 3."""
        if not self.checked:
            return "unchecked input"
        if not self.census_complete:
            return "census incomplete"
        if not self.k:
            return "zero-length complete-deal prefix"
        return "" if self.weights else "no accepted game"

    @classmethod
    def complete(cls, weights: dict) -> "Acceptance":
        """Every listed game accepted with a complete census and every deal sampled (test fixtures)."""
        deals = tuple(sorted({d for _, d in weights}))
        return cls(dict(weights), {}, True, len(deals) or None, prefix_deals=deals)

    @classmethod
    def unchecked(cls, weights: dict) -> "Acceptance":
        """Weights no coverage check produced (a one-off read): exposure is reported, every gate withheld."""
        deals = tuple(sorted({d for _, d in weights}))
        return cls(dict(weights), {}, False, None, prefix_deals=deals, checked=False)


def _prefix_order(labels: dict) -> list[tuple[int, list]]:
    """The 500 deals in hash order, each with its copies' keys."""
    by: dict[int, list] = {}
    rank: dict[int, int] = {}
    for key, lab in labels.items():
        if str(lab.get("in_500")) == "1":
            by.setdefault(key[1], []).append(key)
            rank[key[1]] = int(lab["hash_rank"])
    return [(d, sorted(by[d])) for d in sorted(by, key=rank.get)]


def _leading(order: list, ok: Callable[[tuple], bool]) -> int:
    k = 0
    for _, keys in order:
        if not all(ok(x) for x in keys):
            break
        k += 1
    return k


def rule_acceptance(rule: str, coverage: dict, labels: dict) -> Acceptance:
    """One rule's acceptance (plan 3.1 "Capped stop", A2 item 3) from the accepted games' coverage receipts
    (`coverage`: (copy, deal) -> {field: True when it passes}; a game absent from it was not accepted) and the
    sample.tsv labels of every listed game. A game is usable for the rule when it is accepted and passes every field in
    RULE_FIELDS[rule]. The census is complete when every Ante 8 Boss arrival is usable; the rule's prefix is the
    longest complete-deal prefix of usable games; the archive prefix the longest of accepted games."""
    fields = RULE_FIELDS[rule]
    fails = {k: [f for f in fields if (c or {}).get(f) is not True] for k, c in coverage.items()}
    usable = lambda k: k in fails and not fails[k]                  # noqa: E731
    arrivals = sorted(k for k, lab in labels.items() if _arrival(lab))
    ledger = {k: {"design_weight": float(labels[k].get("design_weight") or 2), "fields": f, "label": labels[k]}
              for k, f in sorted(fails.items()) if f and not _arrival(labels.get(k, {}))}
    missing = [k for k in arrivals if not usable(k)]
    if missing:
        return Acceptance({k: 1.0 for k in arrivals if usable(k)}, {k: (1.0, labels[k]) for k in missing}, False,
                          None, labels, ledger=ledger)
    order = _prefix_order(labels)
    k = _leading(order, usable)
    ka = _leading(order, lambda x: x in coverage)
    weights = {a: 1.0 for a in arrivals}
    for _, keys in order[:k]:
        weights.update({x: 1000.0 / k for x in keys if not _arrival(labels[x])})
    aw, ab = {a: 1.0 for a in arrivals}, {}
    for _, keys in order[:ka]:
        for x in keys:
            if not _arrival(labels[x]):
                if usable(x):
                    aw[x] = 1000.0 / ka
                else:
                    ab[x] = labels[x]
    return Acceptance(weights, {}, True, k, labels, tuple(d for d, _ in order[:k]),
                      archive=ArchivePrefix(ka, tuple(d for d, _ in order[:ka]), aw, ab), ledger=ledger)


# ------------------------------------------------------------------------------------------------ exposure
def unit(rule: str, window: str, game: dict | None, label: dict, key: tuple[int, int]) -> dict:
    """One game's Phase 1 facts for one rule-window (weight-free): its first-anchor set F and whether a point surely
    exists, and for each bound whether the game counts. `game` None: a blocked game, possibly exposed at every cell
    of the window up to its archived terminal cell."""
    lo_w, hi_w = window_cells(window)
    term = terminal_cell(label)
    if game is None:
        F, exists, n_cert, n_cand, first, possible = set(range(lo_w, min(hi_w, term) + 1)), False, 0, 1, None, []
        settled = not F
    else:
        w = walk(rule, window, game)
        F, exists = w.anchors, w.exists
        n_cert, n_cand = sum(c.certain for c in w.candidates), len(w.candidates)
        first = None if w.first is None else w.keys[w.first]
        possible = [w.keys[r] for r in w.first_rows]
        # settled: no point can exist, or one certainly exists at one row keyed to one cell
        settled = not w.candidates or (first is not None and len(F) == 1)
    loss, won = loss_cell(label), str(label.get("won")) == "1"
    reach = [f <= loss <= horizon(f)[1] for f in F] if loss is not None else []
    out_h = [horizon(f)[1] < A8_BOSS for f in F]
    return {"key": key, "copy": key[0], "deal": key[1], "blocked": game is None, "loss": loss, "won": won,
            "anchors": sorted(F), "exists": exists, "first": first, "possible_first": possible, "settled": settled,
            "appear": {"lower": exists, "upper": bool(F)},
            "horizon": {"lower": exists and bool(reach) and all(reach), "upper": any(reach)},
            "all": {"lower": exists and loss is not None and bool(F) and max(F) <= loss,
                    "upper": loss is not None and bool(F) and min(F) <= loss},
            # distinct certain candidates are distinct points (a row selects one offer); the possible count is an upper
            # bound, since offers competing for one unresolved row are counted once each
            "recur": {"lower": n_cert >= 2, "upper": n_cand >= 2 or (game is None and bool(F))},
            "winner": {"lower": won and exists, "upper": won and bool(F)},
            "w1": {"lower": won and exists and bool(F) and all(out_h), "upper": won and any(out_h)}}


# The quantities a unit carries as (lower, upper) bits, and which games each applies to (unknown weight is published
# per quantity, code review r2 B6): exposure and recurrence for every game, the loss ceilings for lost games, the
# winner ledger and W_1 for won games.
QUANTITIES = {"appear": lambda u: True, "recur": lambda u: True, "horizon": lambda u: u["loss"] is not None,
              "all": lambda u: u["loss"] is not None, "winner": lambda u: u["won"], "w1": lambda u: u["won"]}


def aggregate(rule: str, window: str, units: list[dict], weights: dict, conv: dict) -> dict:
    """One rule-window row (plan 7, 4.1, 6.5) from its game units and their design weights: appearance (copies and
    deals, with per-copy game counts), E_max within the horizon (provisional) and over all later cells, each with
    certain (lower) and possible (upper) bounds, losses within the horizon by cell, recurrence, the winner ledger,
    W_1's bounds, blocked and unknown weight, and every game's first-anchor key."""
    B = ("lower", "upper")
    c_h, c_all = dict.fromkeys(B, 0.0), dict.fromkeys(B, 0.0)
    copies = {b: set() for b in B}
    deals = {b: set() for b in B}
    per_copy: dict[int, dict] = {}
    cells: dict[str, dict] = {}
    recur = {"certain": 0, "possible_upper_bound": 0}
    winners = {"certain": [], "possible": []}
    w1 = dict.fromkeys(B, 0.0)
    blocked = 0.0
    unknown = {q: {"bounds_differ": 0.0, "unresolved_agree": 0.0} for q in QUANTITIES}
    games = []
    for u in units:
        wt = float(weights.get(u["key"], 0.0))
        if wt <= 0:
            continue
        if u["blocked"]:
            blocked += wt
        else:
            for q, applies in QUANTITIES.items():
                if not applies(u):
                    continue
                if u[q]["lower"] != u[q]["upper"]:
                    unknown[q]["bounds_differ"] += wt
                elif not u["settled"]:
                    unknown[q]["unresolved_agree"] += wt
        pc = per_copy.setdefault(u["copy"], {"games": 0, "lower": 0, "upper": 0})
        pc["games"] += 1
        for b in B:
            if u["appear"][b]:
                copies[b].add(u["copy"])
                deals[b].add(u["deal"])
                pc[b] += 1
        recur["certain"] += u["recur"]["lower"]
        recur["possible_upper_bound"] += u["recur"]["upper"]
        if u["winner"]["lower"]:
            winners["certain"].append(list(u["key"]))
        elif u["winner"]["upper"]:
            winners["possible"].append(list(u["key"]))
        for b in B:
            w1[b] += 100.0 * wt / WORLD_GAMES * u["w1"][b]
        if u["anchors"]:
            games.append({k: u[k] for k in ("copy", "deal", "blocked", "exists", "first", "possible_first", "anchors")})
        if u["loss"] is None:
            continue
        cell = cell_name(u["loss"])
        f = 100.0 * wt / WORLD_GAMES * conv[cell]["conversion"]
        for b in B:
            c_h[b] += f * u["horizon"][b]
            c_all[b] += f * u["all"][b]
            if u["horizon"][b]:
                cells.setdefault(cell, dict.fromkeys(B, 0.0))[b] += wt
    return {"rule": rule, "window": window, "copies": {b: sorted(v) for b, v in copies.items()},
            "deals": {b: len(v) for b, v in deals.items()}, "per_copy": dict(sorted(per_copy.items())),
            "emax_horizon": c_h, "emax_all": c_all, "cells": dict(sorted(cells.items(), key=lambda x: cell_index(x[0]))),
            "recurrence": recur, "winners": winners, "w1": w1, "blocked_weight": blocked, "unknown_weight": unknown,
            "games": games}


def exposure(rule: str, window: str, games: list[dict], weights: dict, conv: dict, missing: dict | None = None) -> dict:
    """One rule-window row over accepted games (`weights`: (copy, deal) -> design weight) and blocked ones (`missing`:
    (copy, deal) -> label; each keeps its weight from `weights` in the upper bounds)."""
    units = [unit(rule, window, g, g["label"], (g["copy"], g["deal"])) for g in games]
    units += [unit(rule, window, None, lab, key) for key, lab in (missing or {}).items()]
    return aggregate(rule, window, units, weights, conv)


def decisions(row: dict) -> dict:
    """The three Phase 1 decisions of one rule-window row, each three-valued (True, False, None when the bounds leave
    it open): `failed` (plan 7: the upper all-later E_max below the floor), `gate` (plan 7: in all three copies, on at
    least 10 deals and E_max >= the floor on the certain bounds; False when even the possible bounds miss it), and
    `roster` (plan 6.5, review r2 Fix B ruling 8: given a passing gate, the upper provisional E_max minus W_1 at the
    floor with W_1's upper bound, failing with its lower bound, open between). Early rows carry `failed` only."""
    failed = row["emax_all"]["upper"] < FLOOR
    if row["window"] == "early":
        return {"failed": failed, "gate": None, "roster": None}
    eh = row["emax_horizon"]
    if len(row["copies"]["lower"]) == 3 and row["deals"]["lower"] >= MIN_DEALS and eh["lower"] >= FLOOR:
        gate = True
    elif len(row["copies"]["upper"]) == 3 and row["deals"]["upper"] >= MIN_DEALS and eh["upper"] >= FLOOR:
        gate = None
    else:
        gate = False
    roster = None
    if gate:
        roster = True if eh["upper"] - row["w1"]["upper"] >= FLOOR else \
            (False if eh["upper"] - row["w1"]["lower"] < FLOOR else None)
    return {"failed": failed, "gate": gate, "roster": roster}


def status(row: dict, withheld: str = "", scenarios: dict | None = None) -> dict:
    """Phase 1 status of one rule-window row (plan 7 item 9, 6.5, A2 item 3). With the combined gate withheld (3.1) a
    row is unresolved, never failed. `scenarios`: the row recomputed on the archive-checked prefix with blocked
    non-arrivals unexposed ("lower") and possibly exposed ("upper"). Each decision that is determinate on the row and
    changes or becomes indeterminate in a scenario is withheld, reason "incomplete coverage" (`coverage_test` shows
    the three values). Then: failed only on the upper all-later ceiling; early rows are exposure only ("unvalidated
    horizon"); the gate passes on the certain bounds and the roster test decides phase1_pass, "winner risk (outside
    the horizon)" or, while W_1 straddles it, "incomplete coverage (W_1)"."""
    if withheld:
        return {"status": "unresolved", "gate": None, "roster": None, "reason": f"incomplete coverage ({withheld})"}
    d = decisions(row)
    tripped: set[str] = set()
    test = {}
    for name, alt in ((n, decisions(r)) for n, r in (scenarios or {}).items()):
        for q in d:
            test.setdefault(q, {"base": d[q]})[name] = alt[q]
    for q, t in test.items():
        t["withheld"] = t["base"] is not None and any(v != t["base"] for n, v in t.items() if n != "base")
        if t["withheld"]:
            tripped.add(q)
            d[q] = None
    out = _compose(row, d, tripped)
    return {**out, "coverage_test": test} if scenarios else out


def _compose(row: dict, d: dict, tripped: set) -> dict:
    cover = "incomplete coverage"
    if d["failed"] is True:
        return {"status": "failed", "gate": False, "roster": None, "reason": "all-later E_max below the floor"}
    if row["window"] == "early":
        return {"status": "unresolved", "gate": None, "roster": None,
                "reason": cover if "failed" in tripped else "unvalidated horizon"}
    if d["gate"] is True:
        if d["roster"] is True:
            return {"status": "phase1_pass", "gate": True, "roster": True, "reason": ""}
        if d["roster"] is False:
            return {"status": "unresolved", "gate": True, "roster": False, "reason": "winner risk (outside the horizon)"}
        return {"status": "unresolved", "gate": True, "roster": None,
                "reason": cover if "roster" in tripped else "incomplete coverage (W_1)"}
    if d["gate"] is None:
        return {"status": "unresolved", "gate": None, "roster": None, "reason": cover}
    return {"status": "unresolved", "gate": False, "roster": None,
            "reason": cover if tripped else "unvalidated horizon" if row["emax_horizon"]["upper"] < FLOOR
            else "appearance below the gate (copies or deals)"}


def _label(acc: Acceptance, key) -> dict:
    """An accepted game with no records read: blocked, with its sample.tsv label (never zero exposure)."""
    if key not in acc.labels:
        raise ValueError(f"accepted game {key} has neither records nor a sample.tsv label")
    return acc.labels[key]


def _scenario_rows(rule: str, window: str, acc: Acceptance, by_key: dict, conv: dict) -> dict:
    """A2 item 3's two recomputations on the archive-checked prefix: blocked non-arrivals unexposed ("lower") or
    possibly exposed for their copy and deal with their archived loss in each ceiling an anchor could reach
    ("upper"); every other game keeps its certain and possible bounds."""
    ar = acc.archive
    units = [unit(rule, window, by_key[k], by_key[k]["label"], k) if k in by_key else
             unit(rule, window, None, _label(acc, k), k) for k in ar.weights]
    w = {**ar.weights, **{k: 1000.0 / ar.k for k in ar.blocked}}
    up = [unit(rule, window, None, lab, k) for k, lab in ar.blocked.items()]
    return {"lower": aggregate(rule, window, units, w, conv), "upper": aggregate(rule, window, units + up, w, conv)}


def _ledger_rows(acc: Acceptance) -> list[dict]:
    return [{"copy": k[0], "deal": k[1], "design_weight": v["design_weight"], "fields": v["fields"],
             "end_cell": v["label"].get("end_cell"), "won": v["label"].get("won")} for k, v in acc.ledger.items()]


def phase1_table(games: list[dict], acceptance, conv: dict) -> list[dict]:
    """Every rule's class row: its mid and late window rows and the Phase 1-only early row, with statuses, the prefix
    each used (k and the archive-checked k'), the coverage test's scenario rows, and the coverage ledger.
    `acceptance`: a callable rule -> `Acceptance` (rule-specific coverage), one `Acceptance` for every rule, or a
    {(copy, deal): weight} map read as `Acceptance.unchecked` (exposure reported, gates withheld)."""
    if not callable(acceptance) and not isinstance(acceptance, Acceptance):
        acceptance = Acceptance.unchecked(acceptance)
    by_key = {(g["copy"], g["deal"]): g for g in games}
    out = []
    for rule in RULES:
        acc = acceptance(rule) if callable(acceptance) else acceptance
        why = acc.withheld()
        weights = {**acc.weights, **{k: w for k, (w, _) in acc.blocked.items()}}
        rows = []
        for window in ("mid", "late", "early"):
            units = _units(rule, window, acc, by_key) + [unit(rule, window, None, lab, k)
                                                         for k, (_, lab) in acc.blocked.items()]
            r = aggregate(rule, window, units, weights, conv)
            sc = _scenario_rows(rule, window, acc, by_key, conv) if acc.archive is not None and not why else None
            r.update(status(r, why, sc), withheld=why, k=acc.k, census_complete=acc.census_complete,
                     prefix={"k": acc.k, "archive_k": None if acc.archive is None else acc.archive.k})
            if sc is not None:
                r["scenarios"] = {n: {q: x[q] for q in ("copies", "deals", "emax_horizon", "emax_all", "w1",
                                                         "blocked_weight")} for n, x in sc.items()}
            rows.append(r)
        out.append({"rule": rule, "windows": rows, "coverage_ledger": _ledger_rows(acc)})
    return out


# ------------------------------------------------------------------------------------------------ mask facts
# The row fields that hold plan 3.3's mask layers (the one place their names live): fix A's `masks` {base, wrapper,
# network} (network "not_applicable" at kinds b and c), else the eabbfa947 keys (`base_mask` the table prefix,
# `wrapper_mask` RunWrapper's mask, None at kinds b and c, `net_mask` the policy mask).
LEGACY_MASK_FIELDS = {"base": "base_mask", "wrapper": "wrapper_mask", "network": "net_mask"}
ABSENT_LEGAL = (21, rc.BUY_AND_USE)                  # legal independently of the table (plan 3.3), with sells at round_eval


def mask_layers(row: dict) -> tuple[str | None, str | None, str | None]:
    """(base, wrapper, network) mask bits over the row's table; None where the row recorded no such layer, and "n/a"
    where the layer does not apply: the network at a scripted point (kinds b and c), and the wrapper wherever the
    capture marks it not applicable (amendment A2 item 2: kind b, and kind c unless a helper's loop computed it)."""
    m = row.get("masks")
    if m is not None:
        base, wrap, net = m.get("base"), m.get("wrapper"), m.get("network")
    else:
        base, wrap, net = (row.get(LEGACY_MASK_FIELDS[x]) for x in ("base", "wrapper", "network"))
    if net in (None, "not_applicable") and row.get("kind") in ("b", "c"):
        net = "n/a"
    if wrap == "not_applicable" or (wrap is None and row.get("kind") in ("b", "c")):
        wrap = "n/a"
    return base, wrap, net


TARGET_AREA = {rc.USE: "consumables", rc.PICK: "pack_cards"}
RR_LABELS = ("RR", "RAO")                              # RR78's helper labels (replacement_rule RR_LABEL, RULE_LABEL)


def _tuple_fact(row: dict, t: int, e: int | None, cards) -> str | None:
    """A targeted tuple's engine legality from the captured facts alone, whether or not the table holds it: "legal",
    "illegal" or "unknown"; None for an action that takes no tuple. A use or pick whose entity needs targets (or is
    Aura, which the table expands per hand card) needs its selected tuple: without one in the query it is "unknown"
    (code review r2 B7), and so is an entity with no target facts."""
    area = TARGET_AREA.get(t)
    if area is None or e is None:
        return None
    info = next((x for x in (row.get("targeting") or {}).get(area) or [] if x.get("i") == e), None)
    if info is None or "error" in info:
        return "unknown"
    if cards is None:
        return "unknown" if (info.get("needs") or info.get("key") == "c_aura") else None
    tuples = legal_tuples(row, area, e)
    if tuples is None:
        return "unknown"
    return "legal" if tuple(cards) in tuples else "illegal"


def scripted_context(row: dict, firings: dict | None) -> dict | None:
    """The scripted decision at a row the network does not decide: an RR78 decision (the exit proposal that fired it,
    or a kind b post-reroll shelf) with R's evaluation there (outcome, ineligible-pair counts by class) and RR78's
    next step ("reroll", "trade" or "stop:<reason>"); the post-scripted exit (kind c), where only NextRound runs."""
    se = row.get("scripted_exclusions")
    if se is not None:                                 # fix A's capture: RR78's decision recorded on the row
        nxt = str(se.get("next") or "")
        return {"point": "rr78", "firing": se.get("firing"), "k": se.get("k"), "next": se.get("next"),
                "stop": nxt[5:] if nxt.startswith("stop:") else None, "outcome": se.get("outcome"),
                "inel": dict(se.get("inel") or {})}
    key = row.get("rr_firing")
    if key is not None:
        f = (firings or {}).get(key)
        k = int(row.get("rr_k") or 0)
        ev = (f or {}).get("evals") or []
        e = ev[k] if k < len(ev) else {}
        er = e.get("eval") or {}
        return {"point": "rr78", "firing": key, "k": k, "next": e.get("next", row.get("rr_next")),
                "stop": (f or {}).get("stop"), "outcome": e.get("outcome"),
                "inel": {c: int(v) for c, v in er.items() if c.startswith("inel_") and v not in ("", None)}}
    if row.get("kind") == "c":
        return {"point": "post_scripted_exit", "next": "NextRound"}
    if row.get("kind") == "b":                         # an RR78 point whose firing facts were not recorded
        return {"point": "rr78", "firing": None, "k": row.get("rr_k"), "next": None, "stop": None, "outcome": None,
                "inel": {}}
    return None


def scripted_decision(row: dict, scripted: dict | None, t: int, e: int | None, cards, i: int | None) -> str | None:
    """Whether the script's recorded decision at this row took the queried action ("taken") or excluded it
    ("excluded"), read from the row's resolved action, apart from any policy mask (code review r2 B7); "n/a" where no
    script decides (a plain network point); None when the decision was not recorded."""
    if scripted is None:
        return "n/a"
    res = row.get("resolved")
    if not res or res.get("type") is None:
        return None
    if scripted.get("point") == "rr78" and res.get("rule") and res["rule"] not in RR_LABELS:
        return "excluded"     # code review r3 item 10: another helper's action (AO's swap after RR78 stopped) is not
        #                       RR78's decision; RR78's own steps carry its helper labels
    if i is not None and res.get("index") is not None:
        took = res["index"] == i and res["type"] == t
    else:
        took = res["type"] == t and res.get("entity") == e and (res.get("cards") or None) == (list(cards) if cards else None)
    return "taken" if took else "excluded"


def action_facts(row: dict, t: int, e: int | None = None, cards=None, firings: dict | None = None) -> dict:
    """Plan 3.3's separate facts for one queried action at one decision row, from reads only: engine legality (type
    mask, entity mask and, for a targeted type, the resolver's independent check of the selected tuple, even when the
    table holds it), table presence, base, wrapper and network membership ("n/a" where a layer does not apply), the
    scripted point (RR78's and R's facts) and the script's recorded decision there (`scripted_decision`). `firings`:
    the game's rr_firings by key (records), for R's and RR78's facts."""
    tg = row.get("targeting") or {}
    tm = tg.get("type_mask")
    type_legal = None if tm is None else (t < len(tm) and tm[t] == "1")
    ent = None if e is None else entity_legal(row, t, e)
    tup = _tuple_fact(row, t, e, cards)
    parts = [type_legal] + ([ent] if e is not None else []) + \
        ([None if tup == "unknown" else tup == "legal"] if tup is not None else [])
    legal = False if False in parts else (None if None in parts else True)
    i = in_table(row, t, e, cards)
    layers = mask_layers(row)
    scripted = scripted_context(row, firings)

    def bit(m):
        if m == "n/a":
            return "n/a"
        return None if i is None or m is None or i >= len(m) else m[i] == "1"
    b, w, n = (bit(m) for m in layers)
    return {"type_legal": type_legal, "entity_legal": ent, "tuple": tup, "engine_legal": legal, "table_index": i,
            "base": b, "wrapper": w, "network": n, "scripted": scripted,
            "scripted_decision": scripted_decision(row, scripted, t, e, cards, i)}


def classify(f: dict, row: dict, t: int) -> str:
    """Plan 3.3's class from the separate facts: engine_illegal, unknown, legal_absent (legality established
    independently of the table: types 21 and 22, sells at round_eval), base_masked (in the table, base mask off),
    wrapper_masked (in the table, base on, network off: plan 3.3 defines it by the network mask, so the wrapper layer,
    recorded as its own fact and often not applicable, never decides it), available (base and network on), and at a
    scripted point (no network mask: kinds b and c) scripted or rule_excluded from the script's recorded decision. At
    a kind a point where RR78 fired the class follows the network; the script's decision is the separate
    `scripted_decision` fact."""
    if f["engine_legal"] is False:
        return "engine_illegal"
    if f["engine_legal"] is None:
        return "unknown"
    if f["table_index"] is None:
        if t in ABSENT_LEGAL or (t in (rc.SELL_JOKER, rc.SELL_CONS) and row.get("phase") == "round_eval"):
            return "legal_absent"
        return "unknown"
    if f["base"] is None:
        return "unknown"
    if not f["base"]:
        return "base_masked"
    if f["network"] == "n/a":
        return {"taken": "scripted", "excluded": "rule_excluded"}.get(f["scripted_decision"], "unknown")
    if f["network"] is None:
        return "unknown"
    return "available" if f["network"] else "wrapper_masked"


def absent_legal(row: dict) -> list[tuple[int, int | None]]:
    """The actions whose legality is established independently of the table (plan 3.3) and that the table does not
    hold: RerollBoss (21), each BuyAndUse (22) entity, and sells at round_eval, legal by the captured masks."""
    tg = row.get("targeting") or {}
    tm = tg.get("type_mask") or ""
    out: list[tuple[int, int | None]] = []
    types = [21, rc.BUY_AND_USE] + ([rc.SELL_JOKER, rc.SELL_CONS] if row.get("phase") == "round_eval" else [])
    for t in types:
        if t >= len(tm) or tm[t] != "1":
            continue
        em = (tg.get("entity_masks") or {}).get(str(t))
        ents = [None] if t == 21 else [i for i, x in enumerate(em or "") if x == "1"]
        out += [(t, x) for x in ents if in_table(row, t, x) is None]
    return out


def mask_class(row: dict, t: int, e: int | None = None, cards=None, firings: dict | None = None) -> str:
    """Plan 3.3's class of one action at one row (`classify` of `action_facts`)."""
    return classify(action_facts(row, t, e, cards, firings), row, t)


# ------------------------------------------------------------------------------------------------ readouts
NAMED_CELLS = ("A5_Big", "A5_Boss", "A6_Big", "A6_Boss", "A7_Big", "A7_Boss", "A8_Boss")


def scopes(games: list[dict], acc: "Acceptance | None") -> dict[str, tuple[list[dict], dict]]:
    """Plan 3.4's scopes, each with its members and what it left out. `sample`: the accepted complete-deal prefix of
    the 500 deals, every copy (the 1,500-game sample at the full prefix; rates per game), with `partial` (a prefix
    shorter than the 500 deals) and `omitted` (games of the 500 deals outside the scope). `census`: the accepted Ante 8
    Boss arrivals (exact counts), marked partial while an arrival is missing or blocked. `all`: every game passed in,
    never checked. A scope holds only games the acceptance weighs (code review r2 B8). Without an acceptance (a one-off
    read) every scope follows the labels and is unchecked."""
    key = {(g["copy"], g["deal"]): g for g in games}
    if acc is None:
        lab = lambda g: g.get("label") or {}                            # noqa: E731
        return {"all": (games, {"checked": False}),
                "sample": ([g for g in games if str(lab(g).get("in_500")) == "1"], {"checked": False}),
                "census": ([g for g in games if _arrival(lab(g))], {"checked": False})}
    ok = {k for k in acc.weights if k in key}
    deals = set(acc.prefix_deals)
    want_s = {k for k in acc.labels if k[1] in deals} | {k for k in acc.weights if k[1] in deals}
    want_c = {k for k, lab in acc.labels.items() if _arrival(lab)} | set(acc.blocked)
    sample = [key[k] for k in sorted(want_s & ok)]
    in_500 = {k for k, lab in acc.labels.items() if str(lab.get("in_500")) == "1"}
    return {"all": (games, {"checked": False}),
            "sample": (sample, {"checked": True, "deals": len(deals), "excluded": len(want_s - ok),
                                # should-fix (fix D 9-13): a shorter prefix shows in the readout itself
                                "partial": len(deals) < FULL_PREFIX, "omitted": len(in_500) - len(sample)}),
            "census": ([key[k] for k in sorted(want_c & ok)],
                       {"checked": True, "census_complete": acc.census_complete, "partial": not acc.census_complete,
                        "excluded": len(want_c - ok)})}


def groups(label: dict, copy_: int) -> list[str]:
    """A game's comparison groups (plan 3.4): all, its copy, won, and per named cell lost there or cleared it."""
    out = ["all", f"copy:{copy_}"]
    won = str(label.get("won")) == "1"
    end = None if won or not label.get("end_cell") else cell_index(label["end_cell"])
    if won:
        out.append("won")
    for c in NAMED_CELLS:
        i = cell_index(c)
        if end == i:
            out.append(f"lost:{c}")
        elif won or (end is not None and end > i):
            out.append(f"cleared:{c}")
    return out


def _ante(row: dict | None) -> str:
    i = None if row is None else next_blind(row)
    return "?" if i is None else str(i // 3 + 1)


def checked(g: dict, fields) -> bool:
    """Whether a game's coverage receipt passes every named field (a game without one is unchecked)."""
    cov = g.get("coverage") or {}
    return all(cov.get(f) is True for f in fields)


def exit_record(g: dict, f: dict, pairs: list[dict], ante: str) -> dict:
    """One exit's R headroom (plan 3.4, item 7) from its firing's first evaluation, reconciled with its pair rows
    (code review r2 B8, r3 item 11): the pair count, the passing count, whether the best pair passes, and the best
    pair itself against the archived rr_log row (`round32_capture.best_pair_failures`: its identity, every reported
    scalar, finite statistics and consistent statuses on every scored pair). The best pair is R's own: the best
    passing pair, else the best scored pair. An exit that disagrees is unreconciled, and its R readout is withheld.
    Only the best pair's statistics are archived; the other pairs' statistics are capture-sourced (fix C point 2)."""
    e0 = f["evals"][0]
    ev = e0.get("eval") or {}
    mine = [p for p in pairs if p.get("firing") == f["key"] and p.get("k") == 0]
    best, bad = rc.best_pair_failures(ev, mine)
    passing = [p for p in mine if p.get("status") in ("pass", "fail") and p.get("passes") is True]
    mismatch = ["best_pair"] if bad else []
    if e0.get("pairs") is not None and len(mine) != e0["pairs"]:
        mismatch.append("pairs")
    if int(ev.get("passing") or 0) != len(passing):
        mismatch.append("passing")
    if best is not None:
        if int(ev.get("best_passes") or 0) != int(bool(best.get("passes"))):
            mismatch.append("best_passes")
    elif int(ev.get("best_passes") or 0):
        mismatch.append("best_passes")
    return {"copy": g["copy"], "deal": g["deal"], "firing": f["key"], "ante": ante, "outcome": e0.get("outcome"),
            "pairs_legal": ev.get("pairs_legal"), "passing": ev.get("passing"), "best_passes": ev.get("best_passes"),
            "stop": f.get("stop"), "reconciled": not mismatch, "mismatch": mismatch,
            "best_pair": None if best is None else {c: best.get(c) for c in (
                "sell_key", "buy_key", "cost", "r", "lb", "mean_new", "passes", "status")},
            "pair_statistics": "best pair archived (rr_log); other pairs capture-sourced"}


def game_readout(g: dict) -> tuple[list[tuple[str, str, float]], list[dict]]:
    """One game's plan 3.4 observations as (next-blind ante, metric, value), and its per-exit R records. Metrics by
    point kind read the original decision rows; coalescing serves the qualifying walk only (code review r2 B8). Mask
    classes are computed only when the game's coverage passes MASK_FIELDS (else each row counts as unchecked), and
    include the actions legal but absent from the table (`absent_legal`)."""
    from collections import Counter
    rec = g["records"]
    rows = sorted(rec["decisions"], key=lambda r: r["row"])
    by_id = {r["row"]: r for r in rows}
    by_step: dict[int, dict] = {}
    for r in rows:
        by_step.setdefault(r["step"], r)
    firings = {f["key"]: f for f in rec.get("rr_firings") or []}
    masks_ok = checked(g, MASK_FIELDS)
    obs: Counter = Counter()

    def add(row, metric, v=1.0):
        obs[(_ante(row), metric)] += v
    for o in rec.get("offers") or []:                     # offers seen and fates, by set and pack kind
        r0 = by_id.get((o.get("points") or [{}])[0].get("row"))
        kind = pack_kind(o["key"]) if o["area"] == "shop_booster" else o["set"]
        add(r0, f"offer:{o['area']}:{kind}:{o['fate']}")
        if o["area"] == "shop_vouchers":
            add(r0, f"voucher:{o['key']}")
            add(r0, f"voucher:{o['key']}:{o['fate']}")
    prev = None
    for r in rows:                                        # cash and interest at each point kind; packs; mask classes
        k = r["kind"]
        add(r, f"cash:{k}:points")
        add(r, f"cash:{k}:dollars", r["dollars"])
        add(r, f"cash:{k}:interest_now", r["interest_now"])
        nxt = r.get("interest_next_cashout")
        if isinstance(nxt, (int, float)):
            add(r, f"cash:{k}:interest_next_cashout", nxt)
            add(r, f"cash:{k}:interest_next_cashout_n")
        else:
            add(r, f"cash:{k}:interest_next_cashout_unavailable")
        pk = r.get("pack")
        if r["phase"] == "pack_opening" and k == "a" and pk:
            if prev is None or prev["phase"] != "pack_opening":
                add(r, f"pack:{pk['kind']}:opened")
                for x in pk.get("contents") or []:
                    add(r, f"pack:{pk['kind']}:content:{x['set']}")
            res = r.get("resolved") or {}
            if res.get("type") == rc.PICK:
                picked = next((x for x in pk.get("contents") or [] if x["sort_id"] == res.get("entity_sid")), None)
                add(r, f"pack:{pk['kind']}:pick:{picked['set'] if picked else '?'}")
            elif res.get("type") == rc.SKIP_PACK:
                add(r, f"pack:{pk['kind']}:skip")
        if not masks_ok:
            add(r, f"mask:{k}:unchecked")
        else:
            for (t, e, cards) in r.get("table") or []:
                add(r, f"mask:{k}:{mask_class(r, t, e, cards, firings)}")
            for (t, e) in absent_legal(r):
                add(r, f"mask:{k}:{mask_class(r, t, e, None, firings)}")
                add(r, f"absent:{k}:{t}")
        prev = r
    for x in rec.get("executed") or []:                   # reroll spending: one observation per executed reroll step
        if x["type"] != rc.REROLL:
            continue
        r = by_step.get(x["step"])
        who = "rr78" if x.get("rule") == "RR" else "network"
        add(r, f"reroll:{who}:n")
        if r is None or r.get("reroll_cost") is None:
            add(r, f"reroll:{who}:price_unknown")
        else:
            add(r, f"reroll:{who}:spend", 0 if int(r.get("free_rerolls") or 0) > 0 else int(r["reroll_cost"]))
    for s in rec.get("shelves") or []:                    # what each reroll's new shelf held
        if s["reason"] in ("after_network_reroll", "after_rr78_reroll"):
            who = "rr78" if s["reason"] == "after_rr78_reroll" else "network"
            for o in s["offers"]:
                if o["area"] == "shop_jokers":
                    add(by_id.get(s["row"]), f"reroll_shelf:{who}:{o['set']}")
    for c in rec.get("cashouts") or []:                   # the interest actually accrued, keyed by the next blind
        r = next((x for x in rows if x["step"] > c["step"]), None)
        add(r, "interest_accrued:cashouts")
        add(r, "interest_accrued:dollars", c["interest"])
    exits = []
    for f in firings.values():                            # RR78 stops; R's exit evaluation (k = 0), reconciled
        r0 = by_id.get(f["evals"][0].get("decision_row")) if f.get("evals") else None
        add(r0, f"rr78:stop:{f['stop']}")
        if not f.get("evals"):
            continue
        x = exit_record(g, f, rec.get("r_pairs") or [], _ante(r0))
        exits.append(x)
        add(r0, "r:exits")
        if not x["reconciled"]:
            add(r0, "r:exits_unreconciled")
            continue
        ev = f["evals"][0].get("eval") or {}
        add(r0, f"r:outcome:{x['outcome']}")
        for c in ("pairs_legal", "passing", "best_passes"):
            add(r0, f"r:{c}", float(ev.get(c) or 0))
        for c, v in ev.items():
            if c.startswith("inel_") and v not in ("", None):
                add(r0, f"r:{c}", float(v))
    return [(a, m, v) for (a, m), v in obs.items()], exits


def readouts(games: list[dict], acceptance: "Acceptance | None" = None) -> dict:
    """Plan 3.4's descriptive readouts. Per scope (`scopes`: the 1,500-game `sample` (the accepted prefix), as rates
    per sample game; the exact Ante 8 Boss `census`, partial while an arrival is missing; `all`, every game passed in,
    unchecked), each computed from its own members only (code review r2 B8), with its own per-exit R records
    (`r_exits`) and denominators, and per comparison group (all, copy, won, lost at / cleared each named cell): the
    number of games and, by next-blind ante, each metric's total and rate per game. A game the unchecked `all` scope
    cannot read is counted there (`unreadable`) and never stops another scope. Metrics: offers seen and fates by set
    and pack kind, voucher offers by key, cash and interest (displayed and accrued at the next CashOut) at each point
    kind, interest accrued per CashOut, reroll spending by executed reroll step (network and RR78) and what each new
    shelf held, pack contents and picks, mask classes (with the legal-but-absent queries), RR78 stops, R's reconciled
    exit evaluation."""
    out: dict[str, Any] = {}
    for scope, (members, meta) in scopes(games, acceptance).items():
        n: dict[str, int] = {}
        tot: dict[str, dict] = {}
        exits, bad = [], 0
        for g in members:
            try:
                obs, ex = game_readout(g)
            except (KeyError, TypeError, ValueError, AttributeError, IndexError):
                if meta["checked"]:
                    raise                                  # an accepted game that cannot be read is a defect, not data
                bad += 1
                continue
            exits += ex
            for grp in groups(g.get("label") or {}, g["copy"]):
                n[grp] = n.get(grp, 0) + 1
                t = tot.setdefault(grp, {})
                for a, m, v in obs:
                    t.setdefault(a, {}).setdefault(m, 0.0)
                    t[a][m] += v
        out[scope] = {"games": sum(1 for _ in members) - bad, **meta, **({"unreadable": bad} if not meta["checked"]
                                                                         else {}), "r_exits": exits, "groups": {
            grp: {"games": n[grp], "by_ante": {a: {m: {"total": v, "per_game": v / n[grp]} for m, v in sorted(ms.items())}
                                               for a, ms in sorted(tot[grp].items())}}
            for grp in sorted(n)}}
    return out


# ------------------------------------------------------------------------------------------------ Phase 1 estimates
METRICS = (("emax_horizon", "lower"), ("emax_horizon", "upper"), ("emax_all", "lower"), ("emax_all", "upper"))
FULL_PREFIX = 500                                          # the 500 sampled deals (plan 3.1)
RATIO_NON_ARRIVAL = 2659 / 1314                            # 2.0236: (3,000 - 341) / 1,314 non-arrivals (A2 item 5)
DRAWS, SEED = 2000, 32                                     # A2 item 4


def ratio_weights(acc: Acceptance) -> dict | None:
    """Plan 3.1's ratio-calibrated sensitivity (A2 item 5): arrivals 1, each non-arrival 2,659 / 1,314, at k = 500
    only; None (unavailable) for a shorter accepted prefix."""
    if acc.k != FULL_PREFIX:
        return None
    return {k: 1.0 if _arrival(acc.labels.get(k, {})) else RATIO_NON_ARRIVAL for k in acc.weights}


@functools.lru_cache(maxsize=8)
def bootstrap_counts(k: int, draws: int = DRAWS, seed: int = SEED):
    """A2 item 4: one set of draws per accepted prefix length k, the same for every rule: k prefix deals drawn with
    replacement, k per draw (generator seeded 32 for each k, so the draws do not depend on which rule asks first);
    returns how often each prefix deal (in prefix order) is drawn, shape (draws, k), read-only."""
    import numpy as np
    idx = np.random.default_rng(seed).integers(0, k, size=(draws, k))
    out = np.stack([np.bincount(r, minlength=k) for r in idx])
    out.setflags(write=False)
    return out


def _unit_points(u: dict, conv: dict) -> list[float]:
    if u["loss"] is None:
        return [0.0] * len(METRICS)
    f = 100.0 / WORLD_GAMES * conv[cell_name(u["loss"])]["conversion"]
    return [f * u["horizon" if m == "emax_horizon" else "all"][b] for m, b in METRICS]


def _units(rule: str, window: str, acc: Acceptance, by_key: dict) -> list[dict]:
    """One unit per weighed game: read games, and accepted games with no records read (blocked by label)."""
    return [unit(rule, window, by_key[k], by_key[k]["label"], k) if k in by_key else
            unit(rule, window, None, _label(acc, k), k) for k in acc.weights]


def _first_voucher_keys(game: dict, window: str) -> set[str | None] | None:
    """The voucher keys the unrestricted voucher walk (K11_any) could select at its first actionable decision (A2 item
    6, code review r3 item 9): the offer of each candidate that can itself be first at one of its rows (the row
    matching, `_feasible_first`), never a candidate that merely lists a row another candidate owns there. A key that
    is not recorded is None (unresolved). None: the game has no such decision."""
    w = walk(K11_ANY, window, game)
    first = set(w.first_rows)
    if not first:
        return None
    sid_key = {o["sort_id"]: o.get("key") for r in game["records"]["decisions"] for o in r.get("shelf") or []}
    sid_key.update({o["sort_id"]: o["key"] for o in game["records"].get("offers") or [] if o.get("key")})
    return {sid_key.get(c.offer) or None for c in w.candidates
            if any(x in first and _feasible_first(w.candidates, c, x) for x in c.rows)}


def k11_share(games: list[dict], acc: Acceptance, conv: dict, window: str) -> dict:
    """A2 item 6: K11's descriptive voucher-list share. One unrestricted voucher walk (K11's affordability, reserve and
    legality tests on any voucher; ties at a point by displayed area order) gives each game's first-anchor exposure
    (lower and upper, per ceiling) at the design weights; it is attributed to L_V, to other vouchers, or, when the
    voucher at the first anchor is unresolved, to neither. With x, y, u the L_V, other and unresolved exposure, the
    share lies in [x_lo / (x_lo + y_hi + u_hi), (x_hi + u_hi) / (x_hi + u_hi + y_lo)]; None where a denominator is
    zero (unavailable)."""
    by_key = {(g["copy"], g["deal"]): g for g in games}
    tot = {m: {s: {b: 0.0 for b in ("lower", "upper")} for s in ("list", "other", "unresolved")}
           for m in ("emax_horizon", "emax_all")}
    for k, wt in acc.weights.items():
        g = by_key.get(k)
        if g is None:                                  # blocked by label: any voucher, or none, could be first
            u = unit(K11_ANY, window, None, _label(acc, k), k)
            keys = {None} if u["anchors"] else None
        else:
            keys = _first_voucher_keys(g, window)
            u = unit(K11_ANY, window, g, g["label"], k)
        if keys is None:
            continue
        side = "unresolved" if None in keys else "list" if keys <= set(L_V) else \
            "other" if not keys & set(L_V) else "unresolved"      # an unknown key bounds the share (r3 item 9)
        for (m, b), v in zip(METRICS, _unit_points(u, conv)):
            tot[m][side][b] += float(wt) * v
    out = {}
    for m, t in tot.items():
        x, y, u = t["list"], t["other"], t["unresolved"]
        lo_d, hi_d = x["lower"] + y["upper"] + u["upper"], x["upper"] + u["upper"] + y["lower"]
        out[m] = {"lower": x["lower"] / lo_d if lo_d else None, "upper": (x["upper"] + u["upper"]) / hi_d if hi_d else None,
                  "exposure": t}
    return out


def phase1_estimates(games: list[dict], acceptance, conv: dict, labels: dict | None = None) -> dict:
    """Per rule-window: E_max (within the horizon and over all later cells, lower and upper) at the design weights;
    the ratio-calibrated sensitivity at k = 500 ("unavailable" below it, A2 item 5); and the Phase 1 bootstrap interval
    (A2 item 4): the census arrivals fixed at their observed contributions, the k accepted prefix deals resampled with
    replacement with every copy of a drawn deal (`bootstrap_counts`, 2,000 draws, seed 32, one set per k; 2.5 and 97.5
    percentiles). K11's voucher-list share (A2 item 6, `k11_share`) and the unrestricted walk's own E_max (`K11_any`,
    a readout, never a rule) beside the frozen K11 row. A withheld gate is reported, not estimated. `labels` is kept
    for the call shape; the acceptance's labels are read."""
    import numpy as np
    if not callable(acceptance) and not isinstance(acceptance, Acceptance):
        acceptance = Acceptance.unchecked(acceptance)
    by_key = {(g["copy"], g["deal"]): g for g in games}
    out: dict[str, Any] = {}
    for rule in (*RULES, K11_ANY):
        acc = acceptance("K11" if rule == K11_ANY else rule) if callable(acceptance) else acceptance
        if acc.withheld():
            out[rule] = {"withheld": acc.withheld()}
            continue
        sens = ratio_weights(acc)
        deals = list(acc.prefix_deals)
        col = {d: i for i, d in enumerate(deals)}
        counts = bootstrap_counts(len(deals)) if deals else None
        res = {}
        for window in ("mid", "late", "early"):
            per_deal = np.zeros((len(deals), len(METRICS)))
            fixed, est, est_s = (np.zeros(len(METRICS)) for _ in range(3))
            for u in _units(rule, window, acc, by_key):
                p = np.array(_unit_points(u, conv))
                w = float(acc.weights[u["key"]])
                est += w * p
                if sens is not None:
                    est_s += sens[u["key"]] * p
                if _arrival(acc.labels.get(u["key"], {})) or u["deal"] not in col:
                    fixed += w * p                          # a census arrival: fixed (A2 item 4)
                else:
                    per_deal[col[u["deal"]]] += w * p
            boot = (counts @ per_deal + fixed) if deals else np.tile(fixed, (DRAWS, 1))
            lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
            r: dict = {}
            for j, (m, b) in enumerate(METRICS):
                r.setdefault(m, {})[b] = {"estimate": float(est[j]),
                                          "ratio_2_0236": "unavailable" if sens is None else float(est_s[j]),
                                          "interval": [float(lo[j]), float(hi[j])]}
            res[window] = r
        out[rule] = res
    acc11 = acceptance("K11") if callable(acceptance) else acceptance
    out["k11_list_share"] = {} if acc11.withheld() else {w: k11_share(games, acc11, conv, w)
                                                         for w in ("mid", "late", "early")}
    out["draws"], out["seed"] = DRAWS, SEED
    return out


# ------------------------------------------------------------------------------------------------ loading
def load_game(line: dict, capture_dir, label: dict) -> dict:
    """A game from its Round 32 line, its capture parts (records and public only; the hidden part is never read
    here) and its sample.tsv row. Every card brief's set is derived from its center key (`with_sets`)."""
    from pathlib import Path
    parts = (line.get("round32") or {}).get("parts") or {}
    rec = with_sets(rc.load_part(Path(capture_dir) / parts["records"]["file"]))
    pub = rc.load_public(Path(capture_dir) / parts["public"]["file"])
    states = {r["row"]: rc.record_state(pub, None, r["public_ref"])[0] for r in rec["decisions"]}
    return {"copy": rec["copy"], "deal": rec["deal"], "records": rec, "states": states, "label": label}
