"""shop14 rule OH: the owner's shop habits as a test-time rule at shop exit (notes/decisions/rust_port/shop14_plan.md
sections 2 and 8; owner_questions.md Round 15, decided by recommendation; Sol plan r1 should-fixes S3-S8).

**When.** In a `shop` phase, every ante, when the agent's greedy choice is NextRound. OH plays its steps, then AO fires
(arms with AO), then NextRound is re-resolved from the final table with no new policy call. OH never blocks or replaces
an agent action, never opens a pack, never rerolls.

**Skip M.** Bootstraps is on the board and is its only Mult source (AO's +Mult / xMult classes of the key): OH does
nothing in that shop (`oh_skip_bootstraps`).

**Step 1, xMult (parts b, c).** Shop-row offers whose key is in `XMULT` (Round 15 Q2), left to right; the first one OH
can take is taken, at most one per exit:
- BuyCard for it legal in the base mask: buy it.
- Else, joker slots full and the offer not Negative: the sale candidates are the board jokers whose SellJoker is legal
  in the base mask, minus listed xMult jokers, eternal jokers, the J-guarded joker (the board's only +Mult / xMult
  joker by AO's table classes; editions not counted; copiers are not sources), Negative-edition jokers (selling one
  frees no slot) and Credit Card. None left: `oh_skip_guard`, next offer. The money check comes before any sale:
  spendable dollars (dollars - bankrupt_at) + the sold joker's sell value >= the offer's cost, else `oh_skip_money`.
  The joker sold: a decaying joker first, lowest remaining-life fraction (`DECAYING`), tie leftmost; else the smallest
  `Valuation.remove` (shop C's weakest joker: Valuation(snap, seed = deal x 100 + shop visit index, stage 1, 32 sampled
  hands), tie leftmost), with the live state and every generator asserted unchanged around the valuation
  (`rust_scripted_shop.isolation_state`). After the sale the table and base mask are re-read, the offer re-resolved by
  sort_id and its BuyCard asserted legal (a refusal raises: no half swaps, shop06).
- Else (slots free or a Negative offer, but BuyCard illegal): unaffordable, `oh_skip_money`.

**Step 2, Planets (part a).** Independent of any xMult offer (S7). Every shop-row Planet whose hand type is
`HandLevels.most_played()`, left to right by sort_id: consumable slots full -> `oh_skip_slots`; cost above the
spendable dollars -> `oh_skip_money`; else BuyCard (asserted legal in the base mask), then UseConsumable on it by
sort_id (asserted legal). BuyAndUse (type 22) is never used; the log records whether it was legal (`bau_legal`).

**Executor** as AO's (`joker_order_rule.fire`): steps under `RunWrapper.scripted`, the inner step cap raised by one per
step, entries matched by sort_id on the base mask `rw.env.action_masks()`, no step may end the episode. Every step is
logged (`LOG_COLUMNS`) with the number of blind rows completed so far (`blinds_done`, from the BlindRecorder in the
wrapper stack; -1 without one): validity's prefix boundary (plan section 8, S3).
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from fractions import Fraction
from typing import Any, Callable

import joker_order_rule as jor

VERSION = 1
PHASE = "shop"
NEXT_ROUND, BUY, SELL_JOKER, USE, BUY_AND_USE = 6, 8, 9, 11, 22
BOOTSTRAPS, CREDIT_CARD = "j_bootstraps", "j_credit_card"

# Round 15 Q2 (frozen): xMult above x1 at purchase on a plain deck (19), and scaling from x1 by ordinary play (4)
XMULT = ("j_cavendish", "j_card_sharp", "j_duo", "j_trio", "j_family", "j_order", "j_tribe", "j_seeing_double",
         "j_flower_pot", "j_blackboard", "j_acrobat", "j_loyalty_card", "j_ramen", "j_photograph", "j_baron",
         "j_ancient", "j_idol", "j_bloodstone", "j_baseball",
         "j_constellation", "j_obelisk", "j_campfire", "j_hit_the_road")
# Round 15 Q4 / S5: decaying jokers, (ability path of the current value, the starting value): remaining-life fraction
DECAYING = {"j_popcorn": ("mult", 20), "j_ice_cream": ("extra.chips", 100), "j_turtle_bean": ("extra.h_size", 5),
            "j_selzer": ("extra", 10)}
SKIPS = ("bootstraps", "slots", "money", "guard")
KINDS = ("buy_xmult", "sell", "buy_planet", "use_planet")


# ----------------------------------------------------------------------------------------------- pure helpers
def key_of(c: dict) -> str:
    return str(c.get("center") or "")


def is_negative(c: dict) -> bool:
    e = c.get("edition")
    return bool(isinstance(e, dict) and (e.get("type") == "negative" or e.get("negative")))


def is_eternal(c: dict) -> bool:
    return bool((c.get("stickers") or {}).get("eternal", False))


def cost_of(c: dict) -> int:
    return int((c.get("costs") or {}).get("cost", 0) or 0)


def sell_value(c: dict) -> int:
    return int((c.get("costs") or {}).get("sell_cost", 0) or 0)


def mult_source(key: str) -> bool:
    """AO's table classes (+Mult, xMult; Bootstraps is +Mult there); copiers and every other key are not sources."""
    spec = jor.VALUES.get(key)
    return spec is not None and spec[0] in ("plus", "x", "both")


