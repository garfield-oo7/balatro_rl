"""Hypothetical states on jackdaw 0.2.3 (Rust) that leave the live game alone: `Board`, the RNG modes, the guard.

The Rust port of `pure_score`'s state handling (Stage 2 step 3; plan section 3,
`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:170-206`). `pure_score` stays the 42404f6 record in the frozen
checkout; this module keeps its public names (`set_rng_mode`, `rng_mode`, `RNG_MODES`, `set_guard`, `guard_enabled`,
`score_guard`, `ScoreGuardError`, `_nullcontext`, `SCORE_ROLL_KEYS`, `RANDOM_JOKERS`, `HANDS_LEFT_JOKERS`) so Stage 3
changes imports, not call sites. Step 4 adds `Scorer` (score, total, bounds), `pure_score`, `score_total`,
`mismatch_reasons` and the compatibility layer (below the step 3 part); `BoardSequence` is Stage 3.

Scorer (step 4). `Scorer(live, hand=None, view="legacy" | "honest" | "discard")` builds one board snapshot per decision
with the caller's frozen context (VIEWS): legacy hands_left + 1 and The Tooth's charge cancelled by money + len(combo)
before each preview (`debug_set` on the trial clone, proven equal to a per-combo snapshot); honest no counter edit (the
engine's own decrement and Tooth charge are the view's), face-down hand cards removed from the board; The Hook
disabled and Cerulean Bell's forced flag cleared in every view; Psychic, Eye and Mouth untouched. `bounds(combo)` scores
two more boards: high (probabilities_normal 1e9, Misprint min = max) and, per combo, low (the largest code-constant
odds the played cards reach that the live odds make certain, else 1e-300; per-joker odds N or 1e308; Misprint max =
min; Glass / Lucky streams set to states whose next n rolls all miss, n the worst-case roll count). After each low
preview the stepped clone's streams are checked (advances <= n, no roll exactly 0.0, edited rolls above threshold);
any failure raises BoundsRouteError (fail closed, never approximated). Boards the key audit classes deterministic
use high = low = the plain preview (Q6 tested against 42404f6's dynamic class). `full=True` adds the fields read off a
stepped clone (scoring_cards, jokers_removed, cards_destroyed, joker_creates); the clone is kept inside the round when
the play would clear the blind (42404f6's score_hand ran no round end). `saved` (Mr. Bones) is read off the same
stepped clone: Mr. Bones gone and the run not over. COMPARED_FIELDS is the gate's field list (Q1, owner: compare
`saved` too, stage2.md decision 1); only `breakdown` is NOT_PRODUCED and raises. `switched_off` is the dollar_buffer gate's
board (a total-only switched-effect control). `low(combo)` is the lower bound alone (step 8: discard_menu.best_low).

Routes (score_api/plan.md, Stage 2b). BALATRO_SCORE_ROUTE or `set_route`: "auto" (default) uses the score API when
the jackdaw wheel has it (`api_available()`: Game.roll_bound and the analysis setters, a `0.2.3+scoreapi.<commit>`
build), else the dict route. The API route builds the base board as `live.clone()` and edits it in the dict route's
order: `debug_set_hand` (the swap), `debug_set(hands=...)`, `debug_set_blind_disabled` (The Hook),
`debug_clear_forced_selection` (Cerulean Bell, on the resulting hand); the high and low boards are clones of it with
`roll_bound = "high"` / `"low"` (every chance roll at its extreme, no stream drawn), so no luck edit, stream search or
roll check runs. The dict route (Stage 2: `to_dict`, the edits on the dict, `replace_state`) stays for the independent
RNG, a phase other than selecting_hand, a face-down hand card the view drops, a swap the setter refuses, and a caller
that assigns `_d`. `Scorer.route` says which one a Scorer took; `_d` is built on first use on the API route. The two
routes give equal results (score_api/build.md: the oracle recording of Stage 2's outputs, tests/test_rs_score_api.py).

Board. A hypothetical state is a Rust `Game` built from the live one:
- no edit, copy mode: `live.clone()` (route "clone");
- otherwise: `live.to_dict()`, the caller's edit on the snapshot dict, the RNG section per the mode, then
  `clone().replace_state(d)` when the phase is unchanged (route "replace_state"), else `Game.from_dict(d)` (route
  "from_dict"). Both routes give the same previews on the same snapshot (tests/test_rs_score_board.py).
A board's play is scored by `Game.preview_play(combo)`: the real `PlayHand` step on a clone of the board, so the board
itself never advances and every combo is scored from the same state.

RNG modes (BALATRO_SCORE_RNG, or `set_rng_mode`), as 42404f6's `pure_score`:
- "copy" (default): the board carries the live RNG, unadvanced, so a preview rolls what the real play will roll (entry
  20: the menu sees random outcomes before they happen; run05r and run06 were trained on it).
- "independent": each board gets a fresh RNG built from the seed string alone, `NOPEEK<n>` from a process-wide counter:
  `rng = {seed, hashed_seed: pseudohash(seed), streams: {}}` and `run.seed = seed` (Rust refuses a snapshot whose two
  seeds differ). Nothing in it is read from the live game. `take_seed()` is the counter's one consumption point; one
  seed per Board build, as 42404f6 takes one per `Scorer` build and per `pure_score` call (`pure_score._freeze`), and
  one per `discard_menu.best_low` call (dm:66-67) even when unused. Copy mode takes none. `set_rng_mode(mode, base)`
  restarts the counter at `base`.
An explicit `seed=` (Stage 3's `SEQ<k>` boards) builds the same seed-only RNG and takes nothing from the counter.

Guard (BALATRO_SCORE_GUARD=1, or `set_guard(True)`): `score_guard(live)` compares `Game.state_hash()` (SHA-256 of the
canonical snapshot, which covers `sim.next_sort_id`, 42404f6's extra fingerprint) before and after the block and raises
ScoreGuardError if the live game changed. About 0.44 ms per hash on the Linux box; off by default, on in the tests.
With the guard on, every Board build and preview is checked. The live game may be a `Game` or anything with a `.game`
(the wrappers' `StateCache`).
"""
from __future__ import annotations

import math
import os
from contextlib import contextmanager, nullcontext as _nullcontext  # noqa: F401 (pure_score name, re-exported)
from itertools import count
from typing import Any, Callable

from jackdaw.core import Game
from rust_rng import pseudohash  # noqa: E402  (Balatro's pseudohash, copied from 42404f6 rng.py; equal to Rust's hashed_seed)

__all__ = [
    "Board", "BoundsRouteError", "COMPARED_FIELDS", "HANDS_LEFT_JOKERS", "NOT_PRODUCED", "NotProducedError",
    "RANDOM_JOKERS", "RNG_MODES", "RsScore", "SCORE_ROLL_KEYS", "ScoreGuardError", "Scorer", "VIEWS", "View",
    "fresh_rng", "guard_enabled", "mismatch_reasons", "pseudohash", "pure_score", "rng_mode", "score_guard",
    "score_total", "set_guard", "set_rng_mode", "take_seed",
]

RANDOM_JOKERS = frozenset({"Misprint", "Bloodstone", "Space Joker"})   # roll the rng for this hand's total
HANDS_LEFT_JOKERS = frozenset({"Acrobat", "Dusk"})                     # read hands_left, which the view has pre-play
SCORE_ROLL_KEYS = frozenset({"misprint", "lucky_mult", "bloodstone", "space"})   # rng streams that change a hand's total

_guard = os.environ.get("BALATRO_SCORE_GUARD", "") not in ("", "0")

ROUTES = ("auto", "dict", "api")
_route = os.environ.get("BALATRO_SCORE_ROUTE", "auto")
if _route not in ROUTES:
    raise ValueError(f"BALATRO_SCORE_ROUTE={_route!r}, expected one of {ROUTES}")

RNG_MODES = ("copy", "independent")
_rng_mode = os.environ.get("BALATRO_SCORE_RNG", "copy")
if _rng_mode not in RNG_MODES:
    raise ValueError(f"BALATRO_SCORE_RNG={_rng_mode!r}, expected one of {RNG_MODES}")
_nopeek_seeds = count()


class ScoreGuardError(RuntimeError):
    """A hypothetical scoring call changed the live game."""


# ------------------------------------------------------------------------------------------------ modes and counter
def set_rng_mode(mode: str, seed_base: int = 0) -> str:
    """Choose "copy" or "independent" and restart the NOPEEK seed sequence at `seed_base`; returns the previous mode."""
    global _rng_mode, _nopeek_seeds
    if mode not in RNG_MODES:
        raise ValueError(f"rng mode {mode!r}, expected one of {RNG_MODES}")
    prev, _rng_mode, _nopeek_seeds = _rng_mode, mode, count(seed_base)
    return prev


def rng_mode() -> str:
    return _rng_mode


def set_route(route: str) -> str:
    """Choose how Scorer builds its boards: "auto" (the score API when the wheel has it, else the dict route), "dict"
    (always `to_dict` + `replace_state`, Stage 2's route) or "api" (the score API, falling back per Scorer where it
    does not apply). Returns the previous setting."""
    global _route
    if route not in ROUTES:
        raise ValueError(f"route {route!r}, expected one of {ROUTES}")
    prev, _route = _route, route
    return prev


def score_route() -> str:
    return _route


def api_available() -> bool:
    """The jackdaw wheel has the score API (roll_bound and the three analysis setters; score_api/plan.md 2.1)."""
    return all(hasattr(Game, n) for n in ("roll_bound", "debug_set_hand", "debug_set_blind_disabled",
                                          "debug_clear_forced_selection"))


@contextmanager
def rng_context(mode: str, seed_base: int = 0):
    """A block in RNG `mode` with the NOPEEK counter started at `seed_base`; the previous mode and counter object are
    restored afterwards, whatever happens (shop07 LH: independent previews around one decision while the network's own
    menus keep their mode). Yields a dict that holds `used`, the seeds taken in the block, once the block has ended."""
    global _rng_mode, _nopeek_seeds
    prev = (_rng_mode, _nopeek_seeds)
    info: dict[str, int] = {}
    set_rng_mode(mode, seed_base)
    try:
        yield info
    finally:
        info["used"] = next(_nopeek_seeds) - seed_base
        _rng_mode, _nopeek_seeds = prev


def take_seed() -> str | None:
    """The consumption point: in independent mode the next "NOPEEK<n>" (the counter advances); in copy mode None."""
    if _rng_mode == "copy":
        return None
    return f"NOPEEK{next(_nopeek_seeds)}"


def fresh_rng(seed: str) -> dict[str, Any]:
    """A snapshot `rng` section built from the seed string alone."""
    return {"seed": seed, "hashed_seed": pseudohash(seed), "streams": {}}


# ------------------------------------------------------------------------------------------------ guard
def set_guard(on: bool) -> bool:
    """Turn the before/after state-hash check on or off; returns the previous setting."""
    global _guard
    prev, _guard = _guard, bool(on)
    return prev


def guard_enabled() -> bool:
    return _guard


def _live_game(live: Any) -> Game:
    return live if isinstance(live, Game) else live.game


@contextmanager
def score_guard(live: Any):
    """Raise ScoreGuardError if the live game's state hash differs after the block."""
    g = _live_game(live)
    before = g.state_hash()
    yield
    after = g.state_hash()
    if after != before:
        raise ScoreGuardError(f"hypothetical scoring changed the live game: state_hash {before[:12]} -> {after[:12]}"
                              " (entry 19: hypothetical scoring must only ever see copies)")


def _guarded(live: Any):
    return score_guard(live) if _guard else _nullcontext()


# ------------------------------------------------------------------------------------------------ Board
def _phase_value(ph: Any) -> str:
    return ph.value if hasattr(ph, "value") else str(ph)


