"""shop26 rule K: the owner's "buy the copier" (owner decisions 0e-0g) as a scripted trade at the agent's shop exit
(notes/decisions/rust_port/shop26/stageB_prereg.md section 4; plan section 3.3). Test time only, never a reward term.

**When.** At the agent's greedy shop NextRound in Antes 1-8, before the reorder and NextRound. Once per game: at the
first exit where some offer is eligible K fires and is spent, whether or not it trades.

**Exit gates** (R's, as R reads them): a face-down joker held (`public_view.gate_j`) -> `hidden`; a Stone card owned and
a `public_view.STONE_SUPPRESS` joker held -> `stone`. Either makes the exit ineligible.

**Paths** (`paths`, shared with the shadow recorder). Offers: Blueprint and Brainstorm in `shop_jokers`. Cash is
`game.dollars` only (Credit Card debt never counts). Direct buy: the offer's BuyCard row in the base mask and
`cost == 0 or dollars >= cost`. Otherwise a sale-funded buy: each held joker whose SellJoker row is in the base mask,
whose key is in R's classes S or D, not Eternal, not Negative, not a copier, with `dollars + sell_value >= cost`, and a
throwaway trade (`game_from_dict`, SellCard, the offer re-found by sort id, BuyCard) that the engine accepts with the
offer held, the sold joker gone, dollars as computed and the phase still `shop`. A direct buy is pre-flighted the same
way (BuyCard only) to get the post-trade board for ranking.

**Choice.** One feasible trade: executed without scoring. Several: each post-trade board scored by
`Estimator.from_state(pre-trade d).scores_in_order(neutral(post), order(post))` in the family's reorder order; the
highest mean wins; ties: the direct buy, then the lower held index of the sale, then the lower shop slot. Every scoring
failing: `no_trade_unsupported`, K spent.

**Execution** under `RunWrapper.scripted`, inner cap +1 per step kept for the game (as R); any failure once the
sale has been stepped raises `HalfSwap` (the run is invalid). Asserted after: the copier held, the sold joker gone, dollars and the joker list
equal to the pre-flight's, base steps + K steps, agent steps unchanged, no step ended the episode.

**Kk.** After the trade, the agent's mask drops every SellJoker row whose target is the bought copier, in every phase;
if that would leave no legal action the row stays for that step (`kk_lifts`). `Kf`: no mask.
"""
from __future__ import annotations

import copy
import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

import numpy as np

import joker_order_rule as jor
import owner_habits_rule as ohr
import public_view as pv
import replacement_rule as rr
import rust_score as rs
import rust_shop_state as rs3

VERSION = 1
ANTES = (1, 2, 3, 4, 5, 6, 7, 8)
PHASE = "shop"
COPIERS = jor.COPIERS
SALE_CLASSES = ("S", "D")
NEXT_ROUND, BUY, SELL_JOKER = rr.NEXT_ROUND, rr.BUY, rr.SELL_JOKER
FAMILIES = ("AO2", "AO")
LOG_COLUMNS = ("seed", "lineage", "arm", "step", "visit", "ante", "round", "dollars", "n_jokers", "slots", "outcome",
               "n_trades", "k_scorer_fail", "rank_order", "path", "buy_key", "buy_sid", "buy_slot", "cost", "sell_key", "sell_class", "sell_index",
               "sell_sid", "sell_value", "dollars_after", "mean_best", "scores", "kk", "seconds", "sale_action",
               "buy_action", "hash_before", "hash_after", "pre_full", "exit_order", "exit_target_sid", "exit_target_key",
               "unsupported")


class HalfSwap(RuntimeError):
    """Any failure on the live game once K's sale has been stepped (a refused or failed buy, a failed post-condition):
    the run is invalid."""


def _refusals() -> tuple:
    """What drops a pre-flight path with a logged reason: the engine refusing a step as illegal, or a failed declared
    postcondition. A not-ported step, a snapshot fault or any other exception propagates and stops the game."""
    from jackdaw import _core
    return (_core.IllegalActionError, rr.PreflightFail)


