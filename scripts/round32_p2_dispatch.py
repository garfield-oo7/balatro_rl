"""Round 32 Phase 2 dispatcher: work units, the capture join, D, and the timing and scoring launches (plan 6.2, 6.5,
6.6, 9, 10; A3 items 1, 5; A4 items 8, 9; A6 items 2-4, 12, 15, 17, 18, 20). Build stage 2a deliverable 3.

    python scripts/round32_p2_dispatch.py {timing,run} --units UNITS.json --out OUT --ledger LEDGER.jsonl \
        --workers W --cap-seconds S [--d-log DLOG.json] [--deny ROOT ...] [--disk-cap-bytes N]

Data shapes:
- WORK UNIT (`work_units`): {"rule", "copy", "deal", "hash", "units": [A4 item 5 unit keys]}: one rule at one anchor
  (copy, deal) holding a selected unit of either label, reused across its targets; ordered by its smallest selected
  unit hash, ties by numeric rule id (A4 item 8).
- PREPARED (`prepare`): {"ok", "reason", "public", "descriptor"} for one anchor; "public" and "descriptor" (A4 item 9)
  are the worker input and are None when not ok.
- UNITS.json (dispatcher-private): [{"unit", "rule", "hash", "copy", "deal", "firing", "units", "first", "ok", "reason",
  "detail", "public", "descriptor"}], one per work unit after `prepare` (`build_units`); "detail" keeps a refusal's
  message (the map's, or the join's) on the dispatcher side (A6 item 12). Written by `round32_p2_units.write_units`.
- RECEIPT (`timing_receipt.json`): {"complete", "D": 32, "banks": ["A", "B"], "workers", "host", "units",
  "active_seconds": {unit: s}, "sum_active_seconds", "wall_seconds", "implementation"}.
- D LOG (`choose_D`'s keys {"D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers",
  "host", "remaining_cap_seconds"}, bound by `round32_p2_dlog` to the receipt, the allocation, the units and the ledger:
  the DLOG spec of `tests/test_round32_p2_writers.py`). `_run` scores only under a D log that `verify_dlog` accepts.
- LEDGER.jsonl (one per host, shared by every launch): {"mode", "host", "wall_seconds", "status"} per launch that
  spawned a worker, charged from the first spawn to the last worker's end (A6 item 17).
- OUT: `binding.json` (run), `units/<unit>.json.gz` (UNIT FILE, run only), `workers.jsonl` ({"unit", "pid", "host",
  "mode", "active_seconds", "status"}), `timing_receipt.json` (timing), and last `exit.json` ({"mode", "status":
  complete | capped | interrupted | failed | refused | shortfall, "finished", "missing", "refused", "error"}).
- UNIT FILE (gzipped JSON, published atomically, read by `read_unit`): {"unit", "token", "rule", "copy", "deal", "hash",
  "units", "cells", "D", "pairs": {"A": [RECORD] * D, "B": [RECORD] * D}}. RECORD is the worker's PAIR without its
  token, with "bank" and "draw"; each ARM keeps every key, except that "start_hash" and "trace" are kept only for
  draws 0-3 of each bank (`SAMPLED_DRAWS`, fixed in advance; the storage ruling under Sol r1's "Stored output and
  disk"). A publish that would take OUT past `--disk-cap-bytes` is not written, and a launch does not start when OUT
  is already past it.

Workers are separate processes (`worker_argv`, looked up on this module at each spawn) with stdin, stdout and stderr
only. Each installs `deny` on its --deny roots before it reads stdin. The dispatcher always adds the frozen roots
(`frozen_roots`: the Phase 1 capture store and its fixture folders, the replay lists, the Round 29 archive and the
Phase 1 result files) and its own units file, D log, ledger and OUT (A6 item 15, coordinator ruling 4). Before any
spawn the dispatcher checks each worker input against the exact allowlist (`input_failure`: the map's descriptor and
public schemas and `round32_p2_arms.route_failure`); the worker checks again. A worker reads {"public", "descriptor",
"D"} and writes {"token", "pairs": {"A": [PAIR], "B": [PAIR]}} for draws 0..D-1 (`round32_p2_arms.play_pair`).

One loop owns a launch, holding an exclusive `flock` on the host ledger (a second launch on that ledger refuses at
once, ruling 5): it spawns up to W workers, reaps them, and stops at the earlier of the hard cap less every ledger
charge and, in run mode, 1.5 x the logged forecast less the run-mode charges; SIGTERM stops it too. Both are rechecked
before every spawn. A stop kills the workers in flight and leaves their units missing. A worker that ends non-zero without being killed (an isolation
AssertionError) stops Phase 2: status "failed" (A6 item 20). Timing mode discards worker output (outcomes withheld).
"""
from __future__ import annotations

import argparse
import ast
import contextlib
import fcntl
import functools
import gzip
import hashlib
import json
import math
import os
import secrets
import signal
import socket
import subprocess
import sys
import threading
import time
from fractions import Fraction
from pathlib import Path

import round32_capture as rc
import round32_p2_alloc as alloc
import round32_p2_arms as arms
import round32_p2_check as checker
import round32_p2_map as pm
import round32_rr_bare as rb
import round32_rules as rules

SCRIPTS = Path(__file__).resolve().parent
BANKS = ("A", "B")
D_CHOICES = (256, 128, 64, 32)
TIMING_D, TIMING_UNITS = 32, 20
FIT = Fraction(4, 5)                           # A6 item 2: forecast <= 0.8 x remaining cap, compared exactly
OVERRUN = 1.5                                  # plan 9: stop at 1.5 x the logged forecast
POWER_EVERY = 30.0                             # seconds between battery probes (Round 31's interval scale)
SAMPLED_DRAWS = 4                              # draws 0-3 of each bank keep their traces (storage ruling)
DISK_CAP = 10 ** 9                             # plan 9: 1 GB cumulative output per machine (--disk-cap-bytes)
GAP, LACKS_RR78 = checker.GAP, "control lacks RR78"
GATE_VERDICTS = ("pass", "fail", "incomplete")
RECEIPT_KEYS = ("complete", "D", "banks", "workers", "host", "units", "active_seconds", "sum_active_seconds",
                "wall_seconds")
NR = {"type": "NextRound", "entity_sid": None, "target_sids": []}
ACTION_NAMES = {rc.CASH_OUT: "CashOut", rc.REROLL: "Reroll", rc.NEXT_ROUND: "NextRound", rc.SKIP_PACK: "SkipPack",
                rc.BUY: "BuyCard", rc.SELL_JOKER: "SellCard", rc.SELL_CONS: "SellCard", rc.USE: "UseConsumable",
                rc.REDEEM: "RedeemVoucher", rc.OPEN: "OpenBooster", rc.PICK: "PickPackCard",
                rc.SWAP_L: "SwapJokersLeft", rc.SWAP_R: "SwapJokersRight", rc.BUY_AND_USE: "BuyAndUse"}


