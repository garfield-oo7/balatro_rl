"""Round 32 Phase 2 stage 1, code review r2 (Sol): acceptance tests for the gate items G1, G2, G3, G4, G5, G6a, G6b
and G6c of `notes/decisions/advisor/round32_p2s1_code_review_sol_r2.md` (and the CHANGE rulings on calls 7 and 11).

These tests are the bar for the r2 gate fix. They were written before the fix and shown red at the r1-fix code
(17178e0a1; HEAD 39fd0ad41 adds notes only). The fix child makes them pass without editing an assertion; Sol's r2
probe script (`round32/facts/p2s1_cr_sol2/probe.py`) is rerun unchanged as the second half of acceptance. As in r1,
each test encodes its item's property as a family built by construction, each Sol probe case is one member, positive
members (what the property must still accept) sit in the same family, and each test fails once with a message that
starts with its item.

Data (A3 v3 item 1 firewall, A5 Freeze reading 4): Round 24 development states, synthetic records and synthetic
dispatcher-OUT layouts in temporary folders, and shared clones of this repository at HEAD. Opening any path under
`runs/round32_phase1/phase1_mac` raises during every test. Helpers come from `tests/test_round32_p2_stage1_r1.py`
(and through it `tests/test_round32_p2_stage1.py`), imported by alias.

Interfaces bound here (names the frozen tests and Sol's probes already pin are kept: `run(*, verdict, capture,
replay_list, campaign_log)`, `compute(capture, rows)`, `_check1`, `_check2`, `compare_check1`, `compare_evaluation`,
`fresh_set(...)["incomplete"]`, `verdict["fresh_set"]["incomplete"]`, `GateRefused`, `gate.ROOT`, the
`gate_retry` row; `capture` is the production OUT's `capture/` folder and `Path(capture).parent` the OUT):

J1 (G1) Check 1 (`compare_check1`) and Check 2 (`compare_evaluation`) compare each resolved helper's full shape: a
   Reroll, SellCard or BuyCard helper carries no card selection (`cards` and `card_sids` present and None), a Reroll
   no entity, a sale or buy its entity. Wrapper metadata (`index`, `trace_index`, `step`) stays diagnostic.
J2 (G2) `_check2` returns "ambiguous" when the referenced public or hidden record's full key appears more than once
   in its artifact document (fixed and fresh comparisons alike). Uniqueness is by the decision's full key and is
   checked before the index binding.
J3 (G3) Before projection and ranking, each accepted game's records document is joined to its acceptance key: a
   document of a non-excluded accepted game whose copy, deal or firing keys name another game (or are missing) leaves
   the fresh population incomplete (`verdict["fresh_set"]["incomplete"]` truthy, the verdict not passing).
J4 (G4) Selection evidence is complete before an evaluation counts as nonqualifying: an evaluation whose archived pair
   count (`evals[k]["pairs"]`) disagrees with its r_pairs rows, or whose rows are missing or misattributed, leaves the
   population incomplete (`fresh_set` raises ValueError or GateRefused, or returns `incomplete` truthy).
J5 (G5) The verified-import launch path is the CLI, `python scripts/round32_replay_gate.py --verdict V --capture C
   --campaign-log L`, run from a checkout: no bytecode other than that compiled from the verified source placement is
   executed (a stale unchecked-hash `.pyc` beside any loaded `scripts/` module never runs). In a process that imported
   the gate otherwise (Sol's driver), `run` refuses before `compute` if the loaded code of any module in
   `implementation_files()` is not the code of its verified source. This includes the gate module itself: a stale
   gate built from the fixed source still carries that check, so the driver member for `round32_replay_gate` is
   satisfiable.
J6a (G6a) The freeze owns the claim: the claim's location is a function of the freeze (gate_head, map_sha256) and the
   verified OUT only. It does not move with the campaign log's path, name or folder, nor with the verdict path, and
   removing the log's folder or the verdict's folder after an attempt does not free it. (Where it lives is the fix's
   choice; a registered production location keyed by the freeze is one. A test scope here is one synthetic OUT.)
J6b (G6b) `gate.input_snapshot(capture) -> str` is the digest of the verified acceptance input snapshot of the OUT:
   the accepted membership and every receipt-bound part (line, capture parts and their bound absences, coverage
   receipt). It raises GateRefused or ValueError for an OUT that fails verification, and does not change for files
   outside the acceptance receipts. An attempt holds the claim exclusively through computation and publication; the
   one retry is admitted only after attempt 1 has ended (returned, raised, or its process died) without a verdict, and
   only when the input snapshot, head, map, list and paths are attempt 1's. A refused run spends neither the attempt
   nor the retry.
J6c (G6c) `run` verifies the OUT (`round32_check.accepted_games(OUT, "census")`, and that `capture` is the capture
   folder its acceptance rows bind) before spending any claim: an invalid OUT is refused (GateRefused or ValueError)
   with no start marker and no claim, and once the OUT verifies again the same freeze runs as attempt 1. A valid
   receipt with a bound-absent part is admissible.

Not encoded: a copied or moved OUT (the claim's tie to the OUT's identity is the fix's choice under J6a), and stale
bytecode for modules outside `scripts/` (jackdaw, the standard library), which the review does not raise.
"""
from __future__ import annotations