PATH_REFUSALS = _refusals()


def config(variant: str, family: str) -> dict[str, Any]:
    assert variant in ("Kk", "Kf") and family in FAMILIES
    body = {"version": VERSION, "variant": variant, "family": family, "antes": list(ANTES), "phase": PHASE,
            "offers": list(COPIERS), "sale_classes": list(SALE_CLASSES), "classes_sha256": rr.classes_digest(),
            "cash": "game.dollars only", "gates": ["hidden", "stone"], "once": "first eligible exit per game",
            "rank": "Estimator.from_state scores_in_order(neutral(post), family order); ties direct, lower index, slot",
            "kk": "SellJoker of the bought copier masked every phase; lifted when no other action is legal",
            "estimator_samples": rr.CONFIG.samples, "ao2": jor.config_v2()["digest"] if family == "AO2" else "",
            "ao": jor.config()["values_sha256"]}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


def in_scope(phase: str, d: dict[str, Any]) -> bool:
    return phase == PHASE and int((d.get("round_resets") or {}).get("ante", 0) or 0) in ANTES


# ------------------------------------------------------------------------------------------------ eligibility
@dataclass
class Trade:
    slot: int
    sid: int
    key: str
    cost: int
    sale: int | None                     # held index sold first (None: direct buy)
    sale_sid: int | None = None
    sale_key: str = ""
    sale_value: int = 0
    post: dict | None = None


@dataclass
class Paths:
    """The shared eligibility test at one exit: per-offer rows and the feasible trades."""
    gate: str = ""                       # "hidden" / "stone" / "" (the exit's gate)
    offers: list = field(default_factory=list)      # dicts: slot, sid, key, cost, path, sales, reason
    trades: list = field(default_factory=list)      # Trade

    @property
    def eligible(self) -> bool:
        return not self.gate and bool(self.trades)


def _post(d: dict[str, Any], sale: int | None, sid: int) -> dict[str, Any]:
    """The trade on a throwaway game from `d` (never the live game). Raises rr.PreflightFail on any mismatch."""
    g = rs.game_from_dict(copy.deepcopy(d))
    dollars = int(d["game"]["dollars"])
    sold_sid, sv = None, 0
    if sale is not None:
        j = d["areas"]["jokers"][sale]
        sold_sid, sv = int(j["sort_id"]), ohr.sell_value(j)
        g.step(["SellCard", "jokers", int(sale)])
    k = next((k for k, c in enumerate(g.shop_jokers) if int(c.sort_id) == int(sid)), None)
    if k is None:
        raise rr.PreflightFail(f"offer {sid} not in the shop")
    cost = next(ohr.cost_of(c) for c in d["areas"]["shop_jokers"] if int(c["sort_id"]) == int(sid))
    g.step(["BuyCard", int(k)])
    post = rs.game_to_dict(g)
    sids = [int(j["sort_id"]) for j in post["areas"]["jokers"]]
    if int(sid) not in sids or (sold_sid is not None and sold_sid in sids):
        raise rr.PreflightFail(f"post-trade board {sids}")
    if int(post["game"]["dollars"]) != dollars + sv - cost:
        raise rr.PreflightFail(f"post-trade dollars {post['game']['dollars']} != {dollars + sv - cost}")
    if post.get("phase") != PHASE:
        raise rr.PreflightFail(f"post-trade phase {post.get('phase')}")
    return post


