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
- **Readouts (3.4):** `readouts(games)`.

A game here is {"copy", "deal", "records" (the capture's records part), "states" (row id -> the row's public part),
"label" (its sample.tsv row)}; `load_game` builds one from a Round 32 output.
"""
from __future__ import annotations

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
    return [o for o in row["shelf"] if o["area"] == area]


def _shop_point(row: dict) -> bool:
    return row["phase"] == "shop"


def evaluate(rule: str, row: dict, state: dict, ctx: dict | None = None) -> Eval:
    """One rule at one decision point (plan 4.3). Purchase and open rules apply at shop points of every kind; the
    opened-pack rules at pack decisions; K12 at the network's own shop actions (kind a)."""
    ctx = ctx or context(state)
    if rule in PURCHASE:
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
    if rule == "K11":
        hit = [o for o in _shelf(row, "shop_vouchers") if o["key"] in L_V and o.get("cost") is not None
               and int(o["cost"]) <= int(row["dollars"]) - 25]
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
    """The ordinal (0-23) of the next blind actually played: the blinds beaten so far (no blind is ever skipped in
    this arm, phase0_data.md D1), checked against the row's ante."""
    n = row.get("blinds_beaten")
    if n is None or n < 0 or n > A8_BOSS:
        return None
    return n if n // 3 + 1 == int(row["ante"]) else None


def cell_name(i: int) -> str:
    return f"A{i // 3 + 1}_{CELLS[i % 3]}"


def cell_index(name: str) -> int:
    a, c = name.split("_")
    return (int(a[1:]) - 1) * 3 + CELLS.index(c)


