"""Prototype (run10 design): candidate discard features, their cost per decision and their agreement
with the lookahead player's choice. Not a recipe. Collects hand-play states from run07_s1's greedy
play on a few panel seeds (own shop), and at each state with a discard left computes, per keep-set
(baselines.keep_sets), an estimate of clearing the blind after the discard:

  mc_full      Monte Carlo, D draws from the unseen deck composition, every drawn hand scored with
               the honest scorer (jokers, bounds low) over its structural combos
  mc_scaled    Monte Carlo, D draws, drawn hands scored jokerless (chips x mult of the hand type from
               jackdaw's evaluator) and scaled by the ratio honest/jokerless of the current best play
  hyper        exact hypergeometric probability that the draw completes the keep-set's target hand
               (flush, straight, pair up), times the honest low score of one random completion / need

Reference: the lookahead's own option values (draws 8, depth 2). Reports seconds per decision and
how often each feature's best keep-set is the lookahead's chosen one.
Usage: .balatro/bin/python scripts/proto_discard_feature.py --seeds 3 --draws 4
"""
from __future__ import annotations

import argparse
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baselines import Lookahead, best_play, keep_sets  # noqa: E402
from hand_features import PLAYING_PHASE, rank_id, structural_combos  # noqa: E402
from honest_view import honest_scoring_view, player_view  # noqa: E402
from pure_score import Scorer  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def jokerless(hand_cards) -> int:
    from jackdaw.engine.data.hands import HAND_BASE, HandType
    from jackdaw.engine.hand_eval import evaluate_hand
    ev = evaluate_hand(hand_cards)
    h = HAND_BASE.get(HandType(ev.detected_hand)) if ev.detected_hand in HandType._value2member_map_ else None
    chips = (h.s_chips if h else 0) + sum(int(c.base.nominal) for c in ev.scoring_cards)
    return int(chips * (h.s_mult if h else 1))


def best_low(gs, hand) -> tuple[tuple[int, ...], int]:
    sc = Scorer(gs, hand)
    best, s = None, -1
    for c in structural_combos(hand):
        v = int(sc.bounds(c)[0].total)
        if v > s:
            best, s = c, v
    return best, s


def mc_full(gs, hand, deck, need, keeps, draws, rng):
    out = {}
    for keep in keeps:
        k = len(hand) - len(keep)
        hits, ratio = 0, 0.0
        for _ in range(draws):
            idx = rng.choice(len(deck), size=min(k, len(deck)), replace=False)
            nh = [hand[i] for i in keep] + [deck[i] for i in idx]
            _, s = best_low(gs, nh)
            hits += s >= need
            ratio += min(3.0, s / need)
        out[keep] = (hits / draws, ratio / draws)
    return out


def mc_scaled(gs, hand, deck, need, keeps, draws, rng, scale):
    from jackdaw.engine.hand_eval import evaluate_hand  # noqa: F401
    out = {}
    for keep in keeps:
        k = len(hand) - len(keep)
        hits, ratio = 0, 0.0
        for _ in range(draws):
            idx = rng.choice(len(deck), size=min(k, len(deck)), replace=False)
            nh = [hand[i] for i in keep] + [deck[i] for i in idx]
            s = max(jokerless([nh[i] for i in c]) for c in structural_combos(nh)) * scale
            hits += s >= need
            ratio += min(3.0, s / need)
        out[keep] = (hits / draws, ratio / draws)
    return out


