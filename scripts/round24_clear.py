"""Round 24 facts pass 2 (notes/decisions/rust_port/round24/facts2_plan.md sections 3-5): the engine's clear rate of a
shop board under a fixed public policy, and the candidate boards at a captured rule-R exit.

- `sanitize(d, seed)`: the deck becomes R's scrubbed public pool (`replacement_rule.pool_of`), the RNG a fresh one
  from `seed` (deal-independent), so neither the live deck order nor the live RNG can reach a result.
- `candidates(d, ...)`: no-trade, R's eligible pairs (R's rules), the wide set (any key class, affordable, reserve
  reported) and buy-only into a free slot, each a post-move shop dict built on the sanitized dict.
- `clear_rate(board, seeds)`: per seed, the board's RNG is re-seeded, the engine steps NextRound and SelectBlind (the
  next scheduled blind with all its effects) and plays the round with `policy_step` until `round_eval` (cleared) or
  `game_over` (lost).
"""
from __future__ import annotations

import copy
import itertools
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np  # noqa: E402

import owner_habits_rule as ohr  # noqa: E402
import public_view as pv  # noqa: E402
import replacement_rule as rao  # noqa: E402
import rust_score as rs  # noqa: E402
import rust_shop_state as rs3  # noqa: E402
from jackdaw.engine.actions import Discard, PlayHand  # noqa: E402

COMBOS = {n: [c for k in range(1, 6) for c in itertools.combinations(range(n), k)] for n in range(1, 16)}
MAX_ROUND_STEPS = 60


class Unsupported(RuntimeError):
    """A board or move the pass does not model (counted per stratum, never dropped silently)."""


def reseed(d: dict[str, Any], seed: str) -> dict[str, Any]:
    s = dict(d)
    s["rng"] = rs.fresh_rng(seed)
    s["run"] = dict(d["run"], seed=seed)
    return s


def sanitize(d: dict[str, Any], seed: str = "R24SAN") -> dict[str, Any]:
    """A deep copy of shop snapshot `d` with the deck replaced by the public pool and a fresh RNG."""
    bad = rao.invariant_failures(d)
    if bad:
        raise Unsupported("shop base: " + "; ".join(bad))
    s = copy.deepcopy(d)
    s["areas"]["deck"] = rao.pillar_pool(rao.pool_of(s))   # ties broken by played_this_ante too (Sol r2 finding 4)
    return reseed(s, seed)


def _legal(g, name: str) -> list:
    return [a for a in g.legal_actions() if type(a).__name__ == name]


def enter(board: dict[str, Any], seed: str):
    """The engine game at the first hand decision of the next blind (NextRound, SelectBlind); the board's own RNG
    (already seeded per sample by `sample`)."""
    g = rs.game_from_dict(board)
    nr = _legal(g, "NextRound")
    if not nr:
        raise Unsupported("NextRound not legal")
    g.step(nr[0])
    sel = _legal(g, "SelectBlind")
    if not sel:
        raise Unsupported(f"no SelectBlind after NextRound (phase {g.to_dict()['phase']})")
    g.step(sel[0])
    return g


