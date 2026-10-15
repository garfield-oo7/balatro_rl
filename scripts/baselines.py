"""Hand-play baselines on the evaluation panel: how far does good hand play alone get you?

Three scripted players, all ignoring the shop (NextRound at once, never skip a blind):

  greedy           play the max-scoring combo on offer, never discard
  greedy-discard   play the max-scoring combo if it clears the blind (or discards are gone);
                   otherwise discard every card outside that combo's scoring cards (max 5)
  lookahead        Monte-Carlo expectimax over play-or-discard: for each candidate (play the
                   best combo, or keep one of a few structural keep-sets and discard the rest),
                   sample replacement cards from the unseen deck and recurse; pick the option
                   with the highest estimated chance of clearing the blind within the hands
                   left. Determinised (random draws), so it cannot see the real deck order.

Scores come from jackdaw's own scorer on a copy of the game state (jokers and boss debuffs
included), the same way scripts/diagnose_hand_play.py does it. Rollouts ignore boss-blind
side effects other than scoring (e.g. The Hook's forced discards) and any joker that changes
hand size; good enough for Ante 1-2, where most runs end.

Usage:
    .balatro/bin/python scripts/baselines.py --policy greedy --seeds 300 --workers 8
    .balatro/bin/python scripts/baselines.py --policy lookahead --seeds 300 --workers 8 --draws 6 --depth 2
Prints the same summary as evaluate.py (plus Ante-1 clear rate) and writes
data/baseline_<policy>.json with per-seed results.
"""
from __future__ import annotations

import argparse
import copy
import json
import math
import sys
import time
from collections import Counter, defaultdict
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import IDLE_ACTION_TYPES, RunWrapper, make_base_env  # noqa: E402
from diagnose_hand_play import prepare_state  # noqa: E402
from jackdaw.engine.scoring import score_hand  # noqa: E402
from jackdaw.env import ActionType  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
MAX_DISCARD = 5
PHASE_PREFERENCE = [ActionType.CashOut, ActionType.SelectBlind, ActionType.NextRound, ActionType.SkipPack]


# --- scoring ---------------------------------------------------------------
def score_cards(gs: dict, played: list, held: list) -> int:
    result = score_hand(
        played_cards=played, held_cards=held, jokers=copy.deepcopy(gs.get("jokers", [])),
        hand_levels=gs.get("hand_levels"), blind=gs["blind"], rng=copy.deepcopy(gs["rng"]),
        probabilities_normal=gs.get("probabilities", {}).get("normal", 1), game_state=gs,
        back_key=gs.get("selected_back_key"), blind_chips=gs["blind"].chips,
    )
    return int(result.total)


def all_combos(n: int) -> list[tuple[int, ...]]:
    return [c for k in range(1, min(5, n) + 1) for c in combinations(range(n), k)]


def rank_id(c) -> int:
    return int(c.base.id)  # 2..14, ace = 14


def structural_combos(hand: list) -> list[tuple[int, ...]]:
    """A small set of combos that contains the best play for ordinary jokers:
    best of each hand type (pairs, trips, quads, two pair, full house, straights, flushes,
    high card) plus the five highest cards."""
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        by_rank[rank_id(c)].append(i)
        by_suit[c.base.suit].append(i)
    nominal = lambda i: hand[i].base.nominal  # noqa: E731
    out: set[tuple[int, ...]] = set()
    groups = sorted(by_rank.items(), key=lambda kv: (-len(kv[1]), -kv[0]))
    for r, idx in groups:
        idx = sorted(idx, key=lambda i: -nominal(i))
        for k in (2, 3, 4):
            if len(idx) >= k:
                out.add(tuple(sorted(idx[:k])))
    pairs = [sorted(idx, key=lambda i: -nominal(i))[:2] for r, idx in groups if len(idx) >= 2]
    trips = [sorted(idx, key=lambda i: -nominal(i))[:3] for r, idx in groups if len(idx) >= 3]
    for a, b in combinations(pairs, 2):
        out.add(tuple(sorted(a + b)))
    for t in trips:
        for p in pairs:
            if rank_id(hand[p[0]]) != rank_id(hand[t[0]]):
                out.add(tuple(sorted(t + p)))
    # straights (ace high and low)
    ranks_present = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks_present:
        ranks_present[1] = ranks_present[14]
    for low in range(1, 11):
        window = [low + k for k in range(5)]
        if all(r in ranks_present for r in window):
            out.add(tuple(sorted(ranks_present[r] for r in window)))
    # flushes
    for s, idx in by_suit.items():
        if len(idx) >= 5:
            out.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    # high card, and the five highest cards
    top = sorted(range(len(hand)), key=lambda i: -nominal(i))
    out.add((top[0],))
    out.add(tuple(sorted(top[:5])))
    return sorted(out)


