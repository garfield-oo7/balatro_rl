"""Round 29 LHF: LH v2 also plays The Wheel, The House, The Mark and The Fish at Antes 4-7 from public information
(notes/decisions/rust_port/round29_plan.md section 3, FROZEN 21 Nov 2026). Imported only for arms with `lhf`.

**Routing (3.1).** `LHFHand` is a `LookaheadHandV2Var`. At every routed decision outside an F blind it calls LH v2
itself (`super().choose`: the same k, the same `_check_draws`). An F decision is a routed decision in a Boss blind whose
key is in `GATED_BOSSES` at ante 4-7, disabled or not. There LHF steps aside exactly when gate J is on or the full
`scores_allowed` predicate is false (the network plays, an `lhf_aside` row is logged); otherwise it decides. No F
decision calls `_check_draws`.

**Projection, then decision.** `project` is the only reader of the raw areas. It returns the public inputs (a JSON
value): face-up hand cards scrubbed as LH v2 scrubs them, a face-down slot's forced flag only, the revealed play area,
the unseen pool Pi as a sorted multiset of public keys (draw pile + face-down hand + discards in M, 3.2), the known
out-of-draw cards as a sorted multiset of keys, the counts, the guards and the live `sim.next_sort_id`. Nothing after
it reads a sort id, slot binding or pile order of a hidden card.

**Pool memory M and guards (3.2, 3.3).** `Tracker` is driven by the play loop on every step of an F blind at ante 4-7
(treatment only): M = opaque sort ids of hand cards that were face down when discarded in this blind and are still in
the discard pile; reset at blind entry and on disable. The Mark guard drops after Pareidolia was held or a consumable
was used in this blind; the order guard needs rank sort and drops after a consumable use, a PlayHand with DNA in the
pre-action jokers, or face-up hand cards out of non-increasing rank-sort order, for the rest of the blind.

**Hidden path (3.3-3.6)** when a hand card is face down or M is non-empty: S = 8 joint samples of Pi onto the hidden
hand places (in maximal runs between visible keys while the order guard holds) and the M places, each pick keeping an
exact interval matching (`feasible`); every candidate (each sample's best legal play plus its keep-set complements
with an exact legal entry) is valued on all eight samples; boards are built from stand-ins (`stand_in`, a pure function
of the public key) with synthetic ids allocated from the live `sim.next_sort_id`. **Plain path (3.1)** otherwise: LH
v2's procedure on a canonical public snapshot (deck from Pi in key order, synthetic ids), with the terminal rule.

**Logging (3.7).** F decision rows carry `lhf`=1, `path`, `n_face_down`, `pool_size`, `m_size`, `n_cand`, `seeds`,
`guard_mark`, `guard_order`, `v_gap`, `h2_boards` (boards the live H2 check verified: every Scorer build's import in the smoke, 0
with the check off); step-asides are rows of kind `row`=`lhf_aside` with `reason`. LH v2's columns,
counts keys and `lh_*` fields are unchanged; per-game `lhf_*` fields are added for this arm only.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from bisect import bisect_left
from dataclasses import dataclass
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from typing import Any

import numpy as np

import lookahead_hand_rule as lhr
import public_view as pv

VERSION = 1
S = 8                                  # joint samples (3.5)
STREAM = 29                            # the round's stream tag (3.5)
ANTES = (4, 5, 6, 7)
POOL = "remaining_view_v1"
PLAY, DISCARD, USE_CONSUMABLE = 0, 1, 11
FACE_IDS = (11, 12, 13)
PAREIDOLIA, DNA = "j_pareidolia", "j_dna"
CONT_DRAWS, CONT_DEPTH = 1, 1          # the hidden path's continuation instance (3.4 step 4)
H2_ENV = "LHF_H2_CHECK"                # the live H2 provenance check (smoke only; off in production)
SUIT_ORDER = {"Spades": 4, "Hearts": 3, "Clubs": 2, "Diamonds": 1}      # engine suit_nominal order
SUIT_LETTER = {"Spades": "S", "Hearts": "H", "Clubs": "C", "Diamonds": "D"}
RANK_CODE = {14: "A", 13: "K", 12: "Q", 11: "J", 10: "T"}
NEG, POS = (-1,), (2,)                 # below / above every rank-sort key


def module_sha256() -> str:
    return hashlib.sha256(Path(__file__).read_bytes()).hexdigest()


def config(plain_draws: int = lhr.DRAWS, plain_depth: int = lhr.DEPTH) -> dict[str, Any]:
    """The treatment's `lhf` identity block (3.7)."""
    return {"version": VERSION, "S": S, "pool": POOL, "mark_constraint": "guarded", "order_channel": "guarded",
            "streams": STREAM, "continuation_draws": CONT_DRAWS, "continuation_depth": CONT_DEPTH,
            "plain_path": {"look": "wrapped", "draws": int(plain_draws), "depth": int(plain_depth)},
            "module_sha256": module_sha256()}


# ------------------------------------------------------------------------------------------------ keys
def public_key(c: dict[str, Any]) -> tuple:
    """The public card key of a snapshot card dict after LH v2's scrub (Stone rankless)."""
    return pv.public_key(lhr.scrub(c))


def is_stone_key(k: tuple) -> bool:
    return k[2] == pv.STONE


def rank_key(k: tuple) -> tuple:
    """LHF's rank-sort key (3.3): non-Stone above Stone, rank (nominal plus face nominal, monotone in the rank id),
    suit nominal; every Stone equal."""
    if is_stone_key(k):
        return (0, 0, 0)
    return (1, int(k[0]), SUIT_ORDER[k[1]])


def is_face_key(k: tuple) -> bool:
    """The Mark's flip rule without Pareidolia: J, Q or K by rank, never a Stone (card.lua:957-969)."""
    return not is_stone_key(k) and int(k[0]) in FACE_IDS


def as_key(x) -> tuple:
    """A key back from JSON (lists) to a tuple."""
    return tuple(x)


