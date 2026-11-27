"""Shop C on jackdaw 0.2.3 (Rust): the port of 42404f6's `scripts/scripted_shop.py` (Stage 3 steps 4-7 of the port;
plan_draft steps 4-6; notes/decisions/rust_port/stage3.md decision 3).

`scripted_shop.py` stays the 42404f6 record in the frozen checkout. This module keeps its names, constants, thresholds
and control flow line by line; what changed, and only this:

- Input. Every method that read 42404f6's state dict `raw` reads a `rust_shop_state.ShopSnapshot` (`snap`; one
  `Game.to_dict()` per decision): `snap.raw` is the 42404f6-shaped view (step 1), `snap.d` the snapshot dict the boards
  are built from. Card identity is `sort_id`, never `id()` / `is` (decision 3): the board cache key, `_pending`, the
  seen jokers, `_offer_vpd`.
- Boards. `Valuation._eval` stage 1 builds one pad-route board per sampled hand (`rust_score.ShopBoard`, dict in,
  scores out) instead of a `pure_score.Scorer` over `scoring_view`; sample k uses the RNG `NOPEEK{seed_base + k}`, the
  seed 42404f6's `set_rng_mode("independent", seed_base)` gives its k-th Scorer. The cache key holds each hand
  type's (chips, mult) only, as 42404f6's `levels.get(ht)` (O7).
- Passives. `_passives(raw, card, add)` is `rust_shop_state.passives` (an engine step on a throwaway snapshot, step 3);
  `_size_of` is `rust_shop_state.size_of`.
- Helpers. `boss_target`, the Small Blind's chips, `HandLevels.level_up` / `most_played`, `spendable_dollars`,
  `BOOSTERS[key].config` come from `rust_shop_state` (reimplemented from the data tables, step 1).
- The helper pool is `rust_hand_pool` (a Rust `Game` does not pickle: helpers get the snapshot dicts).

Tests: tests/test_rs_shop_valuation.py, test_rs_hand_pool.py (step 4), test_rs_board_sequence.py (step 5),
test_rs_shop_decisions.py (step 6), test_rs_deck_value.py (step 7).
"""
from __future__ import annotations

import copy
import math
import pickle
import time
from dataclasses import dataclass
from typing import Any

import numpy as np

import rust_score as rs
import rust_shop_state as rs3
import fading_ban_rule as fbr
import joker_order_rule as jor
import lookahead_hand_rule as lhr
import owner_habits_rule as ohr
import replacement_rule as rao
import shop_search_rule as sr
import voucher_rule as vr
import copier_trade_rule as kr
import shop26_stage_b as s26
from hand_combos import structural_combos

HAND_TYPES = ["High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush", "Full House", "Four of a Kind",
              "Straight Flush", "Five of a Kind", "Flush House", "Flush Five"]   # 42404f6 hand_features.HAND_TYPES
SHOP_PHASES = ("shop", "pack_opening")
ARMS = {"A": dict(scripted=False, money=False), "B": dict(scripted=False, money=True),
        "C": dict(scripted=True, money=False), "D": dict(scripted=True, money=True),
        # stage 2 valuation (forward simulation, round end, economy); E2: the reserve starts at Ante 3
        "C2": dict(scripted=True, money=False, stage=2), "D2": dict(scripted=True, money=True, stage=2),
        "E2": dict(scripted=True, money=True, stage=2, schedule="late"),
        # C2s: stage 2 forward simulation alone (economy term off, stage 1's swap margin), entry 25's post-mortem
        "C2s": dict(scripted=True, money=False, stage=2),
        # C3: shop01 stage 1, C plus Arcana packs valued by the before/after deck test (rust_deck_value; amendment 1)
        "C3": dict(scripted=True, money=False, deck=True),
        # AS: shop04's Spectral arm in test games: arm A (the model plays its own shop) plus the pack rules
        # (spectral_layer.pack_rule: The Soul from any pack, Black Hole from a Celestial pack, when legal)
        "AS": dict(scripted=False, money=False, pack_rules=True),
        # shop05 (shop05_plan.md section 2; shop_search_rule): arm A plus the money-aware search rule. AM: NextRound
        # masked while the rule binds (the trainable form, drives the branch); AR: the model's NextRound swapped for a
        # Reroll (test time only, descriptive)
        "AM": dict(scripted=False, money=False, search="AM"),
        "AR": dict(scripted=False, money=False, search="AR"),
        # shop06 (shop06_plan.md section 3; fading_ban_rule): arm A plus the ban on acquiring Popcorn and Ice Cream in
        # Antes 4-7 (shop buys and pack picks), the rest the model's own greedy choice
        "AF": dict(scripted=False, money=False, af=True),
        # shop07 (shop07_plan.md sections 3 and 5): AO = arm A plus the joker-order rule at shop exit, Antes 3-8
        # (joker_order_rule); LH = arm A with the lookahead's PlayHand / Discard from Ante 5 (lookahead_hand_rule)
        "AO": dict(scripted=False, money=False, ao=True),
        "LH": dict(scripted=False, money=False, lh=True),
        # shop09 (shop09_plan.md section 3): LH v2 (lookahead_hand_rule.LookaheadHandV2), obs v2 only; steps aside under
        # gates F and J and the Stone preview suppression
        "LH2": dict(scripted=False, money=False, lh=2),
        # shop11 (shop11_plan.md section 2): LH v2 and AO together (hand play from Ante 5, joker order at shop exit)
        "LH2AO": dict(scripted=False, money=False, lh=2, ao=True),
        # shop14 (shop14_plan.md sections 2 and 8; owner_habits_rule): the owner's shop habits OH at the agent's shop
        # exit, every ante, before AO; OH alone is descriptive, OHAO the primary arm
        "OH": dict(scripted=False, money=False, oh=True),
        "OHAO": dict(scripted=False, money=False, oh=True, ao=True),
        # shop15 (shop15_plan.md section 2; owner_habits_rule variants): one part of OH each, then AO. PAO Planets only;
        # XAO xMult buy without sale; FAO xMult buy of fitting offers without sale; FSAO fitting offers with the sale
        "PAO": dict(scripted=False, money=False, oh="P", ao=True),
        "XAO": dict(scripted=False, money=False, oh="X", ao=True),
        "FAO": dict(scripted=False, money=False, oh="F", ao=True),
        "FSAO": dict(scripted=False, money=False, oh="FS", ao=True),
        # shop16 (shop16_plan.md section 2; owner_habits_rule variant O): FS with the owner-fit filter, then AO
        "OSAO": dict(scripted=False, money=False, oh="O", ao=True),
        # shop18 facts (LHK; `lhk_route`): LH2AO with LH limited to what shop12's imitation loss could teach: LH's
        # exact slot for a play; for a discard the network's own discard (its choice if it discarded, else its most
        # probable legal discard). AOS: AO with LH labelling every routed decision (lh_sink) and never acting
        "LHK": dict(scripted=False, money=False, lh=2, ao=True, lh_kind=True),
        "AOS": dict(scripted=False, money=False, lh=2, ao=True, lh_shadow=True),
        # shop19 (voucher_rule; shop19/build/voucher_checks.md): AO plus the redemption of a whitelisted voucher when
        # dollars - price >= $25, at a shop decision before the model acts (a scripted step outside the cap)
        "AOV": dict(scripted=False, money=False, ao=True, aov=True),
        # shop20 facts (shop20/facts/facts.md Part B; lookahead_hand_rule.LookaheadHandV2Var): LH2AO with LH v2's own
        # (draws, depth, from_ante, peek, to_ante). d16 / d4: draws 16 / 4; a4 / a1: from Ante 4 / 1; a4only: LH at Ante 4
        # only (AO's network from Ante 5); pk / pk3: a DIAGNOSTIC that peeks at the true draw order (depth 2 / 3), never
        # a recorded agent row (rust_shop_panel.record refuses it)
        "LH2AOd16": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(16, 2, 5, False, 8)),
        "LH2AOd4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(4, 2, 5, False, 8)),
        "LH2AOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8)),
        "LH2AOa1": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 1, False, 8)),
        "LH2AOa4only": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 4)),
        "LH2AOpk": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(1, 2, 5, True, 8)),
        "LH2AOpk3": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(1, 3, 5, True, 8)),
        # shop21 (shop21_plan.md sections 2-3; replacement_rule): R, the score-checked one-joker replacement at the
        # agent's shop exit in Antes 4-6, before AO. RAO = AO plus R (Stage A); LH2RAOa4 = LH2AOa4 plus R (Stage B)
        "RAO": dict(scripted=False, money=False, ao=True, rao=True),
        "LH2RAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rao=True),
        # shop22 (shop22_plan.md sections 2-3; replacement_rule RB): R scored against the upcoming boss, before AO.
        # RBAO = AO plus RB (Stage A); LH2RBAOa4 = LH2AOa4 plus RB (Stage B). Flag `rb` (never `rao`)
        "RBAO": dict(scripted=False, money=False, ao=True, rb=True),
        "LH2RBAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rb=True),
        # shop25 (shop25_plan.md sections 2-3; replacement_rule RR): R plus up to 5 score-checked rerolls at the exit,
        # before AO. RRAO = AO plus RR (Stage A); LH2RRAOa4 = LH2AOa4 plus RR (Stage B). Flag `rr` (never `rao`)
        "RRAO": dict(scripted=False, money=False, ao=True, rr=True),
        "LH2RRAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr=True),
        # Round 27 (round27_plan.md sections 2-3): RR78 = RR unchanged with its scope Antes 4-8 (replacement_rule.ANTES_78).
        # LH2RR78AOa4 = LH2RRAOa4 with flag `rr78` (never `rr`, so shop25's two `rr` arms stay the only ones)
        "LH2RR78AOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True),
        # Round 28 (round28_plan.md sections 2-3): B1 = a $0 floor and $0 trade reserve after RR78's floor stop at the
        # last shop before the Ante 8 Boss (replacement_rule.fire_b1). LH2RR78B1AOa4 = LH2RR78AOa4 plus flag `b1`
        "LH2RR78B1AOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True,
                              b1=True),
        # Round 29 (round29_plan.md sections 2-3; lhf_rule): LHF = LH v2 also plays The Wheel / House / Mark / Fish at
        # Antes 4-7 from public information. LHF2RR78AOa4 = LH2RR78AOa4 plus flag `lhf` (lhf_rule imported for it only)
        "LHF2RR78AOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True,
                             lhf=True),
        # Round 30 (round30_plan.md v4 sections 2-3 and amendment A1; dc_rule): DC = buy Director's Cut at a shop visit
        # entry and reroll a listed Ante 8 Boss. LHF2RR78DCAOa4 = LHF2RR78AOa4 plus flag `dc` (dc_rule imported for it only)
        "LHF2RR78DCAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True,
                               lhf=True, dc=True),
        # Round 31 (round31_plan.md v3 sections 2 and 7, amendment A1; ld_rule): LD = the last-hand dig. LHF2RR78LDAOa4 =
        # LHF2RR78AOa4 plus flag `ld` (ld_rule imported for it only); LHF2RR78LDsAOa4 = the shadow (`ld="shadow"`: LD
        # logs what it would do and the control's action stands)
        "LHF2RR78LDAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True,
                               lhf=True, ld=True),
        "LHF2RR78LDsAOa4": dict(scripted=False, money=False, lh=2, ao=True, lh_var=(8, 2, 4, False, 8), rr78=True,
                                lhf=True, ld="shadow"),
        # shop26 Stage B (shop26/stageB_prereg.md; shop26_stage_b, copier_trade_rule, joker_order_rule AO2): AO26 = AO
        # plus the shadow recorder (the scan); AO2 replaces AO; Kk / Kf = rule K (copier trade) before the reorder,
        # with (Kk) or without (Kf) the sale mask on the bought copier. Flags `s26`, `ao2`, `k`, `kfam` (never `rao`)
        "AO26": dict(scripted=False, money=False, ao=True, s26=True),
        "AO2": dict(scripted=False, money=False, ao2=True, s26=True),
        "KkAO2": dict(scripted=False, money=False, ao2=True, s26=True, k="Kk", kfam="AO2"),
        "KfAO2": dict(scripted=False, money=False, ao2=True, s26=True, k="Kf", kfam="AO2"),
        "KkAO": dict(scripted=False, money=False, ao=True, s26=True, k="Kk", kfam="AO"),
        "KfAO": dict(scripted=False, money=False, ao=True, s26=True, k="Kf", kfam="AO"),
        # shop26 Stage C (shop26/stageC_prereg.md sections 2, 5 and 6; shop26_stage_c): AO1 = AO VERSION 1 at shop exits
        # of Antes 1-8 (`ao_antes`; every other `ao` arm keeps Antes 3-8). AO1C = the evaluation arm of P, O and OT (the
        # network plays the hands, no LH, no RR) with the Blueprint recorder; AO1SC = the AO1 parent scan (Stage B's
        # shadow recorder, K ranked in AO1 order, never stepped). Flag `s26c` (never `s26`: no Stage B fence applies)
        "AO1C": dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec"),
        "AO1SC": dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="scan"),
        # Round 33 Step 1 (round33/step1_prereg.md section 3; build_design.md "Arms"): AO1C plus R's shadow (`r33sh`,
        # round33_shadow: R decides at every Antes 4-8 exit and never acts), plus R (`rao`), plus RR78 (`rr78`)
        "SHAO1C": dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec", r33sh=True),
        "RAO1C": dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec", rao=True),
        "RR78AO1C": dict(scripted=False, money=False, ao=True, ao_antes=jor.ANTES_AO1, s26c="rec", rr78=True)}

# shop26 Stage C: the arms the Stage C route plays (rust_shop_panel.py --stage-c-manifest); no other route plays them
SHOP26C_ARMS = ("AO1C", "AO1SC")
# Round 33 Step 1: the arms its runs (a), (b1) and (b2) play (scripts/round33_run.py)
ROUND33_ARMS = ("SHAO1C", "RAO1C", "RR78AO1C")


def stage_c_arm(arm: str) -> bool:
    """shop26 Stage C: an arm with the `s26c` flag (plays only on the Stage C route)."""
    return bool(ARMS[arm].get("s26c"))


def rr_arm(arm: str) -> bool:
    """RR plays in this arm: shop25's `rr` arms and Round 27's `rr78` arm."""
    return bool(ARMS[arm].get("rr") or ARMS[arm].get("rr78"))


def rr_antes(arm: str) -> tuple[int, ...]:
    """The antes whose agent shop exits RR fires at in this arm: R's own (4-6), or 4-8 for `rr78`."""
    return rao.ANTES_78 if ARMS[arm].get("rr78") else rao.ANTES


def lhf_arm(arm: str) -> bool:
    """Round 29: LHF plays this arm's F decisions (`lhf_rule.LHFHand`)."""
    return bool(ARMS[arm].get("lhf"))


def ld_arm(arm: str) -> bool:
    """Round 31: LD (`ld_rule.LDHand`) plays this arm's hand decisions, acting or (`ld="shadow"`) logging only."""
    return bool(ARMS[arm].get("ld"))


def lh_config(arm: str) -> dict[str, Any]:
    """The arm's `lh` identity block: LH v1's or LH v2's config, or (shop20) its variant's own."""
    v = ARMS[arm].get("lh_var")
    if v is not None:
        return lhr.config_v2_variant(*v)
    return lhr.config_v2() if ARMS[arm].get("lh") == 2 else lhr.config()


# shop20 (shop20_plan.md sections 2 and 7): the primary block 951000-951799 is reserved for the production run
# (LH2AOa4 vs LH2AO, notes/decisions/rust_port/shop20/results/pipeline.sh). Any arm on any of its deals is refused unless
# SHOP20_PRODUCTION_ENV is "1", which only `rust_shop_panel.py --shop20-production` sets.
SHOP20_RESERVED = (951000, 951799)
SHOP20_PRODUCTION_ENV = "SHOP20_PRODUCTION"
SHOP20_ARMS = ("LH2AO", "LH2AOa4")


class Shop20ReservedDeal(SystemExit):
    """A shop20 reserved deal requested without the production flag."""


def shop20_reserved(seed: int) -> bool:
    return SHOP20_RESERVED[0] <= int(seed) <= SHOP20_RESERVED[1]


def check_shop20_deal(seed: int) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: refuse a shop20 reserved deal unless the
    production flag set the environment."""
    import os
    if shop20_reserved(seed) and os.environ.get(SHOP20_PRODUCTION_ENV) != "1":
        raise Shop20ReservedDeal(f"deal {seed} is reserved for the shop20 production run ({SHOP20_RESERVED[0]}-"
                                 f"{SHOP20_RESERVED[1]}); only rust_shop_panel.py --shop20-production may play it")


# shop21 (shop21_plan.md sections 4, 5 and 7): Stage A's block 933150-933299 (arms AO and RAO) and Stage B's block
# 952000-952999 (arms LH2AOa4 and LH2RAOa4) are reserved for the production runs. Any arm on any of their deals is
# refused unless SHOP21_PRODUCTION_ENV names the deal's stage and the arm is one of that stage's; only
# `rust_shop_panel.py --shop21-production` sets it.
SHOP21_BLOCKS = {"A": (933150, 933299), "B": (952000, 952999)}
SHOP21_ARMS = {"A": ("AO", "RAO"), "B": ("LH2AOa4", "LH2RAOa4")}
SHOP21_PRODUCTION_ENV = "SHOP21_PRODUCTION"


class Shop21ReservedDeal(SystemExit):
    """A shop21 reserved deal requested without the production flag, or by another arm."""


def shop21_stage(seed: int) -> str | None:
    """'A' or 'B' when the deal is in a shop21 reserved block, else None."""
    return next((st for st, (lo, hi) in SHOP21_BLOCKS.items() if lo <= int(seed) <= hi), None)


def check_shop21_deal(seed: int, arm: str | None = None) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: refuse a shop21 reserved deal unless the
    production flag set the environment to its stage and the arm (when given) is one of that stage's arms."""
    import os
    st = shop21_stage(seed)
    if st is None:
        return
    lo, hi = SHOP21_BLOCKS[st]
    if os.environ.get(SHOP21_PRODUCTION_ENV) != st:
        raise Shop21ReservedDeal(f"deal {seed} is reserved for shop21 Stage {st} ({lo}-{hi}); only rust_shop_panel.py "
                                 f"--shop21-production may play it")
    if arm is not None and arm not in SHOP21_ARMS[st]:
        raise Shop21ReservedDeal(f"deal {seed} (shop21 Stage {st}) is for arms {SHOP21_ARMS[st]} only, not {arm}")


# shop22 (shop22_plan.md sections 4, 5 and 9): Stage A's block 961100-961249 (arms RAO and RBAO) and Stage B's block
# 962000-962999 (arms LH2RAOa4 and LH2RBAOa4) are reserved for the production runs. Any arm on any of their deals is
# refused unless SHOP22_PRODUCTION_ENV names the deal's stage and the arm is one of that stage's; only
# `rust_shop_panel.py --shop22-production` sets it.
SHOP22_BLOCKS = {"A": (961100, 961249), "B": (962000, 962999)}
SHOP22_ARMS = {"A": ("RAO", "RBAO"), "B": ("LH2RAOa4", "LH2RBAOa4")}
SHOP22_PRODUCTION_ENV = "SHOP22_PRODUCTION"


class Shop22ReservedDeal(SystemExit):
    """A shop22 reserved deal requested without the production flag, or by another arm."""


def shop22_stage(seed: int) -> str | None:
    """'A' or 'B' when the deal is in a shop22 reserved block, else None."""
    return next((st for st, (lo, hi) in SHOP22_BLOCKS.items() if lo <= int(seed) <= hi), None)


