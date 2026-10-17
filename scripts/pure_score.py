"""Hypothetical scoring that leaves the game alone (notebook entry 19).

jackdaw's `score_hand` is third-party code (TylerFlar/jackdaw-balatro, pinned in requirements.txt,
installed under .balatro/). It writes to what it is given, because the game calls it once per real
play. Every "what would this combo score" query in this project (hand summary, scored menu,
hand-play diagnostic, scripted baselines, menu ceiling) goes through `pure_score` here, which hands
score_hand copies of everything it can write and nothing else. The writes (jackdaw e66de78):

  what it writes                                   where                                    copied as
  hand_levels.record_play, level_up (Arm, Space)   scoring.py:487, 570, 621                 hand_levels
  blind.triggered, only_hand, hands_used           scoring.py:574, 646; blind.py:223-289    blind
  played/held cards: set_ability (Vampire, Midas   jokers.py:1787-1788, 2297, 2312;         played, held
    Mask), ability["perma_bonus"] (Hiker),           scoring.py:632, 712; card.py:643, 731
    vampired, lucky_trigger
  jokers' ability dicts (every scaling joker)      jokers.py, e.g. 1509-1923, 2383-2610     jokers
  rng streams (Misprint, Lucky, Bloodstone, ...)   jokers.py:446-2453; card.py:641, 729     rng
  game_state["last_hand_played"]                   scoring.py:490                           dict(view)
  held consumables (read in Phase 9: Observatory)  scoring.py score_hand, jackdaw ca0c061   consumables

Jokers see a value-type GameSnapshot (scoring.py:436-460), never the state dict. Dollars are a
local. Card creation (DNA, 8 Ball, Sixth Sense), destruction (Glass) and joker removal (Ice Cream,
Popcorn) come back in the ScoreResult and are applied by game.py, which is not run here. The copies
are the ones commit 62577d8 made, in the same shape, so the numbers are the ones run05r and run06
were trained on (tests/test_pure_score.py replays a golden walk bit for bit).

Guard: BALATRO_SCORE_GUARD=1 in the environment, or `set_guard(True)`, pickles every object reachable
from the view before and after each call and raises ScoreGuardError naming what changed. About
0.3 ms per call, so it is off by default and on in the tests.

What the view cannot know (classified by `mismatch_reasons`, counted by HandSummaryWrapper): the
game decrements hands_left before scoring, the view reads it before the play (Acrobat, Dusk read
it); The Hook discards two held cards before scoring; Misprint, Bloodstone, Space Joker and played
Lucky cards roll the dice on the real play.

Which rng the view rolls with (BALATRO_SCORE_RNG, or `set_rng_mode`): "copy", the default and what
run05r and run06 were trained on, rolls a copy of the game's own rng, so a prediction contains the
roll the real play is about to make (entry 20: the menu sees random outcomes before they happen).
"independent" rolls a fresh PseudoRandom per frozen state, seeded NOPEEK0, NOPEEK1, ... and never
from the game, so predictions keep the same spread but carry no information about the real roll;
it exists for the no-peek check (notes/decisions/run07_honest_observation.tsv). Either way the
thawed rng counts its rolls by stream key in `roll_counts`, which does not change any number.

Bounds (run07, `Scorer.bounds`): the play is scored with a stand-in rng that returns the most
extreme value the real one can. Every chance check in score_hand is `roll < normal / odds` with
roll in [0, 1), so "low" returns the largest float below 1 (an effect fires only when it is
certain, e.g. Bloodstone under Oops! All 6s) and "high" returns 0 (it fires whenever possible);
range rolls (Misprint) return their min and max. Every score-changing random effect only adds,
so these are the lowest and highest totals the real play can produce; the in-bounds test checks
the engine's actual score against them. No joker is named: odds come from the state. When the
low pass requests no roll at all, the play is deterministic and high = low without a second pass.
"""
from __future__ import annotations

import os
import pickle
from collections import Counter
from contextlib import contextmanager, nullcontext as _nullcontext
from itertools import count
from typing import Any

