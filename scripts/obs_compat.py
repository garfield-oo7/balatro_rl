"""Base-observation compatibility layer (jackdaw Rust port, Stage 1 decision 2; plan:327-336 outcome (ii)).

On the same state the 0.2.3 and 42404f6 encoders agree (2,251/2,251 transferred states,
`notes/decisions/rust_port/stage1/obsdiff/report.md`). In native play they differ in 16+ `global` columns, only outside
a round, because the two engines change some state at different moments (Stage 0 converter classes B, C, D, H, A):

* B: Rust empties the blind when it is defeated (blind.rs:543-545); 42404f6 keeps it until the next SelectBlind
  (game.py:179). Columns [18] log blind chips, [20] chips/blind, [122]-[129] blind effects, [226] score-to-blind
  ratio, [234] urgency.
* C: Rust resets chips at cash out (shop.rs:33); 42404f6 at SelectBlind (game.py:180). Columns [19], [20].
* H: Rust refills hands and discards at cash out (shop.rs:44-52); 42404f6 at SelectBlind (run_init.py:382-383), and
  42404f6 starts a run with 0 and 0 (read from the P1 tapes at t=0). Columns [13], [14].
* D: 42404f6 moves `blind_on_deck` to the next blind at round end (game.py:2191-2215); Rust when the blind-select screen
  opens (select.rs:41-52, 147-152). Columns [6]-[9], between the round end and the next blind select.
* H, out of round: Rust's own changes to the current round's hands and discards between round end and the next
  SelectBlind are applied to the record, except the cash-out refill and voucher redemptions (see `apply`).
* A: after a boss 42404f6 sets the next ante's blind states at round end (game.py:2214), Rust at cash out
  (shop.rs:34-40). Columns [130]-[132]: Small is the current position until the next blind select.

The layer keeps a per-episode **last-round record** (written at the first out-of-round step after hand play: the last
hand-play state's blind and blind columns, the post-round chips, hands and discards) and rebuilds those columns to
42404f6's values with 42404f6's formulas (`jackdaw/env/observation.py:742-956` in 42404f6) in the four out-of-round
phases. Hand play and game over pass through (equal in the measurement). A state installed from outside (a transferred
42404f6 state already carries 42404f6's timing fields) passes through until its first native round end.

* G53 / RR, the [21] rule (Stage 1 step 7, `stage1/classify/report.md` investigation 3): 42404f6 clears the D6 Tag's
  `temp_reroll_cost` at round start (run_init.py:414-417), Rust at round end (round.rs:211-213, Lua
  state_events.lua:271), so Rust shows the shop's reroll price in the round. In hand play, and at a game over reached
  from it (on a loss Rust returns before the clear, round.rs:37-40), while Rust's `round_resets.temp_reroll_cost` is not
  null: [21] = (0 if `current_round.free_rerolls` > 0 else `round_resets.reroll_cost` +
  `current_round.reroll_cost_increase`) / 10, 42404f6's `current_round.reroll_cost / 10` (observation.py:765). The three
  fields are not in `game_state()`; the layer reads them with `Game.to_dict()` after a native SelectBlind step and after
  a SellJoker in hand play (Chaos the Clown changes `free_rerolls`, card.lua:603/660), cached for the round. An
  installed state never had a native SelectBlind, so the rule stays off until the next one.

Passed through on purpose (rule fixes, not timing; the T test excuses them with their class, the layer does not copy
42404f6): [34], [39], [44] secret-hand visibility (G35: Rust sets `visible` when a hand is played, Lua
state_events.lua:578; 42404f6 when it is levelled), [15] at a game over after a lost round (G265: the lost round's
queued events never run, round.rs:37-40) and [123] blind disabled (G12 rule part: 42404f6 keeps a beaten boss to the next
select, so selling Luchador there disables it; Rust emptied the blind at defeat, blind.rs:543-545). [123] out of
round stays the class B copy of the last hand-play row.

The values are computed in float64 and stored into the float32 vector, as 42404f6 does.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

from jackdaw.env.game_interface import game_state

OUT_OF_ROUND = frozenset({"round_eval", "shop", "pack_opening", "blind_select"})
POST_ROUND = frozenset({"round_eval", "shop", "pack_opening"})     # rules D and A: until the next blind select
HAND = "selecting_hand"
REDEEM_VOUCHER = 12                                                 # ActionType.RedeemVoucher
SELECT_BLIND = 2                                                    # ActionType.SelectBlind
SELL_JOKER = 9                                                      # ActionType.SellJoker
REROLL_COL = 21
_BOD_INDEX = {None: 0, "Small": 1, "Big": 2, "Boss": 3}            # global[6 + i]
_NEXT_BLIND = {"Small": "Big", "Big": "Boss", "Boss": "Small"}
BLIND_COLS = (18, 122, 123, 124, 125, 126, 127, 128, 129)          # copied from the last hand-play row
REBUILT_COLS = (6, 7, 8, 9, 13, 14, 18, 19, 20, 122, 123, 124, 125, 126, 127, 128, 129, 130, 131, 132, 226, 234)


def _log_scale(x: float) -> float:
    """42404f6 observation.py:297-301."""
    if x >= 0:
        return math.log2(1.0 + x)
    return -math.log2(1.0 - x)


def _finite(x: float) -> float:
    return x if math.isfinite(x) else 0.0


def _unlog(v: float) -> int:
    """Inverse of _log_scale for the integer base chips / mult stored in global[223], [224]."""
    return int(round(2.0 ** float(v) - 1.0)) if v > 0 else 0


@dataclass
class _Record:
    blind_cols: tuple = (0.0,) * len(BLIND_COLS)
    blind_chips: float = 0.0
    chips: float = 0.0
    hands_left: int = 0
    discards_left: int = 0
    next_on_deck: str | None = None      # rule D (None: no round ended yet)
    after_boss: bool = False             # rule A


class ObsCompat:
    """Rebuilds 42404f6's `global` timing columns. One per env; `new_episode` at reset, `installed` when a state is
    put in from outside, `apply` on every observation the env hands out (in place)."""

    def __init__(self) -> None:
        self.enabled = True
        self.new_episode()

    def new_episode(self) -> None:
        self._rec = _Record()           # 42404f6 at a run start: hands 0, discards 0, no blind, chips 0
        self._active = True
        self._post_round = False
        self._last_hand: tuple | None = None   # (blind columns, blind chips, blind_on_deck) of the last hand-play row
        self._prev: tuple | None = None        # (phase, hands_left, discards_left) of the previous out-of-round step
        self._rr: float | None = None          # the [21] rule's value for this round (None: pass through)
        self._rr_read = False                  # the round's fields were read after a native SelectBlind

    def installed(self) -> None:
        """A state from outside (a transferred 42404f6 state): pass through until its first native round end."""
        self._rec = _Record()
        self._active = False
        self._post_round = False
        self._last_hand = None
        self._prev = None
        self._rr, self._rr_read = None, False

    def apply(self, glob, game, prev_state=None, action_type: int | None = None) -> None:
        if not self.enabled:
            return
        st = game_state(game)
        phase = st.phase.value if hasattr(st.phase, "value") else str(st.phase)
        self._reroll_rule(glob, game, phase, action_type)
        if phase == HAND:
            self._last_hand = (tuple(float(glob[c]) for c in BLIND_COLS), float(st.blind_chips), st.blind_on_deck)
            self._post_round = False
            self._prev = None
            return
        if phase not in OUT_OF_ROUND:
            self._prev = None
            return
        hands, discards = int(st.hands_left), int(st.discards_left)
        if (self._last_hand is None and self._prev is not None and action_type != REDEEM_VOUCHER
                and not (self._prev[0] == "round_eval" and phase == "shop")):
            # H outside the refill: a change Rust makes to the current round out of round is made on 42404f6's values
            # too where 42404f6 makes it: a d_size joker bought or sold (42404f6 engine/card.py:765-775, 835-845,
            # ease_discard). Not the cash-out refill (round_eval -> shop), and not a voucher: 42404f6's vouchers change
            # round_resets only (engine/vouchers.py:257-320), Rust also the current round (vanilla ease_hands_played /
            # ease_discard); the next round starts from round_resets on both, so only the observation differs.
            self._rec.hands_left += hands - self._prev[1]
            self._rec.discards_left += discards - self._prev[2]
        self._prev = (phase, hands, discards)
        if self._last_hand is not None:            # the first out-of-round step after hand play: the round ended
            cols, bchips, on_deck = self._last_hand
            self._rec = _Record(blind_cols=cols, blind_chips=bchips, chips=_finite(float(st.chips)),
                                hands_left=int(st.hands_left), discards_left=int(st.discards_left),
                                next_on_deck=_NEXT_BLIND.get(on_deck), after_boss=on_deck == "Boss")
            self._last_hand = None
            self._active = True
            self._post_round = True
        if phase == "blind_select":
            self._post_round = False
        if not self._active:
            return
        self._rebuild(glob, phase)

    def _reroll_rule(self, glob, game, phase: str, action_type: int | None) -> None:
        """The [21] rule (module docstring, G53 / RR)."""
        if phase == HAND:
            if action_type == SELECT_BLIND or (action_type == SELL_JOKER and self._rr_read):
                d = game.to_dict()
                rr, cr = d["round_resets"], d["current_round"]
                self._rr_read = True
                self._rr = None
                if rr.get("temp_reroll_cost") is not None:
                    self._rr = (0 if cr.get("free_rerolls", 0) > 0
                                else rr["reroll_cost"] + cr.get("reroll_cost_increase", 0)) / 10.0
        elif phase != "game_over":
            self._rr, self._rr_read = None, False
        if self._rr is not None and phase in (HAND, "game_over"):
            glob[REROLL_COL] = self._rr
        if phase == "game_over":
            self._rr, self._rr_read = None, False

    def _rebuild(self, v, phase: str) -> None:
        r = self._rec
        bc, chips = r.blind_chips, r.chips
        v[13] = r.hands_left / 10.0                                  # H
        v[14] = r.discards_left / 10.0
        for c, x in zip(BLIND_COLS, r.blind_cols):                   # B
            v[c] = x
        v[19] = _log_scale(chips)                                    # C
        v[20] = min(chips / max(bc, 1), 10.0) / 10.0                 # B, C
        base = _unlog(v[223]) * _unlog(v[224])                       # best hand's base score (both encoders: [223:226])
        v[226] = 0.0
        if base > 0 and bc > 0:
            v[226] = min(math.log1p(base) / math.log1p(bc), 2.0) / 2.0
        v[234] = 0.0
        if base > 0 and r.hands_left > 0:
            v[234] = min(max(bc - chips, 0) / (base * r.hands_left), 5.0) / 5.0
        if self._post_round and r.next_on_deck is not None and phase in POST_ROUND:
            for i in range(4):                                       # D
                v[6 + i] = 0.0
            v[6 + _BOD_INDEX[r.next_on_deck]] = 1.0
            if r.after_boss:                                         # A
                v[130], v[131], v[132] = 1.0, 0.0, 0.0