# ------------------------------------------------------------------------------------------------ matching (3.3)
def feasible(places: list[tuple[tuple, tuple]], members: list[tuple]) -> bool:
    """Whether every place (lo, hi), an inclusive rank-key interval, can take its own member (rank keys, a multiset):
    places by increasing upper bound, each given the smallest remaining member at or above its lower bound."""
    pts = sorted(members)
    for lo, hi in sorted(places, key=lambda p: p[1]):
        i = bisect_left(pts, lo)
        if i == len(pts) or pts[i] > hi:
            return False
        pts.pop(i)
    return True


class Infeasible(AssertionError):
    """The public constraints admit no complete assignment of the pool to the places (an invariant failure)."""


@dataclass(frozen=True)
class Place:
    kind: str                          # "hand" or "m"
    index: int                         # hand slot or M place number
    lo: tuple
    hi: tuple
    run: int                           # hidden run number (order on), else -1


def build_places(slots: list[tuple | None], m_size: int, order_on: bool) -> list[Place]:
    """The places in visiting order: hidden hand runs top to bottom (bounds inclusive, from the adjacent visible keys
    or the hand's ends) with the order guard on, else hidden slots in slot order with no bound; then the M places.
    `slots`: a visible slot's public key, None for a hidden slot."""
    out: list[Place] = []
    n = len(slots)
    if order_on:
        i, run = 0, 0
        while i < n:
            if slots[i] is not None:
                i += 1
                continue
            j = i
            while j < n and slots[j] is None:
                j += 1
            hi = rank_key(slots[i - 1]) if i > 0 else POS
            lo = rank_key(slots[j]) if j < n else NEG
            out += [Place("hand", s, lo, hi, run) for s in range(i, j)]
            run, i = run + 1, j
    else:
        out += [Place("hand", s, NEG, POS, -1) for s, v in enumerate(slots) if v is None]
    out += [Place("m", i, NEG, POS, -1) for i in range(m_size)]
    return out


def sample_assignment(pool: list[tuple], places: list[Place], mark: bool, rng) -> tuple[list[tuple], list[tuple]]:
    """One joint sample (3.3 "Sampling places"): (the key given to each place, in `places` order; the unused members
    D_s in public-key order). At each place the kept members are those that fit it (interval, and The Mark's filter
    when `mark`) and whose removal leaves a complete matching of the later places; one `rng.integers(len(keep))` call
    picks among them, listed in public-key order with multiplicity. Raises Infeasible only when the public constraints
    admit no complete assignment."""
    remaining = sorted(pool)
    elig = is_face_key if mark else (lambda k: True)

    def ok(rest: list[Place], rem: list[tuple]) -> bool:
        return feasible([(p.lo, p.hi) for p in rest], [rank_key(k) for k in rem if elig(k)])

    if not ok(places, remaining):
        raise Infeasible(f"LHF: no complete assignment of {len(remaining)} pool members to {len(places)} places")
    out = []
    for i, p in enumerate(places):
        rest = places[i + 1:]
        keep: list[tuple] = []
        for key, grp in groupby(remaining):
            n = len(list(grp))
            if not (elig(key) and p.lo <= rank_key(key) <= p.hi):
                continue
            rem = list(remaining)
            rem.remove(key)
            if ok(rest, rem):
                keep += [key] * n
        if not keep:
            raise Infeasible(f"LHF: no member fits place {p} with a complete matching left")
        pick = keep[int(rng.integers(len(keep)))]
        remaining.remove(pick)
        out.append(pick)
    return out, remaining


def hand_and_m(slots: list[tuple | None], places: list[Place], picks: list[tuple]) -> tuple[dict[int, tuple], list[tuple]]:
    """(hidden slot -> key, M keys in place order): a run's picks sorted by descending rank-sort key, ascending public
    key on ties, top to bottom (order on); with order off each hidden slot keeps its own pick."""
    hand: dict[int, tuple] = {}
    runs: dict[int, list[tuple[Place, tuple]]] = {}
    m: list[tuple] = []
    for p, k in zip(places, picks):
        if p.kind == "m":
            m.append(k)
        elif p.run < 0:
            hand[p.index] = k
        else:
            runs.setdefault(p.run, []).append((p, k))
    for items in runs.values():
        keys = sorted((k for _, k in items), key=lambda k: (tuple(-x for x in rank_key(k)), k))
        for (p, _), k in zip(sorted(items, key=lambda pk: pk[0].index), keys):
            hand[p.index] = k
    return hand, m


# ------------------------------------------------------------------------------------------------ stand-ins (3.6)
def _front(k: tuple) -> str:
    if is_stone_key(k):
        return "S_2"
    r = int(k[0])
    return f"{SUIT_LETTER[k[1]]}_{RANK_CODE.get(r, str(r))}"


@lru_cache(maxsize=None)
def _template(front: str, center: str, edition: str, seal: str) -> str:
    """The engine's own card dict for (front, enhancement, edition, seal), added to a fresh scratch game (no deal is
    played), as JSON text. A constant of the engine, never of the live game."""
    import jackdaw._core as jd
    g = jd.Game.new("b_red", 1, "LHF29_TEMPLATE")
    before = int(json.loads(g.snapshot())["sim"]["next_sort_id"])
    spec = {"op": "add", "key": front, **({"enhancement": center} if center != "c_base" else {}),
            **({"edition": edition} if edition else {}), **({"seal": seal} if seal else {})}
    g.apply_setup(json.dumps(spec))
    cards = [c for a in json.loads(g.snapshot())["areas"].values() if isinstance(a, list) for c in a
             if c.get("sort_id") == before]
    if len(cards) != 1:
        raise RuntimeError(f"LHF: template for {spec} not found")
    return json.dumps(cards[0], sort_keys=True)


def stand_in(k: tuple, sid: int, forced: bool = False) -> dict[str, Any]:
    """The canonical reconstruction of public key `k` (3.6): a fresh dict built from the key alone (an engine template
    for its front, enhancement, edition and seal, then debuff and the chip bonus from the key), face up, with synthetic
    sort id `sid` and the slot's visible forced flag. The same dict whichever pool member carries `k`."""
    rank, suit, center, edition, seal, debuff, bonus = k
    c = lhr.scrub(json.loads(_template(_front(k), str(center), str(edition), str(seal))))
    ab = c["ability"]
    ab["perma_bonus"] = float(bonus) - float(ab.get("bonus", 0) or 0)
    ab["hands_played_at_create"] = 0
    ab["forced_selection"] = True if forced else None
    c.update(sort_id=int(sid), facing="front", debuff=bool(debuff))
    if public_key(c) != tuple(k):
        raise RuntimeError(f"LHF: stand-in key {public_key(c)} != {k}")
    return c