from jackdaw.engine import card as _card_module
from jackdaw.engine.rng import PseudoRandom
from jackdaw.engine.scoring import ScoreResult, score_hand

_guard = os.environ.get("BALATRO_SCORE_GUARD", "") not in ("", "0")

RANDOM_JOKERS = frozenset({"Misprint", "Bloodstone", "Space Joker"})   # roll the rng for this hand's total
HANDS_LEFT_JOKERS = frozenset({"Acrobat", "Dusk"})                     # read hands_left, which the view has pre-play
SCORE_ROLL_KEYS = frozenset({"misprint", "lucky_mult", "bloodstone", "space"})   # rng streams that change a hand's total

RNG_MODES = ("copy", "independent")
_rng_mode = os.environ.get("BALATRO_SCORE_RNG", "copy")
if _rng_mode not in RNG_MODES:
    raise ValueError(f"BALATRO_SCORE_RNG={_rng_mode!r}, expected one of {RNG_MODES}")
_nopeek_seeds = count()
roll_counts: Counter[str] = Counter()     # rolls requested by hypothetical scoring, by stream key


class _BoundRandom(PseudoRandom):
    """Rolls at the extreme of what PseudoRandom can return ("low" or "high"); counts its calls.
    A subclass because jackdaw only rolls Lucky cards for an isinstance(rng, PseudoRandom)."""

    _BELOW_ONE = 1.0 - 2.0 ** -52     # the largest roll _luajit_random returns (52-bit mantissa in [1, 2), minus 1)

    def __init__(self, mode: str) -> None:
        super().__init__("BOUND")
        self.mode, self.calls = mode, 0

    def random(self, key, min_val=None, max_val=None):
        self.calls += 1
        if isinstance(key, str):
            roll_counts[key] += 1
        if min_val is not None and max_val is not None:
            return max_val if self.mode == "high" else min_val
        return 0.0 if self.mode == "high" else self._BELOW_ONE


class _CountingRandom(PseudoRandom):
    """The thawed rng with its rolls counted; every number it returns is PseudoRandom's."""

    def random(self, key, min_val=None, max_val=None):
        if isinstance(key, str):
            roll_counts[key] += 1
        return super().random(key, min_val, max_val)


class ScoreGuardError(RuntimeError):
    """A hypothetical scoring call changed the live game."""


def set_guard(on: bool) -> bool:
    """Turn the before/after fingerprint check on or off; returns the previous setting."""
    global _guard
    prev, _guard = _guard, bool(on)
    return prev


def guard_enabled() -> bool:
    return _guard


def set_rng_mode(mode: str, seed_base: int = 0) -> str:
    """Choose "copy" or "independent" (see the module docstring) and restart the NOPEEK seed
    sequence at `seed_base`; returns the previous mode."""
    global _rng_mode, _nopeek_seeds
    if mode not in RNG_MODES:
        raise ValueError(f"rng mode {mode!r}, expected one of {RNG_MODES}")
    prev, _rng_mode, _nopeek_seeds = _rng_mode, mode, count(seed_base)
    return prev


def rng_mode() -> str:
    return _rng_mode


def scoring_view(raw: dict[str, Any]) -> dict[str, Any]:
    """A shallow copy of the live state with the top-level fields score_hand reads, filled as
    engine/game.py fills them before scoring. Every object inside is still the live one."""
    gs = dict(raw)
    cr = gs.get("current_round", {})
    gs["hands_left"] = cr.get("hands_left", 0)
    gs["current_round_hands_played"] = cr.get("hands_played", 0)
    gs["discards_left"] = cr.get("discards_left", 0)
    gs["discards_used"] = cr.get("discards_used", 0)
    gs["money"] = gs.get("dollars", 0)
    gs["deck_cards_remaining"] = len(gs.get("deck", []))
    all_cards = gs.get("deck", []) + gs.get("hand", []) + gs.get("discard_pile", [])
    gs["playing_cards_count"] = len(all_cards)
    gs["stone_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_stone")
    gs["steel_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_steel")
    gs["enhanced_card_count"] = sum(1 for c in all_cards if getattr(c, "center_key", "") not in ("", "c_base"))
    gs["mail_card_id"] = cr.get("mail_card", {}).get("id")
    gs["idol_card"] = cr.get("idol_card")
    gs["ancient_suit"] = cr.get("ancient_card", {}).get("suit")
    gs["consumable_usage_tarot"] = gs.get("consumable_usage_total", {}).get("tarot", 0)
    return gs