class Board:
    """One hypothetical state built from the live game (module docstring).

    `edit(d)` changes the live snapshot dict in place (the caller's policy: blind, counters, jokers, hand, deck).
    `seed`: None takes the RNG from the mode (copy: the live RNG; independent: `take_seed()`); a string builds a
    seed-only RNG for it. `route`: None picks clone / replace_state / from_dict as above; "replace_state" or
    "from_dict" forces one (the tests compare them). After construction: `.game` (the board), `.seed` (None in copy
    mode), `.route`."""

    def __init__(self, live: Any, edit: Callable[[dict[str, Any]], Any] | None = None, *, seed: str | None = None,
                 route: str | None = None) -> None:
        if route not in (None, "replace_state", "from_dict"):
            raise ValueError(f"route {route!r}")
        self.live = live
        g = _live_game(live)
        self.seed = take_seed() if seed is None else seed
        with _guarded(live):
            if edit is None and self.seed is None and route is None:
                self.game, self.route = g.clone(), "clone"
                return
            d = g.to_dict()
            if edit is not None:
                edit(d)
            if self.seed is not None:
                rng = fresh_rng(self.seed)          # built from the seed alone, never from the live snapshot
                d["rng"] = rng
                d["run"]["seed"] = rng["seed"]      # Rust requires $.rng.seed == $.run.seed (snapshot.rs:1305)
            same_phase = d["phase"] == _phase_value(g.phase)
            if route is None:
                route = "replace_state" if same_phase else "from_dict"
            if route == "replace_state":
                if not same_phase:
                    raise ValueError(f"replace_state needs the live phase ({_phase_value(g.phase)}), got {d['phase']}")
                board = g.clone()
                board.replace_state(d)
            else:
                board = Game.from_dict(d)
            self.game, self.route = board, route

    def preview(self, combo) -> Any:
        """`Game.preview_play(combo)` on the board: the real play on a clone; the board does not advance."""
        with _guarded(self.live):
            return self.game.preview_play(tuple(combo))


# ================================================================================================ step 4: Scorer, bounds
# The scoring compatibility layer and the bounds edits (plan section 3, plan:207-225, 315-326; stage0.md (i), (iv)).
# Q1 (owner, 9 Nov; stage2.md decision 1): the gate compares every field Rust can produce, `saved` included; the list
# the gate reads is this one constant. `saved` is last so that slices of the first fields keep their meaning.
COMPARED_FIELDS = ("total", "chips", "mult", "hand_type", "dollars", "debuffed", "scoring_cards",
                   "jokers_removed", "cards_destroyed", "joker_creates", "saved")
NOT_PRODUCED = ("breakdown",)                      # 42404f6 ScoreResult fields with no Rust counterpart (Q1)
EFFECT_FIELDS = ("jokers_removed", "cards_destroyed", "joker_creates", "saved")   # from a stepped clone (full=True)
MR_BONES = "j_mr_bones"

PLAY_HAND_TYPE = 0
CONSTANT_ODDS = {"glass": 4.0, "lucky_mult": 5.0, "lucky_money": 15.0}   # code constants: card.rs:1004, :1057; scoring.rs:602
OWN_ODDS = {"j_business": ("extra", "business"), "j_space": ("extra", "space"), "j_8_ball": ("extra", "8ball"),
            "j_hallucination": ("extra", "hallucination"), "j_bloodstone": ("odds", "bloodstone"),
            "j_reserved_parking": ("odds", "parking"), "j_gros_michel": ("odds", "gros_michel"),
            "j_cavendish": ("odds", "cavendish")}      # joker -> (where its odds live, its stream key); stage0/i/bounds_rs.py
CHANCE_JOKERS = frozenset({"j_misprint", "j_bloodstone", "j_space", "j_business", "j_reserved_parking", "j_8_ball"})
CHANCE_CARDS = frozenset({"m_lucky", "m_glass"})   # scoring-path rolls (stage0/ii/report.md, source audit)
IMPOSSIBLE_ODDS = 1e308
TINY_N = 1e-300
HIGH_N = 1e9
STREAM_SEARCH_BUDGET = 500_000                      # candidate stream states tried before failing closed
DOLLAR_JOKERS = frozenset({"j_bull", "j_bootstraps"})


class BoundsRouteError(RuntimeError):
    """No exact board edit for this combo's bound (fail closed: the case is an owner question, never approximated)."""


class NotProducedError(AttributeError):
    """A 42404f6 ScoreResult field Rust does not produce (Q1: `breakdown`)."""


class RsScore:
    """One hypothetical play's result with 42404f6's ScoreResult field names. `dollars_earned` is Rust's `dollars`.
    `scoring_cards` and `cards_destroyed` are positions in the Scorer's hand, `jokers_removed` positions in the live
    jokers, `joker_creates` normalised dicts (`creates_from_rust`), `saved` a bool (Mr. Bones saved the run); these
    five are None unless scored with full=True. `breakdown` raises NotProducedError."""

    __slots__ = ("hand_type", "chips", "mult", "total", "dollars", "debuffed", "scoring_cards", "jokers_removed",
                 "cards_destroyed", "joker_creates", "saved")

    def __init__(self, s, **extra) -> None:
        self.hand_type, self.chips, self.mult = str(s.hand_type), s.chips, s.mult
        self.total, self.dollars, self.debuffed = s.total, s.dollars, bool(s.debuffed)
        self.scoring_cards = self.jokers_removed = self.cards_destroyed = self.joker_creates = self.saved = None
        for k, v in extra.items():
            setattr(self, k, v)

    @property
    def dollars_earned(self):
        return self.dollars

    @property
    def breakdown(self):
        raise NotProducedError("breakdown is not produced on Rust (Q1)")

    def fields(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in COMPARED_FIELDS}

    def __repr__(self) -> str:
        return f"RsScore({self.fields()})"


class View:
    """A caller's frozen scoring context (plan:240-246) as edits on the board snapshot.
    hands_left_extra: added to current_round.hands_left (the preview's real play lowers it by one).
    tooth_precharge: under a live The Tooth, money + len(combo) before the preview (the view charged nothing).
    drop_face_down: face-down hand cards leave the board (not the deck), so the tallies do not count them."""

    def __init__(self, name: str, hands_left_extra: int, tooth_precharge: bool, drop_face_down: bool) -> None:
        self.name, self.hands_left_extra = name, hands_left_extra
        self.tooth_precharge, self.drop_face_down = tooth_precharge, drop_face_down

    def __repr__(self) -> str:
        return f"View({self.name})"


VIEWS = {
    "legacy": View("legacy", 1, True, False),      # pure_score.scoring_view of the live state (hand_features, baselines)
    "honest": View("honest", 0, False, True),      # honest_view.honest_scoring_view(player_view(raw)), engine charges Tooth
    "discard": View("discard", 0, True, True),     # discard_menu.best_low: honest counters, pre-charge money (step 8)
}


def _is_play(fa) -> bool:
    return int(getattr(fa, "action_type", -1)) == PLAY_HAND_TYPE


def _sid(c) -> int:
    if isinstance(c, int):
        return c
    if isinstance(c, dict):
        return int(c["sort_id"])
    return int(c.sort_id)


def _num(x) -> float:
    return float(x)


def _odds_of(j: dict[str, Any]) -> float | None:
    spec = OWN_ODDS.get(j["center"])
    if spec is None:
        return None
    ex = j["ability"].get("extra")
    v = ex if spec[0] == "extra" else (ex or {}).get("odds")
    return None if v is None else float(v)


def _set_odds(j: dict[str, Any], v: float) -> None:
    if OWN_ODDS[j["center"]][0] == "extra":
        j["ability"]["extra"] = v
    else:
        j["ability"]["extra"]["odds"] = v


def _rank_id_of(c: dict[str, Any]) -> int:
    return int(c["base"]["id"])


def _rep(j: dict[str, Any]) -> float:
    ex = j["ability"].get("extra")
    return float(ex) if isinstance(ex, (int, float)) else 1.0


def lucky_roll_bound(d: dict[str, Any], played: list[dict[str, Any]]) -> int:
    """Worst-case number of rolls per Lucky stream (lucky_mult, lucky_money) on this play: each played Lucky card rolls
    once per scoring, i.e. 1 + Red seal + the retriggers that can reach it (Hack on 2-5, Sock and Buskin on faces or
    with Pareidolia, Dusk, Seltzer: `repetitions(extra)`, joker/batch_c.rs:415-440; Hanging Chad once, on the first
    scoring card), plus Blueprint / Brainstorm copying the largest of those. An upper bound; the after-preview advance
    check fails closed if it is ever exceeded."""
    jokers = [j for j in d["areas"]["jokers"] if not j.get("debuff")]
    keys = [j["center"] for j in jokers]
    pareidolia = "j_pareidolia" in keys
    copiers = sum(k in ("j_blueprint", "j_brainstorm") for k in keys)
    per_joker = {"j_hack": 0.0, "j_sock_and_buskin": 0.0, "j_dusk": 0.0, "j_selzer": 0.0, "j_hanging_chad": 0.0}
    for j in jokers:
        if j["center"] in per_joker:
            per_joker[j["center"]] += 1.0 if j["center"] == "j_selzer" else _rep(j)
    biggest = max([_rep(j) if j["center"] != "j_selzer" else 1.0 for j in jokers if j["center"] in per_joker] or [0.0])
    n = 0.0
    lucky = [c for c in played if c["center"] == "m_lucky"]
    for c in lucky:
        rid = _rank_id_of(c)
        face = pareidolia or rid in (11, 12, 13)
        n += 1 + (c.get("seal") == "Red")                                  # the scoring and a Red seal's repeat
        n += per_joker["j_hack"] * (2 <= rid <= 5) + per_joker["j_sock_and_buskin"] * face
        n += per_joker["j_dusk"] + per_joker["j_selzer"] + copiers * biggest
    if lucky:
        n += per_joker["j_hanging_chad"]                                   # the first scoring card only
    return int(math.ceil(n))


_stream_cache: dict[tuple, float] = {}


def stream_state_with_rolls_at_least(key: str, hashed_seed: float, threshold: float, n: int) -> float:
    """A stream value whose next n rolls are all >= threshold, chosen offline from a fixed candidate sequence
    (i * golden ratio mod 1, 13 decimals, as Stage 0 (i)) with the board's own hashed seed; no live value is read.
    Fails closed (BoundsRouteError) after STREAM_SEARCH_BUDGET candidates."""
    import rust_rng as rr
    ck = (key, hashed_seed, threshold, n)
    if ck in _stream_cache:
        return _stream_cache[ck]
    for i in range(1, STREAM_SEARCH_BUDGET + 1):
        s = round((i * 0.6180339887498949) % 1, 13)
        if all(x >= threshold for x in rr.rolls(s, hashed_seed, n)):
            _stream_cache[ck] = s
            return s
    raise BoundsRouteError(f"no {key} stream state with {n} rolls >= {threshold} in {STREAM_SEARCH_BUDGET} candidates")


class _LowPlan:
    """The low board for one combo: global N, per-joker odds, Misprint max = min, and the stream edits."""

    def __init__(self, d: dict[str, Any], played: list[dict[str, Any]]) -> None:
        live = float(d["game"]["probabilities_normal"])
        reach = set()
        if any(c["center"] == "m_glass" for c in played):
            reach.add("glass")
        if any(c["center"] == "m_lucky" for c in played):
            reach |= {"lucky_mult", "lucky_money"}
        certain = [CONSTANT_ODDS[k] for k in reach if CONSTANT_ODDS[k] <= live]
        self.live = live
        self.N = max(certain) if certain else TINY_N
        self.edits: dict[str, tuple[float, int]] = {}
        bound = lucky_roll_bound(d, played) if "lucky_mult" in reach else 0
        for k in sorted(reach):
            c = CONSTANT_ODDS[k]
            if c <= live:
                continue
            thr = self.N / c
            if thr > 1e-250:                    # possible at N: make every roll this play can make miss
                n = bound if k.startswith("lucky") else len([x for x in played if x["center"] == "m_glass"])
                self.edits[k] = (thr, max(1, n))
        self.key = (self.N, tuple(sorted(self.edits.items())))


