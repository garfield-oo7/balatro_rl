"""Field check for run07's honest observation: on a trained model's own panel games, is the engine's
score for every play inside the honest bounds computed just before it?

The in-bounds test (tests/test_honest_view.py) rigs Ante 1 states with injected jokers. Real games
also have bosses acting inside scoring (The Arm, The Flint, The Psychic, The Ox, ...), jokers bought
in the shop, real face-down cards and The Hook. This drives a model (any observation; run06 by
default) through the panel and, before each PlayHand of a structural combo, computes
honest_view.score_bounds; after the step it reads the engine's result.

Usage:
    .balatro/bin/python scripts/bounds_field_check.py runs/run06_s1/final.zip --scored-menu --seeds 300
Prints in-bounds / out-of-bounds counts by reason; any "unexplained" play is listed and is a bug.
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import make_env  # noqa: E402
from hand_features import PLAY_HAND_TYPE, PLAYING_PHASE  # noqa: E402
from honest_view import honest_mismatch_reasons, score_bounds  # noqa: E402


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--hand-features", action="store_true")
    p.add_argument("--scored-menu", action="store_true")
    p.add_argument("--honest-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    args = p.parse_args()
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    env = make_env(hand_features=args.hand_features, scored_menu=args.scored_menu, honest_menu=args.honest_menu)
    counts, spread, bosses, unexplained = Counter(), 0, Counter(), []
    plays = not_structural = 0
    for k in range(args.seeds):
        obs, _ = env.reset(seed=args.seed_offset + k)
        done = False
        while not done:
            a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            fa = env.action_table[int(a)]
            pending = None
            if env._phase() == PLAYING_PHASE and fa.action_type == PLAY_HAND_TYPE:  # noqa: SLF001
                plays += 1
                raw = env.raw_state
                _, combos = score_bounds(raw, env._phase())  # noqa: SLF001
                hit = [(lo, hi) for c, lo, hi, _ in combos if c == tuple(fa.card_target)]
                if hit:
                    blind = getattr(raw.get("blind"), "name", "?")
                    jokers = [str((j.ability or {}).get("name", "")) for j in raw.get("jokers") or []]
                    pending = (*hit[0], honest_mismatch_reasons(raw), blind, jokers, args.seed_offset + k)
                else:
                    not_structural += 1
            obs, _, term, trunc, _ = env.step(int(a))
            done = term or trunc
            if pending is None:
                continue
            low, high, reasons, blind, jokers, seed = pending
            actual = int(env.raw_state["last_score_result"].total)
            spread += low < high
            bosses[blind] += 1
            if low <= actual <= high:
                counts["inside"] += 1
            elif reasons:
                counts["outside: " + ",".join(reasons)] += 1
            else:
                counts["outside: unexplained"] += 1
                unexplained.append((seed, blind, jokers, low, actual, high))
    checked = sum(counts.values())
    print(f"{args.model}: {plays} plays over {args.seeds} panel seeds; {checked} of structural combos checked, {not_structural} not structural")
    for key, n in sorted(counts.items()):
        print(f"  {key}: {n} ({100 * n / max(checked, 1):.2f}%)")
    print(f"  plays whose bounds differ (low < high): {spread}")
    print(f"  blinds seen: {len(bosses)} kinds; bosses: {sorted(b for b in bosses if b not in ('Small Blind', 'Big Blind'))}")
    for u in unexplained[:20]:
        print("  UNEXPLAINED seed %d, %s, jokers %s: low %d, actual %d, high %d" % u)


if __name__ == "__main__":
    main()