def sources(jokers: list[dict]) -> list[int]:
    return [i for i, c in enumerate(jokers) if mult_source(key_of(c))]


def skip_m(jokers: list[dict]) -> bool:
    """M: Bootstraps on the board and the board's only Mult source."""
    s = sources(jokers)
    return bool(s) and all(key_of(jokers[i]) == BOOTSTRAPS for i in s)


def guarded(jokers: list[dict]) -> set[int]:
    """J: the board's only +Mult / xMult joker (by index), empty when there are none or several."""
    s = sources(jokers)
    return set(s) if len(s) == 1 else set()


def remaining_fraction(c: dict) -> Fraction:
    """A decaying joker's current value over its starting value (DECAYING)."""
    path, start = DECAYING[key_of(c)]
    v: Any = c.get("ability") or {}
    for p in path.split("."):
        v = v[p]
    return jor.num(v) / start


def candidates(jokers: list[dict], sellable: set[int]) -> list[int]:
    """Sale candidates after the S5 filter: SellJoker legal, not a listed xMult joker, not eternal, not J-guarded, not
    Negative, not Credit Card."""
    g = guarded(jokers)
    return [i for i, c in enumerate(jokers) if i in sellable and key_of(c) not in XMULT and not is_eternal(c)
            and i not in g and not is_negative(c) and key_of(c) != CREDIT_CARD]


def choose_sale(jokers: list[dict], cands: list[int], remove: Callable[[int], float]) -> tuple[int, str]:
    """(index, how): the decaying candidate with the lowest remaining-life fraction (tie leftmost), else the candidate
    with the smallest `remove(i)` (tie leftmost)."""
    dec = [i for i in cands if key_of(jokers[i]) in DECAYING]
    if dec:
        return min(dec, key=lambda i: (remaining_fraction(jokers[i]), i)), "decaying"
    return min(cands, key=lambda i: (remove(i), i)), "remove"


def planet_hand_type(card) -> str:
    """The hand type of a shop-row Planet (an RsCard of `ShopSnapshot.raw`)."""
    return str(((getattr(card, "ability", None) or {}).get("consumeable") or {}).get("hand_type", ""))


# ----------------------------------------------------------------------------------------------- config
def list_digest() -> str:
    return hashlib.sha256(json.dumps({"xmult": list(XMULT), "decaying": {k: list(v) for k, v in DECAYING.items()}},
                                     sort_keys=True).encode()).hexdigest()


def config() -> dict[str, Any]:
    return {"version": VERSION, "phase": PHASE, "when": "agent NextRound in a shop, every ante; then AO; then NextRound",
            "xmult": list(XMULT), "decaying": {k: {"value": p, "start": s} for k, (p, s) in DECAYING.items()},
            "lists_sha256": list_digest(), "mult_sources": "joker_order_rule.VALUES classes plus/x/both",
            "ao_values_sha256": jor.table_digest(),
            "skip_m": "Bootstraps on board and every Mult source is Bootstraps",
            "guard_j": "the only Mult source on the board is never sold; editions not counted; copiers not sources",
            "sale_filter": ["SellJoker legal", "not listed xMult", "not eternal", "not guard J", "not Negative",
                            "not j_credit_card"],
            "sale_rank": ["decaying: remaining-life fraction min, tie leftmost",
                          "else Valuation.remove min (seed deal*100+visit, stage 1, 32 hands), tie leftmost"],
            "money": "spendable_dollars + sell_cost >= cost, checked before the sale; no reserve",
            "xmult_buys_per_exit": 1, "xmult_pick": "leftmost takeable",
            "planets": "every shop-row Planet of most_played(), BuyCard then UseConsumable; slots full skip",
            "buy_and_use": "never", "cap": "inner _max_steps + 1 per OH step", "match": "sort_id on the base mask",
            "skips": list(SKIPS), "owner": "Round 15 (decided by recommendation), plan section 8 (Sol r1)"}


