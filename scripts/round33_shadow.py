"""Round 33 Step 1 run (a): rule R's shadow at every agent shop exit of Antes 4-8 (round33/step1_prereg.md section 3(a);
round33/build_design.md "The shadow"). Arm SHAO1C = AO1C plus flag `r33sh`.

**Where.** `rust_scripted_shop._play_seed`, at the agent's greedy `NextRound` in a `shop` of Antes 4-8, before R's
block (so before RR and AO1), whether or not a scripted decision chose the exit. It never steps the live game.

**One call** (`shadow_exit`): save the global numpy, Python `random` and torch generator states and
`isolation_state(rw)`; `replacement_rule.decide` (the decision `fire` makes, on the same inputs); when R's chosen pair
passes, check the sale in the live pre-sale policy mask (asserted equal to `env.action_masks()`), step it as a scripted
step on a `shop26_stage_b.Rebuilt` copy of the exit, re-find the buy by sort id in the copy's shelf and check it in the
copy's base mask and post-sale policy mask; restore the three generator states; assert `isolation_state(rw)` unchanged.
A policy mask that rejects the sale or the buy raises AssertionError (a mask defect); the copy's base mask refusing the
buy raises `replacement_rule.HalfSwap`, as b1's `execute` would. Either stops the run.

**Logs.** `r33_log`, one row per call (`COLUMNS`; the field meanings are build_design.md's table; `current_mean` is
the unrounded mean of R's current-board scores, `evaluate`'s m_old, or "" when the board was not scored), and the row
fields `r33_calls`, `r33_swaps`, `r33_seconds`. A row's `receipt` is "" or, at the game's first qualifying swap (kind
"positive") and its first qualifying fully scored negative (kind "negative"), the state receipt: the exit snapshot
gzipped and base64-encoded, `rebuild_state`, the live observation's sha256, and (positive) the true entries of the
pre-sale and post-sale policy masks.
"""
from __future__ import annotations

import base64
import gzip
import json
import random
import time

import numpy as np

import replacement_rule as rao
import rust_shop_state as rs3
import shop26_stage_b as s26

COLUMNS = ("seed", "visit", "ante", "step", "events_before", "r_guard", "dollars", "n_jokers", "agent_joker_sales",
           "agent_joker_buys", "qualifying", "outcome", "current_attempt", "current_fail", "current_mean",
           "pairs_legal", "eligible", "preflight_fail", "scorer_fail", "degenerate", "passing", "scored", "sell_sid",
           "sell_key", "buy_sid", "buy_key", "buy_slot", "pre_mask_ok", "post_policy_ok", "post_base_ok", "sale_action", "buy_action",
           "fully_scored_negative", "receipt", "seconds")
QUALIFY_ANTES = (4, 5, 6)
MIN_JOKERS = 5
MIN_DOLLARS = 25


class Game:
    """Per-game shadow state (ShopController builds a fresh one at every game): the log, the agent's joker sales and
    buys per shop visit, and whether the game's positive and negative receipts are taken."""

    def __init__(self) -> None:
        self.log: list[dict] = []
        self.sales: dict[int, int] = {}
        self.buys: dict[int, int] = {}
        self.positive = self.negative = False
        self.seconds = 0.0

    def note_agent(self, visit: int, fa, raw) -> None:
        """An agent step in a shop phase (rule label ""): count a joker sale or a joker buy for this visit, a buy as
        `ShopController.record_action` counts `joker_buys`."""
        import rust_scripted_shop as rss
        t = int(fa.action_type)
        if t == rss.SELL_JOKER:
            self.sales[visit] = self.sales.get(visit, 0) + 1
        elif t == rss.BUY and fa.entity_target is not None and rss._set(raw["shop_cards"][fa.entity_target]) == "Joker":  # noqa: SLF001
            self.buys[visit] = self.buys.get(visit, 0) + 1

    def row_fields(self) -> dict:
        return {"r33_calls": len(self.log), "r33_swaps": sum(r["outcome"] == "swap" for r in self.log),
                "r33_seconds": round(self.seconds, 4)}


