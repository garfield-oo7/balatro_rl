"""Round 32 Phase 2 dispatcher: work units, the capture join, D, and the timing and scoring launches (plan 6.2, 6.5,
6.6, 9, 10; A3 items 1, 5; A4 items 8, 9; A6 items 2-4, 12, 15, 17, 18, 20). Build stage 2a deliverable 3.

    python scripts/round32_p2_dispatch.py {timing,run} --campaign CAMPAIGN.json --units UNITS.json --out OUT \
        --workers W --cap-seconds S [--ledger LEDGER.jsonl] [--d-log DLOG.json] [--deny ROOT ...] \
        [--disk-cap-bytes N] [--host-output DIR ...]

CAMPAIGN.json is the pinned campaign record (`round32_p2_loaders.Pins`); the launch refuses without it, on a pin that
no longer holds, or on a `--ledger` other than its pinned host ledger (`_campaign`, Sol r3 D3 and D4, coordinator
ruling 2).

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
  "active_seconds": {unit: s}, "sum_active_seconds", "wall_seconds", "implementation", "units_sha256" (the full
  manifest timed), "runtime", "charge": {"ledger": resolved path, "launch": id}} (Sol r2 D4, ruling 6).
- D LOG (`choose_D`'s keys {"D", "loss_cap", "clear_cap", "work_units", "forecast_seconds", "shortfall", "workers",
  "host", "remaining_cap_seconds", "shrink_search"}, bound by `round32_p2_dlog` to the receipt, the allocation, the
  units and the ledger: the DLOG spec of `tests/test_round32_p2_writers.py`). `_run` scores only under a D log that
  `verify_dlog` accepts.
- LEDGER.jsonl (one per host, shared by every launch): {"mode", "host", "wall_seconds", "status", "launch", "out",
  "todo_sha256", "active_sha256"[, "manifest_sha256", "settings"][, "fatal"]} per launch that spawned a worker (a timing
  launch adds its manifest digest and settings {"D", "banks", "workers"}, Sol r3 D4), charged from the first spawn to
  the last worker's end less the battery pauses inside it (A6 item 17). "out" lists the host's outputs for the
  cumulative disk cap; "fatal" records an isolation failure, which bars every later launch on that ledger (A6 item 20,
  ruling 3). Beside it, LEDGER.jsonl.outputs.jsonl (`_registry`) lists every OUT a timing or run attempt wrote to,
  spawned or not (Sol r3 storage).
- OUT: `binding.json` (run), `units/<unit>.json.gz` (UNIT FILE, run only), `workers.jsonl` ({"unit", "pid", "host",
  "mode", "active_seconds", "status"}), `timing_receipt.json` (timing), and last `exit.json` ({"mode", "status":
  complete | capped | interrupted | failed | refused | shortfall, "finished", "missing", "refused", "error"}).
- UNIT FILE (gzipped JSON, published atomically, read by `read_unit`): {"unit", "token", "rule", "copy", "deal", "hash",
  "units", "cells", "D", "pairs": {"A": [RECORD] * D, "B": [RECORD] * D}}. RECORD is the worker's PAIR without its
  token, with "bank" and "draw"; each ARM keeps every key, except that "start_hash" and "trace" are kept only for draws
  0-3 of each bank (`SAMPLED_DRAWS`, fixed in advance; the storage ruling under Sol r1's "Stored output and disk"). The
  disk cap counts the host's outputs (every ledger row's "out", the output registry, `--host-output` folders, the
  campaign's outputs and `OUT/inventory.json`) plus OUT (plan 9, Sol r2 and r3): a publish whose peak (the new file
  beside any old one, plus DISK_HEADROOM) would pass `--disk-cap-bytes` is not written, a timing or run launch does not
  start within DISK_HEADROOM of the cap, and a resume cannot raise the first launch's cap (ruling 4). `unit_problems`
  (wrapped by the portable `validate_unit`) checks every stored unit on publication and on resume (Sol r2 D6).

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
right before every process is created. A stop kills the workers in flight and leaves their units missing. A worker
that ends non-zero without being killed ends the launch "failed"; an isolation AssertionError also stops Phase 2 on that
host ledger (A6 item 20). Timing mode discards worker output (outcomes withheld).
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
DISK_HEADROOM = 16 * 1024                      # bytes kept free for a launch's diagnostics (exit, worker rows; Sol r3)
GAP, LACKS_RR78 = checker.GAP, "control lacks RR78"
GATE_VERDICTS = ("pass", "fail", "incomplete")
RECEIPT_KEYS = ("complete", "D", "banks", "workers", "host", "units", "active_seconds", "sum_active_seconds",
                "wall_seconds")
NR = {"type": "NextRound", "entity_sid": None, "target_sids": []}
HELPER_KEYS = ("type", "step", "entity_sid", "card_sids", "cards")          # the capture writer's helper shape (D1)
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
    return arms.public_in_scope(public)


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
    _require(isinstance(public, dict) and isinstance(hidden, dict), "an artifact document is not an object")
    _require([public.get("copy"), public.get("deal")] == game, "the public artifact does not name this game")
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
    keyed `copy:deal:visit:step` of this game, the row's visit and its start step, the row in phase "shop" (Stage 1's
    shop-phase identity, Sol r3 D1); its evaluations k = 0..n-1 in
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
    _require(row.get("phase") == "shop", f"the firing's decision row is in phase {row.get('phase')!r}, not the shop")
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
    sx = row.get("scripted_exclusions")
    _require(sx is None or (isinstance(sx, dict) and [sx.get(x) for x in ("rule", "firing", "k", "outcome", "next")]
                            == ["RR78", f["key"], k, e["outcome"], e["next"]]),
             "scripted exclusions are not the firing's evaluation")
    helpers = f.get("helpers")
    want = [rc.REROLL] * (n - 1) + ([rc.SELL_JOKER, rc.BUY] if trade else [])
    _require(isinstance(helpers, list) and len(helpers) == len(want), f"{len(helpers or [])} helpers, want {len(want)}")
    for i, (h, t) in enumerate(zip(helpers, want)):
        _require(isinstance(h, dict) and all(x in h for x in HELPER_KEYS), f"helper {i}: not the full helper shape")
        _require(_int(h.get("type")) and h["type"] == t, f"helper {i}: type {h.get('type')!r}")
        _require(h.get("step") == start + i, f"helper {i}: step {h.get('step')!r}, want {start + i}")
        _require(h.get("cards") is None and h.get("card_sids") is None, f"helper {i}: a card selection")
        _require(h.get("entity_sid") is None if t == rc.REROLL else _int(h.get("entity_sid")),
                 f"helper {i}: entity {h.get('entity_sid')!r}")
    legs = [None, None]
    if trade:                                          # every anchor sharing the firing binds its final trade (Sol r2 D1)
        trade_legs = [helpers[n - 1]["entity_sid"], helpers[n]["entity_sid"]]
        _require([last["eval"].get("sell_sid"), last["eval"].get("buy_sid")] == trade_legs,
                 "trade legs are not the chosen pair")
        if e["next"] == "trade":
            legs = trade_legs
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
    if why := arms.route_failure(desc, pub):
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


def _verified_firing(docs, first) -> str | None:
    """The firing key of the anchor row, read only from a row the join verifies (Sol r2 D2); None otherwise."""
    try:
        row, _, _ = _anchor(docs, first)
    except _GAPS:
        return None
    return row.get("rr_firing")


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
        out.append({"unit": f"{w['rule']}-{w['hash'][:16]}", "rule": w["rule"], "hash": w["hash"], "copy": w["copy"],
                    "deal": w["deal"], "firing": _verified_firing(docs, first) if p["reason"] != GAP else None,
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
    timing shortfall. "shrink_search" records that search, [[cap, work units], ...] from 599 down to the cap taken
    (empty at the full caps); the D log carries it so scoring admission can check that the cap is the largest that
    fits (A6, Sol r3 D5). A complete receipt needs a nonempty allocated frame (ValueError otherwise)."""
    check_receipt(receipt, workers)
    if frames is None:
        frames = alloc.load_frames()
    wall, timed = Fraction(receipt["wall_seconds"]), len(receipt["units"])
    limit = FIT * Fraction(remaining_cap)

    def forecast(D: int, n: int) -> Fraction:
        return wall * D / TIMING_D * n / timed

    search: list[list[int]] = []

    def result(D, cap, n, f) -> dict:
        return {"D": D, "loss_cap": cap, "clear_cap": cap, "work_units": n,
                "forecast_seconds": None if f is None else float(f), "shortfall": D is None,
                "workers": receipt["workers"], "host": receipt["host"], "remaining_cap_seconds": remaining_cap,
                "shrink_search": search}
    n = len(work_units(alloc.allocate(frames, alloc.CAP, alloc.CAP)))
    if n < 1:
        raise ValueError("a timing receipt needs a nonempty allocated frame: the full caps allocate no work unit")
    for D in D_CHOICES:
        if forecast(D, n) <= limit:
            return result(D, alloc.CAP, n, forecast(D, n))
    for c in range(alloc.CAP - 1, 0, -1):
        n = len(work_units(alloc.allocate(frames, c, c)))
        search.append([c, n])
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
        pm.check_public(public)
        if why := arms.route_failure(descriptor, public):
            return why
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
        self.unit, self.t0, self.t_end = unit, time.monotonic(), None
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


