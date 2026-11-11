"""The scripted hand players of `baselines.py` on jackdaw 0.2.3 (Rust): greedy, greedy-discard, lookahead, menu-argmax
(Stage 3 step 8; plan section 3 "frozen scoring context per caller", lookahead row; plan_draft step 8).

`baselines.py` stays the 42404f6 record in the frozen checkout; this module keeps its public names (`all_combos`,
`best_play`, `keep_sets`, `Lookahead`, `ScriptedPlayer`, `play_seeds`, `summarize`, `MAX_DISCARD`,
`PHASE_PREFERENCE`) so the Stage 3 callers (lookahead_shop_panel, record_teacher, failure_analysis, ...) change
imports, not call sites. What changed, and only this:

- Input. `best_play(live, hand, combos)` takes the live game (a `Game` or the wrappers' `StateCache`) where 42404f6
  took the scoring view `gs`. The player reads the decision's state once, through `rust_shop_state.snapshot_of(cache)`
  (one `Game.to_dict()` per decision); cards are `rust_shop_state.card` adaptations (42404f6's attribute names).
  `prepare_state` / `scoring_view` are gone: the frozen context is `rust_score.Scorer`'s legacy view (live deck count,
  live tallies, live money, live blind, `hands_left + 1`, The Tooth pre-charged, The Hook disabled, Cerulean Bell's
  flag cleared; plan:240-246), the same board context at every node.
- Scoring. One `rust_score.Scorer(live, hand, view="legacy")` per `best_play` call, as 42404f6 built one
  `pure_score.Scorer(gs, hand)` per call (baselines.py:59-66); in copy mode each board carries the live RNG, unadvanced.
  The player's search passes a `DecisionLive`: every node's board dict is a copy of the decision's one snapshot, not a
  `to_dict()` of its own (A8); the board itself is still `clone()` + `replace_state` per node (no engine call sets the
  hand and deck areas; notes_89.md "Python-shaped patterns kept").
  A node's hand holds cards of the live hand and of the deck: the Scorer's swap route (the board's hand is the node's
  hand; the cards that left the live hand go to the deck in place of the ones taken), so the deck length and the
  deck-and-hand multiset are the live ones whenever the node hand has the live hand's size.
  `best_play` is split into `score_combos` (the scores, one Scorer) and the same argmax loop, and `Lookahead.draw`
  into `_draw_idx` (the numpy draw) and the same list building; the bodies are otherwise 42404f6's, so a test can
  record every node (tests/test_rs_lookahead.py).
- The plain evaluator. greedy-discard reads `jackdaw.engine.hand_eval.evaluate_hand(played).scoring_cards`, which
  0.2.3 does not have (it is not `Game.scoring_cards`: no jokers are passed, so Four Fingers, Shortcut, Smeared and
  Splash never apply, plan section 1 row). `evaluate_hand` below is 42404f6's pipeline (hand_eval.py:314-591 with
  jokers=None) over adapted cards: Stone cards have rank id -1 (`Card.get_id`) and join the scoring cards as "pures",
  Wild cards (by name, not debuffed) match every suit in flushes, `get_highest` sorts by 42404f6's `_card_nominal`
  (nominal + suit_nominal + suit_nominal_original * 1e-4 + face_nominal + 1e-6 * sort_id, Stone -1000), read off the
  snapshot's `base`.
- menu-argmax plays the argmax of the ported scored menu (`hand_features.compute_menu` over `score_structural`, the
  Stage 2 code gated in tests/test_rs_feat_legacy.py).
- The CLI (`play_seeds`, `main`). As 42404f6: `ScriptedPlayer(kind, draws, depth, seed=chunk[0])` once per worker
  chunk (baselines.py:251), chunks `seeds[i::workers]`, so a lookahead game's draws depend on the games before it in
  its chunk. (`lookahead_shop_panel.ScriptedHandModel.start` reseeds per game instead.) `--out` is required and may
  not be under `data/` (Stage 3: no `data/` writes; Stage 4 owns the record paths).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from collections import Counter
from itertools import combinations
from multiprocessing import Pool
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from balatro_wrappers import IDLE_ACTION_TYPES, RunWrapper, make_base_env  # noqa: E402
from hand_combos import MAX_DISCARD, keep_sets, rank_id, structural_combos  # noqa: E402,F401 (42404f6's names)
from jackdaw.env.action_space import ActionType  # noqa: E402
from rust_score import Scorer  # noqa: E402
from rust_shop_state import HAND_TYPE_ORDER, snapshot_of  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PHASE_PREFERENCE = [ActionType.CashOut, ActionType.SelectBlind, ActionType.NextRound, ActionType.SkipPack]
PLAYING_PHASE = "selecting_hand"


# --- scoring ---------------------------------------------------------------
def all_combos(n: int) -> list[tuple[int, ...]]:
    return [c for k in range(1, min(5, n) + 1) for c in combinations(range(n), k)]


SHORT_NODE_FIX = True     # compat measure for node hands shorter than the live hand (DecisionLive.node); False = control


class DecisionLive:
    """The live game for one hand decision's search (A8: one live snapshot per decision, no `to_dict` per node).

    `rust_score.Scorer` takes its board dict from the live game's `to_dict()` (about 7 ms on a round state, as long as
    the board's `replace_state`). Every node of a decision reads the same live game (the search never steps it; the
    score guard checks that), so the decision's one snapshot, `snapshot_of(cache).d` (the dict the player's
    `HandState` already reads), stands in for it: `node(hand)` hands the Scorer a holder whose `to_dict()` returns a
    copy of that dict for this node and whose other attributes (`clone`, `phase`, `state_hash`) are the live game's.

    The copy shares what the Scorer and `replace_state` only read, and copies what the Scorer edits in place
    (rust_score.py Scorer.__init__): every top-level section but `areas` (current_round, blind, run, rng ...), the
    `areas` dict and its lists, and the card dicts of the live hand and of the node's hand (Cerulean Bell's flag is
    cleared on the board hand's card dicts). The deck's other card dicts, the discard pile's, the jokers' and the
    other areas' are shared. `tests/test_rs_lookahead.py` checks the decision snapshot is unchanged after a search
    and every node bit-equal to 42404f6's."""

    def __init__(self, cache: Any) -> None:
        self.cache = cache
        self.game = cache.game
        self.snap = snapshot_of(cache).d

    def node(self, hand: list | None) -> "_NodeLive":
        import copy
        d0 = self.snap
        ids = set() if hand is None else {int(c) if isinstance(c, int) else int(c.sort_id) for c in hand}
        d = {k: copy.deepcopy(v) for k, v in d0.items() if k != "areas"}
        areas = {k: list(v) if isinstance(v, list) else copy.deepcopy(v) for k, v in d0["areas"].items()}
        areas["hand"] = [copy.deepcopy(c) for c in d0["areas"]["hand"]]
        areas["deck"] = [copy.deepcopy(c) if c["sort_id"] in ids else c for c in d0["areas"]["deck"]]
        short = 0 if hand is None else len(d0["areas"]["hand"]) - len(hand)
        if SHORT_NODE_FIX and short > 0:
            # A node hand k cards short of the live hand (the local deck ran dry): the swap route's board deck (the
            # deck and the live hand, less the node's cards) would be k cards longer than the live deck. 42404f6
            # scored every node with the live deck count (pure_score.py:146 deck_cards_remaining, read by Blue
            # Joker). k cards outside the node hand go to the discard pile instead, the deck's first (bottom first),
            # then the live hand's (which the Scorer would have folded into the deck): the board deck has the live
            # length, and the full-deck tallies (deck + hand + discard: Stone, Steel, the card count) stay the live
            # ones. The pool holds deck + live hand - node = live deck + k cards, so it never runs short.
            pool = [c for c in areas["deck"] + areas["hand"] if c["sort_id"] not in ids]
            out = pool[:short]
            assert len(out) == short, (len(pool), short)
            gone = {c["sort_id"] for c in out}
            areas["deck"] = [c for c in areas["deck"] if c["sort_id"] not in gone]
            areas["hand"] = [c for c in areas["hand"] if c["sort_id"] not in gone]
            areas["discard"] = list(areas["discard"]) + out
        d["areas"] = areas
        # the deck edit above lives in the node's dict only: the score API route (rust_score.Scorer._init_api) builds
        # its board on the live game's clone and would not see it, so a short node takes the dict route
        return _NodeLive(self.game, d, dict_only=SHORT_NODE_FIX and short > 0)


