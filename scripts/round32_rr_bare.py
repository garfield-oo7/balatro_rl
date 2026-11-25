"""Round 32 Phase 2: RR78 and AO v1 on a bare jackdaw `Game` (plan 6.2; build stage 1 brief deliverable 4).

`fire(game, deal, visit, rerolls=0, recorded=None, *, exact_history=False)` runs one RR78 firing on `game` with engine
actions. It reuses `replacement_rule`'s `evaluate`, `reroll_stop`, `no_offer_guard`, `preflight` and `ineligible`
unchanged, with R's and RR's frozen configs, and replaces only the wrapper inputs: sellable jokers from legal
`SellCard(area='jokers')` actions, reroll legality from a legal `Reroll`, and steps as `Reroll()`,
`SellCard(area='jokers', card_index=i)` and `BuyCard(shop_index=k)`. The loop and its stop order are `fire_rr`'s
(`replacement_rule.py:1487-1545`).

With `recorded` ({"next", "sell_sid", "buy_sid"}), the recorded first decision at reroll count `rerolls` is executed
under plan 6.2's hard guards instead of a fresh R evaluation, and a guard that fails is returned as the refusal (nothing
is stepped). After a recorded reroll the adapter decides from the next count.

The private-history guard (A3 item 2 as amended by A5) is on by default: a board holding Fortune Teller or Satellite, an
R trial whose post-trade board holds Fortune Teller, or a committed trade buying either joker returns the refusal
"private history" to the caller. R's evaluate catches every exception its pre-flight raises, so the guard records the
trial in a flag that `fire` reads after `evaluate` returns. `exact_history=True` turns the guard off for a full lossless
snapshot, whose consumable history is real (Check 1); it is refused on a rebuilt game (run seed `round32-p2-...`).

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


@dataclass(frozen=True)
class Policy:
    """Which private-history conditions refuse: a board holding one of `held`, an R trial board holding one of
    `trial`, a committed trade buying one of `acquire`. `run` with `policy=None` checks none (exact history)."""
    held: tuple = PRIVATE
    trial: tuple = (FORTUNE_TELLER,)
    acquire: tuple = PRIVATE


SCORING = Policy()


@dataclass
class Firing:
    evals: list = field(default_factory=list)     # per R evaluation: outcome, eligible, chosen, next, stats
    actions: list = field(default_factory=list)   # {"action", "entity_sid"} per engine step
    hashes: list = field(default_factory=list)    # game.state_hash() after each step
    stop: str = ""                                # a replacement_rule.RR_STOPS value; "" on a refusal
    refusal: str | None = None
    private_trials: list = field(default_factory=list)   # evaluation indices whose R trials held FT or SAT


def run_seed(game) -> str:
    return str(game.to_dict()["run"]["seed"])


def fire(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None, *,
         exact_history: bool = False) -> Firing:
    """One RR78 firing (module docstring)."""
    if exact_history and run_seed(game).startswith(ANALYSIS_SEED_PREFIX):
        raise ValueError("exact_history=True on a rebuilt game (analysis run seed): its consumable history is not real")
    return run(game, deal, visit, rerolls, recorded, None if exact_history else SCORING)


# ------------------------------------------------------------------------------------------------ inputs
def _sellable(game) -> list[int]:
    return sorted({int(a.card_index) for a in game.legal_actions()
                   if isinstance(a, SellCard) and a.area == "jokers"})


def _reroll_legal(game) -> bool:
    return any(isinstance(a, Reroll) for a in game.legal_actions())


def _keys(cards) -> set[str]:
    return {rr.key_of(c) for c in cards}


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


def _trade(game, out: Firing, i: int, buy_sid: int, a: int, post: dict) -> None:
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
def _recorded_refusal(game, rerolls: int, rec: dict, policy: Policy | None) -> tuple[str, tuple | None]:
    """Plan 6.2's hard guards on the recorded first decision: (refusal, None) or ("", trade plan)."""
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
    i = next((i for i, j in enumerate(jokers) if int(j["sort_id"]) == int(rec["sell_sid"])), None)
    k = next((k for k, c in enumerate(d["areas"]["shop_jokers"]) if int(c["sort_id"]) == int(rec["buy_sid"])), None)
    if i is None or i not in _sellable(game):
        return "unsellable", None
    if k is None or not rr.is_joker_offer(d["areas"]["shop_jokers"][k]):
        return "no_offer", None
    c = d["areas"]["shop_jokers"][k]
    if policy is not None and rr.key_of(c) in policy.acquire:
        return PRIVATE_HISTORY, None
    if rr.ohr.is_negative(c):
        return "negative", None
    if why := rr.ineligible(d, i, c, stone, rr.CONFIG):
        return why, None
    a = int(d["game"]["dollars"]) + rr.sell_value(jokers[i]) - rr.cost_of(c)
    try:
        post = rr.preflight(d, i, int(rec["buy_sid"]), a)
    except Exception:  # noqa: BLE001 (the disposable copy refused the trade)
        return "preflight", None
    return "", (i, int(rec["buy_sid"]), a, post)


