"""shop07 arm LH: lookahead hand play from Ante 5 (notes/decisions/shop07_plan.md section 5; Sol plan r2.6, r3.4; Sol
code r1.1).

**Routing** (in `rust_scripted_shop.play_seed`): at every `selecting_hand` decision with `round_resets.ante >= 5` the
network decides first, as in arm A. If its choice is a PlayHand or a Discard, the lookahead's own PlayHand or Discard
replaces it, always (no fallback to the network's choice); any other choice (a consumable, a joker sale) is executed
as the network chose. Those steps stay agent steps. Antes 1-4 and every shop and pack decision are the network's. The
replacement must be legal under the agent's mask (Cerulean Bell's forced card included); anything else raises (an
invalid run).

**The lookahead** is `rust_baselines.Lookahead`'s search (draws 8, depth 2; `options`, `value`, `greedy_playout`) with
`ScriptedPlayer.hand_action`'s decision rules (play when the best play clears or no discard is left, else the best
option, ties to play; `pick_discard`), scored with an LH-specific context instead of the legacy one:
- **Its own copy of the decision** (`player_view`), the only input of the search and of every board: the decision's
  snapshot with (1) every face-down hand card replaced by `placeholder(card)`, a fixed card built from constants (a
  base 2 of Spades, no enhancement, edition or seal, inert ability values, plain costs and stickers, face up) that keeps
  only the card's sort id and its visible forced-selection flag (Cerulean Bell raises the forced card visibly); and
  (2) the deck sorted by `canonical_key` (rank, suit, enhancement, seal, edition, then the card's whole visible dict
  without its sort id). **Unknown cards** are therefore the same known placeholder whatever they hide: the search may
  play or discard them, scores them as the placeholder, and the hand keeps its live size and indices, so every table
  entry is open to the search and a choice is a live table index directly.
- **Honest view** (`rust_score.Scorer(view="honest")`): no counter edit, The Tooth charged by the engine (no
  face-down card is left in the copy for the view to drop). Each Scorer builds its board from the copy (the
  independent RNG forces rust_score's dict route; the API route, which would clone the live game, is never taken).
- **Independent previews**: `rust_score.rng_context("independent", seed_base(deal, k))` around each decision, with
  `seed_base(deal, k)` = deal x 10^12 + k x 10^7 (a decision taking 10^7 seeds or more stops the run); every board gets
  a fresh RNG built from its seed string alone, never from the live game's streams. The hypothetical draws use
  `np.random.default_rng([deal, k])`. `k` is the game's count of lookahead calls (from 0), so a choice depends on
  (deal, k) and the visible state only, not on the chunk, the worker or the resume order. The previous RNG mode and
  counter are restored afterwards, so the network's own menus (copy mode) are untouched.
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
                    "changed", "need", "hands_left", "discards_left", "n_face_down", "n_hand", "seeds", "seconds")
CARD_KEYS = frozenset({"ability", "added_to_deck", "base", "center", "costs", "debuff", "edition", "facing", "front",
                       "seal", "sort_id", "stickers"})
PLACEHOLDER = {
    "ability": {"bonus": 0, "d_size": 0, "extra": None, "extra_value": 0, "forced_selection": None, "h_dollars": 0,
                "h_mult": 0, "h_size": 0, "h_x_mult": 0, "hands_played_at_create": 0, "mult": 0, "p_dollars": 0,
                "perma_bonus": 0, "t_chips": 0, "t_mult": 0, "x_mult": 1},
    "added_to_deck": True,
    "base": {"face_nominal": 0, "id": 2, "nominal": 2, "original_value": "2", "suit": "Spades", "suit_nominal": 0.04,
             "suit_nominal_original": 0.004, "times_played": 0, "value": "2"},
    "center": "c_base", "costs": {"base_cost": 1, "cost": 1, "extra_cost": 0, "sell_cost": 1}, "debuff": False,
    "edition": None, "facing": "front", "front": "S_2", "seal": None,
    "stickers": {"eternal": False, "perish_tally": None, "perishable": False, "pinned": False, "rental": False}}


def config() -> dict[str, Any]:
    return {"version": VERSION, "from_ante": FROM_ANTE, "draws": DRAWS, "depth": DEPTH, "view": "honest",
            "rng": "independent, NOPEEK base deal*10^12 + k*10^7 (span asserted); draws default_rng([deal, k])",
            "deck": "canonical_key order", "face_down": "fixed placeholder (base 2 of Spades), sort id and forced flag kept",
            "placeholder": json.dumps(PLACEHOLDER, sort_keys=True),
            "routing": "network first; its PlayHand/Discard always replaced; other actions kept"}


def placeholder(c: dict[str, Any]) -> dict[str, Any]:
    """The fixed stand-in for a face-down hand card: only its sort id and visible forced-selection flag are kept. A card
    dict with a field this template does not know raises (it could carry hidden information)."""
    extra = set(c) - CARD_KEYS
    if extra:
        raise ValueError(f"LH placeholder: unknown card fields {sorted(extra)}")
    p = copy.deepcopy(PLACEHOLDER)
    p["sort_id"] = c["sort_id"]
    p["ability"]["forced_selection"] = (c.get("ability") or {}).get("forced_selection")
    return p


def canonical_key(c: dict[str, Any]) -> tuple:
    """A total order on visible card attributes (no sort id, no position)."""
    base = c.get("base") or {}
    rest = {k: v for k, v in c.items() if k != "sort_id"}
    return (int(base.get("id", 0) or 0), str(base.get("suit", "")), str(c.get("center", "")), str(c.get("seal") or ""),
            json.dumps(c.get("edition"), sort_keys=True), json.dumps(rest, sort_keys=True, default=str))


def player_view(d: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """(the lookahead's copy of snapshot `d`, the number of face-down hand cards): face-down hand cards replaced by
    `placeholder`, the deck in canonical order. `d` is not changed."""
    v = copy.deepcopy(d)
    hand = v["areas"]["hand"]
    down = [i for i, c in enumerate(hand) if c.get("facing") == "back"]
    for i in down:
        hand[i] = placeholder(hand[i])
    v["areas"]["deck"] = sorted(v["areas"]["deck"], key=canonical_key)
    return v, len(down)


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
        self.deal, self.k, self.seeds_used = 0, 0, 0
        self.counts = {"decisions": 0, "replaced": 0, "changed": 0, "face_down": 0}
        self.log: list[dict] = []

    def start(self, deal: int) -> None:
        self.deal, self.k = int(deal), 0
        self.counts = {k: 0 for k in self.counts}
        self.log = []

    @staticmethod
    def routed(phase: str, d: dict[str, Any] | None, net_type: int) -> bool:
        return phase == PHASE and d is not None and int(d["round_resets"]["ante"]) >= FROM_ANTE and net_type in (PLAY, DISCARD)

    def choose(self, rw, d: dict[str, Any], table: list, mask) -> int:
        """The lookahead's table index for this decision. Pure with respect to the live game: everything is read from
        `d` (the decision snapshot) through `player_view`; the live game is cloned for boards only."""
        import rust_score as rs
        from rust_baselines import ScriptedPlayer
        from rust_shop_state import card
        view, n_down = player_view(d)
        k = self.k
        self.k += 1
        self.n_face_down = n_down
        hand = [card(c) for c in view["areas"]["hand"]]
        deck = [card(c) for c in view["areas"]["deck"]]
        need = int(view["blind"]["chips"]) - int(view["game"].get("chips", 0))
        cr = view["current_round"]
        hands_left, discards_left = int(cr.get("hands_left", 0)), int(cr.get("discards_left", 0))
        forced = rw.forced_card_index()
        ok = lambda t: forced is None or forced in tuple(t.card_target)  # noqa: E731
        offered_play = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == PLAY and mask[j] and ok(t)}
        offered_disc = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == DISCARD and mask[j] and ok(t)}
        if not offered_play:
            raise AssertionError("LH: no legal PlayHand at a routed decision")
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

    def note(self, seed: int, step: int, k: int, d: dict, table: list, a_net: int, a_lh: int, seconds: float) -> None:
        t = lambda i: (int(table[i].action_type), " ".join(map(str, table[i].card_target or ())))  # noqa: E731
        self.counts["decisions"] += 1
        self.counts["replaced"] += 1
        self.counts["changed"] += int(a_lh != a_net)
        self.counts["face_down"] += int(self.n_face_down > 0)
        cr = d["current_round"]
        self.log.append({"seed": seed, "step": step, "k": k, "ante": int(d["round_resets"]["ante"]),
                         "blind_key": (d.get("blind") or {}).get("key", ""), "net_type": t(a_net)[0],
                         "net_targets": t(a_net)[1], "lh_type": t(a_lh)[0], "lh_targets": t(a_lh)[1],
                         "changed": int(a_lh != a_net),
                         "need": int(d["blind"]["chips"]) - int(d["game"].get("chips", 0)),
                         "hands_left": int(cr.get("hands_left", 0)), "discards_left": int(cr.get("discards_left", 0)),
                         "n_face_down": self.n_face_down, "n_hand": len(d["areas"]["hand"]), "seeds": self.seeds_used,
                         "seconds": round(seconds, 3)})

    def row_fields(self) -> dict[str, int]:
        return {f"lh_{k}": v for k, v in self.counts.items()}


# ================================================================================================ LH v2 (shop09)
# Plan notes/decisions/shop09_plan.md section 3: LH read the same hidden channels as obs v1 (the exact draw pile under
# gate F, the real joker order under Acorn, a canonical key over the whole card dict, deal-seeded draws and previews).
# LH v2 steps aside (the network's choice stands) while gate F or J is on or the Stone preview suppression applies
# (scripts/public_view.py), orders the deck by the shared public key with private fields scrubbed from its copy, and
# seeds its draws and previews from a fixed per-game constant and k only. v1 above is unchanged (its tests and
# identities pin it).
VERSION_V2 = 2
LH_SEED = 909_509                       # the per-game constant (not the deal)
STONE_BASE = {"face_nominal": 0, "id": 2, "nominal": 2, "original_value": "2", "suit": "Spades", "suit_nominal": 0.04,
              "suit_nominal_original": 0.004, "times_played": 0, "value": "2"}


def config_v2() -> dict[str, Any]:
    return {"version": VERSION_V2, "from_ante": FROM_ANTE, "draws": DRAWS, "depth": DEPTH, "view": "honest",
            "rng": f"independent, NOPEEK base {LH_SEED}*10^12 + k*10^7 (span asserted); draws default_rng([{LH_SEED}, k])",
            "deck": "public_view.public_key order, private fields scrubbed",
            "step_aside": "gate F, gate J, Stone preview suppression (public_view.scores_allowed)",
            "candidates": "public_view.structural_combos_v2 / keep_sets_v2",
            "stone_base": json.dumps(STONE_BASE, sort_keys=True),
            "routing": "network first; its PlayHand/Discard replaced unless LH steps aside; other actions kept"}


def scrub(c: dict[str, Any]) -> dict[str, Any]:
    """A card dict with its private fields fixed: times_played 0, original-suit metadata from the current suit, a
    Stone's hidden base replaced by STONE_BASE."""
    c = copy.deepcopy(c)
    b = c.get("base")
    if b:
        if c.get("center") == "m_stone":
            c["base"] = copy.deepcopy(STONE_BASE)
            c["front"] = "S_2"
        else:
            b["times_played"] = 0
            b["suit_nominal_original"] = round(float(b.get("suit_nominal", 0)) / 10, 6)
    return c


def player_view_v2(d: dict[str, Any]) -> dict[str, Any]:
    """LH v2's copy of snapshot `d`: every playing card scrubbed, the deck sorted by the public key. `d` is unchanged.
    Raises on a face-down hand card (LH v2 runs only with gate F off, where the fail-closed rule forbids one)."""
    from public_view import public_key
    v = copy.deepcopy(d)
    areas = v["areas"]
    if any(c.get("facing") == "back" for c in areas["hand"]):
        raise AssertionError("LH v2: a face-down hand card outside gate F")
    for name in ("hand", "deck", "discard", "play"):
        if name in areas:
            areas[name] = [scrub(c) for c in areas[name]]
    areas["deck"] = sorted(areas["deck"], key=public_key)
    return v


def step_aside_reason(game: Any, hand: list) -> str:
    """'' when LH v2 may decide, else why it steps aside (gate F, gate J, Stone suppression)."""
    import public_view as pv
    f_on, j_on = pv.gate_f(game), pv.gate_j(game)
    if f_on:
        return "gate_f"
    if j_on:
        return "gate_j"
    if not pv.scores_allowed(game, hand, f_on, j_on):
        return "suppressed"
    return ""


class LookaheadV2:
    """rust_baselines.Lookahead's search with the v2 candidate and keep-set helpers (its draw is the same)."""

    def __new__(cls, draws: int, depth: int, seed: int = 0):
        import rust_baselines as rb
        import public_view as pv

        class _L(rb.Lookahead):
            def greedy_playout(self, live, hand, deck, hands_left, need):
                while hands_left > 0:
                    c, s = self.scorer(live, hand, pv.structural_combos_v2(hand))
                    need -= s
                    if need <= 0:
                        return 1.0
                    hands_left -= 1
                    if hands_left == 0:
                        break
                    new, deck = self.draw(deck, len(c))
                    hand = [h for i, h in enumerate(hand) if i not in c] + new
                return 0.0

            def value(self, live, hand, deck, hands_left, discards_left, need, depth):
                best, s = self.scorer(live, hand, pv.structural_combos_v2(hand))
                if s >= need:
                    return 1.0
                if hands_left == 0:
                    return 0.0
                if depth == 0:
                    return self.greedy_playout(live, hand, deck, hands_left, need)
                return max(v for _, v in self.options(live, hand, deck, hands_left, discards_left, need, depth, best, s))

            def options(self, live, hand, deck, hands_left, discards_left, need, depth, best, s):
                acts = []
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
                    for keep in pv.keep_sets_v2(hand, best):
                        disc = tuple(i for i in range(len(hand)) if i not in keep)
                        v = 0.0
                        for _ in range(self.draws):
                            new, rest = self.draw(deck, len(disc))
                            nh = [hand[i] for i in keep] + new
                            v += self.value(live, nh, rest, hands_left, discards_left - 1, need, depth - 1)
                        v /= self.draws
                        acts.append((("discard", disc), v))
                return acts
        return _L(draws, depth, seed, scorer=honest_best_play)


class LookaheadHandV2(LookaheadHand):
    """LH v2 for one game. `choose` returns None when LH steps aside (the network's choice stands)."""

    def __init__(self, draws: int = DRAWS, depth: int = DEPTH) -> None:
        super().__init__(draws, depth)
        self.look = LookaheadV2(draws, depth)
        self.counts["stepped_aside"] = 0
        self.last_reason = ""
        self.last_options: list = []
        self.last_best: tuple = ((), -1)

    def start(self, deal: int) -> None:
        super().start(deal)          # the deal is kept for the log only; no seed reads it

    @staticmethod
    def _view(d: dict[str, Any]) -> dict[str, Any]:
        return player_view_v2(d)

    def choose(self, rw, d: dict[str, Any], table: list, mask):
        import rust_score as rs
        from rust_baselines import ScriptedPlayer
        from rust_shop_state import card
        from hand_features import any_phase_hand
        game = rw.cache.game
        reason = step_aside_reason(game, list(any_phase_hand(rw.cache)))
        self.last_reason, self.last_options, self.last_best = reason, [], ((), -1)
        k = self.k
        self.k += 1
        self.n_face_down = 0
        if reason:
            self.counts["stepped_aside"] += 1
            return None
        view = self._view(d)          # player_view_v2 (shop20's peek diagnostic overrides it)
        hand = [card(c) for c in view["areas"]["hand"]]
        deck = [card(c) for c in view["areas"]["deck"]]
        need = int(view["blind"]["chips"]) - int(view["game"].get("chips", 0))
        cr = view["current_round"]
        hands_left, discards_left = int(cr.get("hands_left", 0)), int(cr.get("discards_left", 0))
        forced = rw.forced_card_index()
        ok = lambda t: forced is None or forced in tuple(t.card_target)  # noqa: E731
        offered_play = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == PLAY and mask[j] and ok(t)}
        offered_disc = {tuple(t.card_target): j for j, t in enumerate(table) if int(t.action_type) == DISCARD and mask[j] and ok(t)}
        if not offered_play:
            raise AssertionError("LH: no legal PlayHand at a routed decision")
        live = ViewLive(game, view)
        self.look.rng = np.random.default_rng([LH_SEED, k])
        with rs.rng_context("independent", seed_base(LH_SEED, k)) as used:
            best, s = honest_best_play(live, hand, list(offered_play))
            self.last_best = (best, s)
            if s >= need or discards_left == 0:
                out = offered_play[best]
            else:
                acts = self.look.options(live, hand, deck, hands_left, discards_left, need, self.look.depth, best, s)
                self.last_options = [((kind, tuple(t)), v) for (kind, t), v in acts]
                (kind, target), _ = max(acts, key=lambda kv: (kv[1], kv[0][0] == "play"))
                out = offered_play[best] if kind == "play" else ScriptedPlayer.pick_discard(offered_disc, target, offered_play, best)
        assert used["used"] < SEED_SPAN, f"LH: {used['used']} preview seeds in one decision (span {SEED_SPAN})"
        self.seeds_used = used["used"]
        return out