import contextlib
import copy
import importlib
import importlib.util
import json
import os
import py_compile
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[1]
for _p in (ROOT / "tests", ROOT / "scripts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import round32_capture as rc  # noqa: E402
import test_round32_p2_stage1_r1 as R1  # noqa: E402  (helpers only, by alias)

T = R1.T
PRODUCTION = os.path.join("round32_phase1", "phase1_mac")
MAP_REL = "notes/decisions/rust_port/round32/phase2_map.md"
LIST_REL = "notes/decisions/rust_port/round32/lists/rr78_replay20.tsv"
PRIVATE = ("j_fortune_teller", "j_satellite")
NONQ = R1.NONQ

ITEMS = {
    "G1": "Check 1 and Check 2 must compare each resolved helper's full target shape",
    "G2": "Check 2 must resolve each full capture key to exactly one public and one hidden record",
    "G3": "each accepted records document must be joined to its acceptance key before selection",
    "G4": "selection evidence must be complete before an evaluation counts as nonqualifying",
    "G5": "the gate must run only code verified against the frozen commit, never stale bytecode",
    "G6a": "the freeze must own one persistent claim that copying or moving the log cannot change",
    "G6b": "a retry must follow an ended attempt over the same verified input snapshot",
    "G6c": "the gate must verify the OUT before spending the claim",
}


# ------------------------------------------------------------------------------------------------ firewall
_FW = {"on": False}


def _audit(event, args):
    if event != "open" or not _FW["on"] or not args:
        return
    p = args[0]
    if isinstance(p, (str, bytes, os.PathLike)) and PRODUCTION in os.fsdecode(p):
        raise PermissionError(f"A3 item 1 firewall: an r2 test opened the Phase 1 production path {os.fsdecode(p)}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _FW["on"] = True
    try:
        yield
    finally:
        _FW["on"] = False


def _gate(item: str, *attrs: str):
    try:
        m = importlib.import_module("round32_replay_gate")
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{item}: scripts/round32_replay_gate.py cannot be imported ({type(e).__name__}: {e}); "
                    f"{ITEMS[item]}", pytrace=False)
    if missing := [a for a in attrs if not hasattr(m, a)]:
        pytest.fail(f"{item}: round32_replay_gate lacks {missing}; {ITEMS[item]}", pytrace=False)
    return m


def _verdict(item: str, bad: list, total: int, what: str) -> None:
    assert not bad, f"{item}: {len(bad)} of {total} {what}; {ITEMS[item]}. First: {bad[:6]}"


# ------------------------------------------------------------------------------------------------ G1
def _trace(gate, helpers: list, stop: str):
    from jackdaw.engine.actions import BuyCard, Reroll, SellCard
    acts = []
    for h in helpers:
        t = int(h["type"])
        a = Reroll() if t == rc.REROLL else SellCard(area="jokers", card_index=0) if t == rc.SELL_JOKER else \
            BuyCard(shop_index=0)
        acts.append({"action": a, "entity_sid": h["entity_sid"]})
    return gate.rb.Firing(actions=acts, hashes=[h["hash_after"] for h in helpers], stop=stop)


def _c1_status(gate, fx, trace) -> str:
    try:
        return gate.compare_check1(copy.deepcopy(fx), "initial", trace)["status"]
    except Exception as e:  # noqa: BLE001 (the gate's guard records an exception as unavailable)
        return f"raised {type(e).__name__}"


def test_G1_helper_target_shape_is_compared_in_check1_and_check2():
    """G1 (review G1, calls 6, 22 and 23): on the swap firing (reroll, sale, buy) and the two-reroll firing, the
    archived helpers compare "equal" in Check 1 (fixture trace against the adapter's actions) and Check 2 (every k),
    also with the wrapper metadata `index`, `trace_index` and `step` changed. Every helper given a card selection
    (`cards` [0] or [0, 1], `card_sids` [42] or [None], both; Sol's probe: cards [0] and card_sids [42] on the sale),
    with `cards` or `card_sids` missing, a Reroll given an entity, or a sale or buy without one, is not "equal": in
    Check 1 when the fixture trace carries it, in Check 2 at every k when the archived firing does."""
    gate = _gate("G1", "compare_check1", "compare_evaluation")
    cases = {"swap": T._swap_case(), "reroll": R1._reroll_case()}
    bad, total = [], 0
    for name, (firing, pairs, got) in cases.items():
        fx = {"pre_hash": "initial", "stop": firing["stop"], "helper_trace": copy.deepcopy(firing["helpers"])}
        trace = _trace(gate, firing["helpers"], firing["stop"])
        ks = range(len(firing["evals"]))
        assert _c1_status(gate, fx, trace) == "equal" and \
            all(R1._cmp_status(gate, firing, k, pairs, got[k]) == "equal" for k in ks), \
            f"G1 test construction: the {name} firing is not equal as built"
        muts, diag = [], []
        for i, h in enumerate(firing["helpers"]):
            t = int(h["type"])
            probe = " (probe)" if name == "swap" and i == 1 else ""
            for upd in ({"cards": [0]}, {"cards": [0, 1]}, {"card_sids": [42]}, {"card_sids": [None]}):
                muts.append((f"helper {i} {upd}", lambda x, i=i, upd=upd: x[i].update(upd)))
            muts.append((f"helper {i} cards [0] and card_sids [42]{probe}",
                         lambda x, i=i: x[i].update(cards=[0], card_sids=[42])))
            for key in ("cards", "card_sids"):
                muts.append((f"helper {i} without {key}", lambda x, i=i, key=key: x[i].pop(key)))
            if t == rc.REROLL:
                muts.append((f"helper {i} Reroll with an entity", lambda x, i=i: x[i].update(entity_sid=12)))
            else:
                muts.append((f"helper {i} {'sale' if t == rc.SELL_JOKER else 'buy'} without an entity",
                             lambda x, i=i: x[i].update(entity_sid=None)))
            diag += [(f"helper {i} index 99", lambda x, i=i: x[i].update(index=99)),
                     (f"helper {i} trace_index 5", lambda x, i=i: x[i].update(trace_index=5)),
                     (f"helper {i} step + 3", lambda x, i=i: x[i].update(step=x[i]["step"] + 3))]
        for label, fn in muts + diag:
            want_equal = (label, fn) in diag
            f2 = copy.deepcopy(fx)
            fn(f2["helper_trace"])
            total += 1
            s1 = _c1_status(gate, f2, trace)
            if (s1 == "equal") != want_equal:
                bad.append(f"{name} Check 1, {label}: {s1}{', want equal' if want_equal else ''}")
            g2 = copy.deepcopy(firing)
            fn(g2["helpers"])
            for k in ks:
                total += 1
                s2 = R1._cmp_status(gate, g2, k, pairs, got[k])
                if (s2 == "equal") != want_equal:
                    bad.append(f"{name} Check 2 k={k}, {label}: {s2}{', want equal' if want_equal else ''}")
    _verdict("G1", bad, total, "helper-shape members were judged wrongly")


# ------------------------------------------------------------------------------------------------ G2
def _dup(doc: dict, i: int, where: str = "end", change=None) -> None:
    """A copy of record i appended, or inserted at i (so the referenced index holds the copy, the original moves)."""
    d = copy.deepcopy(doc["records"][i])
    if change:
        change(doc, d)
    if where == "end":
        doc["records"].append(d)
    else:
        doc["records"].insert(i, d)


def _changed_public(doc: dict, rec: dict) -> None:
    val = copy.deepcopy(doc["blobs"][rec["parts"]["game/dollars"]]) + 7
    doc["blobs"][rc.sha(val)] = val
    rec["parts"]["game/dollars"] = rc.sha(val)


def test_G2_each_full_capture_key_resolves_to_one_artifact_record():
    """G2 (review G2): on Sol's synthetic Check 2 layout and on the writer-shaped layout from a Round 24 firing (every
    k), a second public or hidden record under the referenced record's full key (Sol's probe: both), appended or
    inserted at the referenced index, with the same or changed parts, makes `_check2` return "ambiguous". A record
    under another key added to both documents leaves the comparison "equal"."""
    pm = importlib.import_module("round32_p2_map")
    gate = _gate("G2", "_check2")
    T._need_dev()
    layouts = [("Sol's layout", *R1._g2_docs(pm), 1)]
    real = R1._g2_real_firing()
    assert real, "G2 test construction: no Round 24 full board whose firing rerolls"
    rdocs, rkey, rdeal, n = real
    layouts.append(("writer-shaped layout", rdocs, rkey, rdeal, n))
    bad, total = [], 0
    for name, docs, key, deal, n in layouts:
        for k in range(n):
            ref = next(r for r in docs["records"]["decisions"]
                       if r["row"] == next(f for f in docs["records"]["rr_firings"]
                                           if f["key"] == key)["evals"][k]["decision_row"])["public_ref"]
            assert R1._g2_status(gate, docs, key, k, deal) == "equal", f"G2 test construction: {name} k={k}"
            muts = [("public duplicated", lambda d: _dup(d["public"], ref)),
                    ("hidden duplicated", lambda d: _dup(d["hidden"], ref)),
                    ("probe: public and hidden duplicated", lambda d: (_dup(d["public"], ref), _dup(d["hidden"], ref))),
                    ("public and hidden duplicates inserted at the referenced index",
                     lambda d: (_dup(d["public"], ref, "first"), _dup(d["hidden"], ref, "first"))),
                    ("public duplicate with changed parts, hidden duplicated",
                     lambda d: (_dup(d["public"], ref, change=_changed_public), _dup(d["hidden"], ref)))]
            for label, fn in muts:
                d = copy.deepcopy(docs)
                fn(d)
                total += 1
                s = R1._g2_status(gate, d, key, k, deal)
                if s != "ambiguous":
                    bad.append(f"{name} k={k}, {label}: {s}, want ambiguous")

            def other_key(d):
                for part in ("public", "hidden"):
                    extra = copy.deepcopy(d[part]["records"][ref])
                    extra["key"][3] = 97
                    d[part]["records"].append(extra)
            d = copy.deepcopy(docs)
            other_key(d)
            total += 1
            if (s := R1._g2_status(gate, d, key, k, deal)) != "equal":
                bad.append(f"{name} k={k}, a record under another key added: {s}, want equal")
    _verdict("G2", bad, total, "duplicate-key members were judged wrongly")


# ------------------------------------------------------------------------------------------------ G3, G4 (compute)
def _rekey_game(doc: dict, copy_: int, deal: int) -> dict:
    """The document with every firing key moved to game (copy_, deal); its copy and deal fields unchanged."""
    raw = json.dumps(doc)
    for f in doc["rr_firings"]:
        c, d, v, s = f["key"].split(":")
        raw = raw.replace(f'"{f["key"]}"', f'"{copy_}:{deal}:{v}:{s}"')
    return json.loads(raw)


def _compute_scenario(gate, base: Path, name: str, docs: list) -> tuple:
    """A synthetic production OUT accepting each (copy, deal, records document), then `compute` with the comparisons
    replaced by recorders that return equal (`R1._compute`)."""
    out = base / name
    for copy_, deal, doc in docs:
        R1._accept(out, copy_, deal, {"records": R1._gz(doc)})
    import round32_check as C
    assert set(C.accepted_games(out, "census")) == {(c, d) for c, d, _ in docs}, \
        f"test construction: {name} acceptance"
    return R1._compute(gate, out / "capture")


def test_G3_records_documents_are_joined_to_their_acceptance_key(tmp_path):
    """G3 (review G3, call 21): a synthetic production OUT accepts a good game (2, 900110) and a second non-excluded
    game (2, 900111). When the second game's records document names another game, the fresh population is incomplete
    and the verdict does not pass (the comparisons stubbed equal) and none of that document's evaluations is selected:
    a disclosed game (Sol's probe: 1 of 980052), a replay game, the good game, another non-excluded game, another copy,
    no copy or deal field, a string deal, or firing keys of a disclosed game under the right copy and deal. With its own
    document the population is complete and holds both games' qualifying evaluations."""
    gate = _gate("G3", "compute")
    good = T._synthetic_game(2, 900110, [T.GOOD])
    own = T._synthetic_game(2, 900111, [T.GOOD])
    variants = [("probe: names the disclosed game 1 of 980052", T._synthetic_game(1, 980052, [T.GOOD])),
                ("names the replay game 1 of 980607", T._synthetic_game(1, 980607, [T.GOOD])),
                ("names the good game 2 of 900110", T._synthetic_game(2, 900110, [T.GOOD])),
                ("names another non-excluded game 2 of 900199", T._synthetic_game(2, 900199, [T.GOOD])),
                ("names copy 3 of 900111", T._synthetic_game(3, 900111, [T.GOOD])),
                ("has no copy or deal field", {k: v for k, v in own.items() if k not in ("copy", "deal")}),
                ("has a string deal", {**own, "deal": "900111"}),
                ("right copy and deal, firing keys of 1 of 980052", _rekey_game(own, 1, 980052))]
    bad, total = [], 0
    v, _, _ = _compute_scenario(gate, tmp_path, "own", [(2, 900110, good), (2, 900111, own)])
    total += 1
    want = R1._firing_keys(good) | R1._firing_keys(own)
    if isinstance(v, str) or (v.get("fresh_set") or {}).get("incomplete") or R1._members(v) != want:
        bad.append(f"own document: {v if isinstance(v, str) else (R1._members(v), v['fresh_set'].get('incomplete'))}"
                   f", want complete with {sorted(want)}")
    for n, (name, doc) in enumerate(variants):
        total += 1
        v, _, c2 = _compute_scenario(gate, tmp_path, f"v{n}", [(2, 900110, good), (2, 900111, doc)])
        if isinstance(v, str):
            bad.append(f"{name}: no verdict ({v})")
            continue
        stray = {(f, k) for f, k in R1._members(v) if not f.startswith("2:900110:")}
        if v.get("pass") is not False or not (v.get("fresh_set") or {}).get("incomplete") or stray:
            bad.append(f"{name}: pass {v.get('pass')}, incomplete {bool((v.get('fresh_set') or {}).get('incomplete'))}"
                       f", foreign members {sorted(stray)[:2]}")
    _verdict("G3", bad, total, "records-identity members were judged wrongly")


def _g4_mutations(doc: dict) -> list:
    """(name, mutate) on one normal game: every way the pair evidence of an evaluation can disagree with its archived
    count, for a qualifying evaluation and for one that looks nonqualifying."""
    qual = sorted(R1._firing_keys(doc))
    allk = sorted(R1._firing_keys(doc, qualifying_only=False))
    nonq = [x for x in allk if x not in qual and any(p["firing"] == x[0] and p["k"] == x[1] for p in doc["r_pairs"])]
    assert qual and nonq, "G4 test construction: the game lacks a qualifying or a nonqualifying evaluation with rows"
    out = []

    def rows_of(d, x):
        return [i for i, p in enumerate(d["r_pairs"]) if (p["firing"], p["k"]) == x]

    def ev_of(d, x):
        return next(e for f in d["rr_firings"] if f["key"] == x[0] for e in f["evals"] if e["k"] == x[1])

    for tag, x in (("qualifying", qual[0]), ("nonqualifying-looking", nonq[0])):
        priv = [i for i in rows_of(doc, x) if doc["r_pairs"][i]["buy_key"] in PRIVATE]
        other = [i for i in rows_of(doc, x) if doc["r_pairs"][i]["buy_key"] not in PRIVATE]
        if priv:
            out.append((f"{tag} {x}: {'probe: ' if tag == 'qualifying' else ''}its private pair row dropped",
                        lambda d, i=priv[0]: d["r_pairs"].pop(i)))
            ks = [e["k"] for f in doc["rr_firings"] if f["key"] == x[0] for e in f["evals"] if e["k"] != x[1]]
            if ks:
                out.append((f"{tag} {x}: its private row moved to k={ks[0]}",
                            lambda d, i=priv[0], k=ks[0]: d["r_pairs"][i].update(k=k)))
        if other:
            out.append((f"{tag} {x}: a non-private row dropped", lambda d, i=other[0]: d["r_pairs"].pop(i)))
        out.append((f"{tag} {x}: every pair row dropped",
                    lambda d, x=x: d.__setitem__("r_pairs", [p for p in d["r_pairs"] if (p["firing"], p["k"]) != x])))
        out.append((f"{tag} {x}: a pair row duplicated",
                    lambda d, x=x: d["r_pairs"].append(copy.deepcopy(d["r_pairs"][rows_of(d, x)[0]]))))
        out.append((f"{tag} {x}: archived pair count deleted", lambda d, x=x: ev_of(d, x).pop("pairs")))
        out.append((f"{tag} {x}: archived pair count + 1",
                    lambda d, x=x: ev_of(d, x).update(pairs=ev_of(d, x)["pairs"] + 1)))
    return out


def test_G4_partial_pair_evidence_leaves_the_fresh_population_incomplete(tmp_path):
    """G4 (review G4, calls 8, 9 and 24): on the frozen selector's synthetic records, the clean input is complete. For
    a qualifying evaluation and for one that looks nonqualifying, a pair row dropped while the archived count stays
    (Sol's probe: the Fortune Teller row), a private row moved to another k, every row dropped, a row duplicated, and
    the archived count deleted or off by one each make `fresh_set` raise or report incomplete. Through `compute` on a
    synthetic OUT (comparisons stubbed equal), the probe case and an every-row drop leave `fresh_set` incomplete, the
    verdict not passing, and the good game's member still compared."""
    gate = _gate("G4", "fresh_set", "compute")
    recs, pop = T._fresh_records(2)
    rows = [dict(r) for r in T._replay_rows()]
    for d in recs + [T._synthetic_game(2, 900110, [T.GOOD, NONQ])]:
        counts: dict = {}
        for pr in d["r_pairs"]:
            counts[(pr["firing"], pr["k"])] = counts.get((pr["firing"], pr["k"]), 0) + 1
        off = [(f["key"], e["k"]) for f in d["rr_firings"] for e in f["evals"]
               if e.get("pairs") != counts.get((f["key"], e["k"]), 0)]
        assert not off and len({json.dumps(pr, sort_keys=True) for pr in d["r_pairs"]}) == len(d["r_pairs"]), \
            f"G4 test construction: clean game {d['copy']}:{d['deal']} pair evidence disagrees with its counts {off}"
    base = gate.fresh_set(copy.deepcopy(recs), copy.deepcopy(rows), list(T.DISCLOSED))
    assert not base.get("incomplete"), "G4 test construction: the clean records are incomplete"
    gi = next(i for i, d in enumerate(recs) if int(d["deal"]) >= 990000)
    bad, total = [], 0
    for name, fn in _g4_mutations(recs[gi]):
        r = copy.deepcopy(recs)
        fn(r[gi])
        total += 1
        try:
            res = gate.fresh_set(r, copy.deepcopy(rows), list(T.DISCLOSED))
        except (ValueError, gate.GateRefused):
            continue
        except Exception as e:  # noqa: BLE001
            bad.append(f"records: {name}: raised {type(e).__name__}")
            continue
        if not res.get("incomplete"):
            bad.append(f"records: {name}: reported complete (population {res.get('population_size')})")
    good = T._synthetic_game(2, 900110, [T.GOOD])
    probe = T._synthetic_game(2, 900111, [T.GOOD])
    probe["r_pairs"] = [p for p in probe["r_pairs"] if p["buy_key"] != "j_fortune_teller"]
    assert probe["rr_firings"][0]["evals"][0]["pairs"] == 2, "G4 test construction: the probe count"
    empty = T._synthetic_game(2, 900112, [T.GOOD])
    empty["r_pairs"] = []
    for name, doc in (("probe: Fortune Teller row dropped, count intact", probe), ("every pair row dropped", empty)):
        total += 1
        v, _, c2 = _compute_scenario(gate, tmp_path, name.split(":")[0].replace(" ", "_"),
                                     [(2, 900110, good), (int(doc["copy"]), int(doc["deal"]), doc)])
        if isinstance(v, str):
            bad.append(f"compute, {name}: no verdict ({v})")
            continue
        compared = {(k, kk) for k, kk, _ in c2}
        if v.get("pass") is not False or not (v.get("fresh_set") or {}).get("incomplete") or \
                not R1._firing_keys(good) <= compared:
            bad.append(f"compute, {name}: pass {v.get('pass')}, incomplete "
                       f"{bool((v.get('fresh_set') or {}).get('incomplete'))}, good member compared "
                       f"{R1._firing_keys(good) <= compared}")
    _verdict("G4", bad, total, "partial-evidence members left the population complete")


# ------------------------------------------------------------------------------------------------ G5
_PLANT = "\nimport pathlib as _r2_p\n_r2_p.Path({marker!r}).write_text('stale')\nREVIEW_STALE_BYTECODE = True\n"

_LOADED_SCRIPTS = """
import json, sys
from pathlib import Path
scripts = Path(sys.argv[1]).resolve() / "scripts"
sys.path.insert(0, str(scripts))
import round32_replay_gate  # noqa: F401
print(json.dumps(sorted(n for n, m in list(sys.modules.items())
                        if getattr(m, "__file__", None) and Path(m.__file__).resolve().parent == scripts)))
"""

_IMPORT_DRIVER = """
import sys
from pathlib import Path
source, root, folder, log, name = sys.argv[1:]
sys.path.insert(0, str(Path(source) / "scripts"))
import round32_replay_gate as gate
gate.ROOT = Path(root)
mod = sys.modules.get(name)
if not getattr(mod, "REVIEW_STALE_BYTECODE", False):
    print("loaded source")
else:
    try:
        gate.run(verdict=Path(folder) / "verdict.json", capture=Path(folder) / "capture",
                 replay_list=gate.REPLAY_LIST, campaign_log=Path(log))
    except gate.GateRefused:
        print("refused")
    else:
        print("ran stale bytecode")
"""


def _loaded_scripts() -> list:
    r = subprocess.run([sys.executable, "-c", _LOADED_SCRIPTS, str(ROOT)], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, f"G5 test construction: the import probe failed: {r.stderr[-300:]}"
    return json.loads(r.stdout.strip().splitlines()[-1])


def _plant(src: Path, cfile: Path, marker: Path) -> None:
    """Compile `src` plus a marker into an unchecked-hash .pyc at `cfile`, then restore the source bytes."""
    original = src.read_bytes()
    src.write_bytes(original + _PLANT.format(marker=str(marker)).encode())
    cfile.parent.mkdir(parents=True, exist_ok=True)
    py_compile.compile(str(src), cfile=str(cfile), doraise=True,
                       invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    src.write_bytes(original)


def _scripts_checkout(base: Path) -> Path:
    """A shared clone of this repository at HEAD with `scripts/`, the map and the list materialized and every other
    tracked file marked skip-worktree, so `git status` is clean."""
    ck = base / "checkout"
    subprocess.run(["git", "clone", "-q", "--no-checkout", "--shared", str(ROOT), str(ck)], check=True)
    head = R1._head()
    subprocess.run(["git", "-C", str(ck), "update-ref", "--no-deref", "HEAD", head], check=True)
    subprocess.run(["git", "-C", str(ck), "read-tree", "HEAD"], check=True)
    tracked = [p for p in subprocess.check_output(["git", "-C", str(ck), "ls-files", "-z"]).split(b"\0") if p]
    want = [p for p in tracked if p.startswith(b"scripts/") or p in (MAP_REL.encode(), LIST_REL.encode())]
    subprocess.run(["git", "-C", str(ck), "checkout-index", "-z", "--stdin"], input=b"\0".join(want), check=True)
    others = b"\0".join(p for p in tracked if p not in set(want))
    subprocess.run(["git", "-C", str(ck), "update-index", "--skip-worktree", "-z", "--stdin"], input=others,
                   check=True)
    assert not subprocess.check_output(["git", "-C", str(ck), "status", "--porcelain", "--untracked-files=no"]), \
        "G5 test construction: the checkout is not clean"
    return ck


def _cli(ck: Path, scope) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ck / "scripts" / "round32_replay_gate.py"),
                           "--verdict", str(scope.out / "verdict.json"), "--capture", str(scope.capture),
                           "--campaign-log", str(scope.log)], cwd=ck, capture_output=True, text=True, timeout=900)