def check_shop22_deal(seed: int, arm: str | None = None) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: refuse a shop22 reserved deal unless the
    production flag set the environment to its stage and the arm (when given) is one of that stage's arms."""
    import os
    st = shop22_stage(seed)
    if st is None:
        return
    lo, hi = SHOP22_BLOCKS[st]
    if os.environ.get(SHOP22_PRODUCTION_ENV) != st:
        raise Shop22ReservedDeal(f"deal {seed} is reserved for shop22 Stage {st} ({lo}-{hi}); only rust_shop_panel.py "
                                 f"--shop22-production may play it")
    if arm is not None and arm not in SHOP22_ARMS[st]:
        raise Shop22ReservedDeal(f"deal {seed} (shop22 Stage {st}) is for arms {SHOP22_ARMS[st]} only, not {arm}")


# shop25 (shop25_plan.md sections 4, 5, 8 and 9): Stage A's block 963100-963249 (arms RAO and RRAO) and Stage B's block
# 964000-965249 (amendment A1; arms LH2RAOa4 and LH2RRAOa4) are reserved for the production runs. Any arm on any of their deals is
# refused unless SHOP25_PRODUCTION_ENV names the deal's stage and the arm is one of that stage's; only
# `rust_shop_panel.py --shop25-production` sets it. Smoke, identity and test deals (963000-963059) need no flag.
SHOP25_BLOCKS = {"A": (963100, 963249), "B": (964000, 965249)}   # B extended by amendment A1 (N = 1250)
SHOP25_ARMS = {"A": ("RAO", "RRAO"), "B": ("LH2RAOa4", "LH2RRAOa4")}
SHOP25_PRODUCTION_ENV = "SHOP25_PRODUCTION"


# Round 27 (round27_plan.md section 8, the frozen permission table): Stage A replays on shop25's Stage B block
# 964000-965249 (admitted by check_shop25_deal), Stage B 966000-967999, the Linux identity check 968000-968059. Arms
# LH2RRAOa4 and LH2RR78AOa4 only, and only when ROUND27_PRODUCTION_ENV names the deal's stage; only
# `rust_shop_panel.py --round27-production` sets it.
ROUND27_BLOCKS = {"A": (964000, 965249), "B": (966000, 967999), "I": (968000, 968059)}
ROUND27_ARMS = ("LH2RRAOa4", "LH2RR78AOa4")
ROUND27_PRODUCTION_ENV = "ROUND27_PRODUCTION"


class Round27ReservedDeal(SystemExit):
    """A Round 27 reserved deal requested without the production flag, or by another arm."""


def round27_stage(seed: int) -> str | None:
    """'A', 'B' or 'I' when the deal is in a Round 27 block, else None."""
    return next((st for st, (lo, hi) in ROUND27_BLOCKS.items() if lo <= int(seed) <= hi), None)


def check_round27_deal(seed: int, arm: str | None = None) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: refuse a Round 27 Stage B or identity
    deal unless the production flag set the environment to its stage and the arm (when given) is a Round 27 arm.
    Stage A's deals are shop25's; check_shop25_deal admits them."""
    import os
    st = round27_stage(seed)
    if st is None or st == "A":
        return
    lo, hi = ROUND27_BLOCKS[st]
    if os.environ.get(ROUND27_PRODUCTION_ENV) != st:
        raise Round27ReservedDeal(f"deal {seed} is reserved for Round 27 Stage {st} ({lo}-{hi}); only rust_shop_panel.py "
                                  f"--round27-production {st} may play it")
    if arm is not None and arm not in ROUND27_ARMS:
        raise Round27ReservedDeal(f"deal {seed} (Round 27 Stage {st}) is for arms {ROUND27_ARMS} only, not {arm}")


class Shop25ReservedDeal(SystemExit):
    """A shop25 reserved deal requested without the production flag, or by another arm."""


def shop25_stage(seed: int) -> str | None:
    """'A' or 'B' when the deal is in a shop25 reserved block, else None."""
    return next((st for st, (lo, hi) in SHOP25_BLOCKS.items() if lo <= int(seed) <= hi), None)


def check_shop25_deal(seed: int, arm: str | None = None) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: refuse a shop25 reserved deal unless the
    production flag set the environment to its stage and the arm (when given) is one of that stage's arms."""
    import os
    st = shop25_stage(seed)
    if st is None:
        return
    lo, hi = SHOP25_BLOCKS[st]
    if os.environ.get(SHOP25_PRODUCTION_ENV) != st:
        if st == "B" and os.environ.get(ROUND27_PRODUCTION_ENV) == "A" and (arm is None or arm in ROUND27_ARMS):
            return                                   # Round 27 Stage A: its own permission (round27_plan.md section 8)
        raise Shop25ReservedDeal(f"deal {seed} is reserved for shop25 Stage {st} ({lo}-{hi}); only rust_shop_panel.py "
                                 f"--shop25-production may play it")
    if arm is not None and arm not in SHOP25_ARMS[st]:
        raise Shop25ReservedDeal(f"deal {seed} (shop25 Stage {st}) is for arms {SHOP25_ARMS[st]} only, not {arm}")


# Round 28 (round28_plan.md section 9, the frozen deal permissions; Sol r2 B4). Older admissions keep their own flags
# and requirements. `rust_shop_panel.py` (--round28-production 1|2, --round28-head) verifies the strict head manifest
# and the list / sizing / verdict hashes, then passes the verified admission (route + {arm: {agent: [deals]}}) in
# ROUND28_ADMISSION_ENV; every worker checks arm, copy and deal against it (`check_deal`, ShopController.start).
# - stage1: LH2RR78AOa4 / LH2RR78B1AOa4 on the committed Stage 1 (copy, deal) list; bypasses the shop25 / Round 27
#   block refusal on 964000-965249 and 966000-966599 for exactly those pairs.
# - stage2: the reserved 976200-979999 (smoke 976200-976219, experiment 977000-979999); every arm refused there
#   without it.
# - smoke: B1 on 963000-963059 (strict head manifest, no production flag).
# - panel: B1 on 100000-100299 (strict head manifest and the logged Stage 2 HELPS verdict, no production flag).
# B1 is refused on every other deal (966600-967999 stays Round 27's arms only).
ROUND28_ARMS = ("LH2RR78AOa4", "LH2RR78B1AOa4")
ROUND28_RESERVED = (976200, 979999)
ROUND28_SMOKE2, ROUND28_EXPERIMENT = (976200, 976219), (977000, 979999)
ROUND28_ROUTES = {"stage1": ((964000, 965249), (966000, 966599)), "stage2": (ROUND28_SMOKE2, ROUND28_EXPERIMENT),
                  "smoke": ((963000, 963059),), "panel": ((100000, 100299),)}
ROUND28_ADMISSION_ENV = "ROUND28_ADMISSION"


class Round28ReservedDeal(SystemExit):
    """A Round 28 reserved deal, or a B1 game, outside the verified Round 28 admission."""


def b1_arm(arm: str) -> bool:
    return bool(ARMS[arm].get("b1"))


def round28_admission() -> dict | None:
    """The verified admission rust_shop_panel's precheck passed to the workers ({"route", "pairs"}), or None."""
    import json
    import os
    raw = os.environ.get(ROUND28_ADMISSION_ENV)
    return json.loads(raw) if raw else None


def round28_admits(seed: int, arm: str, agent: str | None = None, routes=tuple(ROUND28_ROUTES),
                   any_copy: bool = False) -> bool:
    """The admission names (arm, agent, deal) under one of `routes`, and the deal is inside its route's ranges. Without
    a named copy nothing is admitted, unless `any_copy` (the panel's preliminary range scan only; worker entry and the
    panel's per-job check always name the copy)."""
    adm = round28_admission()
    if adm is None or adm.get("route") not in routes or arm not in ROUND28_ARMS:
        return False
    if not any(lo <= int(seed) <= hi for lo, hi in ROUND28_ROUTES[adm["route"]]):
        return False
    if not (agent or any_copy):
        return False
    per = (adm.get("pairs") or {}).get(arm) or {}
    lists = per.values() if not agent else [per.get(agent) or []]
    return any(int(seed) in {int(x) for x in v} for v in lists)


def check_round28_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: a B1 game, or any game on the reserved
    976200-979999, only inside the verified Round 28 admission (the reserved range under route stage2 only)."""
    lo, hi = ROUND28_RESERVED
    reserved = lo <= int(seed) <= hi
    if not (reserved or b1_arm(arm)):
        return
    if not round28_admits(seed, arm, agent, ("stage2",) if reserved else tuple(ROUND28_ROUTES), any_copy):
        raise Round28ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 28 admission "
                                  f"(B1 only on the committed Round 28 lists and routes; {lo}-{hi} reserved for Stage 2); "
                                  f"only rust_shop_panel.py's Round 28 routes may play it")


# Round 29 (round29_plan.md section 10, the frozen deal permissions; Sol r1 B5). `rust_shop_panel.py`
# (--round29-production smoke|A|B, --round29-head) verifies the strict head manifest, the committed list and the gate
# artifacts (receipts, sizing record, chunk schedule), then passes the verified admission (route + {arm: {agent:
# [deals]}}) in ROUND29_ADMISSION_ENV; every worker checks arm, copy and deal against it (`check_deal`).
# - smoke: LHF2RR78AOa4 on the committed smoke pairs in 964000-965249 (bypasses the shop25 / Round 27 refusal for them).
# - A: LHF2RR78AOa4 (Stage A list) and LH2RR78AOa4 (rerun list) on 966000-966599 (same bypass for those pairs).
# - B: the reserved 980000-982499, LH2RR78AOa4 and LHF2RR78AOa4 only; every arm refused there without it.
# - panel: LHF2RR78AOa4 on 100000-100299 after a logged Stage B HELPS verdict (strict head manifest).
# LHF2RR78AOa4 is refused on every other deal; the control's ordinary use is unchanged.
ROUND29_ARMS = ("LH2RR78AOa4", "LHF2RR78AOa4")
ROUND29_RESERVED = (980000, 982499)
ROUND29_ROUTES = {"smoke": ((964000, 965249),), "A": ((966000, 966599),), "B": (ROUND29_RESERVED,),
                  "panel": ((100000, 100299),)}
ROUND29_ROUTE_ARMS = {"smoke": ("LHF2RR78AOa4",), "A": ROUND29_ARMS, "B": ROUND29_ARMS, "panel": ("LHF2RR78AOa4",)}
ROUND29_ADMISSION_ENV = "ROUND29_ADMISSION"


class Round29ReservedDeal(SystemExit):
    """A Round 29 reserved deal, or an LHF game, outside the verified Round 29 admission."""


def round29_admission() -> dict | None:
    """The verified admission rust_shop_panel's Round 29 precheck passed to the workers ({"route", "pairs"}), or None."""
    import json
    import os
    raw = os.environ.get(ROUND29_ADMISSION_ENV)
    return json.loads(raw) if raw else None


def round29_admits(seed: int, arm: str, agent: str | None = None, routes=tuple(ROUND29_ROUTES),
                   any_copy: bool = False) -> bool:
    """The admission names (arm, agent, deal) under one of `routes`, the arm is one of that route's, and the deal is
    inside the route's range. Without a named copy nothing is admitted, unless `any_copy` (the panel's preliminary
    range scan only; worker entry and the panel's per-job check always name the copy)."""
    adm = round29_admission()
    route = None if adm is None else adm.get("route")
    if route not in routes or route not in ROUND29_ROUTES or arm not in ROUND29_ROUTE_ARMS[route]:
        return False
    if not any(lo <= int(seed) <= hi for lo, hi in ROUND29_ROUTES[route]):
        return False
    if not (agent or any_copy):
        return False
    per = (adm.get("pairs") or {}).get(arm) or {}
    lists = per.values() if not agent else [per.get(agent) or []]
    return any(int(seed) in {int(x) for x in v} for v in lists)


def check_round29_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: an LHF game, or any game on the reserved
    980000-982499, only inside the verified Round 29 admission (the reserved range under route B only)."""
    lo, hi = ROUND29_RESERVED
    reserved = lo <= int(seed) <= hi
    if not (reserved or lhf_arm(arm)):
        return
    if not round29_admits(seed, arm, agent, ("B",) if reserved else tuple(ROUND29_ROUTES), any_copy):
        raise Round29ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 29 admission "
                                  f"(LHF only on the committed Round 29 lists and routes; {lo}-{hi} reserved for Stage B); "
                                  f"only rust_shop_panel.py's Round 29 routes may play it")


# Round 30 (round30_plan.md v4 section 10, frozen): rust_shop_panel.py's Round 30 precheck verifies the head manifest,
# the committed lists, the sizing record or council confirmation, the chunk receipts and (panel) the HELPS receipt, then
# passes the verified admission ({"route", "pairs": {arm: {agent: [deals]}}, and on a two-block schedule
# "amendment_sha256"}) in ROUND30_ADMISSION_ENV; every worker checks arm, copy and deal against it (`check_deal`).
# - smoke / A: on the committed lists in 980000-980999 (LHF2RR78DCAOa4: smoke, Stage A treatment and skip lists;
#   LHF2RR78AOa4: the Stage A rerun list); bypasses the Round 29 Stage B reservation for those exact games only.
# - B: 983000-985999 (reserved for Round 30), LHF2RR78AOa4 and LHF2RR78DCAOa4 only; every arm refused there without it.
#   953000-955999 is held: every arm refused there unless route B's admission carries the dated amendment's hash.
# - panel: LHF2RR78DCAOa4 on 100000-100299 after a logged Stage B HELPS verdict (strict head manifest).
# LHF2RR78DCAOa4 is refused on every other deal.
ROUND30_ARMS = ("LHF2RR78AOa4", "LHF2RR78DCAOa4")
ROUND30_RESERVED = (983000, 985999)
ROUND30_HELD = (953000, 955999)
ROUND30_ROUTES = {"smoke": ((980000, 980999),), "A": ((980000, 980999),), "B": (ROUND30_RESERVED, ROUND30_HELD),
                  "panel": ((100000, 100299),)}
ROUND30_ROUTE_ARMS = {"smoke": ("LHF2RR78DCAOa4",), "A": ROUND30_ARMS, "B": ROUND30_ARMS, "panel": ("LHF2RR78DCAOa4",)}
ROUND30_ADMISSION_ENV = "ROUND30_ADMISSION"


class Round30ReservedDeal(SystemExit):
    """A Round 30 reserved or held deal, or a DC game, outside the verified Round 30 admission."""


def dc_arm(arm: str) -> bool:
    """Round 30: rule DC plays in this arm (`dc_rule`)."""
    return bool(ARMS[arm].get("dc"))


def round30_admission() -> dict | None:
    """The verified admission rust_shop_panel's Round 30 precheck passed to the workers, or None."""
    import json
    import os
    raw = os.environ.get(ROUND30_ADMISSION_ENV)
    return json.loads(raw) if raw else None


def _in(seed: int, rng: tuple) -> bool:
    return rng[0] <= int(seed) <= rng[1]


def round30_admits(seed: int, arm: str, agent: str | None = None, routes=tuple(ROUND30_ROUTES),
                   any_copy: bool = False) -> bool:
    """The admission names (arm, agent, deal) under one of `routes`, the arm is one of that route's, the deal is inside
    the route's range, and a held deal (953000-955999) comes with the amendment's hash. Without a named copy nothing is
    admitted, unless `any_copy` (the panel's preliminary range scan only)."""
    adm = round30_admission()
    route = None if adm is None else adm.get("route")
    if route not in routes or route not in ROUND30_ROUTES or arm not in ROUND30_ROUTE_ARMS[route]:
        return False
    if not any(_in(seed, r) for r in ROUND30_ROUTES[route]):
        return False
    if _in(seed, ROUND30_HELD) and not adm.get("amendment_sha256"):
        return False
    if not (agent or any_copy):
        return False
    per = (adm.get("pairs") or {}).get(arm) or {}
    lists = per.values() if not agent else [per.get(agent) or []]
    return any(int(seed) in {int(x) for x in v} for v in lists)


def check_round30_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """Every arm, every game (ShopController.start) and the panel's pre-check: a DC game, or any game on the reserved
    983000-985999 or the held 953000-955999, only inside the verified Round 30 admission (those ranges under route B
    only, the held one with the amendment's hash)."""
    blocked = _in(seed, ROUND30_RESERVED) or _in(seed, ROUND30_HELD)
    if not (blocked or dc_arm(arm)):
        return
    if not round30_admits(seed, arm, agent, ("B",) if blocked else tuple(ROUND30_ROUTES), any_copy):
        raise Round30ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 30 admission "
                                  f"(DC only on the committed Round 30 lists and routes; {ROUND30_RESERVED[0]}-"
                                  f"{ROUND30_RESERVED[1]} reserved and {ROUND30_HELD[0]}-{ROUND30_HELD[1]} held for "
                                  f"Stage B); only rust_shop_panel.py's Round 30 routes may play it")


# Round 31 (round31_plan.md v3 section 7, amendment A1): route P plays the two LD arms on the pinned Round 31 lists in
# 980000-980999 only (the shadow list in the shadow arm; smoke, screen and pilot lists in the LD arm).
ROUND31_ARMS = ("LHF2RR78LDAOa4", "LHF2RR78LDsAOa4")
ROUND31_ROUTES = {"P": ((980000, 980999),)}
ROUND31_ROUTE_ARMS = {"P": ROUND31_ARMS}
ROUND31_ADMISSION_ENV = "ROUND31_ADMISSION"
# The committed list files (scripts/round31_lists.py output under notes/decisions/rust_port/round31/lists/): name ->
# sha256 of the file's bytes. Route P admits a game only from a list whose text hashes to its pinned value here.
ROUND31_LIST_SHA256: dict[str, str] = {
    "pilot_01_a8_boss": "343cb0ed0f93cccb880a97679b4809ad63235bd3a19ccc6dd3c0731eec00142b",
    "pilot_02_a8_big": "b57df453996c19bdebe7e53885c90e1af559ece60fc764e38e0e4d01ea78fac8",
    "pilot_03_a8_small": "1d1c8153878718f5da541a6f8c1c61522faebb36dbec24a7587b3b0f26695b64",
    "pilot_04_a7_boss": "98e1abd62d53dfdd3c852e8e63828b4810be20f6c7ff7498d78a10be6d2a8e10",
    "pilot_05_a7_big": "825fc94eb9095ce0ef745389433c27b9efd319b1e0f1ed278e7ae077ce0d8af3",
    "pilot_06_a7_small": "e4b7d91742d839d39d552e4b25e6f117af838183ff659380e57cc3bc0d6c885d",
    "pilot_07_a6_boss": "bd4620f5d57ad0a99a97011332d7fcd08ef233b854e4ebf5dbd428a6e83993b4",
    "pilot_08_a6_big": "6167cf1375f2e02d7bd87f7bcbcd1c470aef951043cbf15a804479ead0e17973",
    "pilot_09_a6_small": "2ec7c1d8bb3dfc43fd6949c5ccbd8a1fd15d3990685c29748e47a66fe57dce6b",
    "pilot_10_a5_boss": "5fb67d42f2271e3e44228c262c041897db4f5b0a498478cadfd1d96573f4f9b4",
    "pilot_11_a5_big": "e744229b668359937cae56215c183b442c23b9cb3b8b8182cd1b984b632cbfa8",
    "pilot_12_a5_small": "1ef305316036d07d2030c126e6c6c5c6ef1388d3076a7a7f21e750fe380a8158",
    "pilot_13_a4_boss": "4b5949ef32d1f7ef76adb5528d159340504023d2f3d6777c92284a82cc8e7428",
    "pilot_14_a4_big": "d886be15c951d62185f4e6171e9dc7205df6754fd88272127d3cad4ce4019988",
    "screen": "41d8724f0dee7971176e8fb919c8f3ba878f02836e19c174d34b394e66a94a5b",
    "shadow": "a6cd70e36fee6c8c933859861cab87153f23d004815ae9603119f4b60e55dc5c",
    "smoke": "320d007b17fe84d97ccc2e170e5b4d8bfab2ee368836afb3055589b4617f5b4a"}


