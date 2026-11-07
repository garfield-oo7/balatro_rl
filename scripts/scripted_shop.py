"""Scripted shop baseline (notebook entry 24, notes/decisions/shop_baseline.tsv): a rule-based
controller takes the shop and pack_opening phases while a trained model (run07) plays every other
phase with its own observation. No training; an evaluation of how much the shop limits run07.

Arms (`ARMS`), all on the same driver loop:
  A  run07 as is. The controller does nothing; must reproduce run07's recorded panel rows exactly.
  B  money only: run07's own shop, with actions that break the reserve/floor or the reroll cap
     masked out (run07 then picks under a mask it never trained with).
  C  valuation only: scripted valuation and shop rules, no reserve.
  D  both.

Joker valuation (`Valuation`). Deal `N_HANDS` random hands from the current deck composition
(deck + hand + discard pile, never the deck order) at the hand size the board gives, score each
hand's best structural combo with and without the joker through pure_score's Scorer in
"independent" rng mode (random effects at a fair draw, no peeking at the game's rolls), and take
value = mean gain per hand / the next boss blind's chip target. Jokers that change no hand score
(economy jokers) are worth 0 by construction; nothing here names a joker. Hand size and odds
changes come from jackdaw's own Card.add_to_deck / remove_from_deck run on a copy against a
scratch dict. The valuation view replaces the stale blind with a neutral Small Blind at the
current ante and sets the round counters to the start of a round (decision log).

Shop rules (`ShopController.act`, arms C and D), first that applies:
  1. a pending step (buy after a swap's sale, use a just-bought Planet);
  2. buy the joker or Planet with the best value per dollar if it clears `buy_bar` and the money
     stays at or above the reserve. Exception (crossing test, `Valuation.crosses`): a joker may
     break the reserve, by its price only, if the board's expected round (mean best hand x hands
     per round) falls short of the next boss target without it and reaches it with it;
  3. slots full: sell the held joker whose removal costs least, if an offered joker beats it by
     `swap_margin` (value on the board without the weakest, minus the weakest's value);
  4. open a Buffoon pack if a slot is free, the money stays above the reserve, and the pack's
     expected pick clears the bar: the jokers offered so far this run (the last `SEEN_CAP`,
     valued on the current board) stand in for what the pack holds, expected pick = mean best
     `choose` of `extra` draws from them, open if that / pack price >= `buy_bar` (fewer than
     `MIN_SEEN` offers seen: open without the estimate). Inside a pack the price is sunk: pick the
     highest-value joker if its value is above 0 with a slot free, else the swap rule; skip every
     other pack;
  5. one reroll per shop visit, only above the reserve and only when nothing above applied;
  6. NextRound.
Reserve (`reserve`): $0, $4, ..., $20 over the first six shop visits while in Ante 1-2, $25 from
Ante 3. Arm C uses a reserve of 0.

Usage:
    .balatro/bin/python scripts/scripted_shop.py --pilot --workers 9                    # 30 non-panel seeds, arms B C D
    .balatro/bin/python scripts/scripted_shop.py --arms A B C D --workers 12 --record   # panel, writes data/
    .balatro/bin/python scripts/scripted_shop.py --run run08 run08@2M run08@3.35M --arms A C --versus run07 \
        --entry "entry 27" --record --out runs/run08_shopC_panel                         # run08 pre-registration
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import pickle
import sys
import time
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pure_score  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import HAND_TYPES, structural_combos  # noqa: E402
from shop_log import TARGET_LIST, item  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SHOP_PHASES = ("shop", "pack_opening")
ARMS = {"A": dict(scripted=False, money=False), "B": dict(scripted=False, money=True),
        "C": dict(scripted=True, money=False), "D": dict(scripted=True, money=True),
        # stage 2 valuation (forward simulation, round end, economy); E2: the reserve starts at Ante 3
        "C2": dict(scripted=True, money=False, stage=2), "D2": dict(scripted=True, money=True, stage=2),
        "E2": dict(scripted=True, money=True, stage=2, schedule="late"),
        # C2s: stage 2 forward simulation alone (economy term off, stage 1's swap margin), entry 25's post-mortem
        "C2s": dict(scripted=True, money=False, stage=2),
        # C3: shop01 stage 1, C plus Arcana packs valued by the before/after deck test (scripts/deck_value.py; amendment 1)
        "C3": dict(scripted=True, money=False, deck=True)}
SEQ_ROUNDS, SEQ_HANDS = 3, 3            # stage 2 sequence: 3 rounds x 3 hands, roughly the rest of an ante
N_HANDS = 32
PANEL = dict(seeds=300, offset=100_000)
PILOT = dict(seeds=30, offset=200_000)
# action type ids (jackdaw env/action_space.py)
REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_JOKER, USE, REDEEM, OPEN, PICK = 5, 6, 7, 8, 9, 11, 12, 13, 14
COSTED = {BUY: "shop_cards", OPEN: "shop_boosters", REDEEM: "shop_vouchers"}


@dataclass(frozen=True)
class Thresholds:
    """Set on 30 pilot seeds (offset 200000) by rule firing rates, not blinds (shop_baseline.tsv, entry 24)."""
    buy_bar: float = 0.01          # value per dollar a buy (or a Buffoon pack's expected pick) must clear
    swap_margin: float = 0.3       # offered value (board without the weakest) minus the weakest's value
    econ_discount: float = 0.5     # stage 2: projected dollars x (mean value per dollar of offers so far) x this


THRESHOLDS = Thresholds()
# Stage 2 (C2, D2, E2), set on the stage 2 pilot by the pre-registered rule (shop_baseline.tsv): economy
# discount 1.0 (largest with purchases in band), swap margin 0.5 (smallest bringing swaps to <= 0.10 per visit).
THRESHOLDS_STAGE2 = Thresholds(swap_margin=0.5, econ_discount=1.0)
# C2s: fixed by pre-registration (not tuned): stage 1's swap margin, no economy term.
THRESHOLDS_C2S = Thresholds(swap_margin=0.3, econ_discount=0.0)
ARM_THRESHOLDS = {"C": THRESHOLDS, "C3": THRESHOLDS, "D": THRESHOLDS, "C2": THRESHOLDS_STAGE2, "D2": THRESHOLDS_STAGE2,
                  "E2": THRESHOLDS_STAGE2, "C2s": THRESHOLDS_C2S}
MIN_SEEN, SEEN_CAP, PACK_DRAWS = 4, 12, 2000   # Buffoon pack estimate: offers needed, offers used, Monte Carlo draws


def reserve(ante: int, visit: int, schedule: str = "rising") -> int:
    """Dollars to keep after a purchase: rising over Ante 1-2's shop visits ("rising") or nothing
    before Ante 3 ("late", arm E2); $25 from Ante 3 either way."""
    if ante >= 3:
        return 25
    return min(4 * visit, 20) if schedule == "rising" else 0


# --------------------------------------------------------------------------- valuation

def _copy(obj):
    return pickle.loads(pickle.dumps(obj, protocol=pickle.HIGHEST_PROTOCOL))


def _passives(raw: dict[str, Any], card, add: bool) -> tuple[int, dict]:
    """(hand size, probabilities) after adding or removing `card`, by running jackdaw's own
    add_to_deck / remove_from_deck on a copy of it against a scratch dict."""
    scratch = {"hand_size": int(raw.get("hand_size", 8)), "probabilities": dict(raw.get("probabilities") or {"normal": 1}),
               "round_resets": _copy(raw.get("round_resets", {})), "current_round": _copy(raw.get("current_round", {})),
               "bankrupt_at": raw.get("bankrupt_at", 0), "joker_slots": raw.get("joker_slots", 5),
               "consumable_slots": raw.get("consumable_slots", 2), "interest_amount": raw.get("interest_amount", 1)}
    c = _copy(card)
    try:
        (c.add_to_deck if add else c.remove_from_deck)(scratch)
    except Exception:  # noqa: BLE001 (a passive needing more state than the scratch has: value it without the passive)
        return int(raw.get("hand_size", 8)), dict(raw.get("probabilities") or {"normal": 1})
    return int(scratch["hand_size"]), scratch["probabilities"]


def boss_target(raw: dict[str, Any]) -> float:
    from jackdaw.engine.blind import Blind
    rr = raw["round_resets"]
    blind = Blind.create(rr["blind_choices"]["Boss"], rr["ante"], scaling=raw.get("modifiers", {}).get("scaling", 1),
                         ante_scaling=raw["starting_params"].get("ante_scaling", 1.0))
    return float(blind.chips)


class Valuation:
    """Joker / Planet values for one shop visit. Every board is scored on the same sampled hands
    with the same NOPEEK rng seeds, so with/without differences carry no sampling noise of their own.

    `pool` (a hand_pool.HandPool, per process; None = serial) scores the hands of stage 1 boards in
    helper processes with the same seeds, so values are bit-identical (the training wrapper uses it)."""

    pool = None
    _tokens = iter(range(1, 1 << 62))

    def __init__(self, raw: dict[str, Any], seed: int, n_hands: int = N_HANDS, stage: int = 1) -> None:
        from jackdaw.engine.blind import Blind
        self.raw = raw
        rr = raw["round_resets"]
        self.target = boss_target(raw)
        self.blind = Blind.create("bl_small", rr["ante"], scaling=raw.get("modifiers", {}).get("scaling", 1),
                                  ante_scaling=raw["starting_params"].get("ante_scaling", 1.0))
        cards = _copy(list(raw.get("deck", [])) + list(raw.get("hand", [])) + list(raw.get("discard_pile", [])))
        for c in cards:
            c.debuff = False
            if getattr(c, "facing", "front") == "back":
                c.facing = "front"
        self.cards = cards
        rng = np.random.default_rng(seed)
        self.max_size = min(len(cards), int(raw.get("hand_size", 8)) + 6)
        self.stage = stage
        if stage == 1:
            self.draws = [rng.permutation(len(cards))[:self.max_size] for _ in range(n_hands)]
        else:                                          # a sequence of hands per sample, each dealt from the full pool
            self.draws = [[rng.permutation(len(cards))[:self.max_size] for _ in range(SEQ_ROUNDS * SEQ_HANDS)] for _ in range(n_hands)]
        self.seed_base = (seed % 1_000_000) * 1000
        self.exchange = 0.0                            # stage 2: value per projected dollar (set by the controller)
        self._boards: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        self._keep: list = []                          # keeps keyed objects alive, so id() is never reused
        self.n_boards = 0
        self.seconds = 0.0
        self._token, self._cards_blob = next(Valuation._tokens), None

    def _view(self, jokers: list, levels, hand_size: int, probs: dict) -> dict[str, Any]:
        gs = pure_score.scoring_view(self.raw)
        rr = self.raw["round_resets"]
        gs.update(jokers=list(jokers), blind=self.blind, hand_levels=levels, hand_size=hand_size, probabilities=probs,
                  hands_left=max(0, int(rr.get("hands", 4)) - 1), current_round_hands_played=0,
                  discards_left=int(rr.get("discards", 3)), discards_used=0, chips=0)
        return gs

    def board(self, jokers: list, levels=None, hand_size: int | None = None, probs: dict | None = None) -> np.ndarray:
        """Best structural-combo score per sample with this board: per hand (stage 1) or the mean
        over a sequence (stage 2)."""
        return self._eval(jokers, levels, hand_size, probs)[0]

    def _key(self, jokers: list, levels, hand_size: int | None, probs: dict | None) -> tuple:
        levels = self.raw.get("hand_levels") if levels is None else levels
        hand_size = int(self.raw.get("hand_size", 8)) if hand_size is None else hand_size
        probs = dict(self.raw.get("probabilities") or {"normal": 1}) if probs is None else probs
        key = (tuple(id(j) for j in jokers), tuple(levels.get(ht) for ht in HAND_TYPES), hand_size, tuple(sorted(probs.items())))
        return key, levels, hand_size, probs

    def _eval(self, jokers: list, levels=None, hand_size: int | None = None, probs: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
        """(scores, dollars) per sample for this board (cached); dollars are 0 in stage 1."""
        key, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
        if key in self._boards:
            return self._boards[key]
        if self.pool is not None and self.stage == 1:
            self.prefetch([(jokers, levels, hand_size, probs)])
            return self._boards[key]
        self._keep.append(list(jokers))
        t0 = time.perf_counter()
        size = max(1, min(hand_size, self.max_size))
        gs = self._view(jokers, levels, size, probs)
        dollars = np.zeros(len(self.draws))
        if self.stage == 1:
            prev = pure_score.set_rng_mode("independent", self.seed_base)
            try:
                best = np.empty(len(self.draws))
                for k, draw in enumerate(self.draws):
                    hand = [self.cards[i] for i in draw[:size]]
                    gs["hand"] = hand
                    scorer = pure_score.Scorer(gs, hand)
                    best[k] = max(scorer.total(c) for c in structural_combos(hand))
            finally:
                pure_score.set_rng_mode(prev)
        else:
            best = self._sequences(gs, dollars)
        self._boards[key] = (best, dollars)
        self.n_boards += 1
        self.seconds += time.perf_counter() - t0
        return self._boards[key]

    def prefetch(self, specs: list[tuple]) -> None:
        """Pool only (stage 1): score every board in `specs` (jokers, levels, hand_size, probs) not yet
        cached as one batch over the helpers. Each value is what the serial loop computes for that
        board; the controller prefetches only boards it is about to request, so counts match too."""
        if self.pool is None or self.stage != 1:
            return
        todo, keys = [], []
        for jokers, levels, hand_size, probs in specs:
            key, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
            if key in self._boards or key in keys:
                continue
            keys.append(key)
            todo.append((list(jokers), levels, hand_size, probs))
        if not todo:
            return
        import hand_pool
        t0 = time.perf_counter()
        n = len(self.draws)
        if self._cards_blob is None:
            self._cards_blob = pickle.dumps((self.cards, self.draws), protocol=5)
        boards = []
        for jokers, levels, hand_size, probs in todo:
            self._keep.append(jokers)
            size = max(1, min(hand_size, self.max_size))
            gs = self._view(jokers, levels, size, probs)
            boards.append((pickle.dumps({k: v for k, v in gs.items() if k not in hand_pool.BIG}, protocol=5), size, self.seed_base))
        for key, vals in zip(keys, self.pool.eval_boards(self._token, self._cards_blob, boards, n)):
            best = np.empty(n)
            best[:] = vals
            self._boards[key] = (best, np.zeros(n))
            self.n_boards += 1
        self.seconds += time.perf_counter() - t0

    def _sequences(self, gs: dict[str, Any], dollars: np.ndarray) -> np.ndarray:
        """Stage 2: per sample, play SEQ_ROUNDS rounds of SEQ_HANDS hands on one kept board
        (pure_score.BoardSequence) with jackdaw's round-end step between rounds; mean score per hand."""
        hands_per_round = int(self.raw["round_resets"].get("hands", 4))
        discards = int(self.raw["round_resets"].get("discards", 3))
        out = np.empty(len(self.draws))
        for k, seq_draws in enumerate(self.draws):
            seq = pure_score.BoardSequence(gs, self.cards, seed=self.seed_base + k)
            total = 0.0
            for r in range(SEQ_ROUNDS):
                for h in range(SEQ_HANDS):
                    size = max(1, min(seq.state["hand_size"], self.max_size))
                    idx = list(seq_draws[r * SEQ_HANDS + h][:size])
                    hand = [seq.cards[i] for i in idx]
                    total += float(seq.play(idx, structural_combos(hand), hands_left=max(0, hands_per_round - 1 - h)).total)
                seq.end_round(hands_left=max(0, hands_per_round - SEQ_HANDS), discards_left=discards)
            out[k] = total / (SEQ_ROUNDS * SEQ_HANDS)
            dollars[k] = seq.dollars
        return out

    def parts(self, with_: tuple, without: tuple) -> tuple[float, float]:
        """(score gain per hand / boss target, projected dollar gain over the sequence)."""
        return (float(np.mean(with_[0] - without[0])) / max(1.0, self.target), float(np.mean(with_[1] - without[1])))

    def _gain(self, with_: tuple, without: tuple) -> float:
        score, dollars = self.parts(with_, without)
        return score + self.exchange * dollars

    def add_parts(self, card, jokers: list | None = None) -> tuple[float, float]:
        jokers = list(self.raw.get("jokers") or []) if jokers is None else jokers
        size, probs = _passives({**self.raw, "hand_size": self._size_of(jokers)}, card, add=True)
        return self.parts(self._eval(jokers + [card], hand_size=size, probs=probs), self._eval(jokers, hand_size=self._size_of(jokers)))

    def add(self, card, jokers: list | None = None) -> float:
        """Value of adding `card` to `jokers` (default: the held board): score part, plus in
        stage 2 the projected dollars times the exchange rate."""
        score, dollars = self.add_parts(card, jokers)
        return score + self.exchange * dollars

    def _size_of(self, jokers: list) -> int:
        """Hand size of a sub-board of the held jokers: the live size minus removed jokers' passives."""
        size = int(self.raw.get("hand_size", 8))
        held = list(self.raw.get("jokers") or [])
        for j in held:
            if all(j is not x for x in jokers):
                size, _ = _passives({**self.raw, "hand_size": size}, j, add=False)
        return size

    def without(self, i: int) -> list:
        held = list(self.raw.get("jokers") or [])
        return held[:i] + held[i + 1:]

    def remove(self, i: int) -> float:
        """What the board loses if held joker `i` is sold."""
        held = list(self.raw.get("jokers") or [])
        rest = self.without(i)
        return self._gain(self._eval(held), self._eval(rest, hand_size=self._size_of(rest)))

    def swap(self, i: int, card) -> float:
        """Value of `card` on the board without held joker `i`."""
        return self.add(card, self.without(i))

    def crosses(self, card, jokers: list | None = None) -> bool:
        """Crossing test for the exception: the held board's expected round (mean best hand x
        hands per round) misses the next boss target, and `jokers` (default: held) + `card` reaches it."""
        held = list(self.raw.get("jokers") or [])
        jokers = held if jokers is None else jokers
        hands = int(self.raw["round_resets"].get("hands", 4))
        size, probs = _passives({**self.raw, "hand_size": self._size_of(jokers)}, card, add=True)
        before = float(np.mean(self.board(held))) * hands
        after = float(np.mean(self.board(jokers + [card], hand_size=size, probs=probs))) * hands
        return before < self.target <= after

    def planet(self, hand_type: str) -> float:
        held = list(self.raw.get("jokers") or [])
        levels = _copy(self.raw.get("hand_levels"))
        levels.level_up(hand_type)
        return self._gain(self._eval(held, levels=levels), self._eval(held))