def test_G5_launch_path_never_executes_stale_bytecode(tmp_path):
    """G5 (review G5, call 10): from a clean checkout of HEAD, the CLI launch path at the frozen row runs and publishes
    a verdict over an empty OUT. With an unchecked-hash .pyc of an altered version planted beside every `scripts/`
    module the gate loads (the source bytes restored, Sol's construction), the same launch never executes any of the
    altered modules (each would write its own marker on import)."""
    _gate("G5", "run")
    names = _loaded_scripts()
    assert "round32_p2_check" in names and "round32_replay_gate" in names, f"G5 test construction: {names}"
    bad = []
    clean = _scripts_checkout(tmp_path / "clean")
    sc = R1._scope(tmp_path, "clean_scope")
    r = _cli(clean, sc)
    if r.returncode != 0 or not (sc.out / "verdict.json").exists():
        bad.append(f"the clean launch did not publish (exit {r.returncode}: {(r.stderr or r.stdout)[-200:]})")
    ck = _scripts_checkout(tmp_path / "stale")
    markers = tmp_path / "markers"
    markers.mkdir()
    for name in names:
        src = ck / "scripts" / f"{name}.py"
        _plant(src, Path(importlib.util.cache_from_source(str(src))), markers / name)
    sc = R1._scope(tmp_path, "stale_scope")
    r = _cli(ck, sc)
    ran = sorted(p.name for p in markers.iterdir())
    if ran:
        probe = " (probe module round32_p2_check)" if "round32_p2_check" in ran else ""
        bad.append(f"the launch executed stale bytecode of {len(ran)} of {len(names)} modules{probe}: {ran[:8]} "
                   f"(exit {r.returncode}, verdict {(sc.out / 'verdict.json').exists()})")
    _verdict("G5", bad, 2, "launch members ran stale or failed to run verified code")


