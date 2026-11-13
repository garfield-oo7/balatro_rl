"""shop07 arm AO: the test-time joker-order rule at shop exit (notes/decisions/shop07_plan.md section 3, owner-approved
at 40ffae1; owner follow-ups at the recommendations: Q1 both readings, Q2 B, Q3 score first).

**When.** In a `shop` phase of Antes 3-8 (ante read as `round_resets.ante`, as `fading_ban_rule.in_scope` reads it:
the shop after the Ante 2 Boss is Ante 3), when the agent's greedy choice is NextRound, the rule moves the jokers into
the target order, then the driver executes NextRound (re-resolved from the final table, no new policy call). One
firing per shop exit. Pack openings, blinds and Antes 1-2 are untouched.

**No-op scope** (a firing with no swaps, its reason counted; reasons checked in this order): fewer than 2 jokers
(`lt2`), more than 6 (`gt6`), any pinned joker (`pinned`), a Ceremonial Dagger (`dagger`), a Baseball Card
(`baseball`; a copy can only reach a held joker, so "held or reachable by a copy" is "held").

**Target order.** One total choice among all n! orderings (n <= 6), enumerated in lexicographic order of current
indices (`itertools.permutations(range(n))`), by the keys
1. S, the score surrogate (exact `Fraction`), maximal: only orderings whose S equals the global maximum go on;
2. P, the sum of the positions (0 = leftmost) of the Polychrome jokers that are not copy jokers, smallest;
3. M, the Kendall distance (inversions = adjacent swaps) from the current order, smallest;
4. R, the tuple of current indices read in the new order, lexicographically smallest.
The current order is a candidate, so a board already best by keys 1-4 gets no swaps.

**S** (main scoring stage only; `scoring.rs` main loop: per joker, edition +Mult (Holographic +10) first, then the main
effect (+Mult adds, xMult multiplies; a joker with both adds then multiplies, the engine's mult_mod -> xmult_mod
order), then the Polychrome x1.5). Start at mult 4. Blueprint applies the main effect of the joker to its right,
Brainstorm that of the leftmost, each at its own position, resolving chains as the engine does (`joker/mod.rs`
calculate_joker_card: a copier never copies itself; a chain that loops copies nothing; a chain ending on a joker
with no main effect copies nothing). The engine copies whatever the target's main step returns; it never reads
`blueprint_compat` (shop07 build note: the surrogate follows the engine; the tests check that every +Mult / xMult
key in the table is `blueprint_compat` true in the engine data, so the plan's flag wording and the engine agree on
every board S scores). Values come from `VALUES` (per key, read from the joker's `ability` and the board); a key
whose reader fails uses the class default (+Mult 4, xMult 3/2), counted (`unreadable`). Conditional jokers are
valued as if they trigger. Out of scope: per-card and held-in-hand stages, chips, money, debuffs.

**Executor** (`fire`). Moves jokers with ordinary engine swap actions (SwapJokersLeft, type 15): for each target
position p from the left, the joker that belongs there is moved left one step at a time, so the swap count equals the
Kendall distance M (at most n(n-1)/2). Before every swap: the action table is re-read, the entry is chosen by the
moving joker's instance id (`sort_id`), it must be in the base env's mask (the wrapper's idle masking hides it from
the agent only), and the inner env's step cap (`BalatroEnvironment._max_steps`) is raised by one, so rule swaps never
consume the 600-step cap (the driver restores the cap at the end of every game). `RunWrapper.scripted` is set around
the swaps (restored in `finally`), so they are not agent steps and carry no step cost. A refused swap raises
(`on_refusal="raise"`): the run stops. After the swaps the board order is asserted equal to the target by sort_id;
no swap may end the episode.
"""
from __future__ import annotations

import hashlib
import itertools
import json
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable

VERSION = 1
ANTES = (3, 4, 5, 6, 7, 8)
PHASE = "shop"
MAX_JOKERS = 6
NEXT_ROUND, SWAP_LEFT, SWAP_RIGHT = 6, 15, 16
BLUEPRINT, BRAINSTORM, DAGGER, BASEBALL = "j_blueprint", "j_brainstorm", "j_ceremonial", "j_baseball"
COPIERS = (BLUEPRINT, BRAINSTORM)
BASE_MULT = Fraction(4)
HOLO_MULT = Fraction(10)
POLY_X = Fraction(3, 2)
DEFAULT = {"plus": Fraction(4), "x": Fraction(3, 2)}
NOOP_REASONS = ("lt2", "gt6", "pinned", "dagger", "baseball")


