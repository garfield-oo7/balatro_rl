"""shop21 rule R: a score-checked one-joker replacement at the agent's shop exit (notes/decisions/rust_port/shop21_plan.md
section 3, frozen 16 Nov 2026; Sol plan r1-r3, sections 12 and 12b). Arms RAO (AO plus R) and LH2RAOa4 (LH2AOa4 plus R)
in `rust_scripted_shop.ARMS`; R fires first at the exit, then AO reorders the resulting board, then NextRound.

**When.** A `shop` phase with `round_resets.ante` in 4-6 (read as `joker_order_rule.in_scope` reads it), at the agent's
greedy NextRound, before AO; one firing per exit, at most one pair. Pack openings, blinds and the agent's other choices
are untouched. Every firing in scope is one `rao_log` row (no-ops included).

**Opportunity and firing outcomes** (checked in this order; nothing is done for the first four): joker slots free
(`free_slot`); no joker offer (center `j_*`) in `shop_jokers` (`no_offer`); any face-down joker, gate J
(`public_view.gate_j`, `hidden`); a Stone card owned (`public_view.owns_stone`) and a held `public_view.STONE_SUPPRESS`
joker (`stone`). Then the pairs: `current_fail`, `no_pass` or `swap`.

**Pairs (i, c).** Held joker i whose SellJoker is legal in the base mask x joker offer c that is not Negative
(`pairs_legal`). Known ineligibility, the first that applies, in this order (logged, never a failure): `class` (i's
key class not S / D, an eternal i, or c's class not S / C / G / N / K), `neg_capacity` (a Negative i), `unaffordable`
(`spendable_dollars + sell_value(i) < cost(c)`), `reserve` (cash after `a = dollars + sell_value(i) - cost(c) < 25`),
`stone` (a Stone owned and c in STONE_SUPPRESS). The key classes (`CLASSES`) cover the engine's 150 joker keys once.

**Estimator** (`Estimator`; deterministic per deal and visit, no peeking). Pool = the current snapshot's deck + hand +
discard, debuff cleared, face up (`Valuation.__init__`), each card `lookahead_hand_rule.scrub`bed, sorted by
`public_view.public_key`, then the pool's own sort ids reassigned in sorted order to the sorted pool. Pad template:
`rust_score.pad_card` of the first non-Stone pool card, set on each of R's own `ShopBoard` instances (none:
`current_fail`). 32 samples from `np.random.default_rng(deal x 100 + visit)`, each the first `max_size = min(pool,
hand_size + 6)` of a permutation (the current board's hand size); a board scores the first `min(its hand size,
max_size)` cards. Candidate plays: `public_view.structural_combos_v2` on the sampled cards adapted with
`rust_view.adapt`, in hand order. Sample k is scored on `rust_score.ShopBoard(base, pool, small-blind chips)` with the
board RNG `NOPEEK{seed_base + k}`, `seed_base = ((deal x 100 + visit) mod 10^6) x 1000`. Each board's jokers are put
in AO's target order from that board's own snapshot (`joker_order_rule.target`; a board AO leaves alone per
`noop_reason` keeps its own order). Bases: the current snapshot; for a pair, the post-trade dict of the pre-flight
(`rust_score.game_from_dict`, SellCard(i), c re-found by sort id, BuyCard; both accepted, c held, i not, dollars
exactly `a`). Base invariants (empty hand, discard and play areas, empty `sim.pending_deck_bottom`) are asserted on
each base. Hand size, odds, hand levels and dollars are the base's own. Nothing here calls `rust_shop_state.size_of`
or `passives`.

**Failures** (disjoint counters): the current board is attempted once per firing that reaches scoring (at least one
eligible pair), before any pair; any exception there (pad, invariants, scoring) or a non-finite score is
`current_fail` and the firing stops. Each eligible pair is then one pre-flight attempt: a failed pre-flight is
`preflight_fail`; after a good pre-flight any exception, non-finite score or non-finite statistic is `scorer_fail`. A
finite `mean(old) <= 0` is `degenerate` (a pair that does not pass, not a failure).

**Decision.** Per pair on the same samples and seeds, `d_k = new_k - old_k`; it passes when `r = mean(new) / mean(old)
- 1 >= 0.15`, `mean(d) - 2.33 x sd(d, ddof 1) / sqrt(32) > 0` and `a >= 25`. The passing pair with the highest
`mean(new)` is executed; ties: the higher lower bound, the lower held index, the lower offer slot.

**Execution** (`execute`, OH's executor pattern): under `RunWrapper.scripted`, the inner step cap raised by one per step
and kept for the rest of the game (`play_seed` restores it at game end); only the scripted flag is restored here.
SellJoker(i), the table and mask re-read, c re-found by sort id, BuyCard; a buy refused after the sale raises
(`HalfSwap`). Afterwards (asserted): c on the board, dollars = `a`, the live joker list (keys, sort ids, abilities) =
the pre-flight's, the scripted flag restored, cap + 2, base step count + 2, agent steps unchanged, no step ended the
episode. Isolation (`rust_scripted_shop.isolation_state`) is asserted around the scoring and around every pre-flight;
an isolation or execution assertion raises (the run is invalid), it is never counted.

**Logs.** `rao_log` (`LOG_COLUMNS`, one row per firing) and `rao_track` (`TRACK_COLUMNS`, one row per swap): the
bought joker followed by sort id with the completed recorder-row counter (`owner_habits_rule.blinds_done`) at the swap,
at its removal and at game end, and how it left (`agent_shop`, `agent_blind`, `R`, `destroyed`); the sold key and
whether the agent buys (or picks) that key back later; `first` marks a game's first swap (the next-blind check joins the
first blind after it, `next_blind_no = blinds_done + 1`, with the control's same blind in the checker).
"""
from __future__ import annotations