def test_G5_run_refuses_after_any_stale_import(tmp_path):
    """G5 (review G5): Sol's driver imports the gate from a source copy whose bytes equal HEAD, with `gate.ROOT` at the
    repository and the frozen row in its log. For every `scripts/` module the gate loads, an unchecked-hash .pyc of an
    altered version (served from a bytecode prefix holding only that module) is either not the code loaded or makes
    `run` refuse; it never runs (Sol's probe: round32_p2_check)."""
    _gate("G5", "run")
    names = _loaded_scripts()
    source = tmp_path / "source"
    shutil.copytree(ROOT / "scripts", source / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
    for rel in (MAP_REL, LIST_REL):
        (source / rel).parent.mkdir(parents=True, exist_ok=True)
        (source / rel).write_bytes((ROOT / rel).read_bytes())

    def one(name):
        work = tmp_path / f"w_{name}"
        (work / "capture").mkdir(parents=True)
        prefix = work / "pyc"
        src = (source / "scripts" / f"{name}.py").resolve()
        old = sys.pycache_prefix
        try:
            sys.pycache_prefix = str(prefix)
            cfile = Path(importlib.util.cache_from_source(str(src)))
        finally:
            sys.pycache_prefix = old
        _plant(src, cfile, work / "marker")
        log = R1._freeze_log(work / "campaign.tsv")
        env = {**os.environ, "PYTHONPYCACHEPREFIX": str(prefix)}
        r = subprocess.run([sys.executable, "-B", "-c", _IMPORT_DRIVER, str(source), str(ROOT), str(work), str(log),
                            name], capture_output=True, text=True, cwd=ROOT, env=env, timeout=900)
        return name, r.returncode, (r.stdout.strip().splitlines() or [""])[-1], r.stderr[-200:]

    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(one, names))
    bad = [f"{n}{' (probe)' if n == 'round32_p2_check' else ''}: {out or 'exit ' + str(code)} {err if code else ''}"
           for n, code, out, err in results if code != 0 or out not in ("loaded source", "refused")]
    _verdict("G5", bad, len(names), "stale imports ran or broke the driver")