# ================================================================================================ shop20 facts variants
# shop20 facts (notes/decisions/rust_port/shop20/facts/facts.md, Part B): LH v2 with its own budget, start ante, or (a
# labelled DIAGNOSTIC, never a recorded agent row) peeking at the true draw order. The module constants and
# LookaheadHandV2 above are unchanged, so LH2AO's identity (config_v2) stays pinned; each variant has its own config.
PEEK_END = "back"                       # jackdaw's Draw::Next takes the deck list's last card first (area.rs draw_cards)


def config_v2_variant(draws: int, depth: int, from_ante: int, peek: bool = False, to_ante: int = 8) -> dict[str, Any]:
    c = config_v2()
    c.update({"draws": int(draws), "depth": int(depth), "from_ante": int(from_ante), "to_ante": int(to_ante),
              "variant": "shop20 facts: LH v2 with its own draws / depth / ante range; log rows add best_value "
                         "(max searched option value, -1 without a search) and best_score"})
    if peek:
        c.update({"peek": f"DIAGNOSTIC: the search's draws are the live deck's true next cards ({PEEK_END} of the "
                          "snapshot's deck list first), deterministic; never a recorded agent row",
                  "deck": "true draw order (scrubbed cards)"})
    return c


def peek_view(d: dict[str, Any]) -> dict[str, Any]:
    """player_view_v2 without the public-key sort: the deck in true draw order, the next card first."""
    v = copy.deepcopy(d)
    areas = v["areas"]
    if any(c.get("facing") == "back" for c in areas["hand"]):
        raise AssertionError("LH v2: a face-down hand card outside gate F")
    for name in ("hand", "deck", "discard", "play"):
        if name in areas:
            areas[name] = [scrub(c) for c in areas[name]]
    if PEEK_END == "back":
        areas["deck"] = list(reversed(areas["deck"]))
    return v