def _fingerprint(gs: dict[str, Any]) -> dict[str, bytes]:
    """One pickle per top-level key (so a change can be named) plus the process-wide card id
    counter. Pickling the live objects is deterministic and ~0.15 ms for a whole state."""
    fp = {k: pickle.dumps(v, protocol=pickle.HIGHEST_PROTOCOL) for k, v in gs.items()}
    fp["<card sort_id counter>"] = pickle.dumps(_card_module._sort_id_counter)  # noqa: SLF001
    return fp


@contextmanager
def score_guard(gs: dict[str, Any]):
    """Raise ScoreGuardError if anything reachable from `gs` differs after the block."""
    before = _fingerprint(gs)
    yield
    after = _fingerprint(gs)
    changed = [k for k in before if after.get(k) != before[k]] + [k for k in after if k not in before]
    if changed:
        raise ScoreGuardError(
            "hypothetical scoring changed the live game: " + ", ".join(sorted(map(str, changed)))
            + " (entry 19: score_hand must only ever see copies)"
        )


def _freeze(gs: dict[str, Any], cards: list) -> bytes:
    """Serialise the objects score_hand writes to. A pickle round trip gives the same fresh objects
    as deepcopy (same values, shared references kept) at about a third of the cost."""
    rng = gs["rng"] if _rng_mode == "copy" else PseudoRandom(f"NOPEEK{next(_nopeek_seeds)}")
    return pickle.dumps((cards, gs.get("hand_levels"), gs["blind"], gs.get("jokers", []), rng, gs.get("consumables", [])),
                        protocol=pickle.HIGHEST_PROTOCOL)


def _score_frozen(gs: dict[str, Any], blob: bytes, combo: tuple[int, ...] | None, rng_override=None,
                  state_patch: dict[str, Any] | None = None) -> ScoreResult:
    """Thaw a fresh copy and score it; `combo` indexes the frozen cards (None: all are played).
    `rng_override` replaces the thawed rng (the bound stand-ins); `state_patch` overrides
    game_state fields for this play only (The Tooth's money)."""
    cards, levels, blind, jokers, rng, consumables = pickle.loads(blob)
    if rng_override is not None:
        rng = rng_override
    elif type(rng) is PseudoRandom:
        rng.__class__ = _CountingRandom
    if combo is None:
        played, held = cards, []
    else:
        idx = set(combo)
        played, held = [cards[i] for i in combo], [c for i, c in enumerate(cards) if i not in idx]
    return score_hand(
        played_cards=played, held_cards=held, jokers=jokers, hand_levels=levels, blind=blind, rng=rng,
        probabilities_normal=gs.get("probabilities", {}).get("normal", 1), game_state={**gs, **(state_patch or {})},
        back_key=gs.get("selected_back_key"), blind_chips=blind.chips, consumables=consumables,
    )


def pure_score(gs: dict[str, Any], played: list, held: list) -> ScoreResult:
    """score_hand's result for playing `played` while holding `held`, from the view `gs`
    (scoring_view of a live state, or a deep copy of one); the game is untouched either way."""
    blob = _freeze(gs, list(played) + list(held))
    combo = tuple(range(len(played)))
    if not _guard:
        return _score_frozen(gs, blob, combo)
    with score_guard(gs):
        return _score_frozen(gs, blob, combo)