def paths(d: dict[str, Any], sellable: list[int], buyable: dict[int, bool], hidden: bool, owns_stone: bool,
          preflight: Callable | None = None) -> Paths:
    """K's eligibility at one exit (module docstring). `sellable`: held indices whose SellJoker row is in the base
    mask; `buyable`: shop slot -> its BuyCard row is in the base mask. Steps no live game."""
    pre = preflight or _post
    out = Paths()
    jokers = list(d["areas"]["jokers"])
    if hidden:
        out.gate = "hidden"
    elif owns_stone and any(rr.key_of(j) in pv.STONE_SUPPRESS for j in jokers):
        out.gate = "stone"
    dollars = int(d["game"]["dollars"])
    for slot, c in enumerate(d["areas"]["shop_jokers"]):
        key = rr.key_of(c)
        if key not in COPIERS:
            continue
        sid, cost = int(c["sort_id"]), ohr.cost_of(c)
        row = {"slot": slot, "sid": sid, "key": key, "cost": cost, "negative": int(ohr.is_negative(c)), "path": "",
               "sales": "", "reason": ""}
        out.offers.append(row)
        if out.gate:
            row["reason"] = out.gate
            continue
        legal = bool(buyable.get(slot, False))
        if legal and (cost == 0 or dollars >= cost):
            try:
                out.trades.append(Trade(slot, sid, key, cost, None, post=pre(d, None, sid)))
                row["path"] = "direct"
            except PATH_REFUSALS as e:           # engine-illegal step or failed postcondition (other faults raise)
                row["reason"] = f"preflight_direct_{type(e).__name__}"
            continue
        cands = [i for i in sellable if i < len(jokers)
                 and rr.CLASS_OF.get(rr.key_of(jokers[i])) in SALE_CLASSES and not ohr.is_eternal(jokers[i])
                 and not ohr.is_negative(jokers[i]) and rr.key_of(jokers[i]) not in COPIERS]
        if not cands:
            row["reason"] = "no_cash" if legal else "no_sale_candidate"   # legal: a buy row, cash short
            continue
        funded = [i for i in cands if dollars + ohr.sell_value(jokers[i]) >= cost]
        if not funded:
            row["reason"] = "no_cash"
            continue
        ok, why = [], ""
        for i in funded:
            try:
                post = pre(d, i, sid)
                j = jokers[i]
                out.trades.append(Trade(slot, sid, key, cost, i, int(j["sort_id"]), rr.key_of(j), ohr.sell_value(j),
                                        post))
                ok.append(i)
            except PATH_REFUSALS as e:           # engine-illegal step or failed postcondition (other faults raise)
                why = f"preflight_{type(e).__name__}"
        row["path"] = "sale" if ok else ""
        row["sales"] = " ".join(map(str, ok))
        row["reason"] = "" if ok else (why or "preflight")
    return out


def live_facts(rw) -> tuple[dict, list[int], dict[int, bool], bool, bool]:
    """The live snapshot and the facts `paths` reads, from the base mask (not the agent's)."""
    d = rs3.snapshot_of(rw.cache).d
    table = rw.action_table
    base = np.asarray(rw.env.action_masks(), dtype=bool)
    n = len(d["areas"]["jokers"])
    sellable = [i for i in range(n) if (e := rr._entry(table, SELL_JOKER, i)) is not None and base[e]]   # noqa: SLF001
    buyable = {k: bool((e := rr._entry(table, BUY, k)) is not None and base[e])                          # noqa: SLF001
               for k in range(len(d["areas"]["shop_jokers"]))}
    game = rw.cache.game
    return d, sellable, buyable, pv.gate_j(game), pv.owns_stone(game, list(game.hand))


# ------------------------------------------------------------------------------------------------ choice
def family_order(post: dict[str, Any], family: str) -> list[dict[str, Any]]:
    """The post-trade board's jokers in the order the family's reorder would play (AO2's decision, or AO's: AO's
    target in Antes 3-8, else the live order)."""
    jk = list(post["areas"]["jokers"])
    by = {int(c["sort_id"]): c for c in jk}
    if family == "AO2":
        return [by[s] for s in jor.decide_v2(post).order]
    if int(post["round_resets"]["ante"]) in jor.ANTES:
        return rr.ao_order(post)[0]
    return jk


