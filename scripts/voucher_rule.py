"""shop19 arm "AOV": arm AO plus a test-time voucher rule on fixed checkpoints (notes/decisions/rust_port/shop19/build/
voucher_checks.md: the whitelist and the code reasons for each key).

**The rule.** At a decision in phase `shop` (never `pack_opening`), before the model acts: if a RedeemVoucher entry
(type 12) is legal under the agent's mask for a voucher whose key is in `WHITELIST`, and `dollars - price >= THRESHOLD`
(`dollars` = the snapshot's `game.dollars`, `price` = the voucher card's own `cost`), the rule takes that entry. With two
such entries (a Voucher Tag shop) the lowest table index goes first; the next decision sees the other. The rule fires
at most once per offer (sort_id). Everywhere else the model's ordinary greedy predict acts, so the arm is AO plus the
redemptions. No ante gate (as briefed).

**Accounting.** A rule redemption is a scripted step, as AO's swaps (`joker_order_rule.fire`): `RunWrapper.scripted` is
set around it (no step cost, not an agent step) and the inner env's step cap is raised by one, so a redemption never
consumes the 600-step cap. Rows of the arm satisfy `steps = engine_steps = agent_steps + rule_swaps + aov_redeems`.

**Reserved deals.** `check_deal` refuses deals 950000-950999 (shop19's evaluation block) and 970000-971999 (970000-970999
is the coordinator's intended AOV block) unless `PRODUCTION_ENV` is "1" (set only by `rust_shop_panel.py
--aov-production`).

Pure functions plus a per-game `Tracker`; nothing here plays a step.
"""
from __future__ import annotations

import os
from typing import Any

VERSION = 1
REDEEM = 12
PHASE = "shop"
THRESHOLD = 25           # the base interest cap ($25: interest stops at $5 per round); the rule never spends below it
# SAFE and not a no-op and not touching the ante (voucher_checks.md section 3); tier 2 keys can only be offered after
# their tier 1 key is redeemed (jackdaw-core pools.rs:236-242)
WHITELIST = ("v_grabber", "v_hone", "v_overstock_norm", "v_planet_merchant", "v_reroll_surplus", "v_tarot_merchant",
             "v_telescope", "v_wasteful",
             "v_glow_up", "v_nacho_tong", "v_observatory", "v_overstock_plus", "v_planet_tycoon", "v_recyclomancy",
             "v_reroll_glut", "v_tarot_tycoon")
EXCLUDED = ("v_antimatter", "v_blank", "v_clearance_sale", "v_crystal_ball", "v_directors_cut", "v_hieroglyph",
            "v_illusion", "v_liquidation", "v_magic_trick", "v_money_tree", "v_omen_globe", "v_paint_brush", "v_palette",
            "v_petroglyph", "v_retcon", "v_seed_money")
RESERVED = ((950000, 950999), (970000, 971999))
PRODUCTION_ENV = "AOV_PRODUCTION"
CONFIG = {"version": VERSION, "phase": PHASE, "action": "RedeemVoucher", "threshold": THRESHOLD,
          "condition": "dollars - price >= threshold", "whitelist": list(WHITELIST), "once_per_offer": True,
          "order": "lowest table index", "ante_gate": None, "cap": "inner _max_steps + 1 per rule redemption",
          "scripted": True}
LOG_COLUMNS = ("seed", "step", "visit", "ante", "key", "sort_id", "cost", "dollars_before", "dollars_after")


class ReservedDeal(SystemExit):
    """A reserved deal requested without the production flag."""


def reserved(seed: int) -> bool:
    return any(lo <= int(seed) <= hi for lo, hi in RESERVED)


def check_deal(seed: int) -> None:
    if reserved(seed) and os.environ.get(PRODUCTION_ENV) != "1":
        raise ReservedDeal(f"arm AOV: deal {seed} is reserved ({RESERVED}); only rust_shop_panel.py --aov-production "
                           f"may play it")


def card_key(card) -> str:
    """The center key of a ShopSnapshot.raw card (`rust_scripted_shop.item`'s first field)."""
    ability = getattr(card, "ability", None) or {}
    return str(getattr(card, "center_key", None) or ability.get("name") or type(card).__name__)