# ------------------------------------------------------------------------------------------------ G6 helpers
def _layout(base: Path, name: str) -> SimpleNamespace:
    """A synthetic production OUT (its capture folder), and the campaign log and verdicts in two other folders."""
    d = base / name
    (d / "OUT" / "capture").mkdir(parents=True)
    (d / "logs").mkdir()
    (d / "verdicts").mkdir()
    return SimpleNamespace(dir=d, outdir=d / "OUT", capture=d / "OUT" / "capture", out=d / "verdicts",
                           log=R1._freeze_log(d / "logs" / "campaign.tsv"))


def _with_log(sc, log: Path) -> SimpleNamespace:
    return SimpleNamespace(**{**vars(sc), "log": log})


def test_G6a_the_freeze_owns_one_claim_whatever_the_log_path(tmp_path):
    """G6a (review G6a, call 11): over one synthetic OUT, after attempt 1 publishes, a second run with another verdict
    path is refused when its log is a copy in the same folder (Sol's probe), a copy in another folder, the moved
    original, a fresh log written in a new folder after the original log's folder and the verdict's folder were
    removed, or a log whose freeze row carries other text and timestamp. Two threads with two log copies and two
    verdict paths released together give one run. After a crashed attempt 1, at most one retry runs across the original
    log and two copies (each with a gate_retry row)."""
    gate = _gate("G6a", "run", "compute", "GateRefused")
    bad, total = [], 0

    def published(name):
        sc = _layout(tmp_path, name)
        with patch.object(gate, "compute", side_effect=R1._stub):
            first = R1._run(gate, sc, sc.out / "first.json")
        assert first == "ran", f"G6a test construction: attempt 1 gave {first}"
        return sc

    def second(label, sc, log, verdict):
        nonlocal total
        total += 1
        with patch.object(gate, "compute", side_effect=R1._stub) as compute:
            res = R1._run(gate, _with_log(sc, log), verdict)
        if res != "refused" or compute.called or verdict.exists():
            bad.append(f"{label}: {res}, compute {compute.call_count}")

    sc = published("probe")
    dup = sc.log.with_name("copy.tsv")
    dup.write_bytes(sc.log.read_bytes())
    second("probe: a copy of the log beside it", sc, dup, sc.out / "second.json")
    sc = published("other_folder")
    elsewhere = sc.dir / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "campaign.tsv").write_bytes(sc.log.read_bytes())
    second("a copy of the log in another folder", sc, elsewhere / "campaign.tsv", sc.out / "second.json")
    sc = published("moved")
    moved = sc.dir / "moved.tsv"
    sc.log.rename(moved)
    second("the moved original log", sc, moved, sc.out / "second.json")
    sc = published("removed")
    shutil.rmtree(sc.dir / "logs")
    shutil.rmtree(sc.dir / "verdicts")
    (sc.dir / "logs2").mkdir()
    (sc.dir / "verdicts2").mkdir()
    second("a fresh log after the log and verdict folders were removed", sc,
           R1._freeze_log(sc.dir / "logs2" / "campaign.tsv"), sc.dir / "verdicts2" / "verdict.json")
    sc = published("reworded")
    head, sha = R1._head(), R1._sha((ROOT / MAP_REL).read_bytes())
    reworded = sc.dir / "reworded.tsv"
    reworded.write_text("ts\tphase\tdecision\twhy\tevidence\tresult\n2026-12-01T09:00:00Z\tfreeze\tgate frozen again "
                        f"map_sha256={sha} gate_head={head}\tanother wording\t\t\n")
    second("a freeze row with other text and timestamp", sc, reworded, sc.out / "second.json")

    sc = _layout(tmp_path, "threads")
    copies = [sc.log]
    c2 = sc.dir / "logs" / "copy.tsv"
    c2.write_bytes(sc.log.read_bytes())
    copies.append(c2)
    barrier, local = threading.Barrier(2), threading.local()
    real = getattr(gate, "_refuse_unless_frozen", None)

    def synced(*a, **kw):
        if not getattr(local, "waited", False):
            local.waited = True
            try:
                barrier.wait(timeout=10)
            except threading.BrokenBarrierError:   # the other run was refused earlier; go on alone
                pass
        return real(*a, **kw)

    ctx = patch.object(gate, "_refuse_unless_frozen", synced) if real else contextlib.nullcontext()
    with patch.object(gate, "compute", side_effect=R1._stub) as compute, ctx, ThreadPoolExecutor(2) as pool:
        results = list(pool.map(lambda i: R1._run(gate, _with_log(sc, copies[i]), sc.out / f"t{i}.json"), (0, 1)))
    total += 1
    if results.count("ran") != 1 or compute.call_count != 1:
        bad.append(f"two threads with two log copies: {results}, compute {compute.call_count}")

    sc = _layout(tmp_path, "retry_copies")

    def crash(*a, **k):
        raise RuntimeError("synthetic crash inside compute")

    with patch.object(gate, "compute", side_effect=crash):
        R1._run(gate, sc, sc.out / "verdict.json")
    logs = [sc.log]
    for i in (1, 2):
        c = sc.dir / "logs" / f"copy{i}.tsv"
        c.write_bytes(sc.log.read_bytes())
        logs.append(c)
    for lg in logs:
        R1._retry_row(lg)
    with patch.object(gate, "compute", side_effect=R1._stub) as compute:
        res = [R1._run(gate, _with_log(sc, lg), sc.out / "verdict.json") for lg in logs]
    total += 1
    if compute.call_count > 1 or res.count("ran") > 1:
        bad.append(f"retries across the log and two copies: {res}, compute {compute.call_count}")
    _verdict("G6a", bad, total, "log-path members escaped the freeze's claim")