def _apply_low(d: dict[str, Any], plan: _LowPlan) -> None:
    d["game"]["probabilities_normal"] = plan.N
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_misprint":
            j["ability"]["extra"]["max"] = j["ability"]["extra"]["min"]
        o = _odds_of(j)
        if o is not None:
            _set_odds(j, plan.N if plan.live >= o else IMPOSSIBLE_ODDS)
    for k, (thr, n) in plan.edits.items():
        d["rng"]["streams"][k] = stream_state_with_rolls_at_least(k, d["rng"]["hashed_seed"], thr, n)


def _apply_high(d: dict[str, Any]) -> None:
    d["game"]["probabilities_normal"] = HIGH_N
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_misprint":
            j["ability"]["extra"]["min"] = j["ability"]["extra"]["max"]


def is_static_deterministic(d: dict[str, Any]) -> bool:
    """The key-audit class (plan:223-224): no scoring-path chance key reachable on the board (no chance joker, no
    Lucky or Glass card in the hand; The Hook is disabled by the view edits)."""
    return (not any(j["center"] in CHANCE_JOKERS for j in d["areas"]["jokers"])
            and not any(c["center"] in CHANCE_CARDS for c in d["areas"]["hand"]))


def creates_from_python(creates: list[dict[str, Any]], consumables: int, slots: int) -> list[tuple]:
    """42404f6's `joker_creates` descriptors (exporter form) as the cards 42404f6's resolver would make
    (py:engine/game.py:2755-2772: a Tarot, Planet or Spectral only while the consumable area has room), normalised
    to ("consumable", set) or ("playing_card", front, center) tuples, sorted."""
    out, used = [], consumables
    for c in creates:
        t = c.get("type", "Tarot")
        for _ in range(int(c.get("count", 1))):
            if t in ("Tarot", "Planet", "Spectral"):
                if used >= slots:
                    continue
                used += 1
                out.append(("consumable", t))
            elif t == "playing_card_copy":
                src = c["source_card"]["card"]
                out.append(("playing_card", src["front"], src["center"]))
            else:
                out.append(("other", t))
    return sorted(out)


def creates_from_rust(before: dict[str, Any], after: dict[str, Any]) -> list[tuple]:
    """New cards on the stepped clone (sort ids absent before), normalised as creates_from_python."""
    from rust_view import center_set
    seen = {c["sort_id"] for a in before["areas"].values() if isinstance(a, list) for c in a if isinstance(c, dict)}
    out = []
    for name, area in after["areas"].items():
        if not isinstance(area, list):
            continue
        for c in area:
            if not isinstance(c, dict) or c.get("sort_id") in seen:
                continue
            if name == "consumables":
                out.append(("consumable", center_set(c["center"])))
            elif c.get("base"):
                out.append(("playing_card", c.get("front"), c["center"]))
            else:
                out.append(("other", c["center"]))
    return sorted(out)


_PLAYING_AREAS = ("hand", "deck", "discard", "play")


