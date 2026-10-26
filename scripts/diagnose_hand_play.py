"""Hand-play diagnostic: how good are the agent's PlayHand choices, given what was on offer?

For every PlayHand decision of a policy on the evaluation panel, score every card combo the
agent could have played (with jackdaw's own scorer, jokers included) and compare with the
combo it chose. Also scores the combos jackdaw's Discrete(500) table dropped by subsampling
(CARD_COMBO_BUDGET = 200 of the 218 combos of an 8-card hand), to measure what the encoding
costs on top of what the policy costs.

Usage:
    .balatro/bin/python scripts/diagnose_hand_play.py --model runs/run03/final.zip --seeds 50
    .balatro/bin/python scripts/diagnose_hand_play.py --seeds 50            # random policy
    .balatro/bin/python scripts/diagnose_hand_play.py --model runs/run10_s1/final.zip --discard-menu --actions 640 --seeds 50
    .balatro/bin/python scripts/diagnose_hand_play.py --player lookahead --seeds 50     # a scripted player (baselines.py), own (empty) shop
The env flags mirror evaluate.make_env (scripted_shop.RECIPE_FLAGS: run10 = --discard-menu --actions 640).
With --actions 640 the table is cut at random only past 640 slots, so "table dropout" counts that.
Writes data/hand_play_diagnostic.csv (one row per PlayHand decision) and prints a summary.
"""
from __future__ import annotations

import argparse
import copy
import csv
import sys
from itertools import combinations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import RunWrapper, make_base_env  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402
from pure_score import Scorer, mismatch_reasons, score_total, scoring_view  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "hand_play_diagnostic.csv"


def score_combo(gs: dict, combo: tuple[int, ...]) -> int:
    """Score playing hand[combo] from the view `gs` without stepping the game: pure_score copies
    everything score_hand writes, so scores do not depend on the order combos are scored in
    (entry 19: record_play accumulated across the loop)."""
    hand = gs["hand"]
    played = [hand[i] for i in combo]
    held = [c for i, c in enumerate(hand) if i not in combo]
    return score_total(gs, played, held)[0]


def prepare_state(raw: dict) -> dict:
    """Deep-copy the engine state and fill the top-level fields score_hand reads (as game.py does)."""
    return scoring_view(copy.deepcopy(raw))


def make_diag_env(args) -> tuple:
    """(env, jackdaw's BalatroGymnasiumEnv inside it) for the model's recipe, from the parsed flags."""
    env = RunWrapper(make_base_env(seed_prefix="DIAG", full_combos=not args.legacy_encoding, actions=args.actions))
    honest = args.honest_menu or args.discard_menu
    wrapped = args.hand_features or args.scored_menu or honest
    if wrapped:
        from hand_features import HandSummaryWrapper
        env = HandSummaryWrapper(env, scored_menu=args.scored_menu or honest, honest=honest,
                                 discard_menu=args.discard_menu, discard_draws=args.discard_draws)
    return env, (env.env.env if wrapped else env.env)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=None)
    p.add_argument("--player", default=None, help="a baselines.ScriptedPlayer kind (lookahead, greedy, ...) instead of a model")
    p.add_argument("--seeds", type=int, default=50)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--legacy-encoding", action="store_true", help="200-combo dropout table (models from runs 01-03)")
    p.add_argument("--hand-features", action="store_true", help="model was trained with the hand-summary observation")
    p.add_argument("--scored-menu", action="store_true", help="model was trained with --scored-menu (hand summary + menu)")
    p.add_argument("--honest-menu", action="store_true", help="model was trained with --honest-menu (run07)")
    p.add_argument("--discard-menu", action="store_true", help="model was trained with --discard-menu (run10; implies the honest menu)")
    p.add_argument("--discard-draws", type=int, default=6, help="draws per keep set of the discard menu (run10: 6)")
    p.add_argument("--actions", type=int, default=500, help="jackdaw's Discrete(MAX_ACTIONS) (run10: 640)")
    p.add_argument("--out", default=None, help="CSV path (default data/hand_play_diagnostic.csv)")
    return p.parse_args(argv)