# ------------------------------------------------------------------------------------------------ projection (3.2)
PLAYING = ("hand", "deck", "discard", "play")
# The round targets in `current_round` (engine round.rs:226-319 at 0.2.3+scoreapi.597d581): The Idol's, Mail-In Rebate's
# and Castle's are picked among the real playing cards in sort-id order, Ancient Joker's from the RNG. Each field ->
# (the joker whose tooltip shows it in vanilla, None when no play-scoring path reads it; the engine's run-start value).
# Vanilla card.lua:840 (The Idol's loc_vars show idol_card's rank and suit) and :891 (Ancient Joker's show ancient_card's
# suit): public while that joker is held, and only The Idol (joker/batch_c.rs:206-213) and Ancient Joker (:324-328)
# read them when a hand scores. Mail-In Rebate and Castle read theirs on a discard only (batch_d.rs:588-640), which no
# board scores. Every other case gets the constant, so no hidden pick reaches a board.
ROUND_TARGETS = {"idol_card": ("j_idol", {"suit": "Spades", "rank": "Ace", "id": 14}),
                 "ancient_card": ("j_ancient", {"suit": "Spades"}),
                 "mail_card": (None, {"rank": "Ace", "id": 14}),
                 "castle_card": (None, {"suit": "Spades"})}


def public_round(cr: dict[str, Any], jokers: set[str]) -> dict[str, Any]:
    """`current_round` with every round target a held joker does not show replaced by its constant (ROUND_TARGETS)."""
    out = copy.deepcopy(cr)
    for field, (joker, const) in ROUND_TARGETS.items():
        if joker is None or joker not in jokers:
            out[field] = copy.deepcopy(const)
    return out


def project(d: dict[str, Any], m_ids, guard_mark: bool, guard_order: bool, forced: int | None) -> dict[str, Any]:
    """The public inputs of one F decision from snapshot `d` and the opaque memory M (`m_ids`). The only function that
    reads the raw playing areas; its output holds no sort id, slot binding or pile order of a hidden card."""
    import rust_score as rs
    areas = d["areas"]
    blind = d.get("blind") or {}
    disabled = bool(blind.get("disabled"))
    m = set() if disabled else {int(x) for x in m_ids}
    hand = areas["hand"]
    disc = areas.get("discard") or []
    slots, down = [], []
    for c in hand:
        if c.get("facing") == "back":
            slots.append({"down": True, "forced": bool((c.get("ability") or {}).get("forced_selection"))})
            down.append(public_key(c))
        else:
            slots.append({"down": False, "card": lhr.scrub(c)})
    m_keys = [public_key(c) for c in disc if int(c["sort_id"]) in m]
    known = [public_key(c) for c in disc if int(c["sort_id"]) not in m]
    if len(m_keys) != len(m):
        raise AssertionError(f"LHF: {len(m)} M ids but {len(m_keys)} of them in the discard pile")
    pool = sorted([public_key(c) for c in areas["deck"]] + down + m_keys)
    base = {k: copy.deepcopy(v) for k, v in d.items() if k != "areas"}
    base["areas"] = {k: copy.deepcopy(v) for k, v in areas.items() if k not in PLAYING}
    base["rng"] = rs.fresh_rng("LHF29")                  # the live streams never leave the projection
    base["run"]["seed"] = "LHF29"
    base["current_round"] = public_round(d["current_round"], {str(j.get("center")) for j in areas.get("jokers") or []})
    if base["sim"].get("pending_deck_bottom"):
        raise AssertionError("LHF: cards pending for the deck bottom at an F decision")
    if base.get("pack") is not None:                     # its `dealt` holds hand sort ids; never set while a hand is played
        raise AssertionError("LHF: an open pack at an F decision")
    up = [s["card"] for s in slots if not s["down"]]
    keys_up = [rank_key(public_key(c)) for c in up]
    cr = d["current_round"]
    return {"base": base, "slots": slots, "play": [lhr.scrub(c) for c in areas.get("play") or []],
            "pool": pool, "known": sorted(known), "m_size": len(m_keys), "deck_size": len(areas["deck"]),
            "n_face_down": len(down), "next_sort_id": int(d["sim"]["next_sort_id"]), "disabled": disabled,
            "blind_key": str(blind.get("key", "")), "ante": int(d["round_resets"]["ante"]),
            "mark": bool(blind.get("key") == "bl_mark" and not disabled and guard_mark),
            "guard_mark": bool(guard_mark), "guard_order": bool(guard_order and all(
                keys_up[i] >= keys_up[i + 1] for i in range(len(keys_up) - 1))),
            "need": int(d["blind"]["chips"]) - int(d["game"].get("chips", 0)),
            "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0)),
            "forced": forced}


def public_json(pub: dict[str, Any]) -> str:
    """The public inputs as canonical JSON (H1 compares these bytes)."""
    return json.dumps(pub, sort_keys=True, default=list)


