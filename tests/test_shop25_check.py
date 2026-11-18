"""shop25 (shop25_plan.md section 8, test 4): the checker (shop25_check) on synthetic jobs, no engine. Prefix identity
pass and fail, no-reroll games identical end to end, duplicate / missing (copy, deal, arm) against the expected sets, a
partial chunk, the firing removed from both logs (unmatched exit), reroll records with a missing interest_cap or dollars
below the floor; stop-rule thresholds at equality, sizing rounding, Stage B verdict routes, the identity comparison and
the CLI round trip. Counters are built through replacement_rule's RRTracker / Tracker so the fixtures follow the schema.
The test that reads real games is skipped here: the build thread plays real games (smoke 963000-963009)."""
from __future__ import annotations

import copy
import datetime as dt
import gzip
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import shop25_check as c25  # noqa: E402

DEALS_A = c25.STAGES["A"]["block"]
F1 = {"ante": 4, "visit": 4, "step": 40, "blinds_done": 10, "hash_before": "h1"}
F2 = {"ante": 5, "visit": 5, "step": 50, "blinds_done": 13, "hash_before": "h2"}
NO_REROLL = ("same", "k0_swap")


# ------------------------------------------------------------------------------------------------ fixture builders
def _ev(seed, ante, action, rule="", key="", dollars=40):
    return {"seed": seed, "ante": ante, "phase": "shop", "action": action, "key": key, "set": "Joker" if key else "",
            "cost": 5 if key else "", "dollars": dollars, "rule": rule}


def _swap_ev(seed, ante):
    return [_ev(seed, ante, "SellJoker", rao.RULE_LABEL, "j_half"), _ev(seed, ante, "BuyCard", rao.RULE_LABEL, "j_clever")]


def _blinds(seed, n_beaten, rr_mark=False):
    rows, hands = [], []
    for i in range(1, n_beaten + 2):
        mark = rr_mark and i > F2["blinds_done"]
        rows.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "slot": ("Small", "Big", "Boss")[(i - 1) % 3],
                     "blind_index": i, "blind_key": "bl_small", "outcome": "beaten" if i <= n_beaten else "lost",
                     "chips": 101 if mark else 100, "target": 50, "entry_board": "[]", "end_board": "[]"})
        hands.append({"seed": seed, "blind_no": i, "ante": (i - 1) // 3 + 1, "hand_type": "Pair", "null": 0,
                      "chips": 150.0 if mark else 100.0, "mult": 1.0})
    return rows, hands


def _r_row(seed, f, eb, outcome="no_pass", dollars=40, swap=False):
    lg = {k: 0 for k in rao.LOG_COLUMNS}
    lg.update(seed=seed, ante=f["ante"], visit=f["visit"], step=f["step"], blinds_done=f["blinds_done"], dollars=dollars,
              outcome=outcome, current_attempt=1, pairs_legal=1, preflight_attempts=1, preflight_ok=1, r="", lb="", a="",
              sell_key="", buy_key="", sell_sid="", buy_sid="", sale_action="", sale_hash="", buy_action="",
              buy_hash="", seconds=0.2, events_before=eb, hash_before=f["hash_before"])
    if swap:
        lg.update(outcome="swap", passing=1, r=0.2, lb=10.0, a=30, sell_key="j_half", buy_key="j_clever", sell_sid=10,
                  buy_sid=20, sale_action=9, sale_hash="hs", buy_action=8, buy_hash="hb")
    return lg


def _track(seed, f, end, k=None):
    t = {c: "" for c in (rao.RR_TRACK_COLUMNS if k is not None else rao.TRACK_COLUMNS)}
    t.update(seed=seed, swap_no=1, first=1, ante=f["ante"], visit=f["visit"], step=f["step"],
             blinds_done=f["blinds_done"], next_blind_no=f["blinds_done"] + 1, sold_key="j_half", bought_key="j_clever",
             r=0.2, lb=10.0, end_blinds_done=end, bought_back=0, picked_back=0)
    if k is not None:
        t["k"] = k
    return t


def _rr_firing(seed, f, eb, spec, stop, cap=25):
    """spec: [(outcome, swap?)] per k; rerolls between consecutive evaluations, prices 5, 6, 7... (spec entries may
    carry a third element: the price of the reroll before that evaluation)."""
    evals, rerolls, rows = [], [], []
    dollars, swap, swap_k, spend = 40, None, -1, 0
    for k, item in enumerate(spec):
        outcome, sw = item[0], item[1]
        if k:
            price = item[2] if len(item) > 2 else 4 + k
            r = {c: "" for c in rao.RR_LOG_COLUMNS}
            r.update(kind="reroll", k=k, seed=seed, ante=f["ante"], visit=f["visit"], step=f["step"],
                     blinds_done=f["blinds_done"], events_before=eb, hash_before=f["hash_before"], action=40,
                     price=price, dollars_before=dollars, dollars_after=dollars - price, interest_cap=cap,
                     floor=max(25, cap), hash_after=f"ha{k}")
            dollars -= price
            spend += price
            rerolls.append(r)
            rows.append(r)
        row = {c: "" for c in rao.RR_LOG_COLUMNS}
        row.update(_r_row(seed, f, eb, outcome, dollars, swap=sw))
        row.update(kind="eval", k=k, held_bull=0, held_bootstraps=0, held_flash=0)
        rec = rao.Firing(outcome=row["outcome"], row=row, steps=2 if sw else 0)
        evals.append(rec)
        rows.append(row)
        if sw:
            swap, swap_k = rec, k
    summary = {"firing_evaluations": len(evals), "firing_rerolls": len(rerolls), "firing_spend": spend,
               "firing_stop": stop, "firing_swap_k": swap_k}
    for r in rows:
        r.update(summary)
    return rao.RRFiring(evals=evals, rerolls=rerolls, rows=rows, swap=swap, swap_k=swap_k, stop=stop,
                        steps=len(rerolls) + (2 if swap else 0), spend=spend, seconds=0.3)


