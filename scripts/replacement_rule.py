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
from dataclasses import asdict, dataclass, field, replace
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
ANTES_78 = (4, 5, 6, 7, 8)                 # Round 27 RR78: RR at every agent shop exit of Antes 4-8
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
R_FIELDS = ("seed", "ante", "visit", "step", "blinds_done", "dollars", "n_jokers", "slots", "n_offers", "outcome",
            "current_attempt", "current_fail", *PAIR_COUNTS, "best_passes", "sell_key", "sell_index", "sell_sid",
            "buy_key", "buy_slot", "buy_sid", "cost", "sell_value", "a", "mean_old", "mean_new", "r", "lb", "wins",
            "seconds", "sale_action", "sale_hash", "buy_action", "buy_hash")
#: shop25 (shop25_plan.md section 3, Logs): the firing boundary, logging only. `events_before` = the length of the
#: game's event list when the firing starts (-1: no event list); `hash_before` = the live game's state hash before any
#: rule action. R's behaviour is unchanged (shop25 test 1).
BOUNDARY = ("events_before", "hash_before")
LOG_COLUMNS = (*R_FIELDS, *BOUNDARY)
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


def in_scope(phase: str, d: dict[str, Any], antes: tuple[int, ...] = ANTES) -> bool:
    return phase == PHASE and int((d.get("round_resets") or {}).get("ante", 0) or 0) in antes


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


STATE_SEED_TAG = "shop26"


def state_seed(d: dict[str, Any]) -> int:
    """shop26 draw seed from the game state alone (stageB_prereg.md section 2): the first 8 bytes, big-endian, of
    sha256("shop26|<run.seed>|<game.round>"). Never Python's per-process `hash()`; no visit counter."""
    key = hashlib.sha256(f"{STATE_SEED_TAG}|{d['run']['seed']}|{int(d['game']['round'])}".encode("utf-8")).digest()
    return int.from_bytes(key[:8], "big")


def neutral(d: dict[str, Any]) -> dict[str, Any]:
    """shop26 neutral first-hand snapshot: a copy of `d` with every hand type's `played_this_round` at 0 (a fresh
    round's hand-history field; Card Sharp reads it). `ShopBoard` resets `current_round` itself; nothing else changes."""
    out = dict(d)
    out["hands"] = {k: dict(h, played_this_round=0) for k, h in d["hands"].items()}
    return out


class Estimator:
    """R's board scorer for one firing: the current snapshot's public pool and draws, the board RNG seeds. `scores(base)`
    scores one base snapshot (the current one, or a pre-flight's post-trade dict). Raises on any failure; the caller
    classifies it."""

    def __init__(self, d: dict[str, Any], deal: int, visit: int, samples: int = CONFIG.samples) -> None:
        self._setup(d, int(deal) * 100 + int(visit), samples)

    @classmethod
    def from_state(cls, d: dict[str, Any], samples: int = CONFIG.samples) -> "Estimator":
        """shop26 (stageB_prereg.md section 2): the same estimator seeded from the game state alone (`state_seed`), so
        the evaluation route and a training layer draw the same hands with no visit counter."""
        est = cls.__new__(cls)
        est._setup(d, state_seed(d), samples)
        return est

    def _setup(self, d: dict[str, Any], seed: int, samples: int) -> None:
        bad = invariant_failures(d)
        if bad:
            raise CurrentFail("current base: " + "; ".join(bad))
        self.pool = pool_of(d)
        self.pad = pad_template(self.pool)
        if self.pad is None:
            raise CurrentFail("no non-Stone card for the pad template")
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
        return self._score(base, jokers)

    def scores_in_order(self, base: dict[str, Any], jokers: list[dict[str, Any]]) -> np.ndarray:
        """shop26 (stageB_prereg.md section 2): `base` scored with its jokers in the given order (no `ao_order`), on
        this firing's draws and board seeds. The caller passes `neutral(base)` for a first-hand reading."""
        bad = invariant_failures(base)
        if bad:
            raise ScorerFail("base: " + "; ".join(bad))
        return self._score(base, list(jokers))

    def _score(self, base: dict[str, Any], jokers: list[dict[str, Any]]) -> np.ndarray:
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
                   mean_new=round(best["mean_new"], 6), r=float(best["r"]), lb=float(best["lb"]),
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


def decide(env, rw, seed: int, step: int, visit: int, cfg: Config | None = None) -> Firing:
    """R's decision on the live exit, read-only (isolation asserted): the base-mask `sellable`, gate J and the Stone
    check read from the live game, then `evaluate`. `fire` executes what this returns; Round 33's shadow only reads it."""
    import rust_scripted_shop as rss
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
    return rec


def fire(env, rw, seed: int, step: int, visit: int, cfg: Config | None = None, on_step: Callable | None = None) -> Firing:
    """One firing at an agent NextRound in scope (the caller checks `in_scope` and the choice): `decide`, then the
    chosen pair executed."""
    t0 = time.perf_counter()
    rec = decide(env, rw, seed, step, visit, cfg)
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
                 r=float(p["r"]), lb=float(p["lb"]), bought_back=0, picked_back=0)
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


# ================================================================================================ shop22 rule RB
# notes/decisions/rust_port/shop22_plan.md section 3 (frozen 18 Nov 2026; Sol plan r1-r3, sections 12 and 12b). RB is
# R with one switch, the blind each board is scored against: B = round_resets.blind_choices.Boss at the exit. Everything
# above (R, `evaluate`, `Estimator`, `fire`, `Tracker`, `config`) is unchanged; RB's code is added beside it.
#
# **Board builder** (`boss_spec`, `apply_boss`; production never steps SelectBlind). Per board (the current one and
# every post-trade board, each from its own base): a board holding a non-debuffed Chicot disables B (`disabled`), and
# a disabled boss gives R's neutral board (no record, no flags, no size change). Else `active`: the blind record the
# engine holds for B at the first decision of B's round (`boss_record`: key, boss, disabled False, chips at the ante,
# mult, dollars, prepped False, triggered False, empty Eye / Mouth history, Water's discards_sub, Needle's hands_sub;
# the frozen table `BOSS_TABLE`); each pool card's debuff flag by B's rule (`boss_flag`: Head / Goad / Club / Window by
# the engine's `is_suit(suit, bypass_debuff=true, flush_calc=false, smeared)`, Plant by `is_face(true, pareidolia)`,
# Pillar by the public `ability.played_this_ante`); hand size = the base's own `game.hand_size` minus 1 for Manacle.
# The round counters stay R's neutral ones (ShopBoard); `preview_play` applies Flint, Psychic, Arm, Ox, Hook and Tooth
# itself on the board's NOPEEK RNG. Pads (ShopBoard's inert deck fillers) are not pool cards: no flag.
#
# **Pool** (`BossEstimator`): R's scrubbed pool and R's index draws; under an active Pillar the pool is re-sorted,
# stably, by (public_key, played_this_ante), the sort ids reassigned as R does and the pad template taken from it.
#
# **One firing** (`evaluate_rb`): R's gates and pairs; then the schedule of section 3: both current boards (RB's and
# the shadow R's, each its own estimator) are attempted; if either fails the firing is tainted and stops (no
# pre-flight, no swap). Else every eligible pair gets one shared pre-flight and, after a good one, both scorers attempt
# the replacement board independently. RB executes its best passing pair (R's decision rule); the shadow's decision is
# recorded beside it. Divergent = RB's executed outcome differs from the shadow's (`rb_only`, `r_only`, `other_pair`,
# pairs by (held sort id, offer sort id)); a tainted firing is never divergent.
RB_VERSION = 1
#: the 23 non-showdown bosses (the bosses of Antes 4-6) from the pinned engine's blind table
#: (crates/jackdaw-data/src/generated.rs at cb107f4d): key -> (name, mult, dollars, debuff rule)
BOSS_TABLE: dict[str, tuple[str, float, float, tuple | None]] = {
    "bl_hook": ("The Hook", 2.0, 5.0, None), "bl_ox": ("The Ox", 2.0, 5.0, None),
    "bl_house": ("The House", 2.0, 5.0, None), "bl_wall": ("The Wall", 4.0, 5.0, None),
    "bl_wheel": ("The Wheel", 2.0, 5.0, None), "bl_arm": ("The Arm", 2.0, 5.0, None),
    "bl_club": ("The Club", 2.0, 5.0, ("suit", "Clubs")), "bl_fish": ("The Fish", 2.0, 5.0, None),
    "bl_psychic": ("The Psychic", 2.0, 5.0, None), "bl_goad": ("The Goad", 2.0, 5.0, ("suit", "Spades")),
    "bl_water": ("The Water", 2.0, 5.0, None), "bl_window": ("The Window", 2.0, 5.0, ("suit", "Diamonds")),
    "bl_manacle": ("The Manacle", 2.0, 5.0, None), "bl_eye": ("The Eye", 2.0, 5.0, None),
    "bl_mouth": ("The Mouth", 2.0, 5.0, None), "bl_plant": ("The Plant", 2.0, 5.0, ("face",)),
    "bl_serpent": ("The Serpent", 2.0, 5.0, None), "bl_pillar": ("The Pillar", 2.0, 5.0, ("pillar",)),
    "bl_needle": ("The Needle", 1.0, 5.0, None), "bl_head": ("The Head", 2.0, 5.0, ("suit", "Hearts")),
    "bl_tooth": ("The Tooth", 2.0, 5.0, None), "bl_flint": ("The Flint", 2.0, 5.0, None),
    "bl_mark": ("The Mark", 2.0, 5.0, None)}