# ------------------------------------------------------------------------------------------------ work units
def work_units(allocation) -> list[dict]:
    groups: dict = {}
    for st in allocation.strata.values():
        for u in st.selected:
            groups.setdefault((u.rule, u.copy, u.deal), []).append(u)
    out = [{"rule": r, "copy": c, "deal": d, "hash": min(u.hash for u in us), "units": sorted(u.key for u in us)}
           for (r, c, d), us in groups.items()]
    return sorted(out, key=lambda w: (w["hash"], alloc.rule_order(w["rule"])))


# ------------------------------------------------------------------------------------------------ the join
class _Gap(Exception):
    """A missing, ambiguous or inconsistent capture input: "reconstruction gap" (A3 item 1, the M2 ruling)."""


def _require(cond, why: str) -> None:
    if not cond:
        raise _Gap(why)


def _in_scope(public: dict) -> bool:
    o, _ = rc.next_blind_of({"round_resets": {"ante": public.get("round_resets/ante"),
                                              "blind_states": public.get("round_resets/blind_states")}})
    return o is not None and 4 <= (o - 1) // 3 + 1 <= 8


def _int(x) -> bool:
    return isinstance(x, int) and not isinstance(x, bool)


def _anchor(docs: dict, first) -> tuple[dict, dict, dict]:
    """The decision row named by `first` = [step, order, kind], bound to its own artifact records (Stage 1 M2 and G2,
    Sol r1 D1): (row, public part, hidden part). The full point [copy, deal, step, order, kind] names exactly one
    decision row and exactly one record in each artifact; the row's id is unique; both artifacts are this game's; the
    row's public digest is its record's; every blob the record names hashes to its name."""
    records, public, hidden = docs["records"], docs["public"], docs["hidden"]
    _require(isinstance(first, (list, tuple)) and len(first) == 3, f"first key {first!r}")
    step, order, kind = first
    game = [records["copy"], records["deal"]]
    _require(all(_int(x) for x in game), "records document has no integer copy and deal")
    point = [*game, step, order, kind]
    rows = [r for r in records["decisions"] if isinstance(r, dict) and
            [r.get(x) for x in ("copy", "deal", "step", "order", "kind")] == point]
    _require(len(rows) == 1, f"{len(rows)} decision rows at {point}")
    row = rows[0]
    _require(sum(1 for r in records["decisions"] if isinstance(r, dict) and r.get("row") == row.get("row")) == 1,
             f"decision row id {row.get('row')!r} is not unique")
    for name, doc in (("public", public), ("hidden", hidden)):
        _require([doc.get("copy", game[0]), doc.get("deal", game[1])] == game, f"the {name} artifact is another game's")
        _require(isinstance(doc.get("records"), list) and isinstance(doc.get("blobs"), dict), f"{name} artifact absent")
        same = sum(1 for r in doc["records"] if isinstance(r, dict) and r.get("key") == point)
        _require(same == 1, f"{same} {name} records under the full point {point}")
    ref = row.get("public_ref")
    _require(_int(ref) and 0 <= ref < len(public["records"]) and ref < len(hidden["records"]), "public_ref out of range")
    _require(public["records"][ref]["key"] == point and hidden["records"][ref]["key"] == point, "artifact key differs")
    pparts, hparts = public["records"][ref]["parts"], hidden["records"][ref]["parts"]
    _require(isinstance(pparts, dict) and isinstance(hparts, dict) and isinstance(hparts.get("tree"), dict),
             "artifact parts malformed")
    _require(row.get("public_sha256") == rc.public_sha(pparts), "public digest differs")
    names = [(h, public["blobs"]) for h in pparts.values()] + [(h, hidden["blobs"]) for h in hparts["tree"].values()]
    names.append((hparts.get("perm"), hidden["blobs"]))
    _require(all(isinstance(h, str) and h in b and rc.sha(b[h]) == h for h, b in names),
             "an artifact blob does not hash to its name")
    pub, hid = rc.record_state(public, hidden, ref)
    return row, pub, hid


def _key_parts(key) -> list:
    parts = key.split(":") if isinstance(key, str) else []
    _require(len(parts) == 4 and all(p.lstrip("-").isdigit() for p in parts), f"firing key {key!r}")
    return [int(p) for p in parts]


def _rr78_facts(docs: dict, row: dict) -> dict:
    """The archived RR78 visit facts of a kind (a) exit or kind (b) point (A4 item 9), bound like the gate's
    `bound_decision` (Sol r1 D1; r_pairs population and statistics stay replay-gate work): the one firing the row names,
    keyed `copy:deal:visit:step` of this game, the row's visit and its start step; its evaluations k = 0..n-1 in
    order with distinct rows, "reroll" exactly before the last, and the firing's count and stop fields; the one
    evaluation whose decision row is this row, at count k = the row's step less the start step; and the helpers: one
    Reroll naming no entity per reroll decision, at the firing step + i, then for a trade one sale and one buy naming
    the chosen pair's entities, at the next two steps."""
    records = docs["records"]
    firings = [f for f in records.get("rr_firings") or [] if isinstance(f, dict) and f.get("key") == row.get("rr_firing")]
    _require(len(firings) == 1, f"{len(firings)} firing records {row.get('rr_firing')}")
    f = firings[0]
    copy_, deal, visit, start = _key_parts(f["key"])
    _require([copy_, deal] == [records["copy"], records["deal"]] and [f.get("copy", copy_), f.get("deal", deal)]
             == [copy_, deal], "firing of another game")
    _require(f.get("visit") == visit == row.get("visit") and f.get("step") == start, "firing visit or step differs")
    evals = f.get("evals")
    _require(isinstance(evals, list) and evals, "evaluations absent")
    n = len(evals)
    for j, e in enumerate(evals):
        _require(isinstance(e, dict) and e.get("k") == j and e.get("rerolls_before") == j,
                 "evaluation count differs from its position")
        _require(e.get("next") in rb.NEXT_DECISIONS and (e["next"] == "reroll") == (j < n - 1),
                 f"evaluation {j}: decision {e.get('next')!r} (only the last ends the firing)")
        r = e.get("eval")
        _require(e.get("outcome") is not None and (e["outcome"] == "swap") == (e["next"] == "trade") and
                 isinstance(r, dict) and r.get("outcome") == e["outcome"], f"evaluation {j}: outcome or R row")
    _require(len({e.get("decision_row") for e in evals}) == n, "two evaluations share a decision row")
    last = evals[-1]
    trade = last["next"] == "trade"
    _require(f.get("evaluations") == n and f.get("rerolls") == n - 1 and
             f.get("stop") == ("swap" if trade else last["next"][len("stop:"):]) and
             f.get("swap_k") == (n - 1 if trade else -1), "firing count or stop differs from its evaluations")
    evs = [(j, e) for j, e in enumerate(evals) if e.get("decision_row") == row.get("row")]
    _require(len(evs) == 1, f"{len(evs)} evaluations name decision row {row.get('row')}")
    k, e = evs[0]
    _require(row.get("step") == start + k, "decision row step differs from the firing step + k")
    if k == 0:
        _require(row.get("kind") == "a" and (row.get("proposal") or {}).get("type") == rc.NEXT_ROUND
                 and row.get("rr_k") is None, "count 0 is not the NextRound exit proposal")
    else:
        _require(row.get("kind") == "b" and row.get("rr_k") == k and row.get("proposal") is None,
                 f"count {k} is not the kind (b) point")
    _require(row.get("rr_next") in (None, e["next"]), "rr_next is not the firing's")
    helpers = f.get("helpers")
    want = [rc.REROLL] * (n - 1) + ([rc.SELL_JOKER, rc.BUY] if trade else [])
    _require(isinstance(helpers, list) and len(helpers) == len(want), f"{len(helpers or [])} helpers, want {len(want)}")
    for i, (h, t) in enumerate(zip(helpers, want)):
        _require(isinstance(h, dict) and _int(h.get("type")) and h["type"] == t, f"helper {i}: type {h.get('type')!r}")
        _require(h.get("step") == start + i, f"helper {i}: step {h.get('step')!r}, want {start + i}")
        _require(h.get("cards") is None and h.get("card_sids") is None, f"helper {i}: a card selection")
        _require(h.get("entity_sid") is None if t == rc.REROLL else _int(h.get("entity_sid")),
                 f"helper {i}: entity {h.get('entity_sid')!r}")
    legs = [None, None]
    if e["next"] == "trade":
        legs = [helpers[k]["entity_sid"], helpers[k + 1]["entity_sid"]]
        chosen = e["eval"]
        _require([chosen.get("sell_sid"), chosen.get("buy_sid")] == legs, "trade legs are not the chosen pair")
    facts = {"rerolls": k, "next": e["next"], "sell_sid": legs[0], "buy_sid": legs[1]}
    _require(rb.count_failure(k) is None and rb.decision_failure({x: facts[x] for x in rb.DECISION_KEYS}) is None,
             "RR78 facts outside their domain")
    return facts


