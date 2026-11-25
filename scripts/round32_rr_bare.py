"""Round 32 Phase 2: RR78 and AO v1 on a bare jackdaw `Game` (plan 6.2; build stage 1 brief deliverable 4).

`fire(game, deal, visit, rerolls=0, recorded=None, *, exact_history=False)` runs one RR78 firing on `game` with engine
actions. It reuses `replacement_rule`'s `evaluate`, `reroll_stop`, `no_offer_guard`, `preflight` and `ineligible`
unchanged, with R's and RR's frozen configs, and replaces only the wrapper inputs: sellable jokers from legal
`SellCard(area='jokers')` actions, reroll legality from a legal `Reroll`, and steps as `Reroll()`,
`SellCard(area='jokers', card_index=i)` and `BuyCard(shop_index=k)`. The loop and its stop order are `fire_rr`'s
(`replacement_rule.py:1487-1545`).

Inputs are checked before anything is stepped (code review r1 R3): `rerolls` is an int in 0..5 (`count_failure`), and
`recorded` is None or exactly {"next", "sell_sid", "buy_sid"} in the RR78 decision domain (`decision_failure`): "reroll",
"trade" with two int legs, or "stop:<reason>" for a non-swap `replacement_rule.RR_STOPS` reason with no legs (a swap is
the trade branch). Anything else raises ValueError. With `recorded`, the recorded first decision at reroll count
`rerolls` is executed under plan 6.2's hard guards instead of a fresh R evaluation, and a guard that fails is returned
as the refusal (nothing is stepped). After a recorded reroll the adapter decides from the next count.

`fire` is the scoring path's only firing entry point, and its guards cannot be relaxed on a modeled game (code review
r1 R2). The private-history guard (A3 item 2 as amended by A5) refuses with "private history": a board holding Fortune
Teller or Satellite; an R trial whose post-trade board holds Fortune Teller, refused inside the pre-flight before R's
estimator scores that board (code review r1 R1); a committed trade, R's or recorded, that buys either.
`exact_history=True` turns the guard off for a full lossless snapshot, whose consumable history is real (Check 1); it
raises ValueError on a rebuilt game (run seed `round32-p2-...`).

The building blocks `check_inputs`, `holds_private`, `recorded_plan`, `apply_recorded`, `evaluation` and `trade` hold
no guard policy: `fire` composes the scoring guards from them, and A5's Check 2 mode composes its own in
`round32_replay_gate.check2_fire`, which no scoring module imports.

`ao_apply(game)` steps AO v1 (`joker_order_rule`) as `SwapJokersLeft` actions and returns them.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import joker_order_rule as jor
import public_view as pv
import replacement_rule as rr
from jackdaw.engine.actions import BuyCard, Reroll, SellCard, SwapJokersLeft

FORTUNE_TELLER, SATELLITE = "j_fortune_teller", "j_satellite"
PRIVATE = (FORTUNE_TELLER, SATELLITE)
PRIVATE_HISTORY = "private history"
ANALYSIS_SEED_PREFIX = "round32-p2-"
MAX_REROLLS = int(rr.RR_CONFIG.max_rerolls)
DECISION_KEYS = ("next", "sell_sid", "buy_sid")
NEXT_DECISIONS = ("reroll", "trade", *(f"stop:{s}" for s in rr.RR_STOPS if s != "swap"))


@dataclass
class Firing:
    evals: list = field(default_factory=list)     # per R evaluation: outcome, eligible, chosen, next, stats
    actions: list = field(default_factory=list)   # {"action", "entity_sid"} per engine step
    hashes: list = field(default_factory=list)    # game.state_hash() after each step
    stop: str = ""                                # a replacement_rule.RR_STOPS value; "" on a refusal
    refusal: str | None = None
    private_trials: list = field(default_factory=list)   # evaluation indices whose R trials held FT or SAT


# ------------------------------------------------------------------------------------------------ the decision domain
def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def count_failure(rerolls) -> str | None:
    """Why `rerolls` is not an RR78 reroll count (an int, not a bool, in 0..MAX_REROLLS), or None."""
    return None if _int(rerolls) and 0 <= rerolls <= MAX_REROLLS else f"reroll count {rerolls!r} is not an int in " \
                                                                       f"0..{MAX_REROLLS}"


def decision_failure(recorded) -> str | None:
    """Why `recorded` is not one RR78 decision (module docstring), or None."""
    if not isinstance(recorded, dict) or set(recorded) != set(DECISION_KEYS):
        return f"a recorded decision is exactly {list(DECISION_KEYS)} (got {recorded!r:.80})"
    nxt, legs = recorded["next"], [recorded["sell_sid"], recorded["buy_sid"]]
    if nxt not in NEXT_DECISIONS:
        return f"next {nxt!r} is not reroll, trade or a non-swap stop"
    if nxt == "trade" and not all(_int(x) for x in legs):
        return f"a trade carries two int legs (got {legs})"
    if nxt != "trade" and legs != [None, None]:
        return f"{nxt} carries no trade leg (got {legs})"
    return None


def check_inputs(rerolls, recorded) -> None:
    """Raises ValueError for a count or a recorded decision outside the domain, before anything is stepped."""
    if why := count_failure(rerolls) or (decision_failure(recorded) if recorded is not None else None):
        raise ValueError(f"RR78 input refused: {why}")


# ------------------------------------------------------------------------------------------------ inputs
def run_seed(game) -> str:
    return str(game.to_dict()["run"]["seed"])


def _sellable(game) -> list[int]:
    return sorted({int(a.card_index) for a in game.legal_actions()
                   if isinstance(a, SellCard) and a.area == "jokers"})


def _reroll_legal(game) -> bool:
    return any(isinstance(a, Reroll) for a in game.legal_actions())


def _keys(cards) -> set[str]:
    return {rr.key_of(c) for c in cards}


def holds_private(game) -> bool:
    return bool(_keys(game.to_dict()["areas"]["jokers"]) & set(PRIVATE))


# ------------------------------------------------------------------------------------------------ steps
def _step(game, out: Firing, action, sid) -> None:
    game.step(action)
    out.actions.append({"action": action, "entity_sid": None if sid is None else int(sid)})
    out.hashes.append(game.state_hash())


def _reroll(game, out: Firing) -> None:
    before = game.to_dict()
    _step(game, out, Reroll(), None)
    after = game.to_dict()
    if after.get("phase") != rr.PHASE or int(before["game"]["dollars"]) - int(after["game"]["dollars"]) \
            != rr.reroll_price(before):
        raise AssertionError(f"RR78 bare reroll: phase {after.get('phase')} or debit differs from the price")


def trade(game, out: Firing, i: int, buy_sid: int, a: int, post: dict) -> None:
    """Both legs by identity, then the board and cash must be the pre-flight's (`replacement_rule.execute`)."""
    sell_sid = int(game.to_dict()["areas"]["jokers"][i]["sort_id"])
    _step(game, out, SellCard(area="jokers", card_index=i), sell_sid)
    k = next((k for k, c in enumerate(game.to_dict()["areas"]["shop_jokers"]) if int(c["sort_id"]) == buy_sid), None)
    if k is None:
        raise AssertionError(f"RR78 bare trade: offer {buy_sid} gone after the sale (a half swap)")
    _step(game, out, BuyCard(shop_index=k), buy_sid)
    after = game.to_dict()
    if int(after["game"]["dollars"]) != int(a) or rr.board_list(after) != rr.board_list(post):
        raise AssertionError("RR78 bare trade: the live board or cash differs from the pre-flight's")