class _NodeLive:
    """`rust_score._live_game(holder)` is `holder.game`: here the live game with `to_dict()` answered by the node copy
    (taken once, by the Scorer's build)."""

    def __init__(self, game: Any, d: dict, dict_only: bool = False) -> None:
        self.game = _NodeGame(game, d, dict_only)


class _NodeGame:
    __slots__ = ("_g", "_d", "dict_only")

    def __init__(self, g: Any, d: dict, dict_only: bool = False) -> None:
        self._g, self._d, self.dict_only = g, d, dict_only

    def to_dict(self) -> dict:
        d, self._d = self._d, None
        assert d is not None, "a node holder's snapshot is taken once"
        return d

    def __getattr__(self, k: str) -> Any:
        return getattr(self._g, k)


def score_combos(live: Any, hand: list, combos: list[tuple[int, ...]]) -> list[int]:
    """Every combo's total from one legacy-view board (one Scorer, as 42404f6's one per best_play call). With a
    `DecisionLive` the board dict comes from the decision's snapshot (no `to_dict` per node)."""
    scorer = Scorer(live.node(hand) if isinstance(live, DecisionLive) else live, hand, view="legacy")
    return [scorer.total(c) for c in combos]


def best_play(live: Any, hand: list, combos: list[tuple[int, ...]]) -> tuple[tuple[int, ...], int]:
    best, best_s = combos[0], -1
    for c, s in zip(combos, score_combos(live, hand, combos)):
        if s > best_s:
            best, best_s = c, s
    return best, best_s


