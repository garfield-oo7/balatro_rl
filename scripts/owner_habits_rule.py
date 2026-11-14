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

**shop15 variants** (`fire(..., variant=...)`, `config(variant)`; shop15_plan.md section 2, owner_questions.md Round
16, Sol plan r1 S3/S5). `variant=True` is shop14's OH, unchanged (code path, counters, `config()` byte for byte).
The other variants are OH's executor with parts switched off (`VARIANTS`); skip M applies to every variant:
- "P": step 2 (Planets) only.
- "X": step 1 without the sale: the leftmost listed offer whose BuyCard is legal in the base mask is bought, at most
  one per exit. An offer it cannot buy: with joker slots free or a Negative offer, `oh_skip_money` as in OH; with the
  slots full, nothing is counted and the scan moves on (no sale in X).
- "F": as X, over the listed offers that fit (below). Each listed offer examined before the buy that does not fit
  counts one `fit_rejects` (offers right of the bought one are not examined).
- "FS": fitting offers with shop14's sale step unchanged (filter, decaying first, else min Valuation.remove, guards J
  and M, money check, no half swaps); no Planets. `j_excluded` counts, per sale attempt (each fitting offer that
  reaches the candidate filter), the board jokers the filter removes only because of guard J.
`fit_rejects` and `j_excluded` are row fields of the new variants only.

**Fit (Round 16 Q2).** A hand-type joker (`HAND_TRIGGER`: Duo Pair, Trio Three of a Kind, Family Four of a Kind,
Order Straight, Tribe Flush) fits when `HandLevels.most_played()` contains its trigger hand (`CONTAINS`). Its trigger
is read off the offer through `rust_shop_state.ability_of` (centers.json `config.type`; the engine's Ability omits it)
and must equal `HAND_TRIGGER` (a missing or different type raises). `CONTAINS` is a representative-hand table: for
each hand type, the trigger hands whose joker fires on one example hand of that type (default flags, no other joker),
generated from the engine and pinned in tests/test_shop15.py. High Card (nothing played yet) contains none. Every
other listed key fits.

**shop16 variant "O"** (shop16_plan.md sections 2 and 8; owner_questions.md Round 17; Sol plan r1 S3/S5): FS's parts
(xMult on, sale on, Planets off) with the owner-fit filter (`owner_fits`): shop15's `fits` first (a hand-type joker that
does not fit counts one `fit_rejects`), then `j_flower_pot` never fits and `j_baron` fits iff the run's playing cards
number fewer than 52 or at least 5 of them are Kings; every other listed key fits. The playing cards (`deck_count`) are
the snapshot's deck, hand, discard and play areas plus `sim.pending_deck_bottom` (the engine's `playing_card_count`;
unbought shop and pack offers excluded); a King is a card whose `base.id` is 13 and whose center is not `m_stone`
(engine `Card::get_id` is None for a Stone card unless vampired, a flag Vampire sets and clears inside scoring and the
snapshot never carries). `XMULT` is unchanged, so a held Flower Pot or Baron stays protected from sale. O-only
counters (`O_COUNTERS`): `owner_rejects` (listed offers examined before the buy that fit under shop15's rule but not
under O) and `pending_nonempty` (firings whose snapshot had a non-empty `sim.pending_deck_bottom`, expected 0). Every
owner test (each Flower Pot or Baron offer examined) is one row of the O-only owner log (`OWNER_LOG_COLUMNS`: seed,
visit, the current step, key, blinds_done, the deck count and the outcome), never a step-log row, so rule steps = step
log rows still holds. Variants True, P, X, F and FS keep their configs, counters and row fields byte for byte.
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

# shop15 (Round 16): the variants' parts; True is shop14's OH
VARIANTS = {True: {"xmult": True, "sale": True, "planets": True, "fit": False},
            "P": {"xmult": False, "sale": False, "planets": True, "fit": False},
            "X": {"xmult": True, "sale": False, "planets": False, "fit": False},
            "F": {"xmult": True, "sale": False, "planets": False, "fit": True},
            "FS": {"xmult": True, "sale": True, "planets": False, "fit": True},
            "O": {"xmult": True, "sale": True, "planets": False, "fit": "owner"}}     # shop16