class Round31ReservedDeal(SystemExit):
    """An LD game outside the verified Round 31 admission (route P, the pinned lists, the list's own arm)."""


def round31_list_text(pairs) -> str:
    """A Round 31 list file's bytes: one '<agent> <deal>' line per game, in dispatch order."""
    return "".join(f"{a} {int(d)}\n" for a, d in pairs)


def round31_list_arm(name: str) -> str:
    """The arm a Round 31 list is played in: the shadow list in the shadow arm, every other list in the LD arm."""
    return ROUND31_ARMS[1] if name == "shadow" else ROUND31_ARMS[0]


def round31_admission() -> dict | None:
    """The admission the Round 31 dispatcher passed to its workers ({"route": "P", "lists": [{name, sha256, pairs}]}),
    or None."""
    import json
    import os
    raw = os.environ.get(ROUND31_ADMISSION_ENV)
    return json.loads(raw) if raw else None


def round31_admits(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> bool:
    """Route P names (arm, agent, deal): the arm is an LD arm, the deal is in 980000-980999, and some admitted list
    whose text hashes to its pinned sha256 belongs to this arm and holds (agent, deal). Without a named copy nothing is
    admitted, unless `any_copy` (a preliminary range scan only)."""
    import hashlib
    adm = round31_admission()
    if adm is None or adm.get("route") not in ROUND31_ROUTES or arm not in ROUND31_ROUTE_ARMS[adm["route"]]:
        return False
    if not any(_in(seed, r) for r in ROUND31_ROUTES[adm["route"]]) or not (agent or any_copy):
        return False
    for lst in adm.get("lists") or []:
        pairs = [(str(a), int(d)) for a, d in lst.get("pairs") or []]
        sha = hashlib.sha256(round31_list_text(pairs).encode()).hexdigest()
        if ROUND31_LIST_SHA256.get(lst.get("name")) != sha or lst.get("sha256") != sha:
            continue
        if round31_list_arm(lst["name"]) == arm and any(d == int(seed) and (any_copy or a == agent) for a, d in pairs):
            return True
    return False


def check_round31_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """Every game: an LD arm plays only inside the verified Round 31 admission."""
    if not ld_arm(arm):
        return
    if not round31_admits(seed, arm, agent, any_copy):
        raise Round31ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 31 admission "
                                  f"(LD only on the pinned Round 31 lists in {ROUND31_ROUTES['P'][0][0]}-"
                                  f"{ROUND31_ROUTES['P'][0][1]}, each list in its own arm)")


# Round 32 (round32_plan.md v4 sections 3.1 and 11): route S replays LHF2RR78AOa4 on exactly the copy-deals of the frozen
# sample list (the identity list is a subset). The list (291 KB) is too large for an environment string, so the worker
# reads the committed file and requires its bytes to hash to the pin here and in the admission. Every other game is
# refused while the admission is set, and the admission refuses itself when another round's admission is also set.
ROUND32_ARMS = ("LHF2RR78AOa4",)
ROUND32_ROUTES = {"S": ((980000, 980999),)}
ROUND32_ROUTE_ARMS = {"S": ROUND32_ARMS}
ROUND32_ADMISSION_ENV = "ROUND32_ADMISSION"
ROUND32_LIST_DIR = ("notes", "decisions", "rust_port", "round32", "lists")
ROUND32_LIST_SHA256 = {"sample": "42037e3a5220b0973cdb30e94391b2c9752680675408c9c681910a7debd5f41a",
                       "identity30": "ae6d73719d6ddb4115360a5728a910859e70775b9bdd77809633670139f0d156",
                       "rr78_replay20": "a4e2feee505a325e997b533972cd9fef2827e3029265a3755c8ad0bd64ad07a9"}
ROUND32_AGENT = "shop13c_s{}+ov2"                   # copy k plays agent shop13c_sk+ov2 (plan section 2)
_round32_memo: dict[str, Any] = {}


class Round32ReservedDeal(SystemExit):
    """A game outside the verified Round 32 admission while that admission is set."""


def round32_list_path(name: str):
    from pathlib import Path
    return Path(__file__).resolve().parents[1].joinpath(*ROUND32_LIST_DIR, f"{name}.tsv")


def round32_list(name: str) -> list[dict[str, str]]:
    """The rows of a committed Round 32 list, refused (SystemExit) unless its bytes hash to the pinned sha256. The file
    is read and hashed at every call, so the rows returned are the bytes checked now, never rows memoized before the
    file changed (Round 32 code review r3 item 4, fix A point 15); only the parse of the pinned bytes is memoized."""
    import csv
    import hashlib
    import io
    raw = round32_list_path(name).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != ROUND32_LIST_SHA256[name]:
        raise Round32ReservedDeal(f"Round 32 list {name}: sha256 {sha} is not the pinned {ROUND32_LIST_SHA256[name]}")
    if name not in _round32_memo:
        _round32_memo[name] = list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))
    return _round32_memo[name]


def round32_admission() -> dict | None:
    """The admission the Round 32 dispatcher passed to its workers ({"route": "S", "list": "sample", "sha256"}), or
    None."""
    import json
    import os
    raw = os.environ.get(ROUND32_ADMISSION_ENV)
    return json.loads(raw) if raw else None


def round32_admits(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> bool:
    """Route S names (arm, agent, deal): the arm is LHF2RR78AOa4, the deal is in 980000-980999, no other round's
    admission is set, the admission names the sample list by its pinned sha256, the committed file hashes to it, and
    the list holds (agent, deal). Without a named copy nothing is admitted, unless `any_copy` (a range scan only)."""
    import os
    adm = round32_admission()
    if adm is None or adm.get("route") not in ROUND32_ROUTES or arm not in ROUND32_ROUTE_ARMS[adm["route"]]:
        return False
    if any(os.environ.get(e) for e in (ROUND29_ADMISSION_ENV, ROUND30_ADMISSION_ENV, ROUND31_ADMISSION_ENV)):
        return False
    if not any(_in(seed, r) for r in ROUND32_ROUTES[adm["route"]]) or not (agent or any_copy):
        return False
    if adm.get("list") != "sample" or adm.get("sha256") != ROUND32_LIST_SHA256["sample"]:
        return False
    rows = round32_list("sample")
    return any(int(r["deal"]) == int(seed) and (any_copy or ROUND32_AGENT.format(int(r["copy"])) == agent)
               for r in rows)


def check_round32_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """While the Round 32 admission is set, every game must be one it admits (any other arm, copy or deal refuses)."""
    if round32_admission() is None:
        return
    if not round32_admits(seed, arm, agent, any_copy):
        raise Round32ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 32 admission "
                                  f"(LHF2RR78AOa4 only, on the copy-deals of the pinned sample list in "
                                  f"{ROUND32_ROUTES['S'][0][0]}-{ROUND32_ROUTES['S'][0][1]})")


# Round 34 (round34/prereg.md v4 sections 4 and 13 item 1): LHF2RR78AOa4 with the parents (shop13c_s{k}+ov2) or the
# candidates (shop26c2p1_s{k}+ov2), copy k with copy k only, on exactly the games of the committed list files of one
# stage. Each list is `round31_list_text` ("<agent> <deal>\n", dispatch order) under ROUND34_LIST_DIR, written by
# scripts/round34_check.py's builder and pinned here; the worker re-reads and hashes the file at every call. While the
# admission is set every other game is refused, and the admission refuses itself beside another round's admission.
# The panel stage also needs the committed fresh HELPS receipt, its sha256 in the admission (`round34_fresh_helps`).
# 927000-928499 is reserved for the fresh stage: every arm is refused there unless the fresh admission admits the game.
ROUND34_ARMS = ("LHF2RR78AOa4",)
ROUND34_ADMISSION_ENV = "ROUND34_ADMISSION"
ROUND34_RESERVED = (927000, 928499)
ROUND34_AGENTS = {"candidate": "shop26c2p1_s{}+ov2", "parent": "shop13c_s{}+ov2"}
ROUND34_STAGES = {"smoke": {"lists": ("smoke_parent", "smoke_candidate"), "range": (980000, 980999)},
                  "pilot": {"lists": ("pilot",), "range": (980000, 980999)},
                  "fresh": {"lists": ("fresh_candidate", "fresh_parent"), "range": ROUND34_RESERVED},
                  "panel": {"lists": ("panel",), "range": (100000, 100299)}}
ROUND34_LIST_DIR = ("notes", "decisions", "rust_port", "round34", "lists")
ROUND34_RECEIPT_DIR = ("notes", "decisions", "rust_port", "round34", "receipts")
ROUND34_LIST_SHA256 = {
    "smoke_parent": "9a92dd56f5dd390df01afa19a95a9ca0bcf697879e94a6fe6c36e51b24fba0db",
    "smoke_candidate": "ce98b5a1e3bbfc478ebe41777b4a5766d08e58985da8900cf757b58fe859cd1e",
    "pilot": "f4956bb760114b3de38f2d3b9f2ef99f9c0685fbc84d8f207ec250a131b5100a",
    "fresh_candidate": "cae88db5a7ad4a11a69ac01a67c78315e05bb331e4d9df571a05e0479f2acb3b",
    "fresh_parent": "e63f87787f5b1c3c9669a5737e66f3bab7cec441b3a7f77497470d8d9b61a125",
    "panel": "67e724f92ae0e2d71d480e26b5dbe8a374b9c75d93ec5b988002d6e95d826320"}
_round34_memo: dict[tuple[str, str], frozenset] = {}


class Round34ReservedDeal(SystemExit):
    """A game outside the verified Round 34 admission while it is set, or on 927000-928499 outside the fresh stage."""


def round34_list_path(name: str):
    from pathlib import Path
    return Path(__file__).resolve().parents[1].joinpath(*ROUND34_LIST_DIR, f"{name}.txt")


def round34_list(name: str) -> frozenset:
    """The (agent, deal) games of a committed Round 34 list, refused (SystemExit) unless its bytes hash to the pinned
    sha256. The file is read and hashed at every call (Round 32's rule); only the parse of the pinned bytes is memoized."""
    import hashlib
    raw = round34_list_path(name).read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    if sha != ROUND34_LIST_SHA256[name]:
        raise Round34ReservedDeal(f"Round 34 list {name}: sha256 {sha} is not the pinned {ROUND34_LIST_SHA256[name]}")
    if (name, sha) not in _round34_memo:
        _round34_memo[(name, sha)] = frozenset((a, int(d)) for a, d in (ln.split(" ") for ln in raw.decode().splitlines()))
    return _round34_memo[(name, sha)]


def round34_fresh_helps(sha256) -> bool:
    """The panel stage's launch input (prereg section 13 item 1, Round 29's `verdict_sha256` pattern): the committed fresh
    receipt (round34_run.py's `round34-receipt-v1`, written by round34_check.py `receipt`) hashes to the logged
    `sha256`, says HELPS, and binds the pinned fresh lists. Read and hashed at every call; any failure refuses."""
    import hashlib
    import json
    from pathlib import Path
    try:
        raw = Path(__file__).resolve().parents[1].joinpath(*ROUND34_RECEIPT_DIR, "fresh.json").read_bytes()
        doc = json.loads(raw)
    except (OSError, ValueError):
        return False
    lists = {n: ROUND34_LIST_SHA256[n] for n in ROUND34_STAGES["fresh"]["lists"]}
    return (isinstance(sha256, str) and hashlib.sha256(raw).hexdigest() == sha256 and isinstance(doc, dict)
            and doc.get("schema") == "round34-receipt-v1" and doc.get("stage") == "fresh" and doc.get("host") == "mac"
            and doc.get("status") == "HELPS" and doc.get("pass") is True and doc.get("lists") == lists)


def round34_admission() -> dict | None:
    """The admission the Round 34 driver passed to its workers ({"stage", "lists": [{"name", "sha256"}]}), or None when
    unset. Any set value (empty included) whose fields are not exactly typed (a stage name of the table, a list of
    {"name": str, "sha256": str}) is an admission of nothing (never None, which would admit every deal outside the
    reserved block)."""
    import json
    import os
    raw = os.environ.get(ROUND34_ADMISSION_ENV)
    if raw is None:
        return None
    try:
        adm = json.loads(raw)
    except ValueError:
        adm = None
    ok = isinstance(adm, dict) and isinstance(adm.get("stage"), str) and adm["stage"] in ROUND34_STAGES \
        and isinstance(adm.get("lists"), list) and all(isinstance(x, dict) and isinstance(x.get("name"), str)
                                                        and isinstance(x.get("sha256"), str) for x in adm["lists"])
    return adm if ok else {"stage": None, "lists": []}