def _action_of(res: dict | None) -> dict:
    _require(isinstance(res, dict) and res.get("type") in ACTION_NAMES, "recorded action absent")
    return {"type": ACTION_NAMES[res["type"]], "entity_sid": res.get("entity_sid"),
            "target_sids": list(res.get("card_sids") or [])}


def _candidate(rule: str, row: dict, pub: dict) -> dict:
    """The rule's frozen candidate at the anchor: its plan 4.3 action with the public entity it names (A4 item 9, Sol
    r1 A5). A rule that does not select there, or names no entity for an entity action, is a gap."""
    ev = rules.evaluate(rule, row, pub)
    _require(ev.status == "select" and ev.action is not None, f"{rule} does not select at the anchor")
    t = ev.action[0]
    _require(t in (rc.BUY, rc.OPEN, rc.REDEEM, rc.NEXT_ROUND), f"{rule}'s action type {t}")
    _require(t == rc.NEXT_ROUND or _int(ev.offer), f"{rule} names {ACTION_NAMES[t]} with no public entity")
    return {"type": ACTION_NAMES[t], "entity_sid": None if t == rc.NEXT_ROUND else ev.offer, "target_sids": []}


def control_lacks_rr78(gate: str, descriptor: dict, public: dict) -> bool:
    """Plan 6.2's gate-failed branch, the one place it is decided (coordinator interim ruling, 25 Nov 2026): with a
    replay gate other than "pass", a state is unscorable when a draw of either arm can execute an adapter-run RR78
    decision. Decided before play from the route: none at kind (c) or outside Antes 4-8; certain after a kind (a)
    non-exit action (the exit sequence runs the adapter), in K12's treatment, after a recorded reroll, or with no
    recorded decision; possible, and counted, for a recorded trade under a rule (a refused replay in the treatment runs
    the adapter, depending on the draw); none for a recorded stop (both arms replay it)."""
    if gate == "pass" or descriptor["kind"] == "c" or not _in_scope(public):
        return False
    if descriptor["rule"] == "K12" or descriptor["first_action"]["type"] != "NextRound":
        return True
    r = descriptor["rr78"]
    if r is None or r["next"] == "reroll":
        return True
    return r["next"] == "trade" and descriptor["rule"] is not None


def _refused(reason: str, detail: str | None = None) -> dict:
    return {"ok": False, "reason": reason, "detail": detail, "public": None, "descriptor": None}


_GAPS = (_Gap, KeyError, TypeError, AssertionError, IndexError, ValueError, AttributeError)


def _map_detail(pub: dict, desc: dict, chk: dict) -> str:
    """The message behind a checker refusal, kept on the dispatcher side (A6 item 12, Sol r1 D2): the map's own
    message, else the mismatched exact paths (names only, never a value)."""
    try:
        pm.rebuild(pub, desc, checker.CHECK_SEED)
    except (pm.Unsupported, pm.Unscorable, pm.Malformed) as e:
        return str(e.args[0]) if e.args else type(e).__name__
    except Exception as e:  # noqa: BLE001
        return f"checker: {type(e).__name__}"
    return "exact fields differ: " + ", ".join(chk.get("mismatch_fields") or [])


def prepare(rule: str, docs: dict, first, gate: str) -> dict:
    """The join and the scorability gate for one anchor (module docstring; A3 items 1 and 5, A4 item 9, A6 item 12).
    Reason precedence (Sol r1 call 10): a missing or inconsistent join input is "reconstruction gap"; then the
    checker's normalized reason (with the map's message as "detail"), so a valid unsupported shape reaches its
    refusal even where the rule cannot select; then a rule that does not select, or a rule, candidate and point kind
    that are not one route (A5), is a gap; then "control lacks RR78"."""
    if gate not in GATE_VERDICTS:
        raise ValueError(f"replay gate verdict {gate!r} is not one of {GATE_VERDICTS}")
    try:
        row, pub, hid = _anchor(docs, first)
        kind = row["kind"]
        exit_ = kind == "a" and (row.get("proposal") or {}).get("type") == rc.NEXT_ROUND
        first_action = _action_of(row.get("resolved")) if kind == "a" and not exit_ else dict(NR)
        rr78 = _rr78_facts(docs, row) if kind == "b" or (exit_ and _in_scope(pub)) else None
        pack = pub.get("pack")
        shape = "shop" if row.get("phase") == "shop" and pack is None else \
            ("pack_shop" if (pack or {}).get("return_phase") == "shop" else "pack_tag")
        desc = {"token": "u-" + secrets.token_hex(12), "shape": shape, "kind": kind, "visit": row["visit"],
                "rule": rule, "candidate": None, "first_action": first_action, "rr78": rr78}
    except _GAPS as e:
        return _refused(GAP, str(e) if isinstance(e, _Gap) else f"join: {type(e).__name__}")
    try:
        desc["candidate"], cand_gap = _candidate(rule, row, pub), None
    except _GAPS as e:
        cand_gap = str(e) if isinstance(e, _Gap) else f"candidate: {type(e).__name__}"
    chk = checker.scorable(pub, hid, desc)
    if not chk["ok"]:
        return _refused(chk["reason"], _map_detail(pub, desc, chk))
    if cand_gap is not None:
        return _refused(GAP, cand_gap)
    if why := arms.route_failure(desc):
        return _refused(GAP, f"inconsistent rule, candidate and point kind: {why}")
    if control_lacks_rr78(gate, desc, pub):
        return _refused(LACKS_RR78)
    return {"ok": True, "reason": None, "detail": None, "public": pub, "descriptor": desc}