# ------------------------------------------------------------------------------------------------ the tracker (3.2-3.3)
class Tracker:
    """M and the public history guards of the current F blind (treatment only), driven by the play loop: `observe`
    on every step's state (before the action; the previous action's result), `before` with the action about to run.
    Scope: a Boss blind in GATED_BOSSES at ante 4-7 in `selecting_hand`; outside it the state is idle."""

    def __init__(self) -> None:
        self.token: tuple | None = None
        self.reset()

    def reset(self) -> None:
        self.m: list[int] = []
        self.pending: list[int] = []
        self.pareidolia = self.consumable = self.dna = self.unsorted = False
        self.usage0: float | None = None
        self.disabled = False

    @property
    def guard_mark(self) -> bool:
        return not (self.pareidolia or self.consumable)

    @property
    def guard_order(self) -> bool:
        return not (self.consumable or self.dna or self.unsorted)

    @staticmethod
    def in_scope(d: dict[str, Any]) -> bool:
        b = d.get("blind") or {}
        return d.get("phase") == lhr.PHASE and bool(b.get("boss")) and b.get("key") in pv.GATED_BOSSES and \
            int(d["round_resets"]["ante"]) in ANTES

    @staticmethod
    def blind_token(d: dict[str, Any]) -> tuple:
        return (int(d["round_resets"]["ante"]), int(d["game"].get("round", 0)), str((d.get("blind") or {}).get("key")))

    def observe(self, d: dict[str, Any]) -> None:
        if not self.in_scope(d):
            self.token = None
            self.reset()
            return
        tok = self.blind_token(d)
        if tok != self.token:
            self.token = tok
            self.reset()
        areas = d["areas"]
        disc = {int(c["sort_id"]) for c in areas.get("discard") or []}
        if self.pending:                               # the last Discard's face-down targets still in the pile
            self.m += [i for i in self.pending if i in disc and i not in self.m]
            self.pending = []
        self.m = [i for i in self.m if i in disc]
        if bool((d.get("blind") or {}).get("disabled")):
            self.disabled = True
            self.m = []
        jokers = {str(j.get("center")) for j in areas.get("jokers") or []}
        self.pareidolia |= PAREIDOLIA in jokers
        usage = float(sum((d.get("consumeable_usage") or {}).get("totals", {}).values() or [0]))
        if self.usage0 is None:
            self.usage0 = usage
        self.consumable |= usage != self.usage0
        if (d.get("game") or {}).get("hand_sort", "desc") != "desc":
            self.unsorted = True
        up = [rank_key(public_key(c)) for c in areas["hand"] if c.get("facing") != "back"]
        if any(up[i] < up[i + 1] for i in range(len(up) - 1)):
            self.unsorted = True

    def before(self, d: dict[str, Any], action_type: int, targets) -> None:
        """The action about to run in this state (already observed)."""
        if self.token is None:
            return
        areas = d["areas"]
        jokers = {str(j.get("center")) for j in areas.get("jokers") or []}
        self.pareidolia |= PAREIDOLIA in jokers
        if action_type == USE_CONSUMABLE:
            self.consumable = True
        if action_type == PLAY and DNA in jokers:
            self.dna = True
        if action_type == DISCARD and not self.disabled:
            hand = areas["hand"]
            self.pending = [int(hand[i]["sort_id"]) for i in (targets or ()) if i < len(hand)
                            and hand[i].get("facing") == "back"]

    def live_m(self) -> list[int]:
        return [] if self.disabled else list(self.m)

    @staticmethod
    def live_scope(rw, phase: str) -> bool:
        """The scope test on the live game (no snapshot read outside an F blind)."""
        g = rw.cache.game
        b = g.blind
        return phase == lhr.PHASE and b is not None and bool(b.boss) and str(b.key) in pv.GATED_BOSSES and \
            int(g.ante) in ANTES

    def observe_live(self, rw, phase: str) -> None:
        """The play loop's hook on every state (treatment only): reads the snapshot only inside an F blind."""
        if not self.live_scope(rw, phase):
            if self.token is not None or self.m or self.pending:
                self.token = None
                self.reset()
            return
        import rust_shop_state as rs3
        self.observe(rs3.snapshot_of(rw.cache).d)

    def before_live(self, rw, action_type: int, targets) -> None:
        """The play loop's hook with the executed action, just before the engine step (treatment only)."""
        if self.token is None:
            return
        import rust_shop_state as rs3
        self.before(rs3.snapshot_of(rw.cache).d, int(action_type), targets)


# ------------------------------------------------------------------------------------------------ boards (3.6)
class World:
    """One sample's complete card set with synthetic ids, and the board of any node built from it: the node's hand,
    the node's draw pool as the deck, and the out-of-draw cards (known, M places, then every simulated removal) as the
    discard pile. Ids are allocated from the live `sim.next_sort_id` in canonical reconstruction order (hidden hand
    slots top to bottom, the draw pool in key order, known out-of-draw in key order, M places); each board's own
    counter is set to the first id after that range; the live game is a clone source only."""

    def __init__(self, pub: dict[str, Any], hidden: dict[int, tuple], m_keys: list[tuple], deck_keys: list[tuple],
                 game: Any) -> None:
        from rust_shop_state import card
        self.pub, self.game = pub, game
        nid = pub["next_sort_id"]
        self.registry: dict[int, dict] = {}            # id -> the dict object a board copies (stand-in or face-up)

        def make(k: tuple, forced: bool = False) -> dict:
            nonlocal nid
            c = stand_in(k, nid, forced)
            self.registry[nid] = c
            nid += 1
            return c
        hand: list[dict] = []
        hidden_dicts = {s: make(hidden[s], pub["slots"][s]["forced"]) for s in sorted(hidden)}
        for s, slot in enumerate(pub["slots"]):
            if slot["down"]:
                hand.append(hidden_dicts[s])
            else:
                hand.append(slot["card"])
                self.registry[int(slot["card"]["sort_id"])] = slot["card"]
        deck = [make(k) for k in deck_keys]
        self.out = [make(as_key(k)) for k in pub["known"]] + [make(k) for k in m_keys]
        self.counter = nid
        self.hand0 = [card(c) for c in hand]
        self.deck0 = [card(c) for c in deck]
        self.capture: list | None = None               # H2 tests: (area, dict object) of every board built
        self.n_boards = 0

    def board(self, hand: list, deck: list) -> dict[str, Any]:
        ids = {int(c.sort_id) for c in hand} | {int(c.sort_id) for c in deck}
        removed = [c.source for c in self.hand0 + self.deck0 if int(c.sort_id) not in ids]
        pub = self.pub
        d = {k: copy.deepcopy(v) for k, v in pub["base"].items() if k != "areas"}
        areas = dict(pub["base"]["areas"])
        areas["hand"] = [copy.deepcopy(c.source) for c in hand]
        areas["deck"] = [c.source for c in deck]
        areas["discard"] = list(self.out) + removed
        areas["play"] = list(pub["play"])
        d["areas"] = areas
        d["sim"]["next_sort_id"] = self.counter
        every = [int(c["sort_id"]) for a in PLAYING for c in areas[a]]
        if len(every) != len(set(every)) or max(every, default=-1) >= self.counter:
            raise AssertionError(f"LHF: board card ids not unique or not below the preview counter {self.counter}")
        if _H2["forbidden"] is not None:
            h2_board_check([c.source for c in hand] + areas["deck"] + areas["discard"], self.registry, pub, d)
            want = h2_conserved({a: [int(c["sort_id"]) for c in areas[a]] for a in PLAYING},
                                set(self.registry) | {int(c["sort_id"]) for c in pub["play"]})
            _H2["active"] = (self.registry, self.counter, lambda node: want)   # the scorer imports exactly this board
        if self.capture is not None:
            self.capture.append({"hand": [c.source for c in hand], "deck": list(areas["deck"]),
                                 "discard": list(areas["discard"]), "play": list(areas["play"]), "board": d})
        self.n_boards += 1
        return d

    def holder(self, hand: list, deck: list):
        from rust_baselines import _NodeLive
        return _NodeLive(self.game, self.board(hand, deck), dict_only=True)

    def best(self, hand: list, deck: list, combos: list) -> tuple[tuple[int, ...], int]:
        return lhr.honest_best_play(self.holder(hand, deck), hand, combos)


