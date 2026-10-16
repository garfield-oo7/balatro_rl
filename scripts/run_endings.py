"""Where do a model's panel runs end, and which shop/pack actions does it use?

For each panel seed: the blind the run ended on (the one it failed), and counts of action types
by phase. Answers run07's readouts (notes/decisions/run07_honest_observation.tsv): do runs end
more often at the four bosses that deal cards face down (The Wheel, The House, The Mark, The
Fish) once the observation hides those cards, and does the agent use a consumable while a pack
is open (legal from jackdaw ca0c061 on)?

Usage:
    .balatro/bin/python scripts/run_endings.py runs/run07_s1/final.zip --honest-menu --out data/jackdaw_ca0c061/endings/run07_s1.csv
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from evaluate import make_env  # noqa: E402

FACE_DOWN_BOSSES = ("The Wheel", "The House", "The Mark", "The Fish")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model")
    p.add_argument("--hand-features", action="store_true")
    p.add_argument("--scored-menu", action="store_true")
    p.add_argument("--honest-menu", action="store_true")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--out", required=True)
    args = p.parse_args()
    from jackdaw.env import ActionType
    from sb3_contrib import MaskablePPO
    model = MaskablePPO.load(args.model, device="cpu")
    env = make_env(hand_features=args.hand_features, scored_menu=args.scored_menu, honest_menu=args.honest_menu)
    rows, actions, reached = [], Counter(), Counter()
    for k in range(args.seeds):
        obs, info = env.reset(seed=args.seed_offset + k)
        done, seen = False, set()
        while not done:
            blind = getattr(env.raw_state.get("blind"), "name", None)
            if blind and env._phase() == "selecting_hand":  # noqa: SLF001
                seen.add(blind)
            a, _ = model.predict(obs, action_masks=env.action_masks(), deterministic=True)
            actions[(env._phase(), ActionType(env.action_table[int(a)].action_type).name)] += 1  # noqa: SLF001
            obs, _, term, trunc, info = env.step(int(a))
            done = term or trunc
        reached.update(seen)
        ended = getattr(env.raw_state.get("blind"), "name", "?")
        rows.append({"seed": args.seed_offset + k, "blinds": int(info.get("run/blinds_beaten", 0)), "ended_on": ended,
                     "won": int(bool(info.get("run/won", False)))})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ends = Counter(r["ended_on"] for r in rows)
    fd_end = sum(ends[b] for b in FACE_DOWN_BOSSES)
    fd_reached = sum(reached[b] for b in FACE_DOWN_BOSSES)
    other_bosses = [b for b in reached if b.startswith("The ") and b not in FACE_DOWN_BOSSES] + ["Violet Vessel", "Crimson Heart", "Cerulean Bell", "Amber Acorn", "Verdant Leaf"]
    ob_reached = sum(reached[b] for b in set(other_bosses))
    ob_end = sum(ends[b] for b in set(other_bosses))
    print(f"{args.model}: {len(rows)} runs; ended at a face-down boss {fd_end} of {fd_reached} times reached "
          f"({100 * fd_end / max(fd_reached, 1):.0f}%); at any other boss {ob_end} of {ob_reached} ({100 * ob_end / max(ob_reached, 1):.0f}%)")
    print("  most common endings:", ends.most_common(6))
    pack = {k[1]: v for k, v in actions.items() if k[0] == "pack_opening"}
    shop = {k[1]: v for k, v in actions.items() if k[0] == "shop"}
    print("  actions while a pack is open:", dict(sorted(pack.items(), key=lambda kv: -kv[1])))
    print("  actions in the shop:", dict(sorted(shop.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