# --------------------------------------------------------------------------- controller

def _set(card) -> str:
    return str((getattr(card, "ability", None) or {}).get("set", ""))


def _is_negative(card) -> bool:
    return bool(isinstance(getattr(card, "edition", None), dict) and card.edition.get("negative"))


@dataclass
class VisitStats:
    ante: int
    dollars_in: int
    reserve: int
    joker_buys: int = 0
    planet_buys: int = 0
    pack_picks: int = 0
    packs_opened: int = 0
    swaps: int = 0
    exceptions: int = 0
    pack_estimates: int = 0                # Buffoon packs judged by the expected-pick estimate
    packs_declined: int = 0                # ... and not opened because the estimate missed the bar
    rerolls: int = 0
    reroll_spend: int = 0
    valuations: int = 0
    valuation_seconds: float = 0.0
    decision_seconds: float = 0.0
    decisions: int = 0
    best_vpd: float = float("nan")         # best joker value per dollar on first offer (pilot: threshold firing rates)
    best_swap_delta: float = float("nan")
    best_value: float = float("nan")
    econ_buys: int = 0                     # stage 2: joker buys whose dollar part outweighs their score part


class ShopController:
    """Tracks shop visits for every arm; masks (B) or decides (C, D) in the shop phases."""

    def __init__(self, arm: str, thresholds: Thresholds | None = None) -> None:
        # default: the arm's own frozen thresholds (a replay with stage 1's would play different games)
        self.arm, self.th = arm, ARM_THRESHOLDS.get(arm, THRESHOLDS) if thresholds is None else thresholds
        self.scripted, self.money = ARMS[arm]["scripted"], ARMS[arm]["money"]
        self.stage, self.schedule = ARMS[arm].get("stage", 1), ARMS[arm].get("schedule", "rising")
        self.deck = ARMS[arm].get("deck", False)    # C3: Arcana packs (rule 4b) and Tarot picks inside them
        self._offer_vpd: dict[int, float] = {}  # stage 2 exchange rate: score value per dollar of each joker offered
        self.episode_seed = 0
        self.visits: list[VisitStats] = []
        self.interest: list[int] = []
        self._last_phase = None
        self._val: Valuation | None = None
        self._val_key = None
        self._pending: tuple | None = None
        self._seen: list = []                  # jokers offered in this run's shops (pack estimate)

    def start(self, seed: int) -> None:
        self.__init__(self.arm, self.th)
        self.episode_seed = seed

    # ---- bookkeeping, every arm
    def observe(self, raw: dict[str, Any], phase: str) -> None:
        if phase == "shop" and self._last_phase not in SHOP_PHASES:
            ante = int(raw["round_resets"]["ante"])
            self.visits.append(VisitStats(ante=ante, dollars_in=int(raw.get("dollars", 0)),
                                          reserve=reserve(ante, len(self.visits), self.schedule) if self.money else 0))
            self._val, self._pending = None, None
        if phase == "pack_opening" and self._last_phase not in SHOP_PHASES:
            self._pending, self._val = None, None    # a pack from a tag, outside the shop: value at this ante
        self._last_phase = phase

    def record_action(self, raw: dict[str, Any], phase: str, fa, rule: str = "") -> None:
        t = int(fa.action_type)
        if t == 4:                                       # CashOut: this round's interest
            re = raw.get("round_earnings")
            self.interest.append(int(getattr(re, "interest", 0) or 0) if re is not None else 0)
        if phase not in SHOP_PHASES or not self.visits:
            return
        v = self.visits[-1]
        if t == REROLL:
            cr = raw.get("current_round", {})
            v.rerolls += 1
            v.reroll_spend += 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
        elif t == BUY and fa.entity_target is not None:
            card = raw["shop_cards"][fa.entity_target]
            if _set(card) == "Joker":
                v.joker_buys += 1
            elif _set(card) == "Planet":
                v.planet_buys += 1
        elif t == PICK and fa.entity_target is not None and _set(raw["pack_cards"][fa.entity_target]) == "Joker":
            v.pack_picks += 1
        elif t == OPEN:
            v.packs_opened += 1
        if rule == "tarot_pick":                         # C3: the deck changed; value the board afresh
            self._val, self._deck_key = None, None
        if rule == "exception":
            v.exceptions += 1
        if rule == "swap_sell":
            v.swaps += 1

    def reserve_now(self) -> int:
        return self.visits[-1].reserve if (self.money and self.visits) else 0

    def rerolled(self) -> bool:
        return bool(self.visits) and self.visits[-1].rerolls >= 1

    # ---- arm B: run07's shop under the money rules
    def restrict(self, raw: dict[str, Any], phase: str, mask: np.ndarray, table: list) -> np.ndarray:
        if self.scripted or not self.money or phase != "shop":
            return mask
        from jackdaw.engine.economy import spendable_dollars
        spend, res = spendable_dollars(raw), self.reserve_now()
        cr = raw.get("current_round", {})
        out = mask.copy()
        for i, fa in enumerate(table):
            if not out[i]:
                continue
            t = int(fa.action_type)
            if t in COSTED and fa.entity_target is not None:
                cost = int(raw[COSTED[t]][fa.entity_target].cost)
                if cost > 0 and spend - cost < res:
                    out[i] = False
            elif t == REROLL:
                cost = 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
                if self.rerolled() or (cost > 0 and spend - cost < res):
                    out[i] = False
        return out

    # ---- arms C, D: the scripted shop
    def _valuation(self, raw: dict[str, Any]) -> Valuation:
        key = (len(self.visits), len(raw.get("deck", [])) + len(raw.get("hand", [])) + len(raw.get("discard_pile", [])))
        if self._val is None or self._val_key != key:
            self._val = Valuation(raw, seed=self.episode_seed * 100 + len(self.visits), stage=self.stage)
            self._val_key = key
        self._val.raw = raw
        if self.stage == 2:                             # value of a dollar: what this run's offers bought per dollar
            rates = list(self._offer_vpd.values())
            self._val.exchange = (float(np.mean(rates)) if rates else 0.0) * self.th.econ_discount
        return self._val

    def act(self, raw: dict[str, Any], phase: str, mask: np.ndarray, table: list) -> tuple[int, str] | None:
        """(action index, rule) for the shop phases, or None to let the model act."""
        if not self.scripted or phase not in SHOP_PHASES:
            return None
        t0 = time.perf_counter()
        before = self._val, (self._val.n_boards, self._val.seconds) if self._val else (0, 0.0)
        out = self._decide(raw, phase, mask, table)
        if self.visits:
            v = self.visits[-1]
            if self._val is not None:
                n0, s0 = before[1] if self._val is before[0] else (0, 0.0)
                v.valuations += self._val.n_boards - n0
                v.valuation_seconds += self._val.seconds - s0
            v.decisions += 1
            v.decision_seconds += time.perf_counter() - t0
        return out

    def _decide(self, raw: dict[str, Any], phase: str, mask: np.ndarray, table: list) -> tuple[int, str]:
        from jackdaw.engine.economy import spendable_dollars
        legal: dict[tuple[int, int | None], int] = {}
        for i, fa in enumerate(table):
            if mask[i]:
                legal.setdefault((int(fa.action_type), fa.entity_target), i)
        if self.deck:                                   # C3: Tarot picks carry their card targets
            self._pick_index = {(fa.entity_target, tuple(sorted(fa.card_target))): i for i, fa in enumerate(table)
                                if mask[i] and int(fa.action_type) == PICK and getattr(fa, "card_target", None)}

        def first(t: int) -> int | None:
            return next((i for (tt, _), i in legal.items() if tt == t), None)

        # 1. pending step
        if self._pending is not None:
            kind, obj, rule = self._pending
            self._pending = None
            pool = raw.get("pack_cards" if kind == "pick" else "consumables" if kind == "use" else "shop_cards") or []
            idx = next((k for k, c in enumerate(pool) if c is obj), None)
            t = {"buy": BUY, "pick": PICK, "use": USE}[kind]
            if idx is not None and (t, idx) in legal:
                if kind == "buy" and _set(obj) == "Planet":
                    self._pending = ("use", obj, "planet_use")
                return legal[(t, idx)], rule
        spend, res = spendable_dollars(raw), self.reserve_now()
        jokers = list(raw.get("jokers") or [])
        visit = self.visits[-1] if self.visits else None
        if phase == "pack_opening":
            return self._decide_pack(raw, legal, first, jokers)

        val = self._valuation(raw)
        if val.pool is not None and val.stage == 1:     # pool: send the boards add_parts is about to request as one batch
            specs = []
            for k, c in enumerate(raw.get("shop_cards") or []):
                if _set(c) == "Joker" and (BUY, k) in legal:
                    size, probs = _passives({**raw, "hand_size": val._size_of(jokers)}, c, add=True)
                    specs += [(jokers + [c], None, size, probs), (jokers, None, val._size_of(jokers), None)]
            val.prefetch(specs)
        options = []                                    # (value per dollar, value, index, rule, card)
        mp = raw["hand_levels"].most_played()
        held_ht = str(getattr(mp, "value", mp))          # the hand type this run has played most
        swap_offers = []
        for k, c in enumerate(raw.get("shop_cards") or []):
            cost = int(c.cost)
            if _set(c) == "Joker":
                if all(c is not x for x in self._seen):
                    self._seen.append(c)
                if (BUY, k) in legal:
                    score_part, dollar_part = val.add_parts(c)
                    v = score_part + val.exchange * dollar_part
                    vpd = v / max(cost, 1)
                    if self.stage == 2 and id(c) not in self._offer_vpd:
                        self._offer_vpd[id(c)] = max(0.0, score_part) / max(cost, 1)
                    if visit is not None:
                        visit.best_vpd = vpd if math.isnan(visit.best_vpd) else max(vpd, visit.best_vpd)
                        visit.best_value = v if math.isnan(visit.best_value) else max(v, visit.best_value)
                    if vpd >= self.th.buy_bar:
                        if spend - cost >= res:
                            options.append((vpd, v, legal[(BUY, k)], "buy", c))
                        elif cost <= spend and val.crosses(c):
                            options.append((vpd, v, legal[(BUY, k)], "exception", c))
                elif len(jokers) >= int(raw.get("joker_slots", 5)) and not _is_negative(c):
                    swap_offers.append(c)
            elif _set(c) == "Planet" and (BUY, k) in legal:
                ht = str(((c.ability or {}).get("consumeable") or {}).get("hand_type", ""))
                if ht == held_ht:
                    v = val.planet(ht)
                    vpd = v / max(cost, 1)
                    if vpd >= self.th.buy_bar and spend - cost >= res:
                        options.append((vpd, v, legal[(BUY, k)], "planet", c))
        if options:
            vpd, v, idx, rule, card = max(options, key=lambda o: (o[0], o[1]))
            if self.stage == 2 and _set(card) == "Joker" and visit is not None:
                score_part, dollar_part = val.add_parts(card)
                visit.econ_buys += int(val.exchange * dollar_part > score_part)
            if _set(card) == "Planet":
                self._pending = ("use", card, "planet_use")
            return idx, rule
        # 3. swap: slots full, sell the weakest for a clearly better offer
        if swap_offers:
            sellable = [i for i in range(len(jokers)) if (SELL_JOKER, i) in legal]
            if sellable:
                if val.pool is not None and val.stage == 1:  # pool: the remove boards, then the swap boards, as batches
                    val.prefetch([(jokers, None, None, None)] + [(val.without(i), None, val._size_of(val.without(i)), None) for i in sellable])
                    rest = val.without(min(sellable, key=lambda i: val.remove(i)))
                    val.prefetch([(rest + [c], None, *_passives({**raw, "hand_size": val._size_of(rest)}, c, add=True)) for c in swap_offers])
                weak = min(sellable, key=lambda i: val.remove(i))
                w = val.remove(weak)
                sell_value = int(getattr(jokers[weak], "sell_cost", 0) or 0)
                best = None
                for c in swap_offers:
                    s = val.swap(weak, c)
                    delta = s - w
                    if visit is not None and (math.isnan(visit.best_swap_delta) or delta > visit.best_swap_delta):
                        visit.best_swap_delta = delta
                    cost = int(c.cost)
                    ok_money = spend + sell_value - cost >= res or (cost <= spend + sell_value and val.crosses(c, val.without(weak)))
                    if delta >= self.th.swap_margin and ok_money and (best is None or delta > best[0]):
                        best = (delta, c, "swap_buy" if spend + sell_value - cost >= res else "exception")
                if best is not None:
                    self._pending = ("buy", best[1], best[2])
                    return legal[(SELL_JOKER, weak)], "swap_sell"
        # 4. Buffoon pack with a free slot, if its expected pick is worth the price
        free = int(raw.get("joker_slots", 5)) - len(jokers)
        if free > 0:
            for k, b in enumerate(raw.get("shop_boosters") or []):
                key = str(getattr(b, "center_key", ""))
                if key.startswith("p_buffoon") and (OPEN, k) in legal and spend - int(b.cost) >= res:
                    est = self._pack_estimate(val, key, jokers, free)
                    if est is not None:
                        visit.pack_estimates += 1
                        if est / max(int(b.cost), 1) < self.th.buy_bar:
                            visit.packs_declined += 1
                            continue
                    return legal[(OPEN, k)], "pack"
        # 4b. C3: an Arcana pack if its expected pick (deck_value.arcana_estimate, no peeking) is worth the price
        if self.deck:
            for k, b in enumerate(raw.get("shop_boosters") or []):
                key = str(getattr(b, "center_key", ""))
                if key.startswith("p_arcana") and (OPEN, k) in legal and spend - int(b.cost) >= res:
                    if self._deck_valuation(raw, val).arcana_estimate(key) / max(int(b.cost), 1) >= self.th.buy_bar:
                        return legal[(OPEN, k)], "arcana"
        # 5. one reroll above the reserve
        r = first(REROLL)
        if r is not None and not self.rerolled():
            cr = raw.get("current_round", {})
            cost = 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))
            if spend - cost >= res:
                return r, "reroll"
        return first(NEXT_ROUND), "leave"

    def _pack_estimate(self, val: Valuation, key: str, jokers: list, free: int) -> float | None:
        """Expected value of a Buffoon pack's pick(s): the jokers offered so far this run, valued
        on the current board, stand in for the pack's contents (same pool). None: too few seen."""
        from jackdaw.engine.data.prototypes import BOOSTERS
        seen = [c for c in self._seen if all(c is not j for j in jokers)][-SEEN_CAP:]
        if len(seen) < MIN_SEEN:
            return None
        cfg = BOOSTERS[key].config
        extra, choose = int(cfg.get("extra", 2)), min(int(cfg.get("choose", 1)), free)
        values = np.maximum([val.add(c) for c in seen], 0.0)
        rng = np.random.default_rng(self.episode_seed * 100 + len(self.visits))
        draws = np.sort(rng.choice(values, size=(PACK_DRAWS, extra)), axis=1)[:, ::-1]
        return float(draws[:, :choose].sum(axis=1).mean())

    def _deck_valuation(self, raw: dict[str, Any], val: Valuation):
        """C3: deck-change values on this visit's board (cached with C's valuation; deck_value.DeckValuation)."""
        import deck_value
        key = (id(val), len(raw.get("deck", [])), len(raw.get("hand", [])), tuple(id(j) for j in raw.get("jokers") or []))
        if getattr(self, "_deck_key", None) != key:
            self._deck_val = deck_value.DeckValuation(val, raw, seed=self.episode_seed * 100 + len(self.visits))
            self._deck_key = key
        return self._deck_val

    def _decide_tarot(self, raw, legal, first) -> tuple[int, str]:
        """C3 inside an Arcana pack: the Tarot and target with the best deck value above 0 (the price is sunk)."""
        import deck_value
        val = Valuation(raw, seed=self.episode_seed * 100 + len(self.visits), stage=self.stage)
        dv = deck_value.DeckValuation(val, raw, seed=self.episode_seed * 100 + len(self.visits))
        n_deck = len(raw.get("deck", []))
        hand = list(range(len(raw.get("hand") or [])))
        rng = np.random.default_rng(self.episode_seed * 100 + len(self.visits))
        best = None
        for k, c in enumerate(raw.get("pack_cards") or []):
            if _set(c) != "Tarot":
                continue
            size, needs = deck_value.target_size(c)
            if not needs:
                continue
            for tgt in dv.candidates([n_deck + i for i in hand], size, rng):
                hand_t = tuple(sorted(i - n_deck for i in tgt))
                idx = self._pick_index.get((k, hand_t))
                if idx is None:
                    continue
                v = dv.value(lambda pool, t=tgt, c=c: deck_value.apply_tarot(c, pool, t, raw), tuple(tgt))
                if v is not None and v > 0 and (best is None or v > best[0]):
                    best = (v, idx)
        if best is not None:
            return best[1], "tarot_pick"
        return first(SKIP_PACK), "skip_pack"

    def _decide_pack(self, raw, legal, first, jokers) -> tuple[int, str]:
        pack = raw.get("pack_cards") or []
        if self.deck and any(_set(c) == "Tarot" for c in pack):
            return self._decide_tarot(raw, legal, first)
        if not any(_set(c) == "Joker" for c in pack):
            return first(SKIP_PACK), "skip_pack"
        val = self._valuation(raw)
        best = None                                     # the price is sunk: any joker that helps, if a slot is free
        for k, c in enumerate(pack):
            if _set(c) == "Joker" and (PICK, k) in legal:
                v = val.add(c)
                if v > 0 and (best is None or v > best[0]):
                    best = (v, legal[(PICK, k)])
        if best is not None:
            return best[1], "pick"
        sellable = [i for i in range(len(jokers)) if (SELL_JOKER, i) in legal]
        offers = [c for c in pack if _set(c) == "Joker" and len(jokers) >= int(raw.get("joker_slots", 5))]
        if sellable and offers:
            weak = min(sellable, key=lambda i: val.remove(i))
            w = val.remove(weak)
            scored = [(val.swap(weak, c) - w, c) for c in offers]
            delta, c = max(scored, key=lambda s: s[0])
            if delta >= self.th.swap_margin:
                self._pending = ("pick", c, "swap_pick")
                return legal[(SELL_JOKER, weak)], "swap_sell"
        return first(SKIP_PACK), "skip_pack"