import copy
import hashlib
import json
import math
import time
from dataclasses import asdict, dataclass, field
from typing import Any, Callable

import numpy as np

import joker_order_rule as jor
import lookahead_hand_rule as lhr
import owner_habits_rule as ohr
import public_view as pv
import rust_score as rs
import rust_shop_state as rs3
from rust_view import adapt

VERSION = 1
ANTES = (4, 5, 6)
PHASE = "shop"
NEXT_ROUND, BUY, SELL_JOKER, PICK = 6, 8, 9, 14
SHOP_PHASES = ("shop", "pack_opening")


@dataclass(frozen=True)
class Config:
    """The frozen decision constants (plan section 3)."""
    margin: float = 0.15          # relative gain r >= margin
    z: float = 2.33               # paired lower bound mean(d) - z sd(d) / sqrt(samples) > 0
    samples: int = 32             # N_HANDS (rust_scripted_shop.py:187)
    reserve: int = 25             # cash after the trade a >= reserve


CONFIG = Config()
#: the config `fire` uses when none is passed. Tests only may replace it (the null control); rust_shop_panel refuses
#: to play an R arm unless it is CONFIG.
ACTIVE = CONFIG

# ------------------------------------------------------------------------------------------------ key classes
CLASSES: dict[str, tuple[str, ...]] = {
    # S: score-visible and static, sold and bought (60)
    "S": ("j_joker", "j_greedy_joker", "j_lusty_joker", "j_wrathful_joker", "j_gluttenous_joker", "j_jolly", "j_zany",
          "j_mad", "j_crazy", "j_droll", "j_sly", "j_wily", "j_clever", "j_devious", "j_crafty", "j_half", "j_stencil",
          "j_misprint", "j_raised_fist", "j_fibonacci", "j_scary_face", "j_abstract", "j_even_steven", "j_odd_todd",
          "j_scholar", "j_blackboard", "j_bloodstone", "j_arrowhead", "j_onyx_agate", "j_smiley", "j_walkie_talkie",
          "j_sock_and_buskin", "j_hack", "j_photograph", "j_baron", "j_shoot_the_moon", "j_triboulet", "j_mime",
          "j_duo", "j_trio", "j_family", "j_order", "j_tribe", "j_seeing_double", "j_flower_pot", "j_cavendish",
          "j_idol", "j_ancient", "j_stuntman", "j_baseball", "j_swashbuckler", "j_drivers_license", "j_steel_joker",
          "j_stone", "j_erosion", "j_blue_joker", "j_splash", "j_juggler", "j_hanging_chad", "j_pareidolia"),
    # K: copiers, bought, never sold (2)
    "K": ("j_blueprint", "j_brainstorm"),
    # C: cash-scaled, bought, never sold (2)
    "C": ("j_bull", "j_bootstraps"),
    # G: growing, bought, never sold (23)
    "G": ("j_ride_the_bus", "j_green_joker", "j_trousers", "j_runner", "j_square", "j_wee", "j_hiker",
          "j_constellation", "j_vampire", "j_hologram", "j_obelisk", "j_lucky_cat", "j_campfire", "j_throwback",
          "j_glass", "j_hit_the_road", "j_caino", "j_yorick", "j_flash", "j_red_card", "j_castle", "j_fortune_teller",
          "j_supernova"),
    # N: combo enablers structural_combos does not model, bought, never sold (3)
    "N": ("j_four_fingers", "j_shortcut", "j_smeared"),
    # D: overvalued at a round start, sold, never bought (7)
    "D": ("j_popcorn", "j_ice_cream", "j_gros_michel", "j_turtle_bean", "j_selzer", "j_ramen", "j_banner"),
    # E: money rather than score, never sold, never bought (22)
    "E": ("j_golden", "j_credit_card", "j_delayed_grat", "j_egg", "j_business", "j_faceless", "j_todo_list",
          "j_cloud_9", "j_rocket", "j_gift", "j_reserved_parking", "j_mail", "j_to_the_moon", "j_satellite",
          "j_matador", "j_trading", "j_ticket", "j_rough_gem", "j_vagabond", "j_diet_cola", "j_chaos",
          "j_astronomer"),
    # R: round position or hands and discards, never sold, never bought (9)
    "R": ("j_acrobat", "j_dusk", "j_loyalty_card", "j_card_sharp", "j_mystic_summit", "j_burglar", "j_drunkard",
          "j_merry_andy", "j_troubadour"),
    # U: utility, makers and side effects, never sold, never bought (22)
    "U": ("j_mr_bones", "j_luchador", "j_invisible", "j_burnt", "j_ring_master", "j_chicot", "j_perkeo", "j_oops",
          "j_space", "j_midas_mask", "j_sixth_sense", "j_seance", "j_superposition", "j_dna", "j_marble",
          "j_certificate", "j_riff_raff", "j_cartomancer", "j_hallucination", "j_8_ball", "j_ceremonial", "j_madness"),
}
CLASS_OF = {k: c for c, keys in CLASSES.items() for k in keys}
SELL_CLASSES = ("S", "D")
BUY_CLASSES = ("S", "C", "G", "N", "K")