class Scorer:
    """Many hypothetical plays from one live state, as 42404f6's `pure_score.Scorer(gs, hand)` (module docstring).

    `live`: the live `Game` (or a `.game` holder). `hand`: None for the view's hand (legacy: the live hand; honest and
    discard: its face-up cards), else the cards to hold, in order (CardViews, snapshot dicts, adapted cards or sort
    ids) taken from the live hand or deck; cards that leave the live hand go to the deck in place of the ones taken
    (the swap route, plan:240-246). Combos index `self.hand`. `view`: "legacy", "honest" or "discard" (VIEWS).
    One NOPEEK seed per build in independent mode (pure_score.py:184)."""

    def __init__(self, live: Any, hand: list | None = None, view: str | View = "legacy") -> None:
        self.live = live
        self.view = VIEWS[view] if isinstance(view, str) else view
        g = _live_game(live)
        self.seed = take_seed()
        self._boards: dict[Any, tuple[Game, dict[str, Any]]] = {}
        self._phase = _phase_value(g.phase)
        self.route = "dict"
        if _route != "dict" and api_available() and self._init_api(g, hand):
            self.route = "api"
            return
        self._init_dict(g, hand)

    # ---- the dict route (Stage 2): one snapshot per Scorer, edited, then replace_state per board
    def _edited_dict(self, g: Game, hand: list | None) -> dict[str, Any]:
        """The board snapshot: `g.to_dict()` with the view's edits (the swap, the counters, The Hook, Cerulean Bell,
        the NOPEEK seed)."""
        with _guarded(self.live):
            d = g.to_dict()
        live_hand = d["areas"]["hand"]
        if self.view.drop_face_down:
            kept = [c for c in live_hand if c.get("facing") != "back"]
        else:
            kept = list(live_hand)
        if hand is None:
            board_hand = kept
        else:
            pool = {c["sort_id"]: c for c in live_hand + d["areas"]["deck"]}
            ids = [_sid(c) for c in hand]
            board_hand = [pool[i] for i in ids]
            idset = set(ids)
            d["areas"]["deck"] = [c for c in d["areas"]["deck"] + kept if c["sort_id"] not in idset]
        d["areas"]["hand"] = board_hand
        d["current_round"]["hands_left"] += self.view.hands_left_extra
        b = d.get("blind") or {}
        if b.get("key") == "bl_hook":
            b["disabled"] = True
        if b.get("key") == "bl_final_bell":
            for c in d["areas"]["hand"]:
                c["ability"]["forced_selection"] = None
        if self.seed is not None:
            rng = fresh_rng(self.seed)
            d["rng"] = rng
            d["run"]["seed"] = rng["seed"]
        return d

    def _init_dict(self, g: Game, hand: list | None) -> None:
        d = self._edited_dict(g, hand)
        self.live_dollars = int(d["game"]["dollars"])
        b = d.get("blind") or {}
        self.tooth = b.get("key") == "bl_tooth" and not b.get("disabled")
        self.__d = d
        from rust_view import adapt
        self.hand = [adapt(c) for c in d["areas"]["hand"]]
        self.deterministic = is_static_deterministic(d)

    @property
    def _d(self) -> dict[str, Any]:
        """The board snapshot of the dict route. On the API route it is built on first use, from a clone of the live
        game taken at construction (the gate tests and full=True read it; production scoring does not)."""
        try:
            return self.__d
        except AttributeError:
            self.__d = self._edited_dict(self._frozen, self._hand_arg)
            return self.__d

    @_d.setter
    def _d(self, d: dict[str, Any]) -> None:
        """A caller's own board snapshot: this Scorer builds its boards from it, on the dict route."""
        self.__d = d
        self.route = "dict"

    # ---- the API route (score_api/plan.md 2.1, 3): the boards are clones edited by the analysis setters
    def _init_api(self, g: Game, hand: list | None) -> bool:
        """Build the base board on `g.clone()` with the view's edits in _edited_dict's order (the swap, the counters,
        The Hook, then Cerulean Bell on the resulting hand), or return False where the API does not apply: the
        independent RNG, a phase other than selecting_hand, a node holder marked `dict_only`, a face-down hand card the
        view drops, or a refused swap."""
        if self.seed is not None or self._phase != "selecting_hand":
            return False
        if getattr(g, "dict_only", False):  # a lookahead node whose board deck is edited in its dict (SHORT_NODE_FIX)
            return False
        with _guarded(self.live):
            if self.view.drop_face_down and any(c.get("facing") == "back" for c in g._view("hand")):  # noqa: SLF001
                return False
            frozen = g.clone()
            board = g.clone()
            ids = None if hand is None else [_sid(c) for c in hand]
            if ids is not None:
                try:
                    board.debug_set_hand(ids)
                except Exception:
                    return False             # the dict route raises what it raised before (KeyError on an unknown id)
            if self.view.hands_left_extra:
                board.debug_set(hands=float(g._g.hands_left) + self.view.hands_left_extra)  # noqa: SLF001
            blind = board._view("blind") or {}  # noqa: SLF001
            if blind.get("key") == "bl_hook":
                board.debug_set_blind_disabled(True)
                blind = board._view("blind")  # noqa: SLF001
            if blind.get("key") == "bl_final_bell":
                board.debug_clear_forced_selection()
            hand_dicts = board._view("hand")  # noqa: SLF001
            jokers = board._view("jokers")  # noqa: SLF001
            self.live_dollars = int(g._g.dollars)  # noqa: SLF001
        self._frozen, self._hand_arg = frozen, (None if hand is None else list(hand))
        self.tooth = blind.get("key") == "bl_tooth" and not blind.get("disabled")
        from rust_view import adapt
        self.hand = [adapt(c) for c in hand_dicts]
        self.deterministic = is_static_deterministic({"areas": {"jokers": jokers, "hand": hand_dicts}})
        self._api = {"base": board}
        return True

    def _api_board(self, which: str) -> Game:
        """The API route's base, high ("high" roll bound) or low ("low") board."""
        if which not in self._api:
            with _guarded(self.live):
                b = self._api["base"].clone()
                b.roll_bound = which
            self._api[which] = b
        return self._api[which]

    # ---- boards
    def _board(self, key, edit=None) -> tuple[Game, dict[str, Any]]:
        if key not in self._boards:
            import copy
            d = self._d if edit is None else copy.deepcopy(self._d)
            if edit is not None:
                edit(d)
            g = _live_game(self.live)
            with _guarded(self.live):
                if d["phase"] == self._phase:
                    board = g.clone()
                    board.replace_state(d)
                else:
                    board = Game.from_dict(d)
            self._boards[key] = (board, d)
        return self._boards[key]

    # The board accessors keep the dict route's contract for callers outside the class: (board, its snapshot dict[,
    # the low plan]); on the API route the dict is the base snapshot, built on first use (the effect fields read only
    # its jokers, hand, chips and blind, which the luck edits do not touch). The scoring calls use the _pair forms,
    # which hand the API route's boards over with no dict, so production scoring decodes nothing.
    def _base(self):
        board, d = self._base_pair()
        return board, (self._d if d is None else d)

    def _high(self):
        board, d = self._high_pair()
        return board, (self._d if d is None else d)

    def _low(self, combo):
        board, d, plan = self._low_pair(combo)
        return board, (self._d if d is None else d), plan

    def _base_pair(self):
        if self.route == "api":
            return self._api["base"], None
        return self._board("base")

    def _high_pair(self):
        if self.route == "api":
            return self._api_board("high"), None
        return self._board("high", _apply_high)

    def _low_pair(self, combo):
        if self.route == "api":
            return self._api_board("low"), None, None
        plan = _LowPlan(self._d, [self._d["areas"]["hand"][i] for i in combo])
        board, d = self._board(("low", plan.key), lambda dd: _apply_low(dd, plan))
        return board, d, plan

    # ---- one play
    def _trial(self, board: Game, combo: tuple[int, ...]) -> Game:
        t = board.clone()
        if self.view.tooth_precharge and self.tooth:
            t.debug_set(money=self.live_dollars + len(combo))    # the view charged nothing: Rust's charge cancels it
        return t

    def _play(self, board: Game, d: dict[str, Any], combo: tuple[int, ...], full: bool, plan: _LowPlan | None = None):
        """Score `combo` on `board` by the real play on a clone (preview_play's route plus the view's Tooth edit).
        With full=True, or on a low board with chance effects, the stepped clone's state is read too: the effect fields
        and the low-board roll checks. A play that clears the blind would run Rust's round end (Gros Michel, Popcorn,
        Mr. Bones...), which 42404f6's score_hand never ran, so that clone is kept in the round (round chips set to
        -1e300 before the play) and must score exactly as the plain play did, else the route fails closed.
        `saved` is read off the plain play's clone (Mr. Bones' save is a round end). When that clone was saved, its
        round end also ran (Blue seals' Planets, Gros Michel's extinction roll...), so the effect fields come from a
        second clone of the same last hand with round chips at -1e300: no save, game over, no round-end effect, and
        hands_left untouched (Acrobat, Dusk). It must score exactly as the plain play did and end at game over, else
        the route fails closed (council r1, follow-up 1 in notes_saved.md)."""
        combo = tuple(int(i) for i in combo)
        with _guarded(self.live):
            t = self._trial(board, combo)
            t.step(_PlayHand(card_indices=combo))
            s = t.last_score
            if not (full or (plan is not None and not self.deterministic)):
                return RsScore(s)
            if d is None:
                d = self._d                    # the API route: the snapshot only for the effect fields
            saved, saver = None, None
            if float(d["game"]["chips"]) + float(s.total) >= float(d["blind"]["chips"]):
                t = self._kept_in_round(board, combo, s, "round chips", chips=-1e300)
                post = t.to_dict()
                saved = False                  # round chips at -1e300: no save (42404f6 saves only below the blind)
            else:
                post = t.to_dict()
                if full:
                    saved = self._saved(d, post)
                if saved:                      # the effect fields from the same last hand, lost (no round end runs)
                    saver = self._saver(d, post)
                    post = self._kept_in_round(board, combo, s, "saved play at -1e300", game_over=True,
                                               chips=-1e300).to_dict()
        if plan is not None:
            self._check_rolls(d, post, plan)
        out = RsScore(s)
        if full:
            sc = board.scoring_cards(combo)
            out.scoring_cards = [] if sc is None else list(sc[1])
            out.jokers_removed, out.cards_destroyed, out.joker_creates = self._effects(d, post, combo)
            if saver is not None:              # 42404f6 appends the saving Mr. Bones after the scoring removals
                out.jokers_removed = [i for i in out.jokers_removed if i != saver] + [saver]
            out.saved = saved
        return out

    def _kept_in_round(self, board: Game, combo, s, why: str, game_over: bool = False, **edit) -> Game:
        """The play on a clone edited (`debug_set(**edit)`) so that no round end runs its joker effects; its score must
        equal `s`. A last hand at -1e300 ends at game over, whose round end runs no effect (round.rs end_round_body,
        G265). `game_over`: the clone must have ended there (a saved play's effect clone: the save is undone, the
        hand stays the last one, so Acrobat and Dusk score as on the plain play)."""
        t = self._trial(board, combo)
        t.debug_set(**edit)
        t.step(_PlayHand(card_indices=combo))
        k = t.last_score
        if (k.total, k.chips, k.mult, k.dollars, k.hand_type, k.debuffed) != \
                (s.total, s.chips, s.mult, s.dollars, s.hand_type, s.debuffed):
            raise BoundsRouteError(f"keeping the clone in the round ({why}) changed the score of {combo}: {s} vs {k}")
        if game_over and _phase_value(t.phase) != "game_over":
            raise BoundsRouteError(f"the effect clone ({why}) is not at game over on {combo}: {t.phase}")
        return t

    @staticmethod
    def _saver(d, post) -> int:
        """The position of the Mr. Bones that saved the run (the first non-debuffed one gone from the clone)."""
        after = {j["sort_id"] for j in post["areas"]["jokers"]}
        return next(i for i, j in enumerate(d["areas"]["jokers"])
                    if j["center"] == MR_BONES and not j.get("debuff") and j["sort_id"] not in after)

    @staticmethod
    def _saved(d, post) -> bool:
        """42404f6's ScoreResult.saved (py:engine/scoring.py:1000-1020, debuffed hand :575-591): Mr. Bones saved the run.
        On Rust the save happens in the round end the stepped clone ran (round.rs end_round_body; Mr. Bones dissolves,
        joker/batch_d.rs mr_bones, ratio >= 0.25 as Lua card.lua:3047-3048): a non-debuffed Mr. Bones on the board is
        gone from the plain play's clone and that clone is not at game over. Called only for plays below the blind.
        On a saved play the effect fields come from the -1e300 clone of the same last hand, plus the saving Mr. Bones in
        `jokers_removed` (42404f6 scoring.py:1018-1019)."""
        if _phase_value(post["phase"]) == "game_over":
            return False
        after = {j["sort_id"] for j in post["areas"]["jokers"]}
        return any(j["center"] == MR_BONES and not j.get("debuff") and j["sort_id"] not in after
                   for j in d["areas"]["jokers"])

    def _effects(self, d, post, combo):
        after_jokers = {c["sort_id"] for c in post["areas"]["jokers"]}
        removed = [i for i, j in enumerate(d["areas"]["jokers"]) if j["sort_id"] not in after_jokers]
        after_cards = {c["sort_id"] for a in _PLAYING_AREAS for c in post["areas"].get(a) or []}
        destroyed = [i for i in combo if d["areas"]["hand"][i]["sort_id"] not in after_cards]
        return removed, destroyed, creates_from_rust(d, post)

    def _check_rolls(self, d, post, plan: _LowPlan) -> None:
        """After a low preview, fail closed: each edited stream advanced at most its n; no roll of a stream whose low
        encoding is "impossible but positive" (N / constant, N / 1e308) was exactly 0.0."""
        import rust_rng as rr
        pre_s, post_s, hashed, seed = d["rng"]["streams"], post["rng"]["streams"], d["rng"]["hashed_seed"], d["rng"]["seed"]
        keys = set(CONSTANT_ODDS) | {spec[1] for spec in OWN_ODDS.values()}
        for k in keys:
            if k not in post_s or post_s.get(k) == pre_s.get(k):
                continue
            start = rr.stream_start(k, pre_s.get(k), seed)
            cap = plan.edits[k][1] if k in plan.edits else 400
            n = rr.count_advances(start, post_s[k], cap)
            if n is None:
                raise BoundsRouteError(f"{k} advanced more than {cap} times on a low preview (worst-case bound broken)")
            rolls = list(rr.rolls(start, hashed, n))
            if any(x == 0.0 for x in rolls):
                raise BoundsRouteError(f"a {k} roll is exactly 0.0 on a low board: an 'impossible' effect fired")
            if k in plan.edits and any(x < plan.edits[k][0] for x in rolls):
                raise BoundsRouteError(f"an edited {k} roll fell below its threshold")

    # ---- the public calls (pure_score.Scorer's names)
    def score(self, combo, full: bool = False) -> RsScore:
        """The view's result for `combo` (copy mode: the live RNG's own roll)."""
        board, d = self._base_pair()
        return self._play(board, d, combo, full)

    def total(self, combo) -> int:
        return int(self.score(combo).total)

    def bounds(self, combo, state_patch: dict[str, Any] | None = None, full: bool = False) -> tuple[RsScore, RsScore]:
        """(lowest, highest) result the real play of `combo` can give, by board edits (plan:207-225).
        `state_patch`: 42404f6's honest Tooth patch ({"dollars", "money"} = money - len(combo)); on Rust the engine
        makes that charge itself, so only that patch is accepted, and only on the honest view."""
        if state_patch is not None:
            want = self.live_dollars - len(tuple(combo))
            if self.view.tooth_precharge or not self.tooth or set(state_patch) - {"dollars", "money"} \
                    or any(int(v) != want for v in state_patch.values()):
                raise BoundsRouteError(f"state_patch {state_patch} is not the honest Tooth charge ({want})")
        if self.deterministic:
            s = self.score(combo, full)
            return s, s
        low_board, low_d, plan = self._low_pair(combo)
        low = self._play(low_board, low_d, combo, full, plan)
        high_board, high_d = self._high_pair()
        return low, self._play(high_board, high_d, combo, full)

    def low(self, combo, full: bool = False) -> RsScore:
        """The lower bound alone, `bounds(combo)[0]` without the high board (42404f6 discard_menu.best_low's
        `_BoundRandom("low")` pass, step 8): deterministic boards take the shared preview, others the low board."""
        if self.deterministic:
            return self.score(combo, full)
        low_board, low_d, plan = self._low_pair(combo)
        return self._play(low_board, low_d, combo, full, plan)

    def bounds_per_hand(self, combo, full: bool = False) -> tuple[RsScore, RsScore]:
        """Both edited boards even where the board is deterministic (the shortcut's test, Q6)."""
        low_board, low_d, plan = self._low_pair(combo)
        high_board, high_d = self._high_pair()
        return (self._play(low_board, low_d, combo, full, plan), self._play(high_board, high_d, combo, full))

    def switched_off(self, combo, which: str) -> RsScore:
        """The dollar_buffer gate's board (plan:117-125; stage0.md (i), (iii)): the `which` ("base" for score(), "low" /
        "high" for the bounds) board with every in-hand dollar source switched off (Gold seals on played cards, Lucky money, Business Card,
        Reserved Parking, Matador, Golden Ticket, Rough Gem, To Do List), every other chance effect as on that bound
        board. Under Bull / Bootstraps this reproduces 42404f6's frozen-money total; dollars differ by construction,
        so only the total is meant to be compared."""
        played = [self._d["areas"]["hand"][i] for i in combo]
        lp = _LowPlan(self._d, played)
        lucky = any(c["center"] == "m_lucky" for c in played)

        if which not in ("base", "low", "high"):
            raise ValueError(which)

        def edit(d):
            if which == "base":
                pass                      # the view's own board: live (copy) or NOPEEK rolls kept, as score()
            elif which == "high":
                _apply_high(d)
                if lucky:                 # Lucky mult (5) and Glass (4) still certain, Lucky money (15) by stream
                    d["game"]["probabilities_normal"] = 5.0
                    for j in d["areas"]["jokers"]:
                        if _odds_of(j) is not None:
                            _set_odds(j, 5.0)
            else:
                _apply_low(d, lp)
                if lucky and lp.N >= CONSTANT_ODDS["lucky_money"]:
                    d["game"]["probabilities_normal"] = 5.0
                    for j in d["areas"]["jokers"]:
                        o = _odds_of(j)
                        if o is not None:
                            _set_odds(j, 5.0 if lp.live >= o else IMPOSSIBLE_ODDS)
            N = float(d["game"]["probabilities_normal"])
            if lucky and N / CONSTANT_ODDS["lucky_money"] > 1e-250:          # Lucky money possible: make it miss
                d["rng"]["streams"]["lucky_money"] = stream_state_with_rolls_at_least(
                    "lucky_money", d["rng"]["hashed_seed"], N / CONSTANT_ODDS["lucky_money"], lucky_roll_bound(d, played))
            for j in d["areas"]["jokers"]:
                if j["center"] in ("j_business", "j_reserved_parking"):
                    _set_odds(j, IMPOSSIBLE_ODDS)
                elif j["center"] in ("j_matador", "j_golden_ticket", "j_rough_gem"):
                    j["ability"]["extra"] = 0
                elif j["center"] == "j_todo_list" and isinstance(j["ability"].get("extra"), dict):
                    j["ability"]["extra"]["dollars"] = 0
            ids = {c["sort_id"] for c in played}
            for c in d["areas"]["hand"]:
                if c["sort_id"] in ids and c.get("seal") == "Gold":
                    c["seal"] = None
        board, d = self._board(("switched_off", which, tuple(combo)), edit)
        return self._play(board, d, combo, False)


from jackdaw.engine.actions import PlayHand as _PlayHand  # noqa: E402


def pure_score(live: Any, played: list, held: list, view: str | View = "legacy") -> RsScore:
    """42404f6's `pure_score(gs, played, held)`: the result of playing `played` while holding `held` (cards from the
    live hand or deck), on a board of `played + held`; one Scorer build (one NOPEEK seed in independent mode)."""
    sc = Scorer(live, list(played) + list(held), view)
    return sc.score(tuple(range(len(played))))


def score_total(live: Any, played: list, held: list) -> tuple[int, str]:
    """(score, hand type), as 42404f6's score_total."""
    r = pure_score(live, played, held)
    return int(r.total), str(r.hand_type)