def policy_step(g, e: dict[str, Any], preview_seed: str) -> tuple[str, tuple[int, ...]]:
    """The previews run on a copy of the visible state re-seeded with `preview_seed` (one per decision, shared by all
    combos), so a preview never reveals the roll the stepped action will get on the round's own RNG (Sol r2 finding 1).
    Plan section 3.3: preview every 1-5 card combo; play the best (ties: fewer cards, then first) when it clears the
    rest, no discard is left, or best x hands left reaches the rest; else discard up to 5 cards outside the best combo,
    lowest rank first; none outside: play."""
    hand = e["areas"]["hand"]
    n = len(hand)
    cr = e["current_round"]
    need = float(e["blind"]["chips"]) - float(e["game"]["chips"])
    forced = [i for i, c in enumerate(hand) if (c.get("ability") or {}).get("forced_selection")]
    cs = [c for c in COMBOS[n] if all(i in c for i in forced)]                 # The Bell's forced card (Sol r3 finding 6)
    pg = rs.game_from_dict(reseed(e, preview_seed))
    tot = [int(pg.preview_play(c).total) for c in cs]
    bi = max(range(len(cs)), key=lambda i: (tot[i], -len(cs[i]), -i))
    if tot[bi] >= need or int(cr["discards_left"]) <= 0 or tot[bi] * int(cr["hands_left"]) >= need:
        return "play", cs[bi]
    rest = sorted((i for i in range(n) if i not in cs[bi] and i not in forced), key=lambda i: (int(hand[i]["base"]["id"]), i))[:5]
    return ("discard", tuple(rest)) if rest else ("play", cs[bi])


def play_round(g, seed: str) -> dict[str, Any]:
    e = g.to_dict()
    entry = {"blind": e["blind"].get("key"), "chips_target": e["blind"].get("chips"),
             "hands": int(e["current_round"]["hands_left"]), "discards": int(e["current_round"]["discards_left"]),
             "hand_size": int(e["game"]["hand_size"]), "dollars": int(e["game"]["dollars"]),
             "jokers": [str(j.get("center")) for j in e["areas"]["jokers"]]}
    plays = discards = 0
    for t in range(MAX_ROUND_STEPS):
        if e["phase"] != "selecting_hand":
            if e["phase"] not in ("round_eval", "game_over"):
                raise Unsupported(f"round ended in phase {e['phase']}")
            reached = float(e["game"]["chips"]) >= float(entry["chips_target"])
            return {**entry, "cleared": e["phase"] == "round_eval", "end_phase": e["phase"], "reached": reached,
                    "saved": e["phase"] == "round_eval" and not reached,       # Mr. Bones (Sol r2 finding 5)
                    "chips": e["game"]["chips"], "plays": plays, "discards_used": discards}
        kind, idx = policy_step(g, e, f"{seed}/P{t}")
        g.step(PlayHand(card_indices=idx) if kind == "play" else Discard(card_indices=idx))
        plays += kind == "play"
        discards += kind == "discard"
        e = g.to_dict()
    raise Unsupported("round did not end")


def sample(s: dict[str, Any], move: dict[str, Any] | None, seed: str) -> dict[str, Any]:
    """One sample: the sanitized shop dict re-seeded with `seed`, the move applied on it (so a move with a random
    effect is rebuilt per sample), AO's order, then the next blind entered and played. A move refused on this sample
    falls back to the no-trade board (`refused` set; Sol r2 finding 3)."""
    base = reseed(s, seed)
    refused = ""
    board = base
    if move is not None:
        try:
            board = apply(base, move)
        except Exception as ex:  # noqa: BLE001 (counted)
            refused, board = f"{type(ex).__name__}: {ex}"[:120], base
    r = play_round(enter(ao_ordered(board), seed), seed)
    r["refused"] = refused
    return r


def apply(base: dict[str, Any], m: dict[str, Any]) -> dict[str, Any]:
    if m["kind"] == "sell_buy":
        return rao.preflight(base, m["i"], m["buy_sid"], m["a"])
    return buy_only(base, m["buy_sid"])


def clear_rate(s: dict[str, Any], move: dict[str, Any] | None, seeds: list[str]) -> tuple[np.ndarray, list[dict]]:
    """Per-seed cleared flags (1/0) and the per-sample records."""
    recs = [sample(s, move, k) for k in seeds]
    return np.array([1.0 if r["cleared"] else 0.0 for r in recs]), recs


