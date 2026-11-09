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
        independent RNG, a phase other than selecting_hand, a face-down hand card the view drops, or a refused swap."""
        if self.seed is not None or self._phase != "selecting_hand":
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