OUTCOMES = ("free_slot", "no_offer", "hidden", "stone", "current_fail", "no_pass", "swap")
REASONS = ("class", "neg_capacity", "unaffordable", "reserve", "stone")
PAIR_COUNTS = ("pairs_legal", *(f"inel_{r}" for r in REASONS), "preflight_attempts", "preflight_ok", "preflight_fail",
               "scorer_fail", "degenerate", "passing")
LOG_COLUMNS = ("seed", "ante", "visit", "step", "blinds_done", "dollars", "n_jokers", "slots", "n_offers", "outcome",
               "current_attempt", "current_fail", *PAIR_COUNTS, "best_passes", "sell_key", "sell_index", "sell_sid",
               "buy_key", "buy_slot", "buy_sid", "cost", "sell_value", "a", "mean_old", "mean_new", "r", "lb", "wins",
               "seconds", "sale_action", "sale_hash", "buy_action", "buy_hash")
TRACK_COLUMNS = ("seed", "swap_no", "first", "ante", "visit", "step", "blinds_done", "next_blind_no", "sold_key",
                 "sold_sid", "bought_key", "bought_sid", "cost", "sell_value", "a", "dollars_before", "r", "lb",
                 "removed_by", "removed_phase", "removed_visit", "removed_step", "removed_blinds_done",
                 "end_blinds_done", "bought_back", "bought_back_step", "picked_back", "picked_back_step")
REMOVED = ("agent_shop", "agent_blind", "R", "destroyed")


class CurrentFail(RuntimeError):
    """The current board could not be scored (pad, base invariants, scoring, non-finite)."""


class PreflightFail(RuntimeError):
    """The throwaway trade was refused or did not give the expected board."""


class ScorerFail(RuntimeError):
    """A replacement board could not be scored, or a score or statistic was non-finite."""


class HalfSwap(RuntimeError):
    """A buy refused on the live game after R's sale: the run is invalid (no half swaps)."""


# ------------------------------------------------------------------------------------------------ config / identity
def classes_digest() -> str:
    return hashlib.sha256(json.dumps({c: list(k) for c, k in CLASSES.items()}, sort_keys=True).encode()).hexdigest()


def config(cfg: Config = CONFIG) -> dict[str, Any]:
    """R's identity block (margin, z, samples, reserve, classes, seeds, estimator), part of the panel identity."""
    body = {"version": VERSION, "antes": list(ANTES), "phase": PHASE, **asdict(cfg),
            "sell_classes": list(SELL_CLASSES), "buy_classes": list(BUY_CLASSES),
            "classes": {c: list(k) for c, k in CLASSES.items()}, "classes_sha256": classes_digest(),
            "eternal": "never sold", "negative_offer": "not a pair", "stone_suppress": sorted(pv.STONE_SUPPRESS),
            "outcomes": list(OUTCOMES), "ineligibility": list(REASONS),
            "draws": "np.random.default_rng(deal*100+visit); first min(pool, hand_size+6) of a permutation per sample",
            "board_rng": "NOPEEK{((deal*100+visit) mod 10^6)*1000 + k}",
            "pool": "deck+hand+discard, debuff off, face up, lookahead_hand_rule.scrub, public_view.public_key order, "
                    "own sort ids reassigned in order",
            "pad": "rust_score.pad_card(first non-Stone pool card) on R's ShopBoard instances",
            "combos": "public_view.structural_combos_v2 on rust_view.adapt(sampled cards)",
            "order": "joker_order_rule target per board (noop_reason boards keep their order)",
            "replacement": "throwaway game_from_dict, SellCard(i), BuyCard(c by sort id); its post-trade dict is the base",
            "decision": "r >= margin, mean(d) - z sd(d, ddof 1)/sqrt(samples) > 0, a >= reserve; best mean(new), then "
                        "lb, lower i, lower slot",
            "execution": "SellJoker, BuyCard under RunWrapper.scripted, cap +1 per step kept for the game; a refused buy "
                         "raises",
            "owner": "Round 22 (decided by recommendation), shop21_plan.md section 3, Sol plan r1-r3"}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def in_scope(phase: str, d: dict[str, Any]) -> bool:
    return phase == PHASE and int((d.get("round_resets") or {}).get("ante", 0) or 0) in ANTES