def round34_admits(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> bool:
    """The stage names (arm, agent, deal): the arm is LHF2RR78AOa4, no other round's admission is set, the deal is in
    the stage's range, every list the admission names belongs to the stage with its pinned sha256, the committed file
    hashes to it, and one of them holds (agent, deal). Without a named copy nothing is admitted, unless `any_copy` (a
    range scan only)."""
    import os
    adm = round34_admission()
    if adm is None or arm not in ROUND34_ARMS or not (agent or any_copy):
        return False
    if any(os.environ.get(e) for e in (ROUND28_ADMISSION_ENV, ROUND29_ADMISSION_ENV, ROUND30_ADMISSION_ENV,
                                       ROUND31_ADMISSION_ENV, ROUND32_ADMISSION_ENV)):
        return False
    stage = ROUND34_STAGES.get(adm.get("stage"))
    lists = adm.get("lists")
    if stage is None or not _in(seed, stage["range"]) or not lists:
        return False
    if adm["stage"] == "panel" and not round34_fresh_helps(adm.get("receipt_sha256")):
        return False
    named = [(x["name"], x["sha256"]) for x in lists]    # typed by round34_admission
    if any(n not in stage["lists"] or s != ROUND34_LIST_SHA256[n] for n, s in named):
        return False
    return any((agent, int(seed)) in games or (any_copy and any(d == int(seed) for _, d in games))
               for games in (round34_list(n) for n, _ in named))


def check_round34_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """While the Round 34 admission is set, every game must be one it admits; without it, every arm is refused on the
    reserved 927000-928499."""
    adm = round34_admission()
    if adm is None and not _in(seed, ROUND34_RESERVED):
        return
    if not round34_admits(seed, arm, agent, any_copy):
        raise Round34ReservedDeal(f"deal {seed} arm {arm} copy {agent or '-'}: outside the verified Round 34 admission "
                                  f"(LHF2RR78AOa4 only, on the pinned lists of one stage; {ROUND34_RESERVED[0]}-"
                                  f"{ROUND34_RESERVED[1]} reserved for the fresh stage)")


def check_deal(seed: int, arm: str, agent: str | None = None, any_copy: bool = False) -> None:
    """Every reserved-block refusal, in the order ShopController.start applies them (the panel's precheck calls the same
    function). The verified Round 28 Stage 1 admission, or a Round 29 smoke or Stage A admission, bypasses the shop25 /
    Round 27 refusal for its pairs only, and only for a named copy (`any_copy`: the panel's preliminary range scan,
    before the per-job check names each copy). A Round 30, 31 or 32 admission bypasses the Round 29 refusal (its LHF
    rule and its reserved 980000-982499) for the admitted (arm, copy, deal) only; so does a Round 34 admission."""
    check_shop20_deal(seed)                        # shop20: the reserved block, every arm
    check_shop21_deal(seed, arm)                   # shop21: the reserved blocks, every arm
    check_shop22_deal(seed, arm)                   # shop22: the reserved blocks, every arm
    if not (round28_admits(seed, arm, agent, ("stage1",), any_copy) or
            round29_admits(seed, arm, agent, ("smoke", "A"), any_copy)):
        check_shop25_deal(seed, arm)               # shop25: the reserved blocks, every arm
        check_round27_deal(seed, arm)              # Round 27: the reserved blocks, every arm
    check_round28_deal(seed, arm, agent, any_copy)  # Round 28: B1 and the Stage 2 reservation
    if not (round30_admits(seed, arm, agent, tuple(ROUND30_ROUTES), any_copy) or
            round31_admits(seed, arm, agent, any_copy) or round32_admits(seed, arm, agent, any_copy) or
            round34_admits(seed, arm, agent, any_copy)):
        check_round29_deal(seed, arm, agent, any_copy)  # Round 29: LHF and the Stage B reservation
    check_round30_deal(seed, arm, agent, any_copy)  # Round 30: DC, the Stage B reservation and the held block
    check_round31_deal(seed, arm, agent, any_copy)  # Round 31: LD only on route P's pinned lists
    check_round32_deal(seed, arm, agent, any_copy)  # Round 32: route S admits exactly the pinned sample's games
    check_round34_deal(seed, arm, agent, any_copy)  # Round 34: one stage's pinned lists; 927000-928499 reserved


@dataclass(frozen=True)
class VoucherSlot:
    """Round 30 (plan 3.6): one voucher in the shop's voucher area: key, cost, its RedeemVoucher table index (None: no
    entry) and whether that index is legal under the live mask. Read in both arms on a Round 30 route (the visit-entry
    log) and by `dc_rule` (the purchase predicate)."""
    key: str
    cost: int
    index: int | None
    legal: bool


def voucher_slots(raw: dict[str, Any], mask, table: list) -> list[VoucherSlot]:
    """The live voucher slot at a shop decision (ShopSnapshot.raw), each card's RedeemVoucher index and its mask bit."""
    idx = {int(fa.entity_target): i for i, fa in enumerate(table)
           if int(fa.action_type) == REDEEM and fa.entity_target is not None}
    out = []
    for e, c in enumerate(raw.get("shop_vouchers") or []):
        i = idx.get(e)
        out.append(VoucherSlot(vr.card_key(c), int(c.cost), i, bool(i is not None and i < len(mask) and mask[i])))
    return out


def round30_entry(seed: int, step: int, visit: int, raw: dict[str, Any], mask, table: list) -> dict:
    """Round 30 (plan 3.6, both arms): the visit-entry row: ante, visit number, pre-action step, dollars_in, the voucher
    slot (key, cost, redeem index, legal)."""
    return {"seed": seed, "step": step, "visit": visit, "ante": int(raw["round_resets"]["ante"]),
            "dollars_in": int(raw.get("dollars", 0)),
            "vouchers": [[s.key, s.cost, s.index, int(s.legal)] for s in voucher_slots(raw, mask, table)]}


LHK_CONFIG ={"version": 1, "play": "LH's exact slot",
              "discard": "the network's discard if it chose one, else its most probable legal discard (policy "
                         "distribution under the mask, legal Discard slots, LH's forced-card filter)",
              "aside": "the network's choice"}
LHS_CONFIG = {"version": 1, "acts": False, "labels": "lh_sink at every routed decision; the network's choice stands"}
# per-game counters (row fields lhk_* / lhs_*; never lh_*, so shop11/shop17's LH checks read the LH counters alone)
LHK_COUNTERS = ("decisions", "play", "disc_net_kept", "disc_net_greedy", "disc_replaced", "changed", "forced_filtered")
LHS_COUNTERS = ("labels", "aside", "disagree", "kind_flips")


def lhk_route(types, a_net: int, a_lh: int, net_discard) -> tuple[int, str]:
    """shop18 LHK at a routed decision where LH did not step aside: (the action, the case). LH's play slot is taken
    exactly ('play'); for an LH discard the network's discard stands if it chose one ('disc_net_kept'), else
    `net_discard()` (its most probable legal discard; 'disc_net_greedy'). `types[i]` is slot i's action type."""
    if int(types[a_lh]) == lhr.PLAY:
        return int(a_lh), "play"
    if int(types[a_net]) == lhr.DISCARD:
        return int(a_net), "disc_net_kept"
    return int(net_discard()), "disc_net_greedy"


def network_discard(model, obs, mask, table: list, forced, a_net: int) -> tuple[int, bool]:
    """(the network's most probable legal Discard slot, whether LH's forced-card filter removed a masked discard): one
    forward pass of the policy's own distribution under `mask` (as fading_ban_rule.greedy_pair: eval mode,
    obs_to_tensor, no grad, get_distribution with the menu bias and the slot and shop heads), restricted to slots that
    are legal under `mask`, of type Discard and hold the forced card (LH's own filter). Ties go to the lowest index.
    The full-mask argmax of the same pass must equal the network's played choice `a_net` (it is the played policy)."""
    import torch as th
    pol = model.policy
    if getattr(pol, "sell_rule", None) is not None:
        raise ValueError("network_discard: a policy with a sell rule changes predict's action; not supported")
    pol.set_training_mode(False)
    obs_t, _ = pol.obs_to_tensor(obs)
    with th.no_grad():
        probs = pol.get_distribution(obs_t, action_masks=mask).distribution.probs.cpu().numpy().reshape(-1)
    assert int(probs.argmax()) == int(a_net), f"LHK: the policy's argmax {int(probs.argmax())} != the played {a_net}"
    legal = [j for j, t in enumerate(table) if j < len(mask) and mask[j] and int(t.action_type) == lhr.DISCARD]
    ok = [j for j in legal if forced is None or forced in tuple(table[j].card_target)]
    if not ok:
        raise AssertionError("LHK: no legal Discard slot for an LH discard")
    return max(ok, key=lambda j: (float(probs[j]), -j)), len(ok) < len(legal)


SEQ_ROUNDS, SEQ_HANDS = 3, 3            # stage 2 sequence: 3 rounds x 3 hands, roughly the rest of an ante
N_HANDS = 32
# action type ids (jackdaw env/action_space.py; equal ids 0-20 on 0.2.3, stage1.md)
REROLL, NEXT_ROUND, SKIP_PACK, BUY, SELL_JOKER, USE, REDEEM, OPEN, PICK = 5, 6, 7, 8, 9, 11, 12, 13, 14
COSTED = {BUY: "shop_cards", OPEN: "shop_boosters", REDEEM: "shop_vouchers"}


@dataclass(frozen=True)
class Thresholds:
    """Set on 30 pilot seeds (offset 200000) by rule firing rates, not blinds (shop_baseline.tsv, entry 24)."""
    buy_bar: float = 0.01          # value per dollar a buy (or a Buffoon pack's expected pick) must clear
    swap_margin: float = 0.3       # offered value (board without the weakest) minus the weakest's value
    econ_discount: float = 0.5     # stage 2: projected dollars x (mean value per dollar of offers so far) x this


THRESHOLDS = Thresholds()
THRESHOLDS_STAGE2 = Thresholds(swap_margin=0.5, econ_discount=1.0)
THRESHOLDS_C2S = Thresholds(swap_margin=0.3, econ_discount=0.0)
ARM_THRESHOLDS = {"C": THRESHOLDS, "C3": THRESHOLDS, "D": THRESHOLDS, "C2": THRESHOLDS_STAGE2, "D2": THRESHOLDS_STAGE2,
                  "E2": THRESHOLDS_STAGE2, "C2s": THRESHOLDS_C2S,
                  # Round 31 (plan section 7, Sol r2): the LD arms at their baseline's value (LHF2RR78AOa4 falls back to
                  # THRESHOLDS)
                  "LHF2RR78LDAOa4": THRESHOLDS, "LHF2RR78LDsAOa4": THRESHOLDS}
MIN_SEEN, SEEN_CAP, PACK_DRAWS = 4, 12, 2000   # Buffoon pack estimate: offers needed, offers used, Monte Carlo draws


def reserve(ante: int, visit: int, schedule: str = "rising") -> int:
    """Dollars to keep after a purchase (scripted_shop.reserve)."""
    if ante >= 3:
        return 25
    return min(4 * visit, 20) if schedule == "rising" else 0


# --------------------------------------------------------------------------- valuation

def _sid(c) -> int:
    return int(c["sort_id"] if isinstance(c, dict) else c.sort_id)


def _dict(c) -> dict[str, Any]:
    return c if isinstance(c, dict) else c.source


def _passives(snap: rs3.ShopSnapshot, card, add: bool, hand_size: int | None = None) -> tuple[int, dict]:
    """scripted_shop._passives({**raw, "hand_size": hand_size}, card, add) (rust_shop_state.passives, step 3)."""
    return rs3.passives(snap, card, add, hand_size=hand_size)


def boss_target(raw: dict[str, Any]) -> float:
    return rs3.boss_target(raw)


class Valuation:
    """Joker / Planet values for one shop visit (scripted_shop.Valuation). Every board is scored on the same sampled
    hands with the same NOPEEK seeds, so with/without differences carry no sampling noise of their own.

    `snap` is the current decision's snapshot (the controller sets it every decision, as 42404f6 sets `raw`); the pool
    (`cards`, `card_dicts`) and the draws are the creating decision's. `pool` (a rust_hand_pool.HandPool; None =
    serial) scores stage-1 boards in helper processes with the same seeds, so values are bit-identical."""

    pool = None
    _tokens = iter(range(1, 1 << 62))

    def __init__(self, snap: rs3.ShopSnapshot, seed: int, n_hands: int = N_HANDS, stage: int = 1) -> None:
        self.snap = snap
        raw = snap.raw
        self.target = boss_target(raw)
        self.blind_chips = rs3.small_blind_chips(raw)
        dicts = [copy.deepcopy(c) for a in ("deck", "hand", "discard") for c in snap.d["areas"][a]]
        for c in dicts:
            c["debuff"] = False
            if c.get("facing", "front") == "back":
                c["facing"] = "front"
        self.card_dicts = dicts
        self.cards = [rs3.card(c) for c in dicts]
        rng = np.random.default_rng(seed)
        self.max_size = min(len(dicts), int(raw.get("hand_size", 8)) + 6)
        self.stage = stage
        if stage == 1:
            self.draws = [rng.permutation(len(dicts))[:self.max_size] for _ in range(n_hands)]
        else:                                          # a sequence of hands per sample, each dealt from the full pool
            self.draws = [[rng.permutation(len(dicts))[:self.max_size] for _ in range(SEQ_ROUNDS * SEQ_HANDS)] for _ in range(n_hands)]
        self.seed_base = (seed % 1_000_000) * 1000
        self.exchange = 0.0                            # stage 2: value per projected dollar (set by the controller)
        self._boards: dict[tuple, tuple[np.ndarray, np.ndarray]] = {}
        self.n_boards = 0
        self.seconds = 0.0
        self._token, self._visit_blob = next(Valuation._tokens), None
        self._combos: dict[tuple, list] = {}
        self._sb: tuple[Any, rs.ShopBoard] | None = None
        self._control = None                           # tests: a board-dict edit (negative controls)
        self._key_with_played = False                  # tests: O7's control key
        self.switched = ()                             # gates: rule-fix routes switched off on every board they touch
        self.record_seq, self.last_seqs, self.seq_control = False, None, ""   # tests: stage 2 records and controls
        self.last_size, self.last_seeds = None, []

    def fresh_copy(self) -> "Valuation":
        """A Valuation with this one's pool, draws and seeds and an empty board cache (the gates re-score with it)."""
        v = copy.copy(self)
        v._boards, v.n_boards, v.seconds, v._sb = {}, 0, 0.0, None
        v._token, v._visit_blob = next(Valuation._tokens), None
        return v

    @property
    def raw(self) -> dict[str, Any]:
        return self.snap.raw

    def shop_board(self) -> rs.ShopBoard:
        """The pad-route board factory on the current snapshot (42404f6's `_view` reads `self.raw`)."""
        if self._sb is None or self._sb[0] is not self.snap:
            self._sb = (self.snap, rs.ShopBoard(self.snap.d, self.card_dicts, self.blind_chips))
        return self._sb[1]

    def board_spec(self, jokers: list, levels, hand_size: int | None, probs: dict | None) -> dict[str, Any]:
        """What `_view(jokers, levels, size, probs)` fixes, as dicts: the board's input to rust_score.ShopBoard."""
        _, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
        return {"jokers": [_dict(j) for j in jokers], "hands": levels.hands, "size": max(1, min(hand_size, self.max_size)),
                "normal": probs.get("normal", 1), "seed_base": self.seed_base}

    def board(self, jokers: list, levels=None, hand_size: int | None = None, probs: dict | None = None) -> np.ndarray:
        return self._eval(jokers, levels, hand_size, probs)[0]

    def _key(self, jokers: list, levels, hand_size: int | None, probs: dict | None) -> tuple:
        levels = self.raw.get("hand_levels") if levels is None else levels
        hand_size = int(self.raw.get("hand_size", 8)) if hand_size is None else hand_size
        probs = dict(self.raw.get("probabilities") or {"normal": 1}) if probs is None else probs
        lv = tuple(levels.get(ht) for ht in HAND_TYPES)
        if self._key_with_played:                      # control (O7): the played counts in the key
            lv += tuple(levels.get_state(ht).played for ht in HAND_TYPES)
        key = (tuple(_sid(j) for j in jokers), lv, hand_size, tuple(sorted(probs.items())))
        return key, levels, hand_size, probs

    def combos(self, k: int, size: int) -> list:
        key = (k, size)
        if key not in self._combos:
            draw = self.draws[k] if self.stage == 1 else None
            self._combos[key] = structural_combos([self.cards[i] for i in draw[:size]])
        return self._combos[key]

    def _route_for(self, jokers: list[dict]) -> str | None:
        """The switched-off route for a board (gates only; `switched` names the classes, empty in play): dollar_buffer
        on boards holding Bull or Bootstraps, g21 on boards holding Seeing Double and Smeared Joker."""
        if not self.switched:
            return None
        cs = {j["center"] for j in jokers}
        if "dollar_buffer" in self.switched and cs & {"j_bull", "j_bootstraps"}:
            return "dollar_buffer"
        if "g21" in self.switched and {"j_seeing_double", "j_smeared"} <= cs:
            return "g21"
        return None

    def sample_best(self, jokers, levels, hand_size, probs, k: int, dollars_off: bool = False, route: str | None = None) -> int:
        """Sample k of a stage-1 board alone. The gates re-score one sample on a switched-off board: `dollars_off` (or
        route "dollar_buffer"), route "g21" (Seeing Double with 42404f6's suits); rust_score.ShopBoard."""
        spec = self.board_spec(jokers, levels, hand_size, probs)
        sb, idx, size = self.shop_board(), self.draws[k][:spec["size"]], spec["size"]
        args = (idx, self.combos(k, size), spec["jokers"], spec["hands"], size, spec["normal"], f"NOPEEK{self.seed_base + k}")
        route = "dollar_buffer" if dollars_off else route
        if route == "dollar_buffer":
            return sb.best_dollars_off(*args)
        if route == "g21":
            return sb.best_g21_off(*args)
        return sb.best(*args)

    def _eval(self, jokers: list, levels=None, hand_size: int | None = None, probs: dict | None = None) -> tuple[np.ndarray, np.ndarray]:
        """(scores, dollars) per sample for this board (cached); dollars are 0 in stage 1."""
        key, levels, hand_size, probs = self._key(jokers, levels, hand_size, probs)
        if key in self._boards:
            return self._boards[key]
        if self.pool is not None and self.stage == 1:
            self.prefetch([(jokers, levels, hand_size, probs)])
            return self._boards[key]
        t0 = time.perf_counter()
        size = max(1, min(hand_size, self.max_size))
        dollars = np.zeros(len(self.draws))
        if self.stage == 1:
            spec = self.board_spec(jokers, levels, hand_size, probs)
            sb = self.shop_board()
            best = np.empty(len(self.draws))
            seeds = []
            for k, draw in enumerate(self.draws):
                seed = f"NOPEEK{self.seed_base + k}"
                seeds.append(seed)
                args = (draw[:size], self.combos(k, size), spec["jokers"], spec["hands"], size, spec["normal"], seed)
                route = self._route_for(spec["jokers"])
                best[k] = (sb.best(*args, self._control) if route is None else
                           sb.best_dollars_off(*args) if route == "dollar_buffer" else sb.best_g21_off(*args))
            self.last_seeds = seeds
        else:
            best = self._sequences(jokers, levels, size, probs, dollars)
        self.last_size = size
        self._boards[key] = (best, dollars)
        self.n_boards += 1
        self.seconds += time.perf_counter() - t0
        return self._boards[key]

    def prefetch(self, specs: list[tuple]) -> None:
        """Pool only (stage 1): score every board in `specs` (jokers, levels, hand_size, probs) not yet cached as one
        batch over the helpers (scripted_shop.Valuation.prefetch)."""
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
        t0 = time.perf_counter()
        n = len(self.draws)
        if self._visit_blob is None:
            self._visit_blob = pickle.dumps((self.card_dicts, [d.tolist() for d in self.draws]), protocol=5)
        base_blob = pickle.dumps((self.snap.d, self.blind_chips), protocol=5)
        boards = [pickle.dumps(self.board_spec(*t), protocol=5) for t in todo]
        for key, vals in zip(keys, self.pool.eval_boards(self._token, self._visit_blob, base_blob, boards, n)):
            best = np.empty(n)
            best[:] = vals
            self._boards[key] = (best, np.zeros(n))
            self.n_boards += 1
        self.seconds += time.perf_counter() - t0

    def _sequences(self, jokers, levels, size, probs, dollars: np.ndarray) -> np.ndarray:
        """Stage 2: per sample, play SEQ_ROUNDS rounds of SEQ_HANDS hands on one kept board (rust_score.BoardSequence)
        with the engine's round end between rounds; mean score per hand (scripted_shop.Valuation._sequences).
        `record_seq` (tests): every play and round end of every sample is kept in `last_seqs`."""
        raw = self.raw
        hands_per_round = int(raw["round_resets"].get("hands", 4))
        discards = int(raw["round_resets"].get("discards", 3))
        joker_dicts = [_dict(j) for j in jokers]
        out = np.empty(len(self.draws))
        self.last_seqs = [] if self.record_seq else None
        for k, seq_draws in enumerate(self.draws):
            seq = rs.BoardSequence(self.snap.d, self.card_dicts, joker_dicts, levels.hands, size, probs.get("normal", 1),
                                   self.blind_chips, self.seed_base + k, hands_per_round=hands_per_round,
                                   discards=discards, seq_hands=SEQ_HANDS, control=self.seq_control,
                                   switched=self.switched)
            log = [] if self.record_seq else None
            total = 0.0
            for r in range(SEQ_ROUNDS):
                for h in range(SEQ_HANDS):
                    hsize = max(1, min(seq.hand_size, self.max_size))
                    idx = [int(i) for i in seq_draws[r * SEQ_HANDS + h][:hsize]]
                    hand = [rs3.card(seq.pool[i]) for i in idx]
                    res = seq.play(idx, structural_combos(hand))
                    total += float(res["total"])
                    if log is not None:
                        log.append(dict(res, op="play", hand=idx, **_seq_state(seq, idx)))
                paid = seq.end_round(hands_left=max(0, hands_per_round - SEQ_HANDS), discards_left=discards)
                if log is not None:
                    log.append(dict(seq.last_round, op="end_round", paid=paid, dollars=seq.dollars, **_seq_state(seq, [])))
            out[k] = total / (SEQ_ROUNDS * SEQ_HANDS)
            dollars[k] = seq.dollars
            if log is not None:
                self.last_seqs.append(log)
        return out

    def parts(self, with_: tuple, without: tuple) -> tuple[float, float]:
        """(score gain per hand / boss target, projected dollar gain over the sequence)."""
        return (float(np.mean(with_[0] - without[0])) / max(1.0, self.target), float(np.mean(with_[1] - without[1])))

    def _gain(self, with_: tuple, without: tuple) -> float:
        score, dollars = self.parts(with_, without)
        return score + self.exchange * dollars

    def add_parts(self, card, jokers: list | None = None) -> tuple[float, float]:
        jokers = list(self.raw.get("jokers") or []) if jokers is None else jokers
        size, probs = _passives(self.snap, card, add=True, hand_size=self._size_of(jokers))
        return self.parts(self._eval(jokers + [card], hand_size=size, probs=probs), self._eval(jokers, hand_size=self._size_of(jokers)))

    def add(self, card, jokers: list | None = None) -> float:
        score, dollars = self.add_parts(card, jokers)
        return score + self.exchange * dollars

    def _size_of(self, jokers: list) -> int:
        """Hand size of a sub-board of the held jokers: the live size minus removed jokers' passives."""
        return rs3.size_of(self.snap, [_sid(j) for j in jokers])

    def without(self, i: int) -> list:
        held = list(self.raw.get("jokers") or [])
        return held[:i] + held[i + 1:]

    def remove(self, i: int) -> float:
        held = list(self.raw.get("jokers") or [])
        rest = self.without(i)
        return self._gain(self._eval(held), self._eval(rest, hand_size=self._size_of(rest)))

    def swap(self, i: int, card) -> float:
        return self.add(card, self.without(i))

    def crosses(self, card, jokers: list | None = None) -> bool:
        held = list(self.raw.get("jokers") or [])
        jokers = held if jokers is None else jokers
        hands = int(self.raw["round_resets"].get("hands", 4))
        size, probs = _passives(self.snap, card, add=True, hand_size=self._size_of(jokers))
        before = float(np.mean(self.board(held))) * hands
        after = float(np.mean(self.board(jokers + [card], hand_size=size, probs=probs))) * hands
        return before < self.target <= after

    def planet(self, hand_type: str) -> float:
        held = list(self.raw.get("jokers") or [])
        levels = copy.deepcopy(self.raw.get("hand_levels"))
        levels.level_up(hand_type)
        return self._gain(self._eval(held, levels=levels), self._eval(held))


def _seq_state(seq, idx) -> dict[str, Any]:
    """The carried state after a play or round end (references: BoardSequence replaces, never writes, these objects
    after a checkpoint; the round end's stream restore writes the round end's own new dict)."""
    return {"rng_after": seq.rng["streams"], "jokers_after": seq.jokers, "levels_after": seq.levels,
            "cards": {i: seq.pool[i] for i in idx}, "consumables_after": [c["sort_id"] for c in seq.consumables],
            "pool_flags": seq.pool_flags, "normal": seq.normal}


def pack_estimate(val: Valuation, key: str, seen: list, free: int, seed: int) -> float | None:
    """ShopController._pack_estimate's body (scripted_shop.py:632-645) after its `seen` filter (the jokers offered this
    run, held ones excluded, the last SEEN_CAP): expected value of a Buffoon pack's pick(s); None with too few seen.
    `seed` = episode_seed x 100 + visit."""
    if len(seen) < MIN_SEEN:
        return None
    cfg = rs3.booster_config(key)
    extra, choose = int(cfg.get("extra", 2)), min(int(cfg.get("choose", 1)), free)
    values = np.maximum([val.add(c) for c in seen], 0.0)
    rng = np.random.default_rng(seed)
    draws = np.sort(rng.choice(values, size=(PACK_DRAWS, extra)), axis=1)[:, ::-1]
    return float(draws[:, :choose].sum(axis=1).mean())


# --------------------------------------------------------------------------- the controller (step 6)

def _set(card) -> str:
    return str((getattr(card, "ability", None) or {}).get("set", ""))


def _is_negative(card) -> bool:
    return bool(isinstance(getattr(card, "edition", None), dict) and card.edition.get("negative"))


def _find(cards, sid: int) -> int | None:
    return next((k for k, c in enumerate(cards) if c.sort_id == sid), None)


TARGET_LIST = {"BuyCard": "shop_cards", "RedeemVoucher": "shop_vouchers", "OpenBooster": "shop_boosters",
               "SellJoker": "jokers", "SellConsumable": "consumables", "UseConsumable": "consumables",
               "PickPackCard": "pack_cards"}                         # shop_log.TARGET_LIST


def item(card) -> tuple[str, str]:
    """shop_log.item: (key, set) of a shop / joker / consumable / pack card."""
    ability = getattr(card, "ability", None) or {}
    key = getattr(card, "center_key", None) or ability.get("name") or type(card).__name__
    kind = ability.get("set") or ("Booster" if str(key).startswith("p_") else "Voucher" if str(key).startswith("v_") else "?")
    return str(key), str(kind)


def _reroll_cost(raw: dict[str, Any]) -> int:
    cr = raw.get("current_round", {}) or {}
    return 0 if cr.get("free_rerolls", 0) > 0 else int(cr.get("reroll_cost", 5))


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
    pack_estimates: int = 0
    packs_declined: int = 0
    rerolls: int = 0
    reroll_spend: int = 0
    valuations: int = 0
    valuation_seconds: float = 0.0
    decision_seconds: float = 0.0
    decisions: int = 0
    best_vpd: float = float("nan")
    best_swap_delta: float = float("nan")
    best_value: float = float("nan")
    econ_buys: int = 0
    rule_actions: int = 0                         # shop05: actions taken while AM bound (AM) or AR swaps (AR)


CONTROLS = ("pending_by_index", "no_leave_rule", "reserve_flat", "vpd_per_visit")   # tests' negative controls


class ShopController:
    """scripted_shop.ShopController on 0.2.3: tracks shop visits for every arm; masks (B) or decides (C, D, C2...).

    Every method takes the decision's `rust_shop_state.ShopSnapshot` where 42404f6's took `raw`. Identity by sort_id:
    `_pending` = (kind, sort_id, rule, set), `_seen` = `SeenJokers`, `_offer_vpd` keyed by sort_id. `native`: the
    states are the engine's own (rentals already charged at the round end, `round_interest(rental_paid=True)`); False
    for transferred 42404f6 states (the step 2.1 replay). `switched` (gates) is passed to every Valuation."""

    def __init__(self, arm: str, thresholds: Thresholds | None = None, *, native: bool = True, control: str = "",
                 switched=(), agent: str = "") -> None:
        if control and control not in CONTROLS:
            raise ValueError(control)
        self.arm, self.th = arm, ARM_THRESHOLDS.get(arm, THRESHOLDS) if thresholds is None else thresholds
        self.scripted, self.money = ARMS[arm]["scripted"], ARMS[arm]["money"]
        self.stage, self.schedule = ARMS[arm].get("stage", 1), ARMS[arm].get("schedule", "rising")
        self.deck = ARMS[arm].get("deck", False)
        self.pack_rules = ARMS[arm].get("pack_rules", False)
        self.search = ARMS[arm].get("search", "")
        self.af = ARMS[arm].get("af", False)
        self.af_tracker = fbr.Tracker()                # shop06: AF counters per game (reset by start)
        self.ao = ARMS[arm].get("ao", False)
        self.ao_antes = tuple(ARMS[arm].get("ao_antes", jor.ANTES))   # shop26 Stage C: AO1's scope (absent: 3-8)
        self.ao_tracker = jor.Tracker()                # shop07: AO counters and firings per game (reset by start)
        self.aov = ARMS[arm].get("aov", False)          # shop19 AOV (absent: the old path)
        self.aov_tracker = vr.Tracker()                # shop19: AOV redemptions and voucher offers per game
        self.oh =ARMS[arm].get("oh", False)
        self.oh_tracker = ohr.Tracker(self.oh or True)   # shop14: OH counters and step log per game (reset by start);
                                                         # shop15: the arm's variant (True = OH)
        self.lh = ARMS[arm].get("lh", False)
        self.lh_player = ((lhr.LookaheadHandV2() if self.lh == 2 else lhr.LookaheadHand()) if self.lh   # shop07 LH; shop09 LH2
                          else None)
        if ARMS[arm].get("lh_var") is not None:          # shop20 facts variants (absent: the old path)
            self.lh_player = lhr.LookaheadHandV2Var(*ARMS[arm]["lh_var"])
        self.lhf = lhf_arm(arm)                         # Round 29 LHF (absent: the old path)
        if self.lhf:
            import lhf_rule
            self.lh_player = lhf_rule.LHFHand(*ARMS[arm]["lh_var"])
        self.ld = ld_arm(arm)                           # Round 31 LD (absent: the old path)
        if self.ld:
            import ld_rule
            assert self.lhf, "LD rides on LHF"
            self.lh_player = ld_rule.LDHand(*ARMS[arm]["lh_var"], mode=ARMS[arm]["ld"])
        self.lh_kind = ARMS[arm].get("lh_kind", False)   # shop18 LHK (absent: the old path)
        self.lh_shadow = ARMS[arm].get("lh_shadow", False)   # shop18 AOS (absent: the old path)
        self.lhk_counts = {k: 0 for k in LHK_COUNTERS}
        self.lhs_counts = {k: 0 for k in LHS_COUNTERS}
        self.rao = ARMS[arm].get("rao", False)          # shop21 R (absent: the old path)
        self.rao_tracker = rao.Tracker()               # shop21: R counters, firing log and retention per game
        self.rb = ARMS[arm].get("rb", False)            # shop22 RB (absent: the old path)
        self.rb_tracker = rao.RBTracker()              # shop22: RB counters, firing log and retention per game
        self.rr = rr_arm(arm)                           # shop25 RR, Round 27 RR78 (absent: the old path)
        self.rr_antes = rr_antes(arm)                   # Round 27: RR's scope, 4-6 or (rr78) 4-8
        self.rr_tracker = rao.RRTracker()              # shop25: RR counters, firing log and retention per game
        self.b1 = b1_arm(arm)                           # Round 28 B1 (absent: the old path)
        self.b1_tracker = rao.B1Tracker()              # Round 28: B1 counters, log and retention per game
        self.agent = agent                              # Round 28: the copy, for the admission check at start
        self.dc = dc_arm(arm)                           # Round 30 DC (absent: the old path)
        self.dc_tracker = None
        if self.dc:
            import dc_rule
            assert not (ARMS[arm].get("af") or ARMS[arm].get("lh_kind") or ARMS[arm].get("aov") or self.s26_flag(arm)), \
                "DC: an arm with another network call or redeeming rule needs its own review"
            self.dc_tracker = dc_rule.Tracker()
        self.r30 = self.dc or round30_admission() is not None   # Round 30 routes: visit-entry log and dc block (both arms)
        self.r30_entries: list[dict] = []
        self.s26 = ARMS[arm].get("s26", False)          # shop26 Stage B (absent: the old path)
        self.ao2 = ARMS[arm].get("ao2", False)
        self.k, self.kfam = ARMS[arm].get("k", ""), ARMS[arm].get("kfam", "")
        self.g26 = s26.Game26(arm=arm)                 # shop26: recorder rows, AO2 log, snapshots, labels per game
        self.k_tracker = kr.Tracker(self.k, self.kfam)  # shop26: K's once-per-game state and the Kk mask
        self.s26c = ARMS[arm].get("s26c", "")           # shop26 Stage C: "rec" (AO1C) or "scan" (AO1SC)
        self.c26, self.k_ao1 = None, {}                 # Stage C: the Blueprint recorder; the scan's K-in-AO1 log
        if self.s26c:                                    # (shop26_stage_c imported for Stage C arms only)
            import shop26_stage_c as sc
            self.c26 = sc.GameC() if self.s26c == "rec" else None
            self.k_ao1 = {k: "" for k in sc.K_AO1_FIELDS}
        self.r33sh = ARMS[arm].get("r33sh", False)       # Round 33 Step 1: R's shadow (round33_shadow imported for it only)
        self.r33 = None
        if self.r33sh:
            import round33_shadow
            self.r33 = round33_shadow.Game()
        self.rule_visits = sr.VisitCounter()           # shop05: k (AM) or r (AR) per shop visit
        self.last_bound = False
        self.rule_counts: dict[str, int] = {}
        self.native, self.control, self.switched = native, control, tuple(switched)
        self._offer_vpd: dict[int, float] = {}
        self.episode_seed = 0
        self.visits: list[VisitStats] = []
        self.interest: list[int] = []
        self._last_phase = None
        self._step: tuple[int, int] | None = None   # (action type, cards) of the step taken since the last observe
        self._val: Valuation | None = None
        self._val_key = None
        self._pending: tuple | None = None
        self.seen = rs3.SeenJokers(leave_rule=control != "no_leave_rule")
        self._deck_key = None
        self._deck_val = None
        self._boards_total = 0
        self.deck_log: list | None = None
        self.deck_control = ""                     # tests: a rust_deck_value control on every DeckValuation

    @staticmethod
    def s26_flag(arm: str) -> bool:
        return bool(ARMS[arm].get("s26"))

    def admit(self, seed: int) -> None:
        """Every reserved-block refusal for this (arm, copy, deal): before the engine resets the deal (`_play_seed`)
        and again at `start` (Round 30 review r1 finding 8)."""
        admit_deal(seed, self.arm, self.agent or None)

    def start(self, seed: int) -> None:
        self.__init__(self.arm, self.th, native=self.native, control=self.control, switched=self.switched,
                      agent=self.agent)
        self.admit(seed)
        if self.dc_tracker is not None:               # Round 30 DC: the per-game tracker
            self.dc_tracker.start(seed)
        self.episode_seed = seed
        if self.lh_player is not None:
            self.lh_player.start(seed)

    # ---- test readouts
    def n_boards(self) -> int:
        """Boards valued so far (every Valuation of the run, cache misses)."""
        return self._boards_total + (self._val.n_boards if self._val is not None else 0)

    def pending_record(self):
        p = self._pending
        return None if p is None else [p[0], p[1], p[2]]

    def seen_ids(self) -> list[int]:
        return list(self.seen._order)

    def row_fields(self) -> dict[str, Any]:
        from dataclasses import asdict
        return {"shop_visits": len(self.visits), "dollars_at_shops": " ".join(str(v.dollars_in) for v in self.visits),
                "interest": " ".join(map(str, self.interest)), "visits": [asdict(v) for v in self.visits]}

    # ---- bookkeeping, every arm
    def observe(self, snap: rs3.ShopSnapshot | None, phase: str, game=None) -> None:
        """Every step. `snap` the decision's snapshot (None: a step whose state the caller did not read); `game` (native
        play) refreshes the held seen jokers from the jokers view on every step (open point 4)."""
        step, self._step = self._step, None
        if snap is not None:
            self.seen.refresh(snap, step)
        elif game is not None and self.seen.holds_seen:
            import json
            self.seen.refresh_held(json.loads(game._g.view("jokers")), step, game)
        self.rule_visits.observe(phase)
        self.last_bound = False
        if phase == "shop" and self._last_phase not in SHOP_PHASES:
            raw = snap.raw
            ante = int(raw["round_resets"]["ante"])
            res = reserve(ante, len(self.visits), "late" if self.control == "reserve_flat" else self.schedule)
            self.visits.append(VisitStats(ante=ante, dollars_in=int(raw.get("dollars", 0)),
                                          reserve=res if self.money else 0))
            self._drop_val()
            self._pending = None
        if phase == "pack_opening" and self._last_phase not in SHOP_PHASES:
            self._pending = None
            self._drop_val()
        self._last_phase = phase

    def note_step(self, fa, game=None) -> None:
        """Native play, before each `env.step`: the step's action type and the cards it sends through the joker
        discard handler, which the next `observe` hands to `SeenJokers` (a seen joker the step changes and destroys
        keeps 42404f6's value; `_removal_value`): a Discard's cards; a PlayHand's cards The Hook discards
        (`SeenJokers.hook_discards` on `game`, the live game before the step); 0 otherwise."""
        if fa is None:
            self._step = None
            return
        t = int(fa.action_type)
        if t == rs3.SeenJokers.DISCARD:
            n = len(fa.card_target or ())
        elif t == rs3.SeenJokers.PLAY and game is not None and self.seen.holds_seen:
            n = self.seen.hook_discards(game, fa)
        else:
            n = 0
        self._step = (t, n)

    def _drop_val(self) -> None:
        if self._val is not None:
            self._boards_total += self._val.n_boards
        self._val = None

    def record_action(self, snap: rs3.ShopSnapshot, phase: str, fa, rule: str = "") -> None:
        raw = snap.raw
        t = int(fa.action_type)
        if t == 4:                                       # CashOut: this round's interest
            self.interest.append(rs3.round_interest(raw, rental_paid=self.native))
        if phase not in SHOP_PHASES or not self.visits:
            return
        v = self.visits[-1]
        if t == REROLL:
            v.rerolls += 1
            v.reroll_spend += _reroll_cost(raw)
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
            self._drop_val()
            self._deck_key = None
        if rule == "exception":
            v.exceptions += 1
        if rule == "swap_sell":
            v.swaps += 1
        if rule in ("AM", "AR"):
            v.rule_actions += 1
            self.rule_visits.took(t)

    def reserve_now(self) -> int:
        return self.visits[-1].reserve if (self.money and self.visits) else 0

    def rerolled(self) -> bool:
        return bool(self.visits) and self.visits[-1].rerolls >= 1

    # ---- arm B: run07's shop under the money rules
    def restrict(self, snap: rs3.ShopSnapshot, phase: str, mask: np.ndarray, table: list) -> np.ndarray:
        if self.search == "AM":                          # shop05: NextRound masked while the rule binds
            types = [int(fa.action_type) for fa in table]
            self.last_bound = sr.am_binds(phase, snap.d, self.rule_visits.k, types, mask)
            return sr.am_mask(mask, types, True) if self.last_bound else mask
        if self.scripted or not self.money or phase != "shop":
            return mask
        raw = snap.raw
        spend, res = rs3.spendable_dollars(raw), self.reserve_now()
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
                cost = _reroll_cost(raw)
                if self.rerolled() or (cost > 0 and spend - cost < res):
                    out[i] = False
        return out

    # ---- arms C, D: the scripted shop
    def _valuation(self, snap: rs3.ShopSnapshot) -> Valuation:
        raw = snap.raw
        key = (len(self.visits), len(raw.get("deck", [])) + len(raw.get("hand", [])) + len(raw.get("discard_pile", [])))
        if self._val is None or self._val_key != key:
            self._drop_val()
            self._val = Valuation(snap, seed=self.episode_seed * 100 + len(self.visits), stage=self.stage)
            self._val.switched = self.switched
            self._val_key = key
        self._val.snap = snap
        if self.stage == 2:
            rates = list(self._offer_vpd.values())
            if self.control == "vpd_per_visit":
                rates = rates[-3:]
            self._val.exchange = (float(np.mean(rates)) if rates else 0.0) * self.th.econ_discount
        return self._val

    def act(self, snap: rs3.ShopSnapshot, phase: str, mask: np.ndarray, table: list) -> tuple[int, str] | None:
        """(action index, rule) for the shop phases, or None to let the model act."""
        if not self.scripted or phase not in SHOP_PHASES:
            return None
        t0 = time.perf_counter()
        before = self._val, (self._val.n_boards, self._val.seconds) if self._val else (0, 0.0)
        out = self._decide(snap, phase, mask, table)
        if self.visits:
            v = self.visits[-1]
            if self._val is not None:
                n0, s0 = before[1] if self._val is before[0] else (0, 0.0)
                v.valuations += self._val.n_boards - n0
                v.valuation_seconds += self._val.seconds - s0
            v.decisions += 1
            v.decision_seconds += time.perf_counter() - t0
        return out

    def _decide(self, snap: rs3.ShopSnapshot, phase: str, mask: np.ndarray, table: list) -> tuple[int, str]:
        raw = snap.raw
        legal: dict[tuple[int, int | None], int] = {}
        for i, fa in enumerate(table):
            if mask[i]:
                legal.setdefault((int(fa.action_type), fa.entity_target), i)
        if self.deck:
            self._pick_index = {(fa.entity_target, tuple(sorted(fa.card_target))): i for i, fa in enumerate(table)
                                if mask[i] and int(fa.action_type) == PICK and getattr(fa, "card_target", None)}

        def first(t: int) -> int | None:
            return next((i for (tt, _), i in legal.items() if tt == t), None)

        # 1. pending step
        if self._pending is not None:
            kind, sid, rule, kset, idx0 = self._pending
            self._pending = None
            pool = raw.get("pack_cards" if kind == "pick" else "consumables" if kind == "use" else "shop_cards") or []
            idx = idx0 if self.control == "pending_by_index" else _find(pool, sid)
            t = {"buy": BUY, "pick": PICK, "use": USE}[kind]
            if idx is not None and (t, idx) in legal:
                if kind == "buy" and kset == "Planet":
                    self._plan("use", pool[idx], "planet_use", raw)
                return legal[(t, idx)], rule
        spend, res = rs3.spendable_dollars(raw), self.reserve_now()
        jokers = list(raw.get("jokers") or [])
        visit = self.visits[-1] if self.visits else None
        if phase == "pack_opening":
            return self._decide_pack(snap, legal, first, jokers)

        val = self._valuation(snap)
        if val.pool is not None and val.stage == 1:
            specs = []
            for k, c in enumerate(raw.get("shop_cards") or []):
                if _set(c) == "Joker" and (BUY, k) in legal:
                    size, probs = _passives(snap, c, add=True, hand_size=val._size_of(jokers))
                    specs += [(jokers + [c], None, size, probs), (jokers, None, val._size_of(jokers), None)]
            val.prefetch(specs)
        options = []
        held_ht = raw["hand_levels"].most_played()
        swap_offers = []
        for k, c in enumerate(raw.get("shop_cards") or []):
            cost = int(c.cost)
            if _set(c) == "Joker":
                self.seen.offer(c)
                if (BUY, k) in legal:
                    score_part, dollar_part = val.add_parts(c)
                    v = score_part + val.exchange * dollar_part
                    vpd = v / max(cost, 1)
                    if self.stage == 2 and c.sort_id not in self._offer_vpd:
                        self._offer_vpd[c.sort_id] = max(0.0, score_part) / max(cost, 1)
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
                self._plan("use", card, "planet_use", raw)
            return idx, rule
        # 3. swap: slots full, sell the weakest for a clearly better offer
        if swap_offers:
            sellable = [i for i in range(len(jokers)) if (SELL_JOKER, i) in legal]
            if sellable:
                if val.pool is not None and val.stage == 1:
                    val.prefetch([(jokers, None, None, None)] + [(val.without(i), None, val._size_of(val.without(i)), None) for i in sellable])
                    rest = val.without(min(sellable, key=lambda i: val.remove(i)))
                    val.prefetch([(rest + [c], None, *_passives(snap, c, add=True, hand_size=val._size_of(rest))) for c in swap_offers])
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
                    self._plan("buy", best[1], best[2], raw)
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
        # 4b. C3: an Arcana pack if its expected pick is worth the price
        if self.deck:
            for k, b in enumerate(raw.get("shop_boosters") or []):
                key = str(getattr(b, "center_key", ""))
                if key.startswith("p_arcana") and (OPEN, k) in legal and spend - int(b.cost) >= res:
                    if self._deck_valuation(snap, val).arcana_estimate(key) / max(int(b.cost), 1) >= self.th.buy_bar:
                        return legal[(OPEN, k)], "arcana"
        # 5. one reroll above the reserve
        r = first(REROLL)
        if r is not None and not self.rerolled():
            if spend - _reroll_cost(raw) >= res:
                return r, "reroll"
        return first(NEXT_ROUND), "leave"

    def _plan(self, kind: str, card, rule: str, raw: dict[str, Any]) -> None:
        """`_pending` = (kind, sort_id, rule, set, the card's index now: the `pending_by_index` control's key)."""
        pool = raw.get("shop_cards" if kind == "buy" else "consumables" if kind == "use" else "pack_cards") or []
        self._pending = (kind, card.sort_id, rule, _set(card), _find(pool, card.sort_id))

    def _pack_estimate(self, val: Valuation, key: str, jokers: list, free: int) -> float | None:
        held = {j.sort_id for j in jokers}
        seen = self.seen.cards(exclude=held)[-SEEN_CAP:]
        return pack_estimate(val, key, seen, free, self.episode_seed * 100 + len(self.visits))

    def _deck_valuation(self, snap: rs3.ShopSnapshot, val: Valuation):
        """C3: deck-change values on this visit's board (step 7, rust_deck_value)."""
        import rust_deck_value as dv
        raw = snap.raw
        key = (id(val), len(raw.get("deck", [])), len(raw.get("hand", [])), tuple(j.sort_id for j in raw.get("jokers") or []))
        if self._deck_key != key:
            self._deck_val = dv.DeckValuation(val, snap, seed=self.episode_seed * 100 + len(self.visits),
                                              control=self.deck_control, switched=self.switched)
            self._deck_key = key
        self._deck_val.log = self.deck_log         # tests: the decision's deck operations (None in play)
        return self._deck_val

    def _decide_tarot(self, snap, legal, first) -> tuple[int, str]:
        """C3 inside an Arcana pack (step 7, rust_deck_value)."""
        import rust_deck_value as dv
        return dv.decide_tarot(self, snap, legal, first)

    def _decide_pack(self, snap, legal, first, jokers) -> tuple[int, str]:
        raw = snap.raw
        pack = raw.get("pack_cards") or []
        if self.deck and any(_set(c) == "Tarot" for c in pack):
            return self._decide_tarot(snap, legal, first)
        if not any(_set(c) == "Joker" for c in pack):
            return first(SKIP_PACK), "skip_pack"
        val = self._valuation(snap)
        best = None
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
                self._plan("pick", c, "swap_pick", raw)
                return legal[(SELL_JOKER, weak)], "swap_sell"
        return first(SKIP_PACK), "skip_pack"


OFFER_AREAS = ("shop_cards", "shop_boosters", "shop_vouchers")
OFFER_COLUMNS = ("seed", "step", "visit", "area", "slot", "key", "set", "cost", "sort_id", "edition", "after")


def shop_offers(snap: rs3.ShopSnapshot, seed: int, step: int, visit: int, after: str) -> list[dict]:
    """shop05 light offer log (plan section 2, Sol r1.6): every card, pack and voucher a shop decision shows, as key,
    set, cost and sort_id (offer identity: a re-offered key gets a new sort_id), with the decision's step, the visit
    number and the action that led here (`after`, "<type>:<rule>", e.g. "5:AM" after a rule-bound reroll). Reads the
    decision's snapshot only; no valuation, no game call (the shadow C valuation of `offers=` is not run)."""
    raw = snap.raw
    return [shop_offer_row(c, seed, step, visit, area, j, after) for area in OFFER_AREAS for j, c in enumerate(raw.get(area) or [])]


def shop_offer_row(c, seed: int, step: int, visit: int, area: str, slot: int, after: str) -> dict:
    """One offer-log row (OFFER_COLUMNS). A "bought" row (area "bought") is the shop card the step buys, its `after`
    the "<type>:<rule>" of the buy itself."""
    ed = getattr(c, "edition", None)
    return {"seed": seed, "step": step, "visit": visit, "area": area, "slot": slot, "key": item(c)[0], "set": _set(c),
            "cost": int(c.cost or 0), "sort_id": int(c.sort_id),
            "edition": "" if not ed else str(ed.get("type", ed) if isinstance(ed, dict) else ed), "after": after}


def event(snap: rs3.ShopSnapshot, phase: str, fa, seed: int, rule: str, step: int | None = None) -> dict:
    """scripted_shop._event: one shop-log row; on a Round 31 route (`step` given) it carries the live pre-action step."""
    from jackdaw.env import ActionType
    raw = snap.raw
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
            "key": key, "set": kind, "cost": cost, "dollars": int(raw.get("dollars", 0)), "rule": rule,
            **({"step": int(step)} if step is not None else {})}