ISOLATION = b"isolation_state changed"        # the AssertionError text of `round32_p2_arms.play_pair`


def _isolation(w) -> str | None:
    """The isolation failure a failed worker reported (A6 item 20): its AssertionError line, else None."""
    err = (w.box.get("err") or b"") if isinstance(getattr(w, "box", None), dict) else b""
    if ISOLATION not in err or b"AssertionError" not in err:
        return None
    line = next((x for x in reversed(err.decode(errors="replace").splitlines()) if "AssertionError" in x), "")
    return "isolation failure: " + line.strip()[-300:]


def _probe() -> dict:
    """One battery probe (`power()`) on its own thread (Sol r3 D7): a blocked `pmset` never stalls the launch loop.
    Returns {"done": Event, "result": (ok, text)}; an error in the probe reads as battery (fail closed)."""
    box: dict = {"done": threading.Event(), "result": None}

    def run() -> None:
        try:
            box["result"] = power()
        except Exception as e:  # noqa: BLE001
            box["result"] = (False, f"power probe error {type(e).__name__}: {e}")
        box["done"].set()
    threading.Thread(target=run, daemon=True).start()
    return box


POLL = 0.02                                    # seconds: the launch loop's polling interval


def _launch(mode: str, todo: list[dict], D: int, workers: int, limit: float, roots: list[str], out: Path,
            ledger: Path, on_done, *, launch: str | None = None, bind: dict | None = None) -> tuple[str, dict]:
    """Runs `todo` on up to `workers` processes until done or stopped (module docstring) and charges the launch to
    `ledger` (always, also when the dispatcher itself or a teardown step fails, and before any diagnostic write): wall
    seconds from the first spawn to the last worker's end, less the battery pauses inside that interval (A6 item 17,
    Sol r2 D7). The ledger row carries the launch id `launch`, OUT (the host output inventory) and the digests of the
    unit names and of the finished units' active seconds, plus `bind` (a timing launch's manifest and settings, Sol r3
    D4); an isolation failure adds "fatal" (A6 item 20, coordinator ruling 3). Every worker input is checked
    against the allowlist before the first spawn (ValueError). The deadline and SIGTERM are rechecked at each pass,
    after a power result, and right before each process is created (after its payload and argv are built). Every
    POWER_EVERY seconds of elapsed time (`time.perf_counter`, the probe's own cadence) one `power()` probe runs on its
    own thread (`_probe`, Sol r3 D7): while it is outstanding nothing is dispatched, but the loop keeps reaping workers
    and stopping them at the deadline, waiting on the probe at most POLL seconds a pass. On battery the workers are
    frozen (SIGSTOP) and nothing is dispatched until AC returns (SIGCONT). Every failed completion is inspected, also
    when several workers end together and when a worker ended before teardown killed it, so an isolation failure is
    never hidden behind another worker's routine crash (Sol r3 isolation). Teardown kills every worker in flight even
    when one kill fails, restores the SIGTERM handler and charges the launch "failed" before re-raising. Result
    processing (`on_done`) stays on the loop thread; the deadline is rechecked after it and before every spawn. Returns
    (status, {unit: active seconds of finished units}); a worker's active seconds run from its spawn to its own end,
    less the pauses inside that interval."""
    for u in todo:
        if why := input_failure(u.get("public"), u.get("descriptor")):
            raise ValueError(f"worker input of {u.get('unit')} refused before spawn: {why}")
    roots = _roots(roots, out, ledger, _registry(ledger))
    launch = launch or secrets.token_hex(12)
    host, active, running, pending, spawned = socket.gethostname(), {}, [], list(todo), []
    stop = {"term": False}
    pauses: list[list] = []                    # battery pauses [start, end or None], on the monotonic clock
    t_first, status, probed, fatal, probing = None, "failed", -math.inf, None, None

    def paused_in(a: float, b: float) -> float:
        tot = 0.0
        for s0, s1 in pauses:
            lo, hi = max(a, s0), min(b, b if s1 is None else s1)
            tot += max(0.0, hi - lo)
        return tot

    def active_of(w) -> float:
        end = w.ended()
        return end - w.t0 - paused_in(w.t0, end)

    def row(w, st: str) -> dict:
        r = {"unit": w.unit["unit"], "pid": w.p.pid, "host": host, "mode": mode, "status": st,
             "active_seconds": active_of(w)}
        if st == "failed":
            r["error"] = (w.box.get("err") or b"").decode(errors="replace")[-2000:]
        return r

    def halted() -> str | None:
        """The stop that applies now: SIGTERM, then the earlier of the two limits (folded into `limit`), on time not
        paused on battery (an open pause included, A6 item 17)."""
        if stop["term"]:
            return "interrupted"
        if t_first is not None:
            now = time.monotonic()
            if now - t_first - paused_in(t_first, now) >= limit:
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
                if (h := halted()) is not None:
                    status = h
                    break
                waited = False
                if probing is None and time.perf_counter() - probed >= POWER_EVERY:
                    probed, probing = time.perf_counter(), _probe()
                if probing is not None:
                    waited = True                          # the wait on the probe is this pass's pause
                    if probing["done"].wait(POLL):
                        ok, text = probing["result"]
                        probing = None
                        now = time.monotonic()
                        on_battery = bool(pauses) and pauses[-1][1] is None
                        if (not ok) != on_battery:
                            for w in running:
                                w.signal(signal.SIGSTOP if not ok else signal.SIGCONT)
                            if not ok:
                                pauses.append([now, None])
                            else:
                                pauses[-1][1] = now
                            _append(out / "power.jsonl", {"event": "pause" if not ok else "resume", "power": text,
                                                          "t": time.time()})
                        if (h := halted()) is not None:    # rechecked after every power result (Sol r2 D7)
                            status = h
                            break
                if pauses and pauses[-1][1] is None:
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
                    if not ok:                             # every completion of the batch is inspected (Sol r3)
                        status = "failed"
                        fatal = fatal or (_isolation(w) if w.p.returncode != 0 else None)
                        continue
                    active[w.unit["unit"]] = active_of(w)
                if status == "failed":
                    break
                while probing is None and pending and len(running) < workers:
                    if halted() is not None:
                        break
                    u = pending[0]
                    payload = json.dumps({"public": u["public"], "descriptor": u["descriptor"], "D": D}).encode()
                    argv = worker_argv(roots)
                    if halted() is not None:                # rechecked right before process creation (Sol r2 D7)
                        break
                    pending.pop(0)
                    running.append(_Proc(u, argv, payload))
                    spawned.append(running[-1])
                    t_first = running[-1].t0 if t_first is None else t_first
                if not waited:
                    time.sleep(POLL)
        except BaseException:
            status = "failed"
            raise
        finally:
            errors = []
            for w in running:                          # every worker, even when one kill fails (Sol r2 D7)
                try:
                    w.kill()
                except Exception as e:  # noqa: BLE001
                    errors.append(e)
            try:
                signal.signal(signal.SIGTERM, old)
            except Exception as e:  # noqa: BLE001
                errors.append(e)
            if errors:
                status = "failed"
            for w in running:                          # a worker that ended failed before teardown (Sol r3 isolation)
                try:
                    fatal = fatal or _isolation(w)
                except Exception:  # noqa: BLE001
                    pass
            try:
                if t_first is not None:            # the charge comes first: diagnostics may fail after it
                    ends = []
                    for w in spawned:
                        try:
                            ends.append(w.ended())
                        except Exception:  # noqa: BLE001
                            ends.append(time.monotonic())
                    end = max(ends)
                    r = {"mode": mode, "host": host, "wall_seconds": end - t_first - paused_in(t_first, end),
                         "status": status, "launch": launch, "out": os.path.realpath(str(out)),
                         "todo_sha256": rc.sha([u["unit"] for u in todo]), "active_sha256": rc.sha(active),
                         **(bind or {})}
                    if fatal:
                        r["fatal"] = fatal
                    _append(ledger, r)
            finally:
                for w in running:
                    try:
                        _append(out / "workers.jsonl", row(w, "killed"))
                    except Exception:  # noqa: BLE001
                        pass
            if errors:
                raise errors[0]
    return status, active