VARIANT_COUNTERS = ("fit_rejects", "j_excluded")
# shop16 variant O only (never appended to VARIANT_COUNTERS: P/X/F/FS rows unchanged)
O_COUNTERS = ("owner_rejects", "pending_nonempty")
FLOWER_POT, BARON = "j_flower_pot", "j_baron"
OWNER_NEVER = (FLOWER_POT,)
BARON_MAX_DECK, BARON_MIN_KINGS = 52, 5          # Baron fits iff cards < 52 or Kings >= 5 (Round 17 Q1/Q2)
PLAYING_AREAS = ("deck", "hand", "discard", "play")   # snapshot names of the engine's AreaId::PLAYING
KING_ID, STONE = 13, "m_stone"
OWNER_LOG_COLUMNS = ("seed", "ante", "visit", "step", "key", "owner_fit", "deck_cards", "kings", "pending",
                     "blinds_done")
# centers.json config.type of the hand-type xMult jokers (pinned against centers.json in tests/test_shop15.py)
HAND_TRIGGER = {"j_duo": "Pair", "j_trio": "Three of a Kind", "j_family": "Four of a Kind", "j_order": "Straight",
                "j_tribe": "Flush"}
# hand type -> the trigger hands it contains (engine-generated on one example hand per type; tests/test_shop15.py)
CONTAINS = {
    "High Card": (),
    "Pair": ("Pair",),
    "Two Pair": ("Pair",),
    "Three of a Kind": ("Pair", "Three of a Kind"),
    "Straight": ("Straight",),
    "Flush": ("Flush",),
    "Full House": ("Pair", "Three of a Kind"),
    "Four of a Kind": ("Pair", "Three of a Kind", "Four of a Kind"),
    "Straight Flush": ("Straight", "Flush"),
    "Five of a Kind": ("Pair", "Three of a Kind", "Four of a Kind"),
    "Flush House": ("Pair", "Three of a Kind", "Flush"),
    "Flush Five": ("Pair", "Three of a Kind", "Four of a Kind", "Flush"),
}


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


# ----------------------------------------------------------------------------------------------- shop15 variants
def parts(variant) -> dict[str, bool]:
    """The parts on / off of a variant (`VARIANTS`); an unknown variant raises."""
    for k, v in VARIANTS.items():
        if variant is k or (isinstance(variant, str) and variant == k):
            return v
    raise ValueError(f"OH: unknown variant {variant!r}")


def trigger_of(c: dict) -> str:
    """The trigger hand of a hand-type xMult offer (a snapshot card dict): centers.json `config.type` through
    `rust_shop_state.ability_of`; it must equal `HAND_TRIGGER` (a missing or different type raises)."""
    import rust_shop_state as rs3
    key = key_of(c)
    t = str(rs3.ability_of(c).get("type") or "")
    if not t or t != HAND_TRIGGER[key]:
        raise ValueError(f"OH fit: {key} trigger type {t!r} is not {HAND_TRIGGER[key]!r}")
    return t


def fits(c: dict, most_played: str) -> bool:
    """Round 16 Q2: a hand-type joker fits when `most_played` contains its trigger hand; every other key fits."""
    if key_of(c) not in HAND_TRIGGER:
        return True
    return trigger_of(c) in CONTAINS[most_played]


def deck_count(d: dict) -> tuple[int, int, int]:
    """(playing cards, Kings, cards in sim.pending_deck_bottom) of a snapshot dict `d` (`Game.to_dict()`): the deck,
    hand, discard and play areas plus `sim.pending_deck_bottom`, each card once (sort ids asserted distinct). A King:
    `base.id` 13 and not a Stone card."""
    pending = list((d.get("sim") or {})["pending_deck_bottom"])
    cards = [c for a in PLAYING_AREAS for c in d["areas"][a]] + pending
    sids = [int(c["sort_id"]) for c in cards]
    assert len(set(sids)) == len(sids), "OH O: a playing card counted twice"
    kings = sum(1 for c in cards if c.get("base") and int(c["base"]["id"]) == KING_ID and c.get("center") != STONE)
    return len(cards), kings, len(pending)