#: bosses that change no round-start one-hand score under R's neutral counters (plan section 3, test 3)
NEUTRAL_BOSSES = ("bl_water", "bl_needle", "bl_wall", "bl_house", "bl_fish", "bl_wheel", "bl_mark", "bl_mouth", "bl_eye",
                  "bl_serpent")
RED_SUITS = ("Hearts", "Diamonds")
#: RB's swap steps carry R's rule label in the event stream, so a swap both arms make gives equal events (the prefix
#: check compares the first `events_before` events exactly)
RULE_LABEL = "RAO"
#: tests only (the null control, plan test 1): False gives R's neutral board for every B. rust_shop_panel refuses to
#: play an RB arm unless it is True.
RB_BUILDER = True

RB_OUTCOMES = ("free_slot", "no_offer", "hidden", "stone", "current_fail", "shadow_current_fail", "no_pass", "swap")
#: the shadow's outcome: R's outcomes; `scorer_fail` when a shadow replacement board failed (a failed shadow is never
#: recorded as a plain "none"); `not_reached` when RB's current board failed and the firing stopped before the shadow
#: decided (its current board was still attempted). `shadow_decision` is R's own decision at the firing (what the RAO
#: arm's R does at the same state, a failed pair skipped as R skips it); '' when not reached.
SHADOW_OUTCOMES = (*OUTCOMES, "scorer_fail", "not_reached")
DIVERGENCE = ("rb_only", "r_only", "other_pair")
ATTEMPTS = ("rb_current_attempts", "shadow_current_attempts", "preflight_attempts", "rb_scorer_attempts",
            "shadow_scorer_attempts")
FAILURES = ("current_fail", "shadow_current_fail", "preflight_fail", "scorer_fail", "shadow_scorer_fail")
RB_PAIR_COUNTS = ("pairs_legal", *(f"inel_{r}" for r in REASONS), "preflight_ok", "degenerate", "passing",
                  "shadow_degenerate", "shadow_passing")
RB_LOG_COLUMNS = ("seed", "ante", "visit", "step", "blinds_done", "events_before", "dollars", "n_jokers", "slots",
                  "n_offers", "boss", "boss_active", "boss_disabled", "pillar_pool", "boss_changed", "boss_met",
                  "outcome", "shadow_outcome", "shadow_decision", "divergence", "raw_divergence", "tainted", *ATTEMPTS,
                  *FAILURES,
                  *RB_PAIR_COUNTS, "best_passes", "sell_key", "sell_index", "sell_sid", "buy_key", "buy_slot", "buy_sid",
                  "cost", "sell_value", "a", "mean_old", "mean_new", "r", "lb", "wins", "shadow_sell_key",
                  "shadow_sell_sid", "shadow_buy_key", "shadow_buy_sid", "shadow_mean_old", "shadow_mean_new",
                  "shadow_r", "shadow_lb", "seconds", "sale_action", "sale_hash", "buy_action", "buy_hash")


def boss_table_digest() -> str:
    return hashlib.sha256(json.dumps({k: list(v[:3]) + [list(v[3]) if v[3] else None] for k, v in BOSS_TABLE.items()},
                                     sort_keys=True).encode()).hexdigest()


def rb_config(cfg: Config = CONFIG) -> dict[str, Any]:
    """RB's identity block: R's config (its digest included) plus the boss-rule table and the builder's contract."""
    body = {"version": RB_VERSION, "r": config(cfg), "boss_table": {k: [v[0], v[1], v[2], list(v[3]) if v[3] else None]
                                                                    for k, v in BOSS_TABLE.items()},
            "boss_table_sha256": boss_table_digest(), "neutral_bosses": list(NEUTRAL_BOSSES),
            "boss": "round_resets.blind_choices.Boss at the exit",
            "disabled": "a non-debuffed j_chicot on the board: R's neutral board",
            "record": "first-decision record: key, boss True, disabled False, chips at the ante, mult, dollars, prepped "
                      "False, triggered False, empty eye_hands / mouth_hand, Water discards_sub, Needle hands_sub",
            "flags": "suit bosses: is_suit(bypass_debuff, not flush_calc, smeared); Plant: is_face(true, pareidolia); "
                     "Pillar: ability.played_this_ante; pool cards only",
            "hand_size": "the base's own game.hand_size, minus 1 for an active Manacle",
            "pillar_pool": "active Pillar: R's pool stably re-sorted by (public_key, played_this_ante), sort ids "
                           "reassigned, pad from it",
            "schedule": "both current boards, then one shared pre-flight per pair, both replacement scorers",
            "shadow": "R's decision at the same firing, own estimator, same samples and pre-flights",
            "rule_label": RULE_LABEL, "outcomes": list(RB_OUTCOMES), "shadow_outcomes": list(SHADOW_OUTCOMES),
            "divergence": list(DIVERGENCE), "owner": "Round 23, shop22_plan.md section 3, Sol plan r1-r3"}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def boss_of(d: dict[str, Any]) -> str:
    """B: the boss named at the exit (round_resets.blind_choices.Boss)."""
    return str(d["round_resets"]["blind_choices"]["Boss"])


def _held(base: dict[str, Any], jokers: list[dict[str, Any]] | None, center: str) -> bool:
    """The engine's `has_joker_center`: a non-debuffed card with that center in the jokers or the consumables."""
    jk = base["areas"]["jokers"] if jokers is None else jokers
    return any(str(c.get("center")) == center and not c.get("debuff") for c in
               [*jk, *(base["areas"].get("consumables") or [])])


@dataclass(frozen=True)
class BossSpec:
    """RB's view of one board: B, whether it is active, the record, the flag rule and the size change."""
    key: str
    active: bool
    disabled: bool
    record: dict | None = None
    rule: tuple | None = None
    smeared: bool = False
    pareidolia: bool = False
    size_delta: int = 0


def boss_record(key: str, base: dict[str, Any]) -> dict[str, Any]:
    """The record the engine holds for an active B at the first decision of B's round (blind.rs set_blind; prepped is
    cleared by the first draw)."""
    if key not in BOSS_TABLE:
        raise ValueError(f"RB: no boss-table entry for {key!r}")
    _, mult, dollars, _ = BOSS_TABLE[key]
    rr = base["round_resets"]
    nbr = ((base.get("modifiers") or {}).get("no_blind_reward") or {})
    rec = {"key": key, "chips": float(rs3.blind_chips(key, rr["ante"], rs3._scaling(base), rs3._ante_scaling(base))),   # noqa: SLF001
           "mult": mult, "dollars": 0.0 if isinstance(nbr, dict) and nbr.get("Boss") else dollars, "boss": True,
           "disabled": False, "triggered": False, "prepped": False, "eye_hands": [], "mouth_hand": None,
           "discards_sub": None, "hands_sub": None}
    if key == "bl_water":                    # new_round_body: discards_left = max(round_resets + round_bonus, 0)
        rb = base.get("round_bonus") or {}
        rec["discards_sub"] = max(rr["discards"] + rb.get("discards", 0), 0)
    elif key == "bl_needle":
        rec["hands_sub"] = rr["hands"] - 1
    return rec


def boss_spec(key: str, base: dict[str, Any], jokers: list[dict[str, Any]] | None = None) -> BossSpec:
    """RB's spec for a board of `base` with `jokers` (default the base's). Raises on an unknown B."""
    if key not in BOSS_TABLE:
        raise ValueError(f"RB: no boss-table entry for {key!r}")
    if _held(base, jokers, "j_chicot"):
        return BossSpec(key, active=False, disabled=True)
    return BossSpec(key, active=True, disabled=False, record=boss_record(key, base), rule=BOSS_TABLE[key][3],
                    smeared=_held(base, jokers, "j_smeared"), pareidolia=_held(base, jokers, "j_pareidolia"),
                    size_delta=-1 if key == "bl_manacle" else 0)


NEUTRAL_SPEC = BossSpec("", active=False, disabled=False)


def _is_stone(c: dict) -> bool:
    return str(c.get("center")) == "m_stone"