# ------------------------------------------------------------------------------------------------ the estimator
def pool_of(d: dict[str, Any]) -> list[dict[str, Any]]:
    """The scrubbed public pool of snapshot `d` (module docstring); `d` is unchanged."""
    dicts = [copy.deepcopy(c) for a in ("deck", "hand", "discard") for c in d["areas"][a]]
    for c in dicts:
        c["debuff"] = False
        if c.get("facing", "front") == "back":
            c["facing"] = "front"
    dicts = [lhr.scrub(c) for c in dicts]
    sids = sorted(int(c["sort_id"]) for c in dicts)
    dicts = sorted(dicts, key=pv.public_key)
    for c, s in zip(dicts, sids):
        c["sort_id"] = s
    return dicts


def pad_template(pool: list[dict[str, Any]]) -> dict[str, Any] | None:
    """`rust_score.pad_card` of the first non-Stone pool card; None when every card is a Stone."""
    c = next((c for c in pool if not pv.is_stone(c)), None)
    return None if c is None else rs.pad_card(c)


def invariant_failures(d: dict[str, Any]) -> list[str]:
    """A normal shop base: empty hand, discard and play areas and an empty `sim.pending_deck_bottom`."""
    bad = [f"{a} holds {len(d['areas'].get(a) or [])} cards" for a in ("hand", "discard", "play") if d["areas"].get(a)]
    if (d.get("sim") or {}).get("pending_deck_bottom"):
        bad.append("sim.pending_deck_bottom is not empty")
    return bad


def ao_order(d: dict[str, Any]) -> tuple[list[dict[str, Any]], str]:
    """The board's jokers in AO's target order from this board's own snapshot, and AO's no-op reason ('' if none)."""
    jk = list(d["areas"]["jokers"])
    ctx = jor.board_ctx(d)
    board = [jor.classify(c, ctx) for c in jk]
    reason = jor.noop_reason(board)
    if reason:
        return jk, reason
    return [jk[i] for i in jor.target(board).perm], ""


def blind_chips_of(d: dict[str, Any]) -> float:
    return rs3.small_blind_chips({"round_resets": d["round_resets"], "modifiers": d.get("modifiers"),
                                  "starting_params": d.get("starting_params")})


class Estimator:
    """R's board scorer for one firing: the current snapshot's public pool and draws, the board RNG seeds. `scores(base)`
    scores one base snapshot (the current one, or a pre-flight's post-trade dict). Raises on any failure; the caller
    classifies it."""

    def __init__(self, d: dict[str, Any], deal: int, visit: int, samples: int = CONFIG.samples) -> None:
        bad = invariant_failures(d)
        if bad:
            raise CurrentFail("current base: " + "; ".join(bad))
        self.pool = pool_of(d)
        self.pad = pad_template(self.pool)
        if self.pad is None:
            raise CurrentFail("no non-Stone card for the pad template")
        seed = int(deal) * 100 + int(visit)
        rng = np.random.default_rng(seed)
        self.max_size = min(len(self.pool), int(d["game"]["hand_size"]) + 6)
        self.draws = [rng.permutation(len(self.pool))[:self.max_size] for _ in range(samples)]
        self.seed_base = (seed % 1_000_000) * 1000
        self.blind_chips = blind_chips_of(d)
        self._combos: dict[tuple[int, int], list] = {}
        self.boards = 0

    def size(self, base: dict[str, Any]) -> int:
        return max(1, min(int(base["game"]["hand_size"]), self.max_size))

    def hand(self, k: int, size: int) -> list[dict[str, Any]]:
        return [self.pool[int(i)] for i in self.draws[k][:size]]

    def public_hands(self, size: int) -> list[list[tuple]]:
        """Sample k's hand as public keys (test 2: invariance of the sampled public hands)."""
        return [[pv.public_key(c) for c in self.hand(k, size)] for k in range(len(self.draws))]

    def combos(self, k: int, size: int) -> list:
        key = (k, size)
        if key not in self._combos:
            self._combos[key] = pv.structural_combos_v2([adapt(c) for c in self.hand(k, size)])
        return self._combos[key]

    def shop_board(self, base: dict[str, Any]) -> rs.ShopBoard:
        sb = rs.ShopBoard(base, self.pool, self.blind_chips)
        sb._pad = self.pad                                              # noqa: SLF001 (R's own instance, Sol r2 SF1)
        return sb

    def scores(self, base: dict[str, Any]) -> np.ndarray:
        bad = invariant_failures(base)
        if bad:
            raise ScorerFail("base: " + "; ".join(bad))
        jokers, _ = ao_order(base)
        sb = self.shop_board(base)
        size = self.size(base)
        hands, normal = base["hands"], base["game"]["probabilities_normal"]
        out = np.empty(len(self.draws))
        for k, draw in enumerate(self.draws):
            out[k] = sb.best(draw[:size], self.combos(k, size), jokers, hands, size, normal, f"NOPEEK{self.seed_base + k}")
        self.boards += 1
        if not np.all(np.isfinite(out)):
            raise ScorerFail("non-finite board score")
        return out


