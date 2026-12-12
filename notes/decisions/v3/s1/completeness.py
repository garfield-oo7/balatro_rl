"""v3 S1 action completeness (build plan 2.4, check N3): natural games on the native route with a masked random policy.

Plays N games of unseeded deals `V3S1C_<n>` (prefix deals, never a numeric block) with the v3 flags and reports, per
phase: states seen, the longest table and tables at the action cap (`ACTIONS_V3`). From the episode-end info it sums
`table/subsampled` (tables past the action cap; PlayHand/Discard are never subsampled) and `shop/ref_overflow` (shop
entries left without a ref in `shop_refs`); at every shop-phase state it also counts legal shop moves without a ref.
All three must be 0. It reports where RerollBoss (21) and BuyAndUse (22) were legal and, each time the policy took
one, whether it did what it should: 21 charges $10, keeps blind_select and changes the boss; 22 charges the item's
price (apart from the item's own money effect: The Hermit, Temperance) and removes the item from the shop without
adding a consumable.

Policy (`--driver`): `menu` (default) is `shop09_support.menu_driver` (in hand play the legal PlayHand with the highest
`menu` value, otherwise a uniform legal action, Skip Blind avoided), so games reach shops; `random` is uniform over the
legal actions. `--prefer-new` takes a legal 21/22 whenever one is offered (execution coverage). Uniform random play rarely reaches a
shop (P0: 12 shop states in 399 games), so 21/22 counts from `random` are near zero.

Usage (repo root):
    nice python notes/decisions/v3/s1/completeness.py --n 500 --out notes/decisions/v3/s1/completeness_500.json
Linux: N <= 10 only (machine rule); the parent runs N = 500 on the Mac.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "tests")]
import shop09_support as S  # noqa: E402
import v3_shapes as V  # noqa: E402
from native_env import make_native_env  # noqa: E402

FLAGS = {"honest_menu": True, "discard_menu": True, "actions": V.ACTIONS_V3, "shop_actions": True, "obs_version": "v3",
         "reward_mode": "v3", "shop_visit_cap": 30, "max_steps": 1000}
SHOP_PHASES = ("shop", "pack_opening")
SHOP_TYPES = set(range(5, 15)) | {22}
REROLL_BOSS, BUY_USE = 21, 22


def choose(rng, driver: str, mask, table, obs, phase: str, prefer_new: bool) -> int:
    legal = np.flatnonzero(mask)
    if prefer_new:
        new = [i for i in legal if i < len(table) and table[i][0] in (REROLL_BOSS, BUY_USE)]
        if new:
            return int(rng.choice(new))
    if driver == "random":
        return int(rng.choice(legal))
    m = np.zeros_like(mask)
    m[legal] = True
    return S.menu_driver(rng, m, table, obs)


def check_21(before: dict, after: dict, phase_after: str) -> bool:
    return (phase_after == "blind_select" and after["game"]["dollars"] == before["game"]["dollars"] - 10
            and after["round_resets"]["blind_choices"]["Boss"] != before["round_resets"]["blind_choices"]["Boss"])


def money_effect(item: dict, dollars: float, before: dict) -> float:
    """What using `item` adds to `dollars` (the money after its price): The Hermit doubles money up to its `extra`
    ($20), Temperance pays the held jokers' sell value up to its `extra` ($50) (jackdaw consumables/run.rs); 0 else."""
    cap = item["ability"].get("extra") or 0
    if item["center"] == "c_hermit":
        return max(0, min(dollars, cap))
    if item["center"] == "c_temperance":
        return min(sum(j["costs"]["sell_cost"] for j in before["areas"]["jokers"]), cap)
    return 0