# --------------------------------------------------------------------------- driver

SCORE_CHECK = ("checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained")


def play_seed(env, model, ctrl: ShopController, seed: int, events: list | None = None) -> dict:
    """One panel game: the controller acts in the shop phases (C, D) or restricts the model's mask
    (B); the model acts everywhere else. Returns the run's row."""
    obs, info = env.reset(seed=seed)
    ctrl.start(seed)
    pol = getattr(model, "policy", None)                     # shop01c: count the greedy decisions the sell rule changed
    ruled = getattr(pol, "sell_rule", None)
    changed0 = getattr(pol, "sell_rule_changed", 0)
    done, steps, masked_taken = False, 0, 0
    hand_decisions, hand_over_8 = 0, 0      # slot01: the model's hand decisions, and those where the slot head is off
    cards_over_8, table_full = 0, 0          # slot01 residuals the head cannot see: 9+ cards under a setting of 8; a table at the cap (cut)
    deck_stats = {"steel_played": 0, "steel_held": 0, "first_arcana_visit": None}   # C3 readouts 8 and 10 (C3 rows only)
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask = env.action_masks()
        table = env.action_table
        decision = ctrl.act(raw, phase, mask, table)
        if decision is not None:
            a, rule = decision
            assert mask[a], f"scripted shop chose an illegal action {table[a]} at seed {seed}"
        else:
            rule = ""
            m = ctrl.restrict(raw, phase, mask, table)
            a = int(model.predict(obs, action_masks=m, deterministic=True)[0])
            masked_taken += int(not m[a])
            if phase == "selecting_hand":
                hand_decisions += 1
                hand_over_8 += int(round(float(obs["global"][15]) * 15) > 8)
                cards_over_8 += int(round(float(obs["global"][15]) * 15) <= 8 and len(raw.get("hand") or []) > 8)
                table_full += int(len(table) >= len(mask))
        fa = table[int(a)] if int(a) < len(table) else None
        if getattr(ctrl, "deck", False) and fa is not None:
            if decision is None and phase == "selecting_hand" and int(fa.action_type) == 0 and fa.card_target:
                hand = raw.get("hand") or []
                steel = [i for i, c in enumerate(hand) if getattr(c, "center_key", "") == "m_steel"]
                deck_stats["steel_played"] += sum(1 for i in steel if i in fa.card_target)
                deck_stats["steel_held"] += sum(1 for i in steel if i not in fa.card_target)
            if rule == "arcana" and deck_stats["first_arcana_visit"] is None:
                deck_stats["first_arcana_visit"] = len(ctrl.visits)
        if fa is not None:
            if events is not None and phase in SHOP_PHASES:
                events.append(_event(raw, phase, fa, seed, rule))
            ctrl.record_action(raw, phase, fa, rule)
        obs, _, term, trunc, info = env.step(int(a))
        steps += 1
        done = term or trunc
    jokers = [item(j)[0] for j in env.raw_state.get("jokers") or []]
    extra = {"sell_rule_changed": pol.sell_rule_changed - changed0} if ruled else {}
    if getattr(ctrl, "deck", False):                     # C3 readout 7: enhanced cards in the pool at game end
        end = env.raw_state
        pool = list(end.get("deck") or []) + list(end.get("hand") or []) + list(end.get("discard_pile") or [])
        enh = Counter(str(getattr(c, "center_key", "")) for c in pool if str(getattr(c, "center_key", "c_base")) != "c_base")
        extra = {"pool_size_at_end": len(pool), "enhanced_at_end": sum(enh.values()),
                 "enhancements_at_end": " ".join(f"{k}:{v}" for k, v in sorted(enh.items())), **deck_stats}
    return {"seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
            "won": int(bool(info.get("run/won", False))), "steps": steps, "dead_end": int("run/dead_end" in info),
            "masked_taken": masked_taken, "hand_decisions": hand_decisions, "hand_size_over_8": hand_over_8, "hand_cards_over_8": cards_over_8, "hand_table_full": table_full, "jokers_at_end": " ".join(jokers), "n_jokers_at_end": len(jokers),
            "shop_visits": len(ctrl.visits), "dollars_at_shops": " ".join(str(v.dollars_in) for v in ctrl.visits),
            "interest": " ".join(map(str, ctrl.interest)),
            # HandSummaryWrapper's honest score check over the game (evaluate.run_panel's counts, entry 22)
            **{f"score_{k}": int(info.get(f"score/{k}", 0)) for k in SCORE_CHECK},
            "visits": [asdict(v) for v in ctrl.visits], **extra}