# ------------------------------------------------------------------------------------------------ the search (3.4)
_LV2 = type(lhr.LookaheadV2(1, 1))


class LHFLook(_LV2):
    """LH v2's search (`value`, `options`, `greedy_playout`, `draw` unchanged in control flow) with the terminal rule
    (3.4 step 5: before scoring a node or a greedy iteration, 1 if need is met; with positive need, 0 when the hand is
    empty or no hands remain; no scorer seed for such a node). With `world`, every node's board is built from that
    sample's world, the node's hand and its draw pool (the hidden path); else LH v2's swap-model scorer (plain)."""

    def __init__(self, draws: int, depth: int, seed: int = 0, world: World | None = None) -> None:
        super().__init__(draws, depth, seed, scorer=lhr.honest_best_play)
        self.world = world

    def _best(self, live, hand, deck, combos):
        if self.world is not None:
            return self.world.best(hand, deck, combos)
        return self.scorer(live, hand, combos)

    def greedy_playout(self, live, hand, deck, hands_left, need):
        while True:
            if need <= 0:
                return 1.0
            if hands_left <= 0 or not hand:
                return 0.0
            c, s = self._best(live, hand, deck, pv.structural_combos_v2(hand))
            need -= s
            if need <= 0:
                return 1.0
            hands_left -= 1
            if hands_left == 0:
                return 0.0
            new, deck = self.draw(deck, len(c))
            hand = [h for i, h in enumerate(hand) if i not in c] + new

    def value(self, live, hand, deck, hands_left, discards_left, need, depth):
        if need <= 0:
            return 1.0
        if hands_left <= 0 or not hand:
            return 0.0
        best, s = self._best(live, hand, deck, pv.structural_combos_v2(hand))
        if s >= need:
            return 1.0
        if depth == 0:
            return self.greedy_playout(live, hand, deck, hands_left, need)
        return max(v for _, v in self.options(live, hand, deck, hands_left, discards_left, need, depth, best, s))


def streams(k: int, s: int) -> tuple:
    """The three generators of sample s at decision k (3.5): assignment, replacement permutation, continuation."""
    return tuple(np.random.default_rng([lhr.LH_SEED, int(k), STREAM, int(s), j]) for j in range(3))


def offered(table: list, mask, forced: int | None) -> tuple[dict, dict]:
    ok = lambda t: forced is None or forced in tuple(t.card_target)  # noqa: E731
    play = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == PLAY and mask[j] and ok(t)}
    disc = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == DISCARD and mask[j] and ok(t)}
    return play, disc


def worlds(pub: dict[str, Any], k: int, game: Any) -> list[tuple[World, Any, Any]]:
    """The S sample worlds of a hidden-path decision, each with its permutation of D_s and the sample index."""
    slots = [None if s["down"] else public_key(s["card"]) for s in pub["slots"]]
    places = build_places(slots, pub["m_size"], pub["guard_order"])
    pool = [as_key(x) for x in pub["pool"]]
    out = []
    for s in range(S):
        r_assign, r_perm, _ = streams(k, s)
        picks, rest = sample_assignment(pool, places, pub["mark"], r_assign)
        if len(rest) != pub["deck_size"]:
            raise AssertionError(f"LHF: |D_s| {len(rest)} != the public draw-pile size {pub['deck_size']}")
        hidden, m_keys = hand_and_m(slots, places, picks)
        w = World(pub, hidden, m_keys, rest, game)
        out.append((w, r_perm.permutation(len(rest)), s))
    return out


def decide_hidden(pub: dict[str, Any], k: int, game: Any, play: dict, disc: dict) -> tuple[int, dict]:
    """The hidden path (3.4): (the chosen table index, log fields). Roots in sample order, then continuations in
    action-table order then sample order, inside the caller's scorer context."""
    from rust_score import Scorer
    if not play:
        raise AssertionError("LHF: no legal PlayHand at an F decision")
    need, hl, dl = pub["need"], pub["hands_left"], pub["discards_left"]
    ws = worlds(pub, k, game)
    scores: list[dict[int, int]] = []
    cands: set[int] = set()
    for w, _, _ in ws:
        sc = Scorer(w.holder(w.hand0, w.deck0), w.hand0, view="honest")
        row = {j: int(sc.total(t)) for t, j in play.items()}
        scores.append(row)
        best_j = max(row, key=lambda j: (row[j], -j))
        best_t = next(t for t, j in play.items() if j == best_j)
        cands.add(best_j)
        for keep in pv.keep_sets_v2(w.hand0, best_t):
            t = tuple(i for i in range(len(w.hand0)) if i not in keep)
            if t in disc:
                cands.add(disc[t])
    cand = sorted(cands)
    info = {"n_cand": len(cand), "v_gap": -1.0, "best_value": -1.0, "shortcut": ""}
    mean = lambda j: sum(r[j] for r in scores) / S  # noqa: E731
    clear = [j for j in play.values() if all(r[j] >= need for r in scores)]
    if clear:
        info["shortcut"] = "clear"
        return max(clear, key=lambda j: (mean(j), -j)), info
    if not disc:
        info["shortcut"] = "no_discard"
        frac = lambda j: sum(r[j] >= need for r in scores) / S  # noqa: E731
        return max(play.values(), key=lambda j: (frac(j), mean(j), -j)), info
    targets = {**{j: t for t, j in play.items()}, **{j: t for t, j in disc.items()}}
    is_play = set(play.values())
    values: dict[int, float] = {}
    for j in cand:
        tot = 0.0
        for (w, perm, s), row in zip(ws, scores):
            tot += root_value(w, perm, k, s, j in is_play, targets[j], row[j] if j in is_play else 0, need, hl, dl)
        values[j] = tot / S
    order = sorted(cand, key=lambda j: (values[j], j in is_play, -j), reverse=True)
    out = order[0]
    info["best_value"] = round(values[out], 6)
    info["v_gap"] = round(values[out] - values[order[1]], 6) if len(order) > 1 else -1.0
    info["values"] = {str(j): round(values[j], 6) for j in cand}
    return out, info