def offers(raw: dict[str, Any], mask, table: list) -> list[tuple[int, str, int, int]]:
    """(table index, key, sort_id, cost) of every RedeemVoucher entry legal under `mask`, in table order."""
    pool = raw.get("shop_vouchers") or []
    out = []
    for i, fa in enumerate(table):
        if i < len(mask) and mask[i] and int(fa.action_type) == REDEEM and fa.entity_target is not None:
            e = int(fa.entity_target)
            if e < len(pool):
                c = pool[e]
                out.append((i, card_key(c), int(c.sort_id), int(c.cost)))
    return out


def choose(phase: str, raw: dict[str, Any] | None, mask, table: list, fired: set) -> tuple[int, str, int, int] | None:
    """The rule's entry (table index, key, sort_id, cost), or None to let the model act."""
    if phase != PHASE or raw is None:
        return None
    dollars = int(raw.get("dollars", 0))
    for i, key, sid, cost in offers(raw, mask, table):
        if key in WHITELIST and sid not in fired and dollars - cost >= THRESHOLD:
            return i, key, sid, cost
    return None


class Tracker:
    """Per game: the redemptions (`log`, LOG_COLUMNS) and every legal voucher offer seen at a shop decision
    (`seen`: one row per (visit, sort_id): key, whitelisted, affordable from the surplus at some decision, redeemed by
    the rule, redeemed by the agent)."""

    def __init__(self) -> None:
        self.fired: set[int] = set()
        self.log: list[dict] = []
        self._seen: dict[tuple[int, int], dict] = {}
        self._pending: dict | None = None

    def decide(self, phase: str, raw: dict[str, Any] | None, mask, table: list, seed: int, step: int,
               visit: int) -> int | None:
        if phase != PHASE or raw is None:
            return None
        dollars = int(raw.get("dollars", 0))
        ante = int((raw.get("round_resets") or {}).get("ante", 0))
        for _, key, sid, cost in offers(raw, mask, table):
            s = self._seen.setdefault((visit, sid), {"seed": seed, "visit": visit, "ante": ante, "key": key,
                                                      "sort_id": sid, "cost": cost, "whitelisted": int(key in WHITELIST),
                                                      "affordable": 0, "rule_redeemed": 0, "agent_redeemed": 0})
            s["affordable"] |= int(dollars - cost >= THRESHOLD)
        got = choose(phase, raw, mask, table, self.fired)
        if got is None:
            return None
        i, key, sid, cost = got
        self.fired.add(sid)
        self._seen[(visit, sid)]["rule_redeemed"] = 1
        self._pending = {"seed": seed, "step": step, "visit": visit, "ante": ante, "key": key, "sort_id": sid,
                         "cost": cost, "dollars_before": dollars}
        return i

    def agent_redeemed(self, raw: dict[str, Any], fa, visit: int) -> None:
        """The model's own RedeemVoucher (no rule): marked in `seen`."""
        pool = raw.get("shop_vouchers") or []
        e = fa.entity_target
        if e is not None and int(e) < len(pool):
            s = self._seen.get((visit, int(pool[int(e)].sort_id)))
            if s is not None:
                s["agent_redeemed"] = 1

    def after(self, raw_after: dict[str, Any]) -> None:
        """After the redemption step: dollars must have fallen by exactly the voucher's cost and the voucher must be
        gone from the shop."""
        p, self._pending = self._pending, None
        assert p is not None, "AOV: after() without a pending redemption"
        p["dollars_after"] = int(raw_after.get("dollars", 0))
        assert p["dollars_after"] == p["dollars_before"] - p["cost"], f"AOV: dollars {p} after the redemption"
        assert all(int(c.sort_id) != p["sort_id"] for c in raw_after.get("shop_vouchers") or []), \
            f"AOV: voucher {p['key']} still in the shop after its redemption (seed {p['seed']}, step {p['step']})"
        self.log.append(p)

    def row_fields(self) -> dict[str, Any]:
        seen = list(self._seen.values())
        return {"aov_redeems": len(self.log), "aov_keys": " ".join(r["key"] for r in self.log),
                "aov_missed": sum(1 for s in seen if s["whitelisted"] and s["affordable"] and not s["rule_redeemed"]
                                  and not s["agent_redeemed"]),
                "aov_log": list(self.log), "aov_seen": seen}