def num(x: Any) -> Fraction:
    """A snapshot number as an exact Fraction of its decimal text (1.5 -> 3/2, 1.1 -> 11/10); raises on non-numbers."""
    if isinstance(x, bool) or x is None:
        raise ValueError(f"not a number: {x!r}")
    if isinstance(x, int):
        return Fraction(x)
    if isinstance(x, float):
        return Fraction(repr(x))
    if isinstance(x, dict) and "$f" in x:          # jackdaw's non-finite float marker
        raise ValueError(f"non-finite: {x!r}")
    return Fraction(str(x))


# ----------------------------------------------------------------------------------------------- the value table
# key -> (class, reader). class: "plus" (+Mult), "x" (xMult), "both" ((+Mult, xMult)), "copy". Every key not here has
# no main-stage Mult effect in the engine (chips, money, per-card / held stages, passives): it is neutral in S.
# A reader takes (ability, ctx) and returns a number (or a (plus, x) pair for "both"); ctx = board facts (`Ctx`).
@dataclass(frozen=True)
class Ctx:
    """Board facts at the firing (shop exit) a reader may use."""
    n_jokers: int
    dollars: int = 0
    n_playing: int = 0                 # playing cards: deck + hand + discard + play
    starting_deck_size: int = 52
    tarots: int = 0                    # Tarot cards used this run (consumeable_usage.totals.tarot)
    max_played: int = 0                # the most-played hand type's `played` count
    n_steel: int = 0                   # Steel cards among the playing cards
    n_enhanced: int = 0                # playing cards with any enhancement (center != c_base)


def f(path: str) -> Callable[[dict, Ctx], Any]:
    """Reader of one ability field; "extra.mult" reads ability["extra"]["mult"]."""
    parts = path.split(".")

    def read(ab: dict, ctx: Ctx) -> Any:
        v: Any = ab
        for p in parts:
            v = v[p]
        return v
    read.__name__ = f"f({path})"
    return read


def named(name: str, fn: Callable[[dict, Ctx], Any]) -> Callable[[dict, Ctx], Any]:
    fn.__name__ = name
    return fn