KIND_F2 = {  # the RR arm's firing 2 by kind: (spec, stop)
    "same": ([("no_pass", False)], "cash_joker"),
    "k0_swap": ([("no_pass", False)], "cash_joker"),
    "reroll_noswap": ([("no_pass", False), ("no_offer", False), ("no_pass", False)], "floor"),
    "reroll_swap": ([("no_pass", False), ("swap", True)], "swap"),
    "below_floor": ([("no_pass", False), ("no_pass", False, 18)], "floor"),
}


def _pair_game(seed, kind, stage):
    """(control game, RR game) of one synthetic deal: three shop exits (Ante 3 out of scope, Antes 4 and 5 in scope).
    kind: same / k0_swap (no RR reroll: identical end to end) or reroll_noswap / reroll_swap / below_floor (RR rerolls
    at the Ante 5 exit; the arms differ after it)."""
    k0 = kind == "k0_swap"
    base_row = {"seed": seed, "won": 0, "masked_taken": 0, "dead_end": 0, "rule_swaps": 0, "ao_swaps": 0,
                "ao_firings": 3, **({"lh_decisions": 0, "lh_replaced": 0, "lh_changed": 0, "lh_face_down": 0}
                                    if stage == "B" else {})}
    aol = [{"seed": seed, "ante": a, "reason": "", "swaps": 0, "step": 30 + 10 * i} for i, a in enumerate((3, 4, 5))]
    end = [{"seed": seed, "outcome": "lost"}]
    pre = [_ev(seed, 3, "BuyCard", key="j_a"), _ev(seed, 3, "NextRound"), _ev(seed, 4, "BuyCard", key="j_b")]
    eb1 = len(pre)

    def build(rr: bool):
        ev = list(pre) + (_swap_ev(seed, 4) if k0 else []) + [_ev(seed, 4, "NextRound"), _ev(seed, 5, "BuyCard", key="j_c")]
        eb2 = len(ev)
        diverged = rr and kind not in NO_REROLL
        if rr:
            fir2 = _rr_firing(seed, F2, eb2, *KIND_F2[kind])
            ev += [_ev(seed, 5, "Reroll", rao.RR_LABEL)] * len(fir2.rerolls)
            ev += _swap_ev(seed, 5) if fir2.swap is not None else []
        ev += [_ev(seed, 5, "NextRound"), _ev(seed, 7, "BuyCard", key="j_rr_tail" if diverged else "j_tail")]
        nb = (16 if seed % 2 == 0 else 14) if diverged else 15
        blinds, hands = _blinds(seed, nb, rr_mark=diverged)
        row = {**base_row, "blinds": nb, "ante": nb // 3 + 1,
               "visits": [{"ante": a, "dollars_in": 40 + a, "joker_buys": 1, "rerolls": 0, "valuation_seconds": 0.1}
                          for a in (3, 4, 5, 7)]}
        if rr:
            t = rao.RRTracker()
            t.add(_rr_firing(seed, F1, eb1, [("swap", True)] if k0 else [("no_pass", False)],
                             "swap" if k0 else "cash_joker"))
            t.add(fir2)
            tr = ([_track(seed, F1, nb, 0)] if k0 else []) + ([_track(seed, F2, nb, fir2.swap_k)] if fir2.swap else [])
            row.update(t.row_fields())
            steps = 100 + t.counts["steps"]
            streams = {"rr_log": t.log, "rr_track": tr}
        else:
            t = rao.Tracker()
            t.add(rao.Firing(outcome="swap" if k0 else "no_pass", row=_r_row(seed, F1, eb1, swap=k0), steps=2 if k0 else 0))
            t.add(rao.Firing(outcome="no_pass", row=_r_row(seed, F2, eb2), steps=0))
            row.update(t.row_fields())
            steps = 100 + t.counts["steps"]
            streams = {"rao_log": t.log, "rao_track": [_track(seed, F1, nb)] if k0 else []}
        row.update(steps=steps, engine_steps=steps, agent_steps=100)
        return {"row": row, "blinds": blinds, "hands": hands, "game_end": end, "ao_log": aol, "events": ev, **streams}

    return build(False), build(True)


def _jobs(stage, deals, swap_per_copy, kinds=None, engine="linux", files=None):
    """Synthetic (file, job) list and the expected document. Copy k's first swap_per_copy[k] deals are reroll_swap,
    the rest cycle same / k0_swap / reroll_noswap, unless `kinds` maps deal -> kind. `files`: deal ranges per file
    (chunks), default one file."""
    ref, new = c25.arms(stage)
    jobs, expected = [], {"tool": c25.PINS_TOOL, "stage": stage, "copies": list(c25.COPIES), "cells": {}}
    files = files or [deals]
    for k, n_sw in zip(c25.COPIES, swap_per_copy):
        games = {}
        for i, s in enumerate(deals):
            kind = (kinds or {}).get(s) or ("reroll_swap" if i < n_sw else ("same", "k0_swap", "reroll_noswap")[i % 3])
            games[s] = _pair_game(s, kind, stage)
        for arm, side in ((ref, 0), (new, 1)):
            ident = {"model_sha256": c25.PINS[k], "arm": arm, "flags": {}, "engine": c25.PLATFORM_ENGINES[engine]}
            expected["cells"][c25.cell(k, arm)] = {**ident, "engine": c25.PLATFORM_ENGINES["mac"]}
            for fi, ch in enumerate(files):
                parts = [games[s][side] for s in ch]
                j = {"agent": c25.agent(k), "arm": arm, "identity": ident, "seconds": 1.0 * len(parts),
                     "rows": [p["row"] for p in parts], "lh_log": [], "af_changes": [], "af_sales": [],
                     "hand_events": []}
                for key in ("blinds", "hands", "game_end", "ao_log", "events",
                            *(("rao_log", "rao_track") if side == 0 else ("rr_log", "rr_track"))):
                    j[key] = [x for p in parts for x in p[key]]
                jobs.append((f"out{fi}/results.json", j))
    return jobs, expected