# --- the plain evaluator (42404f6 hand_eval.evaluate_hand with jokers=None) --------------------------------------
_SUIT_NOMINAL = {"Spades": 0.04, "Hearts": 0.03, "Clubs": 0.02, "Diamonds": 0.01}       # CardView fallback only
_FACE_NOMINAL = {11: 0.1, 12: 0.2, 13: 0.3, 14: 0.4}


def _effect(c) -> str:
    return str(c.ability.get("effect", ""))


def _get_id(c) -> int:
    if _effect(c) == "Stone Card":
        return -1
    if c.base is None:
        return 0
    return int(c.base.id)


def _flush_suit(c, suit: str) -> bool:
    if c.base is None:
        return False
    if _effect(c) == "Stone Card":
        return False
    if c.ability.get("name") == "Wild Card" and not c.debuff:
        return True
    return str(c.base.suit) == suit


def _card_nominal(c) -> float:
    """42404f6 card_area._card_nominal: the snapshot's base fields (a CardView falls back to the Lua tables)."""
    if c.base is None:
        return 0.0
    src = c.source.get("base") if isinstance(c.source, dict) else None
    if src is not None:
        sn, sno, fn = src["suit_nominal"], src.get("suit_nominal_original"), src["face_nominal"]
    else:
        sn = _SUIT_NOMINAL[str(c.base.suit)]
        sno, fn = sn / 10, _FACE_NOMINAL.get(int(c.base.id), 0.0)
    stone = -1000.0 if _effect(c) == "Stone Card" else 0.0
    return c.base.nominal + sn + (sno or 0) * 0.0001 + fn + 0.000001 * c.sort_id + stone


def _get_flush(hand: list) -> list[list]:
    if len(hand) > 5 or len(hand) < 5:
        return []
    for suit in ("Spades", "Hearts", "Clubs", "Diamonds"):
        t = [c for c in hand if _flush_suit(c, suit)]
        if len(t) >= 5:
            return [t]
    return []


def _get_straight(hand: list) -> list[list]:
    if len(hand) > 5 or len(hand) < 5:
        return []
    ids: dict[int, list] = {}
    for c in hand:
        i = _get_id(c)
        if 1 < i < 15:
            ids.setdefault(i, []).append(c)
    length, straight, t = 0, False, []
    for j in range(1, 15):
        check = 14 if j == 1 else j
        if check in ids:
            length += 1
            t.extend(ids[check])
        else:
            length = 0
            if not straight:
                t = []
            if straight:
                break
        if length >= 5:
            straight = True
    return [t] if straight else []