def _event(raw, phase, fa, seed, rule) -> dict:
    from jackdaw.env import ActionType
    name = ActionType(fa.action_type).name
    key, kind, cost = "", "", ""
    lst = TARGET_LIST.get(name)
    if lst is not None and fa.entity_target is not None:
        pool = raw.get(lst) or []
        if fa.entity_target < len(pool):
            key, kind = item(pool[fa.entity_target])
            cost = getattr(pool[fa.entity_target], "cost", "")
    if name == "Reroll":
        cr = raw.get("current_round", {})
        cost = 0 if cr.get("free_rerolls", 0) > 0 else cr.get("reroll_cost", 5)
    return {"seed": seed, "ante": int(raw.get("round_resets", {}).get("ante", 0) or 0), "phase": phase, "action": name,
            "key": key, "set": kind, "cost": cost, "dollars": int(raw.get("dollars", 0)), "rule": rule}


def run_job(job: tuple, ckpt: str | None = None, tag: str = "") -> dict:
    """One (model, arm) over a seed range, in order, on a fresh env (reevaluate.py's pattern).
    With `ckpt` (a directory), each finished game is appended to <ckpt>/<agent>_<arm>.jsonl and a
    restarted job skips the seeds already there: every game is seeded by its own panel seed, so a
    resumed job gives the same rows (tests/test_scripted_shop.py checks it)."""
    agent, model_path, arm, n_seeds, offset, th = job
    from sb3_contrib import MaskablePPO
    done: dict[int, dict] = {}
    path = None
    if ckpt:
        path = Path(ckpt) / f"{agent}_{arm}{tag}.jsonl"   # tag: a seed chunk's own file (--chunks)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            for line in open(path):
                if line.strip():
                    d = json.loads(line)
                    if d.get("thresholds") == th:          # a checkpoint from other thresholds is never reused
                        done[d["row"]["seed"]] = d
    model = MaskablePPO.load(str(ROOT / model_path), device="cpu")
    env = make_env(honest_menu=True, **recipe_flags(agent))
    ctrl = ShopController(arm, Thresholds(**th))
    rows, events = [], []
    t0 = time.perf_counter()
    seconds = sum(d.get("seconds", 0.0) for d in done.values())
    for k in range(n_seeds):
        seed = offset + k
        if seed in done:
            rows.append(done[seed]["row"])
            events += done[seed]["events"]
            continue
        t1, ev = time.perf_counter(), []
        rows.append(play_seed(env, model, ctrl, seed, ev))
        events += ev
        if path is not None:
            with open(path, "a") as f:
                f.write(json.dumps({"thresholds": th, "row": rows[-1], "events": ev, "seconds": time.perf_counter() - t1}) + "\n")
    return {"agent": agent, "arm": arm, "model": model_path, "rows": rows, "events": events, "seconds": seconds + time.perf_counter() - t0}