def _docs_failure(docs, copy_, deal) -> str | None:
    """Why one game's capture documents cannot serve the allocated (copy, deal) (Sol r1 D2), or None."""
    if not isinstance(docs, dict) or not all(isinstance(docs.get(x), dict) for x in ("records", "public", "hidden")):
        return "capture documents or a part absent"
    for part in ("records", "public", "hidden"):
        if [docs[part].get("copy", copy_), docs[part].get("deal", deal)] != [copy_, deal]:
            return f"the {part} part is game {docs[part].get('copy')}:{docs[part].get('deal')}, allocated {copy_}:{deal}"
    if [docs["records"].get("copy"), docs["records"].get("deal")] != [copy_, deal]:
        return "the records part names no game"
    return None


def build_units(allocation, docs_of, first_of, gate: str) -> list[dict]:
    """UNITS.json rows, one for every work unit of `allocation`, in its order: `docs_of(copy, deal)` gives one game's
    capture documents (None when missing), `first_of(rule, copy, deal)` the Phase 1 first qualifying decision key
    [step, order, kind] (None when missing). A missing capture or key, documents of another game, a unit key listed
    twice, or a failed join is one refused row with the work unit's identity and no worker input (Sol r1 D2); no row
    is dropped. A prepared descriptor carries the work unit's distinct selected target cells (A4 item 9: output
    routing only)."""
    out = []
    for w in work_units(allocation):
        docs, first = docs_of(w["copy"], w["deal"]), first_of(w["rule"], w["copy"], w["deal"])
        first = list(first) if isinstance(first, (list, tuple)) else None
        if len(set(w["units"])) != len(w["units"]):
            p = _refused(GAP, "a unit key is listed twice")
        elif first is None:
            p = _refused(GAP, "no Phase 1 first key")
        elif why := _docs_failure(docs, w["copy"], w["deal"]):
            p = _refused(GAP, why)
        else:
            p = prepare(w["rule"], docs, first, gate)
        if p["ok"]:
            p["descriptor"]["cells"] = sorted({k.split(":")[4] for k in w["units"]}, key=alloc.cell_order)
        rows = [] if first is None or not isinstance(docs, dict) else \
            [r for r in (docs.get("records") or {}).get("decisions") or []
             if isinstance(r, dict) and [r.get("step"), r.get("order"), r.get("kind")] == first]
        out.append({"unit": f"{w['rule']}-{w['hash'][:16]}", "rule": w["rule"], "hash": w["hash"], "copy": w["copy"],
                    "deal": w["deal"], "firing": rows[0].get("rr_firing") if len(rows) == 1 else None,
                    "units": w["units"], "first": first, **p})
    return out


# ------------------------------------------------------------------------------------------------ D
def _positive(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) and x > 0


def check_receipt(receipt: dict, workers: int) -> None:
    """A6 item 18: a complete receipt bound to its list, host, worker count and settings, with measured time."""
    if not isinstance(receipt, dict) or (missing := [k for k in RECEIPT_KEYS if k not in receipt]):
        raise ValueError(f"timing receipt lacks {missing if isinstance(receipt, dict) else RECEIPT_KEYS}")
    r = receipt
    units, act = r["units"], r["active_seconds"]
    problems = [why for bad, why in (
        (r["complete"] is not True, "incomplete"), (r["D"] != TIMING_D, f"timed at D {r['D']}"),
        (list(r["banks"]) != list(BANKS), f"banks {r['banks']}"),
        (r["workers"] != workers, f"timed with {r['workers']} workers, scoring with {workers}"),
        (not isinstance(r["host"], str) or not r["host"], "no host"),
        (not isinstance(units, list) or not units or len(set(units)) != len(units), "no distinct timed units"),
        (isinstance(units, list) and len(units) > TIMING_UNITS, f"more than {TIMING_UNITS} timed units"),
        (not _positive(r["sum_active_seconds"]), "summed active seconds not finite and positive"),
        (not _positive(r["wall_seconds"]), "wall seconds not finite and positive")) if bad]
    if not problems and (not isinstance(act, dict) or sorted(act) != sorted(units)
                         or not all(_positive(act[u]) for u in units)):
        problems.append("a timed unit without measured active seconds")
    if not problems and abs(sum(act[u] for u in units) - r["sum_active_seconds"]) > 1e-9 * r["sum_active_seconds"]:
        problems.append("summed active seconds differ from the units'")
    if problems:
        raise ValueError("timing receipt refused: " + "; ".join(problems))


def choose_D(receipt: dict, remaining_cap: float, workers: int, frames=None) -> dict:
    """Plan 6.6 with A4 item 8 and A6 items 2-4, 17, 18 (module docstring). The forecast for n allocated work units at
    D is the cancelled formula (Sol r1 D5): batch wall seconds x D/32 x n / the timed unit count (the mean active
    seconds, the worker count and the elapsed factor cancel). It is computed and compared exactly (fractions of the
    float inputs), so a forecast equal to 0.8 x `remaining_cap` fits. D is the largest of 256, 128, 64, 32 whose
    forecast at the full caps fits; otherwise the equal integer caps 599, ..., 1 are tried with
    `round32_p2_alloc.allocate`, and the first with at least one work unit whose D = 32 forecast fits is taken; else a
    timing shortfall. A complete receipt needs a nonempty allocated frame (ValueError otherwise)."""
    check_receipt(receipt, workers)
    if frames is None:
        frames = alloc.load_frames()
    wall, timed = Fraction(receipt["wall_seconds"]), len(receipt["units"])
    limit = FIT * Fraction(remaining_cap)

    def forecast(D: int, n: int) -> Fraction:
        return wall * D / TIMING_D * n / timed

    def result(D, cap, n, f) -> dict:
        return {"D": D, "loss_cap": cap, "clear_cap": cap, "work_units": n,
                "forecast_seconds": None if f is None else float(f), "shortfall": D is None,
                "workers": receipt["workers"], "host": receipt["host"], "remaining_cap_seconds": remaining_cap}
    n = len(work_units(alloc.allocate(frames, alloc.CAP, alloc.CAP)))
    if n < 1:
        raise ValueError("a timing receipt needs a nonempty allocated frame: the full caps allocate no work unit")
    for D in D_CHOICES:
        if forecast(D, n) <= limit:
            return result(D, alloc.CAP, n, forecast(D, n))
    for c in range(alloc.CAP - 1, 0, -1):
        n = len(work_units(alloc.allocate(frames, c, c)))
        if n >= 1 and forecast(TIMING_D, n) <= limit:
            return result(TIMING_D, c, n, forecast(TIMING_D, n))
    return result(None, None, 0, None)


