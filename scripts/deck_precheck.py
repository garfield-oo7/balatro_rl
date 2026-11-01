"""shop01 stage 0: are deck changes ever worth their price under shop C's own test? (notes/decisions/shop01_plan.md)

Plays ft01_s1@1M with shop C on pilot deals (offset 200000, never the panel) exactly as `scripted_shop.play_seed` does,
and at every shop decision, without acting on it, values every deck option on offer by C's before/after test: the
same 32 hands C would deal from the card pool (deck + hand + discard, `scripted_shop.Valuation`), each hand's best
structural combo scored with the held jokers, before and after the change; value = mean gain per hand / next boss
target, the units of C's joker value.

Options valued:
  - every Arcana and Standard pack in the shop: its contents are generated on a copy of the game state (this peeks at
    the real pack, which is acceptable only because this script never acts; C3 must value packs from the pool), and
    for Arcana packs the hand the pack would deal (the last cards of the deck, as jackdaw deals them) gives the Tarot
    targets. Pack value = best single pick / pack cost.
  - every Tarot for sale in the shop (value / its cost), targets from a hand dealt from the pool; the shop has no hand,
    so a targeting Tarot bought there could not be used before hand play (C3 v1 does not buy those; reported apart).
A Tarot's effect is jackdaw's own handler (`consumables.use_consumable`) run on copied cards and applied to the copied
pool with jackdaw's `_apply_consumable_result` on a scratch state. Targets: up to 4 candidates (highest-nominal k,
lowest-nominal k, two random k-subsets of the hand), the best is kept. Pool-size changes keep C's draws paired: a
destroyed card is skipped in each permutation; an added card is inserted at a random position of each permutation.
Not counted (score only, as stage 1 of C): Blue Seal's Planet, Gold cards' dollars, Lucky's $20, anything at round end.

The live game is never changed: every valuation runs inside `pure_score.score_guard` (all game-state keys including the
rng, plus the card id counter) when BALATRO_SCORE_GUARD=1, and the card id counter is restored after generating cards.

Usage:
    .balatro/bin/python scripts/deck_precheck.py --seeds 30 --workers 6 --out runs/shop01_precheck
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pure_score  # noqa: E402
import scripted_shop as ss  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MODEL = "runs/ft01_s1/ckpt/ppo_1000000_steps.zip"
PILOT_OFFSET = ss.PILOT["offset"]
N_CANDIDATES = 4


def _set(card) -> str:
    return ss._set(card)  # noqa: SLF001


class PoolValuation(ss.Valuation):
    """C's Valuation over a modified card pool with paired draws. `removed`: pool indices skipped in every draw;
    `added`: cards appended to the pool, each inserted at a random position of every permutation."""

    def __init__(self, raw, seed, pool, removed=(), added=(), insert_seed=0):
        super().__init__(raw, seed)
        n = len(self.cards)
        full = len(pool)
        assert full == n, "pool must be the copied pool of this state"
        self.cards = list(pool) + [ss._copy(c) for c in added]  # noqa: SLF001
        rng = np.random.default_rng(insert_seed)
        removed = set(removed)
        draws = []
        for d in self.draws:
            d = [i for i in d if i not in removed]
            for k in range(len(added)):
                pos = int(rng.integers(0, n + k + 1))
                if pos < len(d):
                    d.insert(pos, n + k)
            draws.append(np.array(d[:self.max_size]))
        self.draws = draws


def value_change(raw, seed, before: float, base: ss.Valuation, change) -> float:
    """Mean best-hand gain / boss target of the pool change `change(pool) -> (pool, removed, added)`."""
    pool = [ss._copy(c) for c in base.cards]  # noqa: SLF001 (fresh copies of C's copied pool)
    pool, removed, added = change(pool)
    v = PoolValuation(raw, seed, pool, removed, added, insert_seed=seed)
    jokers = list(raw.get("jokers") or [])
    after = v.board(jokers)
    return float(np.mean(after) - before) / max(1.0, base.target)


def tarot_change(tarot, target_idx: list[int], raw):
    """A change function applying `tarot` to pool cards `target_idx` through jackdaw's handler and applier."""
    from jackdaw.engine import consumables as cons
    from jackdaw.engine.game import _apply_consumable_result

    def change(pool):
        t = ss._copy(tarot)  # noqa: SLF001
        targets = [pool[i] for i in target_idx]
        scratch = {"deck": list(pool), "hand": [], "jokers": [], "consumables": [], "dollars": 0,
                   "consumable_usage": {}, "hand_levels": ss._copy(raw.get("hand_levels"))}  # noqa: SLF001
        ctx = cons.ConsumableContext(card=t, highlighted=targets, hand_cards=targets, jokers=[], consumables=[],
                                     playing_cards=scratch["deck"], rng=ss._copy(raw.get("rng")), game_state=scratch)  # noqa: SLF001
        res = cons.use_consumable(t, ctx)
        if res is None:
            raise ValueError("no deck effect")
        if res.create or res.add_to_deck or res.level_up or res.add_edition or res.dollars:
            raise ValueError("not a deck change")
        _apply_consumable_result(scratch, res, t)
        alive = {id(c) for c in scratch["deck"]}
        removed = [i for i, c in enumerate(pool) if id(c) not in alive]
        return pool, removed, []
    return change