def is_suit_boss(c: dict, suit: str, smeared: bool) -> bool:
    """card.rs `is_suit(suit, bypass_debuff=true, flush_calc=false, smeared) == Some(true)` on a card dict."""
    b = c.get("base")
    if not b:
        return False
    if _is_stone(c):
        return False
    if str(c.get("center")) == "m_wild":
        return True
    if smeared and (b["suit"] in RED_SUITS) == (suit in RED_SUITS):
        return True
    return b["suit"] == suit


def is_face_boss(c: dict, pareidolia: bool) -> bool:
    """card.rs `is_face(from_boss=true, pareidolia)`: get_id in 11..13 (a Stone has none unless vampired), or
    Pareidolia."""
    if pareidolia:
        return True
    if _is_stone(c) and not c.get("vampired"):
        return False
    b = c.get("base")
    return bool(b) and 11 <= int(b["id"]) <= 13


def boss_flag(c: dict, spec: BossSpec) -> bool:
    """The debuff flag B's rule gives card `c` (blind.rs debuff_card_at); False when inactive or ruleless."""
    if not spec.active or spec.rule is None:
        return False
    kind = spec.rule[0]
    if kind == "suit":
        return is_suit_boss(c, spec.rule[1], spec.smeared)
    if kind == "face":
        return is_face_boss(c, spec.pareidolia)
    if kind == "pillar":
        return bool((c.get("ability") or {}).get("played_this_ante"))
    raise ValueError(f"RB: unknown debuff rule {spec.rule!r}")


def apply_boss(board: dict[str, Any], spec: BossSpec, n_pads: int = 0) -> None:
    """Write an active spec on a ShopBoard board dict (its own fresh dict): the record, and the flags on the hand and
    the deck's pool cards (the last `n_pads` deck cards are pads, left alone). The size is the caller's."""
    if not spec.active:
        return
    board["blind"] = dict(spec.record)
    areas = board["areas"]
    deck = list(areas["deck"])
    k = len(deck) - int(n_pads)
    board["areas"] = dict(areas, hand=[dict(c, debuff=boss_flag(c, spec)) for c in areas["hand"]],
                          deck=[dict(c, debuff=boss_flag(c, spec)) for c in deck[:k]] + deck[k:])