def _fatal(rows: list[dict]) -> str | None:
    """The isolation failure recorded on a host ledger, if any: it stops Phase 2 on that host (A6 item 20,
    coordinator ruling 3)."""
    return next((r["fatal"] for r in rows if isinstance(r, dict) and r.get("fatal")), None)


def _registry(ledger) -> Path:
    """The host output registry beside the host ledger: one row {"out"} for every OUT a timing or run attempt on that
    ledger wrote to, whether or not it spawned a worker (Sol r3 storage: an attempt's exit artifact stays counted)."""
    p = Path(ledger)
    return p.with_name(p.name + ".outputs.jsonl")


def _register(a, out: Path) -> None:
    """Records OUT in the host output registry before the attempt writes anything to it."""
    here, reg = os.path.realpath(str(out)), _registry(a.ledger)
    if here not in _outputs(_jsonl(reg)):
        _append(reg, {"out": here})


def _outputs(rows: list[dict]) -> list[str]:
    """Every output folder the host ledger's launches wrote (the host output inventory, plan 9)."""
    return list(dict.fromkeys(r["out"] for r in rows if isinstance(r, dict) and isinstance(r.get("out"), str)))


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


OUTCOMES = ("cleared", "not_cleared", "unsupported")
TRACE_KEYS = ("start_hash", "trace")


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _arm_problems(arm, cells: list, sampled: bool) -> list[str]:
    """Why one stored ARM is incomplete for the readout (Sol r2 D6), empty when it is complete: results naming exactly
    the requested cells, each {"outcome" in OUTCOMES, "reason" str or None, "save" bool}, a save only on a cleared
    cell; the five flags as booleans, "refused_recorded" exactly "refused_rr78" or "refused_first_action" (Sol r3 D6);
    exit cash (integer or None), hand decisions (integer >= 0) and adapter use (boolean); the start hash and trace
    exactly on the sampled draws."""
    if not isinstance(arm, dict):
        return ["not an object"]
    out = []
    res = arm.get("results")
    if not isinstance(res, dict) or sorted(res) != sorted(cells):
        out.append("results do not name exactly the requested cells")
    else:
        for c, v in res.items():
            if not isinstance(v, dict) or v.get("outcome") not in OUTCOMES or "reason" not in v or \
                    not (v["reason"] is None or isinstance(v["reason"], str)) or not isinstance(v.get("save"), bool):
                out.append(f"cell {c}: outcome, reason or save record")
            elif v["save"] and v["outcome"] != "cleared":
                out.append(f"cell {c}: a save on a cell that was not cleared")
    flags = arm.get("flags")
    if not isinstance(flags, dict) or sorted(flags) != sorted(arms.FLAG_KEYS) or \
            not all(isinstance(flags[k], bool) for k in arms.FLAG_KEYS):
        out.append("flags")
    elif flags["refused_recorded"] != (flags["refused_rr78"] or flags["refused_first_action"]):
        out.append("refused_recorded is not refused_rr78 or refused_first_action")
    if "exit_cash" not in arm or not (arm["exit_cash"] is None or _int(arm["exit_cash"])):
        out.append("exit cash")
    if not _int(arm.get("hand_decisions")) or arm["hand_decisions"] < 0:
        out.append("hand decisions")
    if not isinstance(arm.get("adapter_rr78"), bool):
        out.append("adapter use")
    if sampled != isinstance(arm.get("trace"), list) or sampled != ("start_hash" in arm) or \
            (sampled and not (arm["start_hash"] is None or isinstance(arm["start_hash"], str))):
        out.append("trace outside the draws 0-3 sample, or missing in it")
    return out