def evaluate_poker_hand(hand: list) -> dict[str, list[list]]:
    """42404f6 evaluate_poker_hand (hand_eval.py:314-446) with every detection flag off."""
    res: dict[str, list[list]] = {h: [] for h in HAND_TYPE_ORDER}
    groups: dict[int, list] = {}
    for c in hand:
        groups.setdefault(_get_id(c), []).append(c)
    by_size: dict[int, list[list]] = {}
    for r in range(14, 0, -1):
        g = groups.get(r)
        if g is not None:
            by_size.setdefault(len(g), []).append(g)
    _5, _4, _3, _2 = (by_size.get(k, []) for k in (5, 4, 3, 2))
    _flush, _straight = _get_flush(hand), _get_straight(hand)
    _highest = [[max(hand, key=_card_nominal)]] if hand else []
    if _5 and _flush:
        res["Flush Five"] = _5
    if _3 and _2 and _flush:
        res["Flush House"] = [list(_3[0]) + list(_2[0])]
    if _5:
        res["Five of a Kind"] = _5
    if _flush and _straight:
        seen = {id(c) for c in _flush[0]}
        res["Straight Flush"] = [list(_flush[0]) + [c for c in _straight[0] if id(c) not in seen]]
    if _4:
        res["Four of a Kind"] = _4
    if _3 and _2:
        res["Full House"] = [list(_3[0]) + list(_2[0])]
    if _flush:
        res["Flush"] = _flush
    if _straight:
        res["Straight"] = _straight
    if _3:
        res["Three of a Kind"] = _3
    if len(_2) >= 2 or (len(_3) == 1 and len(_2) == 1):
        res["Two Pair"] = [list(_2[0]) + list(_2[1])] if len(_2) >= 2 else [list(_2[0]) + list(_3[0])]
    if _2:
        res["Pair"] = _2
    if _highest:
        res["High Card"] = _highest
    if res["Five of a Kind"]:
        res["Four of a Kind"] = res["Five of a Kind"]
    if res["Four of a Kind"]:
        res["Three of a Kind"] = res["Four of a Kind"]
    if res["Three of a Kind"]:
        res["Pair"] = res["Three of a Kind"]
    return res


class HandEval:
    """42404f6's HandEvalResult fields the callers read."""

    def __init__(self, detected_hand: str, scoring_cards: list, all_played: list) -> None:
        self.detected_hand, self.scoring_cards, self.all_played = detected_hand, scoring_cards, all_played


def evaluate_hand(played: list) -> HandEval:
    """42404f6 hand_eval.evaluate_hand(played) (jokers=None): detection, then Stone cards added as pures, then the
    scoring cards in played order. Cards: rust_shop_state.card adaptations (they carry `effect` and `name`)."""
    res = evaluate_poker_hand(played)
    detected, scoring = "NULL", []
    for ht in HAND_TYPE_ORDER:
        if res[ht]:
            detected, scoring = ht, list(res[ht][0])
            break
    have = {id(c) for c in scoring}
    for c in played:
        if id(c) not in have and _effect(c) == "Stone Card":
            scoring.append(c)
    order = {id(c): i for i, c in enumerate(played)}
    scoring.sort(key=lambda c: order.get(id(c), 999))
    return HandEval(detected, scoring, list(played))