class Scorer:
    """Many hypothetical plays from one state: the state is frozen once, thawed per play.
    `hand` defaults to the view's hand; combos index it, the rest is held."""

    def __init__(self, gs: dict[str, Any], hand: list | None = None) -> None:
        self.gs = gs
        self.hand = list(gs["hand"]) if hand is None else list(hand)
        self._blob = _freeze(gs, self.hand)

    def score(self, combo: tuple[int, ...]) -> ScoreResult:
        if not _guard:
            return _score_frozen(self.gs, self._blob, tuple(combo))
        with score_guard(self.gs):
            return _score_frozen(self.gs, self._blob, tuple(combo))

    def total(self, combo: tuple[int, ...]) -> int:
        return int(self.score(combo).total)

    def bounds(self, combo: tuple[int, ...], state_patch: dict[str, Any] | None = None) -> tuple[ScoreResult, ScoreResult]:
        """(lowest, highest) result the real play of `combo` can give (module docstring)."""
        low_rng = _BoundRandom("low")
        with score_guard(self.gs) if _guard else _nullcontext():
            low = _score_frozen(self.gs, self._blob, tuple(combo), low_rng, state_patch)
            if low_rng.calls == 0:
                return low, low
            return low, _score_frozen(self.gs, self._blob, tuple(combo), _BoundRandom("high"), state_patch)


def score_total(gs: dict[str, Any], played: list, held: list) -> tuple[int, str]:
    """(score, hand type), the pair the hand summary, menu, diagnostic and baselines use."""
    r = pure_score(gs, played, held)
    return int(r.total), str(r.hand_type)


def mismatch_reasons(gs: dict[str, Any], played: list) -> list[str]:
    """Why the engine's score for this play may legitimately differ from `pure_score`'s, read
    from the state before the play: "random", "hands_left", "the_hook"; empty means it should match."""
    names = {str((getattr(j, "ability", None) or {}).get("name", "")) for j in gs.get("jokers") or []}
    reasons = []
    if names & RANDOM_JOKERS or any(getattr(c, "center_key", "") == "m_lucky" for c in played):
        reasons.append("random")
    if names & HANDS_LEFT_JOKERS:
        reasons.append("hands_left")
    if getattr(gs.get("blind"), "name", "") == "The Hook":
        reasons.append("the_hook")
    return reasons


