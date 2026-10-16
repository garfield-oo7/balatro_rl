"""Hand-play diagnostic: how good are the agent's PlayHand choices, given what was on offer?

For every PlayHand decision of a policy on the evaluation panel, score every card combo the
agent could have played (with jackdaw's own scorer, jokers included) and compare with the
combo it chose. Also scores the combos jackdaw's Discrete(500) table dropped by subsampling
(CARD_COMBO_BUDGET = 200 of the 218 combos of an 8-card hand), to measure what the encoding
costs on top of what the policy costs.

Usage:
    .balatro/bin/python scripts/diagnose_hand_play.py --model runs/run03/final.zip --seeds 50
    .balatro/bin/python scripts/diagnose_hand_play.py --seeds 50            # random policy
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
from jackdaw.engine.scoring import score_hand  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "hand_play_diagnostic.csv"


def score_combo(gs: dict, combo: tuple[int, ...]) -> int:
    """Score playing hand[combo] from a copy of the live game state, without stepping it."""
    hand = gs["hand"]
    played = [hand[i] for i in combo]
    held = [c for i, c in enumerate(hand) if i not in combo]
    # score_hand can mutate jokers (Ice Cream, Popcorn) and consumes rng: copy both per call.
    result = score_hand(
        played_cards=played, held_cards=held, jokers=copy.deepcopy(gs.get("jokers", [])),
        hand_levels=gs.get("hand_levels"), blind=gs["blind"], rng=copy.deepcopy(gs["rng"]),
        probabilities_normal=gs.get("probabilities", {}).get("normal", 1), game_state=gs,
        back_key=gs.get("selected_back_key"), blind_chips=gs["blind"].chips,
    )
    return int(result.total)


def prepare_state(raw: dict) -> dict:
    """Deep-copy the engine state and fill the top-level fields score_hand reads (as game.py does)."""
    gs = copy.deepcopy(raw)
    cr = gs.get("current_round", {})
    gs["hands_left"] = cr.get("hands_left", 0)
    gs["current_round_hands_played"] = cr.get("hands_played", 0)
    gs["discards_left"] = cr.get("discards_left", 0)
    gs["discards_used"] = cr.get("discards_used", 0)
    gs["money"] = gs.get("dollars", 0)
    gs["deck_cards_remaining"] = len(gs.get("deck", []))
    all_cards = gs.get("deck", []) + gs.get("hand", []) + gs.get("discard_pile", [])
    gs["playing_cards_count"] = len(all_cards)
    gs["stone_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_stone")
    gs["steel_tally"] = sum(1 for c in all_cards if getattr(c, "center_key", None) == "m_steel")
    gs["enhanced_card_count"] = sum(1 for c in all_cards if getattr(c, "center_key", "") not in ("", "c_base"))
    gs["mail_card_id"] = cr.get("mail_card", {}).get("id")
    gs["idol_card"] = cr.get("idol_card")
    gs["ancient_suit"] = cr.get("ancient_card", {}).get("suit")
    gs["consumable_usage_tarot"] = gs.get("consumable_usage_total", {}).get("tarot", 0)
    return gs


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--model", default=None)
    p.add_argument("--seeds", type=int, default=50)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--legacy-encoding", action="store_true", help="200-combo dropout table (models from runs 01-03)")
    p.add_argument("--hand-features", action="store_true", help="model was trained with the hand-summary observation")
    p.add_argument("--scored-menu", action="store_true", help="model was trained with --scored-menu (hand summary + menu)")
    p.add_argument("--out", default=None, help="CSV path (default data/hand_play_diagnostic.csv)")
    args = p.parse_args()

    env = RunWrapper(make_base_env(seed_prefix="DIAG", full_combos=not args.legacy_encoding))
    wrapped = args.hand_features or args.scored_menu
    if wrapped:
        from hand_features import HandSummaryWrapper
        env = HandSummaryWrapper(env, scored_menu=args.scored_menu)
    inner = env.env.env if wrapped else env.env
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

    rows: list[dict] = []
    discards: list[dict] = []
    blinds_seen = 0
    for k in range(args.seeds):
        obs, info = env.reset(seed=args.seed_offset + k)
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
                best_now = max(score_combo(gs, c) for c in every)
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
                scores_all = {c: score_combo(gs, c) for c in every}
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
    print(f"  scorer sanity (predicted == actual score):    {pred_match}/{n}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