# ----------------------------------------------------------------------------------------------- the executor
LOG_COLUMNS = ("seed", "ante", "visit", "step", "kind", "key", "cost", "dollars_before", "dollars_after", "sold_key",
               "how", "bau_legal", "blinds_done", "state_hash")


@dataclass
class Firing:
    skip: str = ""                     # "bootstraps" when skip M applied
    skips: dict[str, int] = field(default_factory=lambda: {k: 0 for k in SKIPS})
    steps: int = 0
    xmult_buys: int = 0
    sells: int = 0
    planet_buys: int = 0
    planet_uses: int = 0
    log: list = field(default_factory=list)
    trace: list = field(default_factory=list)   # (action index, state hash after) per step

    @property
    def changed(self) -> bool:
        return self.steps > 0


def blinds_done(env) -> int:
    """Completed blind rows of the BlindRecorder in the wrapper stack (-1 when there is none, e.g. unit tests)."""
    e = env
    while e is not None:
        if type(e).__name__ == "BlindRecorder":
            return len(e.blinds)
        e = getattr(e, "env", None)
    return -1


def fire(env, rw, seed: int, step: int, visit: int, on_step: Callable | None = None) -> Firing:
    """One firing at an agent NextRound in a shop (the caller checks phase and choice). `on_step(snap, fa)` is called
    before every OH step with the step's pre-state snapshot and table entry (event stream, visit stats)."""
    import numpy as np

    import rust_shop_state as rs3
    rec = Firing()
    inner = rw.env._inner                                            # noqa: SLF001

    def now():
        snap = rs3.snapshot_of(rw.cache)
        return snap, rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)

    def entry(table, t: int, target: int) -> int | None:
        idx = [k for k, fa in enumerate(table) if int(fa.action_type) == t and fa.entity_target == target]
        assert len(idx) <= 1, f"OH: several {t}:{target} entries (seed {seed}, step {step})"
        return idx[0] if idx else None

    def play(snap, table, a: int, kind: str, key: str, cost: int, sold: str = "", how: str = "", bau: str = ""):
        before = int(snap.raw.get("dollars", 0))
        done = blinds_done(env)
        if on_step is not None:
            on_step(snap, table[a])
        inner._max_steps += 1                                        # noqa: SLF001
        _, _, term, trunc, info = env.step(a)
        assert not (term or trunc), f"OH: a rule step ended the episode (seed {seed}, step {step}, {info})"
        h = rw.cache.game.state_hash()
        after = int(rs3.snapshot_of(rw.cache).raw.get("dollars", 0))
        rec.steps += 1
        rec.trace.append((a, h))
        rec.log.append({"seed": seed, "ante": int(snap.d["round_resets"]["ante"]), "visit": visit,
                        "step": step + rec.steps - 1, "kind": kind, "key": key, "cost": cost, "dollars_before": before,
                        "dollars_after": after, "sold_key": sold, "how": how, "bau_legal": bau, "blinds_done": done,
                        "state_hash": h})

    prev = rw.scripted
    rw.scripted = True
    try:
        snap, table, base = now()
        jokers = list(snap.d["areas"]["jokers"])
        if skip_m(jokers):
            rec.skip = "bootstraps"
            rec.skips["bootstraps"] += 1
            return rec
        # ---- step 1: xMult
        for k, c in enumerate(snap.d["areas"]["shop_jokers"]):
            if key_of(c) not in XMULT:
                continue
            key, cost, sid = key_of(c), cost_of(c), int(c["sort_id"])
            b = entry(table, BUY, k)
            if b is not None and base[b]:
                play(snap, table, b, "buy_xmult", key, cost)
                rec.xmult_buys += 1
                break
            slots = int(snap.d["game"].get("joker_slots", 5))
            if len(jokers) < slots or is_negative(c):
                rec.skips["money"] += 1
                continue
            sellable = {i for i in range(len(jokers)) if (e := entry(table, SELL_JOKER, i)) is not None and base[e]}
            cands = candidates(jokers, sellable)
            if not cands:
                rec.skips["guard"] += 1
                continue
            spend = rs3.spendable_dollars(snap.raw)
            if spend + max(sell_value(jokers[i]) for i in cands) < cost:   # no candidate's sale could pay for it
                rec.skips["money"] += 1
                continue
            i, how = choose_sale(jokers, cands, _remover(rw, snap, seed, visit))
            if spend + sell_value(jokers[i]) < cost:
                rec.skips["money"] += 1
                continue
            sold = key_of(jokers[i])
            play(snap, table, entry(table, SELL_JOKER, i), "sell", sold, -sell_value(jokers[i]), sold=sold, how=how)
            rec.sells += 1
            snap, table, base = now()
            k2 = rs3.find(snap.d["areas"]["shop_jokers"], sid)
            assert k2 is not None, f"OH: the offer {key} left the shop after the sale (seed {seed}, step {step})"
            b = entry(table, BUY, k2)
            assert b is not None and base[b], f"OH: buy of {key} refused after selling {sold} (seed {seed}, step {step})"
            play(snap, table, b, "buy_xmult", key, cost, sold=sold, how=how)
            rec.xmult_buys += 1
            break
        # ---- step 2: Planets of the most-played hand type
        snap, table, base = now()
        ht = snap.raw["hand_levels"].most_played()
        sids = [int(c.sort_id) for c in snap.raw.get("shop_cards") or []
                if str((c.ability or {}).get("set", "")) == "Planet" and planet_hand_type(c) == ht]
        for sid in sids:
            snap, table, base = now()
            k = rs3.find(snap.d["areas"]["shop_jokers"], sid)
            assert k is not None, f"OH: planet {sid} left the shop (seed {seed}, step {step})"
            c = snap.d["areas"]["shop_jokers"][k]
            key, cost = key_of(c), cost_of(c)
            if len(snap.d["areas"]["consumables"]) >= int(snap.d["game"].get("consumable_slots", 2)):
                rec.skips["slots"] += 1
                continue
            if cost > 0 and cost > rs3.spendable_dollars(snap.raw):
                rec.skips["money"] += 1
                continue
            b = entry(table, BUY, k)
            assert b is not None and base[b], f"OH: planet {key} buy not legal (seed {seed}, step {step})"
            bu = entry(table, BUY_AND_USE, k)
            play(snap, table, b, "buy_planet", key, cost, bau="" if bu is None else str(int(base[bu])))
            rec.planet_buys += 1
            snap, table, base = now()
            j = rs3.find(snap.d["areas"]["consumables"], sid)
            assert j is not None, f"OH: bought planet {key} not among the consumables (seed {seed}, step {step})"
            u = [x for x, fa in enumerate(table) if int(fa.action_type) == USE and fa.entity_target == j and base[x]]
            assert len(u) == 1, f"OH: {len(u)} legal UseConsumable entries for {key} (seed {seed}, step {step})"
            play(snap, table, u[0], "use_planet", key, 0)
            rec.planet_uses += 1
    finally:
        rw.scripted = prev
    return rec