def choose(d: dict[str, Any], trades: list[Trade], family: str, scorer: Callable | None = None) -> tuple[Trade | None, dict]:
    """K's choice among feasible trades (module docstring). Returns (trade or None, info)."""
    if len(trades) == 1:
        return trades[0], {"n_trades": 1, "k_scorer_fail": 0}
    means: list[float | None] = [None] * len(trades)
    orders: list[str] = [""] * len(trades)
    try:
        est = rr.Estimator.from_state(d) if scorer is None else None
    except Exception as e:                       # noqa: BLE001 (logged): no trade can be scored
        return None, {"n_trades": len(trades), "k_scorer_fail": len(trades),
                      "unsupported": f"{type(e).__name__}: {str(e)[:80]}"}
    for k, t in enumerate(trades):               # a trade that cannot be scored is skipped and counted
        try:
            if scorer is None:
                order = family_order(t.post, family)
                orders[k] = " ".join(str(int(c["sort_id"])) for c in order)
                r = est.scores_in_order(rr.neutral(t.post), order)
            else:
                r = scorer(d, [t])[0]
            m = float(np.mean(r))
            if np.isfinite(m):
                means[k] = m
        except Exception:                        # noqa: BLE001
            pass
    ok = [k for k in range(len(trades)) if means[k] is not None]
    info = {"n_trades": len(trades), "k_scorer_fail": len(trades) - len(ok),
            "scores": " ".join("-" if m is None else f"{m:.2f}" for m in means)}
    if not ok:
        info["unsupported"] = "every trade failed scoring"
        return None, info
    b = min(ok, key=lambda k: (-means[k], trades[k].sale is not None, -1 if trades[k].sale is None else trades[k].sale,
                               trades[k].slot))
    info.update(mean_best=means[b], rank_order=orders[b])
    return trades[b], info


# ------------------------------------------------------------------------------------------------ execution
@dataclass
class KFiring:
    outcome: str = ""                    # "trade" / "no_trade_unsupported"
    row: dict = field(default_factory=dict)
    trade: Trade | None = None
    steps: int = 0
    trace: list = field(default_factory=list)
    labels: list = field(default_factory=list)   # (pre-step snapshot, table, mask, label row) per K step (recorder)


