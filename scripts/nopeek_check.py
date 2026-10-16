"""No-peek check: how much does a model rely on the scorer seeing random rolls before they happen?

The hand summary and scored menu roll random effects (Misprint, Lucky cards, Bloodstone, Space
Joker) with a copy of the game's rng, so the prediction contains the real roll (entry 20). This
plays the panel twice with the same model: once as trained ("copy") and once with the observation
scored on an independent rng ("independent", pure_score.set_rng_mode), which keeps the spread of
predictions but decorrelates them from the real roll. The game itself is identical in both arms.

Per panel seed it writes blinds in each arm and, for the copy arm, how many hand-play decisions
there were and in how many the observation's scoring requested a roll that changes a hand's total
(pure_score.SCORE_ROLL_KEYS): an upper bound on how often the leak can matter.

Usage:
    .balatro/bin/python scripts/nopeek_check.py runs/run06_s1/final.zip --scored-menu --out data/nopeek/run06_s1.csv
    .balatro/bin/python scripts/nopeek_check.py runs/run05r_s1/final.zip --hand-features --out data/nopeek/run05r_s1.csv
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pure_score  # noqa: E402
from evaluate import make_env  # noqa: E402
from hand_features import PLAYING_PHASE  # noqa: E402


def score_rolls() -> int:
    return sum(pure_score.roll_counts[k] for k in pure_score.SCORE_ROLL_KEYS)


def play_panel(model, env, n_seeds: int, seed_offset: int) -> list[dict]:
    rows = []
    for k in range(n_seeds):
        before = score_rolls()
        obs, info = env.reset(seed=seed_offset + k)
        rolled = score_rolls() > before          # rolls made while scoring the observation just built
        decisions = with_roll = 0
        done = False
        while not done:
            if env._phase() == PLAYING_PHASE:  # noqa: SLF001
                decisions += 1
                with_roll += rolled
            action, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            before = score_rolls()
            obs, _, term, trunc, info = env.step(int(action))
            rolled = score_rolls() > before
            done = term or trunc
        rows.append({"seed": seed_offset + k, "blinds": int(info.get("run/blinds_beaten", 0)),
                     "decisions": decisions, "decisions_with_score_roll": with_roll,
                     "mismatch_random": int(info.get("score/mismatch_random", 0)), "checks": int(info.get("score/checks", 0))})
    return rows


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--hand-features", action="store_true")
    p.add_argument("--scored-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")

    arms = {}
    for mode in pure_score.RNG_MODES:
        pure_score.set_rng_mode(mode)
        env = make_env(hand_features=args.hand_features, scored_menu=args.scored_menu)
        t0 = time.perf_counter()
        arms[mode] = play_panel(model, env, args.seeds, args.seed_offset)
        print(f"{mode}: {np.mean([r['blinds'] for r in arms[mode]]):.2f} blinds ({time.perf_counter() - t0:.0f} s)", flush=True)
    pure_score.set_rng_mode("copy")

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["seed", "blinds_copy", "blinds_independent", "decisions_copy", "decisions_with_score_roll_copy",
                    "decisions_independent", "decisions_with_score_roll_independent", "mismatch_random_independent", "checks_independent"])
        for c, i in zip(arms["copy"], arms["independent"]):
            w.writerow([c["seed"], c["blinds"], i["blinds"], c["decisions"], c["decisions_with_score_roll"],
                        i["decisions"], i["decisions_with_score_roll"], i["mismatch_random"], i["checks"]])

    a = np.array([r["blinds"] for r in arms["copy"]])
    b = np.array([r["blinds"] for r in arms["independent"]])
    d = b - a
    ci = 1.96 * float(np.std(d, ddof=1)) / math.sqrt(len(d))
    dec = sum(r["decisions"] for r in arms["copy"])
    rolled = sum(r["decisions_with_score_roll"] for r in arms["copy"])
    print(f"{args.model}: copy {a.mean():.2f}, independent {b.mean():.2f}; independent - copy per panel seed {d.mean():+.2f} ± {ci:.2f} "
          f"(95% CI, n={len(d)}); better on {np.sum(d > 0)}, worse on {np.sum(d < 0)}, tied {np.sum(d == 0)}")
    print(f"copy arm: {rolled}/{dec} hand-play decisions ({100 * rolled / max(dec, 1):.1f}%) had a score-changing roll in the observation")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