def root_value(w: World, perm, k: int, s: int, is_play: bool, target: tuple, r: int, need: int, hl: int,
               dl: int) -> float:
    """One candidate's value on sample s (3.4 step 4)."""
    if is_play:
        if r >= need:
            return 1.0
        if hl - 1 <= 0:
            return 0.0
    gone = set(target)
    n = min(len(gone), len(w.deck0))
    take = [int(i) for i in perm[:n]]
    batch = [w.deck0[i] for i in take]
    taken = set(take)
    rest = [c for i, c in enumerate(w.deck0) if i not in taken]
    nh = [h for i, h in enumerate(w.hand0) if i not in gone] + batch
    cont = LHFLook(CONT_DRAWS, CONT_DEPTH, world=w)
    cont.rng = streams(k, s)[2]
    if is_play:
        return cont.value(None, nh, rest, hl - 1, dl, need - r, CONT_DEPTH)
    return cont.value(None, nh, rest, hl, dl - 1, need, CONT_DEPTH)


def canonical_snapshot(pub: dict[str, Any]) -> tuple[dict[str, Any], dict[int, dict]]:
    """The plain path's canonical public snapshot (3.1): visible hand slots and the revealed play area kept, the deck
    filled from Pi in public-key order, the known out-of-draw cards reconstructed in key order, synthetic ids from the
    live counter and the snapshot's own counter after them. Returns (snapshot, id -> dict registry)."""
    if any(s["down"] for s in pub["slots"]) or pub["m_size"]:
        raise AssertionError("LHF: the plain path with a hidden hand card or anonymous discards")
    nid = pub["next_sort_id"]
    reg: dict[int, dict] = {}
    deck, known = [], []
    for k in pub["pool"]:
        deck.append(stand_in(as_key(k), nid))
        nid += 1
    for k in pub["known"]:
        known.append(stand_in(as_key(k), nid))
        nid += 1
    hand = [s["card"] for s in pub["slots"]]
    v = {k: copy.deepcopy(x) for k, x in pub["base"].items() if k != "areas"}
    v["areas"] = {**copy.deepcopy(pub["base"]["areas"]), "hand": copy.deepcopy(hand), "deck": deck,
                  "discard": known, "play": copy.deepcopy(pub["play"])}
    v["sim"]["next_sort_id"] = nid
    for c in v["areas"]["hand"] + deck + known + v["areas"]["play"]:
        reg[int(c["sort_id"])] = c
    if len(reg) != len(v["areas"]["hand"]) + len(deck) + len(known) + len(v["areas"]["play"]) or max(reg) >= nid:
        raise AssertionError("LHF: canonical snapshot ids not unique or not below its counter")
    if _H2["forbidden"] is not None:
        h2_board_check(hand + deck + known, {**{int(c["sort_id"]): c for c in hand}, **{int(c["sort_id"]): c
                                                                                       for c in deck + known}}, pub, v)
        areas = {a: [int(c["sort_id"]) for c in v["areas"][a]] for a in PLAYING}
        _H2["active"] = (reg, nid, lambda node: plain_layout(areas, node, set(reg)))   # root and swap descendants
    return v, reg


def decide_plain(pub: dict[str, Any], k: int, game: Any, play: dict, disc: dict, draws: int, depth: int) -> tuple[int, dict]:
    """The plain path (3.1): LH v2's root, shortcut, options and pick_discard on the canonical snapshot, with LH v2's
    seeds and swap model and the terminal rule."""
    from rust_baselines import ScriptedPlayer
    from rust_shop_state import card
    if not play:
        raise AssertionError("LHF: no legal PlayHand at an F decision")
    v, _ = canonical_snapshot(pub)
    hand = [card(c) for c in v["areas"]["hand"]]
    deck = [card(c) for c in v["areas"]["deck"]]
    live = lhr.ViewLive(game, v)
    look = LHFLook(draws, depth)
    look.rng = np.random.default_rng([lhr.LH_SEED, k])
    need, hl, dl = pub["need"], pub["hands_left"], pub["discards_left"]
    info = {"n_cand": 0, "v_gap": -1.0, "best_value": -1.0, "shortcut": ""}
    best, s = lhr.honest_best_play(live, hand, list(play))
    info["best_score"] = float(s)
    if s >= need or dl == 0:
        info["shortcut"] = "clear" if s >= need else "no_discard"
        return play[best], info
    acts = look.options(live, hand, deck, hl, dl, need, look.depth, best, s)
    info["n_cand"] = len(acts)
    ranked = sorted(acts, key=lambda kv: (kv[1], kv[0][0] == "play"), reverse=True)
    info["best_value"] = round(float(ranked[0][1]), 6)
    info["v_gap"] = round(float(ranked[0][1] - ranked[1][1]), 6) if len(ranked) > 1 else -1.0
    (kind, target), _ = max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))
    out = play[best] if kind == "play" else ScriptedPlayer.pick_discard(disc, target, play, best)
    return out, info