def _run_job_ckpt(args: tuple) -> dict:
    return run_job(*args)


def chunk_jobs(jobs: list[tuple], chunks: int) -> list[tuple[tuple, str]]:
    """(job, tag) pairs: each (agent, model, arm, n, offset, th) job split into `chunks` contiguous seed ranges (sizes
    differ by at most one, larger first); chunks=1 gives the job unchanged with tag "" (the existing checkpoint names)."""
    out = []
    for agent, path, arm, n, offset, th in jobs:
        k = max(1, min(chunks, n))
        if k == 1:
            out.append(((agent, path, arm, n, offset, th), ""))
            continue
        start = 0
        for c in range(k):
            size = n // k + (1 if c < n % k else 0)
            out.append(((agent, path, arm, size, offset + start, th), f"_part{c}of{k}"))
            start += size
    return out


def merge_chunks(results: list[dict]) -> list[dict]:
    """Merge chunk results back into one result per (agent, arm), rows and events in seed order, seconds summed."""
    merged: dict[tuple[str, str], dict] = {}
    for r in results:
        key = (r["agent"], r["arm"])
        if key not in merged:
            merged[key] = {**r, "rows": list(r["rows"]), "events": list(r["events"])}
        else:
            m = merged[key]
            m["rows"] += r["rows"]
            m["events"] += r["events"]
            m["seconds"] += r["seconds"]
    for m in merged.values():
        order = {x["seed"]: i for i, x in enumerate(sorted(m["rows"], key=lambda x: x["seed"]))}
        m["rows"].sort(key=lambda x: x["seed"])
        m["events"].sort(key=lambda e: order.get(e["seed"], 0))        # stable: keeps each game's own event order
    return list(merged.values())