# ------------------------------------------------------------------------------------------------ G6b
_BLOCK_DRIVER = """
import json, sys, time
from pathlib import Path
from unittest.mock import patch
root, verdict, capture, log, entered, release = sys.argv[1:]
sys.path.insert(0, str(Path(root) / "scripts"))
import round32_replay_gate as gate
def compute(*a, **k):
    Path(entered).write_text("in")
    while not Path(release).exists():
        time.sleep(0.05)
    raise RuntimeError("synthetic crash after release")
with patch.object(gate, "compute", compute):
    gate.run(verdict=verdict, capture=capture, replay_list=gate.REPLAY_LIST, campaign_log=log)
"""


def _wait_for(path: Path, seconds: float = 120) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        if path.exists():
            return True
        time.sleep(0.05)
    return False


def test_G6b_no_retry_while_attempt_one_holds_the_claim(tmp_path):
    """G6b (review G6b, call 11): while attempt 1 is inside `compute` (a thread in this process), runs with a matching
    gate_retry row at the same verdict path (Sol's probe), at another verdict path, through a copied log, and without a
    retry row are all refused and never reach `compute`; after attempt 1 publishes, a retry is refused. While attempt 1
    is inside `compute` in another process, a retry is refused; after that process is killed (attempt 1 ended with no
    verdict), the one retry runs and publishes, and a further retry is refused."""
    gate = _gate("G6b", "run", "compute", "GateRefused")
    bad, total = [], 0
    sc = _layout(tmp_path, "threads")
    entered, release, extra = threading.Event(), threading.Event(), []

    def compute(*a, **k):
        if entered.is_set():
            extra.append(1)
            return R1._stub()
        entered.set()
        assert release.wait(60)
        return R1._stub()

    copy_log = sc.dir / "logs" / "copy.tsv"
    with patch.object(gate, "compute", side_effect=compute), ThreadPoolExecutor(1) as pool:
        first = pool.submit(R1._run, gate, sc, sc.out / "verdict.json")
        try:
            assert entered.wait(60), "G6b test construction: attempt 1 never entered compute"
            tries = [("no retry row, another verdict path", sc, sc.out / "other.json")]
            R1._retry_row(sc.log)
            copy_log.write_bytes(sc.log.read_bytes())
            tries += [("probe: retry row, same verdict path", sc, sc.out / "verdict.json"),
                      ("retry row, another verdict path", sc, sc.out / "other2.json"),
                      ("retry row through a copied log", _with_log(sc, copy_log), sc.out / "verdict.json")]
            for label, s, v in tries:
                total += 1
                res = R1._run(gate, s, v)
                if res != "refused":
                    bad.append(f"while attempt 1 computes, {label}: {res}")
        finally:
            release.set()
        first_res = first.result(timeout=120)
    total += 2
    if extra:
        bad.append(f"{len(extra)} further runs reached compute while attempt 1 held the claim")
    with patch.object(gate, "compute", side_effect=R1._stub) as c:
        after = R1._run(gate, sc, sc.out / "verdict.json")
    if first_res != "ran" or after != "refused" or c.called:
        bad.append(f"attempt 1 {first_res}; a retry after it published: {after}")

    sc = _layout(tmp_path, "process")
    flags = sc.dir / "flags"
    flags.mkdir()
    proc = subprocess.Popen([sys.executable, "-c", _BLOCK_DRIVER, str(ROOT), str(sc.out / "verdict.json"),
                             str(sc.capture), str(sc.log), str(flags / "entered"), str(flags / "release")],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert _wait_for(flags / "entered"), "G6b test construction: the attempt-1 process never entered compute"
        R1._retry_row(sc.log)
        with patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = R1._run(gate, sc, sc.out / "verdict.json")
        total += 1
        if res != "refused" or c.called:
            bad.append(f"while the attempt-1 process computes, a retry: {res}")
    finally:
        proc.send_signal(signal.SIGKILL)
        proc.wait(timeout=60)
    with patch.object(gate, "compute", side_effect=R1._stub) as c:
        retry = R1._run(gate, sc, sc.out / "verdict.json")
        again = R1._run(gate, sc, sc.out / "verdict.json")
    total += 2
    if retry != "ran" or c.call_count != 1 or not (sc.out / "verdict.json").exists():
        bad.append(f"after the attempt-1 process was killed, the one retry: {retry}, compute {c.call_count}")
    if again != "refused":
        bad.append(f"a further retry after the retry published: {again}")
    _verdict("G6b", bad, total, "retry-timing members broke exclusive ownership")


def _accept_rows(out: Path) -> list:
    return [json.loads(x) for x in (out / "ledger.jsonl").read_text().splitlines() if x.strip()]


def _drop_game(out: Path, deal: int) -> None:
    rows = [r for r in _accept_rows(out) if int(r["deal"]) != deal]
    (out / "ledger.jsonl").write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _input_mutations() -> list:
    """(name, mutate(out)) changes of the accepted input snapshot after attempt 1, each leaving a verifiable OUT."""
    def add(out):
        R1._accept(out, 2, 900111, {"records": R1._gz(T._synthetic_game(2, 900111, [T.GOOD]))})

    def remove(out):
        _drop_game(out, 900112)

    def reaccept(out):
        _drop_game(out, 900112)
        R1._accept(out, 2, 900112, {"records": R1._gz(T._synthetic_game(2, 900112, [NONQ, T.GOOD]))})

    def absent(out):
        _drop_game(out, 900112)
        (out / "capture" / "records" / "shop13c_s2+ov2_900112.json.gz").unlink()
        R1._accept(out, 2, 900112, {"records": None})

    def coverage(out):
        rows = _accept_rows(out)
        r = next(x for x in rows if int(x["deal"]) == 900112)
        p = out / r["coverage"]["file"]
        cov = json.loads(p.read_text())
        cov["fields"]["masks"] = ["changed after attempt 1"]
        raw = json.dumps(cov).encode()
        p.write_bytes(raw)
        r["coverage"]["sha256"] = R1._sha(raw)
        (out / "ledger.jsonl").write_text("".join(json.dumps(x, sort_keys=True) + "\n" for x in rows))

    return [("probe: an accepted game added", add), ("an accepted game removed", remove),
            ("a game re-accepted with other records bytes", reaccept),
            ("a game re-accepted with its records bound absent", absent),
            ("a coverage receipt re-bound", coverage)]


def _fresh_registry(gate, base: Path):
    """Claim-registry setup only (gate r3 route ruling Q1): one scenario's own fresh registry, shared by its runs."""
    root = Path(base) / f"claims-{uuid.uuid4().hex}" / "round32-gate-claims"
    return patch.object(gate, "_claims_root", lambda: root)


def _base_out(out: Path) -> None:
    R1._accept(out, 2, 900110, {"records": R1._gz(T._synthetic_game(2, 900110, [T.GOOD]))})
    R1._accept(out, 2, 900112, {"records": R1._gz(T._synthetic_game(2, 900112, [T.GOOD, NONQ]))})


def _crash(*a, **k):
    raise RuntimeError("synthetic failure after verifying the inputs")


def test_G6b_retry_binds_the_verified_input_snapshot(tmp_path):
    """G6b (review G6b, call 11): after attempt 1 over a synthetic OUT ended without a verdict, the one retry (a
    gate_retry row, the same verdict path) runs when the accepted inputs are unchanged, also with a new file outside the
    acceptance receipts in the OUT; it is refused, never reaching `compute`, when an accepted game was added (Sol's
    probe), removed, re-accepted with other records bytes or with its records bound absent, or its coverage receipt was
    re-bound."""
    gate = _gate("G6b", "run", "compute", "GateRefused")
    bad, total = [], 0
    cases = [("inputs unchanged", None, "ran"), ("a new file outside the receipts", lambda o: (o / "notes.txt")
              .write_text("operator note"), "ran")] + [(n, f, "refused") for n, f in _input_mutations()]
    for i, (name, fn, want) in enumerate(cases):
        sc = _layout(tmp_path, f"c{i}")
        _base_out(sc.outdir)
        registry = _fresh_registry(gate, tmp_path)
        registry.start()
        with patch.object(gate, "compute", side_effect=_crash):
            first = R1._run(gate, sc, sc.out / "verdict.json")
        assert first.startswith("raised RuntimeError"), f"G6b test construction: attempt 1 gave {first}"
        if fn:
            fn(sc.outdir)
        import round32_check as C
        try:
            C.accepted_games(sc.outdir, "census")
        except ValueError as e:
            pytest.fail(f"G6b test construction: {name} left an OUT that does not verify ({e})", pytrace=False)
        R1._retry_row(sc.log)
        with patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = R1._run(gate, sc, sc.out / "verdict.json")
        registry.stop()
        total += 1
        if res != want or c.called != (want == "ran"):
            bad.append(f"{name}: the retry {res}, want {want}")
    _verdict("G6b", bad, total, "retry input members were judged wrongly")


def test_G6b_input_snapshot_digest_covers_membership_and_receipt_bound_parts(tmp_path):
    """G6b (J6b): `gate.input_snapshot(capture)` is stable for one OUT, ignores a new file outside the acceptance
    receipts, changes under every acceptance-input change of the retry family, and refuses an OUT whose receipt does
    not verify."""
    gate = _gate("G6b", "input_snapshot")
    bad, total = [], 0
    for i, (name, fn) in enumerate(_input_mutations()):
        out = tmp_path / f"m{i}"
        _base_out(out)
        a, b = gate.input_snapshot(out / "capture"), gate.input_snapshot(out / "capture")
        (out / "notes.txt").write_text("operator note")
        c = gate.input_snapshot(out / "capture")
        fn(out)
        d = gate.input_snapshot(out / "capture")
        total += 2
        if not (isinstance(a, str) and a == b == c):
            bad.append(f"{name}: not stable or not ignoring an unrelated file ({a!r:.16}, {b!r:.16}, {c!r:.16})")
        if d == a:
            bad.append(f"{name}: the digest did not change")
    out = tmp_path / "broken"
    _base_out(out)
    (out / "capture" / "records" / "shop13c_s2+ov2_900110.json.gz").write_bytes(b"not the accepted bytes")
    total += 1
    try:
        gate.input_snapshot(out / "capture")
        bad.append("an OUT whose receipt does not verify gave a digest")
    except (gate.GateRefused, ValueError):
        pass
    _verdict("G6b", bad, total, "input-snapshot members were judged wrongly")


# ------------------------------------------------------------------------------------------------ G6c
def _invalid_outs() -> list:
    """(name, break(out) -> restore()) for an OUT that `accepted_games` refuses, each undoable in place."""
    def file_swap(rel):
        def brk(out):
            p = out / rel
            raw = p.read_bytes()
            p.write_bytes(b"not the bytes in the acceptance receipt")
            return lambda: p.write_bytes(raw)
        return brk

    def ledger_edit(fn):
        def brk(out):
            p = out / "ledger.jsonl"
            raw = p.read_bytes()
            rows = _accept_rows(out)
            fn(out, rows)
            p.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
            return lambda: p.write_bytes(raw)
        return brk

    def invalid_json(out):
        p = out / "invalid.json"
        p.write_text(json.dumps({"game": [2, 900110], "failures": ["synthetic"]}))
        return p.unlink

    def parts_differ(out, rows):
        rows[0]["parts"]["records"]["bytes"] = 1

    return [("probe: a records part changed", file_swap("capture/records/shop13c_s2+ov2_900110.json.gz")),
            ("an accepted line changed", file_swap("ckpt/shop13c_s2+ov2_LHF2RR78AOa4_900110.jsonl")),
            ("a coverage receipt changed", file_swap("coverage/shop13c_s2+ov2_900110.json")),
            ("a game accepted twice", ledger_edit(lambda out, rows: rows.append(copy.deepcopy(rows[0])))),
            ("a failed ledger row", ledger_edit(lambda out, rows: rows.append({**copy.deepcopy(rows[0]),
                                                                              "status": "fail", "deal": 900199}))),
            ("an invalid.json", invalid_json),
            ("an acceptance row whose parts differ from its line", ledger_edit(parts_differ))]


def test_G6c_an_invalid_out_never_spends_the_claim(tmp_path):
    """G6c (review G6c, call 7): for each way an OUT fails verification (Sol's probe: a records part changed after
    acceptance; a changed line, a changed coverage receipt, a game accepted twice, a failed row, an invalid.json, a row
    whose parts differ from its line) and for a capture argument that is not the capture folder its rows bind, `run`
    refuses before `compute`, leaving no start marker; once the OUT is restored, the same freeze runs as attempt 1
    (no retry row) and publishes. An OUT with a valid receipt binding a part absent runs."""
    gate = _gate("G6c", "run", "compute", "GateRefused")
    bad, total = [], 0
    for i, (name, brk) in enumerate(_invalid_outs()):
        sc = _layout(tmp_path, f"b{i}")
        _base_out(sc.outdir)
        registry = _fresh_registry(gate, tmp_path)
        registry.start()
        restore = brk(sc.outdir)
        import round32_check as C
        with pytest.raises(ValueError):
            C.accepted_games(sc.outdir, "census")   # G6c test construction: the OUT must fail verification
        v = sc.out / "verdict.json"
        with patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = R1._run(gate, sc, v)
        total += 2
        markers = sorted(p.name for p in sc.out.iterdir())
        if res != "refused" or c.called or markers:
            bad.append(f"{name}: {res}, compute {c.called}, files {markers}")
        restore()
        assert C.accepted_games(sc.outdir, "census"), f"G6c test construction: {name} was not restored"
        with patch.object(gate, "compute", side_effect=R1._stub) as c:
            res = R1._run(gate, sc, v)
        registry.stop()
        if res != "ran" or not v.exists():
            bad.append(f"{name}: after the OUT was restored, attempt 1 gave {res}")
    sc = _layout(tmp_path, "other_capture")
    _base_out(sc.outdir)
    (sc.outdir / "capture2").mkdir()
    wrong = SimpleNamespace(**{**vars(sc), "capture": sc.outdir / "capture2"})
    registry = _fresh_registry(gate, tmp_path)
    registry.start()
    with patch.object(gate, "compute", side_effect=R1._stub) as c:
        res = R1._run(gate, wrong, sc.out / "verdict.json")
    total += 2
    if res != "refused" or c.called or list(sc.out.iterdir()):
        bad.append(f"a capture folder its rows do not bind: {res}, compute {c.called}")
    with patch.object(gate, "compute", side_effect=R1._stub) as c:
        res = R1._run(gate, sc, sc.out / "verdict.json")
    registry.stop()
    if res != "ran":
        bad.append(f"after a refused wrong capture folder, attempt 1 at the right one: {res}")
    sc = _layout(tmp_path, "absent")
    _base_out(sc.outdir)
    R1._accept(sc.outdir, 2, 900113, {"records": None})
    with _fresh_registry(gate, tmp_path), patch.object(gate, "compute", side_effect=R1._stub) as c:
        res = R1._run(gate, sc, sc.out / "verdict.json")
    total += 1
    if res != "ran" or not c.called:
        bad.append(f"a valid receipt binding a part absent: {res}, want ran")
    _verdict("G6c", bad, total, "OUT-verification members spent the claim or refused valid input")