# --- lookahead -------------------------------------------------------------
class Lookahead:
    def __init__(self, draws: int = 6, depth: int = 2, seed: int = 0, scorer=None):
        self.draws, self.depth = draws, depth
        self.scorer = scorer               # shop07 LH: another best_play (the honest view); None = best_play
        self.rng = np.random.default_rng(seed)

    def _draw_idx(self, n: int, k: int) -> np.ndarray:
        return self.rng.choice(n, size=min(k, n), replace=False)

    def draw(self, deck: list, k: int) -> tuple[list, list]:
        idx = self._draw_idx(len(deck), k)
        chosen = [deck[i] for i in idx]
        rest = [d for j, d in enumerate(deck) if j not in set(idx.tolist())]
        return chosen, rest

    def greedy_playout(self, live, hand: list, deck: list, hands_left: int, need: int) -> float:
        while hands_left > 0:
            c, s = (self.scorer or best_play)(live, hand, structural_combos(hand))
            need -= s
            if need <= 0:
                return 1.0
            hands_left -= 1
            if hands_left == 0:
                break
            new, deck = self.draw(deck, len(c))
            hand = [h for i, h in enumerate(hand) if i not in c] + new
        return 0.0

    def value(self, live, hand: list, deck: list, hands_left: int, discards_left: int, need: int, depth: int) -> float:
        best, s = (self.scorer or best_play)(live, hand, structural_combos(hand))
        if s >= need:
            return 1.0
        if hands_left == 0:
            return 0.0
        if depth == 0:
            return self.greedy_playout(live, hand, deck, hands_left, need)
        return max(v for _, v in self.options(live, hand, deck, hands_left, discards_left, need, depth, best, s))

    def options(self, live, hand, deck, hands_left, discards_left, need, depth, best, s):
        """(action, value) for playing the best combo and for each keep-set discard."""
        acts: list[tuple[tuple[str, tuple[int, ...]], float]] = []
        if hands_left - 1 == 0:
            v = 1.0 if s >= need else 0.0
        else:
            v = 0.0
            for _ in range(self.draws):
                new, rest = self.draw(deck, len(best))
                nh = [h for i, h in enumerate(hand) if i not in best] + new
                v += self.value(live, nh, rest, hands_left - 1, discards_left, need - s, depth - 1)
            v /= self.draws
        acts.append((("play", best), v))
        if discards_left > 0:
            for keep in keep_sets(hand, best):
                disc = tuple(i for i in range(len(hand)) if i not in keep)
                v = 0.0
                for _ in range(self.draws):
                    new, rest = self.draw(deck, len(disc))
                    nh = [hand[i] for i in keep] + new
                    v += self.value(live, nh, rest, hands_left, discards_left - 1, need, depth - 1)
                v /= self.draws
                acts.append((("discard", disc), v))
        return acts


# --- the policies ----------------------------------------------------------
class HandState:
    """What 42404f6's `hand_action` read off `prepare_state(raw_state)`: the hand and the deck (adapted, list order),
    chips still needed (`int(blind.chips) - int(chips)`), and the live `current_round` counters (scoring_view's
    `hands_left` / `discards_left`, pure_score.py:139-142)."""

    def __init__(self, cache) -> None:
        raw = snapshot_of(cache).raw
        self.hand, self.deck = list(raw["hand"]), list(raw["deck"])
        self.need = int(raw["blind"]["chips"]) - int(raw.get("chips", 0))
        cr = raw["current_round"]
        self.hands_left, self.discards_left = int(cr.get("hands_left", 0)), int(cr.get("discards_left", 0))


