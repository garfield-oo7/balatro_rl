"""shop06's fading-joker ban, arm "AF" (notes/decisions/shop06_plan.md section 3; owner round 7 and follow-up 7a/7b).

One implementation, shared by the evaluation route (`rust_scripted_shop.play_seed`, arm "AF") and any later training
route, so the two cannot drift. Pure functions over a decision's table, mask and snapshot; nothing here plays a step.

**The rule.** In Antes 4-7 (ante read as `round_resets.ante`, exactly as `shop_search_rule.ante`: the shop after the
Ante 3 Boss is in, the shop after the Ante 7 Boss is out), in the `shop` and `pack_opening` phases, every action that
would acquire `j_popcorn` or `j_ice_cream` is masked: BuyCard of such a shop card and PickPackCard of such a pack card.
Gros Michel and every other key stay legal (owner follow-up 7b). Selling, buying anything else, rerolls and leaving are
untouched. If the mask would leave no legal action, the rule steps aside: the original mask is used unchanged and the
decision is counted as a step-aside. An originally empty mask is a dead end, counted separately.

**Keys.** The target card's key is read the way `rust_scripted_shop.event` reads it for events.csv (`TARGET_LIST` area,
then `item(card)[0]`, the center key), so the rule bans exactly the keys the recorded events name.

**Changed-choice semantics (plan section 3, Sol plan r1.4 / r2.4).** The baseline choice is the greedy action under the
ordinary legal mask (every existing guard applied, before AF); the AF choice is the greedy action under the effective
mask (after AF and any step-aside). Both come from one forward pass whose distribution is masked twice
(`greedy_pair`); a step-aside is never "changed". Only a decision where AF removed at least one legal entry can change.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np

VERSION = 1
KEYS = ("j_ice_cream", "j_popcorn")
ANTES = (4, 5, 6, 7)
PHASES = ("shop", "pack_opening")
BUY, SELL_JOKER, PICK = 8, 9, 14
AREA = {BUY: "shop_cards", PICK: "pack_cards"}              # 42404f6 area names of ShopSnapshot.raw
# every card-targeted action's area (rust_scripted_shop.TARGET_LIST by type id): describes changed decisions only
TARGET_AREA = {BUY: "shop_cards", SELL_JOKER: "jokers", 10: "consumables", 11: "consumables", 12: "shop_vouchers",
               13: "shop_boosters", PICK: "pack_cards"}
CONFIG = {"version": VERSION, "keys": list(KEYS), "antes": list(ANTES), "phases": list(PHASES),
          "actions": ["BuyCard", "PickPackCard"], "ante_source": "round_resets.ante",
          "fallback": "original mask when nothing else is legal (step-aside)"}

# statuses of one decision
OUT, NONE, REMOVED, STEP_ASIDE, DEAD_END = "out_of_scope", "none", "removed", "step_aside", "dead_end"


def card_key(card) -> str:
    """The center key of a ShopSnapshot.raw card (`rust_scripted_shop.item`'s first field)."""
    ability = getattr(card, "ability", None) or {}
    return str(getattr(card, "center_key", None) or ability.get("name") or type(card).__name__)


def acquisition_key(raw: dict[str, Any], fa) -> str | None:
    """The key a BuyCard / PickPackCard table entry would acquire, else None."""
    t = int(fa.action_type)
    if t not in AREA or fa.entity_target is None:
        return None
    pool = raw.get(AREA[t]) or []
    e = int(fa.entity_target)
    return card_key(pool[e]) if e < len(pool) else None


def target_key(raw: dict[str, Any], fa) -> str:
    """The key of the card any card-targeted entry acts on (buy, sell, use, redeem, open, pick), "" for untargeted
    actions (Reroll, NextRound, SkipPack). For the changed-decision log only; the mask uses `acquisition_key`."""
    t = int(fa.action_type)
    if t not in TARGET_AREA or fa.entity_target is None:
        return ""
    pool = raw.get(TARGET_AREA[t]) or []
    e = int(fa.entity_target)
    return card_key(pool[e]) if e < len(pool) else ""


def in_scope(phase: str, raw: dict[str, Any]) -> bool:
    return phase in PHASES and int((raw.get("round_resets") or {}).get("ante", 0) or 0) in ANTES


@dataclass
class Decision:
    """The rule's verdict on one decision: the effective mask (a fresh array), the removed indices and a status."""
    mask: np.ndarray
    status: str
    removed: list[int] = field(default_factory=list)


def apply(phase: str, raw: dict[str, Any] | None, table, mask: np.ndarray) -> Decision:
    """The effective mask for one decision. `raw` is the decision's `ShopSnapshot.raw` (None outside the shop phases);
    `table` the action table (entries with `action_type`, `entity_target`); `mask` the ordinary legal mask."""
    base = np.array(mask, dtype=bool, copy=True)
    if raw is None or not in_scope(phase, raw):
        return Decision(base, OUT)
    n = min(len(table), len(base))
    if not base.any():
        return Decision(base, DEAD_END)
    removed = [i for i in range(n) if base[i] and acquisition_key(raw, table[i]) in KEYS]
    if not removed:
        return Decision(base, NONE)
    out = base.copy()
    out[removed] = False
    if not out.any():
        return Decision(base, STEP_ASIDE, removed)
    return Decision(out, REMOVED, removed)


def greedy_pair(model, obs, base_mask: np.ndarray, eff_mask: np.ndarray) -> tuple[int, int]:
    """(baseline choice, AF choice): deterministic actions under the two masks from ONE forward pass.

    Mirrors `MaskableActorCriticPolicy.predict` (eval mode, `obs_to_tensor`, no-grad, the policy's own
    `get_distribution`, which runs the custom menu / slot / shop heads) and `_predict` (`get_actions(deterministic=True)`,
    an argmax over the masked probabilities); the distribution is masked with the effective mask first, then re-masked
    with the baseline mask (`apply_masking` restarts from the unmasked logits). No second policy call, no random draw.
    A policy whose `_predict` post-processes the action (`ShopHeadPolicy.sell_rule`) is refused: the pair would not equal
    `predict`."""
    import torch as th
    pol = model.policy
    if getattr(pol, "sell_rule", None) is not None:
        raise ValueError("greedy_pair: a policy with a sell rule changes predict's action; not supported")
    pol.set_training_mode(False)
    obs_t, _ = pol.obs_to_tensor(obs)
    with th.no_grad():
        dist = pol.get_distribution(obs_t, action_masks=eff_mask)
        a_eff = int(dist.get_actions(deterministic=True).cpu().numpy().reshape(-1)[0])
        dist.apply_masking(base_mask)
        a_base = int(dist.get_actions(deterministic=True).cpu().numpy().reshape(-1)[0])
    return a_base, a_eff


class Tracker:
    """Per-game AF counters on AF's own trajectory (plan section 3): removed, changed, step_asides, dead_ends,
    prior_sales, a log of every changed decision and of every prior sale, and `invariant_violations` (a changed
    decision whose baseline choice was not a removed entry: impossible by construction, counted, never asserted in a
    panel). Visits follow `shop_search_rule.VisitCounter`: a visit starts when the phase enters `shop` or
    `pack_opening` from outside those phases and survives shop -> pack_opening -> shop. `reset()` at every game."""

    COLUMNS = ("removed", "changed", "step_asides", "dead_ends", "prior_sales", "invariant_violations")

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.counts = {k: 0 for k in self.COLUMNS}
        self.changes: list[dict] = []
        self.sales: list[dict] = []
        self.visit, self._last_phase = 0, None
        self._visit_sales: list[dict] = []           # joker sales in the current visit, not yet counted

    def observe(self, phase: str) -> None:
        if phase in PHASES and self._last_phase not in PHASES:
            self.visit += 1
            self._visit_sales = []
        self._last_phase = phase

    def note_sale(self, seed: int, step: int, raw: dict[str, Any], fa) -> None:
        """A SellJoker taken in a shop phase (any ante): kept for the prior-sales count of a later changed decision."""
        jokers = raw.get("jokers") or []
        e = fa.entity_target
        key = card_key(jokers[e]) if e is not None and e < len(jokers) else ""
        offers = [card_key(c) for c in raw.get("shop_cards") or []] + [card_key(c) for c in raw.get("pack_cards") or []]
        self._visit_sales.append({"seed": seed, "step": step, "visit": self.visit, "sold": key, "n_jokers": len(jokers),
                                  "offers": " ".join(offers)})

    def decided(self, d: Decision, seed: int, step: int, phase: str, raw: dict[str, Any] | None, table,
                a_base: int | None = None, a_eff: int | None = None) -> None:
        """Count one decision; `a_base` / `a_eff` only when `d.status == REMOVED` (the pair from `greedy_pair`)."""
        if d.status == STEP_ASIDE:
            self.counts["step_asides"] += 1
        elif d.status == DEAD_END:
            self.counts["dead_ends"] += 1
        if d.status != REMOVED:
            return
        self.counts["removed"] += 1
        if a_base is None or a_eff is None or a_base == a_eff:
            return
        self.counts["changed"] += 1
        if a_base not in d.removed:
            self.counts["invariant_violations"] += 1
        desc = lambda i: (int(table[i].action_type), target_key(raw, table[i]))  # noqa: E731
        self.changes.append({"seed": seed, "step": step, "visit": self.visit, "phase": phase,
                             "ante": int(raw["round_resets"]["ante"]), "dollars": int(raw.get("dollars", 0)),
                             "base_action": a_base, "base_type": desc(a_base)[0], "base_key": desc(a_base)[1],
                             "af_action": a_eff, "af_type": desc(a_eff)[0], "af_key": desc(a_eff)[1],
                             "removed": " ".join(f"{i}:{desc(i)[1]}" for i in d.removed)})
        for s in self._visit_sales:                  # each earlier sale of this visit counted once
            self.counts["prior_sales"] += 1
            self.sales.append({**s, "changed_step": step})
        self._visit_sales = []

    def row_fields(self) -> dict[str, int]:
        return {f"af_{k}": v for k, v in self.counts.items()}