def candidates(hand_idx: list[int], pool: list, k: int, rng) -> list[list[int]]:
    """Up to N_CANDIDATES target sets of size k from the hand's pool indices."""
    if k <= 0 or len(hand_idx) < k:
        return []
    nominal = lambda i: getattr(getattr(pool[i], "base", None), "nominal", 0) or 0  # noqa: E731
    by = sorted(hand_idx, key=nominal)
    out = [by[-k:], by[:k]]
    for _ in range(N_CANDIDATES - 2):
        out.append(sorted(rng.choice(hand_idx, size=k, replace=False).tolist()))
    seen, uniq = set(), []
    for c in out:
        if tuple(c) not in seen:
            seen.add(tuple(c))
            uniq.append(list(c))
    return uniq


def value_tarot(raw, seed, before, base, tarot, hand_idx, rng) -> dict:
    from jackdaw.env.action_space import get_consumable_target_info
    lo, hi, needs = get_consumable_target_info(tarot)
    key = str(tarot.center_key)
    if not needs:
        try:
            v = value_change(raw, seed, before, base, tarot_change(tarot, [], raw))
            return {"key": key, "value": v, "targets": 0}
        except Exception as e:  # noqa: BLE001
            return {"key": key, "value": None, "why": str(e)[:60]}
    best = None
    for tgt in candidates(hand_idx, base.cards, max(hi, lo, 1), rng):
        try:
            v = value_change(raw, seed, before, base, tarot_change(tarot, tgt, raw))
        except Exception as e:  # noqa: BLE001
            return {"key": key, "value": None, "why": str(e)[:60]}
        best = v if best is None else max(best, v)
    return {"key": key, "value": best, "targets": max(hi, lo, 1)}


def pack_contents(raw, booster):
    """(cards, choose, pack hand pool indices) of `booster` generated on a copy of the state (peeks; logging only)."""
    from jackdaw.engine import card as card_module
    from jackdaw.engine.packs import generate_pack_cards
    counter = card_module._sort_id_counter  # noqa: SLF001
    try:
        gs = ss._copy(raw)  # noqa: SLF001
        cards, choose = generate_pack_cards(booster.center_key, gs["rng"], gs["round_resets"]["ante"], gs)
    finally:
        card_module._sort_id_counter = counter  # noqa: SLF001
    n_deck = len(raw.get("deck", []))
    size = int(raw.get("hand_size", 8))
    hand_idx = list(range(max(0, n_deck - size), n_deck))   # jackdaw deals the pack hand from the end of the deck
    return cards, choose, hand_idx


def value_shop(raw, seed, visit: int) -> list[dict]:
    """Every deck option on offer at this shop decision."""
    vseed = seed * 100 + visit                       # C's own valuation seed for this visit (ShopController._valuation)
    base = ss.Valuation(raw, seed=vseed)
    jokers = list(raw.get("jokers") or [])
    before = float(np.mean(base.board(jokers)))
    rng = np.random.default_rng(seed * 1000 + visit)
    out = []
    ante = int(raw["round_resets"]["ante"])
    deal = sorted(rng.choice(len(base.cards), size=min(len(base.cards), int(raw.get("hand_size", 8))), replace=False).tolist())
    best_joker = None
    for c in raw.get("shop_cards") or []:
        if _set(c) == "Joker":
            pass
        elif _set(c) == "Tarot":
            r = value_tarot(raw, vseed, before, base, c, deal, rng)
            r.update(kind="shop_tarot", cost=int(c.cost), ante=ante)
            out.append(r)
    for b in raw.get("shop_boosters") or []:
        key = str(b.center_key)
        if not key.startswith(("p_arcana", "p_standard")):
            continue
        cards, choose, hand_idx = pack_contents(raw, b)
        picks = []
        for c in cards:
            if _set(c) in ("Tarot",):
                r = value_tarot(raw, vseed, before, base, c, hand_idx, rng)
            elif _set(c) in ("Default", "Enhanced"):
                try:
                    r = {"key": f"{getattr(c, 'center_key', '')}:{getattr(c, 'seal', None)}",
                         "value": value_change(raw, vseed, before, base, lambda p, c=c: (p, [], [c]))}
                except Exception as e:  # noqa: BLE001
                    r = {"key": str(getattr(c, "center_key", "")), "value": None, "why": str(e)[:60]}
            else:
                r = {"key": str(getattr(c, "center_key", "")), "value": None, "why": f"set {_set(c)}"}
            picks.append(r)
        vals = [p["value"] for p in picks if p["value"] is not None]
        out.append({"kind": "arcana_pack" if key.startswith("p_arcana") else "standard_pack", "key": key, "cost": int(b.cost),
                    "choose": choose, "ante": ante, "picks": picks, "value": max(vals) if vals else None})
    return out