# ------------------------------------------------------------------------------------------------ the player
class LHFHand(lhr.LookaheadHandV2Var):
    """LH v2 (`LookaheadHandV2Var(*lh_var)`) plus LHF at F decisions (module docstring)."""

    COUNTERS = ("decisions", "hidden", "plain", "asides", "live_checks")

    def __init__(self, *lh_var) -> None:
        super().__init__(*lh_var)
        self.tracker = Tracker()
        self.lhf_counts = dict.fromkeys(self.COUNTERS, 0)
        self.last_f: dict | None = None
        self.last_pub: dict | None = None
        self.exec_log: list[dict] = []

    def start(self, deal: int) -> None:
        super().start(deal)
        self.tracker = Tracker()
        self.lhf_counts = dict.fromkeys(self.COUNTERS, 0)
        self.last_f = self.last_pub = None
        self.exec_log = []

    def before_live(self, rw, seed: int, step: int, fa) -> None:
        """The play loop's hook with the executed action (the final table entry after every replacement), just before
        the engine step: inside an F blind an `lhf_exec` record of its public type and slot targets (the checker binds
        every F and aside row to it; review r2 B), then the tracker's own hook."""
        if self.tracker.token is not None:
            self.exec_log.append({"seed": int(seed), "step": int(step), "type": int(fa.action_type),
                                  "targets": " ".join(str(int(i)) for i in fa.card_target or ())})
        self.tracker.before_live(rw, int(fa.action_type), fa.card_target)

    @staticmethod
    def f_decision(d: dict[str, Any]) -> bool:
        b = d.get("blind") or {}
        return bool(b.get("boss")) and b.get("key") in pv.GATED_BOSSES and int(d["round_resets"]["ante"]) in ANTES

    def choose(self, rw, d: dict[str, Any], table: list, mask):
        if not self.f_decision(d):
            self.last_f = None
            return super().choose(rw, d, table, mask)
        return self.choose_f(rw, d, table, mask)

    def choose_f(self, rw, d: dict[str, Any], table: list, mask):
        from hand_features import any_phase_hand
        game = rw.cache.game
        j_on = pv.gate_j(game)
        reason = "gate_j" if j_on else "" if pv.scores_allowed(game, list(any_phase_hand(rw.cache)), True, j_on) \
            else "suppressed"
        k = self.k
        self.k += 1
        self.last_reason, self.last_options, self.last_best = reason, [], ((), -1)
        self.n_face_down = sum(c.get("facing") == "back" for c in d["areas"]["hand"])
        if reason:
            self.counts["stepped_aside"] += 1
            self.last_f = {"aside": reason, "k": k}
            return None
        forced = rw.forced_card_index()
        tr = self.tracker
        if tr.token != Tracker.blind_token(d):          # the hooks saw this blind (fail closed, never an empty M)
            raise AssertionError(f"LHF: the tracker did not observe this F blind ({tr.token} vs {Tracker.blind_token(d)})")
        pub = project(d, tr.live_m(), tr.guard_mark, tr.guard_order, forced)
        self.last_pub = pub
        play, disc = offered(table, mask, forced)
        hidden = pub["n_face_down"] > 0 or pub["m_size"] > 0
        h2 = h2_check_enabled()
        if h2:                                         # the debug check alone reads the live ids it must not meet
            a = d["areas"]
            _H2["forbidden"] = {int(c["sort_id"]) for c in a["deck"] + (a.get("discard") or [])} | \
                {int(c["sort_id"]) for c in a["hand"] if c.get("facing") == "back"}
        n0 = _H2["checked"]
        try:
            with h2_scorer_hook(h2):
                out, info, used = self._decide(pub, k, game, play, disc, hidden)
        finally:
            _H2["forbidden"] = _H2["active"] = None
        assert used["used"] < lhr.SEED_SPAN, f"LHF: {used['used']} preview seeds in one decision (span {lhr.SEED_SPAN})"
        info["h2_boards"] = _H2["checked"] - n0
        if h2 and info["h2_boards"] != used["used"]:  # every Scorer build (one board import each) was checked
            raise AssertionError(f"LHF live H2: {info['h2_boards']} boards checked, {used['used']} Scorer builds")
        self.seeds_used = used["used"]
        self.last_options = [(("f", ()), info["best_value"])] if info["best_value"] >= 0 else []
        self.last_best = ((), info.get("best_score", -1.0))
        self.last_f = {"aside": "", "k": k, "path": "hidden" if hidden else "plain", "pub": pub, **info}
        return out

    def _decide(self, pub, k, game, play, disc, hidden):
        import rust_score as rs
        if hidden:
            with rs.rng_context("independent", lhr.seed_base(lhr.LH_SEED + STREAM, k)) as used:
                out, info = decide_hidden(pub, k, game, play, disc)
        else:
            with rs.rng_context("independent", lhr.seed_base(lhr.LH_SEED, k)) as used:
                out, info = decide_plain(pub, k, game, play, disc, self.look.draws, self.look.depth)
        return out, info, used

    def note(self, seed: int, step: int, k: int, d: dict, table: list, a_net: int, a_lh: int, seconds: float) -> None:
        super().note(seed, step, k, d, table, a_net, a_lh, seconds)
        f = self.last_f
        if f is None:
            return
        pub = f["pub"]
        self.lhf_counts["decisions"] += 1
        self.lhf_counts[f["path"]] += 1
        self.log[-1].update(lhf=1, path=f["path"], pool_size=len(pub["pool"]), m_size=pub["m_size"],
                            n_cand=f["n_cand"], guard_mark=int(pub["guard_mark"]), guard_order=int(pub["guard_order"]),
                            mark=int(pub["mark"]), v_gap=f["v_gap"], shortcut=f["shortcut"], h2_boards=f["h2_boards"])

    def note_aside(self, seed: int, step: int, k: int, d: dict, net_type: int) -> None:
        """An `lhf_aside` row: a step-aside at an F decision (the network's choice stands; `net_type` its action type,
        which the checker binds to the executed action)."""
        self.lhf_counts["asides"] += 1
        self.log.append({"row": "lhf_aside", "seed": seed, "step": step, "k": k, "ante": int(d["round_resets"]["ante"]),
                         "blind_key": (d.get("blind") or {}).get("key", ""), "reason": self.last_f["aside"],
                         "n_face_down": self.n_face_down, "n_hand": len(d["areas"]["hand"]), "net_type": int(net_type)})

    def row_fields(self) -> dict[str, int]:
        return {**super().row_fields(), **{f"lhf_{k}": v for k, v in self.lhf_counts.items()}}