def peek_draw(deck: list, k: int) -> tuple[list, list]:
    """The deterministic draw of the peek search: the first k cards of a deck in true draw order."""
    return deck[:k], deck[k:]


class LookaheadHandV2Var(LookaheadHandV2):
    """shop20 facts: LookaheadHandV2 with its own draws, depth and start ante, optionally peeking (diagnostic).

    The peek search's draws are deterministic (draws must be 1). Every routed decision also checks the last decision's
    prediction where it can: within the same blind and after exactly one play or discard, the cards that entered the
    hand are compared with the back and the front of the previous snapshot's deck list (counters `draw_checked`,
    `draw_back`, `draw_front`; any variant, so the convention is measured, not assumed)."""

    def __init__(self, draws: int = DRAWS, depth: int = DEPTH, from_ante: int = FROM_ANTE, peek: bool = False,
                 to_ante: int = 8) -> None:
        if peek and draws != 1:
            raise ValueError("the peek search is deterministic: draws must be 1")
        super().__init__(draws, depth)
        self.from_ante, self.peek, self.to_ante = int(from_ante), bool(peek), int(to_ante)
        if self.peek:
            self.look.draw = peek_draw
        self.counts.update({"draw_checked": 0, "draw_back": 0, "draw_front": 0})
        self._prev = None

    def start(self, deal: int) -> None:
        super().start(deal)
        self.counts.update({"draw_checked": 0, "draw_back": 0, "draw_front": 0})
        self._prev = None

    def routed(self, phase: str, d: dict[str, Any] | None, net_type: int) -> bool:
        return phase == PHASE and d is not None and self.from_ante <= int(d["round_resets"]["ante"]) <= self.to_ante \
            and net_type in (PLAY, DISCARD)

    def note(self, seed: int, step: int, k: int, d: dict, table: list, a_net: int, a_lh: int, seconds: float) -> None:
        super().note(seed, step, k, d, table, a_net, a_lh, seconds)
        self.log[-1]["best_value"] = round(max((v for _, v in self.last_options), default=-1.0), 6)
        self.log[-1]["best_score"] = float(self.last_best[1])

    def _view(self, d: dict[str, Any]) -> dict[str, Any]:
        return peek_view(d) if self.peek else player_view_v2(d)

    def _check_draws(self, d: dict[str, Any]) -> None:
        cr = d["current_round"]
        key = (int(d["round_resets"]["ante"]), (d.get("blind") or {}).get("key", ""))
        left = int(cr.get("hands_left", 0)) + int(cr.get("discards_left", 0))
        hand = [int(c["sort_id"]) for c in d["areas"]["hand"]]
        deck = [int(c["sort_id"]) for c in d["areas"]["deck"]]
        p = self._prev
        if p is not None and p[0] == key and p[1] == left + 1:
            new = set(hand) - p[2]
            n = len(new)
            if n:
                self.counts["draw_checked"] += 1
                self.counts["draw_back"] += int(set(p[3][-n:]) == new)
                self.counts["draw_front"] += int(set(p[3][:n]) == new)
        self._prev = (key, left, set(hand), deck)

    def choose(self, rw, d: dict[str, Any], table: list, mask):
        self._check_draws(d)
        return super().choose(rw, d, table, mask)