def execute(env, rw, rec: KFiring, seed: int, step: int, on_step: Callable | None = None,
            on_label: Callable | None = None, obs=None) -> None:
    """The chosen trade on the live game (module docstring, Execution). `on_label(table, a, obs, mask)` (the label
    recorder) is called before each K step with the policy observation and the agent's full mask at that state."""
    t = rec.trade
    inner = rw.env._inner                                              # noqa: SLF001
    cap0, sc0, ag0 = inner._max_steps, inner._step_count, rw._agent_steps   # noqa: SLF001
    prev = rw.scripted

    def now():
        return rs3.snapshot_of(rw.cache), rw.action_table, np.asarray(rw.env.action_masks(), dtype=bool)

    cur = {"obs": obs}

    def play(snap, table, a: int) -> str:
        if on_label is not None:
            on_label(table, a, cur["obs"], np.asarray(env.action_masks(), dtype=bool))
        if on_step is not None:
            on_step(snap, table[a])
        inner._max_steps += 1                                          # noqa: SLF001 (kept for the game)
        cur["obs"], reward, term, trunc, info = env.step(a)
        assert not (term or trunc), f"K: a rule step ended the episode (seed {seed}, step {step}, {info})"
        assert float(reward) == 0.0, f"K: a scripted step returned reward {reward} (seed {seed}, step {step})"
        assert rw._phase() == PHASE, f"K: a rule step left the shop (seed {seed}, step {step})"   # noqa: SLF001
        h = rw.cache.game.state_hash()
        rec.steps += 1
        rec.trace.append((a, h))
        return h

    sold = []                                    # set once K's sale has stepped the live game

    def half(e: BaseException) -> HalfSwap:
        return HalfSwap(f"K: trade failed after selling {t.sale_key} ({t.sale_sid}) to buy {t.key} ({t.sid}): "
                        f"{type(e).__name__}: {e} (seed {seed}, step {step})")

    rw.scripted = True
    try:
        snap, table, base = now()
        if t.sale is not None:
            jk = snap.d["areas"]["jokers"]
            assert t.sale < len(jk) and int(jk[t.sale]["sort_id"]) == t.sale_sid, \
                f"K: the board changed between the decision and the sale (seed {seed}, step {step})"
            e = rr._entry(table, SELL_JOKER, t.sale)                   # noqa: SLF001
            assert e is not None and base[e], f"K: SellJoker {t.sale} not legal (seed {seed}, step {step})"
            rec.row["sale_action"] = e
            sold.append(1)                       # from here on the live game may hold the sale: any failure is HalfSwap
            play(snap, table, e)
            snap, table, base = now()
        k = rs3.find(snap.d["areas"]["shop_jokers"], t.sid)
        b = None if k is None else rr._entry(table, BUY, k)              # noqa: SLF001
        if b is None or not base[b]:
            raise AssertionError(f"K: buy of {t.key} ({t.sid}) not legal (seed {seed}, step {step})")
        rec.row["buy_action"] = b
        rec.row["hash_after"] = play(snap, table, b)
        after = rs3.snapshot_of(rw.cache).d
        n = 1 if t.sale is None else 2
        sids = [int(j["sort_id"]) for j in after["areas"]["jokers"]]
        assert t.sid in sids and (t.sale_sid is None or t.sale_sid not in sids), \
            f"K: board after the trade {sids} (seed {seed})"
        assert int(after["game"]["dollars"]) == int(t.post["game"]["dollars"]), \
            f"K: dollars differ from the pre-flight (seed {seed})"
        assert rr.board_list(after) == rr.board_list(t.post), f"K: live board differs from the pre-flight's (seed {seed})"
        assert inner._max_steps == cap0 + n and inner._step_count == sc0 + n, \
            f"K: cap / base steps not +{n} (seed {seed})"                                       # noqa: SLF001
        assert rw._agent_steps == ag0, f"K: agent steps changed (seed {seed})"   # noqa: SLF001
    except Exception as e:                       # noqa: BLE001 (Sol r3 should-fix 2: any failure after a live sale)
        if sold:
            raise half(e) from e
        raise
    finally:
        rw.scripted = prev
    rec.row["dollars_after"] = int(after["game"]["dollars"])


def fire(env, rw, seed: int, step: int, visit: int, family: str, facts=None, on_step: Callable | None = None,
         on_label: Callable | None = None, obs=None) -> KFiring:
    """K at an eligible exit (the caller checks scope, the greedy NextRound, that K is not spent and `paths(...)
    .eligible`). Chooses (isolation asserted), then executes."""
    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    d, sellable, buyable, hidden, stone = facts or live_facts(rw)
    iso = rss.isolation_state(rw)
    p = paths(d, sellable, buyable, hidden, stone)
    trade, info = choose(d, p.trades, family)
    assert rss.isolation_state(rw) == iso, f"K: the decision changed the live game or a generator (seed {seed}, step {step})"
    rec = KFiring()
    row = {k: "" for k in LOG_COLUMNS}
    row.update(seed=seed, step=step, visit=visit, ante=int(d["round_resets"]["ante"]), round=int(d["game"]["round"]),
               dollars=int(d["game"]["dollars"]), n_jokers=len(d["areas"]["jokers"]),
               slots=int(d["game"].get("joker_slots", 5)), hash_before=rw.cache.game.state_hash(),
               pre_full=int(len(d["areas"]["jokers"]) >= int(d["game"].get("joker_slots", 5))),
               **{k: v for k, v in info.items() if k in LOG_COLUMNS})
    rec.row = row
    if trade is None:
        rec.outcome = row["outcome"] = "no_trade_unsupported"
    else:
        rec.outcome = row["outcome"] = "trade"
        rec.trade = trade
        row.update(path="direct" if trade.sale is None else "sale", buy_key=trade.key, buy_sid=trade.sid,
                   buy_slot=trade.slot, cost=trade.cost, sell_key=trade.sale_key,
                   sell_class=rr.CLASS_OF.get(trade.sale_key, "") if trade.sale_key else "",
                   sell_index="" if trade.sale is None else trade.sale, sell_sid=trade.sale_sid or "",
                   sell_value=trade.sale_value)
        execute(env, rw, rec, seed, step, on_step, on_label, obs)
    row["seconds"] = round(time.perf_counter() - t0, 4)
    return rec


