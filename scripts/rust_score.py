"""Hypothetical states on jackdaw 0.2.3 (Rust) that leave the live game alone: `Board`, the RNG modes, the guard.

The Rust port of `pure_score`'s state handling (Stage 2 step 3; plan section 3,
`notes/decisions/advisor/jackdaw_rust_upgrade_plan.md:170-206`). `pure_score` stays the 42404f6 record in the frozen
checkout; this module keeps its public names (`set_rng_mode`, `rng_mode`, `RNG_MODES`, `set_guard`, `guard_enabled`,
`score_guard`, `ScoreGuardError`, `_nullcontext`, `SCORE_ROLL_KEYS`, `RANDOM_JOKERS`, `HANDS_LEFT_JOKERS`) so Stage 3
changes imports, not call sites. `Scorer` and `bounds` are step 4; `BoardSequence` is Stage 3.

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

__all__ = [
    "Board", "HANDS_LEFT_JOKERS", "RANDOM_JOKERS", "RNG_MODES", "SCORE_ROLL_KEYS", "ScoreGuardError", "fresh_rng",
    "guard_enabled", "pseudohash", "rng_mode", "score_guard", "set_guard", "set_rng_mode", "take_seed",
]

RANDOM_JOKERS = frozenset({"Misprint", "Bloodstone", "Space Joker"})   # roll the rng for this hand's total
HANDS_LEFT_JOKERS = frozenset({"Acrobat", "Dusk"})                     # read hands_left, which the view has pre-play
SCORE_ROLL_KEYS = frozenset({"misprint", "lucky_mult", "bloodstone", "space"})   # rng streams that change a hand's total

_guard = os.environ.get("BALATRO_SCORE_GUARD", "") not in ("", "0")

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


def take_seed() -> str | None:
    """The consumption point: in independent mode the next "NOPEEK<n>" (the counter advances); in copy mode None."""
    if _rng_mode == "copy":
        return None
    return f"NOPEEK{next(_nopeek_seeds)}"


def pseudohash(s: str) -> float:
    """Balatro's pseudohash (misc_functions.lua:279), copied from jackdaw 42404f6 `jackdaw/engine/rng.py:269-290`.
    Equal to Rust's own `hashed_seed` (Stage 0 (ii): 1,109 strings; tests/test_rs_score_board.py)."""
    num = 1.0
    for i in range(len(s), 0, -1):
        byte = ord(s[i - 1])
        try:
            q = 1.1239285023 / num
        except ZeroDivisionError:
            q = math.copysign(math.inf, num)
        num = (q * byte * math.pi + math.pi * i) % 1
    return num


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