def unit_problems(doc, unit: dict, D: int) -> list[str]:
    """Why a stored unit cannot be reused for `unit` at D (Sol r1 and r2 D6), empty when it can: its identity, token,
    D and requested cells; both banks with exactly D records, each at its bank and draw; per record a pair status, a
    reason (a string for an unsupported pair, None for an ok one) and a cash difference (a finite number for an ok
    pair, None for an unsupported one); and both arms complete (`_arm_problems`) for exactly the unit's requested cells.
    Applied on publication and on resume."""
    if not isinstance(doc, dict):
        return ["not an object"]
    bad = [f"{k} differs" for k in ("unit", "rule", "copy", "deal", "hash", "units") if doc.get(k) != unit.get(k)]
    if doc.get("token") != unit["descriptor"]["token"] or doc.get("D") != D:
        bad.append("token or D differs")
    cells = list(unit["descriptor"].get("cells") or [])
    if doc.get("cells") != cells or not cells:
        bad.append("requested cells differ")
    pairs = doc.get("pairs")
    if not isinstance(pairs, dict) or sorted(pairs) != sorted(BANKS):
        return bad + ["banks differ"]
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
            ok = r["status"] == "ok"
            if "reason" not in r or (r["reason"] is None) != ok or not (r["reason"] is None or isinstance(r["reason"], str)):
                bad.append(f"{b}{i}: pair reason")
            if "cash_diff" not in r or (ok and not (_num(r["cash_diff"]) and math.isfinite(r["cash_diff"]))) or \
                    (not ok and r["cash_diff"] is not None):
                bad.append(f"{b}{i}: pair cash difference")
            for side in ("control", "treatment"):
                bad += [f"{b}{i} {side}: {why}" for why in _arm_problems(r.get(side), cells, i < SAMPLED_DRAWS)]
            if len(bad) > 8:
                return bad
    return bad


def validate_unit(doc, bound) -> None:
    """The portable unit validator (stage 2b): ValueError on any D6 violation of the stored unit `doc` against
    `bound` = {"unit": its UNITS row, "D": the bound D}. Pure: reads no file, host or source tree."""
    if not isinstance(bound, dict) or not isinstance(bound.get("unit"), dict) or not _int(bound.get("D")):
        raise ValueError("validate_unit needs bound = {'unit': UNITS row, 'D': int}")
    if why := unit_problems(doc, bound["unit"], bound["D"]):
        raise ValueError("unit refused: " + "; ".join(why[:8]))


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


DLOG_BINDING_KEYS = ("charge", "full_work_units")   # D4 provenance, required by `write_dlog` and `verify_dlog` only
RECEIPT_BINDING_KEYS = ("units_sha256", "runtime", "charge")