# --------------------------------------------------------------------------- shop-offers check (shop04 plan step 2, R3)

OFFERS_VERSION = 1


def shadow_offers(shadow: "ShopController", snap: rs3.ShopSnapshot, mask: np.ndarray, table: list, seed: int,
                  step: int) -> list[dict]:
    """Every offer of one shop decision, with shop C's own judgement of each joker offer from a SHADOW controller that
    never acts (shop04 plan R3, "missed opportunities according to shop C"). `shadow` is a `ShopController("C")` fed the
    same observe / record_action / note_step calls as the playing controller, so its visit count, valuation seed
    (episode seed x 100 + visits) and stage are those of shop C's panel rows; its reserve is shop C's (0: arm C has
    money=False). The judgement is `_decide`'s joker rules, line for line, without acting:
    - direct buy (BuyCard legal): value v = score part (stage 1: no economy term), vpd = v / max(cost, 1); C would buy
      when vpd >= buy_bar and (spend - cost >= reserve, or cost <= spend and the buy crosses the boss target);
    - replacement (slots full, not Negative, a sellable joker): C sells its weakest sellable joker `weak`
      (min val.remove); delta = val.swap(weak, c) - val.remove(weak); C would swap when delta >= swap_margin and the
      money works with the sale (spend + sale - cost >= reserve, or affordable and crossing).
    Only the Valuation cache changes; the caller asserts the live game and every RNG unchanged around this call."""
    raw = snap.raw
    legal: dict[tuple[int, int | None], int] = {}
    for i, fa in enumerate(table):
        if mask[i]:
            legal.setdefault((int(fa.action_type), fa.entity_target), i)
    spend, res = rs3.spendable_dollars(raw), shadow.reserve_now()
    jokers = list(raw.get("jokers") or [])
    slots = int(raw.get("joker_slots", 5))
    visit = len(shadow.visits)
    ante = int((raw.get("round_resets") or {}).get("ante", 0) or 0)
    sellable = [i for i in range(len(jokers)) if (SELL_JOKER, i) in legal]
    base = {"seed": seed, "step": step, "visit": visit, "ante": ante, "dollars": int(raw.get("dollars", 0)),
            "spend": spend, "jokers_held": len(jokers), "joker_slots": slots, "free_slots": max(slots - len(jokers), 0),
            "sale_candidates": [item(jokers[i])[0] for i in sellable]}
    out = []
    val = None
    weak = w = None
    for k, c in enumerate(raw.get("shop_cards") or []):
        key, kind = item(c)
        cost = int(c.cost)
        rec = {**base, "area": "shop_cards", "slot": k, "key": key, "set": kind, "cost": cost, "sort_id": int(c.sort_id),
               "affordable": bool(rs3.can_afford(raw, cost)), "buy_legal": (BUY, k) in legal, "route": "",
               "value": None, "vpd": None, "delta": None, "weak_key": "", "sale": None, "c_upgrade": False}
        if kind == "Joker":
            if val is None:
                val = shadow._valuation(snap)                       # noqa: SLF001
            if (BUY, k) in legal:
                score_part, dollar_part = val.add_parts(c)
                v = score_part + val.exchange * dollar_part
                vpd = v / max(cost, 1)
                ok = spend - cost >= res or (cost <= spend and val.crosses(c))
                rec.update(route="direct", value=v, vpd=vpd, c_upgrade=bool(vpd >= shadow.th.buy_bar and ok))
            elif len(jokers) >= slots and not _is_negative(c) and sellable:
                if weak is None:
                    weak = min(sellable, key=lambda i: val.remove(i))
                    w = val.remove(weak)
                delta = val.swap(weak, c) - w
                sale = int(getattr(jokers[weak], "sell_cost", 0) or 0)
                ok = spend + sale - cost >= res or (cost <= spend + sale and val.crosses(c, val.without(weak)))
                rec.update(route="swap", delta=delta, sale=sale, weak_key=item(jokers[weak])[0],
                           c_upgrade=bool(delta >= shadow.th.swap_margin and ok))
            else:
                rec["route"] = "none"
        out.append(rec)
    for area, t in (("shop_boosters", OPEN), ("shop_vouchers", REDEEM)):
        for k, b in enumerate(raw.get(area) or []):
            key, kind = item(b)
            out.append({**base, "area": area, "slot": k, "key": key, "set": kind, "cost": int(b.cost),
                        "sort_id": int(b.sort_id), "affordable": bool(rs3.can_afford(raw, int(b.cost))),
                        "buy_legal": (t, k) in legal})
    return out