# ------------------------------------------------------------------------------------------------ pairs
def key_of(c: dict) -> str:
    return str(c.get("center") or "")


def is_joker_offer(c: dict) -> bool:
    return key_of(c).startswith("j_")


def sell_value(c: dict) -> int:
    return ohr.sell_value(c)


def cost_of(c: dict) -> int:
    return ohr.cost_of(c)


def ineligible(d: dict[str, Any], i: int, c: dict, owns_stone: bool, cfg: Config) -> str:
    """The first known-ineligibility reason of pair (i, c), '' when the pair is eligible (module docstring order)."""
    j = d["areas"]["jokers"][i]
    if CLASS_OF.get(key_of(j)) not in SELL_CLASSES or ohr.is_eternal(j) or CLASS_OF.get(key_of(c)) not in BUY_CLASSES:
        return "class"
    if ohr.is_negative(j):
        return "neg_capacity"
    g = d["game"]
    if rs3.spendable_dollars(g) + sell_value(j) < cost_of(c):
        return "unaffordable"
    if int(g["dollars"]) + sell_value(j) - cost_of(c) < cfg.reserve:
        return "reserve"
    if owns_stone and key_of(c) in pv.STONE_SUPPRESS:
        return "stone"
    return ""


def preflight(d: dict[str, Any], i: int, c_sid: int, a: int) -> dict[str, Any]:
    """The trade on a throwaway game from `d` (never the live game): SellCard(i), c re-found by sort id, BuyCard.
    Returns the post-trade snapshot dict; raises PreflightFail (or the engine's error) otherwise."""
    sold = int(d["areas"]["jokers"][i]["sort_id"])
    g = rs.game_from_dict(d)
    g.step(["SellCard", "jokers", int(i)])
    k = next((k for k, c in enumerate(g.shop_jokers) if int(c.sort_id) == int(c_sid)), None)
    if k is None:
        raise PreflightFail(f"offer {c_sid} not in the shop after the sale")
    g.step(["BuyCard", int(k)])
    post = rs.game_to_dict(g)
    sids = [int(j["sort_id"]) for j in post["areas"]["jokers"]]
    if int(c_sid) not in sids or sold in sids:
        raise PreflightFail(f"post-trade board {sids}: bought {c_sid} held {int(c_sid) in sids}, sold {sold} held "
                            f"{sold in sids}")
    if int(post["game"]["dollars"]) != int(a):
        raise PreflightFail(f"post-trade dollars {post['game']['dollars']} != a {a}")
    if post.get("phase") != PHASE:
        raise PreflightFail(f"post-trade phase {post.get('phase')}")
    return post


def board_list(d: dict[str, Any]) -> list[tuple]:
    """The joker list compared between the pre-flight and the live trade: (key, sort id, ability) in order."""
    return [(key_of(j), int(j["sort_id"]), json.dumps(j.get("ability"), sort_keys=True)) for j in d["areas"]["jokers"]]


def _finite(*xs) -> bool:
    return all(isinstance(x, (int, float, np.floating, np.integer)) and math.isfinite(float(x)) for x in xs)


@dataclass
class Firing:
    """One firing: its log row, the outcome, the chosen pair (a swap) and per-pair details (tests)."""
    outcome: str = ""
    row: dict = field(default_factory=dict)
    choice: dict | None = None
    pairs: list = field(default_factory=list)
    steps: int = 0
    trace: list = field(default_factory=list)       # (action index, state hash after) per step
    old: np.ndarray | None = None
    estimator: Estimator | None = None


