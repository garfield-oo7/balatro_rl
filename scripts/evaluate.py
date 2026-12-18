"""Evaluate agents on a fixed panel of seeds: random vs a saved MaskablePPO model.

Reports mean ante reached, mean rounds beaten, win rate (with 95% CI), mean episode length.

Usage:
    .balatro/bin/python scripts/evaluate.py --seeds 200                       # random only
    .balatro/bin/python scripts/evaluate.py --seeds 200 --model runs/first/final.zip
"""
from __future__ import annotations

import argparse
import math
import time

import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, engine_label, make_base_env  # noqa: E402


def make_env(max_steps: int = 600, mask_idle: bool = True, full_combos: bool = True, hand_features: bool = False,
             scored_menu: bool = False, honest_menu: bool = False, discard_menu: bool = False, discard_draws: int = 6, actions: int = 500,
             seed_prefix: str = "EVAL", shop_actions: bool = False, shop_cap: int | None = None, shop_swaps: bool = False,
             *, obs_version: str = "v1", reward_mode: str = "legacy", shop_visit_cap: int | None = None, hand_cap: int = 8):
    # RunWrapper gives honest blinds-beaten counts (run/*) whatever the policy was trained on. seed_prefix "EVAL" is
    # the panel's; other prefixes (record_teacher.py's "TEACH") give games the panel never shares.
    from public_view import check_version, is_public
    from v3_shapes import check_hand_cap
    check_version(obs_version)
    check_hand_cap(hand_cap, obs_version)                                # v3.1: 32 hand rows and `hand_refs` (v3 only)
    if is_public(obs_version) and not (honest_menu or discard_menu):
        raise ValueError(f"obs {obs_version} needs the honest stack (honest_menu or discard_menu)")
    if obs_version == "v3":
        from v3_shapes import ACTIONS_V3
        if shop_swaps:
            raise ValueError("obs v3 refuses shop_swaps (column 62 is BUYUSE under v3; swaps stay masked)")
        if actions != ACTIONS_V3:
            raise ValueError(f"obs v3 needs actions={ACTIONS_V3} (v3_shapes.ACTIONS_V3), got {actions}")
        if shop_cap:
            raise ValueError("obs v3 has no shop row cap (shop_base/shop_cards/shop_refs, build plan 2.2); leave shop_cap unset")
    v2 = {"obs_version": obs_version} if obs_version != "v1" else {}     # shop09: v1 makes exactly the old calls
    hc = {"hand_cap": hand_cap} if hand_cap != 8 else {}                  # v3.1: 8 makes exactly the v3.0 calls
    rw = {"shop_swaps": True} if shop_swaps else {}                      # shop08 (scripts/shop_swap_rule.py)
    if reward_mode != "legacy":                                          # v3 build plan 2.5 (S3)
        rw["reward_mode"] = reward_mode
    if shop_visit_cap is not None:                                       # v3 build plan 2.4 (S3)
        rw["shop_visit_cap"] = shop_visit_cap
    env = RunWrapper(make_base_env(max_steps=max_steps, seed_prefix=seed_prefix, full_combos=full_combos, actions=actions, **v2, **hc),
                     mask_idle=mask_idle,
                     **rw)
    if shop_swaps and not shop_actions:
        raise ValueError("shop_swaps needs shop_actions (the SWAP column lives in the shop rows)")
    if shop_swaps and (shop_cap or 32) != 32:      # the rule's MAX_INDEX is the shop head's 32 rows
        raise ValueError("shop_swaps needs the default 32 shop rows")
    if hand_features or scored_menu or honest_menu or discard_menu:
        from hand_features import HandSummaryWrapper
        env = HandSummaryWrapper(env, scored_menu=scored_menu or honest_menu or discard_menu, honest=honest_menu or discard_menu,
                                 discard_menu=discard_menu, discard_draws=discard_draws, **v2, **hc)
    if shop_actions:                 # shop01: obs["shop_actions"], every other key unchanged (scripts/shop_view.py)
        from rust_shop_view import N_ROWS, ShopActionsWrapper   # 0.2.3 (first-campaign plan 3a); shop_view stays the 42404f6 record
        env = ShopActionsWrapper(env, cap=shop_cap or N_ROWS, swaps=shop_swaps, **v2)   # v3: shop_base/cards/refs, no cap
    return env