# ------------------------------------------------------------------------------------------------ worker denial
def deny(roots) -> None:
    """A6 item 15: in this process, every open and every listing of a path that resolves (symlinks, "..", relative
    parts) under one of `roots` raises PermissionError. Guards accidental reads; not a sandbox."""
    real = tuple(os.path.realpath(os.fsdecode(r)) for r in roots)
    busy = threading.local()

    def hook(event, args):
        if event not in ("open", "os.listdir", "os.scandir") or getattr(busy, "on", False):
            return
        p = args[0] if args else None
        if p is None:
            p = "."
        if isinstance(p, int) or not isinstance(p, (str, bytes, os.PathLike)):
            return
        busy.on = True
        try:
            s = os.path.realpath(os.fsdecode(p))
        finally:
            busy.on = False
        if any(s == r or s.startswith(r.rstrip(os.sep) + os.sep) for r in real):
            raise PermissionError(f"round32 Phase 2 worker: {s} is under a denied root")

    sys.addaudithook(hook)


@functools.lru_cache(maxsize=None)
def frozen_roots() -> tuple[str, ...]:
    """The roots every worker is denied whatever the launcher passes (A6 item 15, coordinator ruling 4), from the
    constants of the modules that own them: the Phase 1 run folder holding the capture store and its fixture folders
    (`round32_dispatch.HOST_LEDGER`'s folder, and the same path under this checkout), the replay lists
    (`round32_p2_alloc.SAMPLE`'s folder), the Phase 1 result files (`round32_p2_alloc.RESULT`'s folder) and the
    Round 29 archive (`round32_check.ARCHIVE`'s parent, and the same path under this checkout)."""
    import round32_check
    import round32_dispatch
    root = Path(__file__).resolve().parents[1]
    paths = (round32_dispatch.HOST_LEDGER.parent, root / "runs" / round32_dispatch.HOST_LEDGER.parent.name,
             alloc.SAMPLE.parent, alloc.RESULT.parent, round32_check.ARCHIVE.parent,
             root / "archive" / round32_check.ARCHIVE.parent.name)
    return tuple(dict.fromkeys(os.path.realpath(str(p)) for p in paths))


def _roots(roots, *paths) -> list[str]:
    """`roots` plus the frozen roots and the dispatcher's own files, resolved, without repeats."""
    extra = [os.path.realpath(str(p)) for p in paths if p]
    return list(dict.fromkeys([os.path.realpath(str(r)) for r in roots] + list(frozen_roots()) + extra))


def input_failure(public, descriptor) -> str | None:
    """Why a worker input is outside the exact allowlist (A4 item 9, A6 item 15, Sol r1 D3), or None: the map's
    descriptor schema (exact keys at every level) with its target cells and routing token, a rule, candidate and point
    kind that are one route (`round32_p2_arms.route_failure`), and the map's public schema (every allowlisted path
    present, nothing else, each value of its frozen shape). The dispatcher checks this before any spawn; the worker
    checks it again."""
    try:
        pm.check_descriptor(descriptor)
        if not isinstance(descriptor.get("cells"), list) or not descriptor["cells"] or not descriptor["token"]:
            return "descriptor lacks its target cells or routing token"
        if why := arms.route_failure(descriptor):
            return why
        pm.check_public(public)
    except pm.Malformed as e:
        return str(e)
    return None


def worker_argv(deny) -> list[str]:
    out = [sys.executable, str(Path(__file__).resolve()), "worker"]
    for r in deny:
        out += ["--deny", str(r)]
    return out


def _worker(roots: list[str]) -> int:
    deny(roots)
    job = json.loads(sys.stdin.buffer.read())
    if sorted(job) != ["D", "descriptor", "public"]:
        raise ValueError(f"worker input keys {sorted(job)}")
    if why := input_failure(job["public"], job["descriptor"]):
        raise ValueError(f"worker input refused: {why}")
    D = int(job["D"])
    pairs = {b: [arms.play_pair(job["public"], job["descriptor"], b, d) for d in range(D)] for b in BANKS}
    sys.stdout.write(json.dumps({"token": job["descriptor"]["token"], "pairs": pairs}, separators=(",", ":")))
    sys.stdout.flush()
    return 0


# ------------------------------------------------------------------------------------------------ the launch loop
def implementation() -> dict:
    """SHA-256 of every `scripts/` module a worker can run (the resume and receipt binding): the static import
    closure of this module and `round32_p2_arms` within `scripts/`, whatever this process has imported."""
    seen, todo = set(), ["round32_p2_dispatch", "round32_p2_arms"]
    while todo:
        name = todo.pop()
        f = SCRIPTS / f"{name}.py"
        if name in seen or not f.exists():
            continue
        seen.add(name)
        for node in ast.walk(ast.parse(f.read_bytes())):
            if isinstance(node, ast.Import):
                todo += [a.name.split(".")[0] for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                todo.append(node.module.split(".")[0])
    return {f"{n}.py": hashlib.sha256((SCRIPTS / f"{n}.py").read_bytes()).hexdigest() for n in sorted(seen)}


def _jsonl(p: Path) -> list[dict]:
    return [json.loads(x) for x in p.read_text().splitlines() if x.strip()] if p.exists() else []


def _append(p: Path, row: dict) -> None:
    with open(p, "a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")


def _write(p: Path, doc) -> None:
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(doc, sort_keys=True))
    os.replace(tmp, p)


def power() -> tuple[bool, str]:
    """May workers run: on macOS `pmset -g batt` must say AC Power (an error or a stall reads as battery, fail closed);
    other hosts always run. Plan 10: the Mac on battery pauses its job."""
    if sys.platform != "darwin":
        return True, f"{sys.platform}: no battery probe"
    try:
        text = subprocess.run(["pmset", "-g", "batt"], capture_output=True, text=True, timeout=10).stdout
    except Exception as e:  # noqa: BLE001
        return False, f"pmset error {type(e).__name__}: {e}"
    return "AC Power" in text, " ".join(text.split())[:200]


class LedgerBusy(RuntimeError):
    """Another launch holds this host ledger (coordinator ruling 5)."""


_HELD: set[str] = set()                        # ledgers this process holds the lock of