def _validity(stage, deals, jobs, expected, **kw):
    V, _ = c25.validity_doc(jobs, stage, deals, c25.COPIES, expected, {}, **kw)
    return V


def _cells(jobs):
    merged, bad = c25.combine(jobs)
    assert not bad
    return {c25.sc.cell_name(j["agent"], j["arm"]): j for j in merged}


def _fails(V):
    return {g: f[:3] for g, f in V["gate_failures"].items() if f}


def _new(jobs, k=1, stage="A"):
    return next(j for f, j in jobs if j["arm"] == c25.arms(stage)[1] and j["agent"] == c25.agent(k))


def _ref(jobs, k=1, stage="A"):
    return next(j for f, j in jobs if j["arm"] == c25.arms(stage)[0] and j["agent"] == c25.agent(k))


def _small(kinds_first=None):
    deals = DEALS_A[:4]
    kinds = {deals[0]: kinds_first or "reroll_swap", deals[1]: "same", deals[2]: "k0_swap", deals[3]: "reroll_noswap"}
    jobs, exp = _jobs("A", deals, (0, 0, 0), kinds=kinds)
    return deals, jobs, exp


# ------------------------------------------------------------------------------------------------ gates
def test_valid_fixture_passes_every_gate():
    deals, jobs, exp = _small()
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c25.PASS, _fails(V)
    assert all(V["gates"][g] is True for g in c25.GATES)
    assert V["prefix"]["1"] == {"deals": 4, "with_reroll": 2, "no_reroll": 2, "failures": 0}
    assert V["exits"][c25.cell(1, "RRAO")]["exits"] == 8 and V["exits"][c25.cell(1, "RAO")]["firings"] == 8


def test_prefix_fails_on_an_earlier_shop_event():
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["events"]) if e["seed"] == deals[0] and e["key"] == "j_a")
    new["events"][i] = dict(new["events"][i], key="j_other")
    V = _validity("A", deals, jobs, exp)
    assert V["gates"]["validity"] and V["gates"]["exits"] and V["gates"]["firing_match"], _fails(V)
    assert not V["gates"]["prefix"] and any("shop-action prefix" in x for x in V["gate_failures"]["prefix"])
    assert V["status"] == c25.INVALID


def test_prefix_fails_on_a_blind_row_before_the_first_reroll():
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, b in enumerate(new["blinds"]) if b["seed"] == deals[0] and b["blind_no"] == 2)
    new["blinds"][i] = dict(new["blinds"][i], chips=99)
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["prefix"] and any("blind rows before the first reroll" in x for x in V["gate_failures"]["prefix"])
    # a blind row after the first reroll may differ (the arms diverge there)
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, b in enumerate(new["blinds"]) if b["seed"] == deals[0] and b["blind_no"] == 14)
    new["blinds"][i] = dict(new["blinds"][i], chips=77)
    assert _validity("A", deals, jobs, exp)["gates"]["prefix"]


@pytest.mark.parametrize("what", ["event", "blind", "row", "steps"])
def test_no_reroll_games_must_be_identical_end_to_end(what):
    deals, jobs, exp = _small()
    new = _new(jobs)
    s = deals[1]                                                     # kind "same": no RR reroll
    if what == "event":
        i = max(i for i, e in enumerate(new["events"]) if e["seed"] == s)      # the last event, after every firing
        new["events"][i] = dict(new["events"][i], key="j_late")
    elif what == "blind":
        i = max(i for i, b in enumerate(new["blinds"]) if b["seed"] == s)
        new["blinds"][i] = dict(new["blinds"][i], chips=5)
    elif what == "row":
        r = next(r for r in new["rows"] if r["seed"] == s)
        r["jokers_at_end"] = "j_x"
    else:
        r = next(r for r in new["rows"] if r["seed"] == s)
        r.update(steps=r["steps"] + 1, engine_steps=r["engine_steps"] + 1, agent_steps=r["agent_steps"] + 1)
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["prefix"] and any("no RR reroll" in x for x in V["gate_failures"]["prefix"]), _fails(V)


def test_timing_and_rule_fields_do_not_break_end_to_end_identity():
    deals, jobs, exp = _small()
    new = _new(jobs)
    r = next(r for r in new["rows"] if r["seed"] == deals[1])
    r["rr_seconds"] = 99.0
    r["visits"][0]["valuation_seconds"] = 7.0
    assert _validity("A", deals, jobs, exp)["status"] == c25.PASS


def test_firing_match_fails_on_a_boundary_or_r_field():
    for field, val in (("hash_before", "other"), ("mean_old", 3.0)):
        deals, jobs, exp = _small()
        new = _new(jobs)
        i = next(i for i, e in enumerate(new["rr_log"]) if e["seed"] == deals[1] and e["visit"] == 4)
        new["rr_log"][i] = dict(new["rr_log"][i], **{field: val})
        V = _validity("A", deals, jobs, exp)
        assert not V["gates"]["firing_match"], field
    deals, jobs, exp = _small()                                       # seconds is not compared
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["rr_log"]) if e["seed"] == deals[1] and e["visit"] == 4)
    new["rr_log"][i] = dict(new["rr_log"][i], seconds=9.9)
    assert _validity("A", deals, jobs, exp)["gates"]["firing_match"]