def summarize(res: dict) -> dict:
    rows = res["rows"]
    b = np.array([r["blinds"] for r in rows])
    visits = [v for r in rows for v in r["visits"]]
    nv = max(1, len(visits))
    tot = lambda k: sum(v[k] for v in visits)  # noqa: E731
    ante = Counter(r["ante"] for r in rows)
    return {
        "agent": res["agent"], "arm": res["arm"], "n": len(rows), "mean_blinds": float(b.mean()),
        "blinds_ci95": 1.96 * float(b.std(ddof=1)) / math.sqrt(len(b)) if len(b) > 1 else 0.0,
        "mean_steps": float(np.mean([r["steps"] for r in rows])), "visits": len(visits),
        "joker_buys_per_visit": tot("joker_buys") / nv, "planet_buys_per_visit": tot("planet_buys") / nv,
        "pack_picks_per_visit": tot("pack_picks") / nv, "swaps_per_visit": tot("swaps") / nv,
        "exceptions_per_visit": tot("exceptions") / nv, "packs_opened_per_visit": tot("packs_opened") / nv,
        "pack_estimates_per_visit": tot("pack_estimates") / nv, "packs_declined_per_visit": tot("packs_declined") / nv,
        "econ_buys_per_visit": tot("econ_buys") / nv, "rerolls_per_visit": tot("rerolls") / nv,
        "reroll_spend_per_visit": tot("reroll_spend") / nv, "dollars_at_entry": float(np.mean([v["dollars_in"] for v in visits])) if visits else 0.0,
        "dollars_at_entry_ante12": float(np.mean([v["dollars_in"] for v in visits if v["ante"] <= 2] or [0])),
        "interest_per_round": float(np.mean([int(x) for r in rows for x in r["interest"].split()] or [0])),
        "valuations_per_visit": tot("valuations") / nv,
        "seconds_per_valuation": tot("valuation_seconds") / max(1, tot("valuations")),
        "seconds_per_visit": tot("decision_seconds") / nv, "seconds_per_run": res["seconds"] / max(1, len(rows)),
        "ante_hist": dict(sorted(ante.items())), "ante5_plus": float(np.mean([r["ante"] >= 5 for r in rows])),
        "end_ante4": float(np.mean([r["ante"] == 4 for r in rows])), "masked_taken": sum(r["masked_taken"] for r in rows),
        "dead_ends": sum(r["dead_end"] for r in rows),
        **{f"score_{k}": sum(r.get(f"score_{k}", 0) for r in rows) for k in SCORE_CHECK},
    }


CHECKPOINTS = {"500k": 500_000, "1M": 1_000_000, "2M": 2_000_000, "3.35M": 3_350_000}  # tag -> step of runs/<run>_sK/ckpt/ppo_<step>_steps.zip (500k, 1M: ft01)
TRAINING_SEEDS = {"run09": (1, 2, 3, 4, 5), "run09m": (1, 2, 3, 4, 5),
                  "run10": (1, 3, 4, 5, 6),          # amendment 4: seed 2 stopped at 1M (reported), seed 6 added
                  "run10diag1M": (1, 2)}             # diagnostic only: run10 seeds 1 and 2 at their 1M checkpoints
RECIPE_FLAGS = {"run10": dict(discard_menu=True, actions=640), "run10diag1M": dict(discard_menu=True, actions=640),
                "teacher01": dict(discard_menu=True, actions=640), "teacher01bc": dict(discard_menu=True, actions=640),
                "teacher01bca": dict(discard_menu=True, actions=640),  # cloned students: run10 encoding
                "slot01": dict(discard_menu=True, actions=640), "slot01both": dict(discard_menu=True, actions=640),
                "gapw01": dict(discard_menu=True, actions=640),
                "ft01": dict(discard_menu=True, actions=640),
                "shop01": dict(discard_menu=True, actions=640, shop_actions=True),
                "shop01b": dict(discard_menu=True, actions=640, shop_actions=True),
                "shop01c": dict(discard_menu=True, actions=640, shop_actions=True),     # shop01c: shop01b's weights + a greedy sell rule
                "shop01c3": dict(discard_menu=True, actions=640, shop_actions=True),
                "shop02": dict(discard_menu=True, actions=640, shop_actions=True),      # shop02: PPO on shop01b's head, trunk frozen
                "shop02c": dict(discard_menu=True, actions=640, shop_actions=True),
                "shop02c3": dict(discard_menu=True, actions=640, shop_actions=True)}  # shop01b: shop01's head also reading the offers  # shop01: ft01 with a cloned shop head (scripts/shop_head.py)  # ft01: PPO fine-tune of gapw01 with shop C in the loop; slot01: per-slot head; gapw01: plus the gap-weighted kind term   # evaluate.make_env flags a recipe's models need beyond honest_menu=True


def recipe_flags(agent: str) -> dict:
    return dict(RECIPE_FLAGS.get(agent.split("@")[0].rsplit("_s", 1)[0], {}))


def training_seeds(run: str) -> tuple[int, ...]:
    return TRAINING_SEEDS.get(run, (1, 2, 3))


def model_set(name: str) -> list[tuple[str, str]]:
    """(agent, model path) for a recipe's training seeds: "run07" or "run08" (final.zip), or a
    checkpoint "run08@2M" / "run08@3.35M" (agents run08_sK@2M). Panel rows and recorded shop rows are
    keyed by these agent names."""
    run, _, tag = name.partition("@")
    seeds = training_seeds(run)
    if not tag:
        return [(f"{run}_s{k}", f"runs/{run}_s{k}/final.zip") for k in seeds]
    if tag not in CHECKPOINTS:
        raise ValueError(f"unknown checkpoint tag {tag!r}; known: {sorted(CHECKPOINTS)}")
    return [(f"{run}_s{k}@{tag}", f"runs/{run}_s{k}/ckpt/ppo_{CHECKPOINTS[tag]}_steps.zip") for k in seeds]