def charge_failure(receipt: dict, rows: list[dict]) -> tuple[str | None, int | None]:
    """(why the receipt's timing charge is not on `rows`, the charge row's index): the receipt names one completed
    timing launch (`charge` = {"ledger", "launch"}) and exactly one ledger row carries that launch id, in timing mode,
    complete, on the receipt's host, charging the receipt's wall seconds and active seconds for the receipt's timed
    units (Sol r2 D4)."""
    ch = receipt.get("charge") if isinstance(receipt, dict) else None
    if not isinstance(ch, dict) or not isinstance(ch.get("launch"), str) or not ch["launch"]:
        return "the receipt names no timing launch charge", None
    hits = [i for i, r in enumerate(rows) if isinstance(r, dict) and r.get("launch") == ch["launch"]]
    if len(hits) != 1:
        return f"{len(hits)} ledger rows carry the receipt's launch charge", None
    r = rows[hits[0]]
    if [r.get("mode"), r.get("status"), r.get("host")] != ["timing", "complete", receipt.get("host")] or \
            r.get("wall_seconds") != receipt.get("wall_seconds") or r.get("todo_sha256") != rc.sha(receipt.get("units")) \
            or r.get("active_sha256") != rc.sha(receipt.get("active_seconds")):
        return "the ledger's charge row is not this receipt's completed timing launch", hits[0]
    return None, hits[0]


def charge_settings(receipt: dict) -> dict:
    """The timing execution settings a timing launch's ledger row binds (Sol r3 D4): D, banks and worker count."""
    return {"D": receipt.get("D"), "banks": list(receipt.get("banks") or []), "workers": receipt.get("workers")}


def binding_failure(receipt: dict, row) -> str | None:
    """Why a host ledger's charge row does not bind the receipt's timed manifest and execution settings (Sol r3 D4),
    or None: the row's "manifest_sha256" is the receipt's `units_sha256` and its "settings" are `charge_settings`.
    Checked where the real ledger is read (`round32_p2_dlog.write_dlog`, `verify_dlog`)."""
    if not isinstance(row, dict) or row.get("manifest_sha256") != receipt.get("units_sha256") or \
            row.get("settings") != charge_settings(receipt):
        return "the ledger's charge row did not time this receipt's manifest and settings"
    return None


def dlog_failures(receipt, dlog: dict) -> list[str]:
    """The offline checks of a D log against its embedded receipt (Sol r2 D4, coordinator ruling 2; pure: no file,
    host, source tree or ledger is read): the receipt is complete for the D log's workers, hashes to its digest, names
    the D log's host and a non-empty implementation equal to the D log's; the remaining cap is the hard cap less the
    recorded ledger charges; the forecast is the cancelled formula of the receipt's wall seconds, D and the work-unit
    count, and fits 0.8 x the remaining cap; at the full caps no larger D fits, and a shrink is D = 32 at one equal cap
    below 600 whose full-cap forecast at D = 32 does not fit; and, for every embedded receipt, its D4 provenance
    (`_provenance_failures`)."""
    if not isinstance(dlog, dict):
        return ["the D log is not an object"]
    out = []
    try:
        check_receipt(receipt, dlog.get("workers"))
    except ValueError as e:
        return [str(e)]
    impl = receipt.get("implementation")
    if rc.sha(receipt) != dlog.get("receipt_sha256"):
        out.append("receipt digest differs")
    if receipt.get("host") != dlog.get("host"):
        out.append("receipt host differs from the D log's")
    if not isinstance(impl, dict) or not impl or impl != dlog.get("implementation"):
        out.append("receipt implementation is empty or differs from the D log's")
    out += _provenance_failures(receipt, dlog)
    if dlog.get("shortfall") is not False:
        return out
    try:
        cap, rem = dlog["cap_seconds"], dlog["remaining_cap_seconds"]
        charged = dlog["ledger"]["charged_seconds"]
        D, n, f = dlog["D"], dlog["work_units"], dlog["forecast_seconds"]
        loss, clear = dlog["loss_cap"], dlog["clear_cap"]
        if not (_num(cap) and _num(rem) and _num(charged) and _num(f) and _int(n) and n >= 1 and D in D_CHOICES):
            raise TypeError
    except (KeyError, TypeError):
        return out + ["D log arithmetic fields malformed"]
    if rem != cap - charged:
        out.append("remaining cap is not the hard cap less the recorded ledger charges")
    wall, timed, limit = Fraction(receipt["wall_seconds"]), len(receipt["units"]), FIT * Fraction(rem)

    def forecast(d: int, k: int) -> Fraction:
        return wall * d / TIMING_D * k / timed
    if f != float(forecast(D, n)):
        out.append("forecast is not the receipt's cancelled forecast at D and the work-unit count")
    if forecast(D, n) > limit:
        out.append("forecast does not fit 0.8 x the remaining cap")
    if [loss, clear] == [alloc.CAP, alloc.CAP]:
        if any(forecast(d, n) <= limit for d in D_CHOICES if d > D):
            out.append(f"D {D} is not the largest D whose forecast fits")
    else:
        full = dlog.get("full_work_units")
        if D != TIMING_D or loss != clear or not (_int(loss) and 1 <= loss < alloc.CAP):
            out.append("a shrink is not D 32 at one equal cap below 600")
        elif _int(full) and forecast(TIMING_D, full) <= limit:
            out.append("a shrink while the full caps fit at D 32")
    return out


