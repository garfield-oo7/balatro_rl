"""How good is the scored menu's argmax? Follow a model's own trajectory on panel seeds and, at
every hand-play decision, compare the menu's best legal slot with the best of all offered combos
(scored exactly). This is the ceiling the menu alone can lift the best-combo rate to (entry 19).

Usage:
    .balatro/bin/python scripts/menu_ceiling.py --model runs/run05_s1/final.zip --seeds 50 --hand-features
Prints the match rate, the clear rate when a clearing combo was on offer, a breakdown of misses
(combo size, blind, jokers present) and the per-decision cost of the summary + menu pass.
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from diagnose_hand_play import prepare_state, score_combo  # noqa: E402
from hand_features import HandSummaryWrapper, compute_features, compute_menu, score_structural  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--seeds", type=int, default=50)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--hand-features", action="store_true", help="model takes the hand summary but not the menu (run05)")
    args = p.parse_args()
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    env = HandSummaryWrapper(RunWrapper(make_base_env(seed_prefix="DIAG")), scored_menu=True)
    n = match = clears_all = clears_menu = 0
    ratio, t_summary, t_both, miss = [], [], [], []
    for k in range(args.seeds):
        obs, _ = env.reset(seed=args.seed_offset + k)
        done = False
        while not done:
            raw, phase, table, mask = env.raw_state, env._phase(), env.action_table, env.action_masks()  # noqa: SLF001
            if obs["menu"].any():
                t0 = time.perf_counter(); compute_features(raw, phase); t_summary.append(time.perf_counter() - t0)
                t0 = time.perf_counter(); sc = score_structural(raw, phase); compute_features(raw, phase, sc); compute_menu(table, sc)
                t_both.append(time.perf_counter() - t0)
                gs = prepare_state(raw)
                need = max(1, int(gs["blind"].chips) - int(gs.get("chips", 0)))
                offered = {tuple(fa.card_target): score_combo(gs, tuple(fa.card_target))
                           for i, fa in enumerate(table) if fa.action_type == 0 and mask[i]}
                best_combo = max(offered, key=offered.get)
                best_all = offered[best_combo]
                i = int(np.argmax(np.where(mask, obs["menu"], -1)))
                menu_best = offered.get(tuple(table[i].card_target), 0)
                n += 1; match += menu_best >= best_all; ratio.append(menu_best / max(best_all, 1))
                clears_all += best_all >= need; clears_menu += (best_all >= need) and (menu_best >= need)
                if menu_best < best_all:
                    jokers = [getattr(j, "name", str(j)) for j in gs.get("jokers", [])]
                    miss.append((getattr(gs["blind"], "name", "?"), jokers, len(best_combo), menu_best / max(best_all, 1)))
            policy_obs = obs if not args.hand_features else {key: v for key, v in obs.items() if key != "menu"}
            a, _ = model.predict(policy_obs, action_masks=mask, deterministic=True)
            obs, _, term, trunc, _ = env.step(int(a))
            done = term or trunc
    print(f"{n} hand-play decisions over {args.seeds} panel seeds ({args.model} trajectory)")
    print(f"menu argmax scores as much as the best offered combo: {match}/{n} = {100 * match / n:.1f}%; mean ratio {np.mean(ratio):.3f}")
    print(f"a clearing combo was on offer: {clears_all}; the menu argmax clears in {clears_menu} = {100 * clears_menu / max(clears_all, 1):.0f}%")
    print(f"misses {len(miss)}; with no jokers: {sum(1 for m in miss if not m[1])}; ratio quartiles {np.percentile([m[3] for m in miss], [25, 50, 75]).round(2).tolist() if miss else []}")
    print("  best combo size:", dict(Counter(m[2] for m in miss)))
    print("  blind:", Counter(m[0] for m in miss).most_common(6))
    print("  jokers present:", Counter(j for m in miss for j in m[1]).most_common(8))
    print(f"cost: hand summary {1e3 * np.median(t_summary):.2f} ms median; summary + menu from one pass {1e3 * np.median(t_both):.2f} ms (p90 {1e3 * np.percentile(t_both, 90):.2f})")


if __name__ == "__main__":
    main()