def _remover(rw, snap, seed: int, visit: int) -> Callable[[int], float]:
    """Valuation.remove on this shop's snapshot, built lazily (only when no decaying candidate), isolation asserted."""
    memo: dict[str, Any] = {}

    def remove(i: int) -> float:
        import rust_scripted_shop as rss
        if "val" not in memo:
            iso = rss.isolation_state(rw)
            memo["iso"] = iso
            memo["val"] = rss.Valuation(snap, seed=seed * 100 + visit, stage=1)
        v = memo["val"].remove(i)
        assert rss.isolation_state(rw) == memo["iso"], f"OH: the valuation changed the game or a generator (seed {seed})"
        return v
    return remove


def next_round_index(table, mask) -> int:
    idx = [k for k, fa in enumerate(table) if int(fa.action_type) == NEXT_ROUND]
    assert len(idx) == 1 and mask[idx[0]], "OH: NextRound missing or masked after the rule steps"
    return idx[0]


class Tracker:
    """Per-game OH counters and the step log (`log`); `reset()` at every game."""

    COLUMNS = ("firings", "changed_firings", "xmult_buys", "sells", "planet_buys", "planet_uses",
               *(f"skip_{s}" for s in SKIPS), "steps")

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self.counts = {k: 0 for k in self.COLUMNS}
        self.log: list[dict] = []

    def add(self, rec: Firing) -> None:
        c = self.counts
        c["firings"] += 1
        c["changed_firings"] += int(rec.changed)
        for k in ("xmult_buys", "sells", "planet_buys", "planet_uses", "steps"):
            c[k] += getattr(rec, k)
        for s in SKIPS:
            c[f"skip_{s}"] += rec.skips[s]
        self.log += [{k: r.get(k, "") for k in LOG_COLUMNS} for r in rec.log]

    def row_fields(self) -> dict[str, int]:
        return {f"oh_{k}": v for k, v in self.counts.items()}