def mismatch_reasons(live: Any, played: list) -> list[str]:
    """42404f6's mismatch_reasons (pure_score.py:256-267) read from the live game before the play: "random"
    (Misprint, Bloodstone, Space Joker held, or a played Lucky card), "hands_left" (Acrobat, Dusk), "the_hook" (the
    blind is The Hook, disabled or not, as 42404f6 reads the name only)."""
    from rust_view import adapt, blind_name, center_name
    g = _live_game(live)
    names = {center_name(j.key) for j in g.jokers}
    reasons = []
    if names & RANDOM_JOKERS or any(adapt(c).center_key == "m_lucky" for c in played):
        reasons.append("random")
    if names & HANDS_LEFT_JOKERS:
        reasons.append("hands_left")
    b = g.blind
    if b is not None and blind_name(b.key) == "The Hook":
        reasons.append("the_hook")
    return reasons


# ================================================================================================ Stage 3: shop boards
# Shop C's stage-1 boards on the pad route (Stage 3 step 4; plan section 3 table row "Shop C stage 1, hand_pool";
# stage0.md (iii)/(iv); prototype stage0/board.py:shop_board). Additive: nothing above changed.
SHOP_CLEARED_AREAS = ("shop_jokers", "shop_vouchers", "shop_booster", "pack_cards", "play", "discard")
DOLLAR_OFF_ODDS = ("j_business", "j_reserved_parking")
DOLLAR_OFF_EXTRA = ("j_matador", "j_golden_ticket", "j_rough_gem")


class PadRouteError(RuntimeError):
    """The pad route cannot hold 42404f6's frozen deck length (more cards outside the hand than the live deck)."""


def pad_card(template: dict[str, Any]) -> dict[str, Any]:
    """An inert pad (stage0/board.py:pad_card): a base 2 of Spades, unenhanced, no edition or seal, never scored (it
    stays in the deck), so only the deck-length readers see it."""
    import copy as _copy
    p = _copy.deepcopy(template)
    p.update(center="c_base", edition=None, seal=None, debuff=False, facing="front", front="S_2", added_to_deck=False)
    p["base"].update(suit="Spades", value="2", original_value="2", id=2, nominal=2, face_nominal=0.0,
                     suit_nominal=0.04, suit_nominal_original=0.004, times_played=0)
    for k in ("bonus", "perma_bonus", "mult", "h_mult", "p_dollars", "h_dollars", "t_mult", "t_chips"):
        p["ability"][k] = 0
    p["ability"]["x_mult"] = 1
    p["ability"]["h_x_mult"] = 0
    p["ability"]["extra"] = None
    return p


def small_blind_dict(chips: float) -> dict[str, Any]:
    """The neutral Small Blind 42404f6's Valuation scores against (`Blind.create("bl_small", ante, ...)`), in the
    snapshot's blind form, with 42404f6's chips."""
    return {"key": "bl_small", "chips": chips, "mult": 1, "dollars": 3, "boss": False, "disabled": False,
            "triggered": False, "prepped": False, "eye_hands": [], "mouth_hand": None, "discards_sub": None,
            "hands_sub": None}


class ShopBoard:
    """Boards for 42404f6's frozen shop view (`Valuation._view`): dict in, scores out.

    `base` is the decision's snapshot dict (never written; `Valuation._view` reads the live state at each decision:
    money, consumables, the deck length). `cards` is the Valuation's pool as snapshot card dicts in 42404f6's order
    (deck + hand + discard), already copied with `debuff` cleared and face up (`Valuation.__init__`, ss:164-168); the
    board dicts share them (from_dict does not write its input). `blind_chips` is the neutral Small Blind's chips.
    `n_deck` is 42404f6's `deck_cards_remaining`, the live deck length (`scoring_view`); default: the base's.

    One board per sampled hand (`board_dict`): phase selecting_hand, no pack, the shop and play areas empty; hand = the
    sampled cards in draw order; deck = the other pool cards plus `n_deck - len(rest)` inert pads, so the deck length
    is 42404f6's (Blue Joker); `starting_deck_size` + pads (Erosion: the pads cancel); jokers = the board's dicts with
    fresh sort ids after the pads, `added_to_deck` set (the caller's hand size and odds already hold their passives);
    hand levels, hand size, `probabilities_normal` as given; round counters at the start of a round (hands_left =
    hands, as 42404f6's view holds hands - 1 after the engine's pre-score decrement; discards full; none played); the
    neutral Small Blind; the RNG built from `seed` alone (NOPEEK<seed_base + k>, never the live RNG). A sample's best
    is the highest `preview_play` total over the caller's combos (structural_combos of the hand)."""

    def __init__(self, base: dict[str, Any], cards: list[dict[str, Any]], blind_chips: float,
                 n_deck: int | None = None) -> None:
        self.base, self.cards, self.blind_chips = base, cards, blind_chips
        self.n_deck = len(base["areas"]["deck"]) if n_deck is None else int(n_deck)
        self._pad = pad_card(cards[0]) if cards else None
        rr = base["round_resets"]
        self._cr = dict(base["current_round"], hands_left=rr["hands"], discards_left=rr["discards"], hands_played=0,
                        discards_used=0)
        self._areas = dict(base["areas"], **{a: [] for a in SHOP_CLEARED_AREAS})

    def board_dict(self, idx, jokers: list[dict[str, Any]], hands: dict[str, Any], size: int, normal: float,
                   seed: str, control: Callable[[dict[str, Any], dict[str, Any]], Any] | None = None) -> dict[str, Any]:
        b = self.base
        ids = {int(i) for i in idx}
        hand = [self.cards[int(i)] for i in idx]
        rest = [c for i, c in enumerate(self.cards) if i not in ids]
        n_pads = self.n_deck - len(rest)
        if n_pads < 0:
            raise PadRouteError(f"deck length {self.n_deck} below the {len(rest)} pool cards outside the hand")
        nid = int(b["sim"]["next_sort_id"])
        pads = [dict(self._pad, sort_id=nid + i) for i in range(n_pads)]
        jk = [dict(j, sort_id=nid + n_pads + i, added_to_deck=True) for i, j in enumerate(jokers)]
        d = dict(b)
        d["phase"], d["pack"] = "selecting_hand", None
        d["areas"] = dict(self._areas, hand=hand, deck=rest + pads, jokers=jk)
        d["sim"] = dict(b["sim"], next_sort_id=nid + n_pads + len(jk))
        d["game"] = dict(b["game"], starting_deck_size=int(b["game"]["starting_deck_size"]) + n_pads, hand_size=int(size),
                         probabilities_normal=normal, chips=0, blind_on_deck="Small")
        d["hands"] = hands
        d["current_round"] = self._cr
        d["blind"] = small_blind_dict(self.blind_chips)
        d["rng"] = fresh_rng(seed)
        d["run"] = dict(b["run"], seed=seed)
        if control is not None:
            control(d, {"pads": n_pads})
        return d

    def best(self, idx, combos, jokers, hands, size, normal, seed, control=None) -> int:
        g = Game.from_dict(self.board_dict(idx, jokers, hands, size, normal, seed, control))
        return max(int(g.preview_play(tuple(c)).total) for c in combos)

    def best_dollars_off(self, idx, combos, jokers, hands, size, normal, seed) -> int:
        """The dollar_buffer gate (plan:117-125; stage0.md (i), (iii)) on a shop board: each combo on its own board with
        every in-hand dollar source of that play switched off (Gold seals on the played cards, Lucky money missed by a
        stream edit, Business Card and Reserved Parking out of reach, Matador, Golden Ticket and Rough Gem paying 0, To
        Do List's dollars 0), every other effect as on the board. Under Bull / Bootstraps (Rust: dollars +
        dollar_buffer, joker/batch_b.rs:72-76, 165-170, 199-205) this reproduces 42404f6's frozen-money total; a total-only
        switched-effect control, as `Scorer.switched_off("base")`."""
        import copy as _copy
        out = None
        for c in combos:
            d = _copy.deepcopy(self.board_dict(idx, jokers, hands, size, normal, seed))
            played = [d["areas"]["hand"][i] for i in c]
            N = float(d["game"]["probabilities_normal"])
            if any(x["center"] == "m_lucky" for x in played) and N / CONSTANT_ODDS["lucky_money"] > 1e-250:
                d["rng"]["streams"]["lucky_money"] = stream_state_with_rolls_at_least(
                    "lucky_money", d["rng"]["hashed_seed"], N / CONSTANT_ODDS["lucky_money"], lucky_roll_bound(d, played))
            for j in d["areas"]["jokers"]:
                if j["center"] in DOLLAR_OFF_ODDS:
                    _set_odds(j, IMPOSSIBLE_ODDS)
                elif j["center"] in DOLLAR_OFF_EXTRA:
                    j["ability"]["extra"] = 0
                elif j["center"] == "j_todo_list" and isinstance(j["ability"].get("extra"), dict):
                    j["ability"]["extra"]["dollars"] = 0
            for x in played:
                if x.get("seal") == "Gold":
                    x["seal"] = None
            t = int(Game.from_dict(d).preview_play(tuple(c)).total)
            out = t if out is None else max(out, t)
        return out

    def best_g21_off(self, idx, combos, jokers, hands, size, normal, seed) -> int:
        """The switched-off control of rule-fix candidate G21 on a shop board: Seeing Double read with 42404f6's suits.
        Rust (v0.2.3 joker/batch_b.rs:252-283) and Lua 1.0.1o (card.lua Seeing Double, `is_suit` 4064-4088: Smeared
        Joker makes Hearts/Diamonds and Spades/Clubs interchangeable) count a smeared suit; 42404f6 (jokers.py:1156-1183)
        calls `is_suit(s)` without `smeared` (card.py:515-563): base suits only. Per combo: the board's own scoring
        cards (`Game.scoring_cards`), 42404f6's predicate on them; where it does not fire, Seeing Double's `extra` (its
        X mult, read by `xmult_mod(g.extra(id))`) is set to 1 on that combo's board (x1.0 is exact); else unchanged."""
        import copy as _copy
        out = None
        for c in combos:
            d = self.board_dict(idx, jokers, hands, size, normal, seed)
            g = Game.from_dict(d)
            sc = g.scoring_cards(tuple(c))
            scoring = [d["areas"]["hand"][int(i)] for i in (sc[1] if sc is not None else [])]
            if not seeing_double_fires_42404f6(scoring):
                d = _copy.deepcopy(d)
                for j in d["areas"]["jokers"]:
                    if j["center"] == "j_seeing_double":
                        j["ability"]["extra"] = 1
                g = Game.from_dict(d)
            t = int(g.preview_play(tuple(c)).total)
            out = t if out is None else max(out, t)
        return out


def seeing_double_fires_42404f6(scoring: list[dict[str, Any]]) -> bool:
    """42404f6's Seeing Double test (jokers.py:1156-1183 with card.py `is_suit` non-flush, smeared off) on snapshot card
    dicts: non-Wild cards counted by base suit (debuffed and Stone cards count none), then each Wild card fills the first
    empty of Clubs, Diamonds, Spades, Hearts; fires on a Club and any other suit."""
    n = {"Hearts": 0, "Diamonds": 0, "Spades": 0, "Clubs": 0}
    for c in scoring:
        if c["center"] != "m_wild" and not c.get("debuff") and c["center"] != "m_stone":
            s = c["base"]["suit"]
            if s in n:
                n[s] += 1
    for c in scoring:
        if c["center"] == "m_wild" and not c.get("debuff"):
            for s in ("Clubs", "Diamonds", "Spades", "Hearts"):
                if n[s] == 0:
                    n[s] += 1
                    break
    return n["Clubs"] > 0 and (n["Hearts"] > 0 or n["Diamonds"] > 0 or n["Spades"] > 0)


# ================================================================================================ Stage 3: fast snapshot I/O
def game_from_dict(d: dict[str, Any]) -> Game:
    """`Game.from_dict(d)` without jackdaw's Python-side walk for non-finite floats (core/game.py `_to_json`) when the dict
    holds none: `json.dumps(allow_nan=False)` raises on any non-finite float, and then the wheel's own route is taken.
    Same bytes into `from_snapshot` either way (a finite float dumps identically)."""
    import json as _json
    from jackdaw import _core
    try:
        text = _json.dumps(d, allow_nan=False)
    except ValueError:
        return Game.from_dict(d)
    return Game(_core.Game.from_snapshot(text))