def evaluate(d: dict[str, Any], *, sellable, hidden: bool, owns_stone: bool, deal: int, visit: int,
             cfg: Config | None = None, isolation: Callable[[], Any] | None = None,
             scorer: Callable[[Estimator, dict], np.ndarray] | None = None,
             pre: Callable[[dict, int, int, int], dict] | None = None) -> Firing:
    """R's decision on snapshot `d` (no live step). `sellable`: held indices whose SellJoker is legal in the base mask;
    `hidden` (gate J) and `owns_stone` read from the live game. `isolation()` (live play) returns the state that must
    not change around each pre-flight. `scorer` / `pre` replace `Estimator.scores` / `preflight` (tests: forced
    failures)."""
    cfg = ACTIVE if cfg is None else cfg
    scorer = scorer or (lambda est, base: est.scores(base))
    pre = pre or preflight
    g, areas = d["game"], d["areas"]
    jokers = list(areas["jokers"])
    slots = int(g.get("joker_slots", 5))
    offers = [(k, c) for k, c in enumerate(areas["shop_jokers"]) if is_joker_offer(c)]
    rec = Firing()
    row = {k: "" for k in LOG_COLUMNS}
    row.update(seed=int(deal), ante=int(d["round_resets"]["ante"]), visit=int(visit), dollars=int(g["dollars"]),
               n_jokers=len(jokers), slots=slots, n_offers=len(offers), current_attempt=0, current_fail=0,
               best_passes=0, **{k: 0 for k in PAIR_COUNTS})
    rec.row = row
    if len(jokers) < slots:
        rec.outcome = "free_slot"
    elif not offers:
        rec.outcome = "no_offer"
    elif hidden:
        rec.outcome = "hidden"
    elif owns_stone and any(key_of(j) in pv.STONE_SUPPRESS for j in jokers):
        rec.outcome = "stone"
    if rec.outcome:
        row["outcome"] = rec.outcome
        return rec
    eligible = []
    for i in sorted(int(x) for x in sellable):
        for k, c in offers:
            if ohr.is_negative(c):
                continue
            row["pairs_legal"] += 1
            why = ineligible(d, i, c, owns_stone, cfg)
            if why:
                row[f"inel_{why}"] += 1
                continue
            sv, cost = sell_value(jokers[i]), cost_of(c)
            eligible.append({"i": i, "slot": k, "sell_key": key_of(jokers[i]), "sell_sid": int(jokers[i]["sort_id"]),
                             "buy_key": key_of(c), "buy_sid": int(c["sort_id"]), "cost": cost, "sell_value": sv,
                             "a": int(g["dollars"]) + sv - cost})
    if not eligible:
        rec.outcome = row["outcome"] = "no_pass"
        return rec
    row["current_attempt"] = 1                       # counted before its preparation (Sol r3 Checked 2)
    try:
        est = Estimator(d, deal, visit, cfg.samples)
        old = np.asarray(scorer(est, d), dtype=float)
        if old.shape != (cfg.samples,) or not np.all(np.isfinite(old)) or not math.isfinite(float(old.mean())):
            raise CurrentFail("non-finite or malformed current-board scores")
    except Exception:  # noqa: BLE001 (any failure of the current board stops the firing, counted)
        row["current_fail"] = 1
        rec.outcome = row["outcome"] = "current_fail"
        return rec
    rec.old, rec.estimator = old, est
    m_old = float(old.mean())
    scored = []
    for p in eligible:
        row["preflight_attempts"] += 1
        iso = isolation() if isolation is not None else None
        try:
            post = pre(d, p["i"], p["buy_sid"], p["a"])
        except Exception:  # noqa: BLE001 (a refused or wrong throwaway trade, counted)
            post = None
        if isolation is not None:
            assert isolation() == iso, f"R: a pre-flight changed the live game or a generator (deal {deal}, visit {visit})"
        p["post"] = post
        rec.pairs.append(p)
        if post is None:
            row["preflight_fail"] += 1
            p["status"] = "preflight_fail"
            continue
        row["preflight_ok"] += 1
        try:
            new = np.asarray(scorer(est, post), dtype=float)
            if new.shape != old.shape:
                raise ScorerFail("malformed replacement scores")
            dk = new - old
            m_new, m_d, sd = float(new.mean()), float(dk.mean()), float(dk.std(ddof=1))
            if not np.all(np.isfinite(new)) or not _finite(m_new, m_d, sd):
                raise ScorerFail("non-finite replacement score or statistic")
            if m_old <= 0:
                stats = None
            else:
                r = m_new / m_old - 1.0
                lb = m_d - cfg.z * sd / math.sqrt(len(dk))
                if not _finite(r, lb):
                    raise ScorerFail("non-finite r or lower bound")
                stats = (r, lb)
        except Exception:  # noqa: BLE001 (replacement scoring failed after a good pre-flight, counted)
            row["scorer_fail"] += 1
            p["status"] = "scorer_fail"
            continue
        p.update(new=new, mean_new=m_new, mean_old=m_old, wins=int((dk > 0).sum()))
        if stats is None:
            row["degenerate"] += 1
            p["status"] = "degenerate"
            continue
        p["r"], p["lb"] = stats
        p["passes"] = bool(p["r"] >= cfg.margin and p["lb"] > 0 and p["a"] >= cfg.reserve)
        p["status"] = "pass" if p["passes"] else "fail"
        row["passing"] += int(p["passes"])
        scored.append(p)
    rank = lambda p: (-p["mean_new"], -p["lb"], p["i"], p["slot"])  # noqa: E731
    passing = sorted((p for p in scored if p["passes"]), key=rank)
    best = passing[0] if passing else (sorted(scored, key=rank)[0] if scored else None)
    if best is not None:
        row.update(best_passes=int(best["passes"]), sell_key=best["sell_key"], sell_index=best["i"],
                   sell_sid=best["sell_sid"], buy_key=best["buy_key"], buy_slot=best["slot"], buy_sid=best["buy_sid"],
                   cost=best["cost"], sell_value=best["sell_value"], a=best["a"], mean_old=round(m_old, 6),
                   mean_new=round(best["mean_new"], 6), r=round(best["r"], 6), lb=round(best["lb"], 6),
                   wins=best["wins"])
    if passing:
        rec.choice = passing[0]
        rec.outcome = row["outcome"] = "swap"
    else:
        rec.outcome = row["outcome"] = "no_pass"
    return rec