def isolation_state(rw) -> tuple:
    """What a shadow valuation must leave unchanged: the live game's state hash, the env's table/menu generator, the
    global numpy, Python and torch generators, and the RunWrapper's counters (shop04 plan R3)."""
    import hashlib
    import random

    import torch
    inner = rw.env
    g = np.random.get_state()
    return (rw.cache.game.state_hash(), repr(inner._np_rng.bit_generator.state),                  # noqa: SLF001
            hashlib.sha256(g[1].tobytes()).hexdigest() + str(g[2:]), hash(random.getstate()),
            hashlib.sha256(torch.random.get_rng_state().numpy().tobytes()).hexdigest(),
            rw._agent_steps, rw._blinds, rw._max_ante, rw._prev_phase)                           # noqa: SLF001


# --------------------------------------------------------------------------- driver (scripted_shop.play_seed)

SCORE_CHECK = ("checks", "matches", "mismatch_random", "mismatch_view", "mismatch_unexplained")


class HandModel:
    """lookahead_shop_panel.ScriptedHandModel on 0.2.3: a scripted hand player (rust_baselines.ScriptedPlayer, builder
    B's step 8 port) behind the `predict` interface play_seed expects of a network."""

    def __init__(self, kind: str, draws: int = 8, depth: int = 2) -> None:
        from rust_baselines import ScriptedPlayer
        self.kind = kind
        self.player = ScriptedPlayer(kind, draws, depth, seed=0)
        self.decisions, self.seconds = 0, 0.0

    def bind(self, env) -> None:
        from balatro_wrappers import run_wrapper_of
        self.player.env = run_wrapper_of(env)

    def start(self, seed: int) -> None:
        if self.player.look is not None:
            self.player.look.rng = np.random.default_rng(seed)
        self.decisions, self.seconds = 0, 0.0

    def predict(self, obs, action_masks=None, deterministic: bool = True):
        t0 = time.perf_counter()
        a = self.player.act()
        self.seconds += time.perf_counter() - t0
        self.decisions += 1
        return a, None


def _lhs_count(ctrl: "ShopController", table: list, a_net: int, a_lh, mask) -> None:
    """shop18 AOS: count one routed decision LH labelled (or stepped aside at); nothing acts."""
    c = ctrl.lhs_counts
    if a_lh is None:
        c["aside"] += 1
        return
    assert mask[a_lh], "AOS: LH's label is outside the agent's mask"
    c["labels"] += 1
    c["disagree"] += int(a_lh != a_net)
    c["kind_flips"] += int(int(table[a_lh].action_type) != int(table[a_net].action_type))


def _lhk_choose(ctrl: "ShopController", rw, model, obs, mask, table: list, a_net: int, a_lh: int, seed: int,
                steps: int) -> int:
    """shop18 LHK at a routed decision where LH chose `a_lh` (`lhk_route`); the policy pass runs inside an isolation
    assert. Returns the action taken; counts the case."""
    c = ctrl.lhk_counts
    filt = []

    def net_discard() -> int:
        iso = isolation_state(rw)
        j, shrank = network_discard(model, obs, mask, table, rw.forced_card_index(), a_net)
        assert isolation_state(rw) == iso, f"LHK's policy pass changed the game or a generator (seed {seed}, step {steps})"
        filt.append(shrank)
        return j

    types = [int(fa.action_type) for fa in table]
    a, case = lhk_route(types, a_net, a_lh, net_discard)
    assert mask[a] and types[a] == types[a_lh], f"LHK chose {a} outside the mask or of another kind (seed {seed}, step {steps})"
    c["decisions"] += 1
    c[case] += 1
    c["disc_replaced"] += int(case != "play" and a != a_lh)
    c["changed"] += int(a != a_net)
    c["forced_filtered"] += int(any(filt))
    return a


def _lhf_live_check(ctrl: "ShopController", rw, d: dict, seed: int, steps: int) -> None:
    """Round 29 (plan 3.7): the F row's face-down count against the pre-action hand and its M count against M's ids
    still in the live discard pile (none when the blind is disabled); a disagreement stops the game before it is
    written as complete."""
    row, tr = ctrl.lh_player.log[-1], ctrl.lh_player.tracker
    down = sum(c.get("facing") == "back" for c in d["areas"]["hand"])
    live = {int(c.sort_id) for c in rw.cache.game.discard_pile}
    m = 0 if (d.get("blind") or {}).get("disabled") else len(set(tr.m) & live)
    if row.get("lhf") != 1 or int(row["n_face_down"]) != down or int(row["m_size"]) != m:
        raise AssertionError(f"LHF live check (seed {seed}, step {steps}): row n_face_down {row.get('n_face_down')} "
                             f"m_size {row.get('m_size')}, live {down} and {m}")
    ctrl.lh_player.lhf_counts["live_checks"] += 1


def admit_deal(seed: int, arm: str, agent: str | None = None) -> None:
    """Every reserved-block refusal of one (arm, copy, deal), as ShopController.start applies them: `check_deal`, and
    shop19's for an AOV arm (Round 30 review r1 finding 8: run_job calls it for every deal before any cached row)."""
    check_deal(seed, arm, agent)                     # shop20-27 reserved blocks; Round 28 admission (every arm)
    if ARMS[arm].get("aov"):                         # shop19: reserved blocks only with the production flag
        vr.check_deal(seed)


def exec_label(env, label: str) -> None:
    """Round 30 (plan 3.6, logging only): the rule label the next executed-action row carries (RR's steps). No-op off
    the Round 30 routes (no `exec_log`)."""
    if getattr(env, "exec_log", None) is not None:
        env.exec_label = label


def exec_relabel(env, n: int, label: str) -> None:
    """Round 30 (plan 3.6, logging only): the last `n` executed-action rows, scripted steps a rule helper stepped (AO's
    swaps, RR's steps), carry that rule's label. No-op off the Round 30 routes (no `exec_log`)."""
    log = getattr(env, "exec_log", None)
    if log is not None and n > 0:
        for r in log[-n:]:
            if r["scripted"] and not r["rule"]:
                r["rule"] = label


def _sids(snap) -> list[int] | None:
    """shop08: the board's joker sort_ids from a decision snapshot (None when the step read none)."""
    return None if snap is None else [int(c["sort_id"]) for c in (snap.d.get("areas") or {}).get("jokers") or []]


def scripted_trace(trace: list, entries, end: int) -> None:
    """A scripted (rule) block's steps in the per-step trace, each with its engine step: `entries` are the block's
    (action, state hash) pairs, whose last step precedes engine step `end` (the step counter after the block)."""
    entries = list(entries)
    trace += [(end - len(entries) + i, sa, h) for i, (sa, h) in enumerate(entries)]


def play_seed(env, model, ctrl: ShopController, seed: int, events: list | None = None,
              decisions: list | None = None, offers: list | None = None, trace: list | None = None,
              offer_log: list | None = None, ao_null: bool = False, lh_sink: list | None = None,
              capture=None, reset_hash: list | None = None) -> dict:
    """One game (`_play_seed`); the inner env's step cap, which AO's swaps raise by one each, is restored afterwards
    whatever happens (shop07 plan section 3: rule swaps never consume the 600-step cap). `ao_null` (tests only): the
    AO firing points swap joker 0 right then back left instead of the rule (the blast-radius identity check).
    Round 32: `capture` (a `round32_capture.Capture`) watches the shop and pack decision points; `reset_hash` gets the
    engine hash right after the reset (a route record, kept with the capture on or off)."""
    from balatro_wrappers import run_wrapper_of
    inner = run_wrapper_of(env).env._inner  # noqa: SLF001
    cap = inner._max_steps  # noqa: SLF001
    try:
        return _play_seed(env, model, ctrl, seed, events, decisions, offers, trace, offer_log, ao_null, lh_sink,
                          capture, reset_hash)
    finally:
        inner._max_steps = cap  # noqa: SLF001


# Round 32: the arm flags the capture's hooks cover (every helper that steps the engine in such an arm is hooked).
CAPTURE_FLAGS = frozenset({"scripted", "money", "lh", "ao", "lh_var", "rr", "rr78", "lhf"})


def _captured(rw, seed: int, at: int, hook, /, *args, **kw) -> None:
    """Round 32 (plan 3.2, build brief): one capture hook under the isolation assert (reads only)."""
    iso = isolation_state(rw)
    hook(*args, **kw)
    assert isolation_state(rw) == iso, f"Round 32 capture changed the game or a generator (seed {seed}, step {at})"