def _provenance_failures(receipt: dict, dlog: dict) -> list[str]:
    """The D4 provenance every embedded receipt carries, a shortfall's included (Sol r3 D4 call 6, coordinator rulings
    3 and 4; pure): the production receipt fields (`RECEIPT_BINDING_KEYS`); the full-cap evidence the timed manifest;
    the D log's charge row the receipt's completed timing launch (`charge_failure`); and that row inside the recorded
    ledger snapshot: its index below the recorded row count and its seconds at most the recorded charged seconds."""
    if missing := [k for k in RECEIPT_BINDING_KEYS if k not in receipt]:
        return [f"the receipt lacks its D4 provenance {missing}"]
    out = []
    if receipt.get("units_sha256") != dlog.get("timing_units_sha256"):
        out.append("the full-cap evidence is not the timed manifest")
    ch, led = dlog.get("charge"), dlog.get("ledger")
    if not isinstance(ch, dict) or not _int(ch.get("index")) or ch["index"] < 0:
        return out + ["the D log carries no charge row: the receipt's D4 provenance is incomplete"]
    why, _ = charge_failure(receipt, [None] * ch["index"] + [ch.get("row")])
    if why:
        return out + [why]
    rows, charged = (led.get("rows"), led.get("charged_seconds")) if isinstance(led, dict) else (None, None)
    if not (_int(rows) and _num(charged)):
        out.append("the D log records no ledger snapshot for its charge row")
    elif ch["index"] >= rows or float(ch["row"]["wall_seconds"]) > charged:
        out.append("the charge row is not inside the recorded ledger snapshot (row or charged seconds)")
    return out


def _alloc_work_units(adoc) -> list[tuple]:
    """The work units of an embedded allocation, from its selected unit keys (the weights' keys, A4 item 5)."""
    groups: dict = {}
    for k in adoc["weights"]:
        parts = k.split(":")
        groups.setdefault((parts[1], int(parts[2]), int(parts[3])), []).append(k)
    return sorted(((min(hashlib.sha256(k.encode("ascii")).hexdigest() for k in ks), alloc.rule_order(r), r, c, d,
                    sorted(ks)) for (r, c, d), ks in groups.items()))


def _scoring_failures(dlog: dict, units: list[dict]) -> list[str]:
    """The scoring inputs against the timing evidence (Sol r3 D4 and D5). At the full caps the scoring manifest is the
    timed manifest and the receipt's units are its first 20 passing units in order. On a shrink the D log's
    "shrink_search" (`choose_D`'s record) runs from cap 599 down to the D log's cap, one entry per cap, ends at the
    scoring work-unit count, and no higher cap allocates a work unit whose D = 32 forecast fits 0.8 x the remaining
    cap: the cap is the largest that fits (A6)."""
    r, out = dlog["receipt"], []
    loss = dlog["loss_cap"]
    if [loss, dlog["clear_cap"]] == [alloc.CAP, alloc.CAP]:
        if dlog["units_sha256"] != dlog["timing_units_sha256"]:
            out.append("the scoring manifest is not the timed full-cap manifest")
        if r["units"] != [u["unit"] for u in units if u.get("ok")][:TIMING_UNITS]:
            out.append("the receipt's units are not the first passing units of the scoring manifest")
        return out
    wall, timed = Fraction(r["wall_seconds"]), len(r["units"])
    limit = FIT * Fraction(dlog["remaining_cap_seconds"])
    search = dlog.get("shrink_search")
    want = list(range(alloc.CAP - 1, loss - 1, -1)) if _int(loss) else None
    ok = want is not None and isinstance(search, list) and \
        all(isinstance(x, list) and len(x) == 2 and all(_int(v) for v in x) for x in search) and \
        [x[0] for x in search] == want and search[-1][1] == dlog["work_units"] and \
        all(n < 1 or wall * n / timed > limit for _, n in search[:-1])    # the D = 32 forecast
    if not ok:
        out.append(f"the shrink cap {loss} is not shown to be the largest cap that fits (A6; shrink search)")
    return out


def verify_dlog(dlog, units: list[dict], a) -> None:
    """ValueError unless the D log binds this run's inputs (Sol r1 and r2 D4; the DLOG spec of the writers test): its
    host and workers; D in 256, 128, 64, 32 and no shortfall; the hard cap; the receipt and the arithmetic
    (`dlog_failures`), with the receipt's D4 provenance required and its runtime equal to this one's; the units
    (digest, order and count, in dispatch order) and the embedded allocation's own work units equal to them; the
    allocation (digest, caps, zero-allocation strata); the scoring inputs against the timing evidence
    (`_scoring_failures`: the timed manifest at the full caps, the largest fitting cap on a shrink); the one pinned host
    ledger (the receipt's, the D log's, and the run's path; ruling 6), whose current bytes start with the recorded
    bytes, whose recorded rows and charged seconds are those bytes', and whose recorded charge row is the receipt's and
    binds the receipt's timed manifest and settings (`binding_failure`, Sol r3 D4)."""
    if not isinstance(dlog, dict) or (missing := [k for k in DLOG_KEYS + DLOG_BINDING_KEYS if k not in dlog]):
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
    problems += dlog_failures(r, dlog)
    if not problems and r["runtime"] != runtime():
        problems.append("the receipt was timed under another runtime")
    if rc.sha(units) != dlog["units_sha256"] or dlog["order"] != [u["unit"] for u in units] or \
            dlog["work_units"] != len(units):
        problems.append("units digest, order or count differs from the units given")
    if not problems:
        problems += _scoring_failures(dlog, units)
    adoc = dlog["allocation"]
    try:
        caps = adoc["log"]["caps"]
        zero = [x for x in adoc["log"]["strata"] if x["n"] == 0]
        derived = _alloc_work_units(adoc)
    except (KeyError, TypeError, AttributeError, IndexError, ValueError):
        caps, zero, derived = {}, None, None
    if rc.sha(adoc) != dlog["allocation_sha256"] or [dlog["loss_cap"], dlog["clear_cap"]] != \
            [caps.get("loss"), caps.get("clear")] or rc.canon(zero) != rc.canon(dlog["zero_strata"]):
        problems.append("allocation digest, caps or zero-allocation strata differ")
    try:
        mine = sorted((u["hash"], alloc.rule_order(u["rule"]), u["rule"], int(u["copy"]), int(u["deal"]),
                       sorted(u["units"])) for u in units)
    except (KeyError, TypeError, ValueError, AttributeError):
        mine = None
    if derived is None or mine != derived:
        problems.append("the embedded allocation's work units are not the units given")
    led, rec = Path(a.ledger), dlog["ledger"]
    pinned = os.path.realpath(str(led))
    try:
        data = led.read_bytes() if led.exists() else b""
        n = int(rec["bytes"])
        if rec["path"] != pinned or ((r.get("charge") or {}).get("ledger") if isinstance(r, dict) else None) != pinned \
                or len(data) < n or hashlib.sha256(data[:n]).hexdigest() != rec["sha256"]:
            problems.append("the ledger is not the one pinned host ledger the D log recorded")
        else:
            rows = [json.loads(x) for x in data[:n].decode().splitlines() if x.strip()]
            ch = dlog["charge"]
            if len(rows) != rec["rows"] or sum(float(x["wall_seconds"]) for x in rows) != rec["charged_seconds"]:
                problems.append("the recorded ledger rows or charged seconds are not the ledger's")
            elif not isinstance(ch, dict) or not _int(ch.get("index")) or not 0 <= ch["index"] < len(rows) or \
                    rows[ch["index"]] != ch.get("row") or charge_failure(r, rows) != (None, ch["index"]):
                problems.append("the receipt's timing charge is not on the recorded ledger")
            elif why := binding_failure(r, rows[ch["index"]]):
                problems.append(why)
    except (KeyError, TypeError, ValueError, AttributeError):
        problems.append("ledger record malformed")
    if problems:
        raise ValueError("D log refused: " + "; ".join(problems))


