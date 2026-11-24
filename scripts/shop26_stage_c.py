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
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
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
#: campaign log and every reserved block of rust_scripted_shop.check_deal) is for smokes and tests only. The C2 stage
#: holds the ordinary blocks only, as the W3 brief lists them; prereg 5.4's C2 lists inside 934000-938999 need an
#: amendment to this table before C2 runs (reported by the W3 build).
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


def check_manifest(doc: dict, agents: list[str], arms: list[str], model_sha: dict[str, str]) -> dict[str, list[int]]:
    """The Stage C launch manifest against the command line, the model files and the code on disk (prereg section 6).
    `doc`: {"tool": MANIFEST_TOOL, "stage": one of STAGE_BLOCKS, "cells": [[agent, arm], ...] (exactly --agents x
    --arms), "deals": {agent: [its ordered deals, played by each of its arms]}, "models": {agent: sha256 of its model
    file}, "code": {file: sha256} over CODE_FILES}. Every deal must lie in the stage's blocks for every arm of the run.
    Returns the deal lists {agent: deals}; SystemExit on any mismatch."""
    if not isinstance(doc, dict) or sorted(doc) != sorted(MANIFEST_KEYS) or doc.get("tool") != MANIFEST_TOOL:
        raise SystemExit(f"Stage C: the manifest needs exactly {MANIFEST_KEYS} with tool {MANIFEST_TOOL!r}")
    stage = doc["stage"]
    if stage not in STAGE_BLOCKS:
        raise SystemExit(f"Stage C: stage {stage!r} is not one of {sorted(STAGE_BLOCKS)}")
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
    return lists


def build_manifest(stage: str, agents: list[str], arms: list[str], deals: dict[str, list[int]],
                   root: Path | None = None) -> dict:
    """The Stage C launch manifest for --agents x --arms: each agent's model sha256 (its reevaluate.ROWS greedy row,
    the path rust_shop_panel.stage_c_admission hashes, under `root`), the code pins and the ordered deal lists;
    SystemExit on anything check_manifest refuses."""
    from rust_shop_panel import agent_row
    models = {}
    for a in dict.fromkeys(agents):
        path = Path(ROOT if root is None else root) / agent_row(a)[0]
        if not path.is_file():
            raise SystemExit(f"Stage C: {a}: model file {path} missing")
        models[a] = hashlib.sha256(path.read_bytes()).hexdigest()
    doc = {"tool": MANIFEST_TOOL, "stage": stage, "cells": [[a, m] for a in agents for m in arms],
           "deals": {a: [int(x) for x in v] for a, v in deals.items()}, "models": models, "code": code_pins()}
    check_manifest(doc, agents, arms, models)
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
    args = p.parse_args(argv)
    deals = ({a: parse_deals(args.deals) for a in args.agents} if args.deals else read_deal_list(args.deal_list))
    doc = build_manifest(args.stage, args.agents, args.arms, deals)
    print(f"{write_manifest(args.out, doc)}  {args.out}")


if __name__ == "__main__":
    main()