def test_duplicate_and_missing_against_the_expected_sets():
    deals, jobs, exp = _small()
    new = _new(jobs, 2)
    dup = {"agent": new["agent"], "arm": new["arm"], "identity": new["identity"], "seconds": 1.0,
           "rows": [new["rows"][0]], **{k: [x for x in new[k] if x["seed"] == deals[0]] for k in
                                        ("blinds", "hands", "game_end", "ao_log", "events", "rr_log", "rr_track")},
           "lh_log": [], "af_changes": [], "af_sales": [], "hand_events": []}
    merged, bad = c25.combine(jobs + [("out9/results.json", dup)])
    assert any("duplicate (copy, deal, arm)" in b for b in bad)
    assert _validity("A", deals, jobs + [("out9/results.json", dup)], exp)["status"] == c25.INVALID
    # the same deal missing from BOTH arms of copy 1: still refused against the expected deal set
    deals, jobs, exp = _small()
    for j in (_new(jobs), _ref(jobs)):
        drop_seed = deals[3]
        j["rows"] = [r for r in j["rows"] if r["seed"] != drop_seed]
        for key in ("blinds", "hands", "game_end", "ao_log", "events", "rao_log", "rao_track", "rr_log", "rr_track"):
            if key in j:
                j[key] = [x for x in j[key] if x["seed"] != drop_seed]
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["validity"] and any("missing deals" in x for x in V["gate_failures"]["validity"])
    # a whole (copy, arm) job missing
    deals, jobs, exp = _small()
    jobs = [(f, j) for f, j in jobs if not (j["arm"] == "RAO" and j["agent"] == c25.agent(2))]
    V = _validity("A", deals, jobs, exp)
    assert V["status"] == c25.INVALID and any("missing jobs" in x for x in V["gate_failures"]["validity"])
    # a missing declared stream
    deals, jobs, exp = _small()
    del _new(jobs)["rr_track"]
    V = _validity("A", deals, jobs, exp)
    assert any("declared stream rr_track missing" in x for x in V["gate_failures"]["validity"])


def test_partial_chunk_refused():
    deals = c25.STAGES["B"]["block"][:4]
    jobs, exp = _jobs("B", deals, (0, 0, 0), files=[deals[:2], deals[2:]])
    V = _validity("B", deals, jobs, exp)
    assert V["status"] == c25.PASS, _fails(V)
    # chunk 2 holds deal 3 for every job but copy 2's RR job, which is in chunk 1 instead: complete overall, partial chunks
    moved = [(f, j) for f, j in jobs]
    a = next(j for f, j in moved if f == "out1/results.json" and j["arm"] == "LH2RRAOa4" and j["agent"] == c25.agent(2))
    b = next(j for f, j in moved if f == "out0/results.json" and j["arm"] == "LH2RRAOa4" and j["agent"] == c25.agent(2))
    s = deals[2]
    for key in ("rows", "blinds", "hands", "game_end", "ao_log", "events", "rr_log", "rr_track"):
        b[key] += [x for x in a[key] if x["seed"] == s]
        a[key] = [x for x in a[key] if x["seed"] != s]
    V = _validity("B", deals, moved, exp)
    assert not V["gates"]["validity"] and any("partial chunk" in x for x in V["gate_failures"]["validity"])


def test_manifest_counts_only_complete_chunks(tmp_path):
    deals = c25.STAGES["B"]["block"][:4]
    jobs, exp = _jobs("B", deals, (0, 0, 0), files=[deals[:2], deals[2:]])
    jobs = [(str(tmp_path / f), j) for f, j in jobs]
    rows = [{"chunk": "1", "start": str(deals[0]), "n": "2", "owner": "mac", "out": str(tmp_path / "out0"), "status": "done"},
            {"chunk": "2", "start": str(deals[2]), "n": "2", "owner": "linux", "out": str(tmp_path / "out1"),
             "status": "done"}]
    assert _validity("B", deals, jobs, exp, manifest=rows)["status"] == c25.PASS
    # chunk 2 claimed counted, but its folder holds only one of its two deals: refused
    short = [(f, dict(j, rows=j["rows"][:1])) if f.endswith("out1/results.json") else (f, j) for f, j in jobs]
    V = _validity("B", deals, short, exp, manifest=rows)
    assert any("chunk 2: incomplete" in x for x in V["gate_failures"]["validity"])
    # the manifest's counted chunks do not cover the block
    V = _validity("B", deals, jobs, exp, manifest=[rows[0], dict(rows[1], status="excluded")])
    assert V["status"] == c25.INVALID
    # an unreconciled status refuses the manifest
    p = tmp_path / "chunks.tsv"
    p.write_text("\t".join(c25.MANIFEST_COLUMNS) + "\n" + "\t".join(["1", str(deals[0]), "2", "mac", "x", "running"]) + "\n")
    with pytest.raises(c25.Refused):
        c25.read_manifest(p)


def test_firing_removed_from_both_logs_fails_on_the_unmatched_exit():
    """The same no-action firing (Ante 4, deal 'same') removed from both arms' logs, with the R / RR / AO totals
    adjusted: accounting, firing match and prefix still pass; the exits gate fails on the unmatched exit."""
    deals, jobs, exp = _small()
    s = deals[1]
    for j in (_new(jobs), _ref(jobs)):
        rr = c25.is_rr(j["arm"])
        log = "rr_log" if rr else "rao_log"
        j[log] = [e for e in j[log] if not (e["seed"] == s and e["visit"] == 4)]
        j["ao_log"] = [e for e in j["ao_log"] if not (e["seed"] == s and e["ante"] == 4)]
        r = next(r for r in j["rows"] if r["seed"] == s)
        r["ao_firings"] -= 1
        pre = "rr_" if rr else "rao_"
        for key in ("firings", "out_no_pass", "current_attempts", "pairs_legal", "preflight_attempts", "preflight_ok",
                    *(("evaluations", "stop_cash_joker") if rr else ())):
            r[pre + key] -= 1
    V = _validity("A", deals, jobs, exp)
    assert V["gates"]["validity"] and V["gates"]["firing_match"] and V["gates"]["prefix"], _fails(V)
    assert not V["gates"]["exits"] and any("1 firings for 2 in-scope shop exits" in x for x in V["gate_failures"]["exits"])
    assert V["status"] == c25.INVALID