# ------------------------------------------------------------------------------------------------ modes
def _stopped(a, mode: str, units: list[dict], out: Path) -> int | None:
    """The exit of a launch refused because an isolation failure stopped Phase 2 on this host ledger (A6 item 20,
    coordinator ruling 3: every further launch on that ledger, in any OUT), else None."""
    if fatal := _fatal(_jsonl(Path(a.ledger))):
        return _exit(out, mode, "refused", units, set(), f"Phase 2 stopped on this host ledger: {fatal}")
    return None


def _timing(a, units: list[dict], out: Path, roots: list[str], spent: float) -> int:
    """Timing mode (A6 item 18): the first 20 passing units at D = 32, both banks. The receipt binds the full-cap
    manifest it was given (its digest), the runtime, and its completed launch charge on the one host ledger (the
    ledger's resolved path and the launch id the ledger row carries; Sol r2 D4, ruling 6); the ledger row binds the
    manifest digest and the timing settings (Sol r3 D4). A unit counts as timed only when its output is a complete
    stored unit (Sol r3 D6). Like scoring, timing registers OUT in the host output registry and does not start when
    the host outputs and OUT, plus DISK_HEADROOM, reach the disk cap (Sol r3 storage)."""
    _register(a, out)
    if (code := _stopped(a, "timing", units, out)) is not None:
        return code
    ok = [u for u in units if u["ok"]]
    if (out / "timing_receipt.json").exists():
        return _exit(out, "timing", "refused", units, set(), "a timing receipt already exists")
    cap = getattr(a, "disk_cap_bytes", DISK_CAP)
    _, other_bytes = _inventory(a, out)
    if other_bytes + _out_size(out) + DISK_HEADROOM >= cap:          # the same cumulative cap as scoring (Sol r3)
        return _exit(out, "timing", "refused", units, set(), f"the host outputs hold {other_bytes + _out_size(out)} "
                                                             f"bytes, cap {cap} less {DISK_HEADROOM} bytes of headroom")
    if not ok:
        return _exit(out, "timing", "shortfall", units, set())
    todo = ok[:TIMING_UNITS]
    if bad := [u["unit"] for u in todo if input_failure(u["public"], u["descriptor"])]:
        return _exit(out, "timing", "refused", units, set(), f"worker inputs outside the allowlist: {bad[:4]}")
    launch = secrets.token_hex(12)
    def done(u: dict, raw: bytes) -> bool:
        """A timing unit counts only when its output is a complete stored unit (the D6 draw schema, Sol r3 D6); its
        outcomes are then discarded (A6 item 18: outcomes withheld)."""
        doc = _valid(raw, u, TIMING_D)
        return doc is not None and not unit_problems(_unit_doc(u, doc, TIMING_D), u, TIMING_D)
    manifest = rc.sha(units)
    status, active = _launch("timing", todo, TIMING_D, a.workers, a.cap_seconds - spent, roots, out, Path(a.ledger),
                             done, launch=launch,
                             bind={"manifest_sha256": manifest, "settings": {"D": TIMING_D, "banks": list(BANKS),
                                                                             "workers": a.workers}})
    charged = [r for r in _jsonl(Path(a.ledger)) if r.get("launch") == launch]
    wall = float(charged[-1]["wall_seconds"]) if charged else None
    complete = status == "complete" and len(active) == len(todo)
    _write(out / "timing_receipt.json", {
        "complete": complete, "D": TIMING_D, "banks": list(BANKS), "workers": a.workers,
        "host": socket.gethostname(), "units": [u["unit"] for u in todo], "active_seconds": active,
        "sum_active_seconds": sum(active.values()), "wall_seconds": wall, "implementation": implementation(),
        "units_sha256": manifest, "runtime": runtime(),
        "charge": {"ledger": os.path.realpath(str(a.ledger)), "launch": launch}})
    return _exit(out, "timing", status, todo + [u for u in units if not u["ok"]], set(active),
                 _fatal(charged))


def _inventory(a, out: Path) -> tuple[list[str], int]:
    """The host output inventory other than OUT (plan 9's cumulative cap, Sol r2 "Cumulative disk cap"): every output
    folder the host ledger's launches wrote, every OUT an attempt on that ledger registered (`_registry`, spawned or
    not; Sol r3), every `--host-output` folder (Phase 1 outputs, and the campaign's outputs through `main`), and every
    folder an earlier attempt on OUT recorded (`OUT/inventory.json`, kept through resume); with their bytes now."""
    here = os.path.realpath(str(out))
    listed = list(getattr(a, "host_output", None) or [])
    try:
        listed += json.loads((out / "inventory.json").read_text())["outputs"]
    except (OSError, ValueError, KeyError, TypeError):
        pass
    outs = [o for o in dict.fromkeys([*_outputs(_jsonl(Path(a.ledger))), *_outputs(_jsonl(_registry(a.ledger))),
                                      *map(lambda x: os.path.realpath(str(x)), listed)]) if o != here]
    return outs, sum(_out_size(Path(o)) for o in outs if os.path.isdir(o))