# ------------------------------------------------------------------------------------------------ live firing
def _entry(table, t: int, target: int) -> int | None:
    idx = [k for k, fa in enumerate(table) if int(fa.action_type) == t and fa.entity_target == target]
    assert len(idx) <= 1, f"R: several {t}:{target} entries"
    return idx[0] if idx else None


def execute(env, rw, rec: Firing, seed: int, step: int, on_step: Callable | None = None) -> None:
    """The chosen pair on the live game (module docstring, Execution). Raises HalfSwap on a buy refused after the sale,
    AssertionError on any post-swap mismatch."""
    p = rec.choice
    inner = rw.env._inner                                              # noqa: SLF001
    cap0, sc0, ag0 = inner._max_steps, inner._step_count, rw._agent_steps   # noqa: SLF001
    prev = rw.scripted

    def now():
        return rs3.snapshot_of(rw.cache), rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)

    def play(snap, table, a: int) -> str:
        if on_step is not None:
            on_step(snap, table[a])
        inner._max_steps += 1                                          # noqa: SLF001 (kept for the game)
        _, _, term, trunc, info = env.step(a)
        assert not (term or trunc), f"R: a rule step ended the episode (seed {seed}, step {step}, {info})"
        h = rw.cache.game.state_hash()
        rec.steps += 1
        rec.trace.append((a, h))
        return h

    rw.scripted = True
    try:
        snap, table, base = now()
        jk = snap.d["areas"]["jokers"]
        assert p["i"] < len(jk) and int(jk[p["i"]]["sort_id"]) == p["sell_sid"], \
            f"R: the board changed between the decision and the sale (seed {seed}, step {step})"
        e = _entry(table, SELL_JOKER, p["i"])
        assert e is not None and base[e], f"R: SellJoker {p['i']} not legal (seed {seed}, step {step})"
        rec.row["sale_action"], rec.row["sale_hash"] = e, play(snap, table, e)
        snap, table, base = now()
        k2 = rs3.find(snap.d["areas"]["shop_jokers"], p["buy_sid"])
        b = None if k2 is None else _entry(table, BUY, k2)
        if b is None or not base[b]:
            raise HalfSwap(f"R: buy of {p['buy_key']} refused after selling {p['sell_key']} (seed {seed}, step {step})")
        rec.row["buy_action"], rec.row["buy_hash"] = b, play(snap, table, b)
    finally:
        rw.scripted = prev
    after = rs3.snapshot_of(rw.cache).d
    assert rw.scripted is prev, "R: the scripted flag was not restored"
    assert p["buy_sid"] in [int(j["sort_id"]) for j in after["areas"]["jokers"]], f"R: bought joker not held (seed {seed})"
    assert int(after["game"]["dollars"]) == p["a"], f"R: dollars {after['game']['dollars']} != a {p['a']} (seed {seed})"
    assert board_list(after) == board_list(p["post"]), f"R: live board differs from the pre-flight's (seed {seed}, step {step})"
    assert inner._max_steps == cap0 + 2 and inner._step_count == sc0 + 2, \
        f"R: cap {inner._max_steps} (was {cap0}) / base steps {inner._step_count} (was {sc0}) not +2 (seed {seed})"  # noqa: SLF001
    assert rw._agent_steps == ag0, f"R: agent steps changed (seed {seed})"   # noqa: SLF001


def fire(env, rw, seed: int, step: int, visit: int, cfg: Config | None = None, on_step: Callable | None = None) -> Firing:
    """One firing at an agent NextRound in scope (the caller checks `in_scope` and the choice). Scores (read-only,
    isolation asserted), then executes the chosen pair."""
    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    cfg = ACTIVE if cfg is None else cfg
    d = rs3.snapshot_of(rw.cache).d
    table = rw.action_table
    base = np.asarray(rw.env.action_masks(), dtype=bool)
    n = len(d["areas"]["jokers"])
    sellable = [i for i in range(n) if (e := _entry(table, SELL_JOKER, i)) is not None and base[e]]
    game = rw.cache.game
    hidden = pv.gate_j(game)
    stone = pv.owns_stone(game, list(game.hand))
    iso = rss.isolation_state(rw)
    rec = evaluate(d, sellable=sellable, hidden=hidden, owns_stone=stone, deal=seed, visit=visit, cfg=cfg,
                   isolation=lambda: rss.isolation_state(rw))
    assert rss.isolation_state(rw) == iso, f"R: scoring changed the live game or a generator (seed {seed}, step {step})"
    rec.row.update(step=step, blinds_done=ohr.blinds_done(env))
    if rec.outcome == "swap":
        execute(env, rw, rec, seed, step, on_step)
    rec.row["seconds"] = round(time.perf_counter() - t0, 4)
    return rec