# ------------------------------------------------------------------------------------------------ recorded decision
def recorded_plan(game, rerolls: int, rec: dict, forbid: tuple = ()) -> tuple[str, tuple | None]:
    """Plan 6.2's hard guards on a checked recorded first decision: (refusal, None) or ("", trade plan or None). A
    recorded trade buying a joker in `forbid` is refused "private history" where R's guard order puts it."""
    d = game.to_dict()
    jokers, nxt = d["areas"]["jokers"], rec["next"]
    if nxt.startswith("stop:"):
        return "", None
    hidden, stone = pv.gate_j(game), pv.owns_stone(game, list(game.hand))
    if len(jokers) < int(d["game"]["joker_slots"]):
        return "free_slot", None
    if hidden:
        return "hidden", None
    if rr.no_offer_guard(d, False, stone):
        return "stone", None
    if nxt == "reroll":
        return rr.reroll_stop(d, rerolls, _reroll_legal(game), rr.RR_CONFIG), None
    i = next((i for i, j in enumerate(jokers) if int(j["sort_id"]) == rec["sell_sid"]), None)
    k = next((k for k, c in enumerate(d["areas"]["shop_jokers"]) if int(c["sort_id"]) == rec["buy_sid"]), None)
    if i is None or i not in _sellable(game):
        return "unsellable", None
    if k is None or not rr.is_joker_offer(d["areas"]["shop_jokers"][k]):
        return "no_offer", None
    c = d["areas"]["shop_jokers"][k]
    if rr.key_of(c) in forbid:
        return PRIVATE_HISTORY, None
    if rr.ohr.is_negative(c):
        return "negative", None
    if why := rr.ineligible(d, i, c, stone, rr.CONFIG):
        return why, None
    a = int(d["game"]["dollars"]) + rr.sell_value(jokers[i]) - rr.cost_of(c)
    try:
        post = rr.preflight(d, i, rec["buy_sid"], a)
    except Exception:  # noqa: BLE001 (the disposable copy refused the trade)
        return "preflight", None
    return "", (i, rec["buy_sid"], a, post)


