"""Round 32 Phase 2 continuation policy P32 and the arm record (plan 6.3, 6.4; A4 items 2, 3, 6; A6 items 7-11, 21).

Data shapes:
- `Arm`: one arm of one draw while it plays: the live bare `Game`, the trace (one `STEP` per engine step), the
  hand-decision counter, the qualifying visit's exit cash, the refusal and face-down flags, the blinds entered,
  cleared and saved, and K4's held card (`k4_sid`, set by the treatment).
- `STEP` = {"action": a `jackdaw.engine.actions` class name, "fields": its fields (tuples as lists), "hash":
  `state_hash()` after the step}.
- `Stop(reason)`: an unsupported condition; the arm ends there and the pair keeps its draw weight as missing.

`step(arm, action)` is the only way an arm moves: it steps the engine, appends the STEP, and stops the arm with
"private history" when the board now holds Fortune Teller or Satellite (A3 item 2 as amended by A5: either arm
acquires either joker, by any route).

P32 (`play_horizon`): every blind selected; at each hand decision `hand_decision` (A4 item 2's face-down rule, else
Round 24's preview-best-play on A4 item 6's preview copy); each later shop runs S32 (`s32_next`), AO v1 and NextRound;
a pack opened by a tag is skipped (A6 item 1). Each blind's cell is bound at entry and must be the horizon's next cell;
after SelectBlind the settled ante and slot must be that cell, and the `round_eval` that credits it must belong to that
entry (A6 item 21, Sol r1 A4). An enabled Ox after SelectBlind, before an exact `most_played_poker_hand`, is "private history" (A6 item
11). The arm stops at the `round_eval` of the horizon's last blind or at game over (A6 item 7).
"""
from __future__ import annotations

import copy
import dataclasses
import itertools
from dataclasses import dataclass, field
from typing import Any, Callable

import jackdaw.engine.actions as A
import round24_clear as r24
import round32_capture as rc
import round32_p2_map as pm
import round32_rr_bare as rb

CELLS = ("Small", "Big", "Boss")
A8_BOSS = 23                                   # 0-based ordinal of the Ante 8 Boss
PRIVATE_HISTORY = rb.PRIVATE_HISTORY


class Stop(Exception):
    """An unsupported condition met by an arm; args[0] is its reason."""


@dataclass
class Arm:
    game: Any
    trace: list = field(default_factory=list)
    hand_decisions: int = 0
    exit_cash: int | None = None
    refused_rr78: bool = False
    refused_first: bool = False
    face_down: bool = False
    adapter_rr78: bool = False                 # an adapter-run RR78 decision was evaluated (plan 6.2's gate branch)
    k4_sid: int | None = None
    entered: list = field(default_factory=list)
    cleared: list = field(default_factory=list)
    saves: list = field(default_factory=list)
    stop: str | None = None


def _fields(action) -> dict:
    return {k: list(v) if isinstance(v, tuple) else v for k, v in dataclasses.asdict(action).items()}


def step(arm: Arm, action) -> None:
    arm.game.step(action)
    arm.trace.append({"action": type(action).__name__, "fields": _fields(action), "hash": arm.game.state_hash()})
    if {str(c.get("center")) for c in arm.game.to_dict()["areas"]["jokers"]} & set(rb.PRIVATE):
        raise Stop(PRIVATE_HISTORY)


def need(game, action):
    """`action` if the engine accepts it in `game`, else Stop: a policy action that cannot be taken is an
    unreconstructable action (plan 6.3)."""
    if game.check(action) is not None:
        raise Stop(f"unreconstructable action: {type(action).__name__}")
    return action


# ------------------------------------------------------------------------------------------------ horizon
def cell_name(i: int) -> str:
    return f"A{i // 3 + 1}-{CELLS[i % 3]}"


