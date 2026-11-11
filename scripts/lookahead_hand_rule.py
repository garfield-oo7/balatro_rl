"""shop07 arm LH: lookahead hand play from Ante 5 (notes/decisions/shop07_plan.md section 5; Sol plan r2.6, r3.4).

**Routing** (in `rust_scripted_shop.play_seed`): at every `selecting_hand` decision with `round_resets.ante >= 5` the
network decides first, as in arm A. If its choice is a PlayHand or a Discard, the lookahead's own PlayHand or Discard
replaces it; any other choice (a consumable, a joker sale) is executed as the network chose. Those steps stay agent
steps. Antes 1-4 and every shop and pack decision are the network's. The replacement must be legal under the agent's
mask (Cerulean Bell's forced card included); anything else raises (an invalid run).

**The lookahead** is `rust_baselines.ScriptedPlayer("lookahead")`'s decision (draws 8, depth 2; the same `options`
search, `keep_sets`, `pick_discard` and the play-if-it-clears / play-without-discards rules) with an LH-specific scoring
context instead of the legacy one:
- **Honest view** (`rust_score.Scorer(view="honest")`): no counter edit, The Tooth charged by the engine, no
  face-down cards on the board.
- **Its own copy of the decision** (`player_view`): the decision's snapshot with (1) every face-down hand card removed
  and (2) the deck sorted by `canonical_key` (rank, suit, enhancement, seal, edition, then the card's whole visible
  dict without its sort id). This copy is the only input of the search and of every board: the root hand is the
  face-up hand, `Lookahead.draw` draws from the canonical deck, and each Scorer builds its board from the copy (the
  independent RNG forces rust_score's dict route; the API route, which would clone the live game, is never taken).
  **Unknown cards** are therefore absent: a face-down card is never played or discarded by the search, never scored,
  and not counted in any tally, the honest view's own treatment. A play or discard is mapped back to live hand
  indices through the face-up positions. When the hand holds no face-up card, LH keeps the network's choice
  (counted, `no_visible`).
- **Independent previews**: rust_score's "independent" RNG mode around each decision, its NOPEEK counter started at
  `seed_base(deal, k)` = deal x 10^12 + k x 10^7 (a decision taking 10^7 seeds or more stops the run); every board gets a fresh RNG built from its seed string alone, never from the live game's
  streams. The hypothetical draws use `np.random.default_rng([deal, k])`. `k` is the game's count of lookahead calls,
  so a choice depends on (deal, k) and the visible state only, not on the chunk, the worker or the resume order.
  The module's previous RNG mode and counter are restored in `finally`, so the network's own menus (copy mode)
  are untouched.
- **Isolation**: the live game's state hash, the env's table generator, the global numpy / Python / torch generators
  and the RunWrapper's counters are asserted unchanged around every call (`rust_scripted_shop.isolation_state`).
"""
from __future__ import annotations

import copy
import json
from typing import Any

import numpy as np

VERSION = 1
FROM_ANTE = 5
DRAWS, DEPTH = 8, 2
PLAY, DISCARD = 0, 1
PHASE = "selecting_hand"
DECISION_COLUMNS = ("seed", "step", "k", "ante", "blind_key", "net_type", "net_targets", "lh_type", "lh_targets",
                    "changed", "need", "hands_left", "discards_left", "n_visible", "n_hand", "seconds")


def config() -> dict[str, Any]:
    return {"version": VERSION, "from_ante": FROM_ANTE, "draws": DRAWS, "depth": DEPTH, "view": "honest",
            "rng": "independent, NOPEEK base deal*10^12 + k*10^7 (span asserted); draws default_rng([deal, k])",
            "deck": "canonical_key order", "face_down": "removed from the lookahead's copy (absent)",
            "routing": "network first; its PlayHand/Discard replaced; other actions kept",
            "no_visible": "network's choice kept"}


def canonical_key(c: dict[str, Any]) -> tuple:
    """A total order on visible card attributes (no sort id, no position)."""
    base = c.get("base") or {}
    rest = {k: v for k, v in c.items() if k != "sort_id"}
    return (int(base.get("id", 0) or 0), str(base.get("suit", "")), str(c.get("center", "")), str(c.get("seal") or ""),
            json.dumps(c.get("edition"), sort_keys=True), json.dumps(rest, sort_keys=True, default=str))


def player_view(d: dict[str, Any]) -> tuple[dict[str, Any], list[int]]:
    """(the lookahead's copy of snapshot `d`, the live hand indices of its hand cards): face-down hand cards removed,
    the deck in canonical order. `d` is not changed."""
    v = copy.deepcopy(d)
    hand = v["areas"]["hand"]
    visible = [i for i, c in enumerate(hand) if c.get("facing") != "back"]
    v["areas"]["hand"] = [hand[i] for i in visible]
    v["areas"]["deck"] = sorted(v["areas"]["deck"], key=canonical_key)
    return v, visible


SEED_SPAN = 10**7                      # NOPEEK seeds reserved per decision (asserted)


def seed_base(deal: int, k: int) -> int:
    return int(deal) * 10**12 + int(k) * SEED_SPAN


class ViewLive:
    """A `rust_baselines.DecisionLive` over the lookahead's copy: every node's board dict comes from the copy, and the
    live game is only used for `clone()` (then `replace_state` with the copy's dict) and the guard's `state_hash`."""

    def __new__(cls, game: Any, d: dict[str, Any]):
        from rust_baselines import DecisionLive

        class _V(DecisionLive):
            def __init__(self, game_: Any, d_: dict[str, Any]) -> None:  # noqa: D107 (no cache: the copy is the input)
                self.cache, self.game, self.snap = None, game_, d_
        return _V(game, d)


