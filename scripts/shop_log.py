"""Shop log: what a model buys, sells, opens, uses and redeems on its panel games, next to how far
each run gets (the analysis that decides between a scripted shop and a shop observation, entry 23).

Per panel seed it writes one row per shop or pack action (ante, blind index, action, item key and
set, cost, dollars before) to <out>/events.csv, and one row per run (final blinds, ante, jokers
held at the end, dollars at each shop visit) to <out>/runs.csv.

Usage:
    .balatro/bin/python scripts/shop_log.py runs/run07_s1/final.zip --honest-menu --out data/jackdaw_ca0c061/shop/run07_s1
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import make_env  # noqa: E402

# action type -> the game-state list its entity_target indexes (jackdaw env/action_space.py)
TARGET_LIST = {"BuyCard": "shop_cards", "RedeemVoucher": "shop_vouchers", "OpenBooster": "shop_boosters",
               "SellJoker": "jokers", "SellConsumable": "consumables", "UseConsumable": "consumables", "PickPackCard": "pack_cards"}
LOGGED = set(TARGET_LIST) | {"Reroll", "SkipPack", "NextRound"}


def item(card) -> tuple[str, str]:
    """(key, set) of a shop / joker / consumable / pack card."""
    ability = getattr(card, "ability", None) or {}
    key = getattr(card, "center_key", None) or ability.get("name") or type(card).__name__
    kind = ability.get("set") or ("Booster" if str(key).startswith("p_") else "Voucher" if str(key).startswith("v_") else "?")
    return str(key), str(kind)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--scored-menu", action="store_true")
    p.add_argument("--honest-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    from jackdaw.env import ActionType
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    env = make_env(scored_menu=args.scored_menu, honest_menu=args.honest_menu)
    events, runs = [], []
    for k in range(args.seeds):
        seed = args.seed_offset + k
        obs, info = env.reset(seed=seed)
        done, shop_dollars, last_phase = False, [], None
        while not done:
            raw, phase = env.raw_state, env._phase()  # noqa: SLF001
            if phase == "shop" and last_phase not in ("shop", "pack_opening"):      # a new visit, not a return from a pack
                shop_dollars.append(int(raw.get("dollars", 0)))
            last_phase = phase
            a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            fa = env.action_table[int(a)]
            name = ActionType(fa.action_type).name
            if name in LOGGED and phase in ("shop", "pack_opening"):
                key, kind, cost = "", "", ""
                lst = TARGET_LIST.get(name)
                if lst is not None and fa.entity_target is not None:
                    pool = raw.get(lst) or []
                    if fa.entity_target < len(pool):
                        key, kind = item(pool[fa.entity_target])
                        cost = getattr(pool[fa.entity_target], "cost", "")
                events.append({"seed": seed, "ante": int(raw.get("round_resets", {}).get("ante", 0) or raw.get("ante", 0) or 0),
                               "phase": phase, "action": name, "key": key, "set": kind, "cost": cost, "dollars": int(raw.get("dollars", 0))})
            obs, _, term, trunc, info = env.step(int(a))
            done = term or trunc
        jokers = [item(j)[0] for j in env.raw_state.get("jokers") or []]
        runs.append({"seed": seed, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
                     "jokers_at_end": " ".join(jokers), "n_jokers_at_end": len(jokers),
                     "shop_visits": len(shop_dollars), "dollars_at_shops": " ".join(map(str, shop_dollars))})
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    for name, rows in (("events.csv", events), ("runs.csv", runs)):
        with open(out / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"{args.model}: {len(runs)} runs, {len(events)} shop/pack actions -> {out}")


if __name__ == "__main__":
    main()
