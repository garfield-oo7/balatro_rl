"""Paired panel comparison: per-seed blinds beaten for two models on the same panel seeds.

evaluate.py reports each model's mean with a CI across panel seeds; two models on the same
seeds are paired, so the per-seed difference has a much tighter CI than the two means suggest.
Prints mean A, mean B, mean(B - A) with a 95% CI over panel seeds, and Ante 1 clears (>= 3 blinds).

Usage:
    .balatro/bin/python scripts/paired_panel.py runs/run04_s1/final.zip runs/run05_s1/final.zip --b-hand-features
    .balatro/bin/python scripts/paired_panel.py runs/run05_s1/final_2M.zip runs/run05_s1/final.zip --a-hand-features --b-hand-features
"""
from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import make_env  # noqa: E402


def panel_blinds(model_path: str, hand_features: bool, n_seeds: int, seed_offset: int, scored_menu: bool = False,
                 honest_menu: bool = False) -> np.ndarray:
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(model_path, device="cpu")
    env = make_env(hand_features=hand_features, scored_menu=scored_menu, honest_menu=honest_menu)
    out = []
    for k in range(n_seeds):
        obs, info = env.reset(seed=seed_offset + k)
        done = False
        while not done:
            action, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            obs, _, term, trunc, info = env.step(int(action))
            done = term or trunc
        out.append(int(info.get("run/blinds_beaten", 0)))
    return np.array(out)


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model_a")
    p.add_argument("model_b")
    p.add_argument("--a-hand-features", action="store_true")
    p.add_argument("--b-hand-features", action="store_true")
    p.add_argument("--a-scored-menu", action="store_true")
    p.add_argument("--b-scored-menu", action="store_true")
    p.add_argument("--a-honest-menu", action="store_true")
    p.add_argument("--b-honest-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    args = p.parse_args()

    a = panel_blinds(args.model_a, args.a_hand_features, args.seeds, args.seed_offset, args.a_scored_menu, args.a_honest_menu)
    b = panel_blinds(args.model_b, args.b_hand_features, args.seeds, args.seed_offset, args.b_scored_menu, args.b_honest_menu)
    d = b - a
    ci = 1.96 * float(np.std(d, ddof=1)) / math.sqrt(len(d))
    print(f"A {args.model_a}: {a.mean():.2f} blinds, Ante 1 cleared {100*np.mean(a >= 3):.0f}%")
    print(f"B {args.model_b}: {b.mean():.2f} blinds, Ante 1 cleared {100*np.mean(b >= 3):.0f}%")
    print(f"B - A per panel seed: {d.mean():+.2f} ± {ci:.2f} (95% CI, n={len(d)}); B better on {np.sum(d > 0)}, worse on {np.sum(d < 0)}, tied {np.sum(d == 0)}")


if __name__ == "__main__":
    main()
