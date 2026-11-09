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
  a SellJoker or a UseConsumable in hand play (Chaos the Clown changes `free_rerolls`, card.lua:603/660; a consumable
  can add it, Judgement or Ankh, or destroy it, Hex, and 42404f6 recomputes the price on every add and remove,
  engine/card.py:779-787, 849-853; Stage 1 council round 1, Opus objection 3), cached for the round. An
  installed state never had a native SelectBlind, so the rule stays off until the next one.

Passed through on purpose (rule fixes, not timing; the T test excuses them with their class, the layer does not copy
42404f6): [34], [39], [44] secret-hand visibility (G35: Rust sets `visible` when a hand is played, Lua
state_events.lua:578; 42404f6 when it is levelled), [15] at a game over after a lost round (G265: the lost round's
queued events never run, round.rs:37-40) and [123] blind disabled (G12 rule part: 42404f6 keeps a beaten boss to the next
select, so selling Luchador there disables it; Rust emptied the blind at defeat, blind.rs:543-545). [123] out of
round stays the class B copy of the last hand-play row.

The values are computed in float64 and stored into the float32 vector, as 42404f6 does.

[226] and [234] use the best hand's base score as 42404f6 computes it (observation.py:870-904, 949-956): the hand type
`get_best_hand` returns and `HAND_BASE[type].chips_at(level) * mult_at(level)` at the hand's current level, in exact
integers. The hand type is the first set indicator of [211:223] in `HAND_ORDER` (42404f6 sets indicator j iff
`full_results[_HAND_TYPES[j]]` is non-empty and takes the first non-empty type in HAND_ORDER, which is the same order;
the indicators are 0.0 / 1.0, so reading them loses nothing, and both encoders' [211:223] are compared by every
observation gate). The level is an integer read from `Game.hand_levels` (74 us), only when an indicator is set: out of
round that is a pack opened with a hand (round eval, the shop and blind select have no hand). No lossy feature is
inverted (Stage 1 council round 1, Sol objection 1: the earlier inverse of the float32 logs [223], [224] returned
761,266 for 761,265).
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
USE_CONSUMABLE = 11                                                 # ActionType.UseConsumable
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


# 42404f6 jackdaw/engine/data/hands.py:70-188: (s_chips, s_mult, l_chips, l_mult) in HAND_ORDER, which is also the
# order of the hand-type indicators global[211:223] (observation.py:168, `_HAND_TYPES = list(HandType)`).
HAND_BASE = {
    "Flush Five": (160, 16, 50, 3), "Flush House": (140, 14, 40, 4), "Five of a Kind": (120, 12, 35, 3),
    "Straight Flush": (100, 8, 40, 4), "Four of a Kind": (60, 7, 30, 3), "Full House": (40, 4, 25, 2),
    "Flush": (35, 4, 15, 2), "Straight": (30, 4, 30, 3), "Three of a Kind": (30, 3, 20, 2),
    "Two Pair": (20, 2, 20, 1), "Pair": (10, 2, 15, 1), "High Card": (5, 1, 10, 1),
}
HAND_ORDER = tuple(HAND_BASE)
HAND_TYPE_COL = 211


def base_score_at(name: str, level: int) -> int:
    """42404f6 `HAND_BASE[name].chips_at(level) * mult_at(level)` (hands.py:56-62), integers."""
    s_chips, s_mult, l_chips, l_mult = HAND_BASE[name]
    return max(0, s_chips + l_chips * (level - 1)) * max(1, s_mult + l_mult * (level - 1))


def best_hand_base_score(v, game) -> int:
    """The best hand's base score as 42404f6's encoder computes it for [226] and [234] (module docstring): the first
    set indicator of v[211:223] in HAND_ORDER, at its level in `game.hand_levels` (read only when one is set). 0 when
    no hand type is formed (42404f6: best hand "" or "NULL", base 0)."""
    for j, name in enumerate(HAND_ORDER):
        if v[HAND_TYPE_COL + j] != 0.0:
            return base_score_at(name, int(game.hand_levels[name].level))
    return 0


@dataclass
class _Record:
    blind_cols: tuple = (0.0,) * len(BLIND_COLS)
    blind_chips: float = 0.0
    chips: float = 0.0
    hands_left: int = 0
    discards_left: int = 0
    next_on_deck: str | None = None      # rule D (None: no round ended yet)
    after_boss: bool = False             # rule A


