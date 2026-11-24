"""shop26 Stage C evaluation glue (notes/decisions/rust_port/shop26/stageC_prereg.md sections 5.1, 5.3, 5.4, 6 and 8;
build design `shop26/stageC/build/design.md` W3): the Blueprint recorder of the evaluation arm, the AO1 parent scan,
and the Stage C admission table the panel's Stage C route checks.

Arms (rust_scripted_shop.ARMS, flag `s26c`, never `s26`): `AO1C` = the evaluation arm of P, O and OT alike (the network
plays the hands; no LH, no RR; AO VERSION 1 at shop exits of Antes 1-8, `ao_antes=ANTES_AO1`) with the recorder
(`s26c="rec"`). `AO1SC` = the AO1 parent scan (`s26c="scan"`): Stage B's shadow recorder (`shop26_stage_b.at_exit`,
unchanged) at every greedy shop NextRound of Antes 1-8 before AO1, each game's first eligible K exit and its stratum,
and K's choice there ranked in AO1's order (`k_ao1`), a shadow log that never steps the game.

**The recorder** (`GameC`, one per game) reads the live game and never changes it: every computation that builds a
throwaway game or runs AO1's decision is wrapped in an isolation assertion (`rust_scripted_shop.isolation_state`).
The blinds clock is the RunWrapper's `_blinds` (blinds completed; it equals the BlindRecorder's count). Streams:
- `c_acq`: every copier (Blueprint or Brainstorm) that joins the board, by sort id: phase, action, `how` ("buy" a
  shop BuyCard, "pick" a pack PickCard, "other"), blinds completed. Prereg 5.1's acquisitions are `buy` and `pick`.
- `c_sales`: every SellJoker of a held copier, in any phase, with the board just before the sale (`board`: the jokers'
  snapshot dicts as JSON), the copier's target on the actual order and under an immediate AO1 exit.
- `c_removed`: every copier that leaves the board: `how` "sold" (the step was its SellJoker) or "forced" (any other
  step), blinds completed, and whether the game ended on that step.
- `c_entries`: every SelectBlind that enters the blind, one row per copier on the board right after the select (the
  order the blind is played with; a boss such as Amber Acorn may shuffle it): the copier's target on that order
  (`live`: a target in `joker_order_rule.COMPAT`) and `face_down`; beside it, as a diagnostic, its target on the order
  carried into the select (`pre_*`). The (games) and (kept) lines count these rows (Sol code review r1 finding 1).
- `c_shop`: at every shop decision with a copier held, before any rule acts: the current target and the target under
  an immediate AO1 exit (`ao1_reason` "hidden" when a joker is face down, where AO1 would refuse).
- `c_opp`: per deal, the first shop decision (Antes 1-8) where a Blueprint offer passes plan 3.3's eligibility test
  (`copier_trade_rule.paths` on the live facts: a legal funded direct buy, or a legal S/D sale then a funded legal buy
  in K's isolated preflight), followed by sort id: `bought` (a buy at that same state counts), `lost_reroll`,
  `lost_exit`, `lost_other`, or `game_end`.
- `c_visits`: per shop visit with a Blueprint on the shelf: the decisions that showed one, the sort ids seen, those
  eligible at some decision and those bought. `c_packs`: per Blueprint shown in an opened pack: picked or not (the
  denominator of the Buffoon-pack picks).

`classify_window` turns `c_acq` + `c_removed` + the game's final blinds into prereg 5.1's voluntary-sale-within-one-blind
classes, with forced removals and games ending inside the window kept apart.

**The launch manifest** (prereg section 6) is written by the `manifest` command, which refuses anything
`check_manifest` refuses and prints the file's sha256 for `rust_shop_panel.py --stage-c-manifest M
--stage-c-manifest-sha256 SHA`:

    python scripts/shop26_stage_c.py manifest --stage C1 --agents shop26cp_s1+ov2 ... --arms AO1C \
        --deals 971000-971999 973000-973999 --out M.json        # the same ordered list for every agent
    python scripts/shop26_stage_c.py manifest --stage C2 ... --deal-list LIST --out M.json   # lines "AGENT DEAL"

The counted stages admit only their roles (`check_roles`: frozen parents for AO1SC, admitted C1 lane copies for AO1C
in C1 and the probe screens, and in C2O and C2 only the seed-slot copies their receipt schedules); `fixture` admits
stand-ins. C2-O's receipt is its eligibility, from the C1 cohort receipt (prereg 5.4); the conditional C2's is the
approved amendment (approval, the scheduled family, both screens passed, cohort, the parent-selected lists and the
ordinary block: `amendment_problems`; `c2_receipt` reads it, so no code edit is needed). The same receipt, checked by
sha256, schedules each full-budget seed-slot lane before its first step (`authorize`; Sol code review r3 finding 5), and
admission takes a copy only under the receipt it trained with. A C2O or C2 manifest binds the receipt's sha256, and the
panel takes the file with its logged sha256:

    python scripts/shop26_stage_c.py c2o-eligibility --cohort COHORT.json --cohort-sha256 SHA --out ELIG.json
    python scripts/shop26_stage_c.py manifest --stage C2O --agents shop26c2p1_s1+ov2 ... --arms AO1C \
        --deals 939000-939999 974000-974999 --receipt ELIG.json --out M.json
    python scripts/rust_shop_panel.py ... --stage-c-manifest M.json --stage-c-manifest-sha256 SHA \
        --stage-c-receipt ELIG.json --stage-c-receipt-sha256 ESHA --out OUT C1 launches may be sharded (by copy, by whole block);
a C1 result counts only through the cohort close, which checks every game's validity (`validity`, plan section 7) and
computes the (no collapse) line, and whose receipt the C1 record route takes alone: each complete, valid cell is
exported once, from the union of its shards (Sol code review r2 new findings 1 and 2):

    python scripts/shop26_stage_c.py close --results OUT1/results.json OUT2/results.json ... --out COHORT.json
    python scripts/rust_shop_panel.py --agents ... --arms AO1C --record --stage-c-cohort COHORT.json \
        --stage-c-cohort-sha256 SHA --entry ...
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import zipfile
from pathlib import Path
from typing import Any

import copier_trade_rule as kr
import joker_order_rule as jor
import shop26_stage_b as s26

ROOT = Path(__file__).resolve().parents[1]
VERSION = 1
BLUEPRINT = jor.BLUEPRINT
SELL_JOKER, SELECT_BLIND, REROLL, NEXT_ROUND, BUY, PICK = 9, 2, 5, 6, 8, 14
MODES = ("rec", "scan")

ACQ_COLUMNS = ("seed", "step", "visit", "phase", "ante", "blinds_done", "how", "action_type", "key", "sid")
SALE_COLUMNS = ("seed", "step", "visit", "phase", "ante", "blinds_done", "key", "sid", "index", "board_sids",
                "board_keys", "target_sid", "target_key", "live", "ao1_sids", "ao1_target_sid", "ao1_target_key",
                "ao1_live", "ao1_reason", "board")
REMOVED_COLUMNS = ("seed", "step", "phase", "ante", "blinds_done", "key", "sid", "how", "action_type", "final")
ENTRY_COLUMNS = ("seed", "step", "ante", "blind", "blinds_done", "key", "sid", "board_sids", "target_sid", "target_key",
                 "live", "face_down", "pre_sids", "pre_target_sid", "pre_target_key", "pre_live")
SHOP_COLUMNS = ("seed", "step", "visit", "ante", "blinds_done", "key", "sid", "board_sids", "target_sid", "target_key",
                "live", "ao1_sids", "ao1_target_sid", "ao1_target_key", "ao1_live", "ao1_reason")
OPP_COLUMNS = ("seed", "step", "visit", "ante", "blinds_done", "dollars", "sid", "slot", "cost", "path", "sales",
               "n_blueprint_trades", "fate", "fate_step", "fate_visit", "fate_action_type")
VISIT_COLUMNS = ("seed", "visit", "ante", "blinds_done", "decisions", "seen_sids", "eligible_sids", "bought_sids")
PACK_COLUMNS = ("seed", "step", "visit", "ante", "blinds_done", "sid", "pack", "picked", "pick_step")
COLUMNS = {"c_acq": ACQ_COLUMNS, "c_sales": SALE_COLUMNS, "c_removed": REMOVED_COLUMNS, "c_entries": ENTRY_COLUMNS,
           "c_shop": SHOP_COLUMNS, "c_opp": OPP_COLUMNS, "c_visits": VISIT_COLUMNS, "c_packs": PACK_COLUMNS}
STREAMS = {"rec": tuple(COLUMNS), "scan": ("s26_exits",)}
K_AO1_FIELDS = ("k_ao1_outcome", "k_ao1_key", "k_ao1_sid", "k_ao1_path", "k_ao1_sale_sid", "k_ao1_n_trades",
                "k_ao1_scorer_fail", "k_ao1_rank_order")

#: the files a Stage C evaluation or scan game runs: Stage B's list plus this module (their sha256s enter every
#: Stage C identity and the Stage C launch manifest)
CODE_FILES = (*s26.CODE_FILES, "shop26_stage_c.py")


def code_pins() -> dict[str, str]:
    here = Path(__file__).resolve().parent
    return {f: hashlib.sha256((here / f).read_bytes()).hexdigest() for f in CODE_FILES}


def config(mode: str) -> dict[str, Any]:
    assert mode in MODES, mode
    body = {"version": VERSION, "mode": mode, "reorder": jor.config(jor.ANTES_AO1),
            "clock": "RunWrapper._blinds (blinds completed)", "live": "copier target key in joker_order_rule.COMPAT",
            **({"streams": {k: list(v) for k, v in COLUMNS.items()},
                "opportunity": "first shop decision, Antes 1-8, a Blueprint offer in copier_trade_rule.paths' trades"}
               if mode == "rec" else
               {"recorder": s26.config(), "k_rank": "copier_trade_rule.choose, post-trade board in AO1 order "
                                                    "(replacement_rule.ao_order at every ante)"})}
    body["digest"] = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    return body


# ------------------------------------------------------------------------------------------------ targets
def targets(keys: list[str], sids: list[int]) -> dict[int, int | None]:
    """Copier sort id -> the sort id it copies on this order (the engine's rule, `joker_order_rule.assignment`)."""
    return jor.assignment(keys, sids)


def ao1_order(d: dict[str, Any]) -> tuple[list[int], str]:
    """The board's sort ids after an immediate AO1 exit (AO VERSION 1's decision at any ante) and AO's no-op reason;
    "hidden" (order unchanged) when a joker is face down, where AO1 refuses to read the board."""
    jk = d["areas"]["jokers"]
    if any(c.get("facing") == "back" for c in jk):
        return [int(c["sort_id"]) for c in jk], "hidden"
    dec = jor.decide(d)
    return dec.target_sids, dec.reason


def _target_fields(keys: list[str], sids: list[int], sid: int, prefix: str = "") -> dict[str, Any]:
    key_of = dict(zip(sids, keys))
    t = targets(keys, sids).get(sid)
    return {f"{prefix}target_sid": "-" if t is None else t, f"{prefix}target_key": "-" if t is None else key_of[t],
            f"{prefix}live": int(t is not None and key_of[t] in jor.COMPAT)}


def board_of(d: dict[str, Any]) -> tuple[list[str], list[int]]:
    jk = d["areas"]["jokers"]
    return [str(c["center"]) for c in jk], [int(c["sort_id"]) for c in jk]


def copier_fields(d: dict[str, Any], sid: int) -> dict[str, Any]:
    """A held copier's target on the actual order and under an immediate AO1 exit."""
    keys, sids = board_of(d)
    order, reason = ao1_order(d)
    key_of = dict(zip(sids, keys))
    return {"board_sids": " ".join(map(str, sids)), **_target_fields(keys, sids, sid),
            "ao1_sids": " ".join(map(str, order)), **_target_fields([key_of[s] for s in order], order, sid, "ao1_"),
            "ao1_reason": reason}


def _held(game) -> list[tuple[int, str]]:
    return [(int(c.sort_id), str(c.key)) for c in game.jokers]


# ------------------------------------------------------------------------------------------------ the recorder
class GameC:
    """Per-game Stage C recorder state (a fresh one per game: ShopController.__init__ runs at every start)."""

    def __init__(self) -> None:
        self.streams: dict[str, list[dict]] = {k: [] for k in COLUMNS}
        self.opp: dict | None = None
        self.visits: dict[int, dict] = {}
        self.packs: dict[int, dict] = {}
        self._pre: dict | None = None

    # ---------------------------------------------------------------------------- decision (before any rule acts)
    def at_decision(self, rw, seed: int, step: int, visit: int, phase: str, snap) -> None:
        if snap is None or phase not in ("shop", "pack_opening"):
            return
        import rust_scripted_shop as rss
        d = snap.d
        ante, blinds = int(d["round_resets"]["ante"]), int(rw._blinds)                          # noqa: SLF001
        if phase == "pack_opening":
            for c in d["areas"].get("pack_cards") or []:
                if c.get("center") == BLUEPRINT and int(c["sort_id"]) not in self.packs:
                    self.packs[int(c["sort_id"])] = {"seed": seed, "step": step, "visit": visit, "ante": ante,
                                                     "blinds_done": blinds, "sid": int(c["sort_id"]),
                                                     "pack": json.dumps(d.get("pack"), sort_keys=True, default=str),
                                                     "picked": 0, "pick_step": ""}
            return
        keys, sids = board_of(d)
        held = [(s, k) for s, k in zip(sids, keys) if k in jor.COPIERS]
        shelf = [c for c in d["areas"]["shop_jokers"] if c.get("center") == BLUEPRINT]
        if not held and not shelf:
            return
        iso = rss.isolation_state(rw)
        for sid, key in held:
            self.streams["c_shop"].append({"seed": seed, "step": step, "visit": visit, "ante": ante,
                                           "blinds_done": blinds, "key": key, "sid": sid, **copier_fields(d, sid)})
        if shelf and ante in jor.ANTES_AO1:
            p = kr.paths(*kr.live_facts(rw))
            bp = [t for t in p.trades if t.key == BLUEPRINT]
            v = self.visits.setdefault(visit, {"seed": seed, "visit": visit, "ante": ante, "blinds_done": blinds,
                                               "decisions": 0, "seen_sids": set(), "eligible_sids": set(),
                                               "bought_sids": set()})
            v["decisions"] += 1
            v["seen_sids"] |= {int(c["sort_id"]) for c in shelf}
            v["eligible_sids"] |= {t.sid for t in bp}
            if bp and self.opp is None:
                t = min(bp, key=lambda t: (t.slot, t.sale is not None))
                self.opp = {"seed": seed, "step": step, "visit": visit, "ante": ante, "blinds_done": blinds,
                            "dollars": int(d["game"]["dollars"]), "sid": t.sid, "slot": t.slot, "cost": t.cost,
                            "path": "direct" if any(x.sid == t.sid and x.sale is None for x in bp) else "sale",
                            "sales": " ".join(str(x.sale_sid) for x in bp if x.sid == t.sid and x.sale is not None),
                            "n_blueprint_trades": len(bp), "fate": "", "fate_step": "", "fate_visit": "",
                            "fate_action_type": ""}
        assert rss.isolation_state(rw) == iso, f"shop26 Stage C recorder changed the live game (seed {seed}, step {step})"

    # ---------------------------------------------------------------------------- around each agent step
    def before_step(self, rw, seed: int, step: int, visit: int, phase: str, fa) -> None:
        held = _held(rw.cache.game)
        t = None if fa is None else int(fa.action_type)
        self._pre = {"seed": seed, "step": step, "visit": visit, "phase": phase, "held": held, "action_type": t,
                     "blinds": int(rw._blinds), "ante": int(rw._ante()), "sold": None, "select": None}  # noqa: SLF001
        if t == SELL_JOKER and fa.entity_target is not None and fa.entity_target < len(held) \
                and held[fa.entity_target][1] in jor.COPIERS:
            import rust_scripted_shop as rss
            import rust_shop_state as rs3
            iso = rss.isolation_state(rw)
            d = rs3.snapshot_of(rw.cache).d
            sid, key = held[fa.entity_target]
            keys, sids = board_of(d)
            self._pre["sold"] = sid
            self.streams["c_sales"].append({
                "seed": seed, "step": step, "visit": visit, "phase": phase, "ante": int(d["round_resets"]["ante"]),
                "blinds_done": int(rw._blinds), "key": key, "sid": sid, "index": int(fa.entity_target),   # noqa: SLF001
                "board_keys": " ".join(keys), **copier_fields(d, sid),
                "board": json.dumps(copy.deepcopy(d["areas"]["jokers"]), sort_keys=True, default=str)})
            assert rss.isolation_state(rw) == iso, f"shop26 Stage C sale snapshot changed the game (seed {seed})"
        if t == SELECT_BLIND and any(k in jor.COPIERS for _, k in held):   # the entry is read after the select
            import rust_shop_state as rs3            # (after_step); the order carried into it is kept as a diagnostic
            d = rs3.snapshot_of(rw.cache).d
            keys, sids = board_of(d)
            self._pre["select"] = {"ante": int(d["round_resets"]["ante"]), "blind": str(d["game"].get("blind_on_deck", "")),
                                   "pre_sids": " ".join(map(str, sids)),
                                   "pre": {sid: _target_fields(keys, sids, sid, "pre_")
                                           for sid, key in zip(sids, keys) if key in jor.COPIERS}}

    def after_step(self, rw, done: bool) -> None:
        pre, self._pre = self._pre, None
        if pre is None:
            return
        game = rw.cache.game
        held = _held(game)
        before = dict(pre["held"])
        now = dict(held)
        ante, t = pre["ante"], pre["action_type"]
        for sid, key in held:
            if key in jor.COPIERS and sid not in before:
                how = "buy" if pre["phase"] == "shop" and t == BUY else "pick" if pre["phase"] == "pack_opening" and \
                    t == PICK else "other"
                self.streams["c_acq"].append({"seed": pre["seed"], "step": pre["step"], "visit": pre["visit"],
                                              "phase": pre["phase"], "ante": ante, "blinds_done": pre["blinds"],
                                              "how": how, "action_type": t, "key": key, "sid": sid})
                if how == "buy" and pre["visit"] in self.visits and key == BLUEPRINT:
                    self.visits[pre["visit"]]["bought_sids"].add(sid)
                if how == "pick" and sid in self.packs:
                    self.packs[sid].update(picked=1, pick_step=pre["step"])
        for sid, key in pre["held"]:
            if key in jor.COPIERS and sid not in now:
                self.streams["c_removed"].append({
                    "seed": pre["seed"], "step": pre["step"], "phase": pre["phase"], "ante": ante,
                    "blinds_done": pre["blinds"], "key": key, "sid": sid,
                    "how": "sold" if pre["sold"] == sid else "forced", "action_type": t, "final": int(bool(done))})
        sel = pre.get("select")
        if sel is not None and not done and rw._phase() != "blind_select":                    # noqa: SLF001
            import rust_shop_state as rs3            # the blind was entered: the board it is played with
            d = rs3.snapshot_of(rw.cache).d
            keys, sids = board_of(d)
            down = int(any(c.get("facing") == "back" for c in d["areas"]["jokers"]))
            for sid, key in zip(sids, keys):
                if key in jor.COPIERS:
                    self.streams["c_entries"].append({
                        "seed": pre["seed"], "step": pre["step"], "ante": sel["ante"], "blind": sel["blind"],
                        "blinds_done": pre["blinds"], "key": key, "sid": sid, "board_sids": " ".join(map(str, sids)),
                        **_target_fields(keys, sids, sid), "face_down": down, "pre_sids": sel["pre_sids"],
                        **sel["pre"].get(sid, {"pre_target_sid": "-", "pre_target_key": "-", "pre_live": "-"})})
        o = self.opp
        if o is not None and not o["fate"]:
            shelf = {int(c.sort_id) for c in game.shop_jokers}
            if o["sid"] in now:
                o["fate"] = "bought"
            elif o["sid"] not in shelf:
                o["fate"] = {REROLL: "lost_reroll", NEXT_ROUND: "lost_exit"}.get(t, "lost_other")
            elif done:
                o["fate"] = "game_end"
            if o["fate"]:
                o.update(fate_step=pre["step"], fate_visit=pre["visit"], fate_action_type=t)

    # ---------------------------------------------------------------------------- the game's row
    def row_fields(self, blinds_end: int) -> dict[str, Any]:
        if self.opp is not None and not self.opp["fate"]:
            self.opp["fate"] = "game_end"
        acq = self.streams["c_acq"]
        out = {k: list(v) for k, v in self.streams.items()}
        out["c_opp"] = [] if self.opp is None else [dict(self.opp)]
        out["c_visits"] = [{**v, **{k: " ".join(map(str, sorted(v[k]))) for k in ("seen_sids", "eligible_sids",
                                                                                   "bought_sids")}}
                           for _, v in sorted(self.visits.items())]
        out["c_packs"] = [self.packs[s] for s in sorted(self.packs)]
        bp = [a for a in acq if a["key"] == BLUEPRINT and a["how"] in ("buy", "pick")]
        ent = [e for e in self.streams["c_entries"] if e["key"] == BLUEPRINT]
        return {"c_blinds_end": blinds_end, "c_bp_acquired": len(bp),
                "c_bp_sold": sum(1 for s in self.streams["c_sales"] if s["key"] == BLUEPRINT),
                "c_bp_entries": len(ent), "c_bp_live_entries": sum(int(e["live"]) for e in ent),
                "c_opportunity": int(self.opp is not None), "c_opportunity_fate": "" if self.opp is None else
                self.opp["fate"], **out}


def classify_window(acq: list[dict], removed: list[dict], blinds_end: int | dict[int, int]) -> list[dict]:
    """Prereg 5.1, per acquisition (rows of `c_acq` with how buy or pick): `sold_within` (its SellJoker while blinds
    completed <= the count at acquisition + 1, same-shop, blind and pack sales included), `forced_within` (removed by
    any other step inside the window), `ended_within` (held when the game ended inside the window), or `kept` (held
    through the window). `observed` = the whole window was seen (blinds reached acquisition + 2, or the copier left
    the board inside it). `blinds_end`: the game's `c_blinds_end`, or {deal: c_blinds_end} for a job's streams
    (rows are matched by deal and sort id, since sort ids repeat across games)."""
    gone = {(int(r["seed"]), int(r["sid"])): r for r in removed}
    out = []
    for a in acq:
        if a["how"] not in ("buy", "pick"):
            continue
        b0, r = int(a["blinds_done"]), gone.get((int(a["seed"]), int(a["sid"])))
        end = int(blinds_end[int(a["seed"])] if isinstance(blinds_end, dict) else blinds_end)
        if r is not None and int(r["blinds_done"]) <= b0 + 1:
            cls = "sold_within" if r["how"] == "sold" else "forced_within"
        elif end <= b0 + 1 and (r is None or int(r["blinds_done"]) > b0 + 1):
            cls = "ended_within"
        else:
            cls = "kept"
        out.append({"seed": a["seed"], "sid": a["sid"], "key": a["key"], "acq_blinds": b0, "class": cls,
                    "observed": int(cls in ("sold_within", "forced_within", "kept"))})
    return out


# ------------------------------------------------------------------------------------------------ the AO1 scan
def choose_ao1(d: dict[str, Any], trades: list) -> tuple[Any, dict]:
    """K's choice among `trades` with each post-trade board scored in AO1's order (AO VERSION 1's target at every ante,
    `replacement_rule.ao_order`): `copier_trade_rule.choose` with that order, as stageC/facts/scripts/ao1_k_rerank.py
    ranks it. Ties as K's (direct, lower sale index, lower slot)."""
    import replacement_rule as rr
    if len(trades) == 1:                         # K executes a single feasible trade without scoring
        t, info = kr.choose(d, trades, "AO")
    else:
        try:
            est = rr.Estimator.from_state(d)
        except Exception as e:                   # noqa: BLE001 (logged): no trade can be scored, as K
            return None, {"n_trades": len(trades), "k_scorer_fail": len(trades),
                          "unsupported": f"{type(e).__name__}: {str(e)[:80]}"}

        def scorer(_d, ts):
            return [est.scores_in_order(rr.neutral(ts[0].post), rr.ao_order(ts[0].post)[0])]
        t, info = kr.choose(d, trades, "AO", scorer=scorer)
    if t is not None:
        info["rank_order"] = " ".join(str(int(c["sort_id"])) for c in rr.ao_order(t.post)[0])
    return t, info


def scan_exit(env, rw, ctrl, seed: int, step: int, obs, mask, table, snap, phase: str) -> None:
    """AO1SC at a greedy shop NextRound of Antes 1-8, before AO1: Stage B's recorder (rows, first eligible exit and
    stratum; K never fires: the arm has no `k`), then, at the game's first eligible exit, K's choice in AO1 order."""
    import rust_scripted_shop as rss
    g26 = ctrl.g26
    first_before = g26.first_eligible_step
    res = s26.at_exit(env, rw, ctrl, seed, step, obs, mask, table, snap, phase, None)
    assert res.steps == 0 and not res.fired, "AO1SC: K never fires in the scan"
    if first_before < 0 <= g26.first_eligible_step:
        iso = rss.isolation_state(rw)
        d, sellable, buyable, hidden, stone = kr.live_facts(rw)
        p = kr.paths(d, sellable, buyable, hidden, stone)
        t, info = choose_ao1(d, p.trades)
        assert rss.isolation_state(rw) == iso, f"AO1SC: K's AO1 ranking changed the game (seed {seed}, step {step})"
        ctrl.k_ao1 = {"k_ao1_outcome": "trade" if t is not None else "no_trade_unsupported",
                      "k_ao1_key": "" if t is None else t.key, "k_ao1_sid": "" if t is None else t.sid,
                      "k_ao1_path": "" if t is None else ("direct" if t.sale is None else "sale"),
                      "k_ao1_sale_sid": "" if t is None or t.sale is None else t.sale_sid,
                      "k_ao1_n_trades": int(info.get("n_trades", len(p.trades))),
                      "k_ao1_scorer_fail": int(info.get("k_scorer_fail", 0)),
                      "k_ao1_rank_order": info.get("rank_order", "")}


# ------------------------------------------------------------------------------------------------ admission
FIXTURE = (989000, 989099)
#: stage -> arm -> the deal blocks it may play (prereg section 8). `fixture` (989000-989099, checked against the
#: campaign log and every reserved block of rust_scripted_shop.check_deal) is for smokes and tests only. C2O and C2
#: also need their receipt (`c2_receipt`): C2-O plays both its blocks in full, a C2 copy exactly its lineage's list in
#: the approved amendment (inside these blocks).
STAGE_BLOCKS: dict[str, dict[str, tuple[tuple[int, int], ...]]] = {
    "C1": {"AO1C": ((971000, 971999), (973000, 973999))},
    "probe": {"AO1SC": ((925500, 926999),), "AO1C": ((925500, 926999),)},
    "C2scan": {"AO1SC": ((934000, 938999),)},
    "C2O": {"AO1C": ((939000, 939999), (974000, 974999))},     # prereg 5.4 C2-O: the two ordinary blocks
    "C2": {"AO1C": ((934000, 938999), (939000, 939999))},      # prereg 5.4 conditional C2: parent lists + ordinary block
    "fixture": {"AO1C": (FIXTURE,), "AO1SC": (FIXTURE,)},
}
MANIFEST_KEYS = ("tool", "stage", "cells", "deals", "models", "code")
MANIFEST_TOOL = "shop26 stage C launch"

# ------------------------------------------------------------------------------------------------ counted roles
# Sol code review r1 finding 2, r2 finding 4. The counted stages admit only their preregistered roles and model
# artifacts: AO1SC (parent scans, stages probe and C2scan) the three frozen parents; AO1C in C1 and in the probe-block
# screens (plan 4 readout 4) the nine C1 lane copies, each checked against its trainer manifest and lane records
# (`lane_copy`); AO1C in C2O and C2 the seed-slot copies (seed_slots.tsv) that the stage's receipt schedules, each
# checked the same way with its slot's seed: C2-O's eligibility receipt (`c2o-eligibility`, from a complete, valid C1
# close whose (no collapse) line passed; P and O slots 1-5) or the conditional C2's approved amendment (arm, n, slots,
# per-lineage lists; `c2_receipt`). The fixture stage (989000-989099) takes any model: stand-ins and smokes.
#: the shop13c finals (plan 4 "Start"; shop26_check.MODEL_SHA256, the lane's PARENT_SHA256_K) and their step counters
PARENT_SHA256 = {1: "164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
                 2: "e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
                 3: "68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce"}
PARENT_STEPS = {1: 6_006_272, 2: 6_005_872, 3: 6_006_272}
#: C1 lane runs (scripts/shop26c_mac_lanes.sh): arm, the trainer's --joker-layer mode, the copier teacher
C1_RUNS = {"shop26cp": ("P", "record", False), "shop26co": ("O", "ao1", False), "shop26cot": ("OT", "ao1", True)}
C1_STEPS, C1_FINAL, C1_ROLLOUT, C1_ENVS = 1_000_000, 1_000_960, 2560, 5   # code_facts 2: 391 rollouts of 2,560
C1_GATES = (250_000, 500_000, 750_000)   # the lane's production gate milestones after the parent (plan 4 lane checks)
C1_MILESTONE = 500_000                   # the +500k milestone: the weights after update 195 (prereg 4.2)
LANE_RECORD_TOOL = "shop26 stage C lane record"                           # shop26c_mac_lanes.sh lane_record
C1_BLOCKS = ((971000, 971999), (973000, 973999))                          # prereg 5.3: the fixed sample
_B = [list(range(lo, hi + 1)) for lo, hi in C1_BLOCKS]
C1_LISTS = (_B[0], _B[1], _B[0] + _B[1])                                  # whole blocks, in order (shards allowed)
C1_COPIES = tuple(f"{run}_s{k}+ov2" for run in C1_RUNS for k in (1, 2, 3))
COHORT_TOOL = "shop26 stage C1 cohort"
#: the frozen seed-slot table (prereg 2; freeze receipt section 3): (arm, sK, slot) -> PPO seed 100 + 5 x row index
SEED_SLOTS = ROOT / "notes/decisions/rust_port/shop26/stageC/seed_slots.tsv"
SEED_SLOTS_SHA256 = "b8f21f116712633b959bc9ae6ade45a9abd891119b3eef61b1bc6950605f2cf7"
#: the seed-slot lane runs (reevaluate.SHOP26C2_RUNS; scripts/shop26c_mac_lanes.sh): run -> (arm, slot)
C2_RUNS = {f"shop26c2{a.lower()}{s}": (a, s) for a in ("P", "O", "OT") for s in range(1, 11)}
RECEIPT_STAGES = ("C2O", "C2")
C2O_COHORT = {"P": [1, 2, 3, 4, 5], "O": [1, 2, 3, 4, 5]}          # prereg 5.4: slots 1-5 of the P and O cells
C2O_LIST = [*range(939000, 940000), *range(974000, 975000)]         # prereg 5.4: both ordinary blocks, in full
ELIGIBILITY_TOOL = "shop26 stage C2-O eligibility"
AMENDMENT_TOOL = "shop26 stage C2 amendment"


def parent_lineage(agent: str) -> int | None:
    """K of a frozen parent's agent name `shop13c_sK+ov2`, else None."""
    return next((k for k in PARENT_SHA256 if agent == f"shop13c_s{k}+ov2"), None)


def c1_role(agent: str) -> tuple[str, int] | None:
    """(lane run, K) of a C1 copy's agent name `<run>_sK+ov2`, else None."""
    return next(((run, k) for run in C1_RUNS for k in (1, 2, 3) if agent == f"{run}_s{k}+ov2"), None)


def seed_slots(path: Path = SEED_SLOTS) -> dict[tuple[str, int, int], int]:
    """The frozen seed-slot table at its pinned sha256: (arm, K, slot) -> PPO seed (its prefix TRAIN{seed}x)."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != SEED_SLOTS_SHA256:
        raise SystemExit(f"Stage C: {path} is not the frozen seed-slot table (sha256 {SEED_SLOTS_SHA256[:12]})")
    lines = raw.decode().splitlines()
    head = lines[0].split("\t")
    out = {}
    for line in lines[1:]:
        r = dict(zip(head, line.split("\t")))
        seed = int(r["ppo_seed"])
        assert r["deal_prefix"] == f"TRAIN{seed}x" and r["lineage"].startswith("s"), r
        out[(r["arm"], int(r["lineage"][1:]), int(r["slot"]))] = seed
    return out


def lane_role(agent: str) -> dict[str, Any] | None:
    """A Stage C lane copy's role from its agent name: a C1 copy `<run>_sK+ov2` (PPO seed K+80) or a seed-slot copy
    `shop26c2<arm><slot>_sK+ov2` (its slot's seed); run, K, arm, the trainer's --joker-layer mode, the teacher, the seed
    and the slot (None for C1). None for any other name."""
    if (c1 := c1_role(agent)) is not None:
        run, k = c1
        arm, mode, teacher = C1_RUNS[run]
        return {"run": run, "k": k, "arm": arm, "mode": mode, "teacher": teacher, "seed": k + 80, "slot": None}
    run, k = next(((run, k) for run in C2_RUNS for k in (1, 2, 3) if agent == f"{run}_s{k}+ov2"), (None, None))
    if run is None:
        return None
    arm, slot = C2_RUNS[run]
    _, mode, teacher = next(v for v in C1_RUNS.values() if v[0] == arm)
    return {"run": run, "k": k, "arm": arm, "mode": mode, "teacher": teacher, "seed": seed_slots()[(arm, k, slot)],
            "slot": slot}


def production_gates(k: int, anchor: int) -> list[str]:
    """The gate records of a full-budget lane (shop26c_mac_lanes.sh, plan 4 lane checks; Sol code review r2 finding 3):
    untrunk, update health and the S1-S3 readout at parent + 250k, + 500k and + 750k, untrunk and the readout at final,
    and the first-deal readout."""
    out = []
    for t in (*(anchor + g for g in C1_GATES), "final"):
        out += [f"untrunk_s{k}_{t}.pass", *([f"health_s{k}_{t}.pass"] if t != "final" else []), f"stop_s{k}_{t}.readout"]
    return [*out, f"deals_s{k}.readout"]


def record_files(anchor: int, teacher: bool) -> list[str]:
    """The run-folder files a full-budget lane's completion record binds: the trainer manifest, the trainer's artifact
    lines (`ARTIFACT_LEDGER`), final.zip, the +500k milestone (the weights after update 195) and its sidecar, and the
    teacher log of a teacher arm."""
    m = anchor + C1_MILESTONE
    return ["manifest.json", ARTIFACT_LEDGER, "final.zip", f"ckpt/ppo_{m}_steps.zip", f"ckpt/ppo_{m}_steps.json",
            *(["shop_teacher.jsonl"] if teacher else [])]


#: Sol code review r3 finding 2: the trainer's artifact lines (train_ppo_baseline.record_artifact), one {"run", "file",
#: "sha256"} per milestone zip, sidecar, final.zip and teacher log, appended as each is written
ARTIFACT_LEDGER = "artifacts.jsonl"


def read_ledger(run_dir: Path, run: str) -> dict[str, str] | None:
    """{file: sha256 at its save} from the run folder's ARTIFACT_LEDGER, or None when it is missing, unreadable or
    holds a line of another run than `run`."""
    try:
        rows = [json.loads(x) for x in (Path(run_dir) / ARTIFACT_LEDGER).read_text().splitlines()]
    except (OSError, ValueError):
        return None
    if not rows or any(not isinstance(r, dict) or r.get("run") != run for r in rows):
        return None
    return {str(r["file"]): str(r["sha256"]) for r in rows}


def gate_artifact(name: str) -> str:
    """The file a lane gate pass checked (shop26c_mac_lanes.sh gates_at): untrunk at a milestone its zip, at final
    final.zip; update health its milestone's sidecar."""
    gate, _, rest = name.removesuffix(".pass").partition("_s")
    t = rest.split("_", 1)[1]
    if gate == "untrunk":
        return "final.zip" if t == "final" else f"ckpt/ppo_{t}_steps.zip"
    return f"ckpt/ppo_{t}_steps.json"


def sha256_of(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def check_record_file(c: dict, rel: str) -> Path:
    """The run-folder file `rel` of an admitted copy `c` (lane_copy's facts), after checking its sha256 against the
    copy's completion record; SystemExit when it is missing or differs."""
    p = c["run_dir"] / rel
    want = c["record"]["files"].get(rel)
    if want is None or not p.is_file() or sha256_of(p) != want:
        raise SystemExit(f"Stage C: {c['agent']}: {p} is not the file its completion record (lane_done) binds")
    return p


def lane_copy(agent: str, root: Path | None = None, model_sha: str | None = None) -> dict[str, Any]:
    """A Stage C lane copy's run folder (its reevaluate greedy row's folder under `root`) against its preregistration
    (prereg 2, 4.2, 6; plan 4 "Start", "Recipe", lane checks; plan 6 "lane checks and checkpoints as C1"; plan 7): the
    trainer manifest names the lineage's frozen parent as a fresh `--init-from` start (no --resume, no recovery), the
    arm's layer mode and teacher, the copy's PPO seed (`lane_role`: K+80 for C1, the slot's for a seed-slot copy) with
    the deal prefix TRAIN{seed}x (`--seed-in-prefix`, `--reseed`) and first deals seed..seed+4, the full budget
    (timesteps parent + 1,000,000; final.zip at parent + 1,000,960, rollout 2,560); a matching first-deal readout; and
    the lane's completion record `lane_done` (Sol code review r2): this copy, the full budget on the production gate
    schedule with every gate record, and the sha256 of the files read here (manifest, final.zip, gate records;
    `model_sha`, the hash the evaluator computed, must be the record's final.zip); and (Sol code review r3 finding 2)
    final.zip, the +500k milestone, its sidecar and the teacher log as the trainer recorded them at their save
    (`ARTIFACT_LEDGER`, bound by the record), each gate pass naming the artifact it checked with that sha256. Returns the
    copy's facts, the record included; SystemExit on any failure."""
    from rust_shop_panel import agent_row
    role = lane_role(agent)
    if role is None:
        raise SystemExit(f"Stage C: {agent} is not a Stage C lane copy (C1 {', '.join(C1_COPIES)}; or a seed-slot copy "
                         f"shop26c2<arm><slot>_sK+ov2)")
    run, k, arm, mode, teacher, seed = (role[x] for x in ("run", "k", "arm", "mode", "teacher", "seed"))
    what = "C1 copy" if role["slot"] is None else f"seed-slot copy ({arm}, s{k}, slot {role['slot']})"
    anchor = PARENT_STEPS[k]
    model = Path(ROOT if root is None else root) / agent_row(agent)[0]
    d = model.parent
    gates = d.with_name(d.name + ".gates")
    for p in (d / "manifest.json", model, gates / "lane_done", gates / f"deals_s{k}.readout"):
        if not p.is_file():
            raise SystemExit(f"Stage C: {agent}: {p} missing (a lane copy is admitted only with its lane's records)")
    try:
        rec = json.loads((gates / "lane_done").read_text())
        assert isinstance(rec, dict) and rec.get("tool") == LANE_RECORD_TOOL
    except (ValueError, AssertionError):
        raise SystemExit(f"Stage C: {agent}: {gates / 'lane_done'} is not a lane completion record") from None
    files, grec = rec.get("files") or {}, rec.get("gates") or {}
    m = json.loads((d / "manifest.json").read_text())
    a = m.get("args") or {}
    jl = m.get("joker_layer") or {}
    with zipfile.ZipFile(model) as z:
        final = json.loads(z.read("data"))
    parent_path = agent_row(f"shop13c_s{k}+ov2")[0]
    checks = [
        ("parent: a fresh --init-from start from shop13c_s{k}/final.zip".format(k=k),
         a.get("init_from") == parent_path and (m.get("init_from") or {}).get("sha256") == PARENT_SHA256[k]),
        ("no resume or recovery (restart from the parent only)", not a.get("resume") and "recoveries" not in m),
        (f"seed {seed}", a.get("seed") == seed and (m.get("effective") or {}).get("seed") == seed),
        (f"deal prefix TRAIN{seed}x (--seed-in-prefix)", a.get("seed_in_prefix") is True),
        ("--reseed", a.get("reseed") is True),
        (f"arm {arm} (--joker-layer {mode})", a.get("joker_layer") == mode and jl.get("mode") == mode),
        (f"teacher {'s' + str(k) if teacher else 'absent'}",
         (a.get("shop_teacher_lineage") == f"s{k}" and bool(m.get("shop_teacher"))) if teacher else
         ("shop_teacher" not in a and not m.get("shop_teacher"))),
        (f"budget: anchor {anchor}, timesteps {anchor + C1_STEPS}, final.zip at {anchor + C1_FINAL}",
         m.get("milestone_anchor") == anchor and a.get("timesteps") == anchor + C1_STEPS
         and int(final["num_timesteps"]) == anchor + C1_FINAL
         and int(final["n_steps"]) * int(final["n_envs"]) == C1_ROLLOUT),
        (f"first deals {seed}..{seed + C1_ENVS - 1}",                  # the layer's game_seed_of strings
         jl.get("first_deals") == [str(seed + i) for i in range(C1_ENVS)]),
    ]
    r = json.loads((gates / f"deals_s{k}.readout").read_text())
    want = {str(i): str(seed + i) for i in range(C1_ENVS)}
    checks.append((f"lane first-deal readout (deals {seed}..{seed + C1_ENVS - 1}, prefix TRAIN{seed}x)",
                   r.get("match") is True and r.get("want_prefix") == f"TRAIN{seed}x" and r.get("first_reset") == want
                   and r.get("want_first_reset") == want
                   and all(str(r.get("first_autoreset", {}).get(str(i), "")).startswith(f"TRAIN{seed}x{i}_")
                           for i in range(C1_ENVS))))
    need = production_gates(k, anchor)
    checks += [
        (f"completion record of {run} s{k} (seed {seed}, start {anchor})",
         (rec.get("run"), rec.get("lineage"), rec.get("seed"), rec.get("start")) == (run, k, seed, anchor)),
        (f"budget and schedule in the completion record: {C1_STEPS} steps, gates every {C1_GATES[0]}",
         (rec.get("lane_steps"), rec.get("gate_every")) == (C1_STEPS, C1_GATES[0])),
        ("the production gate records in the completion record and on disk (untrunk, update health and S1-S3 at +250k, "
         "+500k, +750k; final)", sorted(grec) == sorted(need)
         and all((gates / g).is_file() and sha256_of(gates / g) == grec[g] for g in need)),
        ("the completion record binds the manifest, final.zip, the +500k milestone and its sidecar"
         + (" and the teacher log" if teacher else ""), sorted(files) == sorted(record_files(anchor, teacher))),
        ("final.zip and the manifest are the files the completion record binds",
         files.get("final.zip") == sha256_of(model) and files.get("manifest.json") == sha256_of(d / "manifest.json")
         and (model_sha is None or model_sha == files.get("final.zip"))),
    ]
    # Sol code review r3 finding 2: each artifact bound to this lane when it was written, each gate pass to the artifact
    # it checked; a file put in the folder after its save, or a completion record written over one, is refused
    led = read_ledger(d, f"{run}_s{k}") if (d / ARTIFACT_LEDGER).is_file() and \
        files.get(ARTIFACT_LEDGER) == sha256_of(d / ARTIFACT_LEDGER) else None

    def pass_ok(g: str) -> bool:
        try:
            x = json.loads((gates / g).read_text())
        except (OSError, ValueError):
            return False
        if x == {"waived": True}:
            return g in (rec.get("waived") or [])
        return led is not None and led.get(gate_artifact(g)) is not None and \
            x == {"artifact": gate_artifact(g), "sha256": led[gate_artifact(g)]}
    checks += [
        ("the artifacts as the trainer recorded them at their save (artifacts.jsonl, bound by the completion record): "
         "final.zip, the +500k milestone and its sidecar" + (", the teacher log" if teacher else ""),
         led is not None and all(led.get(f) == files.get(f) for f in record_files(anchor, teacher)
                                 if f not in ("manifest.json", ARTIFACT_LEDGER))),
        ("each gate pass names the artifact it checked, as the trainer recorded it",
         all(pass_ok(g) for g in need if g.endswith(".pass"))),
    ]
    bad = [what for what, ok in checks if not ok]
    if bad:
        raise SystemExit(f"Stage C: {agent} ({d}) is not its preregistered {what}: {'; '.join(bad)}")
    return {"agent": agent, "run_dir": d, "arm": arm, "lineage": k, "seed": seed, "slot": role["slot"],
            "anchor": anchor, "final_steps": anchor + C1_FINAL, "manifest": m, "record": rec}


#: prereg 5.4 and plan 6, the conditional C2's frozen design as its amendment must carry it (Sol code review r3 finding 5)
C2_PARENT_BLOCK = (934000, 938999)        # the parents' fresh scan block: each lineage's parent-selected list
C2_ORDINARY = (939000, 939999)            # the ordinary block, played in full by every C2 copy (the HURTS guard)
FAMILY_ALPHA = {("C2",): 0.05, ("C2O", "C2"): 0.025}   # the scheduled family: one endpoint at 0.05, both under Holm
OVERLAP_SHARE = (1, 5)                    # overlap screen: at least 20% of each lineage's listed probe-block deals
PRECISION_TAU, PRECISION_POWER, PRECISION_PAIRS = 0.25, 0.80, 30   # precision screen: tau binds, 80% power, 30 pairs
LINEAGES = ("s1", "s2", "s3")


def _hex64(x) -> bool:
    return isinstance(x, str) and re.fullmatch(r"[0-9a-f]{64}", x) is not None


def amendment_problems(doc: dict) -> list[str]:
    """Why `doc` is not an approved conditional-C2 amendment (prereg 5.4, plan 6; Sol code review r3 finding 5). It must
    carry: tool AMENDMENT_TOOL, stage C2, `approved` true; the advancing `arm` (O or OT) and `n` (5-10); the scheduled
    `family` ({"endpoints": ["C2"] at alpha 0.05, or ["C2O", "C2"] at 0.025 with "c2o_receipt_sha256", the C2-O
    eligibility receipt whose slots C2 shares}); both `screens` passed (overlap: per lineage a numerator and a non-zero
    denominator with numerator/denominator at least 20%; precision: tau 0.25, the family's alpha, this n, power at least
    0.80, at least 30 paired deals per lineage); the `cohort` {"P": [1..n], arm: [1..n]}; `parent_lists` {"s1", "s2",
    "s3"}: each lineage's non-empty parent-selected list inside C2_PARENT_BLOCK, every deal once; and `ordinary`
    [939000, 939999], the ordinary block (both lists required). Empty: approved."""
    out = []
    if doc.get("tool") != AMENDMENT_TOOL or doc.get("stage") != "C2":
        out.append(f"tool {AMENDMENT_TOOL!r}, stage C2")
    if doc.get("approved") is not True:
        out.append("approved true (the logged council approval)")
    arm, n = doc.get("arm"), doc.get("n")
    if arm not in ("O", "OT") or type(n) is not int or not 5 <= n <= 10:
        out.append("arm O or OT, n 5-10")
    elif doc.get("cohort") != {"P": list(range(1, n + 1)), arm: list(range(1, n + 1))}:
        out.append("cohort {P: [1..n], arm: [1..n]}")
    fam = doc.get("family") if isinstance(doc.get("family"), dict) else {}
    ends = tuple(fam.get("endpoints") or ())
    alpha = FAMILY_ALPHA.get(ends)
    if alpha is None or fam.get("alpha") != alpha or ("C2O" in ends) != _hex64(fam.get("c2o_receipt_sha256")):
        out.append("family: endpoints [C2] at alpha 0.05, or [C2O, C2] at 0.025 with the C2-O receipt's sha256")
    scr = doc.get("screens") if isinstance(doc.get("screens"), dict) else {}
    ov = scr.get("overlap") if isinstance(scr.get("overlap"), dict) else {}
    ol = ov.get("lineages") if isinstance(ov.get("lineages"), dict) else {}
    num, den = OVERLAP_SHARE
    if not (ov.get("pass") is True and sorted(ol) == list(LINEAGES) and all(
            isinstance(v, dict) and type(v.get("numerator")) is int and type(v.get("denominator")) is int
            and v["denominator"] > 0 and den * v["numerator"] >= num * v["denominator"] for v in ol.values())):
        out.append("overlap screen passed (per lineage numerator / denominator >= 20%, denominator > 0)")
    pc = scr.get("precision") if isinstance(scr.get("precision"), dict) else {}
    pairs = pc.get("paired_deals") if isinstance(pc.get("paired_deals"), dict) else {}
    if not (pc.get("pass") is True and pc.get("tau") == PRECISION_TAU and alpha is not None and pc.get("alpha") == alpha
            and pc.get("n") == n and isinstance(pc.get("power"), (int, float)) and pc["power"] >= PRECISION_POWER
            and sorted(pairs) == list(LINEAGES)
            and all(type(v) is int and v >= PRECISION_PAIRS for v in pairs.values())):
        out.append("precision screen passed (tau 0.25, the family's alpha, this n, power >= 0.80, >= 30 paired deals "
                   "per lineage)")
    lists = doc.get("parent_lists") if isinstance(doc.get("parent_lists"), dict) else {}
    lo, hi = C2_PARENT_BLOCK
    if not (sorted(lists) == list(LINEAGES) and all(
            isinstance(v, list) and v and all(type(x) is int and lo <= x <= hi for x in v) and len(set(v)) == len(v)
            for v in lists.values())):
        out.append(f"parent_lists s1-s3: each lineage's non-empty list inside {lo}-{hi}, every deal once")
    if doc.get("ordinary") != list(C2_ORDINARY):
        out.append(f"ordinary {list(C2_ORDINARY)}: the ordinary block")
    return out


def c2_receipt(stage: str, raw: bytes) -> dict[str, Any]:
    """The receipt a C2O or C2 launch or lane binds (Sol code review r2 finding 4, r3 finding 5), parsed and checked:
    {"tool", "sha256" (of `raw`), "cohort": {arm: [slots]}, "lists": {"sK": [deals]} or None, "family"}. Only the
    fields named here are read; any other key is ignored.
    - C2O: the eligibility receipt `c2o-eligibility` writes from a complete, valid C1 close (prereg 5.4): tool
      ELIGIBILITY_TOOL, stage C2O, eligible true, O's verdict counted, its (no collapse) line recomputed from the
      receipt's own counts and passing, and the frozen cohort: slots 1-5 of the P and O cells.
    - C2: the approved conditional-C2 amendment (`amendment_problems`). Each C2 copy plays its lineage's
      parent-selected list, then the ordinary block 939000-939999, in that order."""
    try:
        doc = json.loads(raw)
        assert isinstance(doc, dict)
    except (ValueError, AssertionError):
        raise SystemExit(f"Stage C: the {stage} receipt is not a JSON object") from None
    sha = hashlib.sha256(raw).hexdigest()
    if stage == "C2O":
        nc = doc.get("no_collapse") or {}
        try:
            again = no_collapse((nc["p_blinds"], nc["p_games"]), (nc["arm_blinds"], nc["arm_games"]))["pass"]
        except (KeyError, TypeError, ZeroDivisionError):
            again = False
        if not (doc.get("tool") == ELIGIBILITY_TOOL and doc.get("stage") == "C2O" and doc.get("eligible") is True
                and doc.get("o_verdict") == "counted" and nc.get("pass") is True and again
                and doc.get("cohort") == C2O_COHORT):
            raise SystemExit("Stage C: the C2O receipt is not a C2-O eligibility receipt (`shop26_stage_c.py "
                             "c2o-eligibility`: a complete, valid C1 O and P cohort whose (no collapse) line passed; "
                             f"cohort {C2O_COHORT})")
        return {"tool": ELIGIBILITY_TOOL, "sha256": sha, "cohort": C2O_COHORT, "lists": None, "family": None}
    if bad := amendment_problems(doc):
        raise SystemExit(f"Stage C: the C2 receipt is not an approved C2 amendment: it needs {'; '.join(bad)}")
    ordinary = list(range(C2_ORDINARY[0], C2_ORDINARY[1] + 1))
    return {"tool": AMENDMENT_TOOL, "sha256": sha, "cohort": doc["cohort"],
            "lists": {s: [*doc["parent_lists"][s], *ordinary] for s in LINEAGES},
            "family": {"endpoints": list(doc["family"]["endpoints"]), "alpha": doc["family"]["alpha"],
                       "c2o_receipt_sha256": doc["family"].get("c2o_receipt_sha256")}}


def shared_slot(rc: dict, arm: str, slot: int) -> bool:
    """A seed slot the conditional C2 shares with a scheduled C2-O (prereg 5.4: P's slots 1-5, and O's when O
    advances): it trains once, under the C2-O eligibility receipt, and both endpoints read that copy."""
    return rc["tool"] == AMENDMENT_TOOL and "C2O" in rc["family"]["endpoints"] and slot in C2O_COHORT.get(arm, [])


def authorize_slot(run: str, k: int, raw: bytes) -> dict[str, Any]:
    """Sol code review r3 finding 5: the family decision that schedules a full-budget seed-slot lane, checked before
    its first step (DRY included): the C2-O eligibility receipt for a C2-O slot, the approved conditional-C2 amendment
    for a C2 slot; a slot it shares with a scheduled C2-O trains under the C2-O receipt only, so the shared copy (and its
    seeds) is the same for both endpoints. Returns {"tool", "sha256"}; SystemExit when the receipt does not schedule the
    slot."""
    if run not in C2_RUNS or k not in (1, 2, 3):
        raise SystemExit(f"Stage C: {run} s{k} is not a seed-slot lane (C1 lanes take no receipt)")
    arm, slot = C2_RUNS[run]
    try:
        tool = json.loads(raw).get("tool")
    except (ValueError, AttributeError):
        tool = None
    rc = c2_receipt({ELIGIBILITY_TOOL: "C2O", AMENDMENT_TOOL: "C2"}.get(tool, "C2"), raw)
    if slot not in rc["cohort"].get(arm, []):
        raise SystemExit(f"Stage C: {run} (arm {arm}, slot {slot}) is not scheduled by the receipt's cohort "
                         f"{rc['cohort']}")
    if shared_slot(rc, arm, slot):
        raise SystemExit(f"Stage C: {run} (arm {arm}, slot {slot}) is shared with the scheduled C2-O; it trains under "
                         f"the C2-O eligibility receipt the amendment names ({rc['family']['c2o_receipt_sha256'][:12]})")
    return {"tool": rc["tool"], "sha256": rc["sha256"]}


def lane_receipt_ok(c: dict, stage: str, rc: dict) -> bool:
    """A seed-slot copy (lane_copy's facts) was trained under the receipt that schedules it for `stage`: for C2O the
    eligibility receipt; for C2 the amendment, or the C2-O receipt the amendment names for a shared slot."""
    got = (c["record"].get("receipt") or {}).get("sha256")
    if stage == "C2" and shared_slot(rc, c["arm"], c["slot"]):
        return got == rc["family"]["c2o_receipt_sha256"]
    return got == rc["sha256"]


def check_roles(stage: str, agents: list[str], arms: list[str], model_sha: dict[str, str],
                lists: dict[str, list[int]], root: Path | None = None, receipt: dict | None = None) -> None:
    """The counted stages' roles (see above; `receipt`: `c2_receipt`'s result for C2O and C2); the fixture stage admits
    any model. SystemExit on a refusal."""
    if stage == "fixture":
        return
    for a in agents:
        for m in arms:
            if m == "AO1SC":
                k = parent_lineage(a)
                if k is None or model_sha[a] != PARENT_SHA256[k]:
                    raise SystemExit(f"Stage C: stage {stage} AO1SC scans only a frozen parent shop13c_sK+ov2 with its "
                                     f"pinned sha256 ({a}: model {model_sha[a][:12]})")
            elif stage in RECEIPT_STAGES:
                role = lane_role(a)
                if role is None or role["slot"] is None:
                    raise SystemExit(f"Stage C: stage {stage} plays only seed-slot copies shop26c2<arm><slot>_sK+ov2 "
                                     f"({a})")
                if role["slot"] not in receipt["cohort"].get(role["arm"], []):
                    raise SystemExit(f"Stage C: {a} (arm {role['arm']}, slot {role['slot']}) is not scheduled in the "
                                     f"{stage} receipt's cohort {receipt['cohort']}")
                if not lane_receipt_ok(lane_copy(a, root, model_sha[a]), stage, receipt):
                    raise SystemExit(f"Stage C: {a} was not trained under the receipt that schedules it for {stage} "
                                     f"(its lane_done receipt; Sol code review r3 finding 5)")
            else:
                if c1_role(a) is None:
                    raise SystemExit(f"Stage C: {a} is not a C1 lane copy; stage {stage} AO1C plays only those "
                                     f"({', '.join(C1_COPIES)})")
                lane_copy(a, root, model_sha[a])
    if stage == "C1":
        bad = [a for a in agents if lists[a] not in C1_LISTS]
        if bad:
            raise SystemExit(f"Stage C: C1 copies play whole fixed blocks 971000-971999 and 973000-973999, in order "
                             f"(prereg 5.3; {bad})")
    if stage == "C2O" and (bad := [a for a in agents if lists[a] != C2O_LIST]):
        raise SystemExit(f"Stage C: C2-O copies play 939000-939999 then 974000-974999 in full (prereg 5.4; a launch "
                         f"is sharded by copy only, so each cell is one result; {bad})")
    if stage == "C2" and (bad := [a for a in agents if lists[a] != receipt["lists"][f"s{lane_role(a)['k']}"]]):
        raise SystemExit(f"Stage C: a C2 copy plays its lineage's list of the amendment exactly: its parent-selected "
                         f"list, then the ordinary block 939000-939999, in order ({bad})")


def check_manifest(doc: dict, agents: list[str], arms: list[str], model_sha: dict[str, str],
                   root: Path | None = None, receipt: bytes | None = None) -> dict[str, list[int]]:
    """The Stage C launch manifest against the command line, the model files and the code on disk (prereg section 6).
    `doc`: {"tool": MANIFEST_TOOL, "stage": one of STAGE_BLOCKS, "cells": [[agent, arm], ...] (exactly --agents x
    --arms), "deals": {agent: [its ordered deals, played by each of its arms]}, "models": {agent: sha256 of its model
    file}, "code": {file: sha256} over CODE_FILES}, plus for C2O and C2 "receipt": the sha256 of the stage's receipt,
    whose bytes `receipt` must be (`c2_receipt`). Every deal must lie in the stage's blocks for every arm of the run, and
    a counted stage admits only its roles (`check_roles`; run folders under `root`, default the repository). Returns
    the deal lists {agent: deals}; SystemExit on any mismatch."""
    stage = doc.get("stage") if isinstance(doc, dict) else None
    keys = (*MANIFEST_KEYS, "receipt") if stage in RECEIPT_STAGES else MANIFEST_KEYS
    if not isinstance(doc, dict) or sorted(doc) != sorted(keys) or doc.get("tool") != MANIFEST_TOOL:
        raise SystemExit(f"Stage C: the manifest needs exactly {keys} with tool {MANIFEST_TOOL!r}")
    if stage not in STAGE_BLOCKS:
        raise SystemExit(f"Stage C: stage {stage!r} is not one of {sorted(STAGE_BLOCKS)}")
    rc = None
    if stage in RECEIPT_STAGES:
        if receipt is None or hashlib.sha256(receipt).hexdigest() != doc["receipt"]:
            raise SystemExit(f"Stage C: stage {stage} needs its receipt (the C2-O eligibility or the approved C2 "
                             f"amendment), the file whose sha256 the manifest binds ({str(doc['receipt'])[:12]})")
        rc = c2_receipt(stage, receipt)
    elif receipt is not None:
        raise SystemExit(f"Stage C: only stages {RECEIPT_STAGES} take a receipt (stage {stage})")
    cells = [f"{a}|{m}" for a, m in doc["cells"]]
    want = sorted(f"{a}|{m}" for a in agents for m in arms)
    if len(set(cells)) != len(cells) or sorted(cells) != want:
        raise SystemExit(f"Stage C: --agents x --arms {want} are not the manifest's cells {cells}")
    if bad := [m for m in arms if m not in STAGE_BLOCKS[stage]]:
        raise SystemExit(f"Stage C: arms {bad} do not play in stage {stage} (stage arms {sorted(STAGE_BLOCKS[stage])})")
    if sorted(doc["deals"]) != sorted(set(agents)) or sorted(doc["models"]) != sorted(set(agents)):
        raise SystemExit(f"Stage C: the manifest's deal lists {sorted(doc['deals'])} and models "
                         f"{sorted(doc['models'])} are not --agents")
    lists = {a: [int(x) for x in doc["deals"][a]] for a in agents}
    for a, deals in lists.items():
        if not deals or len(set(deals)) != len(deals):
            raise SystemExit(f"Stage C: {a} has an empty list or a deal twice")
        for m in arms:
            blocks = STAGE_BLOCKS[stage][m]
            out = [x for x in deals if not any(lo <= x <= hi for lo, hi in blocks)]
            if out:
                raise SystemExit(f"Stage C: {a} {m} deals {out[:5]} outside stage {stage}'s blocks {blocks}")
    bad = sorted(a for a in agents if doc["models"][a] != model_sha[a])
    if bad:
        raise SystemExit(f"Stage C: model sha256 differs from the manifest for {bad}")
    pins = code_pins()
    if doc["code"] != pins:
        diff = sorted(k for k in set(pins) | set(doc["code"]) if pins.get(k) != doc["code"].get(k))
        raise SystemExit(f"Stage C: code sha256 differs from the manifest for {diff}")
    check_roles(stage, agents, arms, model_sha, lists, root, rc)
    return lists


# ------------------------------------------------------------------------------------------------ validity
#: the per-game streams of an AO1C cell whose rows must each belong to a game of the cell
VALIDITY_STREAMS = ("game_end", "blinds", "hands", "events", "hand_events", "ao_log", *COLUMNS)
#: the same for an AO1SC (parent scan) cell: no Blueprint recorder, Stage B's exit rows
SCAN_STREAMS = ("game_end", "blinds", "hands", "events", "hand_events", "ao_log", "s26_exits")
WIN_BLINDS = 24


def validity(r: dict, scan: bool = False) -> list[str]:
    """Plan section 7 and minimum_tests item 4 on one AO1C cell's games (a results.json job; Sol code review r2 new
    finding 1): one row per game, and per game one end (`game_end`) whose outcome is won or lost and agrees with the
    row's `won`; no masked action taken, no dead end, no truncation; the blinds reconciled (the beaten-blind rows, the
    row's `blinds`, the recorder's `c_blinds_end`; at most 24, and a win at 24); the steps reconciled (the row's `steps`
    = `engine_steps` = `agent_steps` + AO's `rule_swaps` = the game-end row's `steps`); every stream row belongs to a
    game of the cell. Sol code review r3 finding 3: every stream of VALIDITY_STREAMS is present, and the row's gate
    counts agree with the game's stream rows (AO's firings, changing firings and swaps with its `ao_log`; the Blueprint
    acquisitions, sales, entries, live entries and opportunity with `c_acq`, `c_sales`, `c_entries`, `c_opp`).
    Identity, model and deal membership are stage_c_verify's. With `scan` (an AO1SC cell, the parent scans; Sol code
    review r3 finding 6) the same checks on SCAN_STREAMS, without the recorder's clock and Blueprint counts. Returns the
    problems (empty: valid)."""
    streams = SCAN_STREAMS if scan else VALIDITY_STREAMS
    rows: dict[int, dict] = {}
    twice = []
    for x in r["rows"]:
        d = int(x["seed"])
        twice += [d] if d in rows else []
        rows[d] = x
    ends: dict[int, list[dict]] = {}
    for e in r.get("game_end", []):
        ends.setdefault(int(e["seed"]), []).append(e)
    beaten: dict[int, int] = {}
    for b in r.get("blinds", []):
        beaten[int(b["seed"])] = beaten.get(int(b["seed"]), 0) + int(b["outcome"] == "beaten")

    def one_end(d: int, x: dict) -> bool:
        e = ends.get(d, [])
        return len(e) == 1 and e[0]["outcome"] in ("won", "lost") and (e[0]["outcome"] == "won") == bool(x["won"])

    def steps_ok(d: int, x: dict) -> bool:
        try:
            s = int(x["steps"])
            return (s == int(x["engine_steps"]) == int(x["agent_steps"]) + int(x["rule_swaps"])
                    == int(ends[d][0]["steps"]) and int(x["agent_steps"]) >= 0)
        except (KeyError, IndexError, TypeError, ValueError):
            return False

    per: dict[str, dict[int, list[dict]]] = {k: {} for k in ("ao_log", *COLUMNS)}
    for k, by in per.items():
        for e in r.get(k) or []:
            by.setdefault(int(e["seed"]), []).append(e)

    def ao_ok(d: int, x: dict) -> bool:
        log = per["ao_log"].get(d, [])
        try:
            return (int(x["ao_firings"]) == len(log) and int(x["ao_changing_firings"]) == sum(int(e["changed"]) for e in log)
                    and int(x["ao_swaps"]) == sum(int(e["swaps"]) for e in log) == int(x["rule_swaps"]))
        except (KeyError, TypeError, ValueError):
            return False

    def blueprint_ok(d: int, x: dict) -> bool:
        acq = [a for a in per["c_acq"].get(d, []) if a["key"] == BLUEPRINT and a["how"] in ("buy", "pick")]
        ent = [e for e in per["c_entries"].get(d, []) if e["key"] == BLUEPRINT]
        opp = per["c_opp"].get(d, [])
        try:
            return (int(x["c_bp_acquired"]) == len(acq)
                    and int(x["c_bp_sold"]) == sum(1 for s in per["c_sales"].get(d, []) if s["key"] == BLUEPRINT)
                    and int(x["c_bp_entries"]) == len(ent) and int(x["c_bp_live_entries"]) == sum(int(e["live"]) for e in ent)
                    and int(x["c_opportunity"]) == len(opp) <= 1
                    and str(x["c_opportunity_fate"]) == ("" if not opp else str(opp[0]["fate"])))
        except (KeyError, TypeError, ValueError):
            return False

    tests = {
        "one valid end per game (won or lost, agreeing with the row)": lambda d, x: one_end(d, x),
        "no masked action taken": lambda d, x: int(x.get("masked_taken", 1)) == 0,
        "no dead end": lambda d, x: int(x.get("dead_end", 1)) == 0
        and not any(e["outcome"] == "dead_end" for e in ends.get(d, [])),
        "no truncation": lambda d, x: not any(e["outcome"] == "truncated" for e in ends.get(d, [])),
        "blinds reconciled (beaten-blind rows = blinds = c_blinds_end <= 24; a win at 24)":
            lambda d, x: beaten.get(d, 0) == int(x["blinds"]) == int(x["blinds"] if scan else x.get("c_blinds_end", -1))
            <= WIN_BLINDS and (not x["won"] or int(x["blinds"]) == WIN_BLINDS),
        "steps reconciled (steps = engine_steps = agent_steps + rule_swaps = the game end's steps)": steps_ok,
        "AO reconciled (ao_log rows = ao_firings, changed rows = ao_changing_firings, their swaps = ao_swaps = "
        "rule_swaps)": ao_ok,
        "Blueprint gate counts reconciled with the recorder streams (c_bp_acquired, c_bp_sold, c_bp_entries, "
        "c_bp_live_entries, c_opportunity and its fate)": blueprint_ok,
    }
    if scan:
        tests = {k: v for k, v in tests.items() if not k.startswith("Blueprint")}
    gone = [k for k in streams if k not in r]
    out = [f"streams missing from the cell: {gone}"] if gone else []
    out += [f"deals played twice: {sorted(set(twice))[:5]}"] if twice else []
    for what, ok in tests.items():
        bad = [d for d, x in sorted(rows.items()) if not ok(d, x)]
        if bad:
            out.append(f"{what}: fails on {len(bad)} games {bad[:5]}")
    stray = sorted({(k, int(e["seed"])) for k in streams for e in r.get(k, []) if int(e["seed"]) not in rows})
    if stray:
        out.append(f"stream rows of games outside the cell: {stray[:5]}")
    return out


# ------------------------------------------------------------------------------------------------ recording destinations
#: Sol code review r3 finding 6: each sample is recorded in its own folder, `reevaluate.data_dir()/shop26c/<sample>`
#: (shop_baseline/ and the summary CSVs inside it), keyed on (stage, arm), so no export can replace another sample's
#: folder or summary rows: the C1 fixed blocks, the probe-block screen, the AO1 probe-block parent scan, the C2 parent
#: scan, C2-O, the conditional C2, and the fixture route (stand-ins and smokes, diagnostic only). Every sample but the
#: fixture is counted: its cells pass `validity` before anything is written.
SAMPLES = {("C1", "AO1C"): "C1", ("probe", "AO1C"): "probe_screen", ("probe", "AO1SC"): "probe_scan",
           ("C2scan", "AO1SC"): "c2_scan", ("C2O", "AO1C"): "C2O", ("C2", "AO1C"): "C2",
           ("fixture", "AO1C"): "fixture", ("fixture", "AO1SC"): "fixture"}
DIAGNOSTIC_SAMPLES = ("fixture",)
RECORD_FOLDER = "shop26c"


# ------------------------------------------------------------------------------------------------ the two machines
# Sol code review r3 finding 4. Prereg 7: evaluation runs on the Mac, with Linux as fallback and identity partner, so a
# cell's shards may come from both. A cell identity holds two machine-dependent parts, the engine (`engine`: version,
# wheel and its sha256) and the dependency versions (`s26c.deps`); everything else (model, flags, AO, recorder, obs
# digest, code pins, thresholds) is the same on both. Each shard is checked against the environment it records, which
# must be an approved one: an official jackdaw 0.2.3 wheel (balatro_wrappers.OFFICIAL_WHEELS, by name and sha256) and
# requirements-rust.txt's pins by public version (a local label such as "+cpu" is dropped), Python 3.13.
APPROVED_DEPS = {"jackdaw": "0.2.3", "torch": "2.14.1", "numpy": "2.5.4", "stable-baselines3": "2.9.0",
                 "sb3-contrib": "2.9.0", "gymnasium": "1.4.0"}
APPROVED_PYTHON = "3.13"


def environment(ident: dict) -> dict:
    """The machine-dependent part of a cell identity: {"engine": ..., "deps": ...}."""
    return {"engine": ident.get("engine"), "deps": (ident.get("s26c") or {}).get("deps")}


def with_environment(ident: dict, env: dict) -> dict:
    """`ident` with its machine-dependent part replaced by `env` (a copy)."""
    out = copy.deepcopy(ident)
    out["engine"] = copy.deepcopy(env["engine"])
    if "s26c" in out:
        out["s26c"]["deps"] = copy.deepcopy(env["deps"])
    return out


def core_identity(ident: dict) -> str:
    """sha256 of a cell identity without its machine-dependent part (equal for one cell on either machine)."""
    return hashlib.sha256(json.dumps(with_environment(ident, {"engine": None, "deps": None}),
                                     sort_keys=True).encode()).hexdigest()


def environment_problems(env: dict) -> list[str]:
    """Why `env` is not an approved evaluation environment (empty: approved)."""
    from balatro_wrappers import OFFICIAL_WHEELS
    eng, deps, out = env.get("engine") or {}, env.get("deps") or {}, []
    if not (eng.get("version") == "0.2.3" and OFFICIAL_WHEELS.get(eng.get("wheel")) == eng.get("wheel_sha256")
            and sorted(eng) == ["version", "wheel", "wheel_sha256"]):
        out.append(f"engine {eng} is not an official jackdaw 0.2.3 wheel")
    public = {k: str(v).split("+")[0] for k, v in deps.items()}
    if sorted(deps) != sorted(["python", *APPROVED_DEPS]) or any(public[k] != v for k, v in APPROVED_DEPS.items()) \
            or not public.get("python", "").startswith(APPROVED_PYTHON + "."):
        out.append(f"dependency versions {deps} are not requirements-rust.txt's (Python {APPROVED_PYTHON})")
    return out


def check_environment(env: dict, where: str) -> None:
    if bad := environment_problems(env):
        raise SystemExit(f"Stage C: {where} was not played in an approved evaluation environment (the official wheels "
                         f"and requirements-rust.txt): {'; '.join(bad)}")


# ------------------------------------------------------------------------------------------------ the C1 cohort close
NO_COLLAPSE = (-33, 100)                 # prereg 5.1 (no collapse): the arm's mean blinds at most 0.33 below P's


def no_collapse(p: tuple[int, int], a: tuple[int, int]) -> dict:
    """Prereg 5.1 (no collapse) on the fixed C1 sample, pooled over lineages: (sum of blinds, games) of P's three copies
    and of the arm's; passes when the arm's mean is at most 0.33 below P's (exact integer comparison)."""
    (sp, n_p), (sa, n_a) = p, a
    num, den = NO_COLLAPSE
    return {"p_blinds": sp, "p_games": n_p, "arm_blinds": sa, "arm_games": n_a,
            "diff": round(sa / n_a - sp / n_p, 6), "pass": den * (sa * n_p - sp * n_a) >= num * n_a * n_p}


def cohort(shards: list[tuple[str, str, dict]]) -> dict:
    """The C1 cohort close (prereg 5.1 route 1, 5.3): `shards` = (path, sha256 of the decompressed content, results
    document) of C1 launches, each already re-admitted (rust_shop_panel.stage_c_reverify). Refuses a non-C1 shard, mixed
    code pins or thresholds, a shard outside the approved evaluation environments, two identities for one cell
    outside the machine-dependent part (`core_identity`; Sol code review r3 finding 4: a Mac block and a Linux block
    of one copy close together, each shard's environment kept in the receipt) and a (cell, deal) twice. Per C1 copy,
    the deals played in each fixed block and the counted validity of its games (`validity`; Sol code review r2 new finding 1); per candidate arm
    (O, OT), "counted" only when its three copies and the three matched P copies hold both blocks complete and valid,
    and `ao_check` passes on the union of those six cells' shards (`ao`: its failures; Sol code review r3 finding 3),
    else HOLD (insufficient evidence; survivor contrasts descriptive only): an invalid candidate copy holds its own
    contrast, an invalid P copy both. A counted arm gets its (no collapse) line (`no_collapse`)."""
    code = th = None
    ident: dict[str, str] = {}
    deals: dict[str, set[int]] = {}
    problems: dict[str, list[str]] = {}
    blinds: dict[str, int] = {}
    jobs: dict[str, list[dict]] = {}
    out = []
    for path, sha, data in shards:
        b = data["stage_c"]
        if b["stage"] != "C1":
            raise SystemExit(f"Stage C close: {path} is stage {b['stage']}, not C1")
        if code is not None and b["code"] != code:
            raise SystemExit(f"Stage C close: {path} has other code pins than the shards before it")
        if th is not None and data["thresholds"] != th:
            raise SystemExit(f"Stage C close: {path} has other thresholds than the shards before it")
        code, th = b["code"], data["thresholds"]
        envs = []
        for r in data["results"]:
            cell = f"{r['agent']}|{r['arm']}"
            env = environment(r["identity"])         # Sol code review r3 finding 4: each shard under its own approved
            check_environment(env, f"{path} {cell}")  # environment; one cell, one identity outside it
            envs.append(env)
            if ident.setdefault(cell, core_identity(r["identity"])) != core_identity(r["identity"]):
                raise SystemExit(f"Stage C close: {cell} has two identities across shards ({path})")
            got = [int(x["seed"]) for x in r["rows"]]
            seen = deals.setdefault(cell, set())
            if len(set(got)) != len(got) or seen & set(got):
                raise SystemExit(f"Stage C close: {cell} plays a deal twice ({path})")
            seen |= set(got)
            problems.setdefault(cell, []).extend(f"{path}: {p}" for p in validity(r))
            jobs.setdefault(cell, []).append(r)
            blinds[cell] = blinds.get(cell, 0) + sum(int(x["blinds"]) for x in r["rows"])
        if any(e != envs[0] for e in envs):
            raise SystemExit(f"Stage C close: {path} records more than one evaluation environment (one launch, one "
                             f"machine)")
        out.append({"path": str(path), "content_sha256": sha, "manifest_sha256": b["manifest_sha256"],
                    "cells": sorted(b["cells"]), "environment": envs[0] if envs else None})
    cells = {}
    for a in C1_COPIES:
        cell = f"{a}|AO1C"
        got = deals.get(cell, set())
        blocks = {f"{lo}-{hi}": len(got & set(range(lo, hi + 1))) for lo, hi in C1_BLOCKS}
        cells[cell] = {"blocks": blocks, "complete": all(blocks[f"{lo}-{hi}"] == hi - lo + 1 for lo, hi in C1_BLOCKS),
                       "valid": not problems.get(cell), "problems": problems.get(cell, []), "games": len(got),
                       "blinds": blinds.get(cell, 0)}
    import ao_check
    arms = {}
    for cand in ("O", "OT"):
        need = {arm: [c for c in cells if C1_RUNS[c.split("_s")[0]][0] == arm] for arm in ("P", cand)}
        missing = [c for cs in need.values() for c in cs if not cells[c]["complete"]]
        invalid = [c for cs in need.values() for c in cs if not cells[c]["valid"]]
        # Sol code review r3 finding 3: the shared AO check over the comparison's complete data (every shard of its six
        # cells), so a shard without a reorder event counts when AO moved jokers in the union
        ao = ao_check.failures({"results": [r for cs in need.values() for c in cs for r in jobs.get(c, [])]})
        held = missing or invalid or ao
        pooled = {arm: (sum(cells[c]["blinds"] for c in cs), sum(cells[c]["games"] for c in cs))
                  for arm, cs in need.items()}
        arms[cand] = {"missing": missing, "invalid": invalid, "ao": ao, "verdict": "counted" if not held else
                      "HOLD: incomplete or invalid cohort (prereg 5.1 route 1); its contrasts are descriptive only",
                      "no_collapse": None if held else no_collapse(pooled["P"], pooled[cand])}
    return {"tool": COHORT_TOOL, "shards": out, "cells": cells, "arms": arms,
            "complete": all(c["complete"] and c["valid"] for c in cells.values())}


def close(paths: list[str], reverify) -> dict:
    """`cohort` over result files (results.json or its .gz), each re-admitted by `reverify(data, path)` first."""
    from raw_files import read_bytes
    shards = []
    for p in paths:
        raw = read_bytes(p)
        data = json.loads(raw)
        reverify(data, str(p))
        shards.append((str(p), hashlib.sha256(raw).hexdigest(), data))
    return cohort(shards)


def write_receipt(path: str | Path, receipt: dict) -> str:
    """Write a new cohort receipt (an existing file is refused) and return its sha256."""
    return write_manifest(path, receipt)


def check_receipt(path: str | Path, sha: str, content_sha: str | None, close_fn) -> dict:
    """The cohort receipt check: the receipt is the logged one, names the result `content_sha` (the sha256 of a
    result's content; None: no single result), and closing its shards again gives the same receipt. Returns it."""
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != sha:
        raise SystemExit(f"Stage C: {path} is not the logged sha256 {sha}")
    rec = json.loads(raw)
    if rec.get("tool") != COHORT_TOOL or (content_sha is not None
                                          and content_sha not in [s["content_sha256"] for s in rec["shards"]]):
        raise SystemExit(f"Stage C: the cohort receipt {path} does not name this result (content {content_sha[:12]})")
    if close_fn([s["path"] for s in rec["shards"]]) != rec:
        raise SystemExit(f"Stage C: the cohort receipt {path} no longer holds for its shards; close the cohort again")
    return rec


def c2o_eligibility(rec: dict, rec_sha: str) -> dict:
    """Prereg 5.4 C2-O eligibility from a C1 cohort receipt (already checked by `check_receipt`): O's contrast counted
    (its three copies and the three P copies complete and valid; OT's state does not matter) and its measured
    (no collapse) line passed, whatever O's mechanism verdict. Returns the eligibility receipt (`c2_receipt` reads it);
    SystemExit when C2-O is not eligible."""
    o = rec["arms"]["O"]
    nc = o.get("no_collapse")
    if o["verdict"] != "counted" or not nc or nc["pass"] is not True:
        raise SystemExit(f"Stage C: C2-O is not eligible (prereg 5.4): O's contrast is {o['verdict']!r}, (no collapse) "
                         f"{nc}")
    return {"tool": ELIGIBILITY_TOOL, "stage": "C2O", "cohort_receipt_sha256": rec_sha, "o_verdict": o["verdict"],
            "no_collapse": nc, "eligible": True, "cohort": C2O_COHORT}


def build_manifest(stage: str, agents: list[str], arms: list[str], deals: dict[str, list[int]],
                   root: Path | None = None, receipt: bytes | None = None) -> dict:
    """The Stage C launch manifest for --agents x --arms: each agent's model sha256 (its reevaluate.ROWS greedy row,
    the path rust_shop_panel.stage_c_admission hashes, under `root`), the code pins, the ordered deal lists and, for
    C2O and C2, the sha256 of the stage's `receipt`; SystemExit on anything check_manifest refuses (run folders under
    the same `root`)."""
    from rust_shop_panel import agent_row
    models = {}
    for a in dict.fromkeys(agents):
        path = Path(ROOT if root is None else root) / agent_row(a)[0]
        if not path.is_file():
            raise SystemExit(f"Stage C: {a}: model file {path} missing")
        models[a] = hashlib.sha256(path.read_bytes()).hexdigest()
    doc = {"tool": MANIFEST_TOOL, "stage": stage, "cells": [[a, m] for a in agents for m in arms],
           "deals": {a: [int(x) for x in v] for a, v in deals.items()}, "models": models, "code": code_pins(),
           **({"receipt": hashlib.sha256(receipt or b"").hexdigest()} if stage in RECEIPT_STAGES else {})}
    check_manifest(doc, agents, arms, models, root, receipt)
    return doc


def write_manifest(path: str | Path, doc: dict) -> str:
    """Write a new manifest file (an existing file is refused, never replaced) and return the sha256 of its bytes as
    read back from disk."""
    path = Path(path)
    try:
        with open(path, "x") as f:
            f.write(json.dumps(doc, indent=2) + "\n")
    except FileExistsError:
        raise SystemExit(f"Stage C: {path} exists; a launch manifest is never replaced") from None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_deals(specs: list[str]) -> list[int]:
    """`LO-HI` (inclusive) and single deals, in the order given."""
    out: list[int] = []
    for s in specs:
        lo, _, hi = s.partition("-")
        lo_i, hi_i = int(lo), int(hi or lo)
        if hi_i < lo_i:
            raise SystemExit(f"Stage C: deal range {s} runs backwards")
        out.extend(range(lo_i, hi_i + 1))
    return out


def read_deal_list(path: str | Path) -> dict[str, list[int]]:
    """Lines `AGENT DEAL` (blank lines and `#` comments skipped), each agent's deals in file order."""
    lists: dict[str, list[int]] = {}
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        parts = line.split()
        if len(parts) != 2:
            raise SystemExit(f"Stage C: {path}:{n}: want 'AGENT DEAL', got {line!r}")
        lists.setdefault(parts[0], []).append(int(parts[1]))
    return lists


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="shop26 Stage C: write the launch manifest (prereg section 6)")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="write the launch manifest and print its sha256")
    m.add_argument("--stage", required=True, choices=sorted(STAGE_BLOCKS))
    m.add_argument("--agents", nargs="+", required=True, help="reevaluate.ROWS agents, in launch order")
    m.add_argument("--arms", nargs="+", required=True, help="Stage C arms (AO1C, AO1SC)")
    g = m.add_mutually_exclusive_group(required=True)
    g.add_argument("--deals", nargs="+", help="LO-HI or N, in order: the same list for every agent")
    g.add_argument("--deal-list", help="per-agent lists: lines 'AGENT DEAL', in order")
    m.add_argument("--out", required=True, help="the new manifest file (an existing file is refused)")
    m.add_argument("--receipt", help="C2O: the C2-O eligibility receipt; C2: the approved C2 amendment (its sha256 "
                   "enters the manifest)")
    c = sub.add_parser("close", help="close the C1 cohort over its launch results and print the receipt's sha256")
    c.add_argument("--results", nargs="+", required=True, help="every C1 launch's results.json (or .gz)")
    c.add_argument("--out", required=True, help="the new cohort receipt (an existing file is refused)")
    e = sub.add_parser("c2o-eligibility", help="C2-O's eligibility from the C1 cohort receipt (prereg 5.4); prints "
                       "the eligibility receipt's sha256")
    e.add_argument("--cohort", required=True, help="the C1 cohort receipt (`close`)")
    e.add_argument("--cohort-sha256", required=True, help="its logged sha256")
    e.add_argument("--out", required=True, help="the new eligibility receipt (an existing file is refused)")
    z = sub.add_parser("authorize", help="the family receipt that schedules a full-budget seed-slot lane (the lane "
                       "calls it before its first step; Sol code review r3 finding 5)")
    z.add_argument("--run", required=True, help="the seed-slot run shop26c2<arm><slot>")
    z.add_argument("--lineage", required=True, type=int, choices=(1, 2, 3))
    z.add_argument("--receipt", required=True, help="the C2-O eligibility receipt or the approved C2 amendment")
    z.add_argument("--receipt-sha256", required=True, help="its logged sha256")
    args = p.parse_args(argv)
    if args.cmd == "authorize":
        raw = Path(args.receipt).read_bytes()
        if hashlib.sha256(raw).hexdigest() != args.receipt_sha256:
            raise SystemExit(f"Stage C: {args.receipt} is not the logged sha256 {args.receipt_sha256}")
        print(json.dumps(authorize_slot(args.run, args.lineage, raw), sort_keys=True))
        return
    if args.cmd in ("close", "c2o-eligibility"):
        from rust_shop_panel import stage_c_reverify
        if args.cmd == "c2o-eligibility":        # the receipt must still hold: its shards re-closed, each re-admitted
            rec = check_receipt(args.cohort, args.cohort_sha256, None, lambda ps: close(ps, stage_c_reverify))
            print(f"{write_receipt(args.out, c2o_eligibility(rec, args.cohort_sha256))}  {args.out}")
            return
        rec = close(args.results, stage_c_reverify)
        print(f"{write_receipt(args.out, rec)}  {args.out}")
        print(json.dumps({"complete": rec["complete"], **{k: v["verdict"] for k, v in rec["arms"].items()}}))
        return
    deals = ({a: parse_deals(args.deals) for a in args.agents} if args.deals else read_deal_list(args.deal_list))
    doc = build_manifest(args.stage, args.agents, args.arms, deals,
                         receipt=Path(args.receipt).read_bytes() if args.receipt else None)
    print(f"{write_manifest(args.out, doc)}  {args.out}")


if __name__ == "__main__":
    main()