# ------------------------------------------------------------------------------------------------ candidate boards
def buy_only(d: dict[str, Any], c_sid: int) -> dict[str, Any]:
    """BuyCard of offer `c_sid` into a free slot on a throwaway game; the post-move dict."""
    g = rs.game_from_dict(d)
    k = next((k for k, c in enumerate(g.shop_jokers) if int(c.sort_id) == int(c_sid)), None)
    if k is None:
        raise rao.PreflightFail(f"offer {c_sid} not in the shop")
    n0, dollars = len(d["areas"]["jokers"]), int(d["game"]["dollars"])
    g.step(["BuyCard", int(k)])
    post = rs.game_to_dict(g)
    if int(c_sid) not in [int(j["sort_id"]) for j in post["areas"]["jokers"]] or len(post["areas"]["jokers"]) != n0 + 1:
        raise rao.PreflightFail("buy-only: joker not held")
    if post.get("phase") != rao.PHASE:
        raise rao.PreflightFail(f"buy-only phase {post.get('phase')}")
    if int(post["game"]["dollars"]) > dollars:
        raise rao.PreflightFail("buy-only: money rose")
    return post


def ao_ordered(post: dict[str, Any]) -> dict[str, Any]:
    jk, _ = rao.ao_order(post)
    out = dict(post)
    out["areas"] = dict(post["areas"], jokers=jk)
    return out


LEGAL_REFUSALS = ("PreflightFail", "IllegalActionError")


def candidates(s: dict[str, Any], sellable: list[int], hidden: bool, owns_stone: bool) -> list[dict[str, Any]]:
    """Moves on sanitized shop dict `s` (Sol r3 finding 3: buy-only and sell-then-buy enumerated independently, also at
    free-slot exits). Each: kind ('sell_buy', 'buy_only'), i, slot, keys, cost, a (cash after), in_r (R's eligibility;
    R abstains at free-slot exits), r_reason, reserve_ok (a >= 25), and after a feasibility check on the sanitized dict
    either `feasible` True, or `refused` (a legal refusal: the move is not available) or `error` (unexpected: the set
    holding it is unknown)."""
    if hidden:
        return []
    g, areas = s["game"], s["areas"]
    jokers = list(areas["jokers"])
    slots = int(g.get("joker_slots", 5))
    free = len(jokers) < slots
    offers = [(k, c) for k, c in enumerate(areas["shop_jokers"]) if rao.is_joker_offer(c) and not ohr.is_negative(c)]
    moves = []
    for k, c in offers:
        if owns_stone and rao.key_of(c) in pv.STONE_SUPPRESS:
            continue
        cost = rao.cost_of(c)
        if free and rs3.spendable_dollars(g) >= cost:
            moves.append({"kind": "buy_only", "i": None, "slot": k, "sell_key": "", "buy_key": rao.key_of(c),
                          "buy_sid": int(c["sort_id"]), "cost": cost, "a": int(g["dollars"]) - cost, "in_r": False,
                          "r_reason": "free_slot"})
        for i in sorted(int(x) for x in sellable):
            j = jokers[i]
            sv = rao.sell_value(j)
            if ohr.is_negative(j) or ohr.is_eternal(j) or rs3.spendable_dollars(g) + sv < cost:
                continue
            why = "free_slot" if free else rao.ineligible(s, i, c, owns_stone, rao.CONFIG)
            moves.append({"kind": "sell_buy", "i": i, "slot": k, "sell_key": rao.key_of(j), "buy_key": rao.key_of(c),
                          "buy_sid": int(c["sort_id"]), "cost": cost, "a": int(g["dollars"]) + sv - cost,
                          "in_r": why == "", "r_reason": why})
    for m in moves:
        m["reserve_ok"] = m["a"] >= rao.CONFIG.reserve
        try:
            post = apply(s, m)
            if int(post["game"]["dollars"]) != m["a"]:
                raise rao.PreflightFail(f"cash {post['game']['dollars']} != {m['a']}")
            m["feasible"] = True
        except Exception as ex:  # noqa: BLE001
            name = type(ex).__name__
            m["refused" if name in LEGAL_REFUSALS else "error"] = f"{name}: {ex}"[:200]
    return moves