def test_reroll_record_missing_interest_cap_or_below_the_floor():
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["rr_log"]) if e["kind"] == "reroll")
    new["rr_log"][i] = dict(new["rr_log"][i], interest_cap="")
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["validity"] and any("interest_cap missing" in x for x in V["gate_failures"]["validity"])
    assert not V["gates"]["loophole"]
    deals, jobs, exp = _small("below_floor")                          # 40 - 18 = 22 < 25, the debit consistent
    V = _validity("A", deals, jobs, exp)
    assert any("below the floor" in x for x in V["gate_failures"]["validity"])
    assert not V["gates"]["loophole"] and any("below the floor" in x for x in V["gate_failures"]["loophole"])
    # a raised cap (floor 50) recorded with the ordinary floor 25: the floor is recomputed
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["rr_log"]) if e["kind"] == "reroll")
    new["rr_log"][i] = dict(new["rr_log"][i], interest_cap=50)
    V = _validity("A", deals, jobs, exp)
    assert any("!= max(25, interest_cap 50" in x for x in V["gate_failures"]["validity"])
    # a debit mismatch
    deals, jobs, exp = _small()
    new = _new(jobs)
    new["rr_log"][i] = dict(new["rr_log"][i], price=4)
    assert not _validity("A", deals, jobs, exp)["gates"]["validity"]


def test_reroll_order_and_event_labels():
    # a reroll row without its evaluation (k not consecutive)
    deals, jobs, exp = _small("reroll_noswap")
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["rr_log"]) if e["kind"] == "reroll" and e["k"] == 2)
    new["rr_log"][i] = dict(new["rr_log"][i], k=3)
    assert not _validity("A", deals, jobs, exp)["gates"]["validity"]
    # a reroll event labelled as the agent's (rule ''): exits fail (and the prefix's first-RR check)
    deals, jobs, exp = _small()
    new = _new(jobs)
    i = next(i for i, e in enumerate(new["events"]) if e["rule"] == rao.RR_LABEL)
    new["events"][i] = dict(new["events"][i], rule="")
    V = _validity("A", deals, jobs, exp)
    assert not V["gates"]["exits"] and not V["gates"]["prefix"]


def test_test_block_rr_arm_only():
    deals = c25.SMOKE
    jobs, exp = _jobs("A", deals, (0, 0, 0), kinds={s: "reroll_swap" for s in deals})
    only = [(f, j) for f, j in jobs if j["arm"] == "RRAO" and j["agent"] == c25.agent(1)]
    # a smoke file may also hold the other stage's RR arm: ignored
    other = copy.deepcopy(only[0][1])
    other["arm"] = "LH2RRAOa4"
    exp1 = {**exp, "copies": [1]}
    V, _ = c25.validity_doc(only + [("out0/results.json", other)], "A", deals, (1,), exp1, {}, test_block=True)
    assert V["status"] == c25.PASS, _fails(V)
    assert V["gates"]["firing_match"] is None and V["gates"]["prefix"] is None and V["gates"]["exits"] is True
    cells = {c25.cell(1, "RRAO"): c25.combine(only)[0][0]}
    R = c25.compute_a(cells, deals, (1,), V["gates"], True, ("RRAO",))
    assert R["status"] == "TEST BLOCK" and R["stop_rules"] is None and R["sizing"] is None and R["blinds"] is None
    assert c25.text_a(R)
    with pytest.raises(c25.Refused):
        c25.block_of("A", (963010, 10), (1,))                        # the identity deals
    with pytest.raises(c25.Refused):
        c25.block_of("A", (963100, 10), (1,))                        # Stage A's block
    with pytest.raises(c25.Refused):
        c25.block_of("A", (963040, 10), (1,))                        # the supplement
    with pytest.raises(c25.Refused):
        c25.block_of("A", None, (1,))                                # production needs three copies
    assert c25.block_of("A", (963020, 10), (1,)) == c25.TEST_DEALS


def test_pins_gate_platform_and_model():
    deals, jobs, exp = _small()
    assert _validity("A", deals, jobs, exp)["gates"]["pins"]
    deals, jobs, exp = _small()
    _new(jobs)["identity"] = {**_new(jobs)["identity"], "engine": {**c25.PLATFORM_ENGINES["linux"], "wheel": "x.whl"}}
    assert not _validity("A", deals, jobs, exp)["gates"]["pins"]
    deals, jobs, exp = _small()
    _new(jobs)["identity"] = {**_new(jobs)["identity"], "model_sha256": "0" * 64}
    assert not _validity("A", deals, jobs, exp)["gates"]["pins"]


# ------------------------------------------------------------------------------------------------ readings
def test_stage_a_stop_rule_1_at_equality():
    jobs, exp = _jobs("A", DEALS_A, (8, 18, 19))                      # pooled 45 of 450, copy 1 at 8 of 150
    V = _validity("A", DEALS_A, jobs, exp)
    assert V["status"] == c25.PASS, _fails(V)
    R = c25.compute_a(_cells(jobs), DEALS_A, c25.COPIES, V["gates"], False)
    r1 = R["stop_rules"]["1_exposure"]
    assert (r1["pooled"], r1["need_pooled"], r1["need_copy"][1], r1["copies"][1]) == (45, 45, 8, 8) and not r1["fired"]
    assert R["status"] == c25.PASS and R["sizing"]["N"] >= 400, R["fired"]
    assert R["measures"]["swaps_by_k"]["1"] == 45 and c25.text_a(R)
    for dv in ((7, 19, 19), (8, 18, 18)):                            # one below either threshold: rule 1 fires
        jobs2, exp2 = _jobs("A", DEALS_A, dv)
        V2 = _validity("A", DEALS_A, jobs2, exp2)
        R2 = c25.compute_a(_cells(jobs2), DEALS_A, c25.COPIES, V2["gates"], False)
        assert R2["status"] == c25.STOP and "1_exposure" in R2["fired"] and R2["sizing"] is None


def test_stage_a_invalid_evidence_takes_no_reading():
    jobs, exp = _jobs("A", DEALS_A, (15, 15, 15))
    _new(jobs)["rows"][0]["won"] = 1
    V = _validity("A", DEALS_A, jobs, exp)
    assert V["status"] == c25.INVALID and V["gates"]["loophole"] is False
    R = c25.compute_a(_cells(jobs), DEALS_A, c25.COPIES, V["gates"], False)
    assert R["status"] == c25.INVALID and R["stop_rules"] is None and R["sizing"] is None