def horizon(i: int) -> tuple[int, int]:
    """From the qualifying point's next blind through the following ante's Boss, capped at the Ante 8 Boss."""
    return i, min(3 * (i // 3 + 2) - 1, A8_BOSS)


@dataclass
class Walk:
    certain: list[int] = field(default_factory=list)     # row ids of certain qualifying points
    possible: list[int] = field(default_factory=list)    # row ids of qualifying points not established (unknowns)
    blinds: dict[int, int | None] = field(default_factory=dict)   # row id -> next blind ordinal

    @property
    def first_certain(self) -> int | None:
        xs = [self.blinds[r] for r in self.certain if self.blinds.get(r) is not None]
        return min(xs) if xs else None

    @property
    def first_possible(self) -> int | None:
        xs = [self.blinds[r] for r in self.certain + self.possible if self.blinds.get(r) is not None]
        return min(xs) if xs else None


def in_window(row: dict, window: str) -> bool | None:
    i = next_blind(row)
    if i is None:
        return None
    lo, hi = WINDOWS[window]
    return lo <= i // 3 + 1 <= hi


def k13_exit_free(rows: list[dict]) -> dict[Any, bool]:
    """K13's retrospective label: per shop visit, whether the baseline left it with a joker slot free (the visit's
    post-scripted exit row)."""
    return {r["visit"]: int(r["jokers_held"]) < int(r["joker_slots"]) for r in rows if r["kind"] == "c"}


def walk(rule: str, window: str, game: dict) -> Walk:
    """The qualifying walk of one rule in one window over one game's decision points in engine order (plan 4.1)."""
    rows = game["records"]["decisions"]
    states = game["states"]
    fate = {o["sort_id"]: o["fate"] for o in game["records"]["offers"]}
    exit_free = k13_exit_free(rows) if rule == "K13" else {}
    w = Walk()
    selected: dict[int, list[tuple[int, Eval]]] = {}
    for r in rows:
        inw = in_window(r, window)
        w.blinds[r["row"]] = next_blind(r)
        if inw is False:
            continue
        st = states.get(r["row"])
        ev = Eval("unknown") if st is None or inw is None else evaluate(rule, r, st)
        if ev.status == "no":
            continue
        if rule in PURCHASE:
            if ev.status == "unknown":
                w.possible.append(r["row"])             # it could select some offer here and supersede
                continue
            if rule == "K13":
                res = r.get("resolved") or {}
                buys_joker = res.get("type") == rc.BUY and any(
                    o["sort_id"] == res.get("entity_sid") and o["set"] == "Joker" for o in r["shelf"])
                if buys_joker:
                    continue
                free = exit_free.get(r["visit"])
                if free is False:
                    continue
                if free is None:
                    w.possible.append(r["row"])
                    continue
            selected.setdefault(ev.offer, []).append((r["row"], ev))
        elif rule in PACK:
            res = r.get("resolved") or {}
            if res.get("type") not in (rc.PICK, rc.SKIP_PACK):
                continue                                 # a sell or a use is not a qualifying point
            if ev.status == "unknown" or ev.legal is None:
                w.possible.append(r["row"])
                continue
            if not ev.legal:
                continue
            same = res.get("type") == rc.PICK and res.get("entity_sid") == ev.offer and \
                list(res.get("card_sids") or []) == _sids(r, ev.action[2])
            if not same:
                w.certain.append(r["row"])
        else:                                            # K12
            (w.possible if ev.status == "unknown" else w.certain).append(r["row"])
    if rule in PURCHASE:
        for sid, pts in selected.items():
            legal = [(rid, ev) for rid, ev in pts if ev.legal is not False]
            if not legal:
                continue
            f = fate.get(sid, "unknown")
            if f in ("bought", "opened", "redeemed"):
                continue
            last_id, last = legal[-1]
            later_unknown = any(rid > last_id for rid in w.possible)
            if last.legal is None or f == "unknown" or later_unknown:
                w.possible += [rid for rid, ev in legal if rid == last_id or ev.legal is True][-2:]
            else:
                w.certain.append(last_id)
    w.certain.sort()
    w.possible = sorted(set(w.possible) - set(w.certain))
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


def exposure(rule: str, window: str, games: list[dict], weights: dict, conv: dict, missing: dict | None = None) -> dict:
    """One rule-window row (plan 7, 4.1): appearance, E_max within the horizon (provisional) and over all later cells
    with certain (lower) and possible (upper) bounds, recurrence, the winner ledger and W_1. `weights`: (copy, deal) ->
    design weight; `missing`: (copy, deal) -> label for games without usable records (each keeps its weight in the
    upper bounds from the window's first blind)."""
    lo_cell = (WINDOWS[window][0] - 1) * 3
    c_h = {"lower": 0.0, "upper": 0.0}
    c_all = {"lower": 0.0, "upper": 0.0}
    copies = {"lower": set(), "upper": set()}
    deals = {"lower": set(), "upper": set()}
    winners = {"certain": [], "possible": []}
    w1 = 0.0
    recur = {"certain": 0, "possible": 0}
    by_cell: dict[str, float] = {}
    for g in games:
        key = (g["copy"], g["deal"])
        wt = float(weights.get(key, 0.0))
        if wt <= 0:
            continue
        wk = walk(rule, window, g)
        fc, fp = wk.first_certain, wk.first_possible
        loss = loss_cell(g["label"])
        if fc is not None:
            copies["lower"].add(g["copy"])
            deals["lower"].add(g["deal"])
        if fp is not None:
            copies["upper"].add(g["copy"])
            deals["upper"].add(g["deal"])
        recur["certain"] += int(len(wk.certain) >= 2)
        recur["possible"] += int(len(wk.certain) + len(wk.possible) >= 2)
        won = str(g["label"].get("won")) == "1"
        if won:
            if fc is not None:
                winners["certain"].append(list(key))
                if horizon(fc)[1] < A8_BOSS:
                    w1 += 100.0 * wt / WORLD_GAMES
            elif fp is not None:
                winners["possible"].append(list(key))
        if loss is None:
            continue
        f = 100.0 * wt / WORLD_GAMES * conv[cell_name(loss)]["conversion"]
        if fc is not None and fc <= loss <= horizon(fp)[1]:
            c_h["lower"] += f
            by_cell[cell_name(loss)] = by_cell.get(cell_name(loss), 0.0) + wt
        if fp is not None and fp <= loss <= horizon(fc if fc is not None else max(
                wk.blinds[r] for r in wk.possible + wk.certain if wk.blinds.get(r) is not None))[1]:
            c_h["upper"] += f
        if fc is not None and loss >= fc:
            c_all["lower"] += f
        if fp is not None and loss >= fp:
            c_all["upper"] += f
    hi_end = horizon(WINDOWS[window][1] * 3 - 1)[1]
    for key, label in (missing or {}).items():         # no usable records: possibly exposed anywhere in the window
        wt = float(weights.get(key, 0.0))
        loss = loss_cell(label)
        copies["upper"].add(key[0])
        deals["upper"].add(key[1])
        if str(label.get("won")) == "1":
            winners["possible"].append(list(key))
        if loss is not None and loss >= lo_cell and wt > 0:
            f = 100.0 * wt / WORLD_GAMES * conv[cell_name(loss)]["conversion"]
            c_all["upper"] += f
            if loss <= hi_end:
                c_h["upper"] += f
    return {"rule": rule, "window": window, "copies": {k: sorted(v) for k, v in copies.items()},
            "deals": {k: len(v) for k, v in deals.items()}, "emax_horizon": c_h, "emax_all": c_all,
            "weighted_losses_by_cell": by_cell, "recurrence": recur, "winners": winners, "w1": w1}


def status(row: dict) -> dict:
    """Phase 1 status of one rule-window row (plan 7, item 9): failed only when coverage establishes the all-later
    E_max below the floor; passes the Phase 1 gate when the certain bounds clear it; the roster test (6.5) needs the
    upper provisional E_max minus W_1 at the floor; every other row is unresolved with its reason. Early rows: exposure
    only (failed or unresolved, "unvalidated horizon")."""
    if row["emax_all"]["upper"] < FLOOR:
        return {"status": "failed", "reason": "all-later E_max below the floor"}
    if row["window"] == "early":
        return {"status": "unresolved", "reason": "unvalidated horizon"}
    appear = len(row["copies"]["lower"]) == 3 and row["deals"]["lower"] >= MIN_DEALS
    if appear and row["emax_horizon"]["lower"] >= FLOOR:
        roster = row["emax_horizon"]["upper"] - row["w1"] >= FLOOR
        return {"status": "phase1_pass", "roster": roster,
                "reason": "" if roster else "winner risk (outside the horizon)"}
    could = len(row["copies"]["upper"]) == 3 and row["deals"]["upper"] >= MIN_DEALS and \
        row["emax_horizon"]["upper"] >= FLOOR
    if could:
        return {"status": "unresolved", "reason": "incomplete coverage"}
    return {"status": "unresolved", "reason": "unvalidated horizon" if row["emax_horizon"]["upper"] < FLOOR
            else "appearance below the gate (copies or deals)"}


def phase1_table(games: list[dict], weights: dict, conv: dict, missing: dict | None = None) -> list[dict]:
    """Every rule's class row: its mid and late window rows and the Phase 1-only early row, with statuses."""
    out = []
    for rule in RULES:
        rows = []
        for window in ("mid", "late", "early"):
            r = exposure(rule, window, games, weights, conv, missing)
            r.update(status(r))
            rows.append(r)
        out.append({"rule": rule, "windows": rows})
    return out


# ------------------------------------------------------------------------------------------------ mask facts
# The row fields that hold plan 3.3's mask layers (the one place their names live). At eabbfa947 the capture records
# `env.action_masks()` (the plan's base mask) as `wrapper_mask` and the policy mask the network acts under as
# `net_mask`; its `base_mask` is table membership only. Fix A renames them: rewire this accessor, nothing else.
MASK_FIELDS = {"base": "wrapper_mask", "network": "net_mask"}
ABSENT_LEGAL = (21, rc.BUY_AND_USE)                  # legal independently of the table (plan 3.3), with sells at round_eval


def mask_layers(row: dict) -> tuple[str | None, str | None]:
    """(base, network) mask bits over the row's table; None where the row recorded no such layer."""
    return row.get(MASK_FIELDS["base"]), row.get(MASK_FIELDS["network"])


def _tuple_fact(row: dict, t: int, e: int | None, cards) -> str | None:
    """A targeted tuple's engine legality from the captured facts alone, whether or not the table holds it: "legal",
    "illegal" or "unknown"; None when the query names no cards."""
    if cards is None:
        return None
    area = "consumables" if t == rc.USE else "pack_cards" if t == rc.PICK else None
    tuples = None if area is None or e is None else legal_tuples(row, area, e)
    if tuples is None:
        return "unknown"
    return "legal" if tuple(cards) in tuples else "illegal"


def scripted_context(row: dict, firings: dict | None) -> dict | None:
    """The scripted decision at a row the network does not decide: an RR78 decision (the exit proposal that fired it,
    or a kind b post-reroll shelf) with R's evaluation there (outcome, ineligible-pair counts by class) and RR78's
    next step ("reroll", "trade" or "stop:<reason>"); the post-scripted exit (kind c), where only NextRound runs."""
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
    return None


def action_facts(row: dict, t: int, e: int | None = None, cards=None, firings: dict | None = None) -> dict:
    """Plan 3.3's separate facts for one queried action at one decision row, from reads only: engine legality (type
    mask, entity mask and, for a targeted tuple, the resolver's independent check even when the table holds it), table
    presence, base- and network-mask membership ("n/a" for the network at a scripted point) and the scripted
    decision there. `firings`: the game's rr_firings by key (records), for R's and RR78's facts."""
    tg = row.get("targeting") or {}
    tm = tg.get("type_mask")
    type_legal = None if tm is None else (t < len(tm) and tm[t] == "1")
    ent = None if e is None else entity_legal(row, t, e)
    tup = _tuple_fact(row, t, e, cards)
    parts = [type_legal] + ([ent] if e is not None else []) + \
        ([None if tup == "unknown" else tup == "legal"] if tup is not None else [])
    legal = False if False in parts else (None if None in parts else True)
    i = in_table(row, t, e, cards)
    base, net = mask_layers(row)
    scripted = scripted_context(row, firings)
    if i is None:
        b = n = None
    else:
        b = None if base is None or i >= len(base) else base[i] == "1"
        n = "n/a" if (net is None and row.get("kind") in ("b", "c")) else \
            (None if net is None or i >= len(net) else net[i] == "1")
    return {"type_legal": type_legal, "entity_legal": ent, "tuple": tup, "engine_legal": legal, "table_index": i,
            "base": b, "network": n, "scripted": scripted}


def classify(f: dict, row: dict, t: int) -> str:
    """Plan 3.3's class from the separate facts: engine_illegal, unknown, legal_absent (legality established
    independently of the table: types 21 and 22, sells at round_eval), base_masked (in the table, base mask off),
    wrapper_masked (base on, network off), rule_excluded (a scripted point's alternative: RR78's stop or R's choice,
    or the post-scripted exit; the reason is in the facts), scripted (the action the script took there), available
    (base and network on)."""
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
        res = row.get("resolved") or {}
        took = res.get("index") == f["table_index"] and res.get("type") == t
        return "scripted" if took else "rule_excluded"
    if f["network"] is None:
        return "unknown"
    return "available" if f["network"] else "wrapper_masked"


def mask_class(row: dict, t: int, e: int | None = None, cards=None, firings: dict | None = None) -> str:
    """Plan 3.3's class of one action at one row (`classify` of `action_facts`)."""
    return classify(action_facts(row, t, e, cards, firings), row, t)


# ------------------------------------------------------------------------------------------------ readouts
def readouts(games: list[dict], subset: Callable[[dict], bool] = lambda g: True) -> dict:
    """Plan 3.4's descriptive readouts by copy and next-blind ante: offers seen and their fates by set and pack kind,
    cash and interest at each point kind, reroll spending (network and RR78) and what each new shelf held, pack
    contents and picks, voucher offers by key, the mask classes of each point's table, R's per-exit headroom."""
    from collections import Counter, defaultdict
    out: dict[str, Any] = defaultdict(Counter)
    for g in games:
        if not subset(g):
            continue
        rec = g["records"]
        rows = {r["row"]: r for r in rec["decisions"]}
        for o in rec["offers"]:
            r0 = rows[o["points"][0]["row"]]
            i = next_blind(r0)
            a = "?" if i is None else i // 3 + 1
            kind = pack_kind(o["key"]) if o["area"] == "shop_booster" else o["set"]
            out[f"offers/{g['copy']}/{a}"][f"{o['area']}:{kind}:{o['fate']}"] += 1
            if o["area"] == "shop_vouchers":
                out["vouchers"][o["key"]] += 1
        firings = {f["key"]: f for f in rec.get("rr_firings") or []}
        for r in rec["decisions"]:
            i = next_blind(r)
            a = "?" if i is None else i // 3 + 1
            c = out[f"cash/{g['copy']}/{a}/{r['kind']}"]
            c["n"] += 1
            c["dollars"] += r["dollars"]
            c["interest_now"] += r["interest_now"]
            if r["phase"] == "pack_opening" and r["pack"]:
                for x in r["pack"]["contents"]:
                    out[f"pack/{r['pack']['kind']}"][f"content:{x['set']}"] += 1
                res = r.get("resolved") or {}
                if res.get("type") == rc.PICK:
                    picked = next((x for x in r["pack"]["contents"] if x["sort_id"] == res.get("entity_sid")), None)
                    out[f"pack/{r['pack']['kind']}"][f"pick:{picked['set'] if picked else '?'}"] += 1
                elif res.get("type") == rc.SKIP_PACK:
                    out[f"pack/{r['pack']['kind']}"]["skip"] += 1
            for (t, e, cards) in r.get("table") or []:
                out[f"mask/{r['kind']}"][mask_class(r, t, e, cards, firings)] += 1
            res = r.get("resolved") or {}
            if res.get("type") == rc.REROLL:
                who = "rr78" if res.get("rule") == "RR" else "network"
                out[f"rerolls/{g['copy']}/{a}"][f"{who}:n"] += 1
                out[f"rerolls/{g['copy']}/{a}"][f"{who}:spend"] += debit(r) or 0
        for x in (s for s in rec["shelves"] if s["reason"] in ("after_network_reroll", "after_rr78_reroll")):
            for o in x["offers"]:
                if o["area"] == "shop_jokers":
                    out[f"reroll_shelf/{x['reason']}"][o["set"]] += 1
        for f in rec["rr_firings"]:
            e0 = (f["evals"] or [{}])[0].get("eval") or {}
            out["r_headroom"]["exits"] += 1
            out["r_headroom"]["pairs_legal"] += int(e0.get("pairs_legal") or 0)
            out["r_headroom"]["passing"] += int(e0.get("passing") or 0)
            out["r_headroom"]["best_passes"] += int(e0.get("best_passes") or 0)
    return {k: dict(v) for k, v in out.items()}


# ------------------------------------------------------------------------------------------------ loading
def load_game(line: dict, capture_dir, label: dict) -> dict:
    """A game from its Round 32 line, its capture parts (records and public only; the hidden part is never read
    here) and its sample.tsv row."""
    from pathlib import Path
    parts = (line.get("round32") or {}).get("parts") or {}
    rec = rc.load_part(Path(capture_dir) / parts["records"]["file"])
    pub = rc.load_public(Path(capture_dir) / parts["public"]["file"])
    states = {r["row"]: rc.record_state(pub, None, r["public_ref"])[0] for r in rec["decisions"]}
    return {"copy": rec["copy"], "deal": rec["deal"], "records": rec, "states": states, "label": label}