def _run(a, units: list[dict], out: Path, roots: list[str], spent: float, spent_run: float) -> int:
    """Run mode: refuses (spawning nothing) after an isolation failure on the host ledger, a D log that does not bind
    its inputs ("capped" instead when the hard cap is already spent), a worker input outside the allowlist, a binding
    other than OUT's (a raised disk cap included: the cap is held at the first launch's value, ruling 4), and a host
    output inventory already at the disk cap less DISK_HEADROOM; inherits only units that validate under a matching
    prior binding; publishes each valid result atomically, unless the publish peak (the host inventory now, the new
    file beside any old one, and DISK_HEADROOM) would pass the disk cap (Sol r3 storage)."""
    _register(a, out)
    if (code := _stopped(a, "run", units, out)) is not None:
        return code
    try:
        dlog = json.loads(Path(a.d_log).read_text())
        verify_dlog(dlog, units, a)
    except (OSError, ValueError) as e:
        if a.cap_seconds - spent <= 0:
            return _exit(out, "run", "capped", units, set(), "the hard cap is spent")
        return _exit(out, "run", "refused", units, set(), str(e))
    if bad := [u["unit"] for u in units if u["ok"] and input_failure(u["public"], u["descriptor"])]:
        return _exit(out, "run", "refused", units, set(), f"worker inputs outside the allowlist: {bad[:4]}")
    cap = getattr(a, "disk_cap_bytes", DISK_CAP)
    binding = {"implementation": implementation(), "runtime": runtime(), "units": rc.sha(units),
               "banks": list(BANKS), "d_log": dlog, "cap_seconds": a.cap_seconds}
    bpath = out / "binding.json"
    prior = bpath.exists()
    if prior:
        held = json.loads(bpath.read_text())
        first_cap = held.pop("disk_cap_bytes", cap)
        if held != json.loads(json.dumps(binding)):
            return _exit(out, "run", "refused", units, set(), "OUT holds another binding")
        if cap > first_cap:
            return _exit(out, "run", "refused", units, set(), f"disk cap {cap} raised above the first launch's "
                                                                f"{first_cap}")
    others, other_bytes = _inventory(a, out)
    if other_bytes + _out_size(out) + DISK_HEADROOM >= cap:
        return _exit(out, "run", "refused", units, set(), f"the host outputs hold {other_bytes + _out_size(out)} "
                                                          f"bytes, cap {cap} less {DISK_HEADROOM} bytes of headroom")
    if not prior:
        _write(bpath, dict(binding, disk_cap_bytes=cap))
    _write(out / "inventory.json", {"outputs": others})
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
        # The publish peak: the new file is written beside the old one before it replaces it (Sol r3 storage).
        if other_bytes + _out_size(out) + len(data) + DISK_HEADROOM > cap:
            errors.append(f"{u['unit']}: publishing {len(data)} bytes would take the host outputs past the disk cap "
                          f"{cap}")
            return False
        _publish(path, data)
        finished.add(u["unit"])
        return True
    todo = [u for u in units if u["ok"] and u["unit"] not in finished]
    limit = min(a.cap_seconds - spent, OVERRUN * float(dlog["forecast_seconds"]) - spent_run)
    status, _ = _launch("run", todo, D, a.workers, limit, roots, out, Path(a.ledger), done) if todo else ("complete", {})
    if fatal := _fatal(_jsonl(Path(a.ledger))):
        errors.insert(0, f"Phase 2 stopped: {fatal}")
    return _exit(out, "run", status, units, finished, "; ".join(errors) or None)


def _campaign(a) -> tuple[object, list[str]]:
    """The launch boundary's pinned inputs (Sol r3 D3 and D4, coordinator ruling 2), checked before anything is
    written under OUT: `--campaign` names the pinned campaign record that `round32_p2_loaders.Pins` reads, and every
    pin in it must hold. From it come the one host ledger (`--ledger`, when given, must resolve to it: a copy
    elsewhere is refused, ruling 6), the worker deny roots (`Pins.deny_roots`: every pinned file, capture part,
    the ledger and output folder) and the campaign's outputs, counted against the disk cap with `--host-output`.
    Sets `a.ledger` and `a.host_output`; returns (pins, deny roots). ValueError (or OSError) refuses the launch."""
    import round32_p2_loaders as loaders
    record = json.loads(Path(a.campaign).read_text())
    pins = loaders.Pins(record)
    if a.ledger and os.path.realpath(str(a.ledger)) != str(pins.ledger):
        raise ValueError(f"the ledger {a.ledger} is not the campaign's pinned host ledger {pins.ledger}")
    a.ledger = str(pins.ledger)
    a.host_output = [*(a.host_output or []), *record["outputs"]]
    return pins, pins.deny_roots()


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
    ap.add_argument("--host-output", action="append", default=[],
                    help="a prior output folder on this host counted against the disk cap (Phase 1 outputs)")
    ap.add_argument("--campaign", help="the pinned campaign record (`round32_p2_loaders.Pins`); timing and run need it")
    a = ap.parse_args(argv)
    if a.mode == "worker":
        return _worker(a.deny)
    if not (a.units and a.out and a.campaign and a.workers and a.workers > 0 and a.cap_seconds is not None):
        ap.error("timing and run need --units, --out, --campaign, --workers and --cap-seconds")
    if a.mode == "run" and not a.d_log:
        ap.error("run needs --d-log")
    try:
        pins, deny_roots = _campaign(a)
    except (OSError, ValueError) as e:
        print(f"round32_p2_dispatch: refused: {e}", file=sys.stderr)
        return 2
    out = Path(a.out)
    (out / "units").mkdir(parents=True, exist_ok=True)
    units = _ordered(json.loads(Path(a.units).read_text()))
    roots = _roots([*a.deny, *deny_roots], a.units, a.d_log, a.ledger, a.out, _registry(a.ledger))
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