# ------------------------------------------------------------------------------------------------ per-game tracker
class Tracker:
    """Per-game R counters (`row_fields`, prefix rao_), the firing log (`log`) and the retention tracker (`track`);
    `reset()` at every game (ShopController.start)."""

    COLUMNS = ("firings", "swaps", "steps", *(f"out_{o}" for o in OUTCOMES), "current_attempts", "current_fails",
               *PAIR_COUNTS)

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.counts = {k: 0 for k in self.COLUMNS}
        self.log: list[dict] = []
        self.track: list[dict] = []
        self._open: dict[int, dict] = {}            # bought sort id -> its track row, while held
        self._sold: list[dict] = []                 # track rows whose sold key may be bought back
        self.seconds = 0.0

    def add(self, rec: Firing) -> None:
        c = self.counts
        c["firings"] += 1
        c[f"out_{rec.outcome}"] += 1
        c["steps"] += rec.steps
        c["swaps"] += int(rec.outcome == "swap" and rec.steps == 2)
        c["current_attempts"] += int(rec.row["current_attempt"])
        c["current_fails"] += int(rec.row["current_fail"])
        for k in PAIR_COUNTS:
            c[k] += int(rec.row[k])
        self.seconds += float(rec.row.get("seconds") or 0.0)
        self.log.append({k: rec.row.get(k, "") for k in LOG_COLUMNS})

    # ---- retention
    def watching(self) -> bool:
        return bool(self._open) or bool(self._sold)

    def swapped(self, rec: Firing, blinds_done: int) -> None:
        """After an executed swap: the sold joker leaves (an R sale if it was R's own earlier buy), the bought one is
        followed from here."""
        p, row = rec.choice, rec.row
        self._remove(p["sell_sid"], "R", PHASE, row["visit"], row["step"], blinds_done)
        t = {k: "" for k in TRACK_COLUMNS}
        t.update(seed=row["seed"], swap_no=len(self.track) + 1, first=int(not self.track), ante=row["ante"],
                 visit=row["visit"], step=row["step"], blinds_done=blinds_done, next_blind_no=blinds_done + 1,
                 sold_key=p["sell_key"], sold_sid=p["sell_sid"], bought_key=p["buy_key"], bought_sid=p["buy_sid"],
                 cost=p["cost"], sell_value=p["sell_value"], a=p["a"], dollars_before=row["dollars"],
                 r=round(p["r"], 6), lb=round(p["lb"], 6), bought_back=0, picked_back=0)
        self.track.append(t)
        self._open[p["buy_sid"]] = t
        self._sold.append(t)

    def _remove(self, sid: int, how: str, phase: str, visit: int, step: int, blinds_done: int) -> None:
        t = self._open.pop(int(sid), None)
        if t is not None:
            t.update(removed_by=how, removed_phase=phase, removed_visit=visit, removed_step=step,
                     removed_blinds_done=blinds_done)

    def before_step(self, phase: str, fa, game, visit: int, step: int, blinds_done: int) -> None:
        """An agent step (play_seed's main loop) about to be taken: a sale of a followed joker; a buy or pick of a sold
        key."""
        t = int(fa.action_type)
        if t == SELL_JOKER and self._open and fa.entity_target is not None:
            jk = list(game.jokers)
            if fa.entity_target < len(jk) and int(jk[fa.entity_target].sort_id) in self._open:
                self._remove(int(jk[fa.entity_target].sort_id), "agent_shop" if phase in SHOP_PHASES else "agent_blind",
                             phase, visit, step, blinds_done)
        if t in (BUY, PICK) and self._sold and fa.entity_target is not None and phase in SHOP_PHASES:
            pool = list(game.shop_jokers if t == BUY else game.pack_cards)
            if fa.entity_target < len(pool):
                key = str(pool[fa.entity_target].key)
                for r in self._sold:
                    col = "bought_back" if t == BUY else "picked_back"
                    if r["sold_key"] == key and not r[col]:
                        r[col], r[f"{col}_step"] = 1, step

    def after_step(self, game, phase: str, visit: int, step: int, blinds_done: int) -> None:
        """Any followed joker no longer on the board without a recorded sale: destroyed or gone."""
        if not self._open:
            return
        held = {int(j.sort_id) for j in game.jokers}
        for sid in [s for s in self._open if s not in held]:
            self._remove(sid, "destroyed", phase, visit, step, blinds_done)

    def finish(self, blinds_done: int) -> None:
        for t in self.track:
            t["end_blinds_done"] = blinds_done
        self._open.clear()
        self._sold.clear()

    def row_fields(self) -> dict[str, Any]:
        return {**{f"rao_{k}": v for k, v in self.counts.items()}, "rao_seconds": round(self.seconds, 4)}