def test_stop_rules_2_3_4_thresholds():
    ret0 = c25.c21.retention([])
    fr = {"attempts": 100, "failures": 1, "rate": 0.01}
    r = c25.stop_rules({1: 150}, {1: 8}, fr, ret0, 0.1)
    assert r["2_failure"]["applicable"] and not r["2_failure"]["fired"]               # 1% is not above 1%
    assert c25.stop_rules({1: 150}, {1: 8}, dict(fr, failures=2), ret0, 0.1)["2_failure"]["fired"]
    zero = c25.failure_rate([])
    assert not c25.stop_rules({1: 150}, {1: 8}, zero, ret0, 0.1)["2_failure"]["applicable"]
    t = lambda how, rem: {"blinds_done": 3, "end_blinds_done": 7, "removed_by": how,  # noqa: E731
                          "removed_blinds_done": "" if not how else 3 + rem}
    ret29 = c25.c21.retention([t("agent_shop", 1)] * 29)
    r3 = c25.stop_rules({1: 150}, {1: 8}, fr, ret29, 0.1)["3_undone"]
    assert not r3["applicable"] and not r3["fired"]                                  # 29 < 30: descriptive
    ret30 = c25.c21.retention([t("agent_shop", 1)] * 15 + [t("", None)] * 15)
    assert c25.stop_rules({1: 150}, {1: 8}, fr, ret30, 0.1)["3_undone"]["fired"]     # 50% of 30 fires
    ret31 = c25.c21.retention([t("agent_shop", 1)] * 15 + [t("", None)] * 16)
    assert not c25.stop_rules({1: 150}, {1: 8}, fr, ret31, 0.1)["3_undone"]["fired"]
    ret2 = c25.c21.retention([t("agent_shop", 2)] * 30)                              # sold within 2, not 1
    assert not c25.stop_rules({1: 150}, {1: 8}, fr, ret2, 0.1)["3_undone"]["fired"]
    assert not c25.stop_rules({1: 150}, {1: 8}, fr, ret0, 0.0)["4_harm"]["fired"]   # upper 0 is not below 0
    assert c25.stop_rules({1: 150}, {1: 8}, fr, ret0, -1e-9)["4_harm"]["fired"]


def test_failure_share_counts_every_rr_evaluation():
    lg = [{"current_attempt": 1, "current_fail": 0, "preflight_attempts": 49, "preflight_fail": 0, "scorer_fail": 0}] * 2
    lg = lg + [{"current_attempt": 0, "current_fail": 0, "preflight_attempts": 0, "preflight_fail": 0, "scorer_fail": 1}]
    fr = c25.failure_rate(lg)
    assert (fr["attempts"], fr["failures"], fr["rate"]) == (100, 1, 0.01)


def _s_for_raw(raw):
    """An s_A whose s_plan gives the raw N `raw` (just under the boundary)."""
    s_plan = ((raw - 0.5) * c25.MEI ** 2 / c25.N_COEF) ** 0.5
    return s_plan / (c25.S_MULT * c25.S_RATIO)


def test_sizing_rounding_and_flags():
    s = c25.sizing(0.3)
    assert s["s_plan"] == 0.933 and (s["n_raw"], s["N"], s["status"]) == (304, 400, c25.SIZED)
    s = c25.sizing(1.0)
    assert abs(s["s_plan"] - 1.0533 * 1.129) < 1e-12
    for raw, n, st in ((401, 450, c25.SIZED), (600, 600, c25.SIZED), (601, 650, c25.COUNCIL), (1000, 1000, c25.COUNCIL),
                       (1001, 1050, c25.AMEND)):
        s = c25.sizing(_s_for_raw(raw))
        assert (s["n_raw"], s["N"], s["status"]) == (raw, n, st), (raw, s)
        assert s["council_confirms"] == (n > 600) and s["block_amendment"] == (n > 1000)
    # exact arithmetic at an integer: 7.85 x s^2 / 0.0225 = 785 exactly is 785, not 786
    s_plan = (785 * 0.0225 / 7.85) ** 0.5
    assert c25.sizing(s_plan / (1.0533 * 1.129))["n_raw"] == 785
    rec = {"tool": c25.SIZING_TOOL, "status": c25.COUNCIL, "N": 650, "deals": [964000, 964650]}
    with pytest.raises(c25.Refused):
        c25.block_of("B", None, c25.COPIES, rec)                     # N > 600 without the logged confirmation
    assert c25.block_of("B", None, c25.COPIES, rec, "log row 12") == range(964000, 964650)
    amend = dict(rec, status=c25.AMEND, N=1250, deals=None)      # amendment A1: the block is 964000-965249
    assert c25.block_of("B", None, c25.COPIES, amend, "A1 log row") == range(964000, 965250)
    for bad, ref in ((amend, None), (dict(amend, N=1300), "x"), (dict(amend, N=900), "x"),
                     (dict(amend, deals=[964000, 965250]), "x")):
        with pytest.raises(c25.Refused):
            c25.block_of("B", None, c25.COPIES, bad, ref)


def test_projection_counts_whole_mac_chunks_before_the_cutoff():
    start = dt.datetime(2026, 11, 19, 0, 0, tzinfo=dt.timezone.utc)
    # Mac: 6 games x 100 s / 12 = 50 s per deal: a 50-deal chunk is 2500 s; Linux: 6 x 326 / 8 = 244.5 s per deal
    pj = c25.projection(400, 100.0, 326.0, start, start + dt.timedelta(seconds=2 * 2500 + 3 * 500 + 499))
    assert pj["mac_chunks"] == [50, 50, 10, 10, 10] and pj["mac_deals"] == 130 and pj["linux_deals"] == 270
    assert pj["games"] == 2400 and pj["linux_hours"] == round(270 * 244.5 / 3600, 2)
    assert pj["linux_alone_hours"] == round(400 * 244.5 / 3600, 2)
    assert c25.projection(400, 100.0, 326.0, start, start)["mac_deals"] == 0