def run_panel(policy, n_seeds: int, seed_offset: int, label: str, mask_idle: bool = True, full_combos: bool = True, hand_features: bool = False,
              scored_menu: bool = False, honest_menu: bool = False, discard_menu: bool = False, actions: int = 500,
              shop_actions: bool = False, shop_swaps: bool = False) -> dict:
    from crash_capture import CrashCaptureWrapper   # shop04 plan R5: a refused action leaves a capture file, then raises as before
    env = CrashCaptureWrapper(make_env(mask_idle=mask_idle, full_combos=full_combos, hand_features=hand_features, scored_menu=scored_menu,
                                       honest_menu=honest_menu, discard_menu=discard_menu, actions=actions, shop_actions=shop_actions,
                                       shop_swaps=shop_swaps),
                              source=f"evaluate.run_panel {label}")
    antes, rounds, wins, lengths, dead_ends = [], [], [], [], 0
    score_check: dict[str, int] = {}                 # HandSummaryWrapper's predicted-vs-engine score counts (entry 19)
    t0 = time.perf_counter()
    for k in range(n_seeds):
        obs, info = env.reset(seed=seed_offset + k)
        done, steps = False, 0
        while not done:
            mask = env.action_masks()
            action = policy(obs, mask)
            obs, _, term, trunc, info = env.step(int(action))
            steps += 1
            done = term or trunc
        dead_ends += int("run/dead_end" in info)
        for key, v in info.items():
            if key.startswith("score/") and isinstance(v, int):
                score_check[key[6:]] = score_check.get(key[6:], 0) + v
        antes.append(int(info.get("run/ante", 1)))
        rounds.append(int(info.get("run/blinds_beaten", 0)))
        wins.append(int(bool(info.get("run/won", False))))
        lengths.append(steps)
    dt = time.perf_counter() - t0
    n = len(wins)
    p = float(np.mean(wins))
    ci = 1.96 * math.sqrt(p * (1 - p) / n) if n else 0.0
    a_ci = 1.96 * float(np.std(antes, ddof=1)) / math.sqrt(n) if n > 1 else 0.0
    r_ci = 1.96 * float(np.std(rounds, ddof=1)) / math.sqrt(n) if n > 1 else 0.0
    res = {
        "label": label, "n": n,
        "mean_ante": float(np.mean(antes)), "ante_ci": a_ci, "max_ante": int(np.max(antes)),
        "mean_rounds": float(np.mean(rounds)), "rounds_ci": r_ci, "max_rounds": int(np.max(rounds)),
        "win_rate": p, "win_ci": ci,
        "mean_len": float(np.mean(lengths)), "seconds": dt, "dead_ends": dead_ends,
        "ante_hist": {int(a): int(c) for a, c in zip(*np.unique(antes, return_counts=True))},
        "rounds_hist": {int(r): int(c) for r, c in zip(*np.unique(rounds, return_counts=True))},
        "score_check": score_check,
        "blinds": rounds,                             # per panel seed, in seed order (paired comparisons)
    }
    return res


def print_result(r: dict) -> None:
    print(f"{r['label']:>14s} | n={r['n']:4d} | ante {r['mean_ante']:.2f} ± {r['ante_ci']:.2f} (max {r['max_ante']})"
          f" | rounds beaten {r['mean_rounds']:.2f} ± {r['rounds_ci']:.2f} (max {r['max_rounds']})"
          f" | win {100*r['win_rate']:.1f}% ± {100*r['win_ci']:.1f} | len {r['mean_len']:.0f} | dead ends {r['dead_ends']} | {r['seconds']:.0f}s")
    print(f"{'':>14s}   blinds-beaten histogram: {r['rounds_hist']}")
    sc = r.get("score_check") or {}
    if sc.get("checks"):
        print(f"{'':>14s}   score check (summary vs engine on played combos): {sc['matches']}/{sc['checks']} match; "
              f"mismatches random {sc.get('mismatch_random', 0)}, view {sc.get('mismatch_view', 0)}, unexplained {sc.get('mismatch_unexplained', 0)}")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=200)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--model", default=None, help="path to a MaskablePPO .zip")
    p.add_argument("--stochastic", action="store_true", help="sample actions instead of argmax")
    p.add_argument("--hand-features", action="store_true", help="model was trained with the hand-summary observation")
    p.add_argument("--scored-menu", action="store_true", help="model was trained with --scored-menu (hand summary + menu)")
    p.add_argument("--honest-menu", action="store_true", help="model was trained with --honest-menu (run07: bounds, player view; scripts/honest_view.py)")
    p.add_argument("--legacy-encoding", action="store_true", help="evaluate with jackdaw's 200-combo dropout table (models from runs 01-03)")
    p.add_argument("--allow-idle", action="store_true", help="do not mask sort/swap actions (run01-style env)")
    args = p.parse_args()
    mask_idle = not args.allow_idle
    print(f"engine: {engine_label()}")             # a run on one engine is not a record of another

    rng = np.random.default_rng(0)

    def random_policy(obs, mask):
        return rng.choice(np.flatnonzero(mask))

    full = not args.legacy_encoding
    results = [run_panel(random_policy, args.seeds, args.seed_offset, "random", mask_idle, full, args.hand_features, args.scored_menu, args.honest_menu)]

    if args.model:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(args.model, device="cpu")

        def ppo_policy(obs, mask):
            action, _ = model.predict(obs, action_masks=mask, deterministic=not args.stochastic)
            return int(action)

        label = "ppo (sampled)" if args.stochastic else "ppo (greedy)"
        results.append(run_panel(ppo_policy, args.seeds, args.seed_offset, label, mask_idle, full, args.hand_features, args.scored_menu, args.honest_menu))

    print()
    for r in results:
        print_result(r)


if __name__ == "__main__":
    main()