@contextlib.contextmanager
def ledger_lock(ledger):
    """An exclusive `flock` on the host ledger for a whole launch (coordinator ruling 5, Sol r1 D7): a second launch on
    the same ledger raises LedgerBusy at once. Re-entrant within one process (`main` takes it before reading the
    charges, `_launch` again around the workers). The descriptor is not inherited by workers."""
    key = os.path.realpath(str(ledger))
    if key in _HELD:
        yield
        return
    fd = os.open(key, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        raise LedgerBusy(f"another launch holds the host ledger {key}") from None
    _HELD.add(key)
    try:
        yield
    finally:
        _HELD.discard(key)
        fcntl.flock(fd, fcntl.LOCK_UN)
        os.close(fd)


class _Proc:
    def __init__(self, unit: dict, argv: list[str], payload: bytes):
        self.unit, self.t0, self.paused, self.t_end = unit, time.monotonic(), 0.0, None
        self.p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  close_fds=True)
        self.box: dict = {}
        self.thread = threading.Thread(target=self._talk, args=(payload,), daemon=True)
        self.thread.start()

    def _talk(self, payload: bytes) -> None:
        try:
            self.box["out"], self.box["err"] = self.p.communicate(payload)
        except Exception as e:  # noqa: BLE001 (a killed worker's pipes)
            self.box["out"], self.box["err"] = b"", repr(e).encode()
        self.t_end = time.monotonic()          # the worker's end as the runner observes it (Sol r1 D7)

    def signal(self, sig) -> None:
        if self.p.poll() is None:
            self.p.send_signal(sig)

    def kill(self) -> None:
        if self.p.poll() is None:
            self.p.kill()
        self.p.wait()
        self.thread.join(timeout=30)
        if self.t_end is None:
            self.t_end = time.monotonic()

    def ended(self) -> float:
        return self.t_end if self.t_end is not None else time.monotonic()


def _launch(mode: str, todo: list[dict], D: int, workers: int, limit: float, roots: list[str], out: Path,
            ledger: Path, on_done) -> tuple[str, dict]:
    """Runs `todo` on up to `workers` processes until done or stopped (module docstring) and charges the launch to
    `ledger` (always, also when the dispatcher itself fails, and before any diagnostic write): wall seconds from the
    first spawn to the last worker's end, less the time paused on battery (A6 item 17). Every worker input is checked
    against the allowlist before the first spawn (ValueError). The deadline and SIGTERM are rechecked before every
    spawn, after result processing and after a power probe. Every POWER_EVERY seconds `power()` is sampled; on battery
    the workers are frozen (SIGSTOP) and nothing is dispatched until AC returns (SIGCONT). Returns (status, {unit:
    active seconds of finished units}); a worker's active seconds run to its own end and exclude paused time."""
    for u in todo:
        if why := input_failure(u.get("public"), u.get("descriptor")):
            raise ValueError(f"worker input of {u.get('unit')} refused before spawn: {why}")
    roots = _roots(roots, out, ledger)
    host, active, running, pending, spawned = socket.gethostname(), {}, [], list(todo), []
    stop = {"term": False}
    t_first, status, paused, paused_at, probed = None, "failed", 0.0, None, -math.inf

    def row(w: _Proc, st: str) -> dict:
        end = w.ended()
        r = {"unit": w.unit["unit"], "pid": w.p.pid, "host": host, "mode": mode, "status": st,
             "active_seconds": end - w.t0 - w.paused - (end - max(paused_at, w.t0) if paused_at is not None else 0.0)}
        if st == "failed":
            r["error"] = (w.box.get("err") or b"").decode(errors="replace")[-2000:]
        return r

    def halted() -> str | None:
        """The stop that applies now: SIGTERM, then the earlier of the two limits (folded into `limit`), on time not
        paused on battery (an open pause included, A6 item 17)."""
        if stop["term"]:
            return "interrupted"
        now = time.monotonic()
        if t_first is not None and now - t_first - paused - (now - paused_at if paused_at is not None else 0.0) >= limit:
            return "capped"
        return None

    with ledger_lock(ledger):
        old = signal.signal(signal.SIGTERM, lambda *_: stop.__setitem__("term", True))
        try:
            if limit <= 0:
                status = "capped"
                return status, active
            status = "complete"
            while pending or running:
                now = time.monotonic()
                if (h := halted()) is not None:
                    status = h
                    break
                if now - probed >= POWER_EVERY:
                    probed = now
                    ok, text = power()
                    now = time.monotonic()
                    if (not ok) == (paused_at is None):
                        for w in running:
                            w.signal(signal.SIGSTOP if not ok else signal.SIGCONT)
                        if not ok:
                            paused_at = now
                        else:
                            paused += now - paused_at
                            for w in running:
                                w.paused += now - max(paused_at, w.t0)
                            paused_at = None
                        _append(out / "power.jsonl", {"event": "pause" if not ok else "resume", "power": text,
                                                      "t": time.time()})
                if paused_at is not None:
                    time.sleep(0.2)
                    continue
                for w in [w for w in running if w.p.poll() is not None]:
                    running.remove(w)
                    w.thread.join()
                    try:
                        ok = w.p.returncode == 0 and on_done(w.unit, w.box.get("out") or b"")
                    except Exception as e:  # noqa: BLE001 (the dispatcher could not keep the result: a run failure)
                        ok, w.box["err"] = False, f"dispatcher: {type(e).__name__}: {e}".encode()
                    _append(out / "workers.jsonl", row(w, "ok" if ok else "failed"))
                    if not ok:
                        status = "failed"
                        break
                    active[w.unit["unit"]] = w.ended() - w.t0 - w.paused
                if status == "failed":
                    break
                while pending and len(running) < workers:
                    if (h := halted()) is not None:        # rechecked before every spawn (Sol r1 D7)
                        break
                    u = pending.pop(0)
                    payload = json.dumps({"public": u["public"], "descriptor": u["descriptor"], "D": D}).encode()
                    running.append(_Proc(u, worker_argv(roots), payload))
                    spawned.append(running[-1])
                    t_first = running[-1].t0 if t_first is None else t_first
                time.sleep(0.02)
        except BaseException:
            status = "failed"
            raise
        finally:
            for w in running:
                w.kill()
            signal.signal(signal.SIGTERM, old)
            try:
                if t_first is not None:            # the charge comes first: diagnostics may fail after it
                    end = max(w.ended() for w in spawned)
                    charge = end - t_first - paused - (max(0.0, end - paused_at) if paused_at is not None else 0.0)
                    _append(ledger, {"mode": mode, "host": host, "wall_seconds": charge, "status": status})
            finally:
                for w in running:
                    _append(out / "workers.jsonl", row(w, "killed"))
    return status, active


def _exit(out: Path, mode: str, status: str, units: list[dict], finished: set, error: str | None = None) -> int:
    _write(out / "exit.json", {"mode": mode, "status": status, "finished": sorted(finished),
                               "missing": [u["unit"] for u in units if u["ok"] and u["unit"] not in finished],
                               "refused": {u["unit"]: u["reason"] for u in units if not u["ok"]}, "error": error})
    return 0 if status == "complete" else 1


def _ordered(units: list[dict]) -> list[dict]:
    if len({u["unit"] for u in units}) != len(units):
        raise ValueError("unit names are not distinct")
    return sorted(units, key=lambda u: (u["hash"], alloc.rule_order(u["rule"])))