def game_to_dict(g: Game) -> dict[str, Any]:
    """`g.to_dict()` without the walk (`_from_json`) when the snapshot text holds no `$f` marker."""
    import json as _json
    text = g._g.snapshot()
    if '"$f"' in text:
        return g.to_dict()
    return _json.loads(text)


# ================================================================================================ Stage 3: BoardSequence
# Shop C stage 2's forward simulation (Stage 3 step 5; plan section 3 "BoardSequence" items 1-8; stage0.md (x) rounds
# 1-3, prototype stage0/x/rust_board_sequence.py, promoted here with its routes). Additive: nothing above changed.
SEQ_FAR = 1e300
#: card fields a Rust play writes that 42404f6's score_hand never wrote; restored from the pre-play card after a play
SEQ_NOT_CARRIED = (("base", "times_played"), ("ability", "played_this_ante"), ("ability", "discarded"),
                   ("ability", "forced_selection"), (None, "facing"), (None, "debuff"))
SEQ_ROUND_END_STREAMS = ("idol", "mail", "anc", "cas")       # round.rs:282-320 via ante_seed (:276-279)
SEQ_HPAC_SENTINEL = -7.0
SEQ_PAIRS_ORDER = ("Flush House", "Full House", "Flush", "Pair", "High Card", "Straight Flush", "Straight", "Two Pair",
                   "Flush Five", "Five of a Kind", "Three of a Kind", "Four of a Kind")   # Rust v0.2.3 hand_eval.rs:67 (G182)
SEQ_ORBITAL_ORDER = ("High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush", "Full House",
                     "Four of a Kind", "Straight Flush", "Five of a Kind", "Flush House", "Flush Five")  # 42404f6 tags.py:132
SEQ_CONTROLS = ("no_gold", "no_shatterproof", "live_cashout", "no_card_reset", "no_frozen", "no_license_param",
                "no_sixth_route", "no_c9_route", "no_hpac", "no_loyalty_reset", "no_sixth_stream", "no_glass_restore",
                "gameover_checkpoint")


def _seq_enh(c: dict[str, Any]) -> bool:
    return c["center"] not in ("", "c_base")


def _seq_stone_safe(c: dict[str, Any]) -> bool:
    return c["base"].get("id") != 9      # re-centring to or from Stone changes get_id: never on a 9 (Cloud 9)


def seq_counts(cards) -> dict[str, int]:
    return {"steel": sum(c["center"] == "m_steel" for c in cards), "stone": sum(c["center"] == "m_stone" for c in cards),
            "enh": sum(_seq_enh(c) for c in cards)}


def _fix_deck(deck: list[dict[str, Any]], want: dict[str, int], stone_safe: bool = True) -> bool:
    """Route F: re-centre deck cards (never scored, never held; the list holds this board's own copies) so the deck holds
    want[steel / stone / enh]; pads come last in `deck` and are used first. False if impossible. `stone_safe` (the
    sequence boards): never re-centre a 9 to or from Stone (Cloud 9 counts the deck's nines at the round end); the
    deck-value boards score one hand and have no round end, so they pass False."""
    order = list(reversed(deck))
    _safe = _seq_stone_safe if stone_safe else (lambda c: True)
    ok = True
    for cat, center in (("steel", "m_steel"), ("stone", "m_stone")):
        cur = [c for c in order if c["center"] == center]
        while len(cur) > want[cat]:
            c = next((c for c in cur if cat != "stone" or _safe(c)), None)
            if c is None:
                ok = False
                break
            cur.remove(c)
            c["center"] = "m_bonus"
        while len(cur) < want[cat]:
            c = next((c for c in order if not _seq_enh(c) and (cat != "stone" or _safe(c))), None) or \
                next((c for c in order if _seq_enh(c) and c["center"] not in ("m_steel", "m_stone")
                      and (cat != "stone" or _safe(c))), None)
            if c is None:
                ok = False
                break
            c["center"] = center
            cur.append(c)
    n = sum(_seq_enh(c) for c in deck)
    other = [c for c in order if _seq_enh(c) and c["center"] not in ("m_steel", "m_stone")]
    while n > want["enh"]:
        if not other:
            ok = False
            break
        other.pop(0)["center"] = "c_base"
        n -= 1
    while n < want["enh"]:
        c = next((c for c in order if not _seq_enh(c)), None)
        if c is None:
            ok = False
            break
        c["center"] = "m_bonus"
        n += 1
    return ok


def _card_copy(c: dict[str, Any]) -> dict[str, Any]:
    """A copy deep enough for the edits a board makes on a card (top level, ability, base)."""
    out = dict(c)
    out["ability"] = dict(c["ability"])
    if c.get("base") is not None:
        out["base"] = dict(c["base"])
    return out


class SeqRouteError(RuntimeError):
    """A sequence state no route reproduces (a destroyed card other than a Glass card or Sixth Sense's six, a frozen
    count no deck can hold): raised, never approximated."""