def best_play(gs: dict, hand: list, combos: list[tuple[int, ...]]) -> tuple[tuple[int, ...], int]:
    best, best_s = combos[0], -1
    for c in combos:
        played = [hand[i] for i in c]
        held = [hand[i] for i in range(len(hand)) if i not in c]
        s = score_cards(gs, played, held)
        if s > best_s:
            best, best_s = c, s
    return best, best_s


def keep_sets(hand: list, best: tuple[int, ...]) -> list[tuple[int, ...]]:
    """Candidate sets of cards to keep when discarding (discard the rest, at most 5)."""
    n = len(hand)
    by_rank: dict[int, list[int]] = defaultdict(list)
    by_suit: dict[Any, list[int]] = defaultdict(list)
    for i, c in enumerate(hand):
        by_rank[rank_id(c)].append(i)
        by_suit[c.base.suit].append(i)
    nominal = lambda i: hand[i].base.nominal  # noqa: E731
    cands: set[tuple[int, ...]] = set()
    # keep the best play's cards (if more than a lone high card)
    if len(best) >= 2:
        cands.add(tuple(sorted(best)))
    # keep all paired cards
    paired = [i for idx in by_rank.values() if len(idx) >= 2 for i in idx]
    if paired:
        cands.add(tuple(sorted(paired)))
    # straight draws: 4 of a 5-window (open-ended or gutshot)
    ranks = {r: sorted(idx, key=lambda i: -nominal(i))[0] for r, idx in by_rank.items()}
    if 14 in ranks:
        ranks[1] = ranks[14]
    for low in range(1, 11):
        have = [ranks[r] for r in range(low, low + 5) if r in ranks]
        if len(have) >= 4:
            cands.add(tuple(sorted(set(have))))
    # flush draws: 4+ of a suit
    for idx in by_suit.values():
        if len(idx) >= 4:
            cands.add(tuple(sorted(sorted(idx, key=lambda i: -nominal(i))[:5])))
    # keep the three highest cards (dump the rest)
    top = sorted(range(n), key=lambda i: -nominal(i))
    cands.add(tuple(sorted(top[: max(3, n - MAX_DISCARD)])))
    out = []
    for k in cands:
        if n - len(k) < 1:
            continue
        if n - len(k) > MAX_DISCARD:  # pad the keep-set with the highest other cards
            extra = [i for i in top if i not in k][: n - len(k) - MAX_DISCARD]
            k = tuple(sorted(set(k) | set(extra)))
        out.append(k)
    return sorted(set(out))