def apply_recorded(game, out: Firing, rerolls: int, rec: dict, plan: tuple | None) -> int:
    """Executes an admitted recorded decision: a stop sets `out.stop`, a trade steps both legs (stop "swap"), a reroll
    steps one Reroll. Returns the reroll count after it."""
    if rec["next"].startswith("stop:"):
        out.stop = rec["next"][len("stop:"):]
    elif plan is not None:
        trade(game, out, *plan)
        out.stop = "swap"
    else:
        _reroll(game, out)
        return rerolls + 1
    return rerolls


# ------------------------------------------------------------------------------------------------ one evaluation
def _eligible(d: dict, sellable: list[int], stone: bool) -> list[list[int]]:
    """R's eligible pairs (`replacement_rule.evaluate`, `ineligible`): the full set, also where R stopped before
    scoring them (current_fail)."""
    jokers = d["areas"]["jokers"]
    return [[int(jokers[i]["sort_id"]), int(c["sort_id"])] for i in sellable
            for c in d["areas"]["shop_jokers"]
            if rr.is_joker_offer(c) and not rr.ohr.is_negative(c) and not rr.ineligible(d, i, c, stone, rr.CONFIG)]


def _stats(rec) -> list[dict]:
    return [{"sell_sid": p["sell_sid"], "buy_sid": p["buy_sid"], "buy_key": p["buy_key"], "status": p.get("status"),
             **{s: p.get(s) for s in ("mean_old", "mean_new", "wins", "r", "lb")}} for p in rec.pairs]


def evaluation(game, rerolls: int, evaluate) -> tuple[dict, object, str]:
    """R's evaluation at reroll count `rerolls` on the live game, stepping nothing: (the evaluation record, R's record,
    the stop reason or ""). `evaluate(d, *, sellable, hidden, owns_stone)` is `replacement_rule.evaluate` with the
    caller's deal, visit, config and pre-flight bound. A swap's next decision is "trade" (`rec.choice` is the plan)."""
    d = game.to_dict()
    sellable, hidden = _sellable(game), pv.gate_j(game)
    stone = pv.owns_stone(game, list(game.hand))
    rec = evaluate(d, sellable=sellable, hidden=hidden, owns_stone=stone)
    reached = rec.outcome not in ("free_slot", "no_offer", "hidden", "stone")
    ev = {"outcome": rec.outcome, "eligible": _eligible(d, sellable, stone) if reached else [],
          "chosen": None, "next": "", "stats": _stats(rec)}
    if rec.outcome == "swap":
        ev["chosen"], ev["next"] = [rec.choice["sell_sid"], rec.choice["buy_sid"]], "trade"
        return ev, rec, ""
    if rec.outcome not in ("no_pass", "no_offer"):
        stop = "outcome"
    elif rec.row["preflight_fail"] or rec.row["scorer_fail"]:
        stop = "failure"
    elif rec.outcome == "no_offer" and rr.no_offer_guard(d, hidden, stone):
        stop = "guard"
    else:
        stop = rr.reroll_stop(d, rerolls, _reroll_legal(game), rr.RR_CONFIG)
    ev["next"] = f"stop:{stop}" if stop else "reroll"
    return ev, rec, stop