def check_22(before: dict, after: dict, entity: int) -> bool:
    """BuyAndUse charged the price (checked apart from the item's own money effect), removed the item from the shop
    and left no consumable behind."""
    item = before["areas"]["shop_jokers"][entity]
    charged = before["game"]["dollars"] - item["costs"]["cost"]
    ids = [c["sort_id"] for c in after["areas"]["shop_jokers"]]
    held = [c["sort_id"] for c in after["areas"]["consumables"]]
    return (after["game"]["dollars"] == charged + money_effect(item, charged, before) and item["sort_id"] not in ids
            and item["sort_id"] not in held)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--driver", choices=("menu", "random"), default="menu")
    ap.add_argument("--prefer-new", action="store_true")
    ap.add_argument("--seed", type=int, default=0, help="the policy's generator seed")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    env = make_native_env(seed_prefix="V3S1C", **FLAGS)
    nat = env.native
    rng = np.random.default_rng(a.seed)
    states, longest, no_ref, at_actions = Counter(), Counter(), Counter(), Counter()
    legal_new, taken, ok = Counter(), Counter(), Counter()
    worst: dict = {}
    ends = Counter()
    info_counts = Counter()
    blinds, antes, steps = [], [], 0
    t0 = time.time()
    for _ in range(a.n):
        obs, _ = env.reset()
        deal = nat.game_seed
        while True:
            phase = nat.phase
            table = env.table_tuples()
            mask = env.action_masks()
            n = len(table)
            states[phase] += 1
            if n > longest[phase]:
                longest[phase] = n
                worst[phase] = deal
            if phase in SHOP_PHASES:
                refs = obs["shop_refs"]
                no_ref[phase] += sum(1 for i, e in enumerate(table) if mask[i] and e[0] in SHOP_TYPES and refs[i, 0] == 0)
            if n >= V.ACTIONS_V3:
                at_actions[phase] += 1
            for t in (REROLL_BOSS, BUY_USE):
                if any(mask[i] and e[0] == t for i, e in enumerate(table)):
                    legal_new[(t, phase)] += 1
            act = choose(rng, a.driver, mask, table, obs, phase, a.prefer_new)
            t = table[act][0] if act < n else None
            before = json.loads(nat.snapshot()) if t in (REROLL_BOSS, BUY_USE) else None
            obs, _, term, trunc, info = env.step(act)
            steps += 1
            if t in (REROLL_BOSS, BUY_USE):
                taken[t] += 1
                after = json.loads(nat.snapshot())
                ok[t] += int(check_21(before, after, nat.phase) if t == REROLL_BOSS else check_22(before, after, table[act][1]))
            if term or trunc:
                ends["terminated" if term else "truncated"] += 1
                for k in ("table/subsampled", "shop/ref_overflow"):
                    info_counts[k] += int(info[k])
                blinds.append(int(info.get("run/blinds_beaten", 0)))
                antes.append(int(info.get("balatro/ante_reached", 0)))
                break
    out = {
        "n": a.n, "driver": a.driver, "prefer_new": a.prefer_new, "seed": a.seed, "flags": FLAGS,
        "caps": {"actions": V.ACTIONS_V3, "shop_base": V.SHOP_BASE_V3, "shop_cards": V.SHOP_CARDS_V3},
        "steps": steps, "seconds": round(time.time() - t0, 1), "ends": dict(ends),
        "blinds_beaten": {"mean": float(np.mean(blinds)) if blinds else 0.0, "max": max(blinds, default=0)},
        "max_ante": max(antes, default=0),
        "states": dict(states), "max_table": dict(longest), "max_table_deal": worst,
        "end_info_counts": dict(info_counts), "legal_shop_moves_without_ref": dict(no_ref),
        "at_action_cap_states": dict(at_actions),
        "legal_states": {f"{t}@{ph}": c for (t, ph), c in sorted(legal_new.items())},
        "executed": {str(t): c for t, c in sorted(taken.items())},
        "executed_ok": {str(t): c for t, c in sorted(ok.items())},
    }
    text = json.dumps(out, indent=1)
    print(text)
    if a.out:
        a.out.write_text(text + "\n")
    bad = {t: taken[t] - ok[t] for t in taken if taken[t] != ok[t]}
    if any(info_counts.values()) or any(no_ref.values()):
        raise SystemExit(f"subsampled / ref overflow / moves without a ref: {dict(info_counts)} {dict(no_ref)}")
    if bad:
        raise SystemExit(f"executions that did not do what they should: {bad}")


if __name__ == "__main__":
    main()