def qualifying(ante: int, n_jokers: int, dollars: int, sales: int, buys: int) -> bool:
    """The prereg's qualifying exit: Ante 4-6, at least 5 jokers, at least $25, no agent joker sale or buy this visit."""
    return ante in QUALIFY_ANTES and n_jokers >= MIN_JOKERS and dollars >= MIN_DOLLARS and sales == 0 and buys == 0


def fully_scored_negative(row: dict) -> bool:
    """R scored the current board and every eligible pair (at least one) completely, and none passed."""
    return (row["outcome"] == "no_pass" and row["current_attempt"] == 1 and row["current_fail"] == 0
            and row["eligible"] >= 1 and row["preflight_fail"] == 0 and row["scorer_fail"] == 0
            and row["degenerate"] == 0 and row["scored"] == row["eligible"])


def check_sale(pre_policy, sale: int | None, where: str) -> None:
    """The chosen sale in the live pre-sale policy mask; a rejection is a mask defect."""
    if sale is None or not pre_policy[sale]:
        raise AssertionError(f"Round 33 shadow: the pre-sale policy mask rejects R's sale {sale} ({where})")


def check_buy(post_base, post_policy, buy: int | None, where: str) -> None:
    """The chosen buy on the copy after the sale: a base-mask refusal is b1's HalfSwap; a policy-mask rejection of a
    base-legal buy is a mask defect."""
    if buy is None or not post_base[buy]:
        raise rao.HalfSwap(f"Round 33 shadow: the copy's base mask refuses R's buy {buy} after the sale ({where})")
    if not post_policy[buy]:
        raise AssertionError(f"Round 33 shadow: the post-sale policy mask rejects R's buy {buy} ({where})")


def receipt(kind: str, d: dict, rebuild: dict, obs, pre_true=None, post_true=None) -> dict:
    out = {"kind": kind, "d_gz_b64": base64.b64encode(gzip.compress(json.dumps(d).encode(), mtime=0)).decode(),
           "rebuild": rebuild, "obs_sha256": s26.obs_sha(obs)}
    if kind == "positive":
        out.update(pre_mask_true=[int(x) for x in pre_true], post_mask_true=[int(x) for x in post_true])
    return out


def snapshot_of_receipt(r: dict) -> dict:
    """The exit snapshot a receipt carries."""
    return json.loads(gzip.decompress(base64.b64decode(r["d_gz_b64"])))


def _swap_masks(ctrl, env, rw, rec, snap, phase: str, mask, table, where: str) -> dict:
    """The mask checks of a passing pair (module docstring); returns the row's mask fields and the receipt's lists."""
    from rust_shop_panel import agent_row
    p = rec.choice
    pre = np.asarray(ctrl.restrict(snap, phase, mask, table), dtype=bool)
    live = np.asarray(env.action_masks(), dtype=bool)
    assert np.array_equal(pre, live), f"Round 33 shadow: the policy mask differs from env.action_masks() ({where})"
    sale = rao._entry(table, rao.SELL_JOKER, p["i"])                                       # noqa: SLF001
    check_sale(pre, sale, where)
    assert ctrl.agent, "Round 33 shadow: the controller needs its agent (the copy's env flags)"
    rb = s26.Rebuilt(agent_row(ctrl.agent)[1], snap.d, s26.rebuild_state(rw))
    c_sale = rao._entry(rb.table(), rao.SELL_JOKER, p["i"])                                # noqa: SLF001
    if c_sale is None or not rb.mask()[c_sale]:
        raise AssertionError(f"Round 33 shadow: the copy refuses R's sale {c_sale} ({where})")
    rb.step(c_sale, scripted=True)
    snap2, table2 = rs3.snapshot_of(rb.rw.cache), rb.table()
    k2 = rs3.find(snap2.d["areas"]["shop_jokers"], p["buy_sid"])
    buy = None if k2 is None else rao._entry(table2, rao.BUY, k2)                          # noqa: SLF001
    post_base = np.asarray(rb.rw.env.action_masks(), dtype=bool)
    post_policy = np.asarray(ctrl.restrict(snap2, phase, rb.mask(), table2), dtype=bool)
    check_buy(post_base, post_policy, buy, where)
    return {"pre_mask_ok": 1, "post_policy_ok": 1, "post_base_ok": 1, "sale_action": int(sale),
            "buy_action": int(buy), "_pre": np.flatnonzero(pre), "_post": np.flatnonzero(post_policy)}