def honest_best_play(live: Any, hand: list, combos: list[tuple[int, ...]]) -> tuple[tuple[int, ...], int]:
    """rust_baselines.best_play with the honest view (one Scorer per call)."""
    from rust_baselines import DecisionLive
    from rust_score import Scorer
    scorer = Scorer(live.node(hand) if isinstance(live, DecisionLive) else live, hand, view="honest")
    best, best_s = combos[0], -1
    for c in combos:
        s = scorer.total(c)
        if s > best_s:
            best, best_s = c, s
    return best, best_s


def honest_lookahead(draws: int, depth: int, seed: int = 0):
    """`rust_baselines.Lookahead` (its own search code) scoring every node with `honest_best_play`."""
    import rust_baselines as rb
    return rb.Lookahead(draws, depth, seed, scorer=honest_best_play)


class LookaheadHand:
    """The LH decision maker for one game (`start(deal)` per game)."""

    def __init__(self, draws: int = DRAWS, depth: int = DEPTH) -> None:
        self.look = honest_lookahead(draws, depth)
        self.deal, self.k = 0, 0
        self.counts = {"decisions": 0, "replaced": 0, "changed": 0, "no_visible": 0}
        self.log: list[dict] = []

    def start(self, deal: int) -> None:
        self.deal, self.k = int(deal), 0
        self.counts = {k: 0 for k in self.counts}
        self.log = []

    @staticmethod
    def routed(phase: str, d: dict[str, Any] | None, net_type: int) -> bool:
        return phase == PHASE and d is not None and int(d["round_resets"]["ante"]) >= FROM_ANTE and net_type in (PLAY, DISCARD)

    def choose(self, rw, d: dict[str, Any], table: list, mask) -> int | None:
        """The lookahead's table index for this decision (None: no face-up card, keep the network's). Pure with
        respect to the live game: everything is read from `d` (the decision snapshot) through `player_view`."""
        import rust_score as rs
        from rust_baselines import ScriptedPlayer
        view, visible = player_view(d)
        k = self.k
        self.k += 1
        if not visible:
            self.counts["no_visible"] += 1
            return None
        from rust_shop_state import card
        hand = [card(c) for c in view["areas"]["hand"]]
        deck = [card(c) for c in view["areas"]["deck"]]
        need = int(view["blind"]["chips"]) - int(view["game"].get("chips", 0))
        cr = view["current_round"]
        hands_left, discards_left = int(cr.get("hands_left", 0)), int(cr.get("discards_left", 0))
        pos = {li: vi for vi, li in enumerate(visible)}                 # live hand index -> view hand index
        forced = rw.forced_card_index()
        ok = lambda t: (forced is None or forced in tuple(t.card_target)) and all(i in pos for i in t.card_target)  # noqa: E731
        offered_play = {tuple(pos[i] for i in t.card_target): j for j, t in enumerate(table)
                        if int(t.action_type) == PLAY and mask[j] and ok(t)}
        offered_disc = {tuple(pos[i] for i in t.card_target): j for j, t in enumerate(table)
                        if int(t.action_type) == DISCARD and mask[j] and ok(t)}
        if not offered_play:
            self.counts["no_visible"] += 1
            return None
        live = ViewLive(rw.cache.game, view)
        self.look.rng = np.random.default_rng([self.deal, k])
        with rs.rng_context("independent", seed_base(self.deal, k)) as used:
            best, s = honest_best_play(live, hand, list(offered_play))
            if s >= need or discards_left == 0:
                out = offered_play[best]
            else:
                acts = self.look.options(live, hand, deck, hands_left, discards_left, need, self.look.depth, best, s)
                (kind, target), _ = max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))
                out = offered_play[best] if kind == "play" else ScriptedPlayer.pick_discard(offered_disc, target, offered_play, best)
        assert used["used"] < SEED_SPAN, f"LH: {used['used']} preview seeds in one decision (span {SEED_SPAN})"
        self.seeds_used = used["used"]
        return out

    def note(self, seed: int, step: int, k: int, d: dict, table: list, a_net: int, a_lh: int | None, n_visible: int,
             seconds: float) -> None:
        t = lambda i: (int(table[i].action_type), " ".join(map(str, table[i].card_target or ())))  # noqa: E731
        self.counts["decisions"] += 1
        if a_lh is None:
            return
        self.counts["replaced"] += 1
        self.counts["changed"] += int(a_lh != a_net)
        cr = d["current_round"]
        self.log.append({"seed": seed, "step": step, "k": k, "ante": int(d["round_resets"]["ante"]),
                         "blind_key": (d.get("blind") or {}).get("key", ""), "net_type": t(a_net)[0],
                         "net_targets": t(a_net)[1], "lh_type": t(a_lh)[0], "lh_targets": t(a_lh)[1],
                         "changed": int(a_lh != a_net),
                         "need": int(d["blind"]["chips"]) - int(d["game"].get("chips", 0)),
                         "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0)),
                         "n_visible": n_visible, "n_hand": len(d["areas"]["hand"]), "seconds": round(seconds, 3)})

    def row_fields(self) -> dict[str, int]:
        return {f"lh_{k}": v for k, v in self.counts.items()}