def baron_fits(cards: int, kings: int) -> bool:
    return cards < BARON_MAX_DECK or kings >= BARON_MIN_KINGS


def owner_fits(c: dict, most_played: str, d: dict) -> bool:
    """Round 17 Q1: shop15's `fits`, then Flower Pot never, Baron iff `baron_fits` on the snapshot `d`."""
    if not fits(c, most_played):
        return False
    key = key_of(c)
    if key in OWNER_NEVER:
        return False
    if key == BARON:
        return baron_fits(*deck_count(d)[:2])
    return True


def guard_excluded(jokers: list[dict], sellable: set[int]) -> int:
    """Board jokers the sale filter removes only because of guard J (they pass every other filter)."""
    g = guarded(jokers)
    return sum(1 for i, c in enumerate(jokers) if i in g and i in sellable and key_of(c) not in XMULT
               and not is_eternal(c) and not is_negative(c) and key_of(c) != CREDIT_CARD)


# ----------------------------------------------------------------------------------------------- config
def list_digest() -> str:
    return hashlib.sha256(json.dumps({"xmult": list(XMULT), "decaying": {k: list(v) for k, v in DECAYING.items()}},
                                     sort_keys=True).encode()).hexdigest()


def config(variant=True) -> dict[str, Any]:
    """OH's configuration; for a shop15 variant (not True) OH's plus a `variant` block."""
    if variant is not True:
        return {**config(), "variant": variant_config(variant)}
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


def variant_config(variant) -> dict[str, Any]:
    """The `variant` block of a shop15 variant's config (parts, fit rule, containment table, counters)."""
    p = parts(variant)
    if variant is True:
        raise ValueError("OH: True has no variant block (config() is shop14's)")
    out = _variant_block(variant, p)
    if p["fit"] == "owner":                                            # shop16 O: the owner-fit filter on top
        out.update(owner_fit={"never": list(OWNER_NEVER),
                              "baron": f"{BARON} fits iff playing cards < {BARON_MAX_DECK} or Kings >= {BARON_MIN_KINGS}",
                              "playing_cards": [*PLAYING_AREAS, "sim.pending_deck_bottom"],
                              "king": f"base.id == {KING_ID} and center != {STONE}",
                              "other_keys": "shop15 fit rule", "mime": "not a condition"},
                   counters=[*VARIANT_COUNTERS, *O_COUNTERS], owner_log=list(OWNER_LOG_COLUMNS),
                   owner="Round 17 (decided by recommendation), shop16_plan.md sections 2 and 8, Sol plan r1")
    return out


def _variant_block(variant, p: dict) -> dict[str, Any]:
    return {"name": variant, **p,
            "xmult_pick": ("leftmost listed offer " + ("that fits " if p["fit"] else "")
                           + ("whose BuyCard is legal, else sale to make room as OH" if p["sale"]
                              else "whose BuyCard is legal in the base mask; no sale")) if p["xmult"] else "off",
            "unbuyable": ("slots free or Negative offer: skip_money; slots full: not counted" if p["xmult"] and not p["sale"]
                          else "as OH" if p["xmult"] else "n/a"),
            "fit_rule": ("hand-type joker (HAND_TRIGGER, trigger = centers.json config.type) fits iff "
                         "HandLevels.most_played() contains its trigger (CONTAINS); every other listed key fits")
            if p["fit"] else "none",
            "hand_trigger": dict(HAND_TRIGGER), "contains": {k: list(v) for k, v in CONTAINS.items()},
            "counters": list(VARIANT_COUNTERS), "skip_m": "every variant",
            "owner": "Round 16 (decided by recommendation), shop15_plan.md section 2, Sol plan r1"}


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
    fit_rejects: int = 0                # shop15 F / FS: listed offers examined that do not fit
    j_excluded: int = 0                 # shop15 FS: candidates removed only by guard J, per sale attempt
    owner_rejects: int = 0              # shop16 O: listed offers fitting shop15's rule but not O's
    pending_nonempty: int = 0           # shop16 O: 1 when the firing's snapshot had sim.pending_deck_bottom cards
    owner_log: list = field(default_factory=list)   # shop16 O: one row per owner test (OWNER_LOG_COLUMNS), no step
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