# ------------------------------------------------------------------------------------------------ the firing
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


def run(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None,
        policy: Policy | None = SCORING, limit: int | None = None) -> Firing:
    """The firing loop under `policy` (None: exact history, no private-history guard). With `limit`, it returns after
    that many R evaluations (and the trade the last one commits) without stepping the reroll it decided; `stop` is
    then "" unless the last evaluation stopped the firing."""
    out = Firing()
    k = int(rerolls)
    if policy is not None and _keys(game.to_dict()["areas"]["jokers"]) & set(policy.held):
        out.refusal = PRIVATE_HISTORY
        return out
    if recorded is not None:
        if set(recorded) != {"next", "sell_sid", "buy_sid"}:
            raise ValueError(f"recorded decision keys {sorted(recorded)}")
        why, plan = _recorded_refusal(game, k, recorded, policy)
        if why:
            out.refusal = why
            return out
        if recorded["next"].startswith("stop:"):
            out.stop = recorded["next"][len("stop:"):]
            return out
        if plan is not None:
            _trade(game, out, *plan)
            out.stop = "swap"
            return out
        _reroll(game, out)
        k += 1
    while True:
        d = game.to_dict()
        if policy is not None and _keys(d["areas"]["jokers"]) & set(policy.held):
            out.refusal = PRIVATE_HISTORY
            return out
        sellable, hidden = _sellable(game), pv.gate_j(game)
        stone = pv.owns_stone(game, list(game.hand))
        trials: list[set] = []

        def pre(d0, i, c_sid, a):
            post = rr.preflight(d0, i, c_sid, a)
            trials.append(_keys(post["areas"]["jokers"]))
            return post

        rec = rr.evaluate(d, sellable=sellable, hidden=hidden, owns_stone=stone, deal=deal, visit=visit,
                          cfg=rr.CONFIG, pre=pre)
        if any(t & set(PRIVATE) for t in trials):
            out.private_trials.append(len(out.evals))
        if policy is not None and any(t & set(policy.trial) for t in trials):
            out.refusal = PRIVATE_HISTORY
            return out
        reached = rec.outcome not in ("free_slot", "no_offer", "hidden", "stone")
        ev = {"outcome": rec.outcome, "eligible": _eligible(d, sellable, stone) if reached else [],
              "chosen": None, "next": "", "stats": _stats(rec)}
        if rec.outcome == "swap":
            p = rec.choice
            if policy is not None and p["buy_key"] in policy.acquire:
                out.refusal = PRIVATE_HISTORY
                return out
            ev["chosen"], ev["next"] = [p["sell_sid"], p["buy_sid"]], "trade"
            out.evals.append(ev)
            _trade(game, out, p["i"], p["buy_sid"], p["a"], p["post"])
            out.stop = "swap"
            return out
        if rec.outcome not in ("no_pass", "no_offer"):
            stop = "outcome"
        elif rec.row["preflight_fail"] or rec.row["scorer_fail"]:
            stop = "failure"
        elif rec.outcome == "no_offer" and rr.no_offer_guard(d, hidden, stone):
            stop = "guard"
        else:
            stop = rr.reroll_stop(d, k, _reroll_legal(game), rr.RR_CONFIG)
        ev["next"] = f"stop:{stop}" if stop else "reroll"
        out.evals.append(ev)
        if stop or (limit is not None and len(out.evals) >= limit):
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