def shadow_exit(env, rw, ctrl, seed: int, step: int, obs, mask, table, snap, phase: str, guard: bool,
                events_before: int) -> dict:
    """One shadow call (module docstring). `guard`: R's own block would fire here (no scripted decision, Ante 4-6).
    Appends and returns the `r33_log` row."""
    import torch

    import rust_scripted_shop as rss
    t0 = time.perf_counter()
    g: Game = ctrl.r33
    visit = len(ctrl.visits)
    where = f"seed {seed}, step {step}, visit {visit}"
    saved = (np.random.get_state(), random.getstate(), torch.random.get_rng_state())
    iso0 = rss.isolation_state(rw)
    try:
        rec = rao.decide(env, rw, seed, step, visit)
        r = rec.row
        sales, buys = g.sales.get(visit, 0), g.buys.get(visit, 0)
        row = {k: "" for k in COLUMNS}
        row.update(seed=int(seed), visit=visit, ante=int(r["ante"]), step=int(step), events_before=int(events_before),
                   r_guard=int(guard), dollars=int(r["dollars"]), n_jokers=int(r["n_jokers"]),
                   agent_joker_sales=sales, agent_joker_buys=buys, outcome=rec.outcome,
                   current_attempt=int(r["current_attempt"]), current_fail=int(r["current_fail"]),
                   pairs_legal=int(r["pairs_legal"]),
                   eligible=int(r["pairs_legal"]) - sum(int(r[f"inel_{x}"]) for x in rao.REASONS),
                   preflight_fail=int(r["preflight_fail"]), scorer_fail=int(r["scorer_fail"]),
                   degenerate=int(r["degenerate"]), passing=int(r["passing"]),
                   scored=sum(p.get("status") in ("pass", "fail") for p in rec.pairs),
                   current_mean="" if rec.old is None else float(rec.old.mean()))
        row["qualifying"] = int(qualifying(row["ante"], row["n_jokers"], row["dollars"], sales, buys))
        row["fully_scored_negative"] = int(fully_scored_negative(row))
        kept = None
        if rec.outcome == "swap":
            p = rec.choice
            row.update(sell_sid=int(p["sell_sid"]), sell_key=p["sell_key"], buy_sid=int(p["buy_sid"]),
                       buy_key=p["buy_key"], buy_slot=int(p["slot"]))
            m = _swap_masks(ctrl, env, rw, rec, snap, phase, mask, table, where)
            pre_true, post_true = m.pop("_pre"), m.pop("_post")
            row.update(m)
            if row["qualifying"] and not g.positive:
                g.positive, kept = True, receipt("positive", snap.d, s26.rebuild_state(rw), obs, pre_true, post_true)
        elif row["qualifying"] and row["fully_scored_negative"] and not g.negative:
            g.negative, kept = True, receipt("negative", snap.d, s26.rebuild_state(rw), obs)
        row["receipt"] = "" if kept is None else kept
    finally:
        np.random.set_state(saved[0])
        random.setstate(saved[1])
        torch.random.set_rng_state(saved[2])
    assert rss.isolation_state(rw) == iso0, f"Round 33 shadow changed the live game or a generator ({where})"
    row["seconds"] = round(time.perf_counter() - t0, 4)
    g.seconds += row["seconds"]
    g.log.append(row)
    return row