def pillar_pool(pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """R's pool re-sorted, stably, by (public_key, played_this_ante), the sort ids reassigned in order (plan section 3
    item 5)."""
    sids = sorted(int(c["sort_id"]) for c in pool)
    out = [dict(c) for c in sorted(pool, key=lambda c: (pv.public_key(c),
                                                       bool((c.get("ability") or {}).get("played_this_ante"))))]
    for c, s in zip(out, sids):
        c["sort_id"] = s
    return out


class BossEstimator(Estimator):
    """RB's board scorer for one firing: R's estimator (pool, index draws, seeds) with the boss builder; under an
    active Pillar its own re-sorted pool. Never shares a combos cache with the shadow's Estimator."""

    def __init__(self, d: dict[str, Any], deal: int, visit: int, samples: int = CONFIG.samples,
                 builder: bool | None = None) -> None:
        super().__init__(d, deal, visit, samples)
        self.builder = RB_BUILDER if builder is None else bool(builder)
        self.boss = boss_of(d)
        self.current = self.spec(d, list(d["areas"]["jokers"]))
        self.pillar = bool(self.current.active and self.boss == "bl_pillar")
        if self.pillar:
            self.pool = pillar_pool(self.pool)
            self.pad = pad_template(self.pool)
            if self.pad is None:
                raise CurrentFail("no non-Stone card for the pad template")

    def spec(self, base: dict[str, Any], jokers: list[dict[str, Any]]) -> BossSpec:
        return boss_spec(self.boss, base, jokers) if self.builder else NEUTRAL_SPEC

    def board_size(self, base: dict[str, Any], spec: BossSpec) -> int:
        return max(1, min(int(base["game"]["hand_size"]) + spec.size_delta, self.max_size))

    def scores(self, base: dict[str, Any]) -> np.ndarray:
        bad = invariant_failures(base)
        if bad:
            raise ScorerFail("base: " + "; ".join(bad))
        jokers, _ = ao_order(base)
        spec = self.spec(base, jokers)
        if bool(spec.active and self.boss == "bl_pillar") != self.pillar:
            raise ScorerFail("Pillar's activity differs from the current board's (its pool would differ)")
        sb = self.shop_board(base)
        size = self.board_size(base, spec)
        hands, normal = base["hands"], base["game"]["probabilities_normal"]
        control = None
        if spec.active:
            def control(bd, ctx, _s=spec):
                apply_boss(bd, _s, ctx["pads"])
        out = np.empty(len(self.draws))
        for k, draw in enumerate(self.draws):
            out[k] = sb.best(draw[:size], self.combos(k, size), jokers, hands, size, normal,
                             f"NOPEEK{self.seed_base + k}", control)
        self.boards += 1
        if not np.all(np.isfinite(out)):
            raise ScorerFail("non-finite board score")
        return out


def _pair_stats(p: dict, new, old: np.ndarray, m_old: float, cfg: Config) -> dict:
    """R's per-pair statistics (as `evaluate`): raises ScorerFail on a malformed or non-finite value; status
    `degenerate` for a finite mean(old) <= 0, else `pass` / `fail`."""
    new = np.asarray(new, dtype=float)
    if new.shape != old.shape:
        raise ScorerFail("malformed replacement scores")
    dk = new - old
    m_new, m_d, sd = float(new.mean()), float(dk.mean()), float(dk.std(ddof=1))
    if not np.all(np.isfinite(new)) or not _finite(m_new, m_d, sd):
        raise ScorerFail("non-finite replacement score or statistic")
    out = {"new": new, "mean_new": m_new, "mean_old": m_old, "wins": int((dk > 0).sum())}
    if m_old <= 0:
        return {**out, "status": "degenerate", "passes": False}
    r = m_new / m_old - 1.0
    lb = m_d - cfg.z * sd / math.sqrt(len(dk))
    if not _finite(r, lb):
        raise ScorerFail("non-finite r or lower bound")
    passes = bool(r >= cfg.margin and lb > 0 and p["a"] >= cfg.reserve)
    return {**out, "r": r, "lb": lb, "passes": passes, "status": "pass" if passes else "fail"}


def _rank(p: dict):
    return (-p["mean_new"], -p["lb"], p["i"], p["slot"])


def _decide(pairs: list[dict], side: str) -> tuple[dict | None, dict | None]:
    """(the executed pair, the best pair for the log) of one scorer, R's rule: the passing pair with the highest
    mean(new), then lb, lower i, lower slot; no passing pair: none executed, the best scored pair logged."""
    scored = [{**p, **p[side]} for p in pairs if (p.get(side) or {}).get("status") in ("pass", "fail")]
    passing = sorted((p for p in scored if p["passes"]), key=_rank)
    best = passing[0] if passing else (sorted(scored, key=_rank)[0] if scored else None)
    return (passing[0] if passing else None), best


def _check_current(old, cfg: Config) -> np.ndarray:
    old = np.asarray(old, dtype=float)
    if old.shape != (cfg.samples,) or not np.all(np.isfinite(old)) or not math.isfinite(float(old.mean())):
        raise CurrentFail("non-finite or malformed current-board scores")
    return old


def divergence_of(rb_choice: dict | None, sh_choice: dict | None) -> str:
    """'' (same outcome), `rb_only`, `r_only` or `other_pair`; pairs by (held sort id, offer sort id)."""
    if rb_choice is None and sh_choice is None:
        return ""
    if sh_choice is None:
        return "rb_only"
    if rb_choice is None:
        return "r_only"
    same = (rb_choice["sell_sid"], rb_choice["buy_sid"]) == (sh_choice["sell_sid"], sh_choice["buy_sid"])
    return "" if same else "other_pair"


def evaluate_rb(d: dict[str, Any], *, sellable, hidden: bool, owns_stone: bool, deal: int, visit: int,
                cfg: Config | None = None, isolation: Callable[[], Any] | None = None,
                rb_scorer: Callable[[Estimator, dict], np.ndarray] | None = None,
                shadow_scorer: Callable[[Estimator, dict], np.ndarray] | None = None,
                pre: Callable[[dict, int, int, int], dict] | None = None, builder: bool | None = None) -> Firing:
    """RB's decision and the shadow R's on snapshot `d` (no live step; module section shop22). `rb_scorer` /
    `shadow_scorer` / `pre` replace the scorers and the pre-flight (tests: forced failures). `rec.choice` is RB's
    executed pair; `rec.shadow` the shadow's (None: no swap)."""
    cfg = ACTIVE if cfg is None else cfg
    rb_scorer = rb_scorer or (lambda est, base: est.scores(base))
    shadow_scorer = shadow_scorer or (lambda est, base: est.scores(base))
    pre = pre or preflight
    g, areas = d["game"], d["areas"]
    jokers = list(areas["jokers"])
    slots = int(g.get("joker_slots", 5))
    offers = [(k, c) for k, c in enumerate(areas["shop_jokers"]) if is_joker_offer(c)]
    rec = Firing()
    rec.shadow = None
    rec.rb_estimator = rec.shadow_estimator = None
    row = {k: "" for k in RB_LOG_COLUMNS}
    row.update(seed=int(deal), ante=int(d["round_resets"]["ante"]), visit=int(visit), dollars=int(g["dollars"]),
               n_jokers=len(jokers), slots=slots, n_offers=len(offers), boss=str(d["round_resets"]["blind_choices"].get(
                   "Boss", "")), boss_active=0, boss_disabled=0, pillar_pool=0, boss_changed=0, tainted=0,
               best_passes=0, **{k: 0 for k in (*ATTEMPTS, *FAILURES, *RB_PAIR_COUNTS)})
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
        row["outcome"] = row["shadow_outcome"] = row["shadow_decision"] = rec.outcome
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
        rec.outcome = row["outcome"] = row["shadow_outcome"] = row["shadow_decision"] = "no_pass"
        return rec
    # both current boards are attempted (section 3 schedule)
    row["rb_current_attempts"] = 1
    old_rb = est_rb = None
    try:
        est_rb = BossEstimator(d, deal, visit, cfg.samples, builder)
        row.update(boss_active=int(est_rb.current.active), boss_disabled=int(est_rb.current.disabled),
                   pillar_pool=int(est_rb.pillar))
        old_rb = _check_current(rb_scorer(est_rb, d), cfg)
    except Exception:  # noqa: BLE001 (RB's current board failed: counted, the firing stops)
        row["current_fail"] = 1
    row["shadow_current_attempts"] = 1
    old_sh = est_sh = None
    try:
        est_sh = Estimator(d, deal, visit, cfg.samples)
        old_sh = _check_current(shadow_scorer(est_sh, d), cfg)
    except Exception:  # noqa: BLE001 (the shadow's current board failed: counted, the firing stops)
        row["shadow_current_fail"] = 1
    rec.rb_estimator, rec.shadow_estimator = est_rb, est_sh
    if row["current_fail"] or row["shadow_current_fail"]:
        row["tainted"] = 1
        rec.outcome = row["outcome"] = "current_fail" if row["current_fail"] else "shadow_current_fail"
        row["shadow_outcome"] = "current_fail" if row["shadow_current_fail"] else "not_reached"
        row["shadow_decision"] = "current_fail" if row["shadow_current_fail"] else ""
        return rec
    rec.old, rec.shadow_old = old_rb, old_sh
    changed = not np.array_equal(old_rb, old_sh)
    m_rb, m_sh = float(old_rb.mean()), float(old_sh.mean())
    for p in eligible:
        row["preflight_attempts"] += 1
        iso = isolation() if isolation is not None else None
        try:
            post = pre(d, p["i"], p["buy_sid"], p["a"])
        except Exception:  # noqa: BLE001 (a refused or wrong throwaway trade, counted once for both scorers)
            post = None
        if isolation is not None:
            assert isolation() == iso, f"RB: a pre-flight changed the live game or a generator (deal {deal}, visit {visit})"
        p["post"] = post
        rec.pairs.append(p)
        if post is None:
            row["preflight_fail"] += 1
            p["status"] = "preflight_fail"
            continue
        row["preflight_ok"] += 1
        p["status"] = "scored"
        row["rb_scorer_attempts"] += 1
        try:
            p["rb"] = _pair_stats(p, rb_scorer(est_rb, post), old_rb, m_rb, cfg)
        except Exception:  # noqa: BLE001 (RB's replacement board failed, counted; the shadow still scores)
            row["scorer_fail"] += 1
            p["rb"] = {"status": "scorer_fail"}
        row["shadow_scorer_attempts"] += 1
        try:
            p["sh"] = _pair_stats(p, shadow_scorer(est_sh, post), old_sh, m_sh, cfg)
        except Exception:  # noqa: BLE001 (the shadow's replacement board failed, counted; never a "none")
            row["shadow_scorer_fail"] += 1
            p["sh"] = {"status": "scorer_fail"}
        for side, deg, pas in (("rb", "degenerate", "passing"), ("sh", "shadow_degenerate", "shadow_passing")):
            row[deg] += int(p[side]["status"] == "degenerate")
            row[pas] += int(p[side]["status"] == "pass")
        if "new" in p["rb"] and "new" in p["sh"] and not np.array_equal(p["rb"]["new"], p["sh"]["new"]):
            changed = True
    row["boss_changed"] = int(changed)
    row["tainted"] = int(any(row[k] for k in FAILURES))          # the shared pre-flight's failure taints it too
    choice, best = _decide(rec.pairs, "rb")
    sh_choice, sh_best = _decide(rec.pairs, "sh")
    if best is not None:
        row.update(best_passes=int(best["passes"]), sell_key=best["sell_key"], sell_index=best["i"],
                   sell_sid=best["sell_sid"], buy_key=best["buy_key"], buy_slot=best["slot"], buy_sid=best["buy_sid"],
                   cost=best["cost"], sell_value=best["sell_value"], a=best["a"], mean_old=round(m_rb, 6),
                   mean_new=round(best["mean_new"], 6), r=float(best["r"]), lb=float(best["lb"]), wins=best["wins"])
    if sh_best is not None:
        row.update(shadow_mean_old=round(m_sh, 6), shadow_mean_new=round(sh_best["mean_new"], 6),
                   shadow_r=float(sh_best["r"]), shadow_lb=float(sh_best["lb"]))
    if sh_choice is not None:
        row.update(shadow_sell_key=sh_choice["sell_key"], shadow_sell_sid=sh_choice["sell_sid"],
                   shadow_buy_key=sh_choice["buy_key"], shadow_buy_sid=sh_choice["buy_sid"])
    rec.choice, rec.shadow = choice, sh_choice
    rec.outcome = row["outcome"] = "swap" if choice is not None else "no_pass"
    row["shadow_decision"] = "swap" if sh_choice is not None else "no_pass"
    row["shadow_outcome"] = "scorer_fail" if row["shadow_scorer_fail"] else row["shadow_decision"]
    raw = divergence_of(choice, sh_choice)
    row["raw_divergence"] = raw
    row["divergence"] = "" if row["tainted"] else raw
    return rec


def fire_rb(env, rw, seed: int, step: int, visit: int, cfg: Config | None = None, on_step: Callable | None = None,
            events_before: int = -1) -> Firing:
    """RB's firing at an agent NextRound in scope (as `fire`): scores (read-only, isolation asserted), then executes
    RB's chosen pair with R's executor. `events_before`: the length of the game's event list at the firing's start
    (-1: no event list)."""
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
    rec = evaluate_rb(d, sellable=sellable, hidden=hidden, owns_stone=stone, deal=seed, visit=visit, cfg=cfg,
                      isolation=lambda: rss.isolation_state(rw))
    assert rss.isolation_state(rw) == iso, f"RB: scoring changed the live game or a generator (seed {seed}, step {step})"
    rec.row.update(step=step, blinds_done=ohr.blinds_done(env), events_before=int(events_before))
    if rec.outcome == "swap":
        execute(env, rw, rec, seed, step, on_step)
    rec.row["seconds"] = round(time.perf_counter() - t0, 4)
    return rec


def recorder_blinds(env) -> list[dict] | None:
    """The BlindRecorder's blind rows in the wrapper stack (None when there is none)."""
    e = env
    while e is not None:
        if type(e).__name__ == "BlindRecorder":
            return list(e.blinds)
        e = getattr(e, "env", None)
    return None


class RBTracker(Tracker):
    """Per-game RB counters (row fields prefixed rb_), the firing log `rb_log` (RB_LOG_COLUMNS) and the retention
    tracker `rb_track` (as `rao_track`)."""

    COLUMNS = ("firings", "swaps", "steps", *(f"out_{o}" for o in RB_OUTCOMES), "divergent",
               *(f"div_{t}" for t in DIVERGENCE), "tainted", "boss_changed", *ATTEMPTS, *FAILURES, *RB_PAIR_COUNTS)

    def add(self, rec: Firing) -> None:
        c, row = self.counts, rec.row
        c["firings"] += 1
        c[f"out_{rec.outcome}"] += 1
        c["steps"] += rec.steps
        c["swaps"] += int(rec.outcome == "swap" and rec.steps == 2)
        c["divergent"] += int(bool(row["divergence"]))
        if row["divergence"]:
            c[f"div_{row['divergence']}"] += 1
        c["tainted"] += int(row["tainted"])
        c["boss_changed"] += int(row["boss_changed"])
        for k in (*ATTEMPTS, *FAILURES, *RB_PAIR_COUNTS):
            c[k] += int(row[k])
        self.seconds += float(row.get("seconds") or 0.0)
        self.log.append({k: row.get(k, "") for k in RB_LOG_COLUMNS})

    def finish(self, blinds_done: int, blinds: list[dict] | None = None) -> None:
        """Game end: the tracked swaps' horizon, and each firing's `boss_met`, the key of the first Boss blind entered
        after it ('' when the game ended first or no recorder rows are given)."""
        super().finish(blinds_done)
        for e in self.log:
            b = int(e["blinds_done"]) if str(e.get("blinds_done", "")).lstrip("-").isdigit() else -1
            met = next((x for x in (blinds or []) if int(x["blind_no"]) > b and x.get("slot") == "Boss"), None)
            e["boss_met"] = "" if met is None else str(met.get("blind_key", ""))

    def row_fields(self) -> dict[str, Any]:
        return {**{(k if k.startswith("rb_") else f"rb_{k}"): v for k, v in self.counts.items()},
                "rb_seconds": round(self.seconds, 4)}


# ================================================================================================ shop25 rule RR
# notes/decisions/rust_port/shop25_plan.md section 3 (frozen 19 Nov 2026, sha256 9a830a89; council Sol r1-r3 + Opus
# r1-r2, section 12). RR = R plus up to 5 score-checked rerolls at the same exit. R (`evaluate`, `execute`, `Estimator`,
# `config`) is unchanged; RR wraps it.
#
# **One firing** (`fire_rr`, at the agent's greedy NextRound in R's scope, before AO): k = 0 is an R evaluation exactly
# as frozen (same estimator seeds deal x 100 + visit). `swap`: R's executor, stop. `free_slot` / `hidden` / `stone` /
# `current_fail`: stop (`outcome`). Any `preflight_fail` or `scorer_fail` in the evaluation (and no swap): stop
# (`failure`, fail closed). `no_offer` with gate J hidden, or a Stone owned with a held STONE_SUPPRESS joker: stop
# (`guard`; R returns `no_offer` before those checks). Else (`no_pass` / `no_offer`) the reroll gate (`reroll_stop`, in
# this order): a class C joker held (Bull, Bootstraps) -> `cash_joker`; `max_rerolls` already made at this exit ->
# `cap5`; the unique Reroll entry (type 5, no target) not legal in the base mask -> `illegal`; `dollars - reroll_cost <
# floor` -> `floor`, where `reroll_cost` = the live `current_round.reroll_cost` (0 while a free reroll is available:
# the engine's own price, checked by the debit) and `floor = max(25, game.interest_cap)` read just before the step
# (a missing cap raises). Otherwise one live reroll (`reroll`), then k + 1: a new R evaluation on the new shop with the
# same seeds, and back to the start of the loop. At most one swap per exit.
#
# **Live reroll** (`reroll`): under `RunWrapper.scripted`, the inner cap +1 for the step, kept for the game. Asserted
# after the step: no episode end; still the `shop` phase; dollars fell by exactly the price read before it; the held
# jokers' (key, sort id, edition) unchanged (abilities may change: Flash Card); the refreshed `shop_jokers` sort ids
# disjoint from the old ones; agent steps and blinds unchanged; scripted flag restored; base steps and cap +1 each.
# Isolation (`rust_scripted_shop.isolation_state`) is asserted around each evaluation (and each pre-flight inside it),
# never across the reroll.
#
# **Logs.** `rr_log` (RR_LOG_COLUMNS), one declared stream with two row kinds in firing order: `eval` rows (R's full row
# plus `k`, the boundary, the held Bull / Bootstraps / Flash Card counts and the firing summary) and `reroll` rows (the
# action index, the price charged, dollars before and after, the pre-step `interest_cap`, the floor, the hash after).
# Swap steps carry R's label (`RULE_LABEL`), reroll steps `RR_LABEL`. `rr_track` = R's track rows plus `k`. Rule
# rerolls are never counted in the visit stats (`VisitStats.rerolls`, `reroll_spend`).
RR_VERSION = 1
RR_LABEL = "RR"
REROLL = 5
CASH_CLASSES = ("C",)
FLASH, BULL, BOOTSTRAPS = "j_flash", "j_bull", "j_bootstraps"


@dataclass(frozen=True)
class RRConfig:
    """RR's frozen constants (plan section 3)."""
    max_rerolls: int = 5          # rerolls by RR at one exit
    floor_min: int = 25           # floor = max(floor_min, interest_cap)


RR_CONFIG = RRConfig()
#: the RR config `fire_rr` uses when none is passed. Tests only may replace it (test 1's null control, max_rerolls 0);
#: rust_shop_panel refuses to play an RR arm unless it is RR_CONFIG.
RR_ACTIVE = RR_CONFIG

RR_STOPS = ("swap", "cap5", "floor", "cash_joker", "illegal", "failure", "guard", "outcome")
RR_KINDS = ("eval", "reroll")
RR_EVAL_FIELDS = ("held_bull", "held_bootstraps", "held_flash")
RR_FIRING_FIELDS = ("firing_evaluations", "firing_rerolls", "firing_spend", "firing_stop", "firing_swap_k")
RR_REROLL_FIELDS = ("action", "price", "dollars_before", "dollars_after", "interest_cap", "floor", "hash_after")
RR_LOG_COLUMNS = ("kind", "k", *LOG_COLUMNS, *RR_EVAL_FIELDS, *RR_FIRING_FIELDS, *RR_REROLL_FIELDS)
RR_TRACK_COLUMNS = (*TRACK_COLUMNS, "k")


class RerollFail(AssertionError):
    """A live RR reroll that was refused, ended the episode or did not give the expected state: the run is invalid."""


def rr_config(cfg: Config = CONFIG, rrc: RRConfig = RR_CONFIG) -> dict[str, Any]:
    """RR's identity block: R's config (its digest included) plus RR's constants (plan section 3, Config pin)."""
    body = {"version": RR_VERSION, "r": config(cfg), "r_digest": config(cfg)["digest"], **asdict(rrc),
            "floor": "max(25, interest_cap)", "condition": "dollars - reroll_cost >= floor",
            "reroll_cost": "current_round.reroll_cost read just before the step (0 while a free reroll is available)",
            "no_reroll_classes": list(CASH_CLASSES), "seeds": "same as k0", "stops": list(RR_STOPS),
            "gate_order": ["cash_joker", "cap5", "illegal", "floor"],
            "no_offer_guards": "gate J hidden; a Stone owned with a held STONE_SUPPRESS joker",
            "fail_closed": "no reroll after an evaluation with any preflight_fail or scorer_fail",
            "labels": {"swap": RULE_LABEL, "reroll": RR_LABEL}, "max_swaps_per_exit": 1,
            "owner": "Round 25 (owner Q1-Q6 A), shop25_plan.md section 3, council Sol r1-r3 + Opus r1-r2"}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


RR78_VERSION = 1


def rr78_config() -> dict[str, Any]:
    """Round 27 RR78's identity block: RR unchanged (its block and digest) with its scope Antes 4-8. `rr.r.antes` stays
    R's own [4, 5, 6]; the scope is `antes` here (round27_plan.md section 3 item 4)."""
    rr = rr_config()
    body = {"version": RR78_VERSION, "rr": rr, "rr_digest": rr["digest"], "antes": list(ANTES_78),
            "owner": "Round 27 (council Sol + Opus r1-r2), round27_plan.md section 3"}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def reroll_price(d: dict[str, Any]) -> int:
    """The engine's price of the next reroll: `current_round.reroll_cost` (0 while a free reroll is available)."""
    return int(d["current_round"]["reroll_cost"])


def rr_floor(d: dict[str, Any], rrc: RRConfig | None = None) -> int:
    """floor = max(25, interest_cap); a snapshot without `game.interest_cap` raises (KeyError), never a default."""
    rrc = RR_ACTIVE if rrc is None else rrc
    return max(int(rrc.floor_min), int(d["game"]["interest_cap"]))


def held_count(d: dict[str, Any], key: str) -> int:
    return sum(1 for j in d["areas"]["jokers"] if key_of(j) == key)


def cash_held(d: dict[str, Any]) -> bool:
    """A class C joker (Bull, Bootstraps) held: RR never rerolls (`cash_joker`)."""
    return any(CLASS_OF.get(key_of(j)) in CASH_CLASSES for j in d["areas"]["jokers"])


def no_offer_guard(d: dict[str, Any], hidden: bool, owns_stone: bool) -> bool:
    """R's gate J and Stone checks, which R skips on `no_offer`: either one stops RR (`guard`)."""
    return bool(hidden) or bool(owns_stone and any(key_of(j) in pv.STONE_SUPPRESS for j in d["areas"]["jokers"]))


def reroll_stop(d: dict[str, Any], rerolls: int, legal: bool, rrc: RRConfig | None = None) -> str:
    """'' when RR may reroll now, else the stop reason, checked in the order cash_joker, cap5, illegal, floor."""
    rrc = RR_ACTIVE if rrc is None else rrc
    if cash_held(d):
        return "cash_joker"
    if int(rerolls) >= int(rrc.max_rerolls):
        return "cap5"
    if not legal:
        return "illegal"
    if int(d["game"]["dollars"]) - reroll_price(d) < rr_floor(d, rrc):
        return "floor"
    return ""


def held_identity(d: dict[str, Any]) -> list[tuple]:
    """The held jokers compared across a reroll: (key, sort id, edition) in order (abilities may change: Flash Card)."""
    return [(key_of(j), int(j["sort_id"]), json.dumps(j.get("edition"), sort_keys=True)) for j in d["areas"]["jokers"]]


def reroll(env, rw, seed: int, step: int, k: int, on_step: Callable | None = None, rrc: RRConfig | None = None,
           floor: int | None = None) -> dict:
    """One live RR reroll (module section shop25, Live reroll). Returns its `reroll` row (without the firing fields);
    raises RerollFail on any mismatch. `floor` (Round 28 B1 only): the cash floor in place of `rr_floor` (None, the
    default: RR's floor)."""
    inner = rw.env._inner                                              # noqa: SLF001
    cap0, sc0, ag0, bl0 = inner._max_steps, inner._step_count, rw._agent_steps, rw._blinds   # noqa: SLF001
    prev = rw.scripted
    snap = rs3.snapshot_of(rw.cache)
    d = snap.d
    table = rw.action_table
    base = np.asarray(rw.env.action_masks(), dtype=bool)
    e = _entry(table, REROLL, None)
    if e is None or not base[e]:
        raise RerollFail(f"RR: Reroll not legal (seed {seed}, step {step})")
    price, cap = reroll_price(d), int(d["game"]["interest_cap"])
    floor = rr_floor(d, rrc) if floor is None else int(floor)
    before = int(d["game"]["dollars"])
    if before - price < floor:
        raise RerollFail(f"RR: dollars {before} - price {price} below the floor {floor} (seed {seed}, step {step})")
    held0 = held_identity(d)
    shop0 = {int(c["sort_id"]) for c in d["areas"]["shop_jokers"]}
    rw.scripted = True
    try:
        if on_step is not None:
            on_step(snap, table[e])
        inner._max_steps += 1                                          # noqa: SLF001 (kept for the game)
        _, _, term, trunc, info = env.step(e)
        if term or trunc:
            raise RerollFail(f"RR: a reroll ended the episode (seed {seed}, step {step}, {info})")
    finally:
        rw.scripted = prev
    after = rs3.snapshot_of(rw.cache).d
    h = rw.cache.game.state_hash()
    got = int(after["game"]["dollars"])
    problems = []
    if rw.scripted is not prev:
        problems.append("scripted flag not restored")
    if after.get("phase") != PHASE:
        problems.append(f"phase {after.get('phase')}")
    if before - got != price:
        problems.append(f"debit {before - got} != price {price}")
    if got < floor:
        problems.append(f"dollars {got} below the floor {floor}")
    if held_identity(after) != held0:
        problems.append("held jokers changed")
    shop1 = {int(c["sort_id"]) for c in after["areas"]["shop_jokers"]}
    if shop1 & shop0:
        problems.append(f"shop sort ids {sorted(shop1 & shop0)} survived the reroll")
    if inner._max_steps != cap0 + 1 or inner._step_count != sc0 + 1:        # noqa: SLF001
        problems.append(f"cap {inner._max_steps} (was {cap0}) / base steps {inner._step_count} (was {sc0}) not +1")  # noqa: SLF001
    if rw._agent_steps != ag0 or rw._blinds != bl0:                         # noqa: SLF001
        problems.append("agent steps or blinds changed")
    if problems:
        raise RerollFail(f"RR reroll (seed {seed}, step {step}, k {k}): " + "; ".join(problems))
    return {"kind": "reroll", "k": int(k), "action": int(e), "price": int(price), "dollars_before": before,
            "dollars_after": got, "interest_cap": cap, "floor": floor, "hash_after": h}


@dataclass
class RRFiring:
    """One RR firing: its evaluations (R's Firing per k), reroll rows, rr_log rows in order, the swap (if any)."""
    evals: list = field(default_factory=list)
    rerolls: list = field(default_factory=list)
    rows: list = field(default_factory=list)
    swap: Firing | None = None
    swap_k: int = -1
    stop: str = ""
    steps: int = 0
    spend: int = 0
    trace: list = field(default_factory=list)       # (action index, state hash after) per step, in order
    seconds: float = 0.0

    @property
    def outcome(self) -> str:
        """The k = 0 outcome (R's)."""
        return self.evals[0].outcome if self.evals else ""


def fire_rr(env, rw, seed: int, step: int, visit: int, cfg: Config | None = None, rrc: RRConfig | None = None,
            on_step: Callable | None = None, events_before: int = -1) -> RRFiring:
    """One RR firing at an agent NextRound in scope (the caller checks `in_scope` and the choice): module section
    shop25. `on_step(snapshot, action)` is called before every rule step (swap steps and rerolls)."""
    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    cfg = ACTIVE if cfg is None else cfg
    rrc = RR_ACTIVE if rrc is None else rrc
    out = RRFiring()
    hash_before = rw.cache.game.state_hash()
    blinds = ohr.blinds_done(env)
    k = 0
    while True:
        t1 = time.perf_counter()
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
        assert rss.isolation_state(rw) == iso, f"RR: scoring changed the live game or a generator (seed {seed}, k {k})"
        rec.row.update(step=step, blinds_done=blinds, events_before=int(events_before), hash_before=hash_before)
        out.evals.append(rec)
        row = {c: "" for c in RR_LOG_COLUMNS}
        row.update(rec.row)
        row.update(kind="eval", k=k, held_bull=held_count(d, BULL), held_bootstraps=held_count(d, BOOTSTRAPS),
                   held_flash=held_count(d, FLASH))
        out.rows.append(row)
        if rec.outcome == "swap":
            execute(env, rw, rec, seed, step, on_step)
            out.steps += rec.steps
            out.trace += rec.trace
            out.swap, out.swap_k, out.stop = rec, k, "swap"
            row.update({c: rec.row[c] for c in ("sale_action", "sale_hash", "buy_action", "buy_hash")})
        elif rec.outcome not in ("no_pass", "no_offer"):
            out.stop = "outcome"
        elif rec.row["preflight_fail"] or rec.row["scorer_fail"]:
            out.stop = "failure"
        elif rec.outcome == "no_offer" and no_offer_guard(d, hidden, stone):
            out.stop = "guard"
        else:
            e = _entry(table, REROLL, None)
            out.stop = reroll_stop(d, k, e is not None and bool(base[e]), rrc)
        row["seconds"] = rec.row["seconds"] = round(time.perf_counter() - t1, 4)
        if out.stop:
            break
        rrow = reroll(env, rw, seed, step, k + 1, on_step, rrc)
        out.steps += 1
        out.spend += rrow["price"]
        out.trace.append((rrow["action"], rrow["hash_after"]))
        r = {c: "" for c in RR_LOG_COLUMNS}
        r.update(seed=int(seed), ante=row["ante"], visit=int(visit), step=step, blinds_done=blinds,
                 events_before=int(events_before), hash_before=hash_before, **rrow)
        out.rerolls.append(r)
        out.rows.append(r)
        k += 1
    summary = {"firing_evaluations": len(out.evals), "firing_rerolls": len(out.rerolls), "firing_spend": out.spend,
               "firing_stop": out.stop, "firing_swap_k": out.swap_k}
    for r in out.rows:
        r.update(summary)
    out.seconds = round(time.perf_counter() - t0, 4)
    return out


class RRTracker(Tracker):
    """Per-game RR counters (row fields prefixed rr_), the firing log `rr_log` (RR_LOG_COLUMNS, both row kinds) and the
    retention tracker `rr_track` (RR_TRACK_COLUMNS: R's plus `k`)."""

    COLUMNS = ("firings", "evaluations", "rerolls", "spend", "swaps", "swaps_k0", "swaps_rr", "steps",
               *(f"out_{o}" for o in OUTCOMES), *(f"stop_{s}" for s in RR_STOPS), "current_attempts", "current_fails",
               *PAIR_COUNTS)

    def add(self, f: RRFiring) -> None:  # type: ignore[override]
        c = self.counts
        c["firings"] += 1
        c["evaluations"] += len(f.evals)
        c["rerolls"] += len(f.rerolls)
        c["spend"] += f.spend
        c["swaps"] += int(f.swap is not None)
        c["swaps_k0"] += int(f.swap_k == 0)
        c["swaps_rr"] += int(f.swap_k >= 1)
        c["steps"] += f.steps
        c[f"stop_{f.stop}"] += 1
        for rec in f.evals:
            c[f"out_{rec.outcome}"] += 1
            c["current_attempts"] += int(rec.row["current_attempt"])
            c["current_fails"] += int(rec.row["current_fail"])
            for k in PAIR_COUNTS:
                c[k] += int(rec.row[k])
        self.seconds += float(f.seconds)
        self.log += [{k: r.get(k, "") for k in RR_LOG_COLUMNS} for r in f.rows]

    def swapped_rr(self, f: RRFiring, blinds_done: int) -> None:
        """After an executed RR swap: R's retention record, plus the evaluation `k` that chose it."""
        self.swapped(f.swap, blinds_done)
        self.track[-1]["k"] = f.swap_k

    def row_fields(self) -> dict[str, Any]:
        return {**{f"rr_{k}": v for k, v in self.counts.items()}, "rr_seconds": round(self.seconds, 4)}


# ================================================================================================ Round 28 rule B1
# notes/decisions/rust_port/round28_plan.md section 3 (frozen 21 Nov 2026, sha256 03109dea; council Sol + Opus r1-r3).
# B1 continues after RR78's firing at the last shop before the Ante 8 Boss when that firing stopped on its cash floor:
# R's evaluation of the current shelf at reserve 0, a trade through R's executor, else rerolls down to $0 of raw cash.
# R, RR and RR78 (constants, columns, stops, digests, `rr_log` rows) are unchanged: B1 is a continuation after
# `fire_rr` returns, with its own stream (`b1_log`), labels (`B1` both steps of a trade, `B1R` a reroll), counters
# (`b1_*` row fields) and retention rows (`b1_track`).
#
# **Trigger** (`b1_trigger`): the RR78 firing's rows carry blinds_done 23 and ante 8, and its stop is `floor`.
# **Loop** (`fire_b1`): R's `evaluate` with R's config at reserve 0 (`b1_r_config`), the estimator and board seeds R and
# RR use (deal x 100 + visit: the same draws at every look), isolation asserted around it; one `eval` row; the stop from
# `B1_GATES` (the first that holds, in that order); a swap through R's `execute`; else one `reroll` at floor 0, one
# `reroll` row, k + 1, and back. k starts at RR78's reroll count at this exit, so scripted rerolls stay at most 5.
# **Live checks** (`B1Checks`, wrapped around the caller's on_step; R's executor and `reroll` call it just before each
# step): raw dollars >= 0 before and after every B1 SellJoker, Buy and Reroll; the sale credit equals the evaluated
# sale value; the live price of the offer after the sale equals the evaluated cost. `reroll` asserts the debit equals
# the price read just before the step, `execute` that final dollars equal `a`. Any failure raises (B1CheckFail,
# HalfSwap, RerollFail, AssertionError): the game is invalid evidence.
B1_VERSION = 1
B1_LABEL, B1R_LABEL = "B1", "B1R"


@dataclass(frozen=True)
class B1Config:
    """B1's frozen constants (round28_plan.md section 3)."""
    blinds_done: int = 23         # trigger: RR78's firing at a shop exit with 23 blinds done,
    ante: int = 8                 # at Ante 8,
    rr_stop: str = "floor"        # that stopped on RR's cash floor
    reserve: int = 0              # R's reserve at B1's evaluation (Config(reserve=0))
    floor: int = 0                # a reroll needs raw dollars - price >= floor
    max_scripted: int = 5         # scripted rerolls (RR + B1) at the exit


B1_CONFIG = B1Config()
#: the B1 config `fire_b1` uses when none is passed. Tests only may replace it; rust_shop_panel refuses to play a B1 arm
#: unless it is B1_CONFIG.
B1_ACTIVE = B1_CONFIG

B1_STOPS = ("b1_failure", "b1_swap", "b1_outcome", "b1_guard", "cash_joker", "cap5", "floor0", "illegal")


@dataclass(frozen=True)
class B1Look:
    """One B1 look: everything the stop decision reads (`b1_stop`)."""
    outcome: str                  # R's outcome at reserve 0
    failed: bool                  # any current_fail, preflight_fail or scorer_fail in the evaluation
    guard: bool                   # RR's no-offer guard (gate J hidden; a Stone owned with a STONE_SUPPRESS joker held)
    cash_joker: bool              # a class C joker held (Bull, Bootstraps)
    scripted: int                 # scripted rerolls made at this exit so far (RR's and B1's)
    dollars: int                  # raw dollars
    price: int                    # the engine's price of the next reroll
    legal: bool                   # the Reroll entry legal in the base mask


#: the stop decision in the plan's order (section 3 steps 2-5): the first gate that holds names the stop
B1_GATES: tuple[tuple[str, Callable[[B1Look, B1Config], bool]], ...] = (
    ("b1_failure", lambda x, c: x.failed),
    ("b1_swap", lambda x, c: x.outcome == "swap"),
    ("b1_outcome", lambda x, c: x.outcome not in ("no_pass", "no_offer")),
    ("b1_guard", lambda x, c: x.outcome == "no_offer" and x.guard),
    ("cash_joker", lambda x, c: x.cash_joker),
    ("cap5", lambda x, c: x.scripted >= c.max_scripted),
    ("floor0", lambda x, c: x.dollars - x.price < c.floor),
    ("illegal", lambda x, c: not x.legal),
)
assert tuple(n for n, _ in B1_GATES) == B1_STOPS


def b1_stop(look: B1Look, b1c: B1Config | None = None) -> str:
    """'' when B1 may reroll after this look, else the stop's name (the first gate of B1_GATES that holds)."""
    b1c = B1_ACTIVE if b1c is None else b1c
    return next((name for name, holds in B1_GATES if holds(look, b1c)), "")


def b1_r_config(b1c: B1Config = B1_CONFIG, cfg: Config = CONFIG) -> Config:
    """R's config at B1's reserve, every other R constant unchanged."""
    return replace(cfg, reserve=b1c.reserve)


def b1_config(b1c: B1Config = B1_CONFIG) -> dict[str, Any]:
    """B1's identity block (plan section 3, consequence 4): RR78's block and digest, R at reserve 0 and its digest, the
    trigger, floor 0 on raw dollars, the scripted cap, the gate order, the fail-closed rule, labels, seeds, owner."""
    rr78, r0 = rr78_config(), config(b1_r_config(b1c))
    body = {"version": B1_VERSION, "rr78": rr78, "rr78_digest": rr78["digest"], "r": r0, "r_digest": r0["digest"],
            **asdict(b1c),
            "trigger": "the RR78 firing at a shop exit with blinds_done == 23 and ante == 8 ended with firing_stop == "
                       "floor (pre-divergence)",
            "continuation": "after fire_rr returns; RR78's rows untouched; one b1_log eval row per look",
            "evaluation": "R's evaluate on the current shelf with R's config at reserve 0, every other R constant "
                          "unchanged; R's isolation assertion around it",
            "floor0": "a reroll only when raw dollars - current_round.reroll_cost >= 0 (never spendable_dollars or "
                      "the mask); a free reroll has price 0",
            "trade": "R's pass test with a = dollars + sell_value - cost >= 0 on raw dollars, R's executor",
            "scripted_cap": "RR's and B1's rerolls at the exit together at most 5; k continues from RR78's count; the "
                            "agent's own rerolls are not counted",
            "max_trades_per_exit": 1, "gate_order": list(B1_STOPS),
            "fail_closed": "any current_fail, preflight_fail or scorer_fail in an evaluation stops b1_failure before "
                           "any step, even with a passing pair",
            "live_checks": "raw dollars >= 0 before and after every B1 SellJoker, Buy and Reroll; reroll debit = the "
                           "price read just before; sale credit = the evaluated sale value; live buy price after the "
                           "sale = the evaluated cost; final dollars = a; any failure or a half swap invalidates the game",
            "labels": {"swap": B1_LABEL, "reroll": B1R_LABEL},
            "seeds": "R's and RR's: estimator deal*100+visit, board NOPEEK per sample; the same draws at every look",
            "next_round": "re-resolved after any B1 step", "step_cap": "+1 per B1 step, kept for the game",
            "retention": "an RR-bought joker sold by B1 closes its rr_track row with removed_by B1; B1's buy gets a "
                         "b1_track row",
            "owner": "Round 28 (council Sol + Opus r1-r3), round28_plan.md section 3"}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


B1_EVAL_FIELDS = ("rr_rerolls", "look_price", "reroll_legal", "guard", "failed")
B1_TRADE_FIELDS = ("sale_credit", "buy_price_live", "dollars_after_trade")
B1_LOG_COLUMNS = ("kind", "k", *LOG_COLUMNS, *RR_EVAL_FIELDS, *B1_EVAL_FIELDS, *B1_TRADE_FIELDS, *RR_FIRING_FIELDS,
                  *RR_REROLL_FIELDS)
B1_TRACK_COLUMNS = RR_TRACK_COLUMNS


class B1CheckFail(AssertionError):
    """A B1 live check failed (plan section 3, Live checks): the run is invalid evidence."""


def b1_trigger(f: RRFiring, b1c: B1Config | None = None) -> bool:
    """The RR78 firing that just returned is B1's trigger (written by RR78 before B1 acts)."""
    b1c = B1_ACTIVE if b1c is None else b1c
    if not f.rows:
        return False
    h = f.rows[0]
    return f.stop == b1c.rr_stop and int(h["blinds_done"]) == b1c.blinds_done and int(h["ante"]) == b1c.ante


class B1Checks:
    """B1's live checks, called as `on_step(snapshot, action)` just before each B1 step (R's `execute` and `reroll` call
    it), then the caller's own on_step. `trade(choice)` before a swap; `after(d)` after each step. Raises B1CheckFail."""

    def __init__(self, seed: int, on_step: Callable | None = None) -> None:
        self.seed, self.on_step = seed, on_step
        self.choice: dict | None = None
        self.before_sale: int | None = None
        self.sale_credit: int | None = None
        self.buy_price: int | None = None

    def _fail(self, msg: str) -> None:
        raise B1CheckFail(f"B1 (seed {self.seed}): {msg}")

    def trade(self, choice: dict) -> None:
        self.choice, self.before_sale, self.sale_credit, self.buy_price = choice, None, None, None

    def __call__(self, snap, fa) -> None:
        d = snap.d
        dollars, t = int(d["game"]["dollars"]), int(fa.action_type)
        if dollars < 0:
            self._fail(f"raw dollars {dollars} before a step of type {t}")
        if t == SELL_JOKER and self.choice is not None and self.before_sale is None:
            self.before_sale = dollars
        elif t == BUY and self.choice is not None and self.before_sale is not None:
            self.sale_credit = dollars - self.before_sale
            if self.sale_credit != int(self.choice["sell_value"]):
                self._fail(f"sale credit {self.sale_credit} != evaluated sale value {self.choice['sell_value']}")
            k = rs3.find(d["areas"]["shop_jokers"], self.choice["buy_sid"])
            if k is None:
                self._fail(f"offer {self.choice['buy_sid']} not in the shop after the sale")
            self.buy_price = cost_of(d["areas"]["shop_jokers"][k])
            if self.buy_price != int(self.choice["cost"]):
                self._fail(f"live buy price {self.buy_price} != evaluated cost {self.choice['cost']}")
        elif t != REROLL:
            self._fail(f"unexpected step type {t}")
        if self.on_step is not None:
            self.on_step(snap, fa)

    def after(self, d: dict[str, Any]) -> int:
        dollars = int(d["game"]["dollars"])
        if dollars < 0:
            self._fail(f"raw dollars {dollars} after a step")
        return dollars


@dataclass
class B1Firing(RRFiring):
    """One B1 continuation: RRFiring's fields (evals, reroll rows, b1_log rows, swap, stop, steps, spend, trace) plus
    RR78's reroll count at this exit (where k starts)."""
    rr_rerolls: int = 0


def fire_b1(env, rw, seed: int, step: int, visit: int, prior: RRFiring, on_step: Callable | None = None,
            events_before: int = -1, b1c: B1Config | None = None) -> B1Firing:
    """B1 after RR78's firing `prior` (the caller checks `b1_trigger`): module section Round 28. `on_step(snapshot,
    action)` is called before every B1 step, after the live checks."""
    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    b1c = B1_ACTIVE if b1c is None else b1c
    cfg = b1_r_config(b1c, ACTIVE)
    out = B1Firing(rr_rerolls=len(prior.rerolls))
    checks = B1Checks(seed, on_step)
    hash_before = rw.cache.game.state_hash()
    blinds = ohr.blinds_done(env)
    k = out.rr_rerolls
    while True:
        t1 = time.perf_counter()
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
        assert rss.isolation_state(rw) == iso, f"B1: scoring changed the live game or a generator (seed {seed}, k {k})"
        rec.row.update(step=step, blinds_done=blinds, events_before=int(events_before), hash_before=hash_before)
        e = _entry(table, REROLL, None)
        look = B1Look(outcome=rec.outcome,
                      failed=bool(rec.row["current_fail"] or rec.row["preflight_fail"] or rec.row["scorer_fail"]),
                      guard=rec.outcome == "no_offer" and no_offer_guard(d, hidden, stone), cash_joker=cash_held(d),
                      scripted=k, dollars=int(d["game"]["dollars"]), price=reroll_price(d),
                      legal=e is not None and bool(base[e]))
        out.evals.append(rec)
        row = {c: "" for c in B1_LOG_COLUMNS}
        row.update(rec.row)
        row.update(kind="eval", k=k, held_bull=held_count(d, BULL), held_bootstraps=held_count(d, BOOTSTRAPS),
                   held_flash=held_count(d, FLASH), rr_rerolls=out.rr_rerolls, look_price=look.price,
                   reroll_legal=int(look.legal), guard=int(look.guard), failed=int(look.failed))
        out.rows.append(row)
        out.stop = b1_stop(look, b1c)
        if out.stop == "b1_swap":
            checks.trade(rec.choice)
            execute(env, rw, rec, seed, step, checks)
            got = checks.after(rs3.snapshot_of(rw.cache).d)
            out.steps += rec.steps
            out.trace += rec.trace
            out.swap, out.swap_k = rec, k
            row.update({c: rec.row[c] for c in ("sale_action", "sale_hash", "buy_action", "buy_hash")})
            row.update(sale_credit=checks.sale_credit, buy_price_live=checks.buy_price, dollars_after_trade=got)
        row["seconds"] = rec.row["seconds"] = round(time.perf_counter() - t1, 4)
        if out.stop:
            break
        rrow = reroll(env, rw, seed, step, k + 1, checks, floor=b1c.floor)
        checks.after(rs3.snapshot_of(rw.cache).d)
        out.steps += 1
        out.spend += rrow["price"]
        out.trace.append((rrow["action"], rrow["hash_after"]))
        r = {c: "" for c in B1_LOG_COLUMNS}
        r.update(seed=int(seed), ante=row["ante"], visit=int(visit), step=step, blinds_done=blinds,
                 events_before=int(events_before), hash_before=hash_before, rr_rerolls=out.rr_rerolls, **rrow)
        out.rerolls.append(r)
        out.rows.append(r)
        k += 1
    summary = {"firing_evaluations": len(out.evals), "firing_rerolls": len(out.rerolls), "firing_spend": out.spend,
               "firing_stop": out.stop, "firing_swap_k": out.swap_k}
    for r in out.rows:
        r.update(summary)
    out.seconds = round(time.perf_counter() - t0, 4)
    return out


class B1Tracker(Tracker):
    """Per-game B1 counters (row fields prefixed b1_), the log `b1_log` (B1_LOG_COLUMNS, both row kinds) and the
    retention rows `b1_track` (B1_TRACK_COLUMNS) of B1's buys. Off-trigger games: no rows, every counter 0."""

    COLUMNS = ("firings", "evaluations", "rerolls", "spend", "swaps", "swaps_first_look", "swaps_after_reroll", "steps",
               *(f"out_{o}" for o in OUTCOMES), *(f"stop_{s}" for s in B1_STOPS), "current_attempts", "current_fails",
               *PAIR_COUNTS)

    def add(self, f: B1Firing) -> None:  # type: ignore[override]
        c = self.counts
        c["firings"] += 1
        c["evaluations"] += len(f.evals)
        c["rerolls"] += len(f.rerolls)
        c["spend"] += f.spend
        c["swaps"] += int(f.swap is not None)
        c["swaps_first_look"] += int(f.swap is not None and not f.rerolls)
        c["swaps_after_reroll"] += int(f.swap is not None and bool(f.rerolls))
        c["steps"] += f.steps
        c[f"stop_{f.stop}"] += 1
        for rec in f.evals:
            c[f"out_{rec.outcome}"] += 1
            c["current_attempts"] += int(rec.row["current_attempt"])
            c["current_fails"] += int(rec.row["current_fail"])
            for k in PAIR_COUNTS:
                c[k] += int(rec.row[k])
        self.seconds += float(f.seconds)
        self.log += [{k: r.get(k, "") for k in B1_LOG_COLUMNS} for r in f.rows]

    def swapped_b1(self, f: B1Firing, blinds_done: int, rr: RRTracker) -> None:
        """After an executed B1 swap: an RR-bought joker sold by B1 closes its rr_track row (removed_by B1) at the sale's
        own step, B1's firing entry plus its rerolls; B1's buy is followed from here (b1_track, with the look's k). The
        b1_track row's `step` is B1's firing entry, as an rr_track row's `step` is its RR firing's entry."""
        p, row = f.swap.choice, f.swap.row
        sale_step = int(row["step"]) + len(f.rerolls)
        rr._remove(p["sell_sid"], B1_LABEL, PHASE, row["visit"], sale_step, blinds_done)   # noqa: SLF001
        self.swapped(f.swap, blinds_done)
        self.track[-1]["k"] = f.swap_k

    def row_fields(self) -> dict[str, Any]:
        return {f"b1_{k}": v for k, v in self.counts.items()}