def play(job):
    seed, guard = job
    from sb3_contrib import MaskablePPO
    from evaluate import make_env
    if guard:
        pure_score.set_guard(True)
    model = MaskablePPO.load(str(ROOT / MODEL), device="cpu")
    env = make_env(honest_menu=True, discard_menu=True, actions=640)      # prefix EVAL, pilot offset 200000
    ctrl = ss.ShopController("C")
    obs, info = env.reset(seed=seed)
    ctrl.start(seed)
    done, records, t0, t_val, steps = False, [], time.perf_counter(), 0.0, 0
    last_visit = -1
    while not done:
        raw, phase = env.raw_state, env._phase()  # noqa: SLF001
        ctrl.observe(raw, phase)
        mask, table = env.action_masks(), env.action_table
        if phase == "shop" and len(ctrl.visits) - 1 != last_visit:     # once per shop visit, on entry
            last_visit = len(ctrl.visits) - 1
            t1 = time.perf_counter()
            with pure_score.score_guard(raw) if guard else pure_score._nullcontext():  # noqa: SLF001
                opts = value_shop(raw, seed, last_visit)
            t_val += time.perf_counter() - t1
            records.append({"visit": last_visit, "ante": int(raw["round_resets"]["ante"]), "dollars": int(raw.get("dollars", 0)),
                            "best_joker_vpd": ctrl.visits[-1].best_vpd if ctrl.visits else None, "options": opts})
        decision = ctrl.act(raw, phase, mask, table)
        if decision is not None:
            a, rule = decision
        else:
            a, rule = int(model.predict(obs, action_masks=mask, deterministic=True)[0]), ""
        if a < len(table):
            ctrl.record_action(raw, phase, table[a], rule)
        obs, _, term, trunc, info = env.step(int(a))
        steps += 1
        done = term or trunc
    # best_vpd of a visit is known only after C decided; fill it from the finished visit stats
    for r in records:
        bv = ctrl.visits[r["visit"]].best_vpd
        r["best_joker_vpd"] = None if bv != bv else bv
    return {"seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "steps": steps, "seconds": time.perf_counter() - t0,
            "valuation_seconds": t_val, "shops": records}


def summarize(rows: list[dict]) -> dict:
    per_pack, per_card, shop_tarot = [], [], []
    for g in rows:
        for s in g["shops"]:
            for o in s["options"]:
                if o["kind"].endswith("pack") and o["value"] is not None:
                    per_pack.append((o["kind"], o["value"] / max(o["cost"], 1), s["ante"]))
                    for p in o["picks"]:
                        if p["value"] is not None:
                            per_card.append((p["key"], p["value"] / max(o["cost"], 1)))
                if o["kind"] == "shop_tarot" and o.get("value") is not None:
                    shop_tarot.append((o["key"], o["value"] / max(o["cost"], 1), o.get("targets", 0)))
    vpd = np.array([v for _, v, _ in per_pack]) if per_pack else np.array([])
    q = lambda a, p: float(np.percentile(a, p)) if len(a) else None  # noqa: E731
    return {"games": len(rows), "packs_valued": len(per_pack),
            "pack_vpd_p50": q(vpd, 50), "pack_vpd_p90": q(vpd, 90), "pack_vpd_max": q(vpd, 100),
            "share_packs_above_bar": float(np.mean(vpd >= ss.THRESHOLDS.buy_bar)) if len(vpd) else None,
            "by_kind": {k: {"n": sum(1 for kk, _, _ in per_pack if kk == k),
                            "p90": q(np.array([v for kk, v, _ in per_pack if kk == k]), 90)} for k in ("arcana_pack", "standard_pack")},
            "shop_tarots": {"n": len(shop_tarot), "p90": q(np.array([v for _, v, _ in shop_tarot]), 90),
                            "targetless_p90": q(np.array([v for _, v, t in shop_tarot if t == 0]), 90)},
            "top_cards": sorted(per_card, key=lambda x: -x[1])[:15],
            "gate": {"rule": "p90 of pack value per dollar >= buy_bar", "buy_bar": ss.THRESHOLDS.buy_bar,
                     "passes": (q(vpd, 90) or -1) >= ss.THRESHOLDS.buy_bar}}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=30)
    p.add_argument("--offset", type=int, default=PILOT_OFFSET)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--guard", action="store_true", help="score_guard around every valuation (slower; the test uses it)")
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if a.offset == ss.PANEL["offset"]:
        raise SystemExit("panel seeds are evaluation only")
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    with ProcessPoolExecutor(a.workers) as ex:
        rows = list(ex.map(play, [(a.offset + k, a.guard) for k in range(a.seeds)]))
    s = summarize(rows)
    s["wall_seconds"] = time.perf_counter() - t0
    (out / "games.json").write_text(json.dumps(rows, indent=1))
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
