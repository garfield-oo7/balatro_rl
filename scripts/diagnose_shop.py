"""Shop diagnostic: what does a policy do between blinds?

Traces a model (or the random policy) on panel seeds and counts every shop-phase action:
what it buys (by card set: Joker, Tarot, Planet, Spectral, playing card), rerolls, boosters
opened, vouchers, jokers sold, and how much money it leaves with. Also the joker count at the
end of each ante it reached.

Usage:
    .balatro/bin/python scripts/diagnose_shop.py --model runs/run05_s2/final.zip --hand-features --seeds 50
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=None)
    p.add_argument("--seeds", type=int, default=50)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--hand-features", action="store_true")
    p.add_argument("--legacy-encoding", action="store_true")
    args = p.parse_args()

    env = RunWrapper(make_base_env(seed_prefix="SHOP", full_combos=not args.legacy_encoding))
    if args.hand_features:
        from hand_features import HandSummaryWrapper
        env = HandSummaryWrapper(env)
    inner = env.env.env if args.hand_features else env.env
    rng = np.random.default_rng(0)
    if args.model:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(args.model, device="cpu")

        def policy(obs, mask):
            a, _ = model.predict(obs, action_masks=mask, deterministic=True)
            return int(a)
        label = Path(args.model).parent.name
    else:
        def policy(obs, mask):
            return int(rng.choice(np.flatnonzero(mask)))
        label = "random"

    acts: Counter = Counter()
    bought: Counter = Counter()
    bought_names: Counter = Counter()
    sold: Counter = Counter()
    shops = 0
    money_in, money_out = [], []
    jokers_by_ante: dict[int, list[int]] = defaultdict(list)
    shop_visits_with_affordable_joker = 0
    shop_visits_bought_joker = 0
    for k in range(args.seeds):
        obs, info = env.reset(seed=args.seed_offset + k)
        done, in_shop, seen_ante = False, False, set()
        while not done:
            phase = env._phase()  # noqa: SLF001
            rs = env.raw_state
            if phase == "shop" and not in_shop:
                in_shop = True
                shops += 1
                money_in.append(int(rs.get("dollars", 0)))
                items = list(rs.get("shop_cards") or [])
                affordable = any(getattr(c, "ability", {}).get("set") == "Joker" and getattr(c, "cost", 99) <= int(rs.get("dollars", 0)) for c in items)
                shop_visits_with_affordable_joker += int(affordable)
                bought_joker_here = False
            mask = env.action_masks()
            a = policy(obs, mask)
            table = inner._action_table  # noqa: SLF001
            fa = table[a] if a < len(table) else None
            if fa is not None and phase == "shop":
                name = ActionType(fa.action_type).name
                acts[name] += 1
                if fa.action_type == ActionType.BuyCard:
                    items = list(rs.get("shop_cards") or [])
                    c = items[fa.entity_target] if fa.entity_target is not None and fa.entity_target < len(items) else None
                    cset = getattr(c, "ability", {}).get("set", "?") if c is not None else "?"
                    bought[cset] += 1
                    if cset == "Joker":
                        bought_names[getattr(c, "ability", {}).get("name", "?")] += 1
                        bought_joker_here = True
                if fa.action_type == ActionType.SellJoker:
                    sold["Joker"] += 1
                if fa.action_type == ActionType.NextRound:
                    money_out.append(int(rs.get("dollars", 0)))
                    in_shop = False
                    shop_visits_bought_joker += int(bought_joker_here)
            ante = env._ante()  # noqa: SLF001
            obs, _, term, trunc, info = env.step(a)
            if env._ante() > ante or term or trunc:  # noqa: SLF001
                if ante not in seen_ante:
                    seen_ante.add(ante)
                    jokers_by_ante[ante].append(len(env.raw_state.get("jokers") or []))
            done = term or trunc
    print(f"\n{label}: {shops} shop visits over {args.seeds} seeds")
    print(f"  shop actions: {dict(acts)}")
    print(f"  bought, by card set: {dict(bought)}   sold: {dict(sold)}")
    print(f"  jokers bought (top 10): {bought_names.most_common(10)}")
    print(f"  visits with an affordable joker on offer: {shop_visits_with_affordable_joker}/{shops}; bought one in {shop_visits_bought_joker} of those visits")
    print(f"  money on entering the shop: mean ${np.mean(money_in):.1f}; on leaving: mean ${np.mean(money_out):.1f} (n={len(money_out)})")
    print("  jokers held at the end of each ante reached: " + ", ".join(f"ante {a}: {np.mean(v):.2f} (n={len(v)})" for a, v in sorted(jokers_by_ante.items())))


if __name__ == "__main__":
    main()