class ScriptedPlayer:
    def __init__(self, kind: str, draws: int = 6, depth: int = 2, seed: int = 0):
        self.kind = kind
        self.look = Lookahead(draws, depth, seed) if kind == "lookahead" else None
        self.env: RunWrapper | None = None

    def act(self) -> int:
        self.last_options = None           # set by the lookahead's hand decisions only
        table = self.env.action_table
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
        cache = self.env.cache
        st = HandState(cache)
        live = DecisionLive(cache)         # the search's nodes read the decision's one snapshot
        hand, need = st.hand, st.need
        forced = self.env.forced_card_index()  # Cerulean Bell: only combos with the forced card are legal
        ok = lambda t: forced is None or forced in tuple(t.card_target)  # noqa: E731
        offered_play = {tuple(t.card_target): i for i, t in enumerate(table) if t.action_type == ActionType.PlayHand and ok(t)}
        offered_disc = {tuple(t.card_target): i for i, t in enumerate(table) if t.action_type == ActionType.Discard and ok(t)}
        if self.kind == "menu-argmax":  # entry 19: play the scored menu's argmax, never discard
            from hand_features import compute_menu, score_structural
            menu = compute_menu(table, score_structural(cache, PLAYING_PHASE))
            legal = list(offered_play.values())
            return max(legal, key=lambda i: menu[i])
        best, s = best_play(live, hand, list(offered_play))
        if self.kind == "greedy":
            return offered_play[best]
        hands_left, discards_left = st.hands_left, st.discards_left
        if s >= need or discards_left == 0:
            return offered_play[best]
        if self.kind == "greedy-discard":
            played = [hand[i] for i in best]
            scoring = {id(c) for c in evaluate_hand(played).scoring_cards}
            keep = tuple(i for i in best if id(hand[i]) in scoring)
            if len(keep) < 2:  # a lone high card is not worth keeping
                keep = ()
            disc = tuple(i for i in range(len(hand)) if i not in keep)[:MAX_DISCARD]
            return self.pick_discard(offered_disc, disc, offered_play, best)
        # lookahead
        acts = self.look.options(live, hand, st.deck, hands_left, discards_left, need, self.look.depth, best, s)
        self.last_options = acts           # kept for record_teacher.py (option values); no effect on the choice
        (kind, target), v = max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))
        if kind == "play":
            return offered_play[best]
        return self.pick_discard(offered_disc, target, offered_play, best)

    @staticmethod
    def pick_discard(offered_disc, disc, offered_play, best) -> int:
        if disc in offered_disc:
            return offered_disc[disc]
        if offered_disc:
            want = set(disc)
            c = max(offered_disc, key=lambda k: (len(want & set(k)) - len(set(k) - want), -len(k)))
            return offered_disc[c]
        return offered_play[best]


# --- panel evaluation ------------------------------------------------------
def play_seeds(args: tuple) -> list[dict]:
    kind, seeds, draws, depth = args
    player = ScriptedPlayer(kind, draws, depth, seed=seeds[0])      # once per chunk (baselines.py:251)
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


def chunks_of(seeds: list[int], workers: int) -> list[list[int]]:
    """baselines.main's split: worker i plays seeds[i::workers]."""
    return [seeds[i::workers] for i in range(workers)]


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
    p.add_argument("--policy", choices=["greedy", "greedy-discard", "lookahead", "menu-argmax"], default="greedy")
    p.add_argument("--seeds", type=int, default=300)
    p.add_argument("--seed-offset", type=int, required=True, help="first game seed (no default: Stage 3 plays no panel)")
    p.add_argument("--workers", type=int, default=None, help="processes (default: scripts/machine.py recommendation)")
    p.add_argument("--draws", type=int, default=6)
    p.add_argument("--depth", type=int, default=2)
    p.add_argument("--out", required=True, help="JSON path, outside data/")
    args = p.parse_args()
    out = Path(args.out).resolve()
    if (ROOT / "data") in out.parents:
        raise SystemExit("--out may not be under data/ (Stage 3; Stage 4 owns the record paths)")
    from machine import resolve_workers
    args.workers = resolve_workers(args.workers)
    seeds = list(range(args.seed_offset, args.seed_offset + args.seeds))
    t0 = time.perf_counter()
    with Pool(args.workers) as pool:
        parts = pool.map(play_seeds, [(args.policy, c, args.draws, args.depth) for c in chunks_of(seeds, args.workers) if c])
    res = sorted((r for part in parts for r in part), key=lambda r: r["seed"])
    s = summarize(args.policy, res)
    s["wall_seconds"] = time.perf_counter() - t0
    s["draws"], s["depth"] = args.draws, args.depth
    print(f"{s['label']:>16s} | n={s['n']} | blinds {s['mean_blinds']:.2f} ± {s['blinds_ci']:.2f} (max {s['max_blinds']})"
          f" | ante {s['mean_ante']:.2f} ± {s['ante_ci']:.2f} (max {s['max_ante']}) | ante1 clear {100*s['ante1_clear']:.0f}%"
          f" | ante2 clear {100*s['ante2_clear']:.0f}% | win {100*s['win_rate']:.1f}% | steps {s['mean_steps']:.0f}"
          f" | dead ends {s['dead_ends']} | {s['wall_seconds']:.0f}s wall")
    print(f"{'':>16s}   histogram: {s['hist']}")
    out.write_text(json.dumps({"summary": s, "per_seed": res}, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