MODELS = model_set("run07")


def paired(a: list[int], b: list[int]) -> tuple[float, float]:
    d = np.array(b) - np.array(a)
    return float(d.mean()), 1.96 * float(d.std(ddof=1)) / math.sqrt(len(d))


def report(results: list[dict]) -> list[str]:
    """Pre-registered primary (paired blinds vs arm A, 95% CI), decision rule and readouts."""
    from shop_analysis import joker_type
    by = {(r["agent"], r["arm"]): r for r in results}
    lines, rule = [], []
    for agent in dict.fromkeys(r["agent"] for r in results):
        a = by.get((agent, "A"))
        if a is None:
            continue
        for arm in ("B", "C", "D"):
            r = by.get((agent, arm))
            if r is None:
                continue
            m, ci = paired([x["blinds"] for x in a["rows"]], [x["blinds"] for x in r["rows"]])
            lines.append(f"{agent} {arm} - A: {m:+.2f} +/- {ci:.2f} blinds per panel seed")
            if arm == "D":
                rule.append(m >= 1.0 and m - ci > 0)
    share = {arm: np.mean([x["ante"] >= 5 for r in results if r["arm"] == arm for x in r["rows"]]) for arm in ARMS
             if any(r["arm"] == arm for r in results)}
    if "A" in share and "D" in share:
        doubled = share["D"] >= 2 * share["A"]
        lines.append(f"Ante 5+ share: " + ", ".join(f"{k} {100 * v:.1f}%" for k, v in share.items()))
        lines.append(f"decision rule: D - A >= +1.0 with CI > 0 on every seed: {all(rule) and len(rule) == 3}; "
                     f"Ante 5+ share doubled: {doubled} -> {'the shop is the limiter' if all(rule) and len(rule) == 3 and doubled else 'hand play is still the limit past Ante 4'}")
    lines.append("readouts per (agent, arm): ante hist | end Ante 4 | xMult at end | $ at entry | interest/round | reroll $/visit | "
                 "purchases/visit | swaps/visit | exceptions/visit | s/valuation | s/visit")
    for r in results:
        s = summarize(r)
        xm = np.mean([sum(joker_type(k) == "xmult" for k in x["jokers_at_end"].split()) for x in r["rows"]])
        buys = s["joker_buys_per_visit"] + s["planet_buys_per_visit"] + s["pack_picks_per_visit"]
        lines.append(f"  {r['agent']} {r['arm']}: {s['ante_hist']} | {s['end_ante4']:.3f} | {xm:.2f} | {s['dollars_at_entry']:.1f} | "
                     f"(Ante 1-2 {s['dollars_at_entry_ante12']:.1f}) | {s['interest_per_round']:.2f} | {s['reroll_spend_per_visit']:.2f} | {buys:.2f} | {s['swaps_per_visit']:.3f} | "
                     f"{s['exceptions_per_visit']:.3f} | {s['seconds_per_valuation']:.3f} | {s['seconds_per_visit']:.3f}")
    return lines


def _verdict(diffs: list[tuple[float, float]], up: str, down: str, n: int = 3) -> str:
    """Pre-registered three-way reading over the recipe's n seeds: all CIs above zero, all below, or neither."""
    if len(diffs) == n and all(m - ci > 0 for m, ci in diffs):
        return up
    if len(diffs) == n and all(m + ci < 0 for m, ci in diffs):
        return down
    return "no measured difference"


def pair_seed(k: int, base: str) -> int:
    """The base recipe's training seed a seed K is paired with: K itself, or, for a recipe with more seeds
    than the base (run09's five against run07's three), J = ((K - 1) mod 3) + 1 (run09 pre-registration)."""
    seeds = training_seeds(base)
    return k if k in seeds else seeds[(k - 1) % len(seeds)]


def seed_of(agent: str) -> int:
    """Training seed K of an agent name like run08_s2 or run08_s2@3.35M."""
    return int(agent.split("@")[0].rsplit("_s", 1)[1])


def vs_recorded(results: list[dict], recorded: dict[str, list[int]], arm: str, base: str) -> list[str]:
    """run08 pre-registration primary: per panel seed, <agent>+shop<arm> minus the recorded
    <base>_sK+shop<arm> with the same training seed K, mean with a 95% CI; then the three-way
    verdict per group of agents (final, each checkpoint). `recorded` maps recorded agent names
    to blinds in panel-seed order."""
    groups: dict[str, list[tuple[float, float]]] = defaultdict(list)
    expected: dict[str, int] = defaultdict(int)
    lines = []
    for r in results:
        if r["arm"] != arm:
            continue
        j = pair_seed(seed_of(r["agent"]), base)
        other = recorded.get(f"{base}_s{j}+shop{arm}")
        got = [x["blinds"] for x in r["rows"]]
        tag = r["agent"].partition("@")[2] or "final"
        expected[tag] += 1
        if not other or len(other) != len(got):
            lines.append(f"{r['agent']}+shop{arm}: no recorded {base} row of the same length to pair with")
            continue
        m, ci = paired(other, got)
        groups[tag].append((m, ci))
        lines.append(f"{r['agent']}+shop{arm} - {base}_s{j}+shop{arm}: {m:+.2f} +/- {ci:.2f} blinds per panel seed "
                     f"({np.mean(got):.2f} vs {np.mean(other):.2f})")
    for tag, n in expected.items():
        lines.append(f"  -> {tag}: {_verdict(groups.get(tag, []), 'IMPROVES', 'WORSE', n)} ({n} seeds)")
    return lines


def _data_dir():
    from reevaluate import data_dir          # the installed jackdaw's records: arm A and --versus compare within one version
    return data_dir()


def recorded_rows(mode: str = "greedy") -> dict[str, list[int]]:
    """Blinds per panel seed for every recorded agent in the installed jackdaw's data/jackdaw_<commit>/per_seed.csv."""
    rec: dict[str, list[int]] = defaultdict(list)
    for row in csv.DictReader(open(_data_dir() / "per_seed.csv")):
        if row["mode"] == mode:
            rec[row["agent"]].append(int(row["blinds"]))
    return dict(rec)


def report_stage2(results: list[dict]) -> list[str]:
    """Stage 2 pre-registration (shop_baseline.tsv): C2 - C and E2 - C2 primary; D2 - D, E2 - D2 and
    stage 1's rule for D2 and E2 against A secondary. Stage 1's C and D come from per_seed.csv."""
    by = {(r["agent"], r["arm"]): [x["blinds"] for x in r["rows"]] for r in results}
    rec: dict[str, list[int]] = defaultdict(list)
    for row in csv.DictReader(open(_data_dir() / "per_seed.csv")):
        if "+shop" in row["agent"] and row["mode"] == "greedy":
            rec[row["agent"]].append(int(row["blinds"]))
    lines = []
    for label, a_of, b_of, up, down in (
            ("C2 - C (primary)", lambda g: rec[f"{g}+shopC"], lambda g: by.get((g, "C2")), "stage 2 valuation IMPROVES the shop", "stage 2 valuation is WORSE"),
            ("E2 - C2 (primary)", lambda g: by.get((g, "C2")), lambda g: by.get((g, "E2")), "a reserve from Ante 3 HELPS", "a reserve from Ante 3 COSTS"),
            ("D2 - D", lambda g: rec[f"{g}+shopD"], lambda g: by.get((g, "D2")), "improves", "worse"),
            ("E2 - D2", lambda g: by.get((g, "D2")), lambda g: by.get((g, "E2")), "the later reserve recovers D's cost", "the later reserve costs more"),
            ("C2s - C (primary)", lambda g: rec[f"{g}+shopC"], lambda g: by.get((g, "C2s")), "the forward simulation IMPROVES the shop", "the forward simulation is WORSE"),
            ("C2s - C2", lambda g: rec[f"{g}+shopC2"], lambda g: by.get((g, "C2s")), "economy term and margin off is better", "worse")):
        diffs = []
        for g, _ in MODELS:
            a, b = a_of(g), b_of(g)
            if a and b and len(a) == len(b):
                m, ci = paired(a, b)
                diffs.append((m, ci))
                lines.append(f"{g} {label}: {m:+.2f} +/- {ci:.2f}")
        lines.append(f"  -> {label}: {_verdict(diffs, up, down)}")
    for arm in ("D2", "E2"):
        ok = []
        for g, _ in MODELS:
            if by.get((g, "A")) and by.get((g, arm)):
                m, ci = paired(by[(g, "A")], by[(g, arm)])
                ok.append(m >= 1.0 and m - ci > 0)
        share = {k: np.mean([x["ante"] >= 5 for r in results if r["arm"] == k for x in r["rows"]]) for k in ("A", arm)
                 if any(r["arm"] == k for r in results)}
        if len(share) == 2:
            lines.append(f"stage 1 rule for {arm} vs A: +1.0 with CI > 0 on every seed {all(ok) and len(ok) == 3}; "
                         f"Ante 5+ {100 * share['A']:.1f}% -> {100 * share[arm]:.1f}% (doubled: {share[arm] >= 2 * share['A']})")
    return lines