def test_stage_b_verdict_routes():
    v = c25.verdict_b
    assert v(True, True, 0.01, 0.3) == (c25.HELPS, [c25.ROUTE_HELPS])
    assert v(True, False, 0.01, 0.3) == (c25.NEX, [])                         # positive without exposure
    assert v(True, False, -0.3, -0.01) == (c25.HURTS, [c25.ROUTE_LITTLE])     # HURTS whatever the exposure
    assert v(True, True, -0.1, 0.1) == (c25.NMR, [c25.ROUTE_LITTLE])
    assert v(True, True, -0.1, 0.2) == (c25.NMR, [c25.ROUTE_OTHER])
    assert v(True, True, 0.0, 0.2)[0] == c25.NMR                              # lower = 0 is not above 0
    assert v(True, True, -0.2, 0.0)[0] == c25.NMR                             # upper = 0 is not below 0
    assert v(True, True, -0.1, 0.15) == (c25.NMR, [c25.ROUTE_OTHER])          # +0.15 is not below +0.15
    assert v(False, True, 0.5, 0.9) == (c25.INVALID, [])


def test_stage_b_exposure_gate():
    deals = c25.STAGES["B"]["block"][:400]
    jobs, exp = _jobs("B", deals, (40, 40, 40))                      # every copy at ceil(0.10 x 400) = 40
    V = _validity("B", deals, jobs, exp)
    assert V["status"] == c25.PASS, _fails(V)
    R = c25.compute_b(_cells(jobs), deals, c25.COPIES, V["gates"], False)
    assert R["exposure"]["need"] == 40 and R["exposure"]["met"] and R["exposure"]["rr_only_swap_pooled"] == 120
    assert R["verdict"] in (c25.HURTS, c25.NMR, c25.HELPS) and R["routes"] and c25.text_b(R)
    jobs2, exp2 = _jobs("B", deals, (40, 39, 40))
    V2 = _validity("B", deals, jobs2, exp2)
    R2 = c25.compute_b(_cells(jobs2), deals, c25.COPIES, V2["gates"], False)
    assert not R2["exposure"]["met"]


# ------------------------------------------------------------------------------------------------ identity
def _write_out(folder: Path, jobs: list[dict], gz=False):
    folder.mkdir(parents=True, exist_ok=True)
    doc = {"results": jobs}
    raw = json.dumps(doc).encode()
    (folder / ("results.json.gz" if gz else "results.json")).write_bytes(gzip.compress(raw) if gz else raw)
    (folder / "ckpt").mkdir(exist_ok=True)
    for j in jobs:
        lines = []
        for r in j["rows"]:
            s = r["seed"]
            lines.append(json.dumps({"thresholds": {}, "identity": j["identity"], "row": r, "seconds": 1.0,
                                     **{k: [x for x in j[k] if x["seed"] == s] for k in j
                                        if isinstance(j[k], list) and k != "rows"}}))
        (folder / "ckpt" / f"{j['agent']}_{j['arm']}.jsonl").write_text("\n".join(lines) + "\n")


def _identity_jobs(kind_ident="reroll_swap", supplement_kind=None, engine="linux"):
    deals = c25.IDENTITY_DEALS
    jobs, _ = _jobs("B", deals, (0, 0, 0), kinds={s: kind_ident for s in deals}, engine=engine)
    out = [j for f, j in jobs if j["agent"] == c25.agent(1)]
    if supplement_kind:
        sj, _ = _jobs("B", c25.SUPPLEMENT, (0, 0, 0), kinds={s: supplement_kind for s in c25.SUPPLEMENT}, engine=engine)
        out += [j for f, j in sj if j["agent"] == c25.agent(1) and j["arm"] == "LH2RRAOa4"]
    return out


def test_identity_timing_keys_only(tmp_path):
    a = _identity_jobs()
    b = copy.deepcopy(_identity_jobs(engine="mac"))
    for j in b:
        j["seconds"] = 99.0
        for r in j["rows"]:
            r["visits"][0]["valuation_seconds"] = 5.0
            if "rr_seconds" in r:
                r["rr_seconds"] = 3.0
            if "rao_seconds" in r:
                r["rao_seconds"] = 3.0
        for e in j.get("rr_log", []) + j.get("rao_log", []):
            e["seconds"] = 9.0
    _write_out(tmp_path / "a", a)
    _write_out(tmp_path / "b", b, gz=True)
    assert c25.main(["identity", "--a", str(tmp_path / "a"), "--b", str(tmp_path / "b"), "--out",
                     str(tmp_path / "id.json")]) == 0
    R = json.loads((tmp_path / "id.json").read_text())
    assert R["pass"] and R["coverage"]["rr_games_reroll_then_scoring"] == 10 and R["coverage"]["rr_post_reroll_swaps"] == 10
    # a stream value (not a timing key) differs: fail
    b2 = copy.deepcopy(b)
    rr = next(j for j in b2 if j["arm"] == "LH2RRAOa4")
    rr["rr_log"][0] = dict(rr["rr_log"][0], hash_before="other")
    _write_out(tmp_path / "b2", b2)
    assert c25.main(["identity", "--a", str(tmp_path / "a"), "--b", str(tmp_path / "b2"), "--out",
                     str(tmp_path / "id2.json")]) == 1


def test_identity_required_game_missing_on_both_sides():
    a = _identity_jobs()
    for j in a:
        if j["arm"] == "LH2RAOa4":
            j["rows"] = [r for r in j["rows"] if r["seed"] != 963015]
    b = copy.deepcopy(a)
    R = c25.identity_compare([{"results": a}], [{"results": b}], None, None)
    assert not R["pass"] and any("963015 present 0 times" in x for x in R["failures"])