# The frozen table (shop07 build; engine semantics from notes/decisions/rust_port/shop07/build/joker_main_table.md,
# file:line per key there). Values are the ones stored at shop exit, except three jokers whose Before stage grows them
# in the scored hand itself, before their main effect: Green Joker (+hand_add), Ride the Bus (+extra), Spare Trousers
# (+extra), each as if the growth triggers. Obelisk, Vampire and Lucky Cat keep their stored value. Conditional jokers
# (hand type, last hand, every 6th hand, suits held, ...) are valued as if they trigger (plan section 3). Other choices:
# Misprint = the mean of its uniform roll, (min + max) / 2; Abstract = extra x jokers on the board; Supernova = the most
# played hand type's `played` + 1 (the current play counts); Fortune Teller = Tarots used; Erosion = extra x (starting
# deck size - playing cards), not below 0; Bootstraps = extra.mult x floor(dollars / extra.dollars) at shop exit;
# Steel Joker = 1 + extra x Steel cards; Driver's License = extra (as if 16 enhanced cards).
VALUES: dict[str, tuple[str, Callable[[dict, Ctx], Any] | None]] = {
    # +Mult (23)
    "j_joker": ("plus", f("mult")),
    "j_jolly": ("plus", f("t_mult")), "j_zany": ("plus", f("t_mult")), "j_mad": ("plus", f("t_mult")),
    "j_crazy": ("plus", f("t_mult")), "j_droll": ("plus", f("t_mult")),
    "j_half": ("plus", f("extra.mult")),
    "j_ceremonial": ("plus", f("mult")),                       # a no-op board anyway (Dagger)
    "j_mystic_summit": ("plus", f("extra.mult")),
    "j_misprint": ("plus", named("misprint_mean", lambda ab, c: (num(ab["extra"]["min"]) + num(ab["extra"]["max"])) / 2)),
    "j_abstract": ("plus", named("abstract", lambda ab, c: num(ab["extra"]) * c.n_jokers)),
    "j_gros_michel": ("plus", f("extra.mult")),
    "j_supernova": ("plus", named("supernova", lambda ab, c: c.max_played + 1)),
    "j_ride_the_bus": ("plus", named("ride_the_bus", lambda ab, c: num(ab["mult"]) + num(ab["extra"]))),
    "j_green_joker": ("plus", named("green_joker", lambda ab, c: num(ab["mult"]) + num(ab["extra"]["hand_add"]))),
    "j_trousers": ("plus", named("trousers", lambda ab, c: num(ab["mult"]) + num(ab["extra"]))),
    "j_red_card": ("plus", f("mult")), "j_flash": ("plus", f("mult")), "j_popcorn": ("plus", f("mult")),
    "j_swashbuckler": ("plus", f("mult")),
    "j_erosion": ("plus", named("erosion", lambda ab, c: num(ab["extra"]) * max(0, c.starting_deck_size - c.n_playing))),
    "j_fortune_teller": ("plus", named("fortune_teller", lambda ab, c: c.tarots)),
    "j_bootstraps": ("plus", named("bootstraps", lambda ab, c: num(ab["extra"]["mult"]) * (c.dollars // int(ab["extra"]["dollars"])))),
    # xMult (28): the shared rule's x_mult jokers
    **{k: ("x", f("x_mult")) for k in ("j_stencil", "j_constellation", "j_madness", "j_vampire", "j_hologram", "j_obelisk",
                                       "j_lucky_cat", "j_ramen", "j_campfire", "j_throwback", "j_glass", "j_hit_the_road",
                                       "j_duo", "j_trio", "j_family", "j_order", "j_tribe", "j_yorick")},
    "j_loyalty_card": ("x", f("extra.Xmult")), "j_cavendish": ("x", f("extra.Xmult")), "j_card_sharp": ("x", f("extra.Xmult")),
    "j_blackboard": ("x", f("extra")), "j_acrobat": ("x", f("extra")), "j_flower_pot": ("x", f("extra")),
    "j_seeing_double": ("x", f("extra")), "j_drivers_license": ("x", f("extra")),
    "j_steel_joker": ("x", named("steel", lambda ab, c: 1 + num(ab["extra"]) * c.n_steel)),
    "j_caino": ("x", f("caino_xmult")),
}


@dataclass(frozen=True)
class Joker:
    """One board joker as the rule sees it."""
    sid: int
    key: str
    edition: str = ""
    pinned: bool = False
    kind: str = ""                     # "plus", "x", "both", "copy" or "" (neutral)
    plus: Fraction = Fraction(0)
    x: Fraction = Fraction(1)
    unreadable: bool = False

    @property
    def effect(self) -> bool:
        return self.kind in ("plus", "x", "both")


def _edition(e: Any) -> str:
    if not e:
        return ""
    return str(e.get("type", "")) if isinstance(e, dict) else str(e)


def board_ctx(d: dict[str, Any]) -> Ctx:
    """Board facts a reader may use, from a `Game.to_dict()` snapshot."""
    areas = d.get("areas") or {}
    g = d.get("game") or {}
    playing = [c for a in ("deck", "hand", "discard", "play") for c in areas.get(a) or []]
    hands = d.get("hands") or {}
    return Ctx(n_jokers=len(areas.get("jokers") or []), dollars=int(g.get("dollars", 0) or 0), n_playing=len(playing),
               starting_deck_size=int(g.get("starting_deck_size", 52) or 52),
               tarots=int((((d.get("consumeable_usage") or {}).get("totals") or {}).get("tarot", 0)) or 0),
               max_played=max([int((h or {}).get("played", 0) or 0) for h in hands.values()] or [0]),
               n_steel=sum(1 for c in playing if c.get("center") == "m_steel"),
               n_enhanced=sum(1 for c in playing if c.get("center") not in (None, "c_base")))


def classify(card: dict[str, Any], ctx: Ctx) -> Joker:
    """One snapshot joker dict (`areas.jokers[i]`) -> Joker, its value read by `VALUES`."""
    key = str(card.get("center") or "")
    ed = _edition(card.get("edition"))
    pinned = bool((card.get("stickers") or {}).get("pinned", False))
    base = dict(sid=int(card["sort_id"]), key=key, edition=ed, pinned=pinned)
    if key in COPIERS:
        return Joker(**base, kind="copy")
    spec = VALUES.get(key)
    if spec is None:
        return Joker(**base)
    kind, reader = spec
    ab = card.get("ability") or {}
    try:
        v = reader(ab, ctx)
        if kind == "both":
            p, x = v
            return Joker(**base, kind=kind, plus=num(p), x=num(x))
        return Joker(**base, kind=kind, plus=num(v)) if kind == "plus" else Joker(**base, kind=kind, x=num(v))
    except (KeyError, TypeError, ValueError, IndexError, ZeroDivisionError):
        if kind == "both":
            return Joker(**base, kind=kind, plus=DEFAULT["plus"], x=DEFAULT["x"], unreadable=True)
        return Joker(**base, kind=kind, unreadable=True,
                     **({"plus": DEFAULT["plus"]} if kind == "plus" else {"x": DEFAULT["x"]}))


def noop_reason(board: list[Joker]) -> str:
    """The first no-op reason that applies (NOOP_REASONS order), "" when the rule may reorder."""
    if len(board) < 2:
        return "lt2"
    if len(board) > MAX_JOKERS:
        return "gt6"
    if any(j.pinned for j in board):
        return "pinned"
    if any(j.key == DAGGER for j in board):
        return "dagger"
    if any(j.key == BASEBALL for j in board):
        return "baseball"
    return ""


# ----------------------------------------------------------------------------------------------- S and the search
def copy_target(order: list[Joker], pos: int) -> int | None:
    """The position whose main effect the copier at `pos` applies, resolving chains as the engine does; None when it
    copies nothing (no target, itself, a loop, or a chain ending on a joker with no main effect)."""
    n = len(order)
    cur, seen = pos, {pos}
    while True:
        j = order[cur]
        nxt = cur + 1 if j.key == BLUEPRINT else 0          # Brainstorm: the leftmost
        if nxt >= n or nxt == cur:                          # no right neighbour / Brainstorm leftmost copies itself
            return None
        if order[nxt].kind != "copy":
            return nxt if order[nxt].effect else None
        if nxt in seen:                                     # a loop: the engine's depth guard returns nothing
            return None
        seen.add(nxt)
        cur = nxt


def surrogate(order: list[Joker], base: Fraction = BASE_MULT) -> Fraction:
    """S of one ordering (module docstring), exact. `base` (tests only): the starting mult, so S can be compared with
    the engine's final mult of a hand whose cards add no Mult."""
    mult = base
    for pos, j in enumerate(order):
        if j.edition == "holo":
            mult += HOLO_MULT
        src = j
        if j.kind == "copy":
            t = copy_target(order, pos)
            src = order[t] if t is not None else None
        if src is not None and src.effect:
            if src.kind in ("plus", "both"):
                mult += src.plus
            if src.kind in ("x", "both"):
                mult *= src.x
        if j.edition == "polychrome":
            mult *= POLY_X
    return mult


def kendall(perm: tuple[int, ...]) -> int:
    return sum(1 for a in range(len(perm)) for b in range(a + 1, len(perm)) if perm[a] > perm[b])


def poly_positions(order: list[Joker]) -> int:
    return sum(i for i, j in enumerate(order) if j.edition == "polychrome" and j.kind != "copy")


@dataclass
class Choice:
    perm: tuple[int, ...]              # current indices read in the target order
    s_before: Fraction
    s_after: Fraction
    moves: int
    n_max: int                         # orderings with the maximal S


def target(board: list[Joker]) -> Choice:
    """The target order of a board in scope (keys S, P, M, R; module docstring)."""
    n = len(board)
    scored = [(perm, surrogate([board[i] for i in perm])) for perm in itertools.permutations(range(n))]
    best = max(s for _, s in scored)
    cands = [perm for perm, s in scored if s == best]
    perm = min(cands, key=lambda p: (poly_positions([board[i] for i in p]), kendall(p), p))
    return Choice(perm=perm, s_before=surrogate(board), s_after=best, moves=kendall(perm), n_max=len(cands))


def swap_plan(perm: tuple[int, ...]) -> list[int]:
    """The SwapJokersLeft entity indices that turn the current order into `perm` (module docstring); len = Kendall."""
    cur = list(range(len(perm)))
    out = []
    for p, want in enumerate(perm):
        i = cur.index(want)
        while i > p:
            out.append(i)
            cur[i - 1], cur[i] = cur[i], cur[i - 1]
            i -= 1
    assert tuple(cur) == tuple(perm)
    return out


# ----------------------------------------------------------------------------------------------- config / identity
def table_digest() -> str:
    """sha256 of the value table (key, class, reader name), part of the cache identity."""
    rows = sorted((k, c, getattr(r, "__name__", "")) for k, (c, r) in VALUES.items())
    return hashlib.sha256(json.dumps(rows).encode()).hexdigest()


def config() -> dict[str, Any]:
    return {"version": VERSION, "antes": list(ANTES), "phase": PHASE, "max_jokers": MAX_JOKERS,
            "noop": list(NOOP_REASONS), "keys": ["S max (exact)", "P poly positions min", "M kendall min", "R perm min"],
            "base_mult": "4", "holo": "10", "poly": "3/2", "default": {k: str(v) for k, v in DEFAULT.items()},
            "values_sha256": table_digest(), "owner": {"Q1": "both", "Q2": "B", "Q3": "score first"},
            "cap": "inner _max_steps + 1 per rule swap", "move": "SwapJokersLeft by sort_id"}


# ----------------------------------------------------------------------------------------------- the executor
def in_scope(phase: str, d: dict[str, Any]) -> bool:
    return phase == PHASE and int((d.get("round_resets") or {}).get("ante", 0) or 0) in ANTES


@dataclass
class Firing:
    reason: str = ""                   # no-op reason, "" when the rule ran
    swaps: int = 0
    changed: bool = False              # the relative order of the board changed (by sort_id)
    row: dict[str, Any] = field(default_factory=dict)
    trace: list = field(default_factory=list)   # (action index, state hash after) per swap


def describe(board: list[Joker]) -> str:
    return " ".join(f"{j.key}{'/' + j.edition if j.edition else ''}" for j in board)


def copy_targets(order: list[Joker]) -> str:
    out = []
    for pos, j in enumerate(order):
        if j.kind == "copy":
            t = copy_target(order, pos)
            out.append(f"{j.key}@{pos}->{order[t].key if t is not None else '-'}")
    return " ".join(out)


def fire(env, rw, seed: int, step: int, visit: int, null: bool = False) -> Firing:
    """One firing at a shop exit in scope (the caller checks `in_scope` and that the greedy choice is NextRound).
    Plays the swaps through `env` (the full wrapper stack) and returns the record. `null` (tests only): instead of
    the target, swap joker 0 right then back left when n >= 2 (the blast-radius identity check)."""
    import numpy as np

    import rust_shop_state as rs3
    d = rs3.snapshot_of(rw.cache).d
    if any(c.get("facing") == "back" for c in (d.get("areas") or {}).get("jokers") or []):   # shop09 blast decision 6
        raise AssertionError(f"AO fire at seed {seed} step {step}: a joker is face down; the rule reads only public order")
    ctx = board_ctx(d)
    board = [classify(c, ctx) for c in (d.get("areas") or {}).get("jokers") or []]
    ante = int(d["round_resets"]["ante"])
    rec = Firing()
    rec.row = {"seed": seed, "step": step, "visit": visit, "ante": ante, "n_jokers": len(board),
               "board_before": describe(board), "sids_before": " ".join(str(j.sid) for j in board),
               "unreadable": sum(j.unreadable for j in board)}
    if null:
        plan = [] if len(board) < 2 else [("R", 0), ("L", 1)]
        reason, choice = ("lt2" if len(board) < 2 else ""), None
    else:
        reason = noop_reason(board)
        choice = None if reason else target(board)
        plan = [] if choice is None else [("L", i) for i in swap_plan(choice.perm)]
    rec.reason = reason
    moves, cur = [], [j.sid for j in board]                          # (direction, sort_id of the joker that moves)
    for direction, i in plan:
        moves.append((direction, cur[i]))
        j = i - 1 if direction == "L" else i + 1
        cur[i], cur[j] = cur[j], cur[i]
    inner = rw.env._inner                                            # noqa: SLF001
    prev = rw.scripted
    rw.scripted = True
    try:
        for direction, moving in moves:
            table = rw.action_table
            g = [int(c["sort_id"]) for c in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]]
            assert g.count(moving) == 1, f"AO: joker {moving} not on the board (seed {seed}, step {step})"
            i = g.index(moving)                                      # the swap is chosen by the moving joker's id
            t = SWAP_LEFT if direction == "L" else SWAP_RIGHT
            idx = [k for k, fa in enumerate(table) if int(fa.action_type) == t and fa.entity_target == i]
            assert len(idx) == 1, f"AO: swap entry {t}:{i} not in the table (seed {seed}, step {step})"
            a = idx[0]
            base = np.asarray(rw.env.action_masks(), dtype=bool)
            assert base[a], f"AO: swap {t}:{i} not in the base mask (seed {seed}, step {step})"
            inner._max_steps += 1                                    # noqa: SLF001
            _, _, term, trunc, info = env.step(a)
            assert not (term or trunc), f"AO: a rule swap ended the episode (seed {seed}, step {step}, {info})"
            after = [int(c["sort_id"]) for c in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]]
            j = i - 1 if t == SWAP_LEFT else i + 1
            assert after[j] == moving, f"AO: the swap moved the wrong joker (seed {seed}, step {step})"
            rec.swaps += 1
            rec.trace.append((a, rw.cache.game.state_hash()))
    finally:
        rw.scripted = prev
    final = [int(c["sort_id"]) for c in rs3.snapshot_of(rw.cache).d["areas"]["jokers"]]
    before = [j.sid for j in board]
    if choice is not None:
        want = [board[i].sid for i in choice.perm]
        assert final == want, f"AO: board not in the target order after the swaps (seed {seed}, step {step})"
    elif not null:
        assert final == before, f"AO: a no-op firing changed the board (seed {seed}, step {step})"
    rec.changed = final != before
    after_board = [next(j for j in board if j.sid == s) for s in final]
    rec.row.update({"reason": reason, "swaps": rec.swaps, "changed": int(rec.changed),
                    "board_after": describe(after_board), "sids_after": " ".join(map(str, final)),
                    "s_before": str(surrogate(board)) if board else "", "s_after": str(surrogate(after_board)) if board else "",
                    "n_max": choice.n_max if choice is not None else "",
                    "copies_before": copy_targets(board), "copies_after": copy_targets(after_board)})
    return rec


def next_round_index(table, mask) -> int:
    """NextRound re-resolved from the final table; it must be legal under the agent's mask."""
    idx = [k for k, fa in enumerate(table) if int(fa.action_type) == NEXT_ROUND]
    assert len(idx) == 1 and mask[idx[0]], "AO: NextRound missing or masked after the swaps"
    return idx[0]


FIRING_COLUMNS = ("seed", "step", "visit", "ante", "n_jokers", "reason", "swaps", "changed", "unreadable", "s_before",
                  "s_after", "n_max", "board_before", "board_after", "sids_before", "sids_after", "copies_before",
                  "copies_after")


class Tracker:
    """Per-game AO counters and the firing log (`firings`); `reset()` at every game."""

    COLUMNS = ("firings", "changing_firings", "swaps", "unreadable", *(f"noop_{r}" for r in NOOP_REASONS))

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.counts = {k: 0 for k in self.COLUMNS}
        self.firings: list[dict] = []

    def add(self, rec: Firing) -> None:
        self.counts["firings"] += 1
        self.counts["swaps"] += rec.swaps
        self.counts["changing_firings"] += int(rec.changed)
        self.counts["unreadable"] += int(rec.row.get("unreadable", 0))
        if rec.reason:
            self.counts[f"noop_{rec.reason}"] += 1
        self.firings.append({k: rec.row.get(k, "") for k in FIRING_COLUMNS})

    def row_fields(self) -> dict[str, int]:
        return {f"ao_{k}": v for k, v in self.counts.items()}