def fire(env, rw, seed: int, step: int, visit: int, on_step: Callable | None = None, variant=True) -> Firing:
    """One firing at an agent NextRound in a shop (the caller checks phase and choice). `on_step(snap, fa)` is called
    before every OH step with the step's pre-state snapshot and table entry (event stream, visit stats). `variant`:
    True (shop14's OH) or a shop15 variant (`VARIANTS`)."""
    import numpy as np

    import rust_shop_state as rs3
    v = parts(variant)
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
        # ---- step 1: xMult (shop15: off in P; fit filter in F / FS)
        most = snap.raw["hand_levels"].most_played() if v["fit"] else None
        owner = v["fit"] == "owner"                                    # shop16 O
        if owner and v["xmult"]:
            rec.pending_nonempty = int(bool(snap.d["sim"]["pending_deck_bottom"]))
        for k, c in enumerate(snap.d["areas"]["shop_jokers"] if v["xmult"] else []):
            if key_of(c) not in XMULT:
                continue
            if v["fit"] and not fits(c, most):
                rec.fit_rejects += 1
                continue
            if owner and key_of(c) in (*OWNER_NEVER, BARON):        # shop16 O: the owner test, logged, no step
                n, kings, pend = deck_count(snap.d)
                ok = owner_fits(c, most, snap.d)
                rec.owner_log.append({"seed": seed, "ante": int(snap.d["round_resets"]["ante"]), "visit": visit,
                                      "step": step + rec.steps, "key": key_of(c), "owner_fit": int(ok),
                                      "deck_cards": n, "kings": kings, "pending": pend, "blinds_done": blinds_done(env)})
                if not ok:
                    rec.owner_rejects += 1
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
            if not v["sale"]:                                          # shop15 X / F: no sale, slots full not counted
                continue
            sellable = {i for i in range(len(jokers)) if (e := entry(table, SELL_JOKER, i)) is not None and base[e]}
            if variant is not True:
                rec.j_excluded += guard_excluded(jokers, sellable)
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
        if not v["planets"]:                                           # shop15 X / F / FS: no Planets
            return rec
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
    """Per-game OH counters and the step log (`log`); `reset()` at every game. A shop15 variant (`variant` not True)
    adds `VARIANT_COUNTERS` (`columns_of`)."""

    COLUMNS = ("firings", "changed_firings", "xmult_buys", "sells", "planet_buys", "planet_uses",
               *(f"skip_{s}" for s in SKIPS), "steps")

    @classmethod
    def columns_of(cls, variant=True) -> tuple[str, ...]:
        if variant is True:
            return cls.COLUMNS
        extra = O_COUNTERS if parts(variant)["fit"] == "owner" else ()
        return (*cls.COLUMNS, *VARIANT_COUNTERS, *extra)

    def __init__(self, variant=True) -> None:
        parts(variant)
        self.variant = variant
        self.reset()

    def reset(self) -> None:
        self.counts = {k: 0 for k in self.columns_of(self.variant)}
        self.log: list[dict] = []
        self.owner_log: list[dict] = []          # shop16 O only (emitted by play_seed for variant O alone)

    def add(self, rec: Firing) -> None:
        c = self.counts
        c["firings"] += 1
        c["changed_firings"] += int(rec.changed)
        for k in ("xmult_buys", "sells", "planet_buys", "planet_uses", "steps"):
            c[k] += getattr(rec, k)
        for s in SKIPS:
            c[f"skip_{s}"] += rec.skips[s]
        if self.variant is not True:
            for k in self.columns_of(self.variant)[len(self.COLUMNS):]:
                c[k] += getattr(rec, k)
        self.log += [{k: r.get(k, "") for k in LOG_COLUMNS} for r in rec.log]
        self.owner_log += [{k: r.get(k, "") for k in OWNER_LOG_COLUMNS} for r in rec.owner_log]

    def row_fields(self) -> dict[str, int]:
        return {f"oh_{k}": v for k, v in self.counts.items()}