class BoardSequence:
    """One thawed board carried across a sequence of hypothetical plays (scripted shop stage 2,
    notes/decisions/shop_baseline.tsv). Unlike `Scorer`, which thaws a fresh board for every play,
    the jokers, hand levels, blind, rng and card pool are thawed once and kept, so jackdaw's own
    score_hand updates growing and decaying jokers from one hand to the next (Hiker's perma bonus
    on the cards, Runner, Square, Green Joker, Ride the Bus, Ice Cream), and `end_round` runs
    jackdaw's own round-end step (game._joker_end_of_round_effects: Popcorn, Gros Michel, Golden
    Joker, Rocket, Cloud 9, Egg, Turtle Bean) on the same copies.

    Everything written to is a copy: the objects are thawed from a pickle of the view, the rng is a
    fresh PseudoRandom seeded "SEQ<seed>" (never the game's), and the round-end step gets a scratch
    dict whose mutable entries (round_resets, current_round, probabilities, pool_flags, used_jokers)
    are copies. tests/test_scripted_shop.py checks the live game with score_guard.

    Each `play` chooses the combo with the highest total by scoring every candidate on throwaway
    copies of the current board, then plays it on the kept board. As in the game, dollars from
    scoring are banked, and jokers that self-destruct are removed (with their passives undone);
    destroyed playing cards and created cards are not modelled."""

    def __init__(self, gs: dict[str, Any], cards: list, seed: int) -> None:
        self.gs = gs
        self.cards, self.levels, self.blind, self.jokers, self.consumables = pickle.loads(pickle.dumps(
            (list(cards), gs.get("hand_levels"), gs["blind"], list(gs.get("jokers") or []), list(gs.get("consumables") or [])),
            protocol=pickle.HIGHEST_PROTOCOL))
        self.rng = PseudoRandom(f"SEQ{seed}")
        rr = gs.get("round_resets") or {}
        self.state: dict[str, Any] = {
            "hand_size": int(gs.get("hand_size", 8)), "dollars": int(gs.get("dollars", 0)),
            "probabilities": dict(gs.get("probabilities") or {"normal": 1}),
            "round_resets": pickle.loads(pickle.dumps(rr)), "current_round": {"hands_left": 0, "discards_left": 0, "discards_used": 0},
            "bankrupt_at": gs.get("bankrupt_at", 0), "joker_slots": gs.get("joker_slots", 5),
            "consumable_slots": gs.get("consumable_slots", 2), "interest_amount": gs.get("interest_amount", 1),
            "pool_flags": {}, "used_jokers": {}, "rental_rate": gs.get("rental_rate", 3),
            "inflation": gs.get("inflation", 0), "discount_percent": gs.get("discount_percent", 0),
        }
        self.dollars = 0                                 # earned over the sequence: scoring + round end - rentals
        self.hands_this_round = 0

    def _game_state(self, hands_left: int) -> dict[str, Any]:
        st = self.state
        return {**self.gs, "jokers": self.jokers, "hand_levels": self.levels, "blind": self.blind, "dollars": st["dollars"],
                "money": st["dollars"], "hand_size": st["hand_size"], "probabilities": st["probabilities"],
                "hands_left": hands_left, "current_round_hands_played": self.hands_this_round}

    def play(self, hand: list[int], combos: list[tuple[int, ...]], hands_left: int) -> ScoreResult:
        """Play the best of `combos` (indices into `hand`, itself indices into the card pool)."""
        cards = [self.cards[i] for i in hand]
        game_state = self._game_state(hands_left)
        probs = self.state["probabilities"].get("normal", 1)
        blob = pickle.dumps((cards, self.levels, self.blind, self.jokers, self.rng, self.consumables), protocol=pickle.HIGHEST_PROTOCOL)

        def score(c, levels, blind, jokers, rng, consumables, combo) -> ScoreResult:
            idx = set(combo)
            return score_hand(played_cards=[c[i] for i in combo], held_cards=[x for i, x in enumerate(c) if i not in idx],
                              jokers=jokers, hand_levels=levels, blind=blind, rng=rng, probabilities_normal=probs,
                              game_state=dict(game_state), back_key=self.gs.get("selected_back_key"), blind_chips=blind.chips,
                              consumables=consumables)

        best = max(combos, key=lambda combo: score(*pickle.loads(blob), combo).total)
        result = score(cards, self.levels, self.blind, self.jokers, self.rng, self.consumables, best)
        self.hands_this_round += 1
        if result.dollars_earned:
            self.state["dollars"] += result.dollars_earned
            self.dollars += result.dollars_earned
        for j in result.jokers_removed:
            if j in self.jokers:
                self.jokers.remove(j)
                j.remove_from_deck(self.state)
        return result

    def end_round(self, hands_left: int = 0, discards_left: int = 0) -> int:
        """jackdaw's own round-end step on the copies; returns the dollars it pays (minus rentals)."""
        from jackdaw.engine.game import _joker_end_of_round_effects
        st = self.state
        st["current_round"] = {"hands_left": hands_left, "discards_left": discards_left, "discards_used": 0}
        before = st["dollars"]
        scratch = {**st, "jokers": self.jokers, "rng": self.rng, "hand_levels": self.levels, "blind": self.blind,
                   "deck": self.cards, "hand": [], "discard_pile": [], "played_cards_area": [], "consumables": self.consumables}
        eor = _joker_end_of_round_effects(scratch)
        for k in ("hand_size", "dollars", "probabilities"):             # what the step and remove_from_deck may have changed
            st[k] = scratch[k]
        paid = int(eor.get("dollars_earned", 0) or 0) + (st["dollars"] - before)   # payout, minus rentals charged in place
        st["dollars"] += int(eor.get("dollars_earned", 0) or 0)
        self.dollars += paid
        self.hands_this_round = 0
        return paid