def _play_seed(env, model, ctrl: ShopController, seed: int, events: list | None = None,
               decisions: list | None = None, offers: list | None = None, trace: list | None = None,
               offer_log: list | None = None, ao_null: bool = False, lh_sink: list | None = None,
               capture=None, reset_hash: list | None = None) -> dict:
    """scripted_shop.play_seed on 0.2.3: one game; the controller acts in the shop phases (C, D...) or restricts the
    model's mask (B); the model acts everywhere else. Returns the run's row. The decision's snapshot is read once
    (`snapshot_of` through the wrappers' StateCache) only where 42404f6's code read `raw`: the shop phases, the
    cash-out, the C3 readouts; every other step the controller observes without one (the held seen jokers refresh from
    the jokers view). `decisions` (tests): (step, phase, action index, rule) of every shop-phase step.
    `offers` (shop-offers check, shop04 plan R3): a shadow shop C (`shadow_offers`) values every shop decision's offers
    and never acts; rows go to `offers` (plus one "bought" row per joker the player buys, by sort_id), with the live
    game and every generator asserted unchanged around each valuation. `trace` (tests): (step, action, state hash after
    the step) of every step, for the logging on / off identity check."""
    from balatro_wrappers import run_wrapper_of
    rw = run_wrapper_of(env)
    ctrl.admit(seed)                                 # Round 30 r1 finding 8: no reset of a deal outside the admission
    if capture is not None:                          # Round 32: only arms whose engine-stepping helpers are hooked
        flags = {k for k, v in ARMS[ctrl.arm].items() if v}
        assert flags <= CAPTURE_FLAGS and not ARMS[ctrl.arm]["scripted"] and not ARMS[ctrl.arm]["money"] \
            and not ao_null, f"Round 32 capture: arm {ctrl.arm} has helpers the capture does not hook"
    obs, info = env.reset(seed=seed)
    if reset_hash is not None:                       # Round 32: the post-reset hash (plan 3.2)
        reset_hash.append(rw.cache.game.state_hash())
    if capture is not None:                          # Round 32 (code review r1 B7): the base and wrapper mask reads
        capture.bind_reads(base=rw.env.action_masks)  # A2 item 2: the pure table-prefix read only
    ctrl.start(seed)
    dct = ctrl.dc_tracker                            # Round 30 DC (None in every other arm)
    if dct is not None:
        import dc_rule as dcr
        model = dcr.PolicyView(model, dct, rw)       # 3.4 / A1.3: every network call reads the hidden bit
    shadow = None
    if offers is not None:
        shadow = ShopController("C")
        shadow.start(seed)
    r31 = round31_admission() is not None or round32_admission() is not None   # Round 31 P / 32 S: live event steps
    pol = getattr(model, "policy", None)
    ruled = getattr(pol, "sell_rule", None)
    changed0 = getattr(pol, "sell_rule_changed", 0)
    done, steps, masked_taken = False, 0, 0
    last_action = ""                                 # offer_log: "<type>:<rule>" of the step that led here
    hand_decisions, hand_over_8 = 0, 0
    cards_over_8, table_full = 0, 0
    deck_stats = {"steel_played": 0, "steel_held": 0, "first_arcana_visit": None}
    rule_swaps = 0                                   # shop07 AO: scripted swap steps (not agent steps)
    oh_steps = 0                                     # shop14 OH: scripted rule steps (not agent steps)
    swr = None                                       # shop08: agent-swap readouts (flag on only; flag-off rows unchanged)
    if rw.swaps is not None:
        import shop_swap_rule as ssr
        swr = ssr.SwapReadout()
    while not done:
        phase = rw._phase()  # noqa: SLF001
        if dct is not None and dcr.boss_precheck(rw, dct, phase, steps):   # Round 30 DC 3.2: the Ante 8 Boss select
            obs, info = dcr.reroll(env, rw, dct, obs, seed)
            if trace is not None:
                trace.append((steps, None, rw.cache.game.state_hash()))
            steps += 1
            continue                                     # the network's next decision, on the returned observation
        if dct is not None and dct.reroll is not None and dct.reroll.get("rerolled"):   # D4 live (A1.1, A1.6)
            if "d4_select" not in dct.reroll:
                dct.after_reroll_decision(rs3.snapshot_of(rw.cache).d, phase)
            elif "d4_hand" not in dct.reroll and phase == "selecting_hand":
                dct.first_hand_decision(rs3.snapshot_of(rw.cache).d, obs["global"])
        table = rw.action_table
        snap = rs3.snapshot_of(rw.cache) if (phase in SHOP_PHASES or phase == "round_eval") else None
        n_visits = len(ctrl.visits)
        ctrl.observe(snap, phase, game=rw.cache.game)
        if ctrl.af:
            ctrl.af_tracker.observe(phase)
        if swr is not None:
            swr.observe(phase, _sids(snap), len(ctrl.visits))
            if phase == "shop":
                assert rw.swaps.visit == len(ctrl.visits), f"shop08: visit counters disagree (seed {seed}, step {steps})"
        mask = env.action_masks()
        if ctrl.c26 is not None:                         # shop26 Stage C: the decision state, before any rule acts
            ctrl.c26.at_decision(rw, seed, steps, len(ctrl.visits), phase, snap)
        r30_entry = ctrl.r30 and len(ctrl.visits) > n_visits   # Round 30 (3.1, 3.6): this decision is a visit entry
        if r30_entry:
            ctrl.r30_entries.append(round30_entry(seed, steps, len(ctrl.visits), snap.raw, mask, table))
        if dct is not None:
            dct.step = steps
            if snap is not None:                         # 3.3: Retcon out of the agent's mask and every rule's choices
                mask, hit = dcr.mask_retcon(mask, table, snap.raw)
                if hit:
                    dct.retcon(hit, phase)
        if ctrl.lhf:                                     # Round 29 LHF: M and the guards see every state of an F blind
            ctrl.lh_player.tracker.observe_live(rw, phase)
        if offer_log is not None and phase == "shop":    # shop05: what this decision shows (keys and costs only)
            offer_log += shop_offers(snap, seed, steps, len(ctrl.visits), last_action)
        if shadow is not None:
            shadow.observe(snap, phase, game=rw.cache.game)
            if phase == "shop":
                iso = isolation_state(rw)
                offers += shadow_offers(shadow, snap, mask, table, seed, steps)
                assert isolation_state(rw) == iso, f"the shadow valuation changed the game or a generator (seed {seed}, step {steps})"
        decision = ctrl.act(snap, phase, mask, table) if snap is not None else None
        if decision is None and dct is not None and r30_entry:   # Round 30 DC 3.1: at the entry, before anything acts
            a_dc = dct.purchase(snap.raw, snap.d, mask, table, len(ctrl.visits))
            if a_dc is not None:
                decision = (a_dc, dcr.RULE)
        if decision is None and ctrl.pack_rules and phase == "pack_opening":
            import spectral_layer as sl
            a_rule, rule_name = sl.pack_rule(snap.d, sl.table_tuples(table), mask)
            if rule_name:
                ctrl.rule_counts[rule_name] = ctrl.rule_counts.get(rule_name, 0) + 1
            if a_rule is not None:
                decision = (a_rule, rule_name)
        if decision is None and ctrl.aov and snap is not None:   # shop19 AOV: the voucher rule, before the model acts
            a_v = ctrl.aov_tracker.decide(phase, snap.raw, mask, table, seed, steps, len(ctrl.visits))
            if a_v is not None:
                decision = (a_v, "AOV")
        if decision is not None:
            a, rule = decision
            assert mask[a], f"scripted shop chose an illegal action {table[a]} at seed {seed}"
        else:
            rule = ""
            m = ctrl.restrict(snap, phase, mask, table) if snap is not None else mask
            if ctrl.k and ctrl.k_tracker.bought is not None:   # shop26 Kk: the bought copier's sale masked (Kf: notes)
                m = ctrl.k_tracker.restrict(m, table, [int(j.sort_id) for j in rw.cache.game.jokers], phase, steps)
            af = fbr.apply(phase, snap.raw if snap is not None else None, table, m) if ctrl.af else None
            if af is not None and af.status == fbr.REMOVED:  # shop06 AF: both greedy choices from one forward pass
                a_base, a = fbr.greedy_pair(model, obs, m, af.mask)
                ctrl.af_tracker.decided(af, seed, steps, phase, snap.raw, table, a_base, a)
                m = af.mask
                if a != a_base:
                    rule = "AF"
            else:                                        # every other decision: the model's ordinary predict
                if af is not None:
                    ctrl.af_tracker.decided(af, seed, steps, phase, snap.raw if snap is not None else None, table)
                a = int(model.predict(obs, action_masks=m, deterministic=True)[0])
            masked_taken += int(not m[a])
            if ctrl.lh and phase == "selecting_hand" and int(a) < len(table):   # shop07 LH: Ante 5+ PlayHand / Discard
                d_lh = rs3.snapshot_of(rw.cache).d
                if ctrl.lh_player.routed(phase, d_lh, int(table[int(a)].action_type)):   # shop20: per-player start ante
                    iso, t_lh, k_lh = isolation_state(rw), time.perf_counter(), ctrl.lh_player.k
                    a_lh = ctrl.lh_player.choose(rw, d_lh, table, m)
                    assert isolation_state(rw) == iso, f"LH changed the live game or a generator (seed {seed}, step {steps})"
                    if lh_sink is not None:              # shop12: teacher labels (scripts/lh_teacher.py); read-only
                        import lh_teacher
                        lh_sink.append(lh_teacher.label_record(obs, m, table, int(a), a_lh, ctrl.lh_player, seed, steps, k_lh, d_lh))
                    if ctrl.lh_shadow:                   # shop18 AOS: LH labels only; the network's choice stands
                        _lhs_count(ctrl, table, int(a), a_lh, m)
                    elif a_lh is None and ctrl.lhf and ctrl.lh_player.last_f is not None:   # Round 29: an F step-aside
                        ctrl.lh_player.note_aside(seed, steps, k_lh, d_lh, int(table[int(a)].action_type))
                    elif a_lh is not None:              # shop09 LH v2: None = stepped aside, the network's choice stands
                        assert m[a_lh], f"LH chose an action outside the agent's mask (seed {seed}, step {steps})"
                        ctrl.lh_player.note(seed, steps, k_lh, d_lh, table, int(a), a_lh, time.perf_counter() - t_lh)
                        if ctrl.lhf and ctrl.lh_player.last_f is not None:   # Round 29: the 3.7 live count checks
                            _lhf_live_check(ctrl, rw, d_lh, seed, steps)
                        if ctrl.lh_kind:                 # shop18 LHK: LH's play exactly, the network's discard
                            a_lh = _lhk_choose(ctrl, rw, model, obs, m, table, int(a), a_lh, seed, steps)
                        if a_lh != int(a):
                            rule = "LH"
                        a = a_lh
            if ctrl.last_bound:
                rule = "AM"
            elif ctrl.search == "AR" and snap is not None:
                types = [int(fa.action_type) for fa in table]
                r_idx = sr.ar_swap(phase, snap.d, ctrl.rule_visits.k, types[a] if a < len(types) else -1, types, m)
                if r_idx is not None:
                    a, rule = r_idx, "AR"

            if phase == "selecting_hand":
                hand = rs3.snapshot_of(rw.cache).raw.get("hand") or []
                hand_decisions += 1
                hand_over_8 += int(round(float(obs["global"][15]) * 15) > 8)
                cards_over_8 += int(round(float(obs["global"][15]) * 15) <= 8 and len(hand) > 8)
                table_full += int(len(table) >= len(mask))
        held_wrapper = mask if decision is None else None   # Round 32 (A2 item 2): the latest wrapper mask computed
        if capture is not None and decision is None and phase in SHOP_PHASES:   # Round 32 kind a, before its action
            _captured(rw, seed, steps, capture.decision, rw, step=steps, phase=phase, visit=len(ctrl.visits), d=snap.d,
                      table=table, wrapper_mask=mask, net_mask=m, proposal=int(a))
        if swr is not None and decision is None and phase == "shop" and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND:
            swr.exit(_sids(snap))                        # shop08: the agent's exit order, before AO
        if ctrl.oh and decision is None and snap is not None and phase == ohr.PHASE and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND:   # shop14 OH: before AO, one firing per exit

            def oh_step(s, fa_oh, _st=[steps]):          # OH's steps in the event stream (rule "OH") and visit stats
                if events is not None:
                    events.append(event(s, phase, fa_oh, seed, "OH", _st[0] if r31 else None))
                if decisions is not None:
                    decisions.append((_st[0], phase, None, "OH"))
                ctrl.record_action(s, phase, fa_oh, "OH")
                _st[0] += 1
            oh_fired = ohr.fire(env, rw, seed, steps, len(ctrl.visits), on_step=oh_step, variant=ctrl.oh)
            ctrl.oh_tracker.add(oh_fired)
            steps += oh_fired.steps
            oh_steps += oh_fired.steps
            if trace is not None:
                scripted_trace(trace, oh_fired.trace, steps)
            if oh_fired.steps:                           # NextRound re-resolved from the final table, no policy call
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                a = ohr.next_round_index(table, env.action_masks())
        if ctrl.r33 is not None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and rao.in_scope(phase, snap.d, rao.ANTES_78):
            import round33_shadow                        # Round 33 shadow: R decides, never acts; before R and AO1
            round33_shadow.shadow_exit(env, rw, ctrl, seed, steps, obs, mask, table, snap, phase,
                                       decision is None and rao.in_scope(phase, snap.d),
                                       -1 if events is None else len(events))
        if ctrl.rao and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and rao.in_scope(phase, snap.d):   # shop21 R, before AO

            def rao_step(s, fa_r, _st=[steps]):          # R's steps in the event stream (rule "RAO"), as OH's
                if events is not None:
                    events.append(event(s, phase, fa_r, seed, "RAO", _st[0] if r31 else None))
                if decisions is not None:
                    decisions.append((_st[0], phase, None, "RAO"))
                ctrl.record_action(s, phase, fa_r, "RAO")
                _st[0] += 1
            r_ev0, r_h0 = -1 if events is None else len(events), rw.cache.game.state_hash()   # shop25 boundary
            r_fired = rao.fire(env, rw, seed, steps, len(ctrl.visits), on_step=rao_step)
            r_fired.row.update(events_before=r_ev0, hash_before=r_h0)   # logging only (shop25 plan section 3)
            ctrl.rao_tracker.add(r_fired)
            steps += r_fired.steps
            if trace is not None:
                scripted_trace(trace, r_fired.trace, steps)
            if r_fired.steps:                            # NextRound re-resolved from the final table, no policy call
                ctrl.rao_tracker.swapped(r_fired, ohr.blinds_done(env))
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                a = jor.next_round_index(table, env.action_masks())
        if ctrl.rb and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and rao.in_scope(phase, snap.d):   # shop22 RB, before AO

            def rb_step(s, fa_r, _st=[steps]):           # RB's steps in the event stream under R's label (rao.RULE_LABEL)
                if events is not None:
                    events.append(event(s, phase, fa_r, seed, rao.RULE_LABEL, _st[0] if r31 else None))
                if decisions is not None:
                    decisions.append((_st[0], phase, None, rao.RULE_LABEL))
                ctrl.record_action(s, phase, fa_r, rao.RULE_LABEL)
                _st[0] += 1
            b_fired = rao.fire_rb(env, rw, seed, steps, len(ctrl.visits), on_step=rb_step,
                                  events_before=-1 if events is None else len(events))
            ctrl.rb_tracker.add(b_fired)
            steps += b_fired.steps
            if trace is not None:
                scripted_trace(trace, b_fired.trace, steps)
            if b_fired.steps:                            # NextRound re-resolved from the final table, no policy call
                ctrl.rb_tracker.swapped(b_fired, ohr.blinds_done(env))
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                a = jor.next_round_index(table, env.action_masks())
        if ctrl.rr and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and rao.in_scope(phase, snap.d, ctrl.rr_antes):   # RR, before AO

            def rr_step(s, fa_r, _st=[steps]):           # swaps under R's label (visit stats as R); rerolls under "RR",
                rr_reroll = int(fa_r.action_type) == rao.REROLL   # kept out of the visit stats (plan section 3, Logs)
                label = rao.RR_LABEL if rr_reroll else rao.RULE_LABEL
                if capture is not None:                  # Round 32: kind b rows and the resolved helper step
                    _captured(rw, seed, _st[0], capture.helper_step, rw, step=_st[0], d=s.d, fa=fa_r, label=label)
                exec_label(env, label)                   # Round 30 (3.6): on_step runs before the step it labels
                if events is not None:
                    events.append(event(s, phase, fa_r, seed, label, _st[0] if r31 else None))
                if decisions is not None:
                    decisions.append((_st[0], phase, None, label))
                if not rr_reroll:
                    ctrl.record_action(s, phase, fa_r, label)
                _st[0] += 1
            if capture is not None:                      # Round 32: the firing key and the anchors' fixtures
                _captured(rw, seed, steps, capture.before_rr, rw, step=steps, visit=len(ctrl.visits), d=snap.d)
            q_fired = rao.fire_rr(env, rw, seed, steps, len(ctrl.visits), on_step=rr_step,
                                  events_before=-1 if events is None else len(events))
            exec_label(env, "")
            ctrl.rr_tracker.add(q_fired)
            steps += q_fired.steps
            if trace is not None:
                scripted_trace(trace, q_fired.trace, steps)
            if q_fired.swap is not None:                 # retention only for an executed swap (plan section 3 step 7)
                ctrl.rr_tracker.swapped_rr(q_fired, ohr.blinds_done(env))
            rr_wrapper = None
            if q_fired.steps:                            # NextRound re-resolved from the final table, no policy call
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                held_wrapper = rr_wrapper = env.action_masks()
                a = jor.next_round_index(table, held_wrapper)
            if capture is not None:                      # Round 32: the last kind b row, firing record, R pairs
                _captured(rw, seed, steps, capture.after_rr, rw, step=steps, d=snap.d, fired=q_fired,
                          wrapper_mask=rr_wrapper)
            if ctrl.b1 and rao.b1_trigger(q_fired):     # Round 28 B1: RR78 stopped on its floor at exit 23

                def b1_step(s, fa_b, _st=[steps]):       # trade steps "B1" (visit stats as R's), rerolls "B1R" (kept
                    b1_reroll = int(fa_b.action_type) == rao.REROLL   # out of the visit stats, as RR's)
                    label = rao.B1R_LABEL if b1_reroll else rao.B1_LABEL
                    if events is not None:
                        events.append(event(s, phase, fa_b, seed, label, _st[0] if r31 else None))
                    if decisions is not None:
                        decisions.append((_st[0], phase, None, label))
                    if not b1_reroll:
                        ctrl.record_action(s, phase, fa_b, label)
                    _st[0] += 1
                b_fired = rao.fire_b1(env, rw, seed, steps, len(ctrl.visits), q_fired, on_step=b1_step,
                                      events_before=-1 if events is None else len(events))
                ctrl.b1_tracker.add(b_fired)
                steps += b_fired.steps
                if trace is not None:
                    scripted_trace(trace, b_fired.trace, steps)
                if b_fired.swap is not None:             # retention: RR's buy sold by B1, B1's own buy
                    ctrl.b1_tracker.swapped_b1(b_fired, ohr.blinds_done(env), ctrl.rr_tracker)
                if b_fired.steps:                        # NextRound re-resolved after any B1 step, no policy call
                    table = rw.action_table
                    snap = rs3.snapshot_of(rw.cache)
                    a = jor.next_round_index(table, env.action_masks())
        k_exit = False
        if ctrl.s26 and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and s26.in_scope(phase, snap.d):   # shop26, before AO

            def k_step(s, fa_k, _st=[steps]):            # K's steps in the event stream (rule "K"), as R's
                if events is not None:
                    events.append(event(s, phase, fa_k, seed, "K", _st[0] if r31 else None))
                if decisions is not None:
                    decisions.append((_st[0], phase, None, "K"))
                ctrl.record_action(s, phase, fa_k, "K")
                _st[0] += 1
            x26 = s26.at_exit(env, rw, ctrl, seed, steps, obs, mask, table, snap, phase, k_step)
            k_exit = x26.fired
            steps += x26.steps
            if trace is not None and x26.steps:
                scripted_trace(trace, (ctrl.k_tracker.trace_last or []), steps)
            if x26.steps:                                # NextRound re-resolved from the final table, no policy call
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                a = jor.next_round_index(table, env.action_masks())
        if ctrl.s26c == "scan" and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and s26.in_scope(phase, snap.d):   # Stage C scan
            import shop26_stage_c as sc
            sc.scan_exit(env, rw, ctrl, seed, steps, obs, mask, table, snap, phase)
        if ctrl.ao2 and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and s26.in_scope(phase, snap.d):   # shop26 AO2
            fired = s26.ao2_exit(env, rw, ctrl, seed, steps, snap)
            if fired is not None:
                steps += fired.swaps
                rule_swaps += fired.swaps
                if trace is not None:
                    scripted_trace(trace, fired.trace, steps)
                if fired.swaps:
                    table = rw.action_table
                    snap = rs3.snapshot_of(rw.cache)
                    a = jor.next_round_index(table, env.action_masks())
        if (ctrl.ao or ao_null) and decision is None and snap is not None and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND and jor.in_scope(phase, snap.d, ctrl.ao_antes):
            ao_before = (table, snap.d) if capture is not None else None
            fired = jor.fire(env, rw, seed, steps, len(ctrl.visits), null=ao_null)   # shop07 AO: one firing per exit
            if capture is not None:                      # Round 32: AO's swaps resolved to the moving jokers' ids
                _captured(rw, seed, steps, capture.after_ao, rw, step=steps, visit=len(ctrl.visits),
                          table_before=ao_before[0], d_before=ao_before[1], d_after=rs3.snapshot_of(rw.cache).d,
                          fired=fired)
            exec_relabel(env, fired.swaps, "AO")         # Round 30 (3.6): the executed-action stream's rule label
            ctrl.ao_tracker.add(fired)
            if swr is not None:
                swr.ao(fired.changed)
            steps += fired.swaps
            rule_swaps += fired.swaps
            if trace is not None:
                scripted_trace(trace, fired.trace, steps)
            if fired.swaps:                              # NextRound re-resolved from the final table, no policy call
                table = rw.action_table
                snap = rs3.snapshot_of(rw.cache)
                held_wrapper = env.action_masks()
                a = jor.next_round_index(table, held_wrapper)
        if capture is not None and decision is None and phase == "shop" and int(a) < len(table) \
                and int(table[int(a)].action_type) == NEXT_ROUND:   # Round 32 kind c: after RR78 and AO
            _captured(rw, seed, steps, capture.post_scripted, rw, step=steps, visit=len(ctrl.visits), d=snap.d,
                      table=table, wrapper_mask=held_wrapper)
        fa = table[int(a)] if int(a) < len(table) else None
        if ctrl.deck and fa is not None:
            if decision is None and phase == "selecting_hand" and int(fa.action_type) == 0 and fa.card_target:
                hand = rs3.snapshot_of(rw.cache).raw.get("hand") or []
                steel = [i for i, c in enumerate(hand) if getattr(c, "center_key", "") == "m_steel"]
                deck_stats["steel_played"] += sum(1 for i in steel if i in fa.card_target)
                deck_stats["steel_held"] += sum(1 for i in steel if i not in fa.card_target)
            if rule == "arcana" and deck_stats["first_arcana_visit"] is None:
                deck_stats["first_arcana_visit"] = len(ctrl.visits)
        if fa is not None:
            if phase in SHOP_PHASES:
                if events is not None:
                    events.append(event(snap, phase, fa, seed, rule, steps if r31 else None))
                if decisions is not None:
                    decisions.append((steps, phase, int(a), rule))
            if snap is not None:
                if ctrl.af and phase in SHOP_PHASES and int(fa.action_type) == SELL_JOKER:
                    ctrl.af_tracker.note_sale(seed, steps, snap.raw, fa)
                if ctrl.aov and phase == vr.PHASE and rule != "AOV" and int(fa.action_type) == vr.REDEEM:
                    ctrl.aov_tracker.agent_redeemed(snap.raw, fa, len(ctrl.visits))   # shop19: the model's own redeem
                ctrl.record_action(snap, phase, fa, rule)
                if capture is not None and int(fa.action_type) == 4:   # Round 32: the interest accrued at CashOut
                    _captured(rw, seed, steps, capture.cashout, step=steps, interest=ctrl.interest[-1])
                if ctrl.r33 is not None and phase in SHOP_PHASES and not rule:   # Round 33: the agent's joker trades
                    ctrl.r33.note_agent(len(ctrl.visits), fa, snap.raw)
                if dct is not None:                      # Round 30 DC: interest after the purchase; no Retcon ever
                    if int(fa.action_type) == 4:
                        dct.cash_out(ctrl.interest[-1])
                    if int(fa.action_type) == REDEEM and fa.entity_target is not None and \
                            vr.card_key(snap.raw["shop_vouchers"][fa.entity_target]) == dcr.RETCON:
                        dct.gate_failure("retcon_redeemed")
                if shadow is not None:
                    shadow.record_action(snap, phase, fa, "")
                    if phase == "shop" and int(fa.action_type) == BUY and fa.entity_target is not None:
                        c = snap.raw["shop_cards"][fa.entity_target]
                        offers.append({"seed": seed, "step": steps, "visit": len(shadow.visits), "area": "bought",
                                       "key": item(c)[0], "set": _set(c), "sort_id": int(c.sort_id), "cost": int(c.cost)})
        ctrl.note_step(fa, rw.cache.game)
        if offer_log is not None and fa is not None:
            last_action = f"{int(fa.action_type)}:{rule}"
            if phase == "shop" and int(fa.action_type) == BUY and fa.entity_target is not None:
                c = snap.raw["shop_cards"][fa.entity_target]
                offer_log.append(shop_offer_row(c, seed, steps, len(ctrl.visits), "bought", fa.entity_target, last_action))
        if shadow is not None:
            shadow.note_step(fa, rw.cache.game)
        swapped = swr is not None and decision is None and fa is not None and int(fa.action_type) == ssr.SWAP_LEFT
        if swapped:
            swr.swap_before(seed, steps, len(ctrl.visits), int(snap.d["round_resets"]["ante"]), int(a), int(fa.entity_target),
                            _sids(snap))
        aov_step = ctrl.aov and decision is not None and rule == "AOV"
        if aov_step:                                     # shop19 AOV: a scripted step outside the cap, as AO's swaps
            rw.env._inner._max_steps += 1                # noqa: SLF001 (play_seed restores the cap)
            rw.scripted = True
        dc_step = dct is not None and decision is not None and rule == dcr.RULE
        if dc_step:                                      # Round 30 DC 3.5: the purchase, a scripted step as AOV's
            rw.env._inner._max_steps += 1                # noqa: SLF001 (play_seed restores the cap)
            rw.scripted = True
        rao_watch = ctrl.rao and fa is not None and ctrl.rao_tracker.watching()
        if rao_watch:                                    # shop21: the agent's sale of R's buy, a buy-back of the sold key
            ctrl.rao_tracker.before_step(phase, fa, rw.cache.game, len(ctrl.visits), steps, ohr.blinds_done(env))
        rb_watch = ctrl.rb and fa is not None and ctrl.rb_tracker.watching()
        if rb_watch:                                     # shop22: the same retention tracking for RB's buys
            ctrl.rb_tracker.before_step(phase, fa, rw.cache.game, len(ctrl.visits), steps, ohr.blinds_done(env))
        rr_watch = ctrl.rr and fa is not None and ctrl.rr_tracker.watching()
        if rr_watch:                                     # shop25: the same retention tracking for RR's buys
            ctrl.rr_tracker.before_step(phase, fa, rw.cache.game, len(ctrl.visits), steps, ohr.blinds_done(env))
        b1_watch = ctrl.b1 and fa is not None and ctrl.b1_tracker.watching()
        if b1_watch:                                     # Round 28: the same retention tracking for B1's buys
            ctrl.b1_tracker.before_step(phase, fa, rw.cache.game, len(ctrl.visits), steps, ohr.blinds_done(env))
        if k_exit:                                       # shop26: the order K's ranking must equal (rank-order check)
            krow = ctrl.k_tracker.log[-1]                # and the bought copier's target as the blind starts (M6)
            ex_jk = rs3.snapshot_of(rw.cache).d["areas"]["jokers"]
            ex_sids, ex_keys = [int(c["sort_id"]) for c in ex_jk], [str(c["center"]) for c in ex_jk]
            krow["exit_order"] = " ".join(map(str, ex_sids)) or "-"      # "-": an empty board, recorded
            if krow.get("buy_sid") not in ("", None) and int(krow["buy_sid"]) in ex_sids:
                t = jor.assignment(ex_keys, ex_sids).get(int(krow["buy_sid"]))
                krow["exit_target_sid"] = "-" if t is None else t
                krow["exit_target_key"] = "-" if t is None else ex_keys[ex_sids.index(t)]
        k_watch = ctrl.k and ctrl.k_tracker.bought is not None and ctrl.k_tracker.removed is None
        if k_watch:                                      # shop26: the first transition that removes K's copier
            ctrl.k_tracker.before_step([int(j.sort_id) for j in rw.cache.game.jokers], phase, steps, fa)
        if ctrl.lhf and fa is not None:                  # Round 29 LHF: the executed action (after every replacement)
            ctrl.lh_player.before_live(rw, seed, steps, fa)
        if capture is not None:                          # Round 32: resolves the pending decision rows
            _captured(rw, seed, steps, capture.executed, step=steps, phase=phase, table=table, a=int(a), rule=rule,
                      d=None if snap is None else snap.d)
        if ctrl.r30:
            _exec_label(env, rule)                       # Round 30: the executed-action stream's rule label
        if ctrl.c26 is not None:                         # shop26 Stage C: sales, blind entries, the board before
            ctrl.c26.before_step(rw, seed, steps, len(ctrl.visits), phase, fa)
        obs, _, term, trunc, info = env.step(int(a))
        if ctrl.c26 is not None:                         # shop26 Stage C: acquisitions, removals, the offer's fate
            ctrl.c26.after_step(rw, bool(term or trunc))
        if ctrl.r30:
            _exec_label(env, "")
        if k_watch:
            ctrl.k_tracker.after_step([int(j.sort_id) for j in rw.cache.game.jokers], bool(term or trunc))
        if ctrl.s26 or ctrl.s26c == "scan":              # shop26: the prefix chain the K-vs-baseline check compares
            ctrl.g26.chain_step(int(a), rw.cache.game.state_hash())
            ctrl.g26.end = {"s26_terminated": int(bool(term)), "s26_truncated": int(bool(trunc)),
                            "s26_inner_steps": int(rw.env._inner._step_count),                  # noqa: SLF001
                            "s26_final_hash": rw.cache.game.state_hash(), "s26_chain_end": ctrl.g26.chain}
        if rao_watch:
            ctrl.rao_tracker.after_step(rw.cache.game, rw._phase(), len(ctrl.visits), steps, ohr.blinds_done(env))  # noqa: SLF001
        if rb_watch:
            ctrl.rb_tracker.after_step(rw.cache.game, rw._phase(), len(ctrl.visits), steps, ohr.blinds_done(env))  # noqa: SLF001
        if rr_watch:
            ctrl.rr_tracker.after_step(rw.cache.game, rw._phase(), len(ctrl.visits), steps, ohr.blinds_done(env))  # noqa: SLF001
        if b1_watch:
            ctrl.b1_tracker.after_step(rw.cache.game, rw._phase(), len(ctrl.visits), steps, ohr.blinds_done(env))  # noqa: SLF001
        if aov_step:
            rw.scripted = False
            assert not (term or trunc), f"AOV: a redemption ended the episode (seed {seed}, step {steps}, {info})"
            ctrl.aov_tracker.after(rs3.snapshot_of(rw.cache).raw)
        if dc_step:
            rw.scripted = False
            assert not (term or trunc), f"DC: the purchase ended the episode (seed {seed}, step {steps}, {info})"
            s_dc = rs3.snapshot_of(rw.cache)
            dct.purchased(s_dc.raw, s_dc.d)
        if trace is not None:
            trace.append((steps, int(a), rw.cache.game.state_hash()))
        if swapped:
            swr.swap_after(_sids(rs3.snapshot_of(rw.cache)), rw.last_swap_undo)
        steps += 1
        done = term or trunc
    end = rs3.snapshot_of(rw.cache).raw
    if ctrl.rao:                                     # shop21: the game-end horizon of every tracked swap
        ctrl.rao_tracker.finish(ohr.blinds_done(env))
    if ctrl.rb:                                      # shop22: the swaps' horizon and each firing's boss met
        ctrl.rb_tracker.finish(ohr.blinds_done(env), rao.recorder_blinds(env))
    if ctrl.rr:                                      # shop25: the game-end horizon of every tracked RR swap
        ctrl.rr_tracker.finish(ohr.blinds_done(env))
    if ctrl.b1:                                      # Round 28: the game-end horizon of B1's buys
        ctrl.b1_tracker.finish(ohr.blinds_done(env))
    jokers = [item(j)[0] for j in end.get("jokers") or []]
    extra = {"sell_rule_changed": pol.sell_rule_changed - changed0} if ruled else {}
    if ctrl.deck:
        from collections import Counter
        pool = list(end.get("deck") or []) + list(end.get("hand") or []) + list(end.get("discard_pile") or [])
        enh = Counter(str(getattr(c, "center_key", "")) for c in pool if str(getattr(c, "center_key", "c_base")) != "c_base")
        extra = {"pool_size_at_end": len(pool), "enhanced_at_end": sum(enh.values()),
                 "enhancements_at_end": " ".join(f"{k}:{v}" for k, v in sorted(enh.items())), **deck_stats}
    from dataclasses import asdict
    visits = [asdict(v) for v in ctrl.visits]
    if swr is not None:                              # shop08: per-visit agent swaps, cap, undos and the exit readout
        visits = [{**v, **f} for v, f in zip(visits, swr.visit_fields(rw.swaps, len(visits)))]
    out = {"seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
            "won": int(bool(info.get("run/won", False))), "steps": steps, "dead_end": int("run/dead_end" in info),
            "masked_taken": masked_taken, "hand_decisions": hand_decisions, "hand_size_over_8": hand_over_8,
            "hand_cards_over_8": cards_over_8, "hand_table_full": table_full, "jokers_at_end": " ".join(jokers),
            "n_jokers_at_end": len(jokers), "shop_visits": len(ctrl.visits),
            "dollars_at_shops": " ".join(str(v.dollars_in) for v in ctrl.visits),
            "interest": " ".join(map(str, ctrl.interest)),
            **{f"score_{k}": int(info.get(f"score/{k}", 0)) for k in SCORE_CHECK},
            "visits": visits, **extra,
            **({f"pack_rule_{k}": ctrl.rule_counts.get(k, 0) for k in ("soul", "black_hole", "soul_illegal", "black_hole_illegal")}
               if ctrl.pack_rules else {}),
            **({k.replace("/", "_"): v for k, v in ctrl.rule_visits.readout(ctrl.search.lower()).items()} if ctrl.search else {}),
            **({**ctrl.af_tracker.row_fields(), "af_changes": ctrl.af_tracker.changes, "af_sales": ctrl.af_tracker.sales}
               if ctrl.af else {}),
            **({**ctrl.ao_tracker.row_fields(), "engine_steps": steps, "rule_swaps": rule_swaps,
                "agent_steps": int(info.get("run/agent_steps", -1)), "ao_log": ctrl.ao_tracker.firings}
               if (ctrl.ao or ao_null or ctrl.ao2) else {}),
            **({**ctrl.g26.row_fields(), **ctrl.k_tracker.row_fields(), "s26_exits": ctrl.g26.exits,   # shop26 only
                "ao2_log": ctrl.g26.ao2_log, "k_log": ctrl.k_tracker.log, "s26_side": ctrl.g26.side(seed)}
               if ctrl.s26 else {}),
            **({**ctrl.g26.row_fields(), **ctrl.k_ao1, "s26_exits": ctrl.g26.exits, "s26_side": ctrl.g26.side(seed)}
               if ctrl.s26c == "scan" else {}),                                     # shop26 Stage C scan only
            **(ctrl.c26.row_fields(int(rw._blinds)) if ctrl.c26 is not None else {}),   # noqa: SLF001 (Stage C AO1C)
            **(ctrl.aov_tracker.row_fields() if ctrl.aov else {}),                    # shop19 AOV only
            **({**ctrl.r33.row_fields(), "r33_log": ctrl.r33.log} if ctrl.r33 is not None else {}),   # Round 33 shadow
            **({**ctrl.rao_tracker.row_fields(), "rao_log": ctrl.rao_tracker.log,       # shop21 R only
                "rao_track": ctrl.rao_tracker.track} if ctrl.rao else {}),
            **({**ctrl.rb_tracker.row_fields(), "rb_log": ctrl.rb_tracker.log,          # shop22 RB only
                "rb_track": ctrl.rb_tracker.track} if ctrl.rb else {}),
            **({**ctrl.rr_tracker.row_fields(), "rr_log": ctrl.rr_tracker.log,          # shop25 RR only
                "rr_track": ctrl.rr_tracker.track} if ctrl.rr else {}),
            **({**ctrl.b1_tracker.row_fields(), "b1_log": ctrl.b1_tracker.log,          # Round 28 B1 only
                "b1_track": ctrl.b1_tracker.track} if ctrl.b1 else {}),
            **({**ctrl.oh_tracker.row_fields(), "engine_steps": steps, "rule_swaps": rule_swaps,   # shop14 OH only
                "agent_steps": int(info.get("run/agent_steps", -1)), "oh_log": ctrl.oh_tracker.log}
               if ctrl.oh else {}),
            **({"oh_owner_log": ctrl.oh_tracker.owner_log}                 # shop16 variant O only
               if isinstance(ctrl.oh, str) and ctrl.oh == "O" else {}),
            **({**ctrl.lh_player.row_fields(), "agent_steps": int(info.get("run/agent_steps", -1)),
                "lh_log": ctrl.lh_player.log} if ctrl.lh else {}),
            **({"lhf_exec": ctrl.lh_player.exec_log} if ctrl.lhf else {}),           # Round 29 LHF only
            **({"ld_log": ctrl.lh_player.ld_log} if ctrl.ld else {}),                # Round 31 LD only
            **({f"lhk_{k}": v for k, v in ctrl.lhk_counts.items()} if ctrl.lh_kind else {}),      # shop18 LHK only
            **({f"lhs_{k}": v for k, v in ctrl.lhs_counts.items()} if ctrl.lh_shadow else {}),    # shop18 AOS only
            **({**swr.game_fields(rw.swaps), "engine_steps": steps, "rule_swaps": rule_swaps,
                "agent_steps": int(info.get("run/agent_steps", -1)), "swap_log": swr.log} if swr is not None else {})}
    if ctrl.r30:                                     # Round 30 (3.5, 3.6): the dc block, its streams, the invariant
        out.update(round30_fields(env, rw, ctrl, out, steps))
    return out