def hyper(gs, hand, deck, need, keeps, rng):
    """P(the draw completes the keep-set's target) exactly, times the honest low score of one random
    completion / need. Targets: 4-flush -> flush (need 1 of the suit), 4-straight window -> straight
    (need one of the missing ranks), paired keep -> any improvement is not modelled (P = 0 unless the
    kept cards already clear), others -> 0."""
    from math import comb
    n, out = len(deck), {}
    for keep in keeps:
        k = len(hand) - len(keep)
        kept = [hand[i] for i in keep]
        suits = defaultdict(int)
        for c in kept:
            suits[c.base.suit] += 1
        p, completion = 0.0, None
        if len(kept) == 4 and max(suits.values()) == 4:
            suit = max(suits, key=suits.get)
            good = [d for d in deck if d.base.suit == suit]
            p = 1 - comb(n - len(good), k) / comb(n, k) if n >= k and len(good) else 0.0
            completion = good
        else:
            ranks = {rank_id(c) for c in kept}
            if 14 in ranks:
                ranks.add(1)
            for low in range(1, 11):
                window = set(range(low, low + 5))
                if len(window & ranks) == 4:
                    miss = next(iter(window - ranks))
                    good = [d for d in deck if rank_id(d) == miss or (miss == 1 and rank_id(d) == 14)]
                    q = 1 - comb(n - len(good), k) / comb(n, k) if n >= k and len(good) else 0.0
                    if q > p:
                        p, completion = q, good
        if completion:
            fill = [completion[rng.integers(len(completion))]]
            rest_idx = rng.choice(len(deck), size=max(0, k - 1), replace=False)
            nh = kept + fill + [deck[i] for i in rest_idx][: k - 1]
            _, s = best_low(gs, nh)
            out[keep] = (p * (s >= need), p * min(3.0, s / need))
        else:
            out[keep] = (0.0, 0.0)
    return out


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=3)
    p.add_argument("--draws", type=int, default=4)
    p.add_argument("--model", default="runs/run07_s1/final.zip")
    args = p.parse_args()
    from sb3_contrib import MaskablePPO

    from evaluate import make_env
    model = MaskablePPO.load(str(ROOT / args.model), device="cpu")
    env = make_env(honest_menu=True)
    look = Lookahead(8, 2, seed=0)
    stats = defaultdict(list)
    agree = defaultdict(int)
    n_states = 0
    for seed in range(100_000, 100_000 + args.seeds):
        obs, _ = env.reset(seed=seed)
        done = False
        while not done:
            raw, phase = env.raw_state, env._phase()  # noqa: SLF001
            if phase == PLAYING_PHASE and int(raw.get("discards_left", 0)) > 0 and raw.get("blind") is not None:
                view, visible = player_view(raw)
                gs = honest_scoring_view(view)
                hand, deck = view["hand"], list(gs.get("deck", []))
                need = max(1, int(gs["blind"].chips) - int(gs.get("chips", 0)))
                if deck and hand and len(visible) == len(raw["hand"]):
                    best, s_low = best_low(gs, hand)
                    keeps = keep_sets(hand, best)
                    if keeps and s_low < need:
                        n_states += 1
                        rng = np.random.default_rng(seed * 1000 + n_states)
                        t = time.perf_counter(); f1 = mc_full(gs, hand, deck, need, keeps, args.draws, rng); stats["mc_full"].append(time.perf_counter() - t)
                        jl = max(jokerless([hand[i] for i in c]) for c in structural_combos(hand))
                        scale = s_low / jl if jl else 1.0
                        t = time.perf_counter(); f2 = mc_scaled(gs, hand, deck, need, keeps, 2 * args.draws, rng, scale); stats["mc_scaled"].append(time.perf_counter() - t)
                        t = time.perf_counter(); f3 = hyper(gs, hand, deck, need, keeps, rng); stats["hyper"].append(time.perf_counter() - t)
                        # reference: the lookahead's options (play + discards), from the same honest view
                        bp, bs = best_play(gs, hand, structural_combos(hand))
                        t = time.perf_counter()
                        acts = look.options(gs, hand, deck, int(gs["hands_left"]), int(gs["discards_left"]), need, 2, bp, bs)
                        stats["lookahead"].append(time.perf_counter() - t)
                        disc_opts = {tuple(i for i in range(len(hand)) if i not in tgt): v for (kind, tgt), v in acts if kind == "discard"}
                        if disc_opts and max(disc_opts.values()) > 0:
                            ref = max(disc_opts, key=disc_opts.get)
                            for name, f in (("mc_full", f1), ("mc_scaled", f2), ("hyper", f3)):
                                pick = max(f, key=lambda k: f[k][1])
                                agree[name] += pick == ref
                            agree["n"] += 1
            a = int(model.predict(obs, action_masks=env.action_masks(), deterministic=True)[0])
            obs, _, term, trunc, _ = env.step(a)
            done = term or trunc
    print(f"states with a discard left and no clearing play: {n_states}; with a lookahead discard preference: {agree['n']}")
    for k, v in stats.items():
        print(f"  {k:10} {1000 * np.mean(v):8.2f} ms per decision (median {1000 * np.median(v):.2f})")
    for k in ("mc_full", "mc_scaled", "hyper"):
        print(f"  {k:10} best keep-set agrees with the lookahead's: {agree[k]}/{agree['n']}")


if __name__ == "__main__":
    main()