# --- lookahead -------------------------------------------------------------
class Lookahead:
    def __init__(self, draws: int = 6, depth: int = 2, seed: int = 0):
        self.draws, self.depth = draws, depth
        self.rng = np.random.default_rng(seed)

    def draw(self, deck: list, k: int) -> tuple[list, list]:
        idx = self.rng.choice(len(deck), size=min(k, len(deck)), replace=False)
        chosen = [deck[i] for i in idx]
        rest = [d for j, d in enumerate(deck) if j not in set(idx.tolist())]
        return chosen, rest

    def greedy_playout(self, gs: dict, hand: list, deck: list, hands_left: int, need: int) -> float:
        while hands_left > 0:
            c, s = best_play(gs, hand, structural_combos(hand))
            need -= s
            if need <= 0:
                return 1.0
            hands_left -= 1
            if hands_left == 0:
                break
            new, deck = self.draw(deck, len(c))
            hand = [h for i, h in enumerate(hand) if i not in c] + new
        return 0.0

    def value(self, gs: dict, hand: list, deck: list, hands_left: int, discards_left: int, need: int, depth: int) -> float:
        best, s = best_play(gs, hand, structural_combos(hand))
        if s >= need:
            return 1.0
        if hands_left == 0:
            return 0.0
        if depth == 0:
            return self.greedy_playout(gs, hand, deck, hands_left, need)
        return max(v for _, v in self.options(gs, hand, deck, hands_left, discards_left, need, depth, best, s))

    def options(self, gs, hand, deck, hands_left, discards_left, need, depth, best, s):
        """Yield (action, value) for playing the best combo and for each keep-set discard."""
        acts: list[tuple[tuple[str, tuple[int, ...]], float]] = []
        # play
        if hands_left - 1 == 0:
            v = 1.0 if s >= need else 0.0
        else:
            v = 0.0
            for _ in range(self.draws):
                new, rest = self.draw(deck, len(best))
                nh = [h for i, h in enumerate(hand) if i not in best] + new
                v += self.value(gs, nh, rest, hands_left - 1, discards_left, need - s, depth - 1)
            v /= self.draws
        acts.append((("play", best), v))
        if discards_left > 0:
            for keep in keep_sets(hand, best):
                disc = tuple(i for i in range(len(hand)) if i not in keep)
                v = 0.0
                for _ in range(self.draws):
                    new, rest = self.draw(deck, len(disc))
                    nh = [hand[i] for i in keep] + new
                    v += self.value(gs, nh, rest, hands_left, discards_left - 1, need, depth - 1)
                v /= self.draws
                acts.append((("discard", disc), v))
        return acts


# --- the policies ----------------------------------------------------------
class ScriptedPlayer:
    def __init__(self, kind: str, draws: int = 6, depth: int = 2, seed: int = 0):
        self.kind = kind
        self.look = Lookahead(draws, depth, seed) if kind == "lookahead" else None
        self.env: RunWrapper | None = None

    def act(self) -> int:
        env = self.env
        table = env.env._action_table  # noqa: SLF001
        types = {t.action_type for t in table}
        if ActionType.PlayHand in types:
            return self.hand_action(table)
        for p in PHASE_PREFERENCE:
            for i, t in enumerate(table):
                if t.action_type == p:
                    return i
        for i, t in enumerate(table):
            if t.action_type not in IDLE_ACTION_TYPES:
                return i
        return 0

    def hand_action(self, table) -> int:
        gs = prepare_state(self.env.raw_state)
        hand = gs["hand"]
        need = int(gs["blind"].chips) - int(gs.get("chips", 0))
        offered_play = {tuple(t.card_target): i for i, t in enumerate(table) if t.action_type == ActionType.PlayHand}
        offered_disc = {tuple(t.card_target): i for i, t in enumerate(table) if t.action_type == ActionType.Discard}
        # the best play among what the table offers (the agent's own menu), scored exactly
        best, s = best_play(gs, hand, list(offered_play))
        if self.kind == "greedy":
            return offered_play[best]
        hands_left, discards_left = int(gs["hands_left"]), int(gs["discards_left"])
        if s >= need or discards_left == 0:
            return offered_play[best]
        if self.kind == "greedy-discard":
            played = [hand[i] for i in best]
            held = [hand[i] for i in range(len(hand)) if i not in best]
            from jackdaw.engine.hand_eval import evaluate_hand
            scoring = {id(c) for c in evaluate_hand(played).scoring_cards}
            keep = tuple(i for i in best if id(hand[i]) in scoring)
            if len(keep) < 2:  # a lone high card is not worth keeping
                keep = ()
            disc = tuple(i for i in range(len(hand)) if i not in keep)[:MAX_DISCARD]
            return self.pick_discard(offered_disc, disc, offered_play, best)
        # lookahead
        deck = list(gs.get("deck", []))
        acts = self.look.options(gs, hand, deck, hands_left, discards_left, need, self.look.depth, best, s)
        (kind, target), v = max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))
        if kind == "play":
            return offered_play[best]
        return self.pick_discard(offered_disc, target, offered_play, best)

    @staticmethod
    def pick_discard(offered_disc, disc, offered_play, best) -> int:
        if disc in offered_disc:
            return offered_disc[disc]
        # the table dropped this exact combo (3% of steps): closest offered discard by overlap
        if offered_disc:
            want = set(disc)
            c = max(offered_disc, key=lambda k: (len(want & set(k)) - len(set(k) - want), -len(k)))
            return offered_disc[c]
        return offered_play[best]