def _valid(raw: bytes, unit: dict, D: int) -> dict | None:
    try:
        doc = json.loads(raw)
    except ValueError:
        return None
    ok = isinstance(doc, dict) and doc.get("token") == unit["descriptor"]["token"] and \
        all(len((doc.get("pairs") or {}).get(b) or []) == D for b in BANKS)
    return doc if ok else None


# ------------------------------------------------------------------------------------------------ unit files
def unit_path(out: Path, name: str) -> Path:
    return Path(out) / "units" / f"{name}.json.gz"


def read_unit(path) -> dict:
    """One published unit file (gzipped JSON): the format `_publish` writes and resume validation reads (ruling 9)."""
    return json.loads(gzip.decompress(Path(path).read_bytes()))


def _unit_doc(unit: dict, worker: dict, D: int) -> dict:
    """The stored unit (module docstring, UNIT FILE): every pair record, traces for draws 0-3 only."""
    pairs = {}
    for b in BANKS:
        pairs[b] = []
        for i, pair in enumerate(worker["pairs"][b]):
            rec = {"bank": b, "draw": i, **{k: v for k, v in pair.items() if k != "token"}}
            if i >= SAMPLED_DRAWS:
                for side in ("control", "treatment"):
                    if isinstance(rec.get(side), dict):
                        rec[side] = {k: v for k, v in rec[side].items() if k not in ("trace", "start_hash")}
            pairs[b].append(rec)
    return {"unit": unit["unit"], "token": unit["descriptor"]["token"], "rule": unit["rule"], "copy": unit["copy"],
            "deal": unit["deal"], "hash": unit["hash"], "units": unit.get("units"), "cells": unit["descriptor"]["cells"],
            "D": D, "pairs": pairs}


def unit_problems(doc, unit: dict, D: int) -> list[str]:
    """Why a stored unit cannot be reused for `unit` at D (Sol r1 D6), empty when it can: its identity and token; both
    banks with D records, each at its bank and draw, with a pair status and both arms; every arm's results naming
    the same cells, all among the unit's target cells; traces exactly on draws 0-3."""
    if not isinstance(doc, dict):
        return ["not an object"]
    bad = [f"{k} differs" for k in ("unit", "rule", "copy", "deal", "hash", "units") if doc.get(k) != unit.get(k)]
    if doc.get("token") != unit["descriptor"]["token"] or doc.get("D") != D:
        bad.append("token or D differs")
    pairs = doc.get("pairs")
    if not isinstance(pairs, dict) or sorted(pairs) != sorted(BANKS):
        return bad + ["banks differ"]
    cells, allowed = None, set(unit["descriptor"].get("cells") or [])
    for b in BANKS:
        recs = pairs[b]
        if not isinstance(recs, list) or len(recs) != D:
            bad.append(f"bank {b}: {len(recs) if isinstance(recs, list) else 'no'} records, want {D}")
            continue
        for i, r in enumerate(recs):
            if not isinstance(r, dict) or r.get("bank") != b or r.get("draw") != i or \
                    r.get("status") not in ("ok", "unsupported"):
                bad.append(f"{b}{i}: identity or status")
                continue
            for side in ("control", "treatment"):
                arm = r.get(side)
                res = arm.get("results") if isinstance(arm, dict) else None
                if not isinstance(res, dict) or not set(res) <= allowed:
                    bad.append(f"{b}{i} {side}: results")
                    continue
                cells = set(res) if cells is None else cells
                if set(res) != cells:
                    bad.append(f"{b}{i} {side}: results name other cells")
                if (i < SAMPLED_DRAWS) != isinstance(arm.get("trace"), list):
                    bad.append(f"{b}{i} {side}: trace outside the draws 0-3 sample, or missing in it")
            if len(bad) > 8:
                return bad
    return bad


def _out_size(out: Path) -> int:
    total = 0
    for dirpath, _, files in os.walk(out):
        for f in files:
            try:
                total += os.lstat(os.path.join(dirpath, f)).st_size
            except OSError:
                pass
    return total