_SLOT_OF_KEY = {"bl_small": "Small", "bl_big": "Big"}                # every other blind is a boss (the Boss slot)


def blind_cols_of(blind: dict | None) -> tuple:
    """The BLIND_COLS values the native path copies from the last hand-play row, from the blind's fields: the base
    encoder's formulas (42404f6 observation.py:762 [18] `_log_scale(blind chips)`, :802-813 [122] boss, [123] disabled,
    [124] mult / 4, [125]-[128] the debuff suit one-hot in Hearts, Diamonds, Clubs, Spades order, [129] a face debuff;
    the same formulas give 0 differing columns in hand play, Stage 1 lockstep). All zero without a blind."""
    if blind is None:
        return (0.0,) * len(BLIND_COLS)
    suits = ("Hearts", "Diamonds", "Clubs", "Spades")
    return (_log_scale(_finite(float(blind["chips"]))), float(bool(blind["boss"])), float(bool(blind["disabled"])),
            float(blind["mult"]) / 4.0, *(float(blind.get("debuff_suit") == x) for x in suits),
            float(bool(blind.get("debuff_face"))))


def record_from_fields(f: dict) -> tuple["_Record", bool]:
    """(last-round record, post-round flag) for an installed state, from its source state's fields (exporter
    `obs_record`), by the rules `apply` writes them with natively:
    * the record of the last round: that round's blind (42404f6 keeps it out of round), its columns
      (`blind_cols_of`), the chips, hands and discards held (42404f6 keeps them to the next SelectBlind; its own
      out-of-round changes to hands and discards are in them, as the H rule adds Rust's); no blind = no round played
      yet = the run-start record (0, 0, no blind, chips 0), as `new_episode`;
    * rule D: the next blind on deck after the blind played (`_NEXT_BLIND` of its slot); rule A: the blind was a boss;
    * post-round: a round ended and no blind select since: round eval, the shop, or a pack opened from the shop (a pack
      opened from blind select, a skip tag's, is not post-round: `apply` clears the flag at blind select). A missing
      pack return phase is read as the shop, as the converter does (convert.py `shop_return_phase`)."""
    blind = f.get("blind")
    on_deck = None if blind is None else _SLOT_OF_KEY.get(blind["key"], "Boss")
    bchips = 0.0 if blind is None else _finite(float(blind["chips"]))
    rec = _Record(blind_cols=blind_cols_of(blind), blind_chips=bchips, chips=_finite(float(f["chips"])),
                  hands_left=int(f["hands_left"]), discards_left=int(f["discards_left"]),
                  next_on_deck=_NEXT_BLIND.get(on_deck), after_boss=on_deck == "Boss")
    ph = f["phase"]
    post = blind is not None and (ph in ("round_eval", "shop")
                                  or (ph == "pack_opening" and (f.get("pack_return_phase") or "shop") == "shop"))
    return rec, post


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

    def installed(self, record: dict | None = None) -> None:
        """A state from outside (a transferred 42404f6 state). Without `record`: pass through until its first native
        round end. With `record` (the source state's fields, tests/parity/exporter.py `obs_record`): the last-round
        record and the post-round flag are set as the native path would have set them (`record_from_fields`), and the
        out-of-round columns are rebuilt from the first observation on."""
        self._rec = _Record()
        self._active = False
        self._post_round = False
        self._last_hand = None
        self._prev = None
        self._rr, self._rr_read = None, False
        if record is not None:
            self._rec, self._post_round = record_from_fields(record)
            self._active = True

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
        self._rebuild(glob, phase, game)

    def _reroll_rule(self, glob, game, phase: str, action_type: int | None) -> None:
        """The [21] rule (module docstring, G53 / RR)."""
        if phase == HAND:
            if action_type == SELECT_BLIND or (action_type in (SELL_JOKER, USE_CONSUMABLE) and self._rr_read):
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

    def _rebuild(self, v, phase: str, game) -> None:
        r = self._rec
        bc, chips = r.blind_chips, r.chips
        v[13] = r.hands_left / 10.0                                  # H
        v[14] = r.discards_left / 10.0
        for c, x in zip(BLIND_COLS, r.blind_cols):                   # B
            v[c] = x
        v[19] = _log_scale(chips)                                    # C
        v[20] = min(chips / max(bc, 1), 10.0) / 10.0                 # B, C
        base = best_hand_base_score(v, game)                         # exact integers (module docstring)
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