def make_policy(args, env) -> tuple:
    """(policy(obs, mask) -> action, start(seed) called after each reset, label): a model (greedy), a scripted player
    reading env's RunWrapper with its random generator seeded by the game's seed (as lookahead_shop_panel.py), or random."""
    if args.model:
        from sb3_contrib import MaskablePPO
        model = MaskablePPO.load(args.model, device="cpu")

        def policy(obs, mask):
            a, _ = model.predict(obs, action_masks=mask, deterministic=True)
            return int(a)
        return policy, lambda seed: None, Path(args.model).parent.name
    if args.player:
        from balatro_wrappers import run_wrapper_of
        from baselines import ScriptedPlayer
        player = ScriptedPlayer(args.player, seed=0)
        player.env = run_wrapper_of(env)

        def start(seed):
            if player.look is not None:
                player.look.rng = np.random.default_rng(seed)
        return (lambda obs, mask: int(player.act())), start, args.player
    rng = np.random.default_rng(0)
    return (lambda obs, mask: int(rng.choice(np.flatnonzero(mask)))), lambda seed: None, "random"


def main() -> None:
    args = parse_args()

    env, inner = make_diag_env(args)
    policy, start, label = make_policy(args, env)

    rows: list[dict] = []
    discards: list[dict] = []
    blinds_seen = 0
    for k in range(args.seeds):
        obs, info = env.reset(seed=args.seed_offset + k)
        start(args.seed_offset + k)
        done, step = False, 0
        while not done:
            mask = env.action_masks()
            a = policy(obs, mask)
            table = inner._action_table  # noqa: SLF001
            fa = table[a] if a < len(table) else None
            row = None
            if fa is not None and fa.action_type == ActionType.Discard:
                gs = prepare_state(env.raw_state)
                hand_n = len(gs["hand"])
                need = int(gs["blind"].chips) - int(gs.get("chips", 0))
                every = [c for n in range(1, min(5, hand_n) + 1) for c in combinations(range(hand_n), n)]
                best_now = max(map(Scorer(gs).total, every))
                discards.append({"seed": args.seed_offset + k, "ante": env._ante(), "n": len(fa.card_target),  # noqa: SLF001
                                 "could_clear": int(best_now >= need), "hands_left": gs["hands_left"], "discards_left": gs["discards_left"]})
            if fa is not None and fa.action_type == ActionType.PlayHand:
                raw = env.raw_state
                gs = prepare_state(raw)
                hand_n = len(gs["hand"])
                need = int(gs["blind"].chips) - int(gs.get("chips", 0))
                offered = [t.card_target for t in table if t.action_type == ActionType.PlayHand]
                # jackdaw's combos are lexicographic over legal card indices, sizes 1..5
                legal = sorted({i for c in offered for i in c} | set(range(hand_n)))
                every = [c for n in range(1, min(5, hand_n) + 1) for c in combinations(legal, n)]
                scorer = Scorer(gs)
                scores_all = {c: scorer.total(c) for c in every}
                played_pred = scores_all[tuple(fa.card_target)]
                best_offer = max(scores_all[tuple(c)] for c in offered)
                best_all = max(scores_all.values())
                clearing_offered = any(scores_all[tuple(c)] >= need for c in offered)
                row = {
                    "agent": label, "seed": args.seed_offset + k, "step": step, "ante": env._ante(),  # noqa: SLF001
                    "blind": getattr(gs["blind"], "name", "?"), "hands_left": gs["hands_left"],
                    "discards_left": gs["discards_left"], "hand_size": hand_n, "n_offered": len(offered),
                    "n_all": len(every), "need": need, "played_size": len(fa.card_target),
                    "played_score_pred": played_pred, "best_offered": best_offer, "best_all": best_all,
                    "clearing_offered": int(clearing_offered),
                    "mismatch_reasons": ",".join(mismatch_reasons(gs, [gs["hand"][i] for i in fa.card_target])),
                }
            obs, _, term, trunc, info = env.step(a)
            if row is not None:
                lsr = env.raw_state.get("last_score_result")
                row["played_score_actual"] = int(getattr(lsr, "total", -1)) if lsr is not None else -1
                row["hand_type"] = getattr(lsr, "hand_type", "?") if lsr is not None else "?"
                row["played_clears"] = int(row["played_score_actual"] >= row["need"])
                rows.append(row)
            step += 1
            done = term or trunc
        print(f"seed {args.seed_offset + k}: blinds {info.get('run/blinds_beaten', 0)}, plays so far {len(rows)}", flush=True)

    out = Path(args.out) if args.out else OUT
    out.parent.mkdir(exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)

    n = len(rows)
    is_max_offer = sum(r["played_score_actual"] >= r["best_offered"] for r in rows)
    is_max_all = sum(r["played_score_actual"] >= r["best_all"] for r in rows)
    frac_of_best = np.mean([r["played_score_actual"] / r["best_offered"] for r in rows if r["best_offered"] > 0])
    pred_match = sum(r["played_score_actual"] == r["played_score_pred"] for r in rows)
    mism = [r for r in rows if r["played_score_actual"] != r["played_score_pred"]]
    mism_random = sum("random" in r["mismatch_reasons"] for r in mism)
    mism_view = sum(bool(r["mismatch_reasons"]) and "random" not in r["mismatch_reasons"] for r in mism)
    dropout_cost = sum(r["best_all"] > r["best_offered"] for r in rows)
    clear_av = [r for r in rows if r["clearing_offered"]]
    clear_taken = sum(r["played_clears"] for r in clear_av)
    sizes = np.bincount([r["played_size"] for r in rows], minlength=6)[1:]
    blinds = len({(r["seed"], r["ante"], r["blind"]) for r in rows})
    nd = len(discards)
    d_sizes = np.bincount([d["n"] for d in discards], minlength=6)[1:] if nd else np.zeros(5, int)
    d_when_clear = sum(d["could_clear"] for d in discards)
    no_clear_plays = [r for r in rows if not r["clearing_offered"] and r["discards_left"] > 0 and r["hands_left"] > 1]
    print(f"\n{label}: {n} PlayHand decisions over {args.seeds} seeds")
    print(f"  played the max-scoring combo on offer:        {is_max_offer}/{n} = {100*is_max_offer/n:.0f}%")
    print(f"  played the max-scoring combo of all 218:      {is_max_all}/{n} = {100*is_max_all/n:.0f}%")
    print(f"  played score as a fraction of best on offer:  {frac_of_best:.2f} (mean)")
    print(f"  a blind-clearing combo was on offer:          {len(clear_av)}/{n}; agent cleared in {clear_taken} of those = {100*clear_taken/max(len(clear_av),1):.0f}%")
    print(f"  table dropout hid a better combo than offered:{dropout_cost}/{n} = {100*dropout_cost/n:.0f}% of decisions")
    print(f"  cards played per hand (1..5):                 {sizes.tolist()}")
    print(f"  discards: {nd} in {blinds} blinds = {nd/max(blinds,1):.2f} per blind; cards per discard (1..5): {d_sizes.tolist()}")
    print(f"  discarded while a clearing hand was already held: {d_when_clear}/{max(nd,1)} = {100*d_when_clear/max(nd,1):.0f}%")
    print(f"  played (instead of discarding) with no clearing hand, discards left, hands to spare: {len(no_clear_plays)}/{n} plays")
    print(f"  scorer sanity (predicted == actual score):    {pred_match}/{n}; mismatches random {mism_random}, "
          f"view (hands_left/The Hook) {mism_view}, unexplained {len(mism) - mism_random - mism_view}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