def horizon(public: dict) -> list[str]:
    """Plan 6.4: from the qualifying point's next blind through the following ante's Boss, capped at the Ante 8 Boss."""
    o, _ = rc.next_blind_of({"round_resets": {"ante": public["round_resets/ante"],
                                              "blind_states": public["round_resets/blind_states"]}})
    if o is None:
        raise Stop("blind progression")
    first = o - 1
    return [cell_name(i) for i in range(first, min(3 * (first // 3 + 2) - 1, A8_BOSS) + 1)]


# ------------------------------------------------------------------------------------------------ hands
def face_down(d: dict) -> bool:
    return any(c.get("facing") == "back" for a in ("hand", "jokers") for c in d["areas"][a])


def hand_decision(game, draw_seed: str, t: int):
    """P32's PlayHand or Discard at hand decision t; reads `game` without changing it. With a face-down card in the
    hand or on the board: the shortest tuple the engine accepts, then the lexicographically smallest displayed
    positions (A4 item 2, A6 item 10). Otherwise Round 24's preview-best-play on the preview copy: the live state with
    its unseen deck replaced by `round32_p2_map.preview_deck(deck, draw_seed, t)` and a fresh RNG and run seed
    `<draw_seed>/P<t>` (A4 item 6); the chosen action must be legal on the live arm."""
    d = game.to_dict()
    if face_down(d):
        for size in range(1, 6):
            for tup in itertools.combinations(range(len(d["areas"]["hand"])), size):
                if game.check(A.PlayHand(card_indices=tup)) is None:
                    return A.PlayHand(card_indices=tup)
        raise Stop("no legal play")
    e = copy.deepcopy(d)
    e["areas"]["deck"] = pm.preview_deck(d["areas"]["deck"], draw_seed, t)
    try:
        kind, idx = r24.policy_step(None, e, f"{draw_seed}/P{int(t)}")
    except Exception as ex:  # noqa: BLE001 (A4 item 6: a preview that cannot be reconstructed)
        raise Stop("unreconstructable preview") from ex
    a = A.PlayHand(card_indices=tuple(idx)) if kind == "play" else A.Discard(card_indices=tuple(idx))
    if game.check(a) is not None:
        raise Stop("unreconstructable preview")
    return a


# ------------------------------------------------------------------------------------------------ shops
def s32_next(game):
    """S32's next buy (plan 6.3): while a joker slot is free, the first joker on the shelf in displayed order whose
    cost is at most the displayed cash; None when it buys nothing more. No reroll, pack, voucher, Planet or Tarot."""
    d = game.to_dict()
    if len(d["areas"]["jokers"]) >= int(d["game"]["joker_slots"]):
        return None
    cash = int(d["game"]["dollars"])
    k = next((k for k, c in enumerate(d["areas"]["shop_jokers"])
              if str(c["center"]).startswith("j_") and int(c["costs"]["cost"]) <= cash), None)
    return None if k is None else A.BuyCard(shop_index=k)


def s32_buys(game) -> list:
    """Every S32 buy on the shelf, each stepped on `game`, in order."""
    out = []
    while (a := s32_next(game)) is not None:
        game.step(need(game, a))
        out.append(a)
    return out


def run_s32(arm: Arm) -> None:
    while (a := s32_next(arm.game)) is not None:
        step(arm, need(arm.game, a))


def ao_v1(arm: Arm) -> None:
    for a in rb.ao_apply(arm.game.clone()):
        step(arm, a)


# ------------------------------------------------------------------------------------------------ the horizon
def _settled(d: dict) -> str | None:
    """The cell of the blind a state is in after SelectBlind: its settled ante and the selected slot, which the
    progression must also mark Current."""
    try:
        ante, slot = int(d["round_resets"]["ante"]), d["game"]["blind_on_deck"]
        current = d["round_resets"]["blind_states"].get(slot)
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return f"A{ante}-{slot}" if slot in CELLS and current == "Current" else None


def _evaluates(d: dict, cell: str) -> bool:
    """A `round_eval` state belongs to the entry of `cell`: the same slot, still Current or now Defeated, at the
    entry's ante for a Small or Big blind and at the entry's ante + 1 for a Boss (the pinned engine advances the ante
    at the Boss's end before `round_eval`: A5-Boss reads ante 6, A8-Boss ante 9; Sol r2 A4 and call 7). The cell stays
    keyed to the entry ante."""
    ante, slot = int(cell[1:cell.index("-")]), cell[cell.index("-") + 1:]
    try:
        a, s = int(d["round_resets"]["ante"]), d["game"]["blind_on_deck"]
        state = d["round_resets"]["blind_states"].get(slot)
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
    return s == slot and state in ("Current", "Defeated") and a == (ante + 1 if slot == "Boss" else ante)


def play_horizon(arm: Arm, public: dict, draw_seed: str, first_hand: Callable[[Arm], Any] | None = None) -> None:
    """P32 from the state after the qualifying visit's NextRound (module docstring). `first_hand(arm)` may return one
    action to step before the first hand decision of the next blind (K4's try, A6 item 9)."""
    hz = horizon(public)
    exact = pm.post_boss(public)
    blind = target = None
    first = True
    while True:
        d = arm.game.to_dict()
        ph = d["phase"]
        if ph == "game_over":
            return
        if ph == "blind_select":
            _, c = rc.next_blind_of(d)
            cell = c.replace("_", "-") if c else None
            if len(arm.entered) >= len(hz) or cell != hz[len(arm.entered)]:
                raise Stop("blind progression")
            arm.entered.append(cell)
            blind, target = cell, None
            step(arm, need(arm.game, A.SelectBlind()))
            s = arm.game.to_dict()
            if _settled(s) != cell:                             # A6 item 21: the blind actually entered
                raise Stop("blind progression")
            b = s["blind"]
            if b.get("key") == "bl_ox":                         # A6 item 11 (Sol r2 A4): an Ox whose enabled
                off = b.get("disabled")                         # status is not a boolean is unknown
                if not isinstance(off, bool) or (not off and not exact):
                    raise Stop(PRIVATE_HISTORY)
        elif ph == "selecting_hand":
            if target is None:
                target = float(d["blind"]["chips"])
            if first:
                first = False
                a = first_hand(arm) if first_hand else None
                if a is not None:
                    step(arm, a)
                    continue
            arm.face_down = arm.face_down or face_down(d)
            step(arm, hand_decision(arm.game, draw_seed, arm.hand_decisions))
            arm.hand_decisions += 1
        elif ph == "round_eval":
            if blind is None or target is None or not _evaluates(d, blind):
                raise Stop("blind progression")
            arm.cleared.append(blind)
            if float(d["game"]["chips"]) < target:              # a Mr. Bones save (A4 item 3, A6 item 8)
                arm.saves.append(blind)
            exact = exact or blind.endswith("Boss")             # the simulated Boss-end update (A6 item 11)
            if blind == hz[-1]:
                return
            step(arm, need(arm.game, A.CashOut()))
        elif ph == "shop":
            run_s32(arm)
            ao_v1(arm)
            step(arm, need(arm.game, A.NextRound()))
        elif ph == "pack_opening":
            step(arm, need(arm.game, A.SkipPack()))
        else:
            raise Stop(f"phase {ph}")