def h2_check_enabled() -> bool:
    return os.environ.get(H2_ENV) == "1"


_H2: dict[str, Any] = {"forbidden": None, "active": None, "checked": 0}


class h2_scorer_hook:
    """With the live H2 check on, every board `rust_score.Scorer` imports during this F decision (its `_edited_dict`
    result: the final areas after any swap) goes through `h2_scorer_check`; whatever method was there is restored."""

    def __init__(self, on: bool) -> None:
        self.on, self.orig = on, None

    def __enter__(self) -> None:
        if self.on:
            import rust_score as rs
            self.orig = orig = rs.Scorer._edited_dict

            def checked(scorer, g, hand):
                d = orig(scorer, g, hand)
                h2_scorer_check(d, hand)
                return d
            rs.Scorer._edited_dict = checked

    def __exit__(self, *exc) -> None:
        if self.on:
            import rust_score as rs
            rs.Scorer._edited_dict = self.orig


def h2_scorer_check(d: dict[str, Any], hand: list | None) -> None:
    """The live H2 check on a board the scorer imports for the node hand `hand`: each playing area holds exactly the
    card ids the active board model expects for that node, in order (every model card once: plan 3.6's areas and
    counts), each card by value the model's (a face-up card's own scrubbed dict or a stand-in), none a live hidden id,
    the board's counter the model's and above every id. Counts the boards checked."""
    from rust_score import _sid
    if _H2["active"] is None or hand is None:
        raise AssertionError("LHF live H2: the scorer imported a board no F board model prepared for a node hand")
    reg, counter, expect = _H2["active"]
    want = expect([_sid(c) for c in hand])
    got_areas = {a: [int(c["sort_id"]) for c in d["areas"].get(a) or []] for a in PLAYING}
    cards = [c for a in PLAYING for c in d["areas"].get(a) or []]
    got = [int(c["sort_id"]) for c in cards]
    bad = [c for c in cards if int(c["sort_id"]) not in reg or
           json.dumps(c, sort_keys=True) != json.dumps(reg[int(c["sort_id"])], sort_keys=True)]
    if got_areas != want:
        moved = {a: (len(want[a]), len(got_areas[a])) for a in PLAYING if want[a] != got_areas[a]}
        raise AssertionError(f"LHF live H2: the scorer's board areas are not the model's for this node (area: "
                             f"(expected, imported) counts {moved})")
    if bad or len(got) != len(set(got)) or set(got) & _H2["forbidden"] or d["sim"]["next_sort_id"] != counter or \
            counter <= max(got, default=-1):
        raise AssertionError(f"LHF live H2: the scorer's board fails provenance ({len(bad)} foreign cards, ids "
                             f"{sorted(set(got) & _H2['forbidden'])[:3]} live hidden)")
    _H2["checked"] += 1


def h2_conserved(layout: dict[str, list[int]], model: set[int]) -> dict[str, list[int]]:
    """A board layout (area -> ordered ids) that keeps every model card exactly once (plan 3.6); else AssertionError."""
    ids = [i for a in PLAYING for i in layout[a]]
    if len(ids) != len(set(ids)) or set(ids) != model:
        raise AssertionError(f"LHF live H2: a board model does not keep each of its {len(model)} cards exactly once "
                             f"({len(ids)} placed, {len(set(ids) ^ model)} missing or extra)")
    return layout


def plain_layout(areas: dict[str, list[int]], node: list[int], model: set[int]) -> dict[str, list[int]]:
    """The plain path's expected board for node hand `node` from the canonical snapshot's areas (ordered ids), by the
    frozen swap convention: `rust_baselines.DecisionLive.node` (a node k cards short of the canonical hand moves the
    first k cards of deck + hand outside the node to the discard pile) then `rust_score.Scorer`'s swap (the node's cards
    in order as the hand; the deck, then the remaining face-up hand, less the node, as the deck)."""
    import rust_baselines as rb
    hand, deck, discard = list(areas["hand"]), list(areas["deck"]), list(areas["discard"])
    ns = set(node)
    if len(ns) != len(node) or not ns <= set(hand) | set(deck):
        raise AssertionError("LHF live H2: a plain node hand is not distinct cards of the canonical hand and deck")
    short = len(hand) - len(node)
    if rb.SHORT_NODE_FIX and short > 0:
        out = [i for i in deck + hand if i not in ns][:short]
        deck, hand, discard = [i for i in deck if i not in out], [i for i in hand if i not in out], discard + out
    return h2_conserved({"hand": list(node), "deck": [i for i in deck + hand if i not in ns], "discard": discard,
                         "play": list(areas["play"])}, model)


def h2_board_check(cards: list[dict], registry: dict[int, dict], pub: dict[str, Any], board: dict[str, Any]) -> None:
    """The live H2 provenance check (smoke only, `LHF_H2_CHECK=1`): every playing card on a board is a registry object
    (a face-up card's own scrubbed dict or a factory stand-in), a reconstructed card has a synthetic id at or above
    the live counter, no live hidden id (draw pile, face-down hand, discard pile) appears, ids are unique and the
    board's own counter is above them."""
    up = {id(s["card"]) for s in pub["slots"] if not s["down"]}
    reg = {id(c) for c in registry.values()}
    got = [int(c["sort_id"]) for c in cards]
    bad = [c for c in cards if id(c) not in reg or (id(c) not in up and (int(c["sort_id"]) < pub["next_sort_id"]
                                                                      or c.get("facing") != "front"))]
    if bad or len(got) != len(set(got)) or set(got) & _H2["forbidden"] or \
            board["sim"]["next_sort_id"] <= max(got, default=-1):
        raise AssertionError(f"LHF live H2: provenance failure on a board ({len(bad)} foreign cards)")