def _publish(path: Path, data: bytes) -> None:
    """Atomic publish: a temporary file in the same folder, flushed and synced, renamed over the name, the folder
    synced. A reader sees the whole file or none."""
    tmp = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    fd = os.open(path.parent, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


# ------------------------------------------------------------------------------------------------ the D log binding
DLOG_KEYS = ("D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers", "host",
             "remaining_cap_seconds", "cap_seconds", "receipt", "receipt_sha256", "allocation", "allocation_sha256",
             "timing_units_sha256", "units_sha256", "order", "zero_strata", "ledger", "implementation")


def runtime() -> dict:
    """The runtime a run binds (coordinator ruling 12): the jackdaw wheel identity, the Python version and the
    interpreter path. A change refuses a resume."""
    import balatro_wrappers
    return {"engine": balatro_wrappers.engine_provenance(), "python": sys.version, "executable": sys.executable}


def verify_dlog(dlog, units: list[dict], a) -> None:
    """ValueError unless the D log binds this run's inputs (Sol r1 D4; the DLOG spec of the writers test): its host
    and workers; D in 256, 128, 64, 32 and no shortfall; the hard cap; the receipt (`check_receipt`, its digest, host
    and implementation, equal to this code's); the units (digest, order and count, in dispatch order); the embedded
    allocation (digest, caps, zero-allocation strata); the ledger (path, and the current file starting with the
    recorded bytes)."""
    if not isinstance(dlog, dict) or (missing := [k for k in DLOG_KEYS if k not in dlog]):
        raise ValueError(f"D log lacks {missing if isinstance(dlog, dict) else DLOG_KEYS}: not bound to its inputs")
    impl = implementation()
    problems = [why for bad, why in (
        (dlog["host"] != socket.gethostname(), f"host {dlog['host']!r}"),
        (dlog["workers"] != a.workers, f"workers {dlog['workers']} (run {a.workers})"),
        (dlog["shortfall"] is not False or dlog["D"] not in D_CHOICES, f"D {dlog['D']}, shortfall {dlog['shortfall']}"),
        (dlog["cap_seconds"] != a.cap_seconds, f"hard cap {dlog['cap_seconds']} (run {a.cap_seconds})"),
        (not _positive(dlog["forecast_seconds"]), "forecast not finite and positive"),
        (dlog["implementation"] != impl, "implementation differs from this code")) if bad]
    r = dlog["receipt"]
    try:
        check_receipt(r, a.workers)
    except ValueError as e:
        problems.append(str(e))
    else:
        if rc.sha(r) != dlog["receipt_sha256"] or r.get("host") != dlog["host"] or r.get("implementation") != impl:
            problems.append("receipt digest, host or implementation differs")
    if rc.sha(units) != dlog["units_sha256"] or dlog["order"] != [u["unit"] for u in units] or \
            dlog["work_units"] != len(units):
        problems.append("units digest, order or count differs from the units given")
    adoc = dlog["allocation"]
    try:
        caps = adoc["log"]["caps"]
        zero = [x for x in adoc["log"]["strata"] if x["n"] == 0]
    except (KeyError, TypeError):
        caps, zero = {}, None
    if rc.sha(adoc) != dlog["allocation_sha256"] or [dlog["loss_cap"], dlog["clear_cap"]] != \
            [caps.get("loss"), caps.get("clear")] or rc.canon(zero) != rc.canon(dlog["zero_strata"]):
        problems.append("allocation digest, caps or zero-allocation strata differ")
    led, rec = Path(a.ledger), dlog["ledger"]
    try:
        data = led.read_bytes() if led.exists() else b""
        n = int(rec["bytes"])
        if rec["path"] != str(led.resolve()) or len(data) < n or hashlib.sha256(data[:n]).hexdigest() != rec["sha256"]:
            problems.append("the ledger is not the one the D log recorded")
    except (KeyError, TypeError, ValueError):
        problems.append("ledger record malformed")
    if problems:
        raise ValueError("D log refused: " + "; ".join(problems))


# ------------------------------------------------------------------------------------------------ modes
def _timing(a, units: list[dict], out: Path, roots: list[str], spent: float) -> int:
    ok = [u for u in units if u["ok"]]
    if (out / "timing_receipt.json").exists():
        return _exit(out, "timing", "refused", units, set(), "a timing receipt already exists")
    if not ok:
        return _exit(out, "timing", "shortfall", units, set())
    todo = ok[:TIMING_UNITS]
    if bad := [u["unit"] for u in todo if input_failure(u["public"], u["descriptor"])]:
        return _exit(out, "timing", "refused", units, set(), f"worker inputs outside the allowlist: {bad[:4]}")
    t0 = len(_jsonl(Path(a.ledger)))
    status, active = _launch("timing", todo, TIMING_D, a.workers, a.cap_seconds - spent, roots, out, Path(a.ledger),
                             lambda u, raw: _valid(raw, u, TIMING_D) is not None)
    charged = _jsonl(Path(a.ledger))[t0:]
    wall = float(charged[-1]["wall_seconds"]) if charged else None
    complete = status == "complete" and len(active) == len(todo)
    _write(out / "timing_receipt.json", {
        "complete": complete, "D": TIMING_D, "banks": list(BANKS), "workers": a.workers,
        "host": socket.gethostname(), "units": [u["unit"] for u in todo], "active_seconds": active,
        "sum_active_seconds": sum(active.values()), "wall_seconds": wall, "implementation": implementation()})
    return _exit(out, "timing", status, todo + [u for u in units if not u["ok"]], set(active))


def _run(a, units: list[dict], out: Path, roots: list[str], spent: float, spent_run: float) -> int:
    """Run mode: refuses (spawning nothing) a D log that does not bind its inputs, a worker input outside the
    allowlist, a binding other than OUT's, and an OUT already past the disk cap; inherits only units that validate
    under a matching prior binding; publishes each valid result atomically, unless it would pass the disk cap."""
    try:
        dlog = json.loads(Path(a.d_log).read_text())
        verify_dlog(dlog, units, a)
    except (OSError, ValueError) as e:
        return _exit(out, "run", "refused", units, set(), str(e))
    if bad := [u["unit"] for u in units if u["ok"] and input_failure(u["public"], u["descriptor"])]:
        return _exit(out, "run", "refused", units, set(), f"worker inputs outside the allowlist: {bad[:4]}")
    binding = {"implementation": implementation(), "runtime": runtime(), "units": rc.sha(units),
               "banks": list(BANKS), "d_log": dlog, "cap_seconds": a.cap_seconds}
    bpath = out / "binding.json"
    prior = bpath.exists()
    if prior and json.loads(bpath.read_text()) != json.loads(json.dumps(binding)):
        return _exit(out, "run", "refused", units, set(), "OUT holds another binding")
    cap = getattr(a, "disk_cap_bytes", DISK_CAP)
    if _out_size(out) >= cap:
        return _exit(out, "run", "refused", units, set(), f"OUT already holds {_out_size(out)} bytes, cap {cap}")
    if not prior:
        _write(bpath, binding)
    D = int(dlog["D"])
    finished = set()
    if prior:
        for u in units:
            if u["ok"] and unit_path(out, u["unit"]).exists():
                try:
                    if not unit_problems(read_unit(unit_path(out, u["unit"])), u, D):
                        finished.add(u["unit"])
                except (OSError, ValueError, EOFError):
                    pass
    errors: list[str] = []

    def done(u: dict, raw: bytes) -> bool:
        doc = _valid(raw, u, D)
        if doc is None:
            return False
        stored = _unit_doc(u, doc, D)
        if why := unit_problems(stored, u, D):
            errors.append(f"{u['unit']}: worker output {why[:2]}")
            return False
        data = gzip.compress(json.dumps(stored, sort_keys=True, separators=(",", ":")).encode(), mtime=0)
        path = unit_path(out, u["unit"])
        have = _out_size(out) - (path.stat().st_size if path.exists() else 0)
        if have + len(data) > cap:
            errors.append(f"{u['unit']}: publishing {len(data)} bytes would take OUT past the disk cap {cap}")
            return False
        _publish(path, data)
        finished.add(u["unit"])
        return True
    todo = [u for u in units if u["ok"] and u["unit"] not in finished]
    limit = min(a.cap_seconds - spent, OVERRUN * float(dlog["forecast_seconds"]) - spent_run)
    status, _ = _launch("run", todo, D, a.workers, limit, roots, out, Path(a.ledger), done) if todo else ("complete", {})
    return _exit(out, "run", status, units, finished, "; ".join(errors) or None)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("mode", choices=("timing", "run", "worker"))
    ap.add_argument("--units")
    ap.add_argument("--out")
    ap.add_argument("--ledger")
    ap.add_argument("--workers", type=int)
    ap.add_argument("--cap-seconds", type=float)
    ap.add_argument("--d-log")
    ap.add_argument("--deny", action="append", default=[])
    ap.add_argument("--disk-cap-bytes", type=int, default=DISK_CAP)
    a = ap.parse_args(argv)
    if a.mode == "worker":
        return _worker(a.deny)
    if not (a.units and a.out and a.ledger and a.workers and a.workers > 0 and a.cap_seconds is not None):
        ap.error("timing and run need --units, --out, --ledger, --workers and --cap-seconds")
    if a.mode == "run" and not a.d_log:
        ap.error("run needs --d-log")
    out = Path(a.out)
    (out / "units").mkdir(parents=True, exist_ok=True)
    units = _ordered(json.loads(Path(a.units).read_text()))
    roots = _roots(a.deny, a.units, a.d_log, a.ledger, a.out)
    try:
        with ledger_lock(a.ledger):
            ledger = _jsonl(Path(a.ledger))
            spent = sum(float(r["wall_seconds"]) for r in ledger)
            if a.mode == "timing":
                return _timing(a, units, out, roots, spent)
            return _run(a, units, out, roots, spent,
                        sum(float(r["wall_seconds"]) for r in ledger if r.get("mode") == "run"))
    except LedgerBusy as e:
        print(f"round32_p2_dispatch: refused: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