def _exec_label(env, rule: str) -> None:
    """Round 30: the rule label the top wrapper's executed-action stream gives the next step (a no-op without it)."""
    if getattr(env, "exec_log", None) is not None:
        env.exec_label = rule


def round30_fields(env, rw, ctrl: ShopController, out: dict, steps: int) -> dict:
    """Round 30 row fields (both arms on a Round 30 route): `dc_steps`, the per-game `dc` block, the visit-entry rows
    `dc_entries` and (DC arm) the event stream `dc_log`. Asserts the 3.5 row invariant (Sol r2 B1): steps ==
    engine_steps == agent_steps + rule_swaps + rr_steps + dc_steps, the engine's own step count equal, rr_steps ==
    rr_rerolls + 2 rr_swaps, dc_steps == bought + rerolled (0 in the control)."""
    dct = ctrl.dc_tracker
    b8 = [b for b in rao.recorder_blinds(env) or [] if int(b["ante"]) == 8 and b["slot"] == "Boss"]
    assert len(b8) <= 1, f"two Ante 8 Boss rows (seed {out['seed']})"
    boss_row = b8[0] if b8 else None
    if dct is not None:
        dct.finish(boss_row)
        block = dct.block(boss_row)
    else:
        key = None if boss_row is None else boss_row.get("blind_key")
        block = {"bought": 0, "buy_ante": None, "buy_visit": None, "buy_step": None, "rerolled": 0, "reroll_step": None,
                 "boss_original": key, "boss_selected": key, "dc_steps": 0}
    dc_steps = block["dc_steps"]
    inner_steps = int(rw.env._inner._step_count)  # noqa: SLF001
    agent, swaps, rr = int(out.get("agent_steps", -1)), int(out.get("rule_swaps", 0)), int(out.get("rr_steps", 0))
    assert steps == int(out.get("engine_steps", steps)) == inner_steps == agent + swaps + rr + dc_steps, \
        (f"Round 30 row invariant (seed {out['seed']}): steps {steps} engine {out.get('engine_steps')} inner "
         f"{inner_steps} agent {agent} AO {swaps} RR {rr} DC {dc_steps}")
    assert rr == int(out.get("rr_rerolls", 0)) + 2 * int(out.get("rr_swaps", 0)), f"RR steps (seed {out['seed']})"
    assert dc_steps == block["bought"] + block["rerolled"], f"DC steps {block} (seed {out['seed']})"
    return {"dc_steps": dc_steps, "dc": {**block, "inner_steps": inner_steps}, "dc_entries": list(ctrl.r30_entries),
            **({"dc_log": list(dct.log)} if dct is not None else {})}