# ------------------------------------------------------------------------------------------------ Kk and the tracker
def kk_mask(mask: np.ndarray, table: list, joker_sids: list[int], bought: int) -> tuple[np.ndarray, int, int]:
    """Kk: `mask` with the bought copier's SellJoker rows removed. Returns (mask, rows removed, lift 0/1)."""
    if bought not in joker_sids:
        return mask, 0, 0
    i = joker_sids.index(bought)
    rows = [k for k, fa in enumerate(table) if k < len(mask) and int(fa.action_type) == SELL_JOKER
            and fa.entity_target == i and mask[k]]
    if not rows:
        return mask, 0, 0
    m = np.array(mask, dtype=bool, copy=True)
    m[rows] = False
    if not m.any():
        return mask, 0, 1
    return m, len(rows), 0


class Tracker:
    """Per-game K state and counters; `reset()` at every game."""

    COLUMNS = ("k_fired", "k_traded", "k_unsupported", "k_steps", "kk_masked_steps", "kk_lifts", "k_copier_removed")

    def __init__(self, variant: str = "", family: str = "") -> None:
        self.variant, self.family = variant, family
        self.reset()

    def reset(self) -> None:
        self.spent = False
        self.bought: int | None = None
        self.bought_key = ""
        self.counts = {k: 0 for k in self.COLUMNS}
        self.log: list[dict] = []
        self.removed: dict | None = None
        self.trace_last: list = []
        self._pending: dict | None = None

    def add(self, rec: KFiring) -> None:
        self.spent = True
        self.counts["k_fired"] += 1
        self.counts["k_steps"] += rec.steps
        self.trace_last = list(rec.trace)
        if rec.outcome == "trade":
            self.counts["k_traded"] += 1
            self.bought, self.bought_key = rec.trade.sid, rec.trade.key
        else:
            self.counts["k_unsupported"] += 1
        rec.row["kk"] = int(self.variant == "Kk")
        self.log.append({k: rec.row.get(k, "") for k in LOG_COLUMNS})

    def before_step(self, joker_sids: list[int], phase: str, step: int, fa) -> None:
        """Called before every agent step after the trade: remembers the step until the copier leaves the board."""
        if self.bought is None or self.removed is not None or self.bought not in joker_sids:
            self._pending = None
            return
        i = joker_sids.index(self.bought)
        sold = fa is not None and int(fa.action_type) == SELL_JOKER and fa.entity_target == i
        self._pending = {"step": step, "phase": phase, "action_type": None if fa is None else int(fa.action_type),
                         "sold": int(sold)}

    def after_step(self, joker_sids: list[int], done: bool) -> None:
        """The first transition that removes the bought copier: its step, phase and whether it was the agent's sale."""
        if self._pending is not None and self.bought not in joker_sids:
            self.removed = dict(self._pending, final=int(done))
            self.counts["k_copier_removed"] += 1
        self._pending = None

    def restrict(self, mask: np.ndarray, table: list, joker_sids: list[int], phase: str, step: int) -> np.ndarray:
        """The agent's mask under Kk (other variants: unchanged)."""
        if self.bought is None:
            return mask
        if self.variant != "Kk":
            return mask
        m, n, lift = kk_mask(mask, table, joker_sids, self.bought)
        self.counts["kk_masked_steps"] += int(n > 0)
        self.counts["kk_lifts"] += lift
        return m

    def row_fields(self) -> dict[str, Any]:
        r = self.removed or {}
        return dict(self.counts, k_bought_key=self.bought_key, k_bought_sid=self.bought or "",
                    k_removed_phase=r.get("phase", ""), k_removed_step=r.get("step", ""),
                    k_removed_sold=r.get("sold", ""), k_removed_final=r.get("final", ""))
