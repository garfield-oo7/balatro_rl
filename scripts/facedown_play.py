"""What does a model do when cards in its hand are face down? (run07 failure analysis, entry 22)

At every hand-play decision with at least one face-down card, record the boss, how many cards are
hidden, whether the agent plays or discards, and whether a played combo contains a face-down card.
run06 sees those cards through the legacy observation; run07's honest observation hides them and
gives combos containing one no menu score, so they start ~(w_low + w_high) logits behind.

Usage:
    .balatro/bin/python scripts/facedown_play.py runs/run07_s1/final.zip --honest-menu
"""
from __future__ import annotations

import argparse
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import make_env  # noqa: E402
from hand_features import PLAY_HAND_TYPE, PLAYING_PHASE  # noqa: E402

DISCARD_TYPE = 1


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--scored-menu", action="store_true")
    p.add_argument("--honest-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    args = p.parse_args()
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    env = make_env(scored_menu=args.scored_menu, honest_menu=args.honest_menu)
    stats = defaultdict(lambda: {"decisions": 0, "plays": 0, "plays_with_hidden": 0, "discards": 0, "all_hidden": 0, "chips_short": 0})
    for k in range(args.seeds):
        obs, _ = env.reset(seed=args.seed_offset + k)
        done = False
        while not done:
            a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            raw = env.raw_state
            hand = raw.get("hand") or []
            hidden = {i for i, c in enumerate(hand) if getattr(c, "facing", "front") == "back"}
            if env._phase() == PLAYING_PHASE and hidden:  # noqa: SLF001
                boss = getattr(raw.get("blind"), "name", "?")
                s = stats[boss]
                fa = env.action_table[int(a)]
                s["decisions"] += 1
                s["all_hidden"] += len(hidden) == len(hand)
                if fa.action_type == PLAY_HAND_TYPE:
                    s["plays"] += 1
                    s["plays_with_hidden"] += bool(hidden & set(fa.card_target))
                elif fa.action_type == DISCARD_TYPE:
                    s["discards"] += 1
            obs, _, term, trunc, _ = env.step(int(a))
            done = term or trunc
    print(f"{args.model}: hand-play decisions with face-down cards, by boss")
    tot = defaultdict(int)
    for boss, s in sorted(stats.items(), key=lambda kv: -kv[1]["decisions"]):
        for key, v in s.items():
            tot[key] += v
        print(f"  {boss:>12s}: {s['decisions']:4d} decisions ({s['all_hidden']} with the whole hand hidden); plays {s['plays']}, "
              f"of which with a face-down card {s['plays_with_hidden']} ({100 * s['plays_with_hidden'] / max(s['plays'], 1):.0f}%); discards {s['discards']}")
    print(f"  {'all':>12s}: {tot['decisions']} decisions; plays {tot['plays']}, with a face-down card {tot['plays_with_hidden']} "
          f"({100 * tot['plays_with_hidden'] / max(tot['plays'], 1):.0f}%); discards {tot['discards']}")


if __name__ == "__main__":
    main()