class BoardSequence:
    """42404f6's `pure_score.BoardSequence` on Rust: one board carried across SEQ rounds x hands of hypothetical plays.

    Inputs as dicts: `base` the decision's snapshot (never written), `cards` the Valuation's pool dicts (pool index =
    42404f6's `seq.cards` index), `jokers` the board's joker dicts (their own sort_ids kept: `jokers_removed` reports
    them), `hands` the levels, `hand_size` (the clamped size the view holds), `normal`, `blind_chips` (the neutral Small
    Blind), `seed` (SEQ<seed>, the seed-only RNG carried across the whole sequence), `hands_per_round` and `discards`
    (round_resets). The carried state is exactly 42404f6's set (item 3): pool cards, hand levels, joker dicts,
    consumables (its set only), the SEQ streams, hand size, odds, dollars, pool flags, the hands played this round.
    Every hand's board is rebuilt from `base` plus that set (shallow copies; only the edited cards are copied).

    Items (plan section 3; stage0/x/rust_board_sequence.py docstring): 2 every combo previewed, the first maximum played
    for real; 4 dollars set before every play, blind reward, hands-left money and interest off on the board; 5 blind
    chips out of reach except on the round's last play (0: the engine ends the round), counters at play h; 6 the
    engine's own round end, held-card Gold money subtracted, created cards dropped, destroyed cards restored; 7 jokers
    removed by the engine lose their passives there; 8 round-end streams 42404f6 never draws restored. Routes: F (frozen
    deck counts, License fallback), D (Sixth Sense's six from a scratch replay), C (`nine_pad`, Cloud 9), H
    (`set_ability` in play), L (Loyalty's `loyalty_remaining`), the `Spectralsixth<ante>` stream (Python creates no
    Spectral), and O9: after Sixth Sense destroys a Glass six, Rust's extra `glass` roll (scoring.rs:586-602; 42404f6
    scoring.py:953 skips it) is undone by restoring the `glass` stream. `control` switches one route off (SEQ_CONTROLS;
    the tests' negative controls). `undone` counts every route that fired."""

    def __init__(self, base: dict[str, Any], cards: list[dict[str, Any]], jokers: list[dict[str, Any]],
                 hands: dict[str, Any], hand_size: int, normal: float, blind_chips: float, seed: int, *,
                 hands_per_round: int | None = None, discards: int | None = None, seq_hands: int = 3,
                 start_dollars: int | None = None, control: str = "", switched=()) -> None:
        import copy as _copy
        self.switched = tuple(switched)
        if control and control not in SEQ_CONTROLS:
            raise ValueError(control)
        self.base, self.control = base, control
        rr = base["round_resets"]
        self.hands = int(rr["hands"] if hands_per_round is None else hands_per_round)
        self.discards = int(rr["discards"] if discards is None else discards)
        self.seq_hands = seq_hands
        if self.hands < seq_hands:
            raise SeqRouteError(f"{self.hands} hands per round: fewer than the {seq_hands} plays of a round")
        self.pool = list(cards)                          # pool index -> dict (replaced on change, never written)
        ids = [int(c["sort_id"]) for c in cards] + [int(j["sort_id"]) for j in jokers]
        self.next_id = max([int(base["sim"]["next_sort_id"])] + [i + 1 for i in ids])
        self.jokers = [dict(_copy.deepcopy(j), added_to_deck=True) for j in jokers]
        self.levels = _copy.deepcopy(hands)
        self.consumables = _copy.deepcopy(base["areas"]["consumables"])
        self.rng = fresh_rng(f"SEQ{seed}")
        self.hand_size, self.normal = int(hand_size), normal
        self.money = int(base["game"]["dollars"] if start_dollars is None else start_dollars)
        self.dollars = 0                                 # 42404f6's seq.dollars: earned over the sequence
        self.pool_flags = {}            # 42404f6's sequence state starts with none (pure_score.py:302), not the game's
        self.h = 0
        live_pool = [c for a in ("deck", "hand", "discard") for c in base["areas"][a]]
        self.frozen = seq_counts(live_pool)              # 42404f6's view tallies (scoring_view of the live state)
        self.blind = small_blind_dict(blind_chips)
        self.undone: dict[str, int] = {}
        self._pending: dict[str, int] = {}
        self._c9_nines: list[dict[str, Any]] = []
        self._glass_six = False
        self._g35: set[str] = set()
        self._round = None
        self._areas = dict(base["areas"], **{a: [] for a in SHOP_CLEARED_AREAS})
        self._pad = pad_card(cards[0])
        self.last_board = None

    # ---- bookkeeping
    def _pend(self, what: str, n: int = 1) -> None:
        if n:
            self._pending[what] = self._pending.get(what, 0) + n

    def _flush(self) -> None:
        for k, v in self._pending.items():
            self._count(k, v)
        self._pending = {}

    def _count(self, what: str, n: int = 1) -> None:
        if n:
            self.undone[what] = self.undone.get(what, 0) + n

    @property
    def state(self) -> dict[str, Any]:
        """42404f6's `seq.state` fields the callers read."""
        return {"hand_size": self.hand_size, "dollars": self.money, "probabilities": {"normal": self.normal}}

    # ---- the board (items 3-5, route F)
    def board_dict(self, hand_idx: list[int], final: bool, extra_hand: int = 0) -> dict[str, Any]:
        import copy as _copy
        b = self.base
        ids = {int(i) for i in hand_idx}
        hand = [_card_copy(self.pool[i]) for i in hand_idx]
        if self.control != "no_hpac":
            for c in hand:              # route H sentinel: only set_ability writes this field; no playing-card reader
                c["ability"]["hands_played_at_create"] = SEQ_HPAC_SENTINEL
        rest = [c for i, c in enumerate(self.pool) if i not in ids]
        nid = self.next_id
        pads = [dict(self._pad, sort_id=nid + i) for i in range(len(hand))]
        jokers = [dict(j, ability=dict(j["ability"])) for j in self.jokers]
        if "g17" in self.switched:      # gate only: Satellite pays nothing, as 42404f6's (G17); not carried (_apply)
            for j in jokers:
                if j["center"] == "j_satellite":
                    j["ability"]["extra"] = 0
        if "g23" in self.switched:      # gate only: the round-end extinction roll at 1 / odds, as 42404f6's (G23)
            for j in jokers:
                if j["center"] in ("j_cavendish", "j_gros_michel") and isinstance(j["ability"].get("extra"), dict):
                    ex = dict(j["ability"]["extra"])
                    ex["odds"] = ex["odds"] * self.normal
                    j["ability"]["extra"] = ex
        self.license_param = False
        if self.control != "no_frozen":                  # route F
            readers = {j["center"] for j in jokers}
            hc = seq_counts(hand)
            want = {cat: self.frozen[cat] - hc[cat] for cat in hc}
            infeasible = [cat for cat, jk in (("steel", "j_steel_joker"), ("stone", "j_stone"))
                          if want[cat] < 0 and jk in readers]
            if want["enh"] < 0 and "j_drivers_license" in readers and (hc["enh"] >= 16) != (self.frozen["enh"] >= 16):
                if self.control != "no_license_param":
                    for j in jokers:
                        if j["center"] == "j_drivers_license":
                            j["ability"]["extra"] = 1
                    self.license_param = True
                    final or self._pend("Driver's License extra set to 1 (hand alone crosses 16)")
            if infeasible:
                raise SeqRouteError(f"frozen-count route: no exact route {infeasible} {hc} {self.frozen}")
            want = {cat: max(0, v) for cat, v in want.items()}
            want["enh"] = max(want["enh"], want["steel"] + want["stone"])
            deck = [dict(c) for c in rest] + pads        # top-level copies: route F writes `center` only
            before_c = [c["center"] for c in deck]
            if not _fix_deck(deck, want):
                raise SeqRouteError(f"deck cannot hold the frozen counts {want}")
            final or self._pend("deck card re-centred (frozen counts)", sum(a != c["center"] for a, c in zip(before_c, deck)))
        else:
            deck = rest + pads
        d = dict(b)
        d["phase"], d["pack"] = "selecting_hand", None
        d["areas"] = dict(self._areas, hand=hand, deck=deck, jokers=jokers, consumables=list(self.consumables))
        d["sim"] = dict(b["sim"], next_sort_id=nid + len(pads), pending_cashout=0)
        d["game"] = dict(b["game"], starting_deck_size=int(b["game"]["starting_deck_size"]) + len(pads),
                         hand_size=self.hand_size, probabilities_normal=self.normal, chips=0, dollars=self.money,
                         blind_on_deck="Small")
        if "g22" in self.switched:      # gate only: room for every 8 Ball roll, as 42404f6 rolls without a room test
            d["game"]["consumable_slots"] = int(d["game"]["consumable_slots"]) + 1000
        d["hands"] = self.levels
        d["current_round"] = dict(b["current_round"], hands_left=self.hands - self.h + extra_hand, discards_left=self.discards,
                                  hands_played=self.h, discards_used=0)
        bl = dict(self.blind, chips=0 if final else SEQ_FAR)
        if self.control != "live_cashout":
            bl["dollars"] = 0
            d["modifiers"] = dict(b["modifiers"], no_extra_hand_money=True, no_interest=True)
        d["blind"] = bl
        d["tags"] = []
        d["sets"] = dict(b["sets"], pool_flags=self.pool_flags)
        d["rng"] = self.rng             # from_dict does not write its input
        d["run"] = dict(b["run"], seed=self.rng["seed"])
        return d

    def _gold_held(self, d: dict[str, Any], winner: list[int]) -> int:
        """Money the engine's held-card round end pays (round.rs:85-125, 128-151): h_dollars x (1 + Red seal + Mime)."""
        mimes = sum(1 for j in d["areas"]["jokers"] if j["center"] == "j_mime" and not j["debuff"])
        held = [c for i, c in enumerate(d["areas"]["hand"]) if i not in set(winner)]
        out = 0
        for c in held:
            hd = c["ability"].get("h_dollars") or 0
            if hd > 0 and not c["debuff"]:
                out += hd * (1 + (c["seal"] == "Red") + mimes)
        return out

    _CARRIED = ("pool", "jokers", "levels", "consumables", "rng", "hand_size", "normal", "pool_flags", "money",
                "dollars", "undone", "_g35")

    def _save(self):
        """The carried set before the round's last play. Every carried object is replaced after a checkpoint, never
        written (the round end's stream restore writes its own new dict), so references suffice; the pool list and
        the counters are copied."""
        st = {k: getattr(self, k) for k in self._CARRIED}
        st["pool"], st["undone"], st["_g35"] = list(self.pool), dict(self.undone), set(self._g35)
        return st

    def _restore(self, st) -> None:
        for k, v in st.items():
            setattr(self, k, v)

    # ---- a play (items 2, 3, 7)
    def play(self, hand_idx: list[int], combos: list) -> dict[str, Any]:
        """Play the best of `combos` (indices into the hand; the hand is pool indices). Returns the play's fields:
        winner, total, chips, mult, hand_type, dollars_earned, jokers_removed (sort_ids)."""
        if self._round is not None:
            raise RuntimeError("end_round() first: the round's last play was made")
        hand_idx = [int(i) for i in hand_idx]
        final = self.h == self.seq_hands - 1
        saved = self._save() if final else None
        d = self.board_dict(hand_idx, final=False)
        d_final = self.board_dict(hand_idx, final=True) if final else None
        self.last_board = d
        g = game_from_dict(d)
        route = seq_switched_route(d["areas"]["jokers"], self.switched) if self.switched else None
        if route is None:
            pv = [g.preview_play(tuple(c)) for c in combos]
        else:                           # the gate's switched-off previews (42404f6's totals); the real step below
            edit = dollars_off_edit if route == "dollar_buffer" else g21_edit
            pv = [game_from_dict(edit(d, c)).preview_play(tuple(c)) for c in combos]
        totals = [int(x.total) for x in pv]
        bi = max(range(len(combos)), key=lambda i: totals[i])          # first maximum, caller order
        winner = [int(i) for i in combos[bi]]
        before = d                      # the board dict equals the engine's snapshot of it (tested: s3 notes)
        if final and self.hands - self.h == 1 and self.control != "gameover_checkpoint":
            # hands per round = SEQ_HANDS (Troubadour): with the blind out of reach the last play would end the run,
            # and the engine's game-over round end runs the jokers' end-of-round effects on the checkpoint (To Do
            # List re-roll, extinction rolls). The checkpoint board holds one hand more; the only readers of
            # hands_left in a play (Acrobat, Dusk) would change its score, which the step == preview test below and
            # end_round's checkpoint == round-end test both catch.
            self._count("last play's checkpoint with one hand more (hands per round = SEQ_HANDS)")
            pend = dict(self._pending)  # the same play's board: its route-F counts are pended once (above)
            gc = game_from_dict(self.board_dict(hand_idx, final=False, extra_hand=1))
            self._pending = pend
            gc.step(_PlayHand(card_indices=tuple(winner)))
            a = game_to_dict(gc)
        elif final:                     # after-play checkpoint on a clone with the blind out of reach
            gc = g.clone()
            gc.step(_PlayHand(card_indices=tuple(winner)))
            a = game_to_dict(gc)
        else:
            g.step(_PlayHand(card_indices=tuple(winner)))
            a = game_to_dict(g)
        if a["phase"] != "selecting_hand" and not (self.control == "gameover_checkpoint" and a["phase"] == "game_over"):
            raise SeqRouteError(f"play left the round: phase {a['phase']}")
        sc_real = sc = a["sim"]["last_score"]
        if route is None and sc["total"] != totals[bi]:
            raise SeqRouteError(f"step {sc['total']} != preview {totals[bi]}")
        if route is not None:
            self._count(f"play scored with {route} switched off")
            sc = dict(sc, total=totals[bi], chips=pv[bi].chips, mult=pv[bi].mult)
        removed = self._apply(before, a, hand_idx, winner)
        self.money += sc["dollars"]
        self.dollars += sc["dollars"]
        out = {"winner": winner, "total": sc["total"], "chips": sc["chips"], "mult": sc["mult"],
               "hand_type": sc["hand_type"], "dollars_earned": sc["dollars"], "jokers_removed": removed,
               "totals": totals, "state_dollars": self.money, "hand_size": self.hand_size}
        self.h += 1
        if not final:
            self._flush()
        else:
            self._round = (saved, d_final, hand_idx, winner, sc_real, out)
        return out

    def end_round(self, hands_left: int = 0, discards_left: int = 0) -> int:
        """The engine's own round end after the round's last play (42404f6: `_joker_end_of_round_effects` on the
        copies); returns the dollars it pays minus rentals. The arguments are 42404f6's; the board already holds them
        (hands_left = hands - SEQ_HANDS after the last play, discards untouched)."""
        if self._round is None:
            raise RuntimeError("end_round() before the round's last play")
        saved, d_final, hand_idx, winner, sc_clone, out = self._round
        self._round = None
        after_play = {k: getattr(self, k) for k in ("money", "dollars")}
        self._restore(saved)            # the round end replays the same play from the same pre-play state
        self._c9_route(d_final, hand_idx)
        rr = self._round_end(d_final, hand_idx, winner, sc_clone)
        if self.money - rr["paid"] != after_play["money"]:
            raise SeqRouteError("round end: dollars before the payout differ from the play's checkpoint")
        self.last_round = rr
        return rr["paid"]

    def _c9_route(self, d_final: dict[str, Any], hand_idx: list[int]) -> None:
        """Route C: the nines the last play destroys stay countable at the round end (42404f6 keeps them in the pool)."""
        if self.control == "no_c9_route" or not any(j["center"] == "j_cloud_9" for j in d_final["areas"]["jokers"]):
            return
        nines = self._c9_nines          # the nines the last play destroyed on its clone checkpoint (_carry_cards)
        if not nines:
            return
        self._count("Cloud 9: nine destroyed on the last play", len(nines))
        pads = [c for c in d_final["areas"]["deck"] if c["sort_id"] >= self.next_id and c["base"].get("id") != 9
                and c["center"] != "m_stone"]
        if len(pads) < len(nines):
            raise SeqRouteError("Cloud 9 route: not enough pads")
        for p, c in zip(pads, nines):
            p["front"] = c["front"]
            p["base"] = dict(c["base"], times_played=0)

    def _apply(self, before: dict[str, Any], a: dict[str, Any], hand_idx: list[int], winner: list[int]) -> list[int]:
        """Carry 42404f6's set from the post-step dict `a` (item 3); returns the removed jokers' sort_ids."""
        import copy as _copy
        self._carry_cards(before, a, hand_idx, winner)
        now = {x["sort_id"] for x in a["areas"]["jokers"]}
        removed = [j["sort_id"] for j in self.jokers if j["sort_id"] not in now]
        old_extra = {j["sort_id"]: j["ability"].get("extra") for j in self.jokers
                     if j["center"] == "j_drivers_license" or (j["center"] == "j_satellite" and "g17" in self.switched)
                     or (j["center"] in ("j_cavendish", "j_gros_michel") and "g23" in self.switched)}
        old_loyal = {j["sort_id"]: j["ability"].get("loyalty_remaining") for j in self.jokers
                     if j["center"] == "j_loyalty_card"}
        self.jokers = a["areas"]["jokers"]                  # `a` is freshly parsed: no copy
        for j in self.jokers:           # route F fallback: the board-only `extra` = 1 is not carried
            if j["sort_id"] in old_extra:
                j["ability"]["extra"] = old_extra[j["sort_id"]]
            if j["sort_id"] in old_loyal and self.control != "no_loyalty_reset":     # route L
                if j["ability"].get("loyalty_remaining") != old_loyal[j["sort_id"]]:
                    self._count("Loyalty loyalty_remaining reset")
                j["ability"]["loyalty_remaining"] = old_loyal[j["sort_id"]]
        for h, x in a["hands"].items():  # G35 reveals (a played hand made visible without a level-up): g182 route
            y = self.levels.get(h)
            if y is None:
                continue
            if x["level"] != y["level"]:
                self._g35.discard(h)
            elif x["visible"] and not y["visible"]:
                self._g35.add(h)
        self.levels = a["hands"]
        keep = {c["sort_id"] for c in self.consumables}
        self._count("created consumable removed", sum(1 for c in a["areas"]["consumables"] if c["sort_id"] not in keep))
        self.consumables = [c for c in a["areas"]["consumables"] if c["sort_id"] in keep]
        rng_prev = self.rng["streams"]
        self.rng = a["rng"]
        if self.control != "no_sixth_stream":   # Sixth Sense's Spectral (`Spectralsixth<ante>`); 42404f6 creates none
            for k in [k for k in self.rng["streams"] if k.startswith("Spectralsixth")]:
                if self.rng["streams"][k] != rng_prev.get(k):
                    self._count("stream Spectralsixth<ante> restored")
                    if k in rng_prev:
                        self.rng["streams"][k] = rng_prev[k]
                    else:
                        del self.rng["streams"][k]
        if self._glass_six and self.control != "no_glass_restore":       # O9
            self._count("stream glass restored (Sixth Sense destroyed a Glass six)")
            if "glass" in rng_prev:
                self.rng["streams"]["glass"] = rng_prev["glass"]
            else:
                self.rng["streams"].pop("glass", None)
        self.hand_size = int(a["game"]["hand_size"])
        self.normal = a["game"]["probabilities_normal"]
        self.pool_flags = a["sets"]["pool_flags"]
        return removed

    def _shatter_proof(self, before: dict[str, Any], winner: list[int], sids: list[int]) -> dict[int, dict]:
        """The destroyed cards' post-scoring dicts: the same play on a scratch copy of the pre-play board with each Glass
        card's odds (`ability.extra`, read only by the shatter roll, scoring.rs:598-605) out of reach, or (route D)
        every Sixth Sense debuffed for Sixth Sense's six; `extra` is put back on the carried copy."""
        import copy as _copy
        d = _copy.deepcopy(before)
        played = [d["areas"]["hand"][i] for i in winner]
        for c in d["areas"]["hand"]:
            if c["sort_id"] in sids:
                sixth = (len(winner) == 1 and c is played[0] and c["center"] != "m_stone" and c["base"].get("id") == 6
                         and d["current_round"]["hands_played"] == 0
                         and any(j["center"] == "j_sixth_sense" and not j["debuff"] for j in d["areas"]["jokers"]))
                if sixth:                                            # route D
                    if self.control != "no_sixth_route":
                        for j in d["areas"]["jokers"]:
                            if j["center"] == "j_sixth_sense":
                                j["debuff"] = True
                        if c["center"] == "m_glass":                 # O9: the six must not shatter in the replay
                            c["ability"]["extra"] = 1e308
                    self._count("Sixth Sense six restored (scratch replay, Sixth Sense debuffed)")
                    if c["center"] == "m_glass":
                        self._glass_six = True
                elif c["center"] == "m_glass":
                    c["ability"]["extra"] = 1e308
                else:
                    raise SeqRouteError(f"destroyed card: no route {c['center']} {c['front']}")
        g = game_from_dict(d)
        g.step(_PlayHand(card_indices=tuple(winner)))
        a = game_to_dict(g)
        where = {c["sort_id"]: c for cards in a["areas"].values() for c in cards or []}
        old = {c["sort_id"]: c for c in before["areas"]["hand"]}
        out = {}
        for sid in sids:
            if sid not in where:                     # control no_sixth_route: the pre-play dict (wrong on purpose)
                out[sid] = _copy.deepcopy(old[sid])
                continue
            c = _copy.deepcopy(where[sid])
            c["ability"]["extra"] = old[sid]["ability"]["extra"]
            out[sid] = c
        return out

    def _carry_cards(self, before: dict[str, Any], a: dict[str, Any], hand_idx: list[int], winner: list[int]) -> None:
        import copy as _copy
        self._glass_six = False
        where = {c["sort_id"]: c for cards in a["areas"].values() for c in cards or []}
        prev = {c["sort_id"]: c for c in before["areas"]["hand"]}
        sids = [int(self.pool[i]["sort_id"]) for i in hand_idx]
        destroyed = [s for s in sids if s not in where]
        self._c9_nines = [prev[s] for s in destroyed if prev[s]["center"] != "m_stone" and prev[s]["base"].get("id") == 9] \
            if any(j["center"] == "j_cloud_9" for j in before["areas"]["jokers"]) else []
        if destroyed:                               # 42404f6 keeps destroyed cards in the pool, with their mutations
            self._count("destroyed card restored (shatter-proof replay)", len(destroyed))
            where = {**where, **({s: prev[s] for s in destroyed} if self.control == "no_shatterproof"
                                 else self._shatter_proof(before, winner, destroyed))}
        for i, sid in zip(hand_idx, sids):
            new = where[sid] if sid not in destroyed else _copy.deepcopy(where[sid])
            for sec, f in (() if self.control == "no_card_reset" else SEQ_NOT_CARRIED):
                src, dst = (prev[sid], new) if sec is None else (prev[sid][sec], new[sec])
                if (f in dst) != (f in src) or dst.get(f) != src.get(f):
                    self._count(f"card {f} reset")
                    if f in src:
                        dst[f] = src[f]
                    else:
                        dst.pop(f, None)
            if prev[sid]["center"] != new["center"]:
                self._count(f"(seen) center changed in play {prev[sid]['center']}->{new['center']}")
            hp = "hands_played_at_create"
            if self.control != "no_hpac":
                if new["ability"].get(hp) != SEQ_HPAC_SENTINEL:
                    # route H: set_ability ran in the play (only it writes the field, card.rs:820-830); 42404f6's
                    # set_ability rebuilds the ability dict (card.py:244-264): stamp 0, no played_this_ante / discarded
                    self._count("card set_ability in play: hands_played_at_create 0, ante/discard flags dropped")
                    new["ability"][hp] = 0
                    for f in ("played_this_ante", "discarded"):
                        new["ability"].pop(f, None)
                else:
                    new["ability"][hp] = self.pool[i]["ability"].get(hp)
            self.pool[i] = new

    def _g182_route(self, before: dict[str, Any], a: dict[str, Any], rng_before: dict[str, Any]) -> None:
        """Gate only (G182, admitted rule fix, stage1.md): To Do List's round-end re-roll draws its index from the
        visible hands other than the current target, in Rust's `pairs` order (batch_d.rs:372-381) and in 42404f6's
        `_ORBITAL_HANDS` order (card_factory.py:762-765). The route re-draws each roll from the `to_do` stream as it
        stood before the round end (one pull per To Do List, joker order), checks that the same pull gives Rust's pick
        on Rust's pool, and carries 42404f6's pick. 42404f6's visible set is Rust's without the G35 reveals (a hand
        played on these boards and not levelled: `_g35`)."""
        import rust_rng as rr
        todo = [j for j in self.jokers if j["center"] == "j_todo_list" and not j["debuff"]]
        if not todo:
            return
        old = {j["sort_id"]: j["ability"].get("to_do_poker_hand") for j in before["areas"]["jokers"]}
        lv = before["hands"]            # visibility at the round end's play (the play itself reveals its type: G35)
        played_type = a["sim"]["last_score"]["hand_type"]
        rs_vis = {h for h in SEQ_PAIRS_ORDER if a["hands"][h]["visible"]}
        g35 = set(self._g35)
        if not lv[played_type]["visible"] and a["hands"][played_type]["level"] == lv[played_type]["level"]:
            g35.add(played_type)
        py_vis = rs_vis - g35
        hs = float(before["rng"]["hashed_seed"])
        s = rr.stream_start("to_do", rng_before.get("to_do"), before["rng"]["seed"])
        for j in todo:
            cur = old.get(j["sort_id"])
            rs_pool = [h for h in SEQ_PAIRS_ORDER if h in rs_vis and h != cur]
            py_pool = [h for h in SEQ_ORBITAL_ORDER if h in py_vis and h != cur]
            s = rr.advance(s)
            r = rr.roll_of(s, hs)
            if rs_pool[int(math.floor(r * len(rs_pool)))] != j["ability"]["to_do_poker_hand"]:
                raise SeqRouteError("g182 route: the re-drawn pull does not give Rust's To Do List pick")
            pick = py_pool[int(math.floor(r * len(py_pool)))]
            if pick != j["ability"]["to_do_poker_hand"]:
                self._count("g182: To Do List round-end pick in 42404f6's hand order")
            j["ability"]["to_do_poker_hand"] = pick

    def _round_end(self, d: dict[str, Any], hand_idx: list[int], winner: list[int], sc_clone: dict) -> dict[str, Any]:
        """The round's last play again, on the board with the blind reachable: the engine ends the round itself."""
        import copy as _copy
        rng_before = _copy.deepcopy(d["rng"]["streams"])
        g = game_from_dict(d)
        before = d                      # the board dict equals the engine's snapshot of it (tested: s3 notes)
        g.step(_PlayHand(card_indices=tuple(winner)))
        a = game_to_dict(g)
        if a["phase"] != "round_eval":
            raise SeqRouteError(f"round end: phase {a['phase']}")
        sc = a["sim"]["last_score"]
        if sc != sc_clone:
            raise SeqRouteError("final play differs from its clone checkpoint")
        gold = 0 if self.control == "no_gold" else self._gold_held(before, winner)
        delta = a["game"]["dollars"] - before["game"]["dollars"] - sc["dollars"]
        paid = a["sim"]["pending_cashout"] + delta - gold
        self._count("held Gold-card money subtracted ($)", gold)
        removed = self._apply(before, a, hand_idx, winner)
        if "g182" in self.switched:
            self._g182_route(before, a, rng_before)
        self._flush()
        streams = self.rng["streams"]
        ante = self.base["round_resets"]["ante"]
        for key in SEQ_ROUND_END_STREAMS:
            kk = f"{key}{ante}"
            if streams.get(kk) != rng_before.get(kk):
                self._count(f"stream {key}<ante> restored")
                if kk in rng_before:
                    streams[kk] = rng_before[kk]
                else:
                    streams.pop(kk, None)
        self.money += sc["dollars"] + paid
        self.dollars += sc["dollars"] + paid
        self.h = 0
        return {"paid": paid, "cashout": a["sim"]["pending_cashout"], "eor_delta": delta, "gold_held": gold,
                "jokers_removed": removed, "state_dollars": self.money, "hand_size": self.hand_size}