# --- panel evaluation ------------------------------------------------------
def play_seeds(args: tuple) -> list[dict]:
    kind, seeds, draws, depth = args
    player = ScriptedPlayer(kind, draws, depth, seed=seeds[0])
    env = RunWrapper(make_base_env(seed_prefix="BASE"))
    player.env = env
    out = []
    for sd in seeds:
        env.reset(seed=sd)
        done, steps, t0 = False, 0, time.perf_counter()
        while not done:
            _, _, term, trunc, info = env.step(player.act())
            steps += 1
            done = term or trunc
        out.append({"seed": sd, "blinds": int(info.get("run/blinds_beaten", 0)), "ante": int(info.get("run/ante", 1)),
                    "won": bool(info.get("run/won", False)), "steps": steps, "seconds": round(time.perf_counter() - t0, 2),
                    "dead_end": "run/dead_end" in info})
    return out


def summarize(label: str, res: list[dict]) -> dict:
    n = len(res)
    b = np.array([r["blinds"] for r in res]); a = np.array([r["ante"] for r in res])
    ci = lambda x: 1.96 * float(np.std(x, ddof=1)) / math.sqrt(n) if n > 1 else 0.0  # noqa: E731
    hist = Counter(int(x) for x in b)
    return {"label": label, "n": n, "mean_blinds": float(b.mean()), "blinds_ci": ci(b), "max_blinds": int(b.max()),
            "mean_ante": float(a.mean()), "ante_ci": ci(a), "max_ante": int(a.max()),
            "ante1_clear": float((b >= 3).mean()), "ante2_clear": float((b >= 6).mean()),
            "win_rate": float(np.mean([r["won"] for r in res])), "mean_steps": float(np.mean([r["steps"] for r in res])),
            "dead_ends": int(sum(r["dead_end"] for r in res)), "seconds": float(sum(r["seconds"] for r in res)),
            "hist": {k: hist[k] for k in sorted(hist)}}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--policy", choices=["greedy", "greedy-discard", "lookahead"], default="greedy")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, default=100_000)
    p.add_argument("--workers", type=int, default=8)
    p.add_argument("--draws", type=int, default=6)
    p.add_argument("--depth", type=int, default=2)
    args = p.parse_args()
    seeds = list(range(args.seed_offset, args.seed_offset + args.seeds))
    chunks = [seeds[i::args.workers] for i in range(args.workers)]
    t0 = time.perf_counter()
    with Pool(args.workers) as pool:
        parts = pool.map(play_seeds, [(args.policy, c, args.draws, args.depth) for c in chunks if c])
    res = sorted((r for part in parts for r in part), key=lambda r: r["seed"])
    s = summarize(args.policy, res)
    s["wall_seconds"] = time.perf_counter() - t0
    s["draws"], s["depth"] = args.draws, args.depth
    print(f"{s['label']:>16s} | n={s['n']} | blinds {s['mean_blinds']:.2f} ± {s['blinds_ci']:.2f} (max {s['max_blinds']})"
          f" | ante {s['mean_ante']:.2f} ± {s['ante_ci']:.2f} (max {s['max_ante']}) | ante1 clear {100*s['ante1_clear']:.0f}%"
          f" | ante2 clear {100*s['ante2_clear']:.0f}% | win {100*s['win_rate']:.1f}% | steps {s['mean_steps']:.0f}"
          f" | dead ends {s['dead_ends']} | {s['wall_seconds']:.0f}s wall")
    print(f"{'':>16s}   histogram: {s['hist']}")
    out = ROOT / "data" / f"baseline_{args.policy}.json"
    out.write_text(json.dumps({"summary": s, "per_seed": res}, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