def record(results: list[dict], th: dict, offset: int, entry: str = "entry 24") -> None:
    """Scripted arms as rows <agent>+shopX (e.g. run07_s1+shopC, run08_s1@2M+shopC) in
    data/jackdaw_<commit>/ (per_seed, eval_summary, eval_histogram, merged as reevaluate.py merges),
    plus shop_log-format events/runs per arm."""
    from reevaluate import jackdaw_commit
    out = ROOT / "data" / f"jackdaw_{jackdaw_commit()}"
    summary, hist, per_seed = [], [], []
    for r in results:
        if r["arm"] == "A":
            continue
        agent = f"{r['agent']}+shop{r['arm']}"
        s = summarize(r)
        b = [x["blinds"] for x in r["rows"]]
        ante = [x["ante"] for x in r["rows"]]
        summary.append({"agent": agent, "mode": "greedy", "n_seeds": len(b), "mean_blinds": round(s["mean_blinds"], 2),
                        "blinds_ci95": round(s["blinds_ci95"], 2), "mean_ante": round(float(np.mean(ante)), 2),
                        "ante_ci95": round(1.96 * float(np.std(ante, ddof=1)) / math.sqrt(len(ante)), 2), "max_blinds": max(b),
                        "max_ante": max(ante), "win_rate": round(float(np.mean([x["won"] for x in r["rows"]])), 4),
                        "mean_steps": round(s["mean_steps"]),
                        "note": f"scripted shop arm {r['arm']} ({entry}) with {r.get('model', 'runs/' + r['agent'] + '/final.zip')} hand play, honest menu; thresholds {th}"})
        hist += [{"agent": f"{agent} greedy", "blinds_beaten": k, "seeds": c} for k, c in sorted(Counter(b).items())]
        per_seed += [{"agent": agent, "mode": "greedy", "seed": x["seed"], "blinds": x["blinds"]} for x in r["rows"]]
        d = out / "shop_baseline" / agent
        d.mkdir(parents=True, exist_ok=True)
        ev = r["events"]
        runs = [{k: v for k, v in x.items() if k != "visits"} for x in r["rows"]]
        visits = [{"seed": x["seed"], **v} for x in r["rows"] for v in x["visits"]]
        for name, rows in (("events.csv", ev), ("runs.csv", runs), ("visits.csv", visits)):
            if rows:
                with open(d / name, "w", newline="") as f:
                    w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))   # resumed rows may predate a column
                    w.writeheader()
                    w.writerows(rows)
    names = {s["agent"] for s in summary}
    for name, new in (("eval_summary.csv", summary), ("eval_histogram.csv", hist), ("per_seed.csv", per_seed)):
        key = (lambda row: row["agent"].rsplit(" ", 1)[0]) if name == "eval_histogram.csv" else (lambda row: row["agent"])
        keep = [row for row in csv.DictReader(open(out / name)) if key(row) not in names]
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(new[0]))
            w.writeheader()
            w.writerows(keep + new)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arms", nargs="+", default=["B", "C", "D"])
    p.add_argument("--pilot", action="store_true", help=f"{PILOT['seeds']} non-panel seeds from {PILOT['offset']}")
    p.add_argument("--seeds", type=int, default=None)
    p.add_argument("--workers", type=int, default=None, help="processes (default: scripts/machine.py recommendation)")
    p.add_argument("--worker-threads", type=int, default=0, help="torch threads per worker (0: torch default; shop02 Q7 caps at 1 "
                   "after logs/shop02/threadcap_replay.py showed identical rows)")
    p.add_argument("--run", nargs="+", default=["run07"], help="model sets (model_set): run07, run08, run08@2M, run08@3.35M")
    p.add_argument("--models", nargs="*", default=None, help="subset of the sets' agents, e.g. run07_s1 run08_s2@2M")
    p.add_argument("--versus", default=None, help="also report each arm's rows minus this recorded recipe's rows with the same "
                   "training seed (run08 pre-registration: --run run08 --versus run07)")
    p.add_argument("--entry", default="entry 24", help="notebook entry named in recorded rows' notes")
    p.add_argument("--thresholds", default=None, help="JSON of Thresholds fields (default: the frozen THRESHOLDS)")
    p.add_argument("--out", default=None, help="directory for runs/events/summary JSON")
    p.add_argument("--chunks", type=int, default=1, help="split each (model, arm) job into this many seed ranges run in "
                   "parallel (shop01: a one-model panel otherwise runs on one worker); rows are identical")
    p.add_argument("--record", action="store_true", help="panel only: write arms B-D to data/ and check arm A against per_seed.csv")
    args = p.parse_args()
    from machine import cap_torch_threads, resolve_workers
    args.workers = resolve_workers(args.workers)
    cfg = PILOT if args.pilot else PANEL
    n = args.seeds or cfg["seeds"]
    frozen = {ARM_THRESHOLDS[a] for a in args.arms if ARMS[a]["scripted"]}
    if len(frozen) > 1:
        raise SystemExit("these scripted arms were frozen with different thresholds; run them separately")
    base = frozen.pop() if frozen else THRESHOLDS
    th = asdict(base) if args.thresholds is None else {**asdict(base), **json.loads(args.thresholds)}
    models = [m for run in args.run for m in model_set(run) if args.models is None or m[0] in args.models]
    jobs = [(agent, path, arm, n, cfg["offset"], th) for agent, path in models for arm in args.arms]
    with ProcessPoolExecutor(args.workers, initializer=cap_torch_threads, initargs=(args.worker_threads,)) as pool:
        ckpt = str(Path(args.out) / "ckpt") if args.out else None      # --out also makes the run resumable
        results = merge_chunks(list(pool.map(_run_job_ckpt, [(j, ckpt, t) for j, t in chunk_jobs(jobs, args.chunks)])))
    out = Path(args.out) if args.out else None
    if out:
        out.mkdir(parents=True, exist_ok=True)
        json.dump({"thresholds": th, "seed_offset": cfg["offset"], "n": n, "results": results}, open(out / "results.json", "w"))
    print(f"thresholds {th}; seeds {cfg['offset']}..{cfg['offset'] + n - 1}")
    hidden = ("mean_blinds", "blinds_ci95", "mean_steps", "ante_hist", "ante5_plus", "end_ante4")   # pilot: rates only, never blinds
    for res in results:
        s = summarize(res)
        if args.pilot:
            s = {k: v for k, v in s.items() if k not in hidden}
        print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in s.items()}))
    if args.pilot:
        return
    for res in results:                                 # arm A is a harness check: it must equal the model's recorded plain rows
        if res["arm"] == "A":
            rec = [int(r["blinds"]) for r in csv.DictReader(open(_data_dir() / "per_seed.csv"))
                   if r["agent"] == res["agent"] and r["mode"] == "greedy"][:n]
            if not rec:
                raise SystemExit(f"arm A: no recorded plain rows for {res['agent']} (run reevaluate.py --agents {res['agent']} first); nothing recorded")
            got = [x["blinds"] for x in res["rows"]]
            print(f"arm A check {res['agent']}: {'identical' if got == rec else 'DIFFERS'} ({sum(g != e for g, e in zip(got, rec))} seeds differ)")
            if got != rec:
                raise SystemExit(f"arm A does not reproduce {res['agent']}'s recorded rows: the controller changes something outside the shop; nothing recorded")
    print("\n".join(report(results)))
    if any(ARMS[r["arm"]].get("stage", 1) == 2 for r in results):
        print("\n".join(report_stage2(results)))
    if args.versus:
        rec = recorded_rows()
        for arm in dict.fromkeys(r["arm"] for r in results if r["arm"] != "A"):
            print("\n".join(vs_recorded(results, rec, arm, args.versus)))
    if args.record:
        record(results, th, cfg["offset"], args.entry)


if __name__ == "__main__":
    main()