def dollars_off_edit(d: dict[str, Any], combo) -> dict[str, Any]:
    """A deep copy of board dict `d` with every in-hand dollar source of the play `combo` switched off (the
    dollar_buffer gate's board, as ShopBoard.best_dollars_off)."""
    import copy as _copy
    d = _copy.deepcopy(d)
    played = [d["areas"]["hand"][int(i)] for i in combo]
    N = float(d["game"]["probabilities_normal"])
    if any(x["center"] == "m_lucky" for x in played) and N / CONSTANT_ODDS["lucky_money"] > 1e-250:
        d["rng"]["streams"]["lucky_money"] = stream_state_with_rolls_at_least(
            "lucky_money", d["rng"]["hashed_seed"], N / CONSTANT_ODDS["lucky_money"], lucky_roll_bound(d, played))
    for j in d["areas"]["jokers"]:
        if j["center"] in DOLLAR_OFF_ODDS:
            _set_odds(j, IMPOSSIBLE_ODDS)
        elif j["center"] in DOLLAR_OFF_EXTRA:
            j["ability"]["extra"] = 0
        elif j["center"] == "j_todo_list" and isinstance(j["ability"].get("extra"), dict):
            j["ability"]["extra"]["dollars"] = 0
    for x in played:
        if x.get("seal") == "Gold":
            x["seal"] = None
    return d


def g21_edit(d: dict[str, Any], combo) -> dict[str, Any]:
    """Board dict `d` with Seeing Double read with 42404f6's suits for the play `combo` (ShopBoard.best_g21_off): a
    copy with Seeing Double's X mult 1 where 42404f6's test does not fire on the board's own scoring cards, else `d`."""
    import copy as _copy
    sc = game_from_dict(d).scoring_cards(tuple(combo))
    scoring = [d["areas"]["hand"][int(i)] for i in (sc[1] if sc is not None else [])]
    if seeing_double_fires_42404f6(scoring):
        return d
    d = _copy.deepcopy(d)
    for j in d["areas"]["jokers"]:
        if j["center"] == "j_seeing_double":
            j["ability"]["extra"] = 1
    return d


def seq_switched_route(jokers: list[dict[str, Any]], switched) -> str | None:
    cs = {j["center"] for j in jokers}
    if "dollar_buffer" in switched and cs & {"j_bull", "j_bootstraps"}:
        return "dollar_buffer"
    if "g21" in switched and {"j_seeing_double", "j_smeared"} <= cs:
        return "g21"
    return None