def test_identity_duplicate_checkpoint_line_fails():
    a = _identity_jobs()
    b = copy.deepcopy(a)
    ck = [((j["agent"], j["arm"], r["seed"]), {"row": r, **{k: [x for x in j[k] if x["seed"] == r["seed"]]
                                                              for k in j if isinstance(j[k], list) and k != "rows"}})
          for j in a for r in j["rows"]]
    assert c25.identity_compare([{"results": a}], [{"results": b}], ck, list(ck))["pass"]
    R = c25.identity_compare([{"results": a}], [{"results": b}], ck, ck + ck[:1])
    assert not R["pass"] and any("present 2 times" in x for x in R["failures"])


def test_identity_coverage_and_supplement():
    a = _identity_jobs("same")                                       # no reroll on the ten deals
    R = c25.identity_compare([{"results": a}], [{"results": copy.deepcopy(a)}], None, None)
    assert not R["pass"] and not R["covered"] and any("supplement" in x for x in R["failures"])
    a = _identity_jobs("same", supplement_kind="reroll_swap")
    R = c25.identity_compare([{"results": a}], [{"results": copy.deepcopy(a)}], None, None, supplement=True)
    assert R["pass"] and R["covered"], R["failures"][:3]
    # supplement games given without --supplement: unexpected
    R = c25.identity_compare([{"results": a}], [{"results": copy.deepcopy(a)}], None, None, supplement=False)
    assert not R["pass"] and any("unexpected games" in x for x in R["failures"])
    # rerolls without a post-reroll swap: not covered
    a = _identity_jobs("reroll_noswap")
    R = c25.identity_compare([{"results": a}], [{"results": copy.deepcopy(a)}], None, None)
    assert not R["covered"] and R["coverage"]["rr_games_reroll_then_scoring"] == 10


# ------------------------------------------------------------------------------------------------ CLI round trip
def test_cli_round_trip(tmp_path):
    jobs, exp = _jobs("A", DEALS_A, (16, 16, 16))
    _write_out(tmp_path / "A", [j for f, j in jobs])
    (tmp_path / "E25A.json").write_text(json.dumps(exp))
    v = ["validity", "--stage", "A", "--results", str(tmp_path / "A" / "results.json"), "--expected",
         str(tmp_path / "E25A.json"), "--json-out", str(tmp_path / "VA.json")]
    assert c25.main(v) == 0
    sa = ["stage-a", "--validity", str(tmp_path / "VA.json"), "--results", str(tmp_path / "A" / "results.json"),
          "--out", str(tmp_path / "RA.json"), "--sizing-out", str(tmp_path / "SIZING.json"),
          "--mac-seconds-per-game", "100", "--linux-seconds-per-game", "326", "--mac-start", "2026-11-19T00:00:00+00:00",
          "--mac-cutoff", "2026-11-19T06:00:00+00:00"]
    assert c25.main(sa) == 0
    S = json.loads((tmp_path / "SIZING.json").read_text())
    assert S["status"] == c25.SIZED and S["N"] == 400 and S["deals"] == [964000, 964400]
    assert S["projection"]["mac_deals"] + S["projection"]["linux_deals"] == 400
    assert c25.main(sa) == 1                                          # never overwritten
    deals = range(964000, 964400)
    jb, eb = _jobs("B", deals, (40, 40, 40), files=[deals[:200], deals[200:]])
    by_file = {}
    for f, j in jb:
        by_file.setdefault(f, []).append(j)
    for f, js in by_file.items():
        _write_out(tmp_path / "B" / f.split("/")[0], js, gz=f.startswith("out1"))
    eb["stage"] = "B"
    (tmp_path / "E25B.json").write_text(json.dumps(eb))
    res = [str(tmp_path / "B" / "out0" / "results.json"), str(tmp_path / "B" / "out1" / "results.json.gz")]
    man = tmp_path / "chunks.tsv"
    man.write_text("\t".join(c25.MANIFEST_COLUMNS) + "\n" +
                   "\t".join(["1", "964000", "200", "mac", str(tmp_path / "B" / "out0"), "done"]) + "\n" +
                   "\t".join(["2", "964200", "200", "linux", str(tmp_path / "B" / "out1"), "counted"]) + "\n")
    vb = ["validity", "--stage", "B", "--results", *res, "--expected", str(tmp_path / "E25B.json"), "--json-out",
          str(tmp_path / "VB.json"), "--sizing", str(tmp_path / "SIZING.json"), "--manifest", str(man)]
    assert c25.main(vb) == 0
    sb = ["stage-b", "--validity", str(tmp_path / "VB.json"), "--results", *res, "--sizing", str(tmp_path / "SIZING.json"),
          "--out", str(tmp_path / "RB.json")]
    assert c25.main(sb) == 0
    RB = json.loads((tmp_path / "RB.json").read_text())
    assert RB["verdict"] in (c25.HELPS, c25.HURTS, c25.NMR) and RB["exposure"]["met"]
    # the smoke: RR arm only, copy 1, test block
    js, es = _jobs("A", c25.SMOKE, (0, 0, 0), kinds={s: "reroll_swap" for s in c25.SMOKE})
    _write_out(tmp_path / "smoke", [j for f, j in js if j["arm"] == "RRAO" and j["agent"] == c25.agent(1)])
    (tmp_path / "E25S.json").write_text(json.dumps({**es, "copies": [1]}))
    vs = ["validity", "--stage", "A", "--copies", "1", "--test-block", "963000", "10", "--results",
          str(tmp_path / "smoke" / "results.json"), "--expected", str(tmp_path / "E25S.json"), "--json-out",
          str(tmp_path / "VS.json")]
    assert c25.main(vs) == 0
    ss = ["stage-a", "--copies", "1", "--test-block", "963000", "10", "--validity", str(tmp_path / "VS.json"),
          "--results", str(tmp_path / "smoke" / "results.json"), "--out", str(tmp_path / "RS.json"), "--sizing-out",
          str(tmp_path / "S2.json")]
    assert c25.main(ss) == 0 and not (tmp_path / "S2.json").exists()
    assert json.loads((tmp_path / "RS.json").read_text())["status"] == "TEST BLOCK"


@pytest.mark.skip(reason="reads real games; the build thread plays them (smoke 963000-963009) and runs the checker")
def test_checker_reads_real_games():
    pass