class _ForbiddenTrial(BaseException):
    """Raised by scoring's pre-flight hook to end R's evaluation before its estimator scores a Fortune Teller trial
    board (a BaseException, so `evaluate`'s per-pair `except Exception` cannot turn it into a pre-flight failure)."""


# ------------------------------------------------------------------------------------------------ the firing
def fire(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None, *,
         exact_history: bool = False) -> Firing:
    """One RR78 firing (module docstring)."""
    check_inputs(rerolls, recorded)
    if not isinstance(exact_history, bool):
        raise ValueError(f"exact_history {exact_history!r} is not a bool")
    if exact_history and run_seed(game).startswith(ANALYSIS_SEED_PREFIX):
        raise ValueError("exact_history=True on a rebuilt game (analysis run seed): its consumable history is not real")
    guard = not exact_history
    out, k = Firing(), rerolls
    if guard and holds_private(game):
        out.refusal = PRIVATE_HISTORY
        return out
    if recorded is not None:
        why, plan = recorded_plan(game, k, recorded, PRIVATE if guard else ())
        if why:
            out.refusal = why
            return out
        k = apply_recorded(game, out, k, recorded, plan)
        if out.stop:
            return out
    while True:
        if guard and holds_private(game):
            out.refusal = PRIVATE_HISTORY
            return out
        trials: list[set] = []
        forbidden: list[tuple] = []

        def pre(d0, i, c_sid, a):
            post = rr.preflight(d0, i, c_sid, a)
            held = _keys(post["areas"]["jokers"])
            if guard and FORTUNE_TELLER in held:            # A5: refused before R's estimator scores the board
                forbidden.append((i, c_sid))
                raise _ForbiddenTrial
            trials.append(held)
            return post

        try:
            ev, rec, stop = evaluation(game, k, lambda d, **kw: rr.evaluate(d, deal=deal, visit=visit, cfg=rr.CONFIG,
                                                                             pre=pre, **kw))
        except _ForbiddenTrial:
            pass
        if forbidden:                                       # read from the hook's record, not the exception path
            out.refusal = PRIVATE_HISTORY
            return out
        if any(t & set(PRIVATE) for t in trials):
            out.private_trials.append(len(out.evals))
        if ev["next"] == "trade":
            p = rec.choice
            if guard and p["buy_key"] in PRIVATE:
                out.refusal = PRIVATE_HISTORY
                return out
            out.evals.append(ev)
            trade(game, out, p["i"], p["buy_sid"], p["a"], p["post"])
            out.stop = "swap"
            return out
        out.evals.append(ev)
        if stop:
            out.stop = stop
            return out
        _reroll(game, out)
        k += 1


# ------------------------------------------------------------------------------------------------ AO v1
def ao_apply(game) -> list:
    """AO v1 on a bare game: the SwapJokersLeft swaps of `swap_plan(target(board).perm)`, stepped and returned; []
    for a no-op board. The board must end in the target order (`joker_order_rule.fire`'s assertion)."""
    d = game.to_dict()
    jokers = d["areas"]["jokers"]
    if any(c.get("facing") == "back" for c in jokers):
        raise ValueError("AO v1: a joker is face down; the rule reads only the public order")
    ctx = jor.board_ctx(d)
    board = [jor.classify(c, ctx) for c in jokers]
    if jor.noop_reason(board):
        return []
    perm = jor.target(board).perm
    acts = [SwapJokersLeft(idx=i) for i in jor.swap_plan(perm)]
    for a in acts:
        game.step(a)
    final = [int(c["sort_id"]) for c in game.to_dict()["areas"]["jokers"]]
    if final != [board[i].sid for i in perm]:
        raise AssertionError("AO v1: the board is not in the target order after the swaps")
    return acts
