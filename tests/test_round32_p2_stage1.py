"""Round 32 Phase 2 build stage 1: acceptance tests for P1-P10 of `notes/decisions/rust_port/round32/p2_stage1_brief.md`.

These tests are the bar. They were written before any stage 1 code existed and shown red at bc58bfb0a. A build child
makes them pass without editing an assertion. Each test imports its stage 1 module in its own body, so a missing module
or name fails that test alone, with a message that names the property.

Data (A3 v3 item 1 firewall). `rebuild` and `scorable` run only on Round 24 development states
(`archive/round24/replay_c2/exits`) and on states derived from them by engine steps. P7 runs the adapter on the full
fixture snapshots of the disclosed smoke game, copy 1 of 980607 (`saved_smokes/round32_fixc_smoke/walk13/on/capture/
fixtures`), never through the map. P8 uses synthetic records. During every test in this file, opening any path under
`runs/round32_phase1/phase1_mac` raises. No test runs Check 2.

Conventions the builder follows (the brief leaves these open; each is a reading chosen here):

C1 Exact list. `round32/phase2_map.md` holds exactly one fenced block whose info string is `exact-fields`. It has one
   snapshot path per line in `round32_capture` key form (`game/hand_size`) and no blank or comment lines.
   `round32_p2_map.EXACT_FIELDS` is a list equal to it, in the same order.
C2 Parts. `public` is one expanded public record `{path: value}`, as `round32_capture.split(snapshot)[0]` and
   `record_state(doc, None, i)[0]` return it. `hidden` is `split(snapshot)[1]` (`{"tree", "perm"}`).
C3 Descriptor (A4 item 9). It has these keys and no other key. Every key is required at every level except
   "cells", which A4 item 9 makes optional ("may also send"); its cells identify results only:
     {"token": str, "shape": "shop" | "pack_shop" | "pack_tag", "kind": "a" | "b" | "c", "visit": int,
      "rule": str | None, "candidate": ACTION | None, "first_action": ACTION, "rr78": RR78 | None,
      "cells": [str] (optional)}
     ACTION = {"type": a `jackdaw.engine.actions` class name, "entity_sid": int | None, "target_sids": [int]}
     RR78   = {"rerolls": int, "next": "reroll" | "trade" | "stop:<reason>", "sell_sid": int | None,
               "buy_sid": int | None}
   Sort ids in a descriptor are the captured ids of the public record. `token` is the opaque routing token.
C4 `draw_seed` is `round32-p2-<BANK>:<draw>` (A3 item 6).
C5 Errors. `Unsupported(reason)` and `Unscorable(reason)` carry the reason as `args[0]`. A malformed `public` or
   descriptor (an unknown or a missing key at any level) raises `Unsupported` or a `ValueError`, and the message
   names the key.
C6 `Rebuilt`: `.game` is a `jackdaw.core.game.Game`; `.ids` maps every captured `sort_id` in `public` to its canonical
   id; `.approximations` is a list; `.descriptor` is the input descriptor with every sort id it carries
   (`entity_sid`, `target_sids`, `sell_sid`, `buy_sid` in the first action, the candidate and RR78) replaced by its
   canonical id. The rebuilt game's `run.seed` starts with `draw_seed` (A3 item 6 encodes the run seed from the draw
   string). A reference must match exactly one public card; zero or two matches raise Unsupported or ValueError.
C7 `round32_rr_bare.fire(game, deal, visit, rerolls=0, recorded=None, *, exact_history=False)` steps `game` and
   returns a `Firing`. `exact_history=True` turns off the private-history guard (A3 item 2) and is passed only for a
   full lossless snapshot, whose consumable history is real (Check 1 on a fixture, and the P7 tests here). The default
   keeps the guard on, as scoring and Check 2 need. The scoring path cannot turn it off: `fire` raises ValueError,
   naming exact_history and stepping nothing, when `exact_history=True` meets a game whose `run.seed` starts with
   "round32-p2-" (an analysis seed, C6). The marker is in the game state, so it survives `to_dict` and `from_dict`.
   The `Firing` has:
     .evals    one mapping per R evaluation k: {"outcome": R's outcome, "eligible": [[sell_sid, buy_sid], ...],
               "chosen": [sell_sid, buy_sid] | None, "next": "reroll" | "trade" | "stop:<reason>"}
     .actions  one {"action": the `jackdaw.engine.actions` object stepped, "entity_sid": int | None} per step
     .hashes   `game.state_hash()` after each step
     .stop     a `replacement_rule.RR_STOPS` value ("" on a refusal)
     .refusal  None, or the reason a guard refused. A refused recorded decision steps nothing and names its frozen
               guard ("cap5", "cash_joker", "reserve"). A private-history refusal is "private history"; at the first
               evaluation it steps nothing, and later it keeps the evaluations, actions and hashes before it.
   `recorded` is {"next", "sell_sid", "buy_sid"}, as in RR78 without "rerolls".
C8 `round32_replay_gate`:
     compare_evaluation(firing, k, r_pairs, got, ids) -> {"status": "equal" | "mismatch" | "unavailable",
                                                          "fields": [str]}
       firing: one archived `rr_firings` entry; r_pairs: the archived `r_pairs` rows (any firing, any k);
       got: `Firing.evals[k]` plus "legs": [sell_sid, buy_sid] of the executed trade, or None;
       ids: captured -> canonical `sort_id` (`Rebuilt.ids`).
     compare_check1(fixture, initial_hash, firing) -> {"status": "equal" | "mismatch", "fields": [str]}
     gate_verdict(expected_evals, check2, expected_firings, check1, fresh, fresh_results) ->
         {"pass": bool, "failures": [...], "incomplete": [...], "exception_evaluations": [[firing key, k], ...],
          "fresh_set": {"definition": str, "population_size": int, "members": [[firing key, k], ...]},
          "a5_note": str, ...}
       expected_evals: [(firing key, k)]; check2 and fresh_results: [{"firing", "k", "status", "exception"}] with
       status equal, mismatch, unavailable, unscorable or ambiguous, and "exception" (optional, default False) true
       where A5's Check 2 Fortune Teller exception applied; expected_firings: [firing key]; check1:
       [{"firing", "status"}] with status equal, mismatch or unavailable; fresh: what `fresh_set` returned.
       "a5_note" names firing 1:980607:16:111 as the trigger seen before A5 and states that the coordinator saw its
       Fortune Teller "pair statistics" (A5 Freeze reading 3).
     fresh_set(records, replay_list, disclosed) -> {"members": [[firing key, k], ...], "population_size": int,
                                                    "definition": str}   (A5 option (ii), Freeze readings 1, 2)
       records: the records documents (`round32-records-v1`) of the accepted Phase 1 games; replay_list: the rows of
       `rr78_replay20.tsv` (dicts with "copy" and "deal"); disclosed: (copy, deal) pairs. The population is every
       evaluation k of every `rr_firings` entry whose decision row (`evals[k]["decision_row"]` into `decisions`) has
       ante 4-8 and a board ("board" keys) holding neither Fortune Teller nor Satellite, whose `r_pairs` rows at
       (firing, k) include a buy_key of Fortune Teller or Satellite, outside the replay games and the disclosed
       copy-deals. Members are the first 20 (or all) by ascending SHA-256 hex of `round32-a5-fresh-v1:<firing key>:<k>`.
       It prints nothing.
     check2_fire(game, deal, visit, rerolls=0, recorded=None) -> Firing: Check 2 mode (A5): R trials whose board
       holds Fortune Teller or Satellite run at the reconstructed usage and are reported on merit, and a recorded
       trade buying either is executed. It raises ValueError on a game whose run seed is not the Check 2 draw
       (`round32-p2-A:0`, alone or followed by ":"). Construction that keeps scoring out of Check 2 mode: the mode
       exists only in round32_replay_gate, which the scoring modules (round32_p2_map, round32_p2_check,
       round32_rr_bare) never import, and `round32_rr_bare.fire` has no parameter beyond C7's.
     run(*, verdict, capture, replay_list, campaign_log) reads only under its arguments and the repository.
       The frozen row is the last `campaign_log` row (TSV, header ts, phase, decision, why, evidence, result) with
       phase "freeze" whose decision holds `gate_head=<40 hex>` and `map_sha256=<64 hex>`. `run` raises, writing
       nothing, when that row is absent, when `git rev-parse HEAD` of the repository differs from gate_head (message
       names "head"), or when the sha256 of `round32/phase2_map.md` differs from map_sha256 (names "map"). It raises,
       naming the file and writing nothing, when the verdict file or the start marker `<verdict>.started` exists.
       Otherwise it writes the start marker, computes in memory, prints no firing key, and writes the verdict once,
       through a temporary file in the verdict's folder renamed onto `verdict` as its last write. The verdict JSON
       holds at least "pass", "failures" and "incomplete". A fixture or record absent under `capture` is an
       unavailable (incomplete) comparison, not an exception.
C9 `round32_rr_bare.ao_apply(game)` steps AO v1 on `game` and returns the list of `SwapJokersLeft` actions it stepped:
   the board ends in `joker_order_rule.target(board)`'s order, and a no-op board (`noop_reason`) returns [].

Readings of the brief, stated where they bind:
- P1. `rebuild` never receives the hidden part. A leak can only come through shared state or files, so before each
  rebuild the test calls `scorable` with the mutated hidden part, feeds `rebuild` the public part split again from the
  mutated snapshot, and refuses any file open inside `rebuild` after one warm-up call.
- P2. The rebinding replaces each `sort_id` by `Rebuilt.ids`, then re-sorts the deck and discard by canonical text,
  as `split` does.
- P4. Every top-level path a shop state carries is required. Nested keys are required where
  `round32_capture.public_schema_failures` flags their absence.
- P5. `current_round/most_played_poker_hand` is exact only at a shop immediately after a Boss (A3 items 1 and 6), so
  its mutation is checked only there. A missing input (a public path, the descriptor's visit, an exact hidden field)
  is a "reconstruction gap" result, not an exception (A3 item 1).
- P6. The forbidden classes are tested as key names at every descriptor level.
- P8. An archived evaluation's eligible set is complete when its `r_pairs` rows number `pairs_legal` minus the
  `inel_*` counts (`replacement_rule.evaluate`). A gate verdict passes only with exactly 49 expected evaluations and 20
  expected firings.
- P7 and P10 meet at visit 16 of the smoke game: Fortune Teller is offered and eligible at k = 0. A3 (which binds
  above the brief) ties the Fortune Teller rule to draws and Check 2, where the history is fabricated, and runs Check 1
  on the full fixture, where it is real. So P7 passes `exact_history=True` and reproduces visit 16, and P10 shows the
  default refuses it.
- P10. The Fool cannot reach `fire` (RR78 never uses a consumable), so its half of P10 is tested in P4 on `rebuild`.
- A5 v3 (FROZEN) replaces A3 item 2's first paragraph. Scoring keeps the trial clause (P10 unchanged). Check 2 runs
  such trials on merit through `check2_fire`; a Check 2 decision state holding Fortune Teller or Satellite stays
  unscorable through `rebuild` (P4). The gate also needs A5's fresh validation set (`fresh_set`, `gate_verdict`).
"""
from __future__ import annotations

import copy
import functools
import gzip
import hashlib
import importlib
import json
import os
import random
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import public_view as pv  # noqa: E402
import replacement_rule as rr  # noqa: E402
import round32_capture as rc  # noqa: E402
from jackdaw.core.game import Game, _from_json  # noqa: E402
import joker_order_rule as jor  # noqa: E402
from jackdaw.engine.actions import (BuyCard, NextRound, OpenBooster, Reroll, SelectBlind, SellCard,  # noqa: E402
                                    SwapJokersLeft)

HOME = Path.home() / "personal_projects" / "balatro_rl"
DEV_DIR = HOME / "archive" / "round24" / "replay_c2" / "exits"
SMOKE_FIXTURES = (HOME / "runs" / "round32_phase1" / "saved_smokes" / "round32_fixc_smoke" / "walk13" / "on" / "capture"
                  / "fixtures" / "shop13c_s1+ov2_980607.json.gz")
PRODUCTION = os.path.join("round32_phase1", "phase1_mac")
MAP_MD = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "phase2_map.md"
REPLAY_LIST = ROOT / "notes" / "decisions" / "rust_port" / "round32" / "lists" / "rr78_replay20.tsv"
SEED = "round32-p2-A:0"
DEV_FILES = 15
PRIVATE_JOKERS = ("j_fortune_teller", "j_satellite")
HELPER_TYPES = {rc.REROLL: "Reroll", rc.SELL_JOKER: "SellCard", rc.BUY: "BuyCard"}
A3_EXACT = ("game/hand_size", "game/joker_slots", "game/consumable_slots", "game/bankrupt_at", "game/interest_amount",
            "game/probabilities_normal", "game/round", "game/hands_played", "game/first_shop_buffoon",
            "current_round/voucher", "current_round/reroll_cost_increase", "current_round/most_played_poker_hand",
            "round_resets/hands", "round_resets/discards", "round_resets/blind_ante", "round_resets/reroll_cost",
            "round_resets/temp_handsize", "round_resets/temp_reroll_cost")
POST_BOSS_ONLY = ("current_round/most_played_poker_hand",)
RESULT_KEYS = {"ok", "reason", "mismatch_fields"}

# ------------------------------------------------------------------------------------------------ file guard
_GUARD = {"firewall": False, "deny_all": False, "opened": [], "writes": None}
_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND


def _record_write(event, args) -> None:
    if event == "os.rename":
        _GUARD["writes"].append(("rename", os.fsdecode(args[0]), os.fsdecode(args[1])))
    elif event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        mode, flags = args[1], args[2] if len(args) > 2 else 0
        writing = any(c in mode for c in "wax+") if isinstance(mode, str) else bool((flags or 0) & _WRITE_FLAGS)
        path = os.fsdecode(args[0])
        if writing and not path.endswith(".pyc") and "__pycache__" not in path:
            _GUARD["writes"].append(("write", path, None))


def _audit(event, args):
    if _GUARD["writes"] is not None:
        _record_write(event, args)
    if event != "open" or not (_GUARD["firewall"] or _GUARD["deny_all"]):
        return
    p = args[0] if args else None
    if not isinstance(p, (str, bytes, os.PathLike)):
        return
    s = os.fsdecode(p)
    if _GUARD["deny_all"]:
        _GUARD["opened"].append(s)
        raise PermissionError(f"P1: rebuild opened {s}; it reads only its arguments")
    if PRODUCTION in s:
        raise PermissionError(f"A3 item 1 firewall: a stage 1 test opened the Phase 1 production path {s}")


sys.addaudithook(_audit)


@pytest.fixture(autouse=True)
def _firewall():
    _GUARD["firewall"] = True
    try:
        yield
    finally:
        _GUARD["firewall"] = False
        _GUARD["deny_all"] = False
        _GUARD["writes"] = None


# ------------------------------------------------------------------------------------------------ stage 1 modules
BEHAVIOUR = {
    "P1": "rebuild's output must not change when only the hidden partition changes",
    "P2": "split(rebuilt state) must equal the input public part after the canonical sort_id rebinding",
    "P3": "rebuild must be deterministic, pair both arms of one draw and vary the deck across draws",
    "P4": "rebuild must fail closed on pack shapes, private history and malformed input",
    "P5": "scorable must flag every exact field of the frozen map as a reconstruction gap",
    "P6": "the descriptor allowlist must refuse capture identities and keep rebuild independent of them",
    "P7": "fire must reproduce recorded firings on a bare Game and refuse recorded decisions its guards fail",
    "P8": "the replay gate's comparators and verdict must fail or mark incomplete every deviation",
    "P9": "rebuild plus a short simulation must leave the input artifact and the process RNG states unchanged",
    "P10": "a Fortune Teller trial board must surface as a 'private history' refusal from fire",
    "A3.6": "rebuild must assign canonical sort ids by A3 item 6 and be invariant to the captured ids",
    "GATE": "the gate script must refuse a run off the frozen row or after a start, and write one atomic verdict",
    "AO": "ao_apply must step AO v1's swaps on a bare Game and return them",
    "EXH": "fire must refuse exact_history=True on a rebuilt (analysis-seed) game",
    "A5": "Check 2 mode must score Fortune Teller trials on merit, out of the scoring path's reach",
    "A5-fresh": "the fresh validation set must be the frozen population, hash order and cut, and bind the verdict",
}


def _need(prop: str, module: str, *names: str):
    try:
        m = importlib.import_module(module)
    except Exception as e:  # noqa: BLE001
        pytest.fail(f"{prop}: scripts/{module}.py cannot be imported ({type(e).__name__}: {e}); {BEHAVIOUR[prop]}",
                    pytrace=False)
    missing = [n for n in names if not hasattr(m, n)]
    if missing:
        pytest.fail(f"{prop}: {module} lacks {missing}; {BEHAVIOUR[prop]}", pytrace=False)
    return m


# ------------------------------------------------------------------------------------------------ development data
@functools.lru_cache(maxsize=None)
def _dev_paths() -> tuple[Path, ...]:
    return tuple(sorted(DEV_DIR.glob("*.json.gz")))


def _need_dev() -> None:
    if not _dev_paths():
        pytest.skip(f"Round 24 development states absent ({DEV_DIR})")


@functools.lru_cache(maxsize=None)
def _dev_file(i: int) -> dict:
    return json.load(gzip.open(_dev_paths()[i]))


def _dev_states(files: int = DEV_FILES):
    """(deal, exit) for every exit of the first `files` development files, in file order."""
    for i in range(min(files, len(_dev_paths()))):
        doc = _dev_file(i)
        for ex in doc["exits"]:
            yield int(doc["deal"]), ex


def _snap(ex: dict, dollars: int | None = None) -> dict:
    s = copy.deepcopy(ex["snapshot"])
    if dollars is not None:
        s["game"]["dollars"] = int(dollars)
    return s


def _game(snapshot: dict) -> Game:
    return Game.from_dict(_from_json(copy.deepcopy(snapshot)))


def _held(d: dict) -> set[str]:
    return {str(c.get("center")) for c in d["areas"]["jokers"]}


def _private(pub: dict) -> bool:
    return any(str(c.get("center")) in PRIVATE_JOKERS for c in pub.get("areas/jokers") or [])


def _sellable(g: Game) -> list[int]:
    return sorted({int(a.card_index) for a in g.legal_actions() if type(a).__name__ == "SellCard" and a.area == "jokers"})


def _eligible(d: dict, g: Game) -> list[dict]:
    """R's eligible pairs (`replacement_rule.ineligible`, frozen) with sellable read from SellCard(area='jokers')."""
    stone = pv.owns_stone(g, list(g.hand))
    out = []
    for i in _sellable(g):
        for k, c in enumerate(d["areas"]["shop_jokers"]):
            if rr.is_joker_offer(c) and not rr.ohr.is_negative(c) and not rr.ineligible(d, i, c, stone, rr.CONFIG):
                out.append({"i": i, "slot": k, "sell_sid": int(d["areas"]["jokers"][i]["sort_id"]),
                            "buy_sid": int(c["sort_id"]), "buy_key": str(c["center"]),
                            "sell_key": str(d["areas"]["jokers"][i]["center"])})
    return out


def _full(d: dict) -> bool:
    return len(d["areas"]["jokers"]) >= int(d["game"]["joker_slots"])


def _desc(visit: int = 1, *, kind: str = "a", shape: str = "shop", token: str = "u-0001", first=None, rr78=None,
          rule=None, candidate=None) -> dict:
    return {"token": token, "shape": shape, "kind": kind, "visit": int(visit), "rule": rule, "candidate": candidate,
            "first_action": first or {"type": "NextRound", "entity_sid": None, "target_sids": []},
            "rr78": rr78, "cells": []}


def _out(rb) -> tuple:
    g = rb.game
    return (rc.canon(g.to_dict()), [repr(a) for a in g.legal_actions()], sorted((int(k), int(v)) for k, v in rb.ids.items()),
            repr(list(rb.approximations)))


def _deck(g: Game) -> list[int]:
    return [int(c["sort_id"]) for c in g.to_dict()["areas"]["deck"]]


def _sids(v) -> list[int]:
    out = []
    if isinstance(v, dict):
        if isinstance(v.get("sort_id"), int):
            out.append(int(v["sort_id"]))
        for x in v.values():
            out += _sids(x)
    elif isinstance(v, list):
        for x in v:
            out += _sids(x)
    return out


def _rebind(v, ids: dict):
    if isinstance(v, dict):
        return {k: (ids[x] if k == "sort_id" and isinstance(x, int) else _rebind(x, ids)) for k, x in v.items()}
    if isinstance(v, list):
        return [_rebind(x, ids) for x in v]
    return v


def _post_boss(pub: dict) -> bool:
    _, cell = rc.next_blind_of({"round_resets": {"ante": pub["round_resets/ante"],
                                                 "blind_states": pub["round_resets/blind_states"]}})
    return bool(cell) and cell.endswith("_Small") and int(pub["round_resets/ante"]) > 1


def _other(v):
    if isinstance(v, bool):
        return not v
    if isinstance(v, int):
        return v + 1
    if isinstance(v, float):
        return v + 1.5
    if isinstance(v, str):
        return v + "~"
    if v is None:
        return 7
    if isinstance(v, dict):
        return {**v, "zz_mutated": 1}
    return list(v) + [0]


def _at(obj, path: tuple):
    for k in path:
        obj = obj[k]
    return obj


def _leaves(v, p: tuple = ()):
    if isinstance(v, dict) and v:
        for k, x in v.items():
            yield from _leaves(x, p + (k,))
    elif isinstance(v, list) and v:
        for i, x in enumerate(v):
            yield from _leaves(x, p + (i,))
    else:
        yield p


def _dict_nodes(v) -> list[tuple]:
    """One (path, dict) per distinct (index-free path, key set): every dict level of `v`, with repeated list members
    of the same shape taken once."""
    seen, out = set(), []

    def walk(x, p):
        if isinstance(x, dict):
            sig = (tuple("*" if isinstance(s, int) else s for s in p), tuple(sorted(x)))
            if sig not in seen:
                seen.add(sig)
                out.append((p, x))
            for k, y in x.items():
                walk(y, p + (k,))
        elif isinstance(x, list):
            for i, y in enumerate(x):
                walk(y, p + (i,))

    walk(v, ())
    return out


def _refused(fn, m, key: str) -> str | None:
    """None when fn() raised Unsupported or a ValueError naming `key`; else what happened."""
    try:
        fn()
    except (m.Unsupported, ValueError) as e:
        return None if key in str(e) else f"refused without naming {key!r}: {e!r:.120}"
    except Exception as e:  # noqa: BLE001
        return f"raised {type(e).__name__} (not Unsupported or ValueError): {e!r:.120}"
    return "accepted"


def _reason(e: BaseException) -> str | None:
    return getattr(e, "reason", None) or (e.args[0] if e.args else None)


def _find(pred, files: int | None = None):
    """The first (deal, exit) of the development files for which pred(deal, exit) is true."""
    n = len(_dev_paths()) if files is None else files
    for deal, ex in _dev_states(n):
        if pred(deal, ex):
            return deal, ex
    return None


def _public_doc(pub: dict, copy_: int, deal: int, step: int = 10) -> dict:
    blobs = {rc.sha(v): rc.jsonable(v) for v in pub.values()}
    return {"schema": rc.SCHEMA + "/public", "copy": copy_, "deal": deal,
            "records": [{"key": [copy_, deal, step, 0, "a"], "parts": {k: rc.sha(v) for k, v in pub.items()}}],
            "blobs": blobs}


def _write_public(dirpath: Path, name: str, doc: dict) -> Path:
    d = dirpath / "public"
    d.mkdir(parents=True, exist_ok=True)
    p = d / name
    p.write_bytes(gzip.compress(json.dumps(doc, separators=(",", ":")).encode(), mtime=0))
    return p


# ------------------------------------------------------------------------------------------------ P1
def _p1_states() -> list[tuple[int, dict]]:
    picks = [next(_dev_states(1))]
    castle = _find(lambda d, ex: "j_castle" in _held(ex["snapshot"]) and not _private(rc.split(ex["snapshot"])[0]))
    if castle:
        picks.append(castle)
    return picks


def test_p1_rebuild_ignores_every_hidden_leaf():
    """P1: for each development state, every hidden leaf from `round32_capture.split` is mutated alone, then all at
    once. Before each rebuild the checker sees the mutated hidden part (a shared cache would leak it), the public part
    is split again from the mutated snapshot, and rebuild may open no file. The canonical state, legal actions, ids and
    approximations must stay byte-identical."""
    m = _need("P1", "round32_p2_map", "rebuild")
    chk = _need("P1", "round32_p2_check", "scorable")
    _need_dev()
    for deal, ex in _p1_states():
        pub, hid = rc.split(ex["snapshot"])
        d = _desc(ex["visit"])
        base = _out(m.rebuild(copy.deepcopy(pub), copy.deepcopy(d), SEED))

        def guarded(public):
            _GUARD["deny_all"], _GUARD["opened"] = True, []
            try:
                return _out(m.rebuild(public, copy.deepcopy(d), SEED))
            except PermissionError:
                pytest.fail(f"P1: rebuild opened {_GUARD['opened']} (deal {deal}); it reads only its arguments")
            finally:
                _GUARD["deny_all"] = False

        assert guarded(copy.deepcopy(pub)) == base, f"P1: two rebuilds of one input differ (deal {deal})"
        paths = list(_leaves(hid))
        assert len(paths) > 100, f"P1 test construction: only {len(paths)} hidden leaves (deal {deal})"
        variants = []
        for p in paths:
            h = copy.deepcopy(hid)
            if p[0] == "perm":
                if len(p) != 3 or len(_at(h, p[:-1])) < 2:
                    continue
                lst = _at(h, p[:-1])
                j = (p[-1] + 1) % len(lst)
                lst[p[-1]], lst[j] = lst[j], lst[p[-1]]
            else:
                _at(h, p[:-1])[p[-1]] = _other(_at(h, p))
            variants.append(("/".join(map(str, p)), h))
        everything = copy.deepcopy(hid)
        for p in paths:
            if p[0] == "tree":
                _at(everything, p[:-1])[p[-1]] = _other(_at(everything, p))
        for lst in everything["perm"].values():
            lst.reverse()
        variants.append(("every hidden leaf at once", everything))
        changed = []
        for name, h in variants:
            pub2 = rc.split(rc.reassemble(pub, h))[0]
            assert rc.canon(pub2) == rc.canon(pub), f"P1 test construction: mutating {name} changed the public part"
            try:
                chk.scorable(copy.deepcopy(pub), copy.deepcopy(h), copy.deepcopy(d))
            except Exception:  # noqa: BLE001
                pass
            if guarded(pub2) != base:
                changed.append(name)
        assert not changed, (f"P1: rebuild's output changed when only the hidden partition changed (deal {deal}, visit "
                             f"{ex['visit']}): {len(changed)} of {len(variants)} variants, first {changed[:8]}")


# ------------------------------------------------------------------------------------------------ P2
def test_p2_rebuilt_state_splits_back_to_its_public_part():
    """P2: on every development state of the first 15 files (Fortune Teller or Satellite boards excluded: P4),
    split(rebuilt state) is the input public part, compared as one whole canonical record after the canonical
    rebinding, and `ids` maps every captured sort_id one-to-one."""
    m = _need("P2", "round32_p2_map", "rebuild")
    _need_dev()
    bad, n = [], 0
    for deal, ex in _dev_states():
        pub, _ = rc.split(ex["snapshot"])
        if _private(pub):
            continue
        n += 1
        tag = f"deal {deal} visit {ex['visit']}"
        try:
            rb = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), SEED)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{tag}: rebuild raised {e!r:.100}")
            continue
        sids = _sids(pub)
        ids = {int(k): int(v) for k, v in rb.ids.items()}
        if set(ids) != set(sids) or len(set(ids.values())) != len(ids):
            bad.append(f"{tag}: ids is not a one-to-one map of the {len(sids)} captured sort_ids")
            continue
        want = _rebind(pub, ids)
        for path in rc.MULTISET_PATHS:
            key = rc._key(path)
            if key in want:
                want[key] = sorted(want[key], key=rc.canon)
        got = rc.split(rb.game.to_dict())[0]
        if rc.canon(got) != rc.canon(want):
            diff = sorted(k for k in set(got) | set(want) if rc.canon(got.get(k)) != rc.canon(want.get(k)))
            bad.append(f"{tag}: public paths differ {diff[:6]}")
    assert n >= 50, f"P2 test construction: only {n} development states"
    assert not bad, f"P2: {len(bad)} of {n} rebuilt states do not split back to their public part; first {bad[:5]}"


# ------------------------------------------------------------------------------------------------ P3
def _p3_states() -> list[tuple[int, dict]]:
    out = []
    for deal, ex in _dev_states(4):
        pub, _ = rc.split(ex["snapshot"])
        if not _private(pub) and len({rc.canon({k: v for k, v in c.items() if k != "sort_id"})
                                      for c in pub["areas/deck"]}) > 5:
            out.append((deal, ex))
        if len(out) == 3:
            break
    return out


def test_p3_deterministic_paired_and_draw_dependent():
    """P3: the same inputs give the same state_hash; two arms of one draw (descriptors differing only in their routing
    token) get the same rebuilt state and deck permutation; draws A:0, A:1, A:2 and B:0 differ pairwise in deck
    order."""
    m = _need("P3", "round32_p2_map", "rebuild")
    _need_dev()
    states = _p3_states()
    assert len(states) == 3, "P3 test construction: fewer than 3 development states"
    for deal, ex in states:
        pub, _ = rc.split(ex["snapshot"])
        tag = f"deal {deal} visit {ex['visit']}"
        a1 = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"], token="arm-control"), SEED)
        a2 = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"], token="arm-control"), SEED)
        b = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"], token="arm-treatment"), SEED)
        assert a1.game.state_hash() == a2.game.state_hash(), f"P3: same inputs, different state_hash ({tag})"
        assert _deck(a1.game) == _deck(b.game), f"P3: the two arms of one draw got different deck orders ({tag})"
        assert rc.canon(a1.game.to_dict()) == rc.canon(b.game.to_dict()), \
            f"P3: the two arms of one draw got different rebuilt states ({tag})"
        draws = ["round32-p2-A:0", "round32-p2-A:1", "round32-p2-A:2", "round32-p2-B:0"]
        decks = {s: _deck(m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), s).game) for s in draws}
        same = [(x, y) for i, x in enumerate(draws) for y in draws[i + 1:] if decks[x] == decks[y]]
        assert not same, f"P3: different draws gave the same deck order ({tag}): {same}"


_P3_CHILD = """
import json, sys
sys.path.insert(0, sys.argv[1])
import round32_p2_map as m
args = json.load(open(sys.argv[2]))
print(json.dumps([m.rebuild(a["public"], a["descriptor"], a["seed"]).game.state_hash() for a in args]))
"""


def test_p3_state_hash_is_the_same_in_another_process(tmp_path):
    """P3: the checker and the scoring worker are separate processes, so the rebuilt state_hash must not depend on the
    process (string hash randomization): two child processes with different PYTHONHASHSEED agree with this one."""
    m = _need("P3", "round32_p2_map", "rebuild")
    _need_dev()
    args = []
    for _, ex in _p3_states()[:2]:
        args.append({"public": rc.split(ex["snapshot"])[0], "descriptor": _desc(ex["visit"]), "seed": SEED})
    here = [m.rebuild(copy.deepcopy(a["public"]), copy.deepcopy(a["descriptor"]), a["seed"]).game.state_hash()
            for a in args]
    inp = tmp_path / "p3_inputs.json"
    inp.write_text(json.dumps(args))
    for hs in ("0", "4242"):
        env = {**os.environ, "PYTHONHASHSEED": hs}
        r = subprocess.run([sys.executable, "-c", _P3_CHILD, str(ROOT / "scripts"), str(inp)], env=env,
                           capture_output=True, text=True, timeout=600)
        assert r.returncode == 0, f"P3: the child process failed (PYTHONHASHSEED={hs}): {r.stderr[-400:]}"
        assert json.loads(r.stdout.strip().splitlines()[-1]) == here, \
            f"P3: state_hash differs in a process with PYTHONHASHSEED={hs}"


# ------------------------------------------------------------------------------------------------ P4
def _opened_pack_public() -> dict:
    _, ex = next(_dev_states(1))
    g = _game(_snap(ex, dollars=100))
    g.step(next(a for a in g.legal_actions() if isinstance(a, OpenBooster)))
    d = rc.jsonable(g.to_dict())
    assert d["phase"] == "pack_opening" and d["pack"]["return_phase"] == "shop", "P4 test construction: no open pack"
    return rc.split(d)[0]


def test_p4_pack_shapes_are_unsupported():
    """P4: a pack opened from the shop and a pack opened by a tag (the same pack returning to blind select) raise
    Unsupported, whatever shape the descriptor declares."""
    m = _need("P4", "round32_p2_map", "rebuild", "Unsupported")
    _need_dev()
    shop_pack = _opened_pack_public()
    tag_pack = copy.deepcopy(shop_pack)
    tag_pack["pack"]["return_phase"] = "blind_select"
    for name, pub in (("shop pack", shop_pack), ("tag pack", tag_pack)):
        assert not rc.public_schema_failures(pub), f"P4 test construction: the {name} fails the public schema"
        for shape in ("shop", "pack_shop" if name == "shop pack" else "pack_tag"):
            with pytest.raises(m.Unsupported):
                m.rebuild(copy.deepcopy(pub), _desc(1, shape=shape), SEED)


def _satellite_snapshot() -> dict:
    hit = _find(lambda d, ex: _full(ex["snapshot"]) and any(c["center"] == "j_satellite"
                                                             for c in ex["snapshot"]["areas"]["shop_jokers"]))
    assert hit, "P4 test construction: no development state offers Satellite"
    g = _game(_snap(hit[1], dollars=100))
    d = g.to_dict()
    i = next(i for i in _sellable(g) if d["areas"]["jokers"][i]["center"] not in PRIVATE_JOKERS)
    g.step(SellCard(area="jokers", card_index=i))
    k = next(k for k, c in enumerate(g.to_dict()["areas"]["shop_jokers"]) if c["center"] == "j_satellite")
    g.step(BuyCard(shop_index=k))
    d = rc.jsonable(g.to_dict())
    assert d["phase"] == "shop" and "j_satellite" in _held(d), "P4 test construction: Satellite not held"
    return d


def test_p4_fortune_teller_or_satellite_held_is_private_history():
    """P4: an anchor holding Fortune Teller (a development state) or Satellite (bought by engine steps from one)
    raises Unscorable("private history")."""
    m = _need("P4", "round32_p2_map", "rebuild", "Unscorable")
    _need_dev()
    ft = _find(lambda d, ex: "j_fortune_teller" in _held(ex["snapshot"]))
    assert ft, "P4 test construction: no development state holds Fortune Teller"
    for name, snap, visit in (("Fortune Teller", ft[1]["snapshot"], ft[1]["visit"]),
                              ("Satellite", _satellite_snapshot(), 1)):
        with pytest.raises(m.Unscorable) as e:
            m.rebuild(rc.split(snap)[0], _desc(visit), SEED)
        assert _reason(e.value) == "private history", f"P4: {name} held gave reason {_reason(e.value)!r}"


def test_p4_recorded_use_of_the_fool_is_private_history():
    """P4: a descriptor whose recorded first decision uses The Fool (UseConsumable on a held Fool, BuyAndUse of a
    shop Fool) raises Unscorable("private history"); the same state with a NextRound first action rebuilds."""
    m = _need("P4", "round32_p2_map", "rebuild", "Unscorable")
    _need_dev()
    for area, kind in (("consumables", "UseConsumable"), ("shop_jokers", "BuyAndUse")):
        hit = _find(lambda d, ex: any(c["center"] == "c_fool" for c in ex["snapshot"]["areas"][area])
                    and not _private(rc.split(ex["snapshot"])[0]))
        assert hit, f"P4 test construction: no development state has The Fool in {area}"
        deal, ex = hit
        pub = rc.split(ex["snapshot"])[0]
        sid = next(int(c["sort_id"]) for c in ex["snapshot"]["areas"][area] if c["center"] == "c_fool")
        m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), SEED)
        fool = {"type": kind, "entity_sid": sid, "target_sids": []}
        with pytest.raises(m.Unscorable) as e:
            m.rebuild(copy.deepcopy(pub), _desc(ex["visit"], first=fool), SEED)
        assert _reason(e.value) == "private history", f"P4: {kind} of The Fool gave reason {_reason(e.value)!r}"


def test_p4_unknown_or_missing_public_key_at_any_level_is_refused():
    """P4: an unknown key added at every dict level of the public record, a missing top-level path, and a missing
    nested key that the frozen public schema requires each raise Unsupported or ValueError naming the key. The state
    holds Castle, so a held per-round target is among the required paths."""
    m = _need("P4", "round32_p2_map", "rebuild", "Unsupported")
    _need_dev()
    hit = _find(lambda d, ex: "j_castle" in _held(ex["snapshot"]) and not _private(rc.split(ex["snapshot"])[0]))
    assert hit, "P4 test construction: no development state holds Castle"
    deal, ex = hit
    pub = rc.split(ex["snapshot"])[0]
    assert "current_round/castle_card" in pub
    d = _desc(ex["visit"])
    m.rebuild(copy.deepcopy(pub), copy.deepcopy(d), SEED)
    bad = []
    for path, node in _dict_nodes(pub):
        x = copy.deepcopy(pub)
        _at(x, path)["zz_unknown_key"] = 1
        why = _refused(lambda: m.rebuild(x, copy.deepcopy(d), SEED), m, "zz_unknown_key")
        if why:
            bad.append(f"unknown key at {path or 'top level'}: {why}")
        for key in list(node):
            y = copy.deepcopy(pub)
            del _at(y, path)[key]
            if path and not rc.public_schema_failures(y):
                continue
            why = _refused(lambda: m.rebuild(y, copy.deepcopy(d), SEED), m, str(key))
            if why:
                bad.append(f"missing {key!r} at {path or 'top level'}: {why}")
    assert not bad, f"P4: {len(bad)} malformed public records were not refused; first {bad[:6]}"


def _full_descriptor(ex: dict) -> dict:
    s = ex["snapshot"]["areas"]
    sell, buy = int(s["jokers"][0]["sort_id"]), int(s["shop_jokers"][0]["sort_id"])
    return _desc(ex["visit"], rule="K1", candidate={"type": "BuyCard", "entity_sid": buy, "target_sids": []},
                 rr78={"rerolls": 0, "next": "trade", "sell_sid": sell, "buy_sid": buy})


def test_p4_unknown_or_missing_descriptor_key_at_any_level_is_refused():
    """P4: on a descriptor with every level populated (candidate, first action, RR78 trade), an unknown key at any
    level and each missing required key (every key but the optional "cells") raise Unsupported or ValueError naming
    the key. A descriptor without "cells" is accepted."""
    m = _need("P4", "round32_p2_map", "rebuild", "Unsupported")
    _need_dev()
    hit = _find(lambda d, ex: ex["snapshot"]["areas"]["jokers"] and ex["snapshot"]["areas"]["shop_jokers"]
                and not _private(rc.split(ex["snapshot"])[0]))
    deal, ex = hit
    pub = rc.split(ex["snapshot"])[0]
    full = _full_descriptor(ex)
    m.rebuild(copy.deepcopy(pub), copy.deepcopy(full), SEED)
    m.rebuild(copy.deepcopy(pub), {k: v for k, v in full.items() if k != "cells"}, SEED)
    bad = []
    for path, node in _dict_nodes(full):
        x = copy.deepcopy(full)
        _at(x, path)["zz_unknown_key"] = 1
        why = _refused(lambda: m.rebuild(copy.deepcopy(pub), x, SEED), m, "zz_unknown_key")
        if why:
            bad.append(f"unknown key at {path or 'top level'}: {why}")
        for key in list(node):
            if not path and key == "cells":
                continue
            y = copy.deepcopy(full)
            del _at(y, path)[key]
            why = _refused(lambda: m.rebuild(copy.deepcopy(pub), y, SEED), m, str(key))
            if why:
                bad.append(f"missing {key!r} at {path or 'top level'}: {why}")
    assert not bad, f"P4: {len(bad)} malformed descriptors were not refused; first {bad[:6]}"


# ------------------------------------------------------------------------------------------------ P5
def _map_exact_block() -> list[str] | None:
    if not MAP_MD.exists():
        return None
    blocks = re.findall(r"^```exact-fields[ \t]*\n(.*?)^```[ \t]*$", MAP_MD.read_text(), flags=re.S | re.M)
    if len(blocks) != 1:
        return None
    return [ln.strip() for ln in blocks[0].splitlines() if ln.strip()]


def test_p5_exact_list_is_frozen_in_the_map_and_the_code():
    """P5 (with A3 item 1): phase2_map.md holds one `exact-fields` block; round32_p2_map.EXACT_FIELDS equals it; it
    names every A3 item 1 field and every hidden round_resets field; each path is a hidden path of the development
    states, never a public one."""
    m = _need("P5", "round32_p2_map", "EXACT_FIELDS")
    _need_dev()
    block = _map_exact_block()
    assert block is not None, f"P5: {MAP_MD.relative_to(ROOT)} has no single fenced block with info string exact-fields"
    assert len(block) == len(set(block)), "P5: the map's exact list repeats a path"
    assert list(m.EXACT_FIELDS) == block, "P5: round32_p2_map.EXACT_FIELDS differs from the map file's exact list"
    missing = [p for p in A3_EXACT if p not in block]
    assert not missing, f"P5: the exact list lacks A3 item 1 fields {missing}"
    for deal, ex in list(_dev_states(3)):
        pub, hid = rc.split(ex["snapshot"])
        rr_hidden = [f"round_resets/{k}" for k in hid["tree"].get("round_resets", {})]
        assert not [p for p in rr_hidden if p not in block], \
            f"P5: hidden round_resets fields {[p for p in rr_hidden if p not in block]} are not exact"
        absent = [p for p in block if not rc._get(hid["tree"], rc._path(p))[0]]
        assert not absent, f"P5: exact paths {absent} are not hidden paths of development state deal {deal}"
        public = [p for p in block if p in pub]
        assert not public, f"P5: exact paths {public} are public"


def _check(chk, pub, hid, d) -> dict:
    res = chk.scorable(copy.deepcopy(pub), copy.deepcopy(hid), copy.deepcopy(d))
    assert isinstance(res, dict) and set(res) == RESULT_KEYS, \
        f"P5: scorable returned {res!r:.120}, not exactly the keys {sorted(RESULT_KEYS)}"
    return res


def _gap(res: dict) -> bool:
    return res["ok"] is False and res["reason"] == "reconstruction gap"


def test_p5_checker_flags_every_exact_field():
    """P5: on development states the unmutated checker passes ({"ok": True, "reason": None, "mismatch_fields": []} on
    at least 10 of the first 15 files' states). On up to 12 of them, every exact path changed or removed in the hidden
    part gives ok False, reason "reconstruction gap", with the path in mismatch_fields
    (`most_played_poker_hand` only at a shop right after a Boss)."""
    m = _need("P5", "round32_p2_map", "EXACT_FIELDS")
    chk = _need("P5", "round32_p2_check", "scorable")
    _need_dev()
    ok_states = []
    for deal, ex in _dev_states():
        pub, hid = rc.split(ex["snapshot"])
        if _private(pub):
            continue
        res = _check(chk, pub, hid, _desc(ex["visit"]))
        if res["ok"]:
            assert res == {"ok": True, "reason": None, "mismatch_fields": []}, f"P5: a passing result is {res}"
            ok_states.append((deal, ex, pub, hid))
    assert len(ok_states) >= 10, f"P5: the checker passed only {len(ok_states)} unmutated development states"
    chosen = [s for s in ok_states if _post_boss(s[2])][:4]
    chosen += [s for s in ok_states if s not in chosen][:12 - len(chosen)]
    assert any(_post_boss(s[2]) for s in chosen), "P5 test construction: no passing post-Boss development state"
    exact = list(m.EXACT_FIELDS)
    assert exact, "P5: EXACT_FIELDS is empty"
    missed = []
    for deal, ex, pub, hid in chosen:
        for p in exact:
            if p in POST_BOSS_ONLY and not _post_boss(pub):
                continue
            path = ("tree",) + rc._path(p)
            for how in ("changed", "removed"):
                h = copy.deepcopy(hid)
                if how == "changed":
                    _at(h, path[:-1])[path[-1]] = _other(_at(h, path))
                else:
                    del _at(h, path[:-1])[path[-1]]
                res = _check(chk, pub, h, _desc(ex["visit"]))
                if not (_gap(res) and p in res["mismatch_fields"]):
                    missed.append(f"{p} {how} (deal {deal} visit {ex['visit']}): {res}")
    assert not missed, f"P5: {len(missed)} exact-field changes were not a reconstruction gap; first {missed[:5]}"


def test_p5_missing_input_is_a_reconstruction_gap():
    """P5 (A3 item 1): a missing input is an unscorable result, not an exception: each top-level public path removed,
    and the descriptor's visit fact removed, give ok False with reason "reconstruction gap"."""
    _need("P5", "round32_p2_map", "EXACT_FIELDS")
    chk = _need("P5", "round32_p2_check", "scorable")
    _need_dev()
    _, ex = next(_dev_states(1))
    pub, hid = rc.split(ex["snapshot"])
    d = _desc(ex["visit"])
    bad = []
    for key in pub:
        p2 = {k: v for k, v in pub.items() if k != key}
        try:
            res = _check(chk, p2, hid, d)
        except AssertionError:
            raise
        except Exception as e:  # noqa: BLE001
            bad.append(f"public {key} removed: raised {e!r:.80}")
            continue
        if not _gap(res):
            bad.append(f"public {key} removed: {res}")
    d2 = {k: v for k, v in d.items() if k != "visit"}
    try:
        res = _check(chk, pub, hid, d2)
        if not _gap(res):
            bad.append(f"descriptor visit removed: {res}")
    except AssertionError:
        raise
    except Exception as e:  # noqa: BLE001
        bad.append(f"descriptor visit removed: raised {e!r:.80}")
    assert not bad, f"P5: {len(bad)} missing inputs were not a reconstruction gap; first {bad[:5]}"


# ------------------------------------------------------------------------------------------------ P6
FORBIDDEN = {
    "deal": ("deal", "seed", "original_deal"),
    "copy": ("copy",),
    "firing key": ("firing", "firing_key", "key"),
    "path": ("path", "archive_file", "capture_path"),
    "label": ("label", "labels"),
    "outcome": ("outcome", "r_outcome"),
    "hash": ("hash", "pre_hash", "state_hash"),
    "R statistic": ("r", "lb", "mean_new", "mean_old", "wins", "passes"),
}


def test_p6_descriptor_carrying_a_capture_identity_is_refused():
    """P6: a descriptor that carries a deal, copy, firing key, path, label, outcome, hash or R statistic, at the top
    level, in the first action or in the RR78 decision, is refused."""
    m = _need("P6", "round32_p2_map", "rebuild", "Unsupported")
    _need_dev()
    hit = _find(lambda d, ex: ex["snapshot"]["areas"]["jokers"] and ex["snapshot"]["areas"]["shop_jokers"]
                and not _private(rc.split(ex["snapshot"])[0]))
    _, ex = hit
    pub = rc.split(ex["snapshot"])[0]
    full = _full_descriptor(ex)
    m.rebuild(copy.deepcopy(pub), copy.deepcopy(full), SEED)
    bad = []
    for cls, keys in FORBIDDEN.items():
        for key in keys:
            for level in ((), ("first_action",), ("rr78",)):
                x = copy.deepcopy(full)
                _at(x, level)[key] = 980607 if cls != "path" else "capture/public/shop13c_s1+ov2_980607.json.gz"
                why = _refused(lambda: m.rebuild(copy.deepcopy(pub), x, SEED), m, key)
                if why:
                    bad.append(f"{cls} as {key!r} at {level or 'top level'}: {why}")
    assert not bad, f"P6: {len(bad)} descriptors carrying a capture identity were not refused; first {bad[:6]}"


def test_p6_rebuild_is_independent_of_deal_copy_paths_and_token(tmp_path):
    """P6: one public record loaded through `load_public` from artifacts of different copy, deal, step and path, and
    rebuilt with different routing tokens and target cells, gives identical output."""
    m = _need("P6", "round32_p2_map", "rebuild")
    _need_dev()
    _, ex = next(_dev_states(1))
    pub = rc.split(ex["snapshot"])[0]
    outs = []
    for copy_, deal, step, token, cells, where in ((1, 980607, 62, "u-1", [], "a/capture"),
                                                   (3, 123456, 7, "zz-9", ["A8_Boss"], "b/x/capture")):
        p = _write_public(tmp_path / where, f"shop13c_s{copy_}+ov2_{deal}.json.gz", _public_doc(pub, copy_, deal, step))
        loaded = rc.record_state(rc.load_public(p), None, 0)[0]
        d = {**_desc(ex["visit"], token=token), "cells": cells}
        outs.append(_out(m.rebuild(loaded, d, SEED)))
    assert outs[0] == outs[1], "P6: rebuild's output depends on the deal, copy, step, path, routing token or cells"


# ------------------------------------------------------------------------------------------------ P7
@functools.lru_cache(maxsize=None)
def _fixtures() -> tuple:
    if not SMOKE_FIXTURES.exists():
        return ()
    fx = json.load(gzip.open(SMOKE_FIXTURES))
    return tuple(fx if isinstance(fx, list) else fx["fixtures"])


def _need_fixtures() -> tuple:
    fx = _fixtures()
    if not fx:
        pytest.skip(f"saved smoke fixtures absent ({SMOKE_FIXTURES})")
    return fx


def _acts(f) -> list[tuple]:
    return [(type(a["action"]).__name__, a["entity_sid"]) for a in f.actions]


def _trace_acts(trace) -> list[tuple]:
    return [(HELPER_TYPES[int(h["type"])], h["entity_sid"]) for h in trace]


def _step_trace(g: Game, trace) -> None:
    for h in trace:
        assert int(h["type"]) == rc.REROLL, "P7 test construction: a non-reroll helper step"
        g.step(Reroll())
        assert g.state_hash() == h["hash_after"], "P7 test construction: a recorded reroll gave another hash"


def _refusal_ok(f, g: Game, before: str, guard: str) -> str | None:
    if not f.refusal or guard not in f.refusal:
        return f"refusal {f.refusal!r} does not name {guard!r}"
    if f.actions or f.hashes:
        return f"a refusal stepped {_acts(f)}"
    if g.state_hash() != before:
        return "a refusal changed the game"
    return None


def test_p7_fire_reproduces_every_smoke_fixture_firing():
    """P7: from each of the 13 fixture snapshots of copy 1 of 980607 with the original deal and visit, `fire` gives
    the recorded actions, every post-step hash, the stop, one evaluation per reroll plus the stopping one, and leaves
    the game at the last recorded hash."""
    rb = _need("P7", "round32_rr_bare", "fire")
    fixtures = _need_fixtures()
    assert len(fixtures) == 13, f"P7 test construction: {len(fixtures)} fixtures"
    bad = []
    for fx in fixtures:
        g = _game(fx["snapshot"])
        assert g.state_hash() == fx["pre_hash"], f"P7 test construction: fixture visit {fx['visit']} pre_hash"
        f = rb.fire(g, int(fx["deal"]), int(fx["visit"]), exact_history=True)
        trace = fx["helper_trace"]
        tag = f"visit {fx['visit']} ({fx['stop']}, {fx['rerolls']} rerolls)"
        if f.refusal is not None:
            bad.append(f"{tag}: refused {f.refusal!r}")
            continue
        if _acts(f) != _trace_acts(trace):
            bad.append(f"{tag}: actions {_acts(f)} != recorded {_trace_acts(trace)}")
        if list(f.hashes) != [h["hash_after"] for h in trace]:
            bad.append(f"{tag}: post-step hashes differ")
        if f.stop != fx["stop"]:
            bad.append(f"{tag}: stop {f.stop!r}")
        nexts = [e["next"] for e in f.evals]
        if nexts != ["reroll"] * int(fx["rerolls"]) + [f"stop:{fx['stop']}"]:
            bad.append(f"{tag}: evaluation decisions {nexts}")
        want_end = trace[-1]["hash_after"] if trace else fx["pre_hash"]
        if g.state_hash() != want_end:
            bad.append(f"{tag}: the game is not at the last recorded hash after fire")
    assert not bad, f"P7: {len(bad)} smoke fixture firings were not reproduced; first {bad[:4]}"


def _fixture(pred):
    hit = next((fx for fx in _need_fixtures() if pred(fx)), None)
    assert hit is not None, "P7 test construction: no such smoke fixture"
    return hit


def test_p7_recorded_reroll_resumes_at_a_nonzero_reroll_count():
    """P7: after the first recorded reroll of a floor-stopped firing, `fire` at reroll count 1 with the recorded
    reroll executes it under the guards, then the adapter gives the remaining recorded rerolls, hashes and stop."""
    rb = _need("P7", "round32_rr_bare", "fire")
    fx = _fixture(lambda x: x["stop"] == "floor" and int(x["rerolls"]) >= 3)
    g = _game(fx["snapshot"])
    _step_trace(g, fx["helper_trace"][:1])
    f = rb.fire(g, int(fx["deal"]), int(fx["visit"]), rerolls=1,
                recorded={"next": "reroll", "sell_sid": None, "buy_sid": None}, exact_history=True)
    rest = fx["helper_trace"][1:]
    assert f.refusal is None, f"P7: the recorded reroll at count 1 was refused: {f.refusal!r}"
    assert _acts(f) == _trace_acts(rest), f"P7: resumed actions {_acts(f)} != recorded {_trace_acts(rest)}"
    assert list(f.hashes) == [h["hash_after"] for h in rest], "P7: resumed post-step hashes differ"
    assert f.stop == fx["stop"], f"P7: resumed stop {f.stop!r} != {fx['stop']!r}"


def test_p7_recorded_reroll_at_the_cap_is_refused():
    """P7: replaying the cap5 firing's recorded reroll at count 0 reproduces the whole firing (positive control); after
    the five recorded rerolls, a recorded reroll at count 5 is refused by cap5 and steps nothing."""
    rb = _need("P7", "round32_rr_bare", "fire")
    fx = _fixture(lambda x: x["stop"] == "cap5")
    reroll = {"next": "reroll", "sell_sid": None, "buy_sid": None}
    g = _game(fx["snapshot"])
    f = rb.fire(g, int(fx["deal"]), int(fx["visit"]), rerolls=0, recorded=reroll, exact_history=True)
    assert f.refusal is None and _acts(f) == _trace_acts(fx["helper_trace"]), \
        f"P7: the recorded first reroll did not reproduce the cap5 firing (refusal {f.refusal!r}, {_acts(f)})"
    g = _game(fx["snapshot"])
    _step_trace(g, fx["helper_trace"])
    assert rr.reroll_stop(rc.jsonable(g.to_dict()), 5, True) == "cap5", "P7 test construction: cap5 not reached"
    before = g.state_hash()
    f = rb.fire(g, int(fx["deal"]), int(fx["visit"]), rerolls=5, recorded=reroll, exact_history=True)
    why = _refusal_ok(f, g, before, "cap5")
    assert why is None, f"P7: a recorded reroll at count 5: {why}"


def test_p7_recorded_reroll_after_a_cash_joker_purchase_is_refused():
    """P7: on a full development board the recorded reroll executes (positive control); after selling a joker and
    buying Bootstraps or Bull (engine steps), the same recorded reroll is refused by cash_joker and steps nothing."""
    rb = _need("P7", "round32_rr_bare", "fire")
    _need_dev()

    def ok(deal, ex):
        s = ex["snapshot"]
        return (_full(s) and not ({"j_bull", "j_bootstraps"} & _held(s)) and not (set(PRIVATE_JOKERS) & _held(s))
                and any(c["center"] in ("j_bull", "j_bootstraps") for c in s["areas"]["shop_jokers"]))

    hit = _find(ok)
    assert hit, "P7 test construction: no full development board offering Bull or Bootstraps"
    deal, ex = hit
    snap = _snap(ex, dollars=100)
    reroll = {"next": "reroll", "sell_sid": None, "buy_sid": None}
    g0 = _game(snap)
    assert not pv.gate_j(g0) and rr.reroll_stop(rc.jsonable(g0.to_dict()), 0, True) == "", \
        "P7 test construction: the reroll is not allowed before the purchase"
    f0 = rb.fire(g0, deal, int(ex["visit"]), recorded=reroll, exact_history=True)
    assert f0.refusal is None and f0.actions and type(f0.actions[0]["action"]).__name__ == "Reroll", \
        f"P7: the allowed recorded reroll was not executed (refusal {f0.refusal!r})"
    g = _game(snap)
    d = g.to_dict()
    i = next(i for i in _sellable(g) if d["areas"]["jokers"][i]["center"] not in ("j_bull", "j_bootstraps"))
    g.step(SellCard(area="jokers", card_index=i))
    k = next(k for k, c in enumerate(g.to_dict()["areas"]["shop_jokers"]) if c["center"] in ("j_bull", "j_bootstraps"))
    g.step(BuyCard(shop_index=k))
    d = rc.jsonable(g.to_dict())
    assert _full(d) and rr.reroll_stop(d, 0, True) == "cash_joker", "P7 test construction: no cash joker held"
    before = g.state_hash()
    f = rb.fire(g, deal, int(ex["visit"]), recorded=reroll, exact_history=True)
    why = _refusal_ok(f, g, before, "cash_joker")
    assert why is None, f"P7: a recorded reroll after a cash-joker purchase: {why}"


def _trade_state():
    def ok(deal, ex):
        s = _snap(ex, dollars=1000)
        if not _full(s) or set(PRIVATE_JOKERS) & _held(s):
            return False
        g = _game(s)
        return not pv.gate_j(g) and any(p["buy_key"] not in PRIVATE_JOKERS for p in _eligible(s, g))

    hit = _find(ok, files=60)
    assert hit, "P7 test construction: no full development board with an eligible pair"
    deal, ex = hit
    s = _snap(ex, dollars=1000)
    p = next(p for p in _eligible(s, _game(s)) if p["buy_key"] not in PRIVATE_JOKERS)
    return deal, ex, p


def test_p7_recorded_trade_below_the_reserve_is_refused():
    """P7: a recorded two-leg trade whose final cash is $30 executes both legs by captured identity (positive control);
    the same trade with final cash $24 is refused by the $25 reserve and steps nothing."""
    rb = _need("P7", "round32_rr_bare", "fire")
    _need_dev()
    deal, ex, p = _trade_state()
    j = ex["snapshot"]["areas"]["jokers"][p["i"]]
    c = ex["snapshot"]["areas"]["shop_jokers"][p["slot"]]
    sv, cost = rr.sell_value(j), rr.cost_of(c)
    trade = {"next": "trade", "sell_sid": p["sell_sid"], "buy_sid": p["buy_sid"]}
    s30 = _snap(ex, dollars=30 - sv + cost)
    g = _game(s30)
    assert rr.ineligible(s30, p["i"], c, pv.owns_stone(g, list(g.hand)), rr.CONFIG) == "", "P7 test construction: $30"
    f = rb.fire(g, deal, int(ex["visit"]), recorded=trade, exact_history=True)
    assert f.refusal is None, f"P7: an allowed recorded trade was refused: {f.refusal!r}"
    assert _acts(f) == [("SellCard", p["sell_sid"]), ("BuyCard", p["buy_sid"])], f"P7: trade legs {_acts(f)}"
    after = g.to_dict()
    sids = [int(x["sort_id"]) for x in after["areas"]["jokers"]]
    assert p["buy_sid"] in sids and p["sell_sid"] not in sids and int(after["game"]["dollars"]) == 30, \
        "P7: the executed trade did not give the recorded board and cash"
    assert f.stop == "swap", f"P7: a completed recorded trade has stop {f.stop!r}"
    s24 = _snap(ex, dollars=24 - sv + cost)
    g = _game(s24)
    assert rr.ineligible(s24, p["i"], c, pv.owns_stone(g, list(g.hand)), rr.CONFIG) == "reserve", \
        "P7 test construction: $24 is not a reserve refusal"
    before = g.state_hash()
    f = rb.fire(g, deal, int(ex["visit"]), recorded=trade, exact_history=True)
    why = _refusal_ok(f, g, before, "reserve")
    assert why is None, f"P7: a recorded trade ending below $25: {why}"


def test_p7_sellable_set_from_sellcard_is_non_empty_on_a_full_board():
    """P7: on full development boards with a non-empty archived wrapper sellable set, the adapter's k = 0 eligible set
    equals R's eligible set computed from that archived sellable set (so the SellCard-derived set is non-empty and
    right). Boards with Fortune Teller or Satellite held or offered are excluded (P10)."""
    rb = _need("P7", "round32_rr_bare", "fire")
    _need_dev()
    compared, bad = 0, []
    for deal, ex in _dev_states(8):
        s = ex["snapshot"]
        if (not _full(s) or not ex.get("sellable") or set(PRIVATE_JOKERS) & _held(s)
                or any(c["center"] in PRIVATE_JOKERS for c in s["areas"]["shop_jokers"])):
            continue
        g = _game(s)
        if pv.gate_j(g):
            continue
        stone = pv.owns_stone(g, list(g.hand))
        want = sorted([int(s["areas"]["jokers"][i]["sort_id"]), int(c["sort_id"])]
                      for i in sorted(int(x) for x in ex["sellable"]) for c in s["areas"]["shop_jokers"]
                      if rr.is_joker_offer(c) and not rr.ohr.is_negative(c)
                      and not rr.ineligible(s, i, c, stone, rr.CONFIG))
        if not want:
            continue
        f = rb.fire(g, deal, int(ex["visit"]), exact_history=True)
        got = sorted([int(a), int(b)] for a, b in f.evals[0]["eligible"]) if f.evals else None
        compared += 1
        if got != want:
            bad.append(f"deal {deal} visit {ex['visit']}: adapter {got} != R from the wrapper's sellable {want}")
        if compared == 6:
            break
    assert compared >= 3, f"P7 test construction: only {compared} full boards with eligible pairs"
    assert not bad, f"P7: the adapter's eligible set differs on {len(bad)} full boards; first {bad[:3]}"


# ------------------------------------------------------------------------------------------------ P8
IDS = {11: 1011, 12: 1012, 13: 1013, 31: 1031, 32: 1032, 33: 1033, 41: 1041}


def _row(outcome: str, pairs_legal: int, inel_class: int = 0, *, attempt: int = 0, fail: int = 0,
         best: tuple | None = None, best_passes: int = 0) -> dict:
    row = {c: 0 for c in rr.PAIR_COUNTS}
    row.update(outcome=outcome, pairs_legal=pairs_legal, inel_class=inel_class, current_attempt=attempt,
               current_fail=fail, best_passes=best_passes, sell_sid=best[0] if best else "",
               buy_sid=best[1] if best else "")
    return row


def _pair(key: str, k: int, sell: int, buy: int, passes: bool) -> dict:
    return {"firing": key, "k": k, "i": sell - 11, "slot": buy - 31, "sell_key": "j_joker", "sell_sid": sell,
            "buy_key": "j_greedy_joker", "buy_sid": buy, "cost": 5, "sell_value": 2, "a": 30,
            "status": "pass" if passes else "fail", "passes": passes, "mean_old": 100.0, "mean_new": 120.0, "wins": 20,
            "r": 0.2, "lb": 1.0}


def _ev(k: int, outcome: str, nxt: str, row: dict, n_pairs: int) -> dict:
    return {"k": k, "rerolls_before": k, "outcome": outcome, "next": nxt, "decision_row": 100 + k, "pairs": n_pairs,
            "eval": row}


def _helper(t: int, sid) -> dict:
    return {"step": 62, "index": 0, "type": t, "entity": None if sid is None else 0, "cards": None,
            "rule": "RR" if t == rc.REROLL else "R", "entity_sid": sid, "entity_key": "", "card_sids": None,
            "hash_after": f"h{t}{sid}", "trace_index": 0}


def _swap_case():
    """k = 0: no_pass with a logged best nonpassing pair, then a reroll; k = 1: a swap (12 -> 41) with three eligible
    pairs of four legal, traded."""
    key = "1:900001:9:62"
    p0 = [_pair(key, 0, 11, 31, False), _pair(key, 0, 12, 32, False)]
    p1 = [_pair(key, 1, 11, 41, False), _pair(key, 1, 12, 41, True), _pair(key, 1, 13, 41, False)]
    firing = {"key": key, "stop": "swap", "swap_k": 1, "rerolls": 1, "evaluations": 2,
              "evals": [_ev(0, "no_pass", "reroll", _row("no_pass", 2, attempt=1, best=(11, 31)), 2),
                        _ev(1, "swap", "trade", _row("swap", 4, 1, attempt=1, best=(12, 41), best_passes=1), 3)],
              "helpers": [_helper(rc.REROLL, None), _helper(rc.SELL_JOKER, 12), _helper(rc.BUY, 41)]}
    got = [{"outcome": "no_pass", "eligible": [[1011, 1031], [1012, 1032]], "chosen": None, "next": "reroll",
            "legs": None},
           {"outcome": "swap", "eligible": [[1011, 1041], [1012, 1041], [1013, 1041]], "chosen": [1012, 1041],
            "next": "trade", "legs": [1012, 1041]}]
    return firing, p0 + p1, got


def _stop_case():
    key = "1:900001:10:70"
    firing = {"key": key, "stop": "outcome", "swap_k": -1, "rerolls": 0, "evaluations": 1,
              "evals": [_ev(0, "free_slot", "stop:outcome", _row("free_slot", 0), 0)], "helpers": []}
    got = [{"outcome": "free_slot", "eligible": [], "chosen": None, "next": "stop:outcome", "legs": None}]
    return firing, [], got


def _cmp(gate, firing, k, pairs, got, ids=IDS) -> dict:
    res = gate.compare_evaluation(copy.deepcopy(firing), k, copy.deepcopy(pairs), copy.deepcopy(got), dict(ids))
    assert isinstance(res, dict) and {"status", "fields"} <= set(res), f"P8: compare_evaluation returned {res!r:.120}"
    return res


def _mutations(g: dict):
    """(name, mutated got) for every compared item: outcome, each eligible pair (dropped, either id changed), an extra
    pair, the chosen pair, each trade leg and the next decision."""
    def mut(name, fn):
        x = copy.deepcopy(g)
        fn(x)
        return name, x

    yield mut("outcome", lambda x: x.update(outcome="no_offer" if x["outcome"] != "no_offer" else "no_pass"))
    for i in range(len(g["eligible"])):
        yield mut(f"eligible[{i}] dropped", lambda x, i=i: x["eligible"].pop(i))
        yield mut(f"eligible[{i}] sell id", lambda x, i=i: x["eligible"][i].__setitem__(0, 1099))
        yield mut(f"eligible[{i}] buy id", lambda x, i=i: x["eligible"][i].__setitem__(1, 1098))
    yield mut("eligible extra pair", lambda x: x["eligible"].append([1011, 1033]))
    if g["chosen"] is None:
        yield mut("chosen set", lambda x: x.update(chosen=list(x["eligible"][0]) if x["eligible"] else [1011, 1031]))
    else:
        yield mut("chosen absent", lambda x: x.update(chosen=None))
        yield mut("chosen sell id", lambda x: x.update(chosen=[1013, x["chosen"][1]]))
        yield mut("chosen buy id", lambda x: x.update(chosen=[x["chosen"][0], 1033]))
    if g["legs"] is not None:
        yield mut("sell leg", lambda x: x.update(legs=[1013, x["legs"][1]]))
        yield mut("buy leg", lambda x: x.update(legs=[x["legs"][0], 1033]))
        yield mut("legs absent", lambda x: x.update(legs=None))
    yield mut("next", lambda x: x.update(next="stop:cap5" if x["next"] != "stop:cap5" else "stop:floor"))


def test_p8_comparator_flags_every_compared_item():
    """P8: on archive-shaped synthetic records, the matching adapter evaluation is equal (also with the eligible pairs
    reordered), and changing the outcome, any one eligible pair, the chosen pair, either trade leg or the next decision
    is a mismatch. The logged best nonpassing pair is not a choice, and identities compare through the rebinding."""
    gate = _need("P8", "round32_replay_gate", "compare_evaluation")
    bad = []
    for firing, pairs, got in (_swap_case(), _stop_case()):
        for k, g in enumerate(got):
            tag = f"{firing['key']} k={k}"
            res = _cmp(gate, firing, k, pairs, g)
            if res["status"] != "equal":
                bad.append(f"{tag} matching evaluation: {res}")
            if len(g["eligible"]) > 1:
                rev = {**copy.deepcopy(g), "eligible": list(reversed(g["eligible"]))}
                if _cmp(gate, firing, k, pairs, rev)["status"] != "equal":
                    bad.append(f"{tag}: reordered eligible pairs are not equal")
            for name, x in _mutations(g):
                res = _cmp(gate, firing, k, pairs, x)
                if res["status"] != "mismatch":
                    bad.append(f"{tag} {name}: {res['status']}")
    firing, pairs, got = _swap_case()
    unbound = copy.deepcopy(got[1])
    unbound.update(eligible=[[11, 41], [12, 41], [13, 41]], chosen=[12, 41], legs=[12, 41])
    if _cmp(gate, firing, 1, pairs, unbound)["status"] != "mismatch":
        bad.append("captured ids compared without the canonical rebinding")
    assert not bad, f"P8: {len(bad)} comparator cases wrong; first {bad[:6]}"


def test_p8_comparator_never_compares_a_partial_eligible_set():
    """P8: where the archive lacks the full eligible set (R's current_fail before any pair was recorded, or fewer
    r_pairs rows than pairs_legal minus the ineligible counts), the comparison is "unavailable", whatever the adapter
    reports."""
    gate = _need("P8", "round32_replay_gate", "compare_evaluation")
    key = "1:900002:12:82"
    cf = {"key": key, "stop": "failure", "swap_k": -1, "rerolls": 0, "evaluations": 1,
          "evals": [_ev(0, "current_fail", "stop:failure", _row("current_fail", 3, attempt=1, fail=1), 0)],
          "helpers": []}
    full = [[1011, 1031], [1012, 1031], [1013, 1031]]
    partial = {**copy.deepcopy(cf), "stop": "outcome",
               "evals": [_ev(0, "no_pass", "stop:floor", _row("no_pass", 3, attempt=1, best=(11, 31)), 2)]}
    cases = [("current_fail", cf, [], {"outcome": "current_fail", "eligible": full, "chosen": None,
                                       "next": "stop:failure", "legs": None}),
             ("current_fail, adapter empty", cf, [], {"outcome": "current_fail", "eligible": [], "chosen": None,
                                                     "next": "stop:failure", "legs": None}),
             ("2 of 3 pairs", partial, [_pair(key, 0, 11, 31, False), _pair(key, 0, 12, 31, False)],
              {"outcome": "no_pass", "eligible": full[:2], "chosen": None, "next": "stop:floor", "legs": None}),
             ("2 of 3 pairs, adapter full", partial, [_pair(key, 0, 11, 31, False), _pair(key, 0, 12, 31, False)],
              {"outcome": "no_pass", "eligible": full, "chosen": None, "next": "stop:floor", "legs": None})]
    bad = [f"{name}: {r['status']}" for name, firing, pairs, got in cases
           if (r := _cmp(gate, firing, 0, pairs, got))["status"] != "unavailable"]
    assert not bad, f"P8: partial archived eligible sets were compared: {bad}"


def _check1_case():
    fx = {"schema": rc.FIXTURE_SCHEMA, "copy": 1, "deal": 900001, "visit": 9, "step": 62, "pre_hash": "h-initial",
          "firing": "1:900001:9:62", "stop": "swap", "rerolls": 1,
          "helper_trace": [_helper(rc.REROLL, None), _helper(rc.SELL_JOKER, 12), _helper(rc.BUY, 41)]}
    firing = SimpleNamespace(actions=[{"action": Reroll(), "entity_sid": None},
                                      {"action": SellCard(area="jokers", card_index=1), "entity_sid": 12},
                                      {"action": BuyCard(shop_index=0), "entity_sid": 41}],
                             hashes=[h["hash_after"] for h in fx["helper_trace"]], stop="swap", refusal=None, evals=[])
    return fx, firing


def test_p8_check1_compares_initial_hash_actions_and_every_post_step_hash():
    """P8: Check 1 is equal for the matching firing, and a mismatch when the initial hash, any action's type or
    entity, any post-step hash, or the sequence length differs."""
    gate = _need("P8", "round32_replay_gate", "compare_check1")
    fx, firing = _check1_case()

    def run(f, initial="h-initial"):
        res = gate.compare_check1(copy.deepcopy(fx), initial, f)
        assert isinstance(res, dict) and "status" in res, f"P8: compare_check1 returned {res!r:.120}"
        return res["status"]

    bad = [] if run(firing) == "equal" else ["the matching firing is not equal"]
    variants = [("initial hash", firing, "h-other")]
    for i in range(3):
        a = copy.deepcopy(firing.actions)
        a[i] = {"action": NextRound(), "entity_sid": a[i]["entity_sid"]}
        variants.append((f"action {i} type", SimpleNamespace(**{**vars(firing), "actions": a}), "h-initial"))
        a = copy.deepcopy(firing.actions)
        a[i] = {**a[i], "entity_sid": 77}
        variants.append((f"action {i} entity", SimpleNamespace(**{**vars(firing), "actions": a}), "h-initial"))
        h = list(firing.hashes)
        h[i] = "h-other"
        variants.append((f"hash {i}", SimpleNamespace(**{**vars(firing), "hashes": h}), "h-initial"))
    variants.append(("one step short", SimpleNamespace(**{**vars(firing), "actions": firing.actions[:2],
                                                         "hashes": firing.hashes[:2]}), "h-initial"))
    variants.append(("one step extra", SimpleNamespace(**{**vars(firing),
                                                         "actions": firing.actions + [{"action": Reroll(), "entity_sid": None}],
                                                         "hashes": firing.hashes + ["h-x"]}), "h-initial"))
    bad += [f"{name}: {s}" for name, f, init in variants if (s := run(f, init)) != "mismatch"]
    assert not bad, f"P8: Check 1 comparison cases wrong: {bad}"


def _gate_lists():
    firings = [f"1:9000{i:02d}:{9 + i}:{60 + i}" for i in range(20)]
    evals = [(f, k) for i, f in enumerate(firings) for k in range(3 if i < 9 else 2)]
    assert len(evals) == 49
    c2 = [{"firing": f, "k": k, "status": "equal"} for f, k in evals]
    c1 = [{"firing": f, "status": "equal"} for f in firings]
    return evals, c2, firings, c1


def _fresh_fixture(n: int = 5):
    members = [[f"2:99{i:04d}:9:60", 0] for i in range(n)]
    fresh = {"members": members, "population_size": n, "definition": "synthetic population"}
    results = [{"firing": f, "k": k, "status": "equal", "exception": True} for f, k in members]
    return fresh, results


def test_p8_verdict_passes_only_with_all_49_the_fresh_set_and_check1_equal():
    """P8 with A5: the gate verdict passes with 49 equal evaluations, every fresh-set member equal and 20 equal Check 1
    firings. Every single missing, duplicate, ambiguous, unscorable or unavailable evaluation or fresh member, an empty
    fresh set, and every missing or unavailable Check 1 firing leave it incomplete (failures empty). Every single
    mismatch fails it (incomplete empty). An expected list other than 49 evaluations or 20 firings never passes."""
    gate = _need("P8", "round32_replay_gate", "gate_verdict")
    evals, c2, firings, c1 = _gate_lists()
    fresh, fr = _fresh_fixture()

    def verdict(e, x2, f, x1, fs=fresh, xr=fr):
        v = gate.gate_verdict(copy.deepcopy(e), copy.deepcopy(x2), copy.deepcopy(f), copy.deepcopy(x1),
                              copy.deepcopy(fs), copy.deepcopy(xr))
        assert isinstance(v, dict) and {"pass", "failures", "incomplete"} <= set(v), f"P8: verdict {v!r:.120}"
        return v

    v = verdict(evals, c2, firings, c1)
    assert v["pass"] is True and not v["failures"] and not v["incomplete"], f"P8: a complete, equal gate gave {v}"
    bad = []

    def expect(name, v, kind):
        other = "failures" if kind == "incomplete" else "incomplete"
        if v["pass"] is not False or not v[kind] or v[other]:
            bad.append(f"{name}: pass {v['pass']}, {kind} {len(v[kind])}, {other} {len(v[other])}")

    for i in range(len(c2)):
        expect(f"evaluation {i} missing", verdict(evals, c2[:i] + c2[i + 1:], firings, c1), "incomplete")
        expect(f"evaluation {i} duplicated", verdict(evals, c2 + [c2[i]], firings, c1), "incomplete")
        for status in ("ambiguous", "unscorable", "unavailable"):
            x = copy.deepcopy(c2)
            x[i]["status"] = status
            expect(f"evaluation {i} {status}", verdict(evals, x, firings, c1), "incomplete")
        x = copy.deepcopy(c2)
        x[i]["status"] = "mismatch"
        expect(f"evaluation {i} mismatch", verdict(evals, x, firings, c1), "failures")
    for i in range(len(fr)):
        expect(f"fresh member {i} missing", verdict(evals, c2, firings, c1, xr=fr[:i] + fr[i + 1:]), "incomplete")
        expect(f"fresh member {i} duplicated", verdict(evals, c2, firings, c1, xr=fr + [fr[i]]), "incomplete")
        for status in ("ambiguous", "unscorable", "unavailable"):
            x = copy.deepcopy(fr)
            x[i]["status"] = status
            expect(f"fresh member {i} {status}", verdict(evals, c2, firings, c1, xr=x), "incomplete")
        x = copy.deepcopy(fr)
        x[i]["status"] = "mismatch"
        expect(f"fresh member {i} mismatch", verdict(evals, c2, firings, c1, xr=x), "failures")
    empty = {"members": [], "population_size": 0, "definition": "synthetic population"}
    expect("empty fresh set", verdict(evals, c2, firings, c1, fs=empty, xr=[]), "incomplete")
    for j in range(len(c1)):
        expect(f"check 1 firing {j} missing", verdict(evals, c2, firings, c1[:j] + c1[j + 1:]), "incomplete")
        x = copy.deepcopy(c1)
        x[j]["status"] = "unavailable"
        expect(f"check 1 firing {j} unavailable", verdict(evals, c2, firings, x), "incomplete")
        x = copy.deepcopy(c1)
        x[j]["status"] = "mismatch"
        expect(f"check 1 firing {j} mismatch", verdict(evals, c2, firings, x), "failures")
    if verdict(evals[:-1], c2[:-1], firings, c1)["pass"] is not False:
        bad.append("48 expected evaluations passed")
    if verdict(evals, c2, firings[:-1], c1[:-1])["pass"] is not False:
        bad.append("19 expected Check 1 firings passed")
    assert not bad, f"P8: {len(bad)} gate verdicts wrong; first {bad[:6]}"


def test_p8_gate_refuses_a_second_run(tmp_path):
    """P8: the first verdict file binds, complete or incomplete: with a matching frozen row, `run` refuses, naming the
    existing verdict file, and leaves it unchanged. The capture argument is an empty temporary folder, so a gate that
    does not refuse reads no fixture or record."""
    gate = _need("P8", "round32_replay_gate", "run")
    log = _freeze_log(tmp_path / "campaign_log.tsv", _head(), _map_sha())
    for complete in (True, False):
        out = tmp_path / f"verdict_{complete}.json"
        body = json.dumps({"complete": complete, "pass": False}).encode()
        out.write_bytes(body)
        cap = tmp_path / "capture"
        cap.mkdir(exist_ok=True)
        with pytest.raises((Exception, SystemExit)) as e:
            gate.run(verdict=out, capture=cap, replay_list=REPLAY_LIST, campaign_log=log)
        assert out.name in str(e.value), f"P8: the refusal does not name the existing verdict: {e.value!r:.160}"
        assert out.read_bytes() == body, "P8: a refused second run changed the binding verdict file"


# ------------------------------------------------------------------------------------------------ P9
def test_p9_rebuild_and_a_short_simulation_leave_the_artifact_and_rngs_unchanged(tmp_path):
    """P9: rebuild of a record loaded from a public artifact file, then `fire` on the rebuilt game (a full board with an
    eligible pair, so R's estimator runs), NextRound and SelectBlind leave the file's bytes, the loaded record, the
    descriptor and the `random` and `numpy` global RNG states unchanged."""
    m = _need("P9", "round32_p2_map", "rebuild")
    rb = _need("P9", "round32_rr_bare", "fire")
    _need_dev()
    deal, ex, _ = _trade_state()
    pub0 = rc.split(_snap(ex, dollars=60))[0]
    path = _write_public(tmp_path / "capture", "shop13c_s2+ov2_1.json.gz", _public_doc(pub0, 2, 1))
    raw = path.read_bytes()
    pub = rc.record_state(rc.load_public(path), None, 0)[0]
    d = _desc(ex["visit"])
    pub_c, d_c = rc.canon(pub), rc.canon(d)
    random.seed(1234)
    np.random.seed(1234)
    r0, n0 = random.getstate(), np.random.get_state()
    g = m.rebuild(pub, d, SEED).game
    rb.fire(g, 7, int(ex["visit"]))
    for kind in (NextRound, SelectBlind):
        g.step(next(a for a in g.legal_actions() if isinstance(a, kind)))
    n1 = np.random.get_state()
    assert random.getstate() == r0, "P9: rebuild or the simulation moved the global `random` state"
    assert n0[0] == n1[0] and np.array_equal(n0[1], n1[1]) and n0[2:] == n1[2:], \
        "P9: rebuild or the simulation moved the global numpy RNG state"
    assert path.read_bytes() == raw, "P9: the public artifact file changed"
    assert rc.canon(pub) == pub_c and rc.canon(d) == d_c, "P9: rebuild changed its input record or descriptor"


# ------------------------------------------------------------------------------------------------ P10
def test_p10_fortune_teller_trial_board_returns_the_private_history_refusal():
    """P10: R would evaluate a trial board holding Fortune Teller (FT offered and eligible on a full board; FT held on
    a full board with an eligible pair that keeps it; a recorded trade buying FT). In each case `fire` returns the
    refusal "private history" to its caller, not a scorer failure, and steps nothing."""
    rb = _need("P10", "round32_rr_bare", "fire")
    _need_dev()

    def ft_offer(deal, ex):
        s = _snap(ex, dollars=200)
        if not _full(s) or set(PRIVATE_JOKERS) & _held(s) or not any(c["center"] == "j_fortune_teller"
                                                                      for c in s["areas"]["shop_jokers"]):
            return False
        g = _game(s)
        return not pv.gate_j(g) and any(p["buy_key"] == "j_fortune_teller" for p in _eligible(s, g))

    def ft_held(deal, ex):
        s = _snap(ex, dollars=200)
        if not _full(s) or "j_fortune_teller" not in _held(s):
            return False
        g = _game(s)
        return not pv.gate_j(g) and any(p["sell_key"] != "j_fortune_teller" for p in _eligible(s, g))

    cases = []
    for name, pred in (("offered", ft_offer), ("held", ft_held)):
        hit = _find(pred)
        assert hit, f"P10 test construction: no full development board with Fortune Teller {name}"
        cases.append((name, hit, None))
    deal, ex = cases[0][1]
    s = _snap(ex, dollars=200)
    p = next(p for p in _eligible(s, _game(s)) if p["buy_key"] == "j_fortune_teller")
    cases.append(("recorded trade buying it", (deal, ex), {"next": "trade", "sell_sid": p["sell_sid"],
                                                           "buy_sid": p["buy_sid"]}))
    bad = []
    for name, (deal, ex), recorded in cases:
        g = _game(_snap(ex, dollars=200))
        before = g.state_hash()
        f = rb.fire(g, deal, int(ex["visit"]), recorded=recorded)
        if f.refusal != "private history":
            bad.append(f"Fortune Teller {name}: refusal {f.refusal!r}, stop {f.stop!r}")
        elif f.actions or g.state_hash() != before:
            bad.append(f"Fortune Teller {name}: the refusal stepped the game")
    assert not bad, f"P10: {bad}"


def test_p10_smoke_visit_16_is_refused_without_exact_history():
    """P10 and P7 meet here: at visit 16 of the disclosed smoke game, Fortune Teller is offered and an eligible pair
    buys it at k = 0. With the guard on (the default, as on a rebuilt state) `fire` returns "private history" and
    steps nothing; the P7 fixture test reproduces the same firing with `exact_history=True`."""
    rb = _need("P10", "round32_rr_bare", "fire")
    fx = _fixture(lambda x: int(x["visit"]) == 16)
    s = fx["snapshot"]
    g = _game(s)
    assert _full(s) and any(p["buy_key"] == "j_fortune_teller" for p in _eligible(s, g)), \
        "P10 test construction: no eligible Fortune Teller pair at visit 16"
    before = g.state_hash()
    f = rb.fire(g, int(fx["deal"]), int(fx["visit"]))
    assert f.refusal == "private history", f"P10: visit 16 with the guard on gave refusal {f.refusal!r}, stop {f.stop!r}"
    assert not f.actions and g.state_hash() == before, "P10: the private-history refusal at k = 0 stepped the game"


# ------------------------------------------------------------------------------------------------ A3 item 6: canonical sort ids
AREA_ORDER = ("jokers", "consumables", "shop_jokers", "shop_booster", "shop_vouchers", "pack_cards", "hand")


def _canonical_order(pub: dict) -> list[int]:
    """A3 item 6: displayed order within each area of AREA_ORDER, then deck and discard, each sorted by canonical
    public card text without the sort id, ties by the public artifact's order."""
    out = []
    for a in AREA_ORDER:
        out += [int(c["sort_id"]) for c in pub.get(f"areas/{a}") or []]
    for a in ("deck", "discard"):
        cs = pub.get(f"areas/{a}") or []
        idx = sorted(range(len(cs)), key=lambda i: (rc.canon({k: v for k, v in cs[i].items() if k != "sort_id"}), i))
        out += [int(cs[i]["sort_id"]) for i in idx]
    return out


def _ref_state():
    """A development state with a sellable joker, a joker offer and a non-empty deck, plus a descriptor whose first
    action, candidate and RR78 trade each carry a captured reference."""
    def ok(deal, ex):
        s = ex["snapshot"]
        if _private(rc.split(s)[0]) or not s["areas"]["shop_jokers"] or not s["areas"]["deck"]:
            return False
        return bool(_sellable(_game(s)))

    deal, ex = _find(ok)
    s = ex["snapshot"]
    i = _sellable(_game(s))[0]
    sell, buy = int(s["areas"]["jokers"][i]["sort_id"]), int(s["areas"]["shop_jokers"][0]["sort_id"])
    d = _desc(ex["visit"], first={"type": "SellCard", "entity_sid": sell, "target_sids": []}, rule="K1",
              candidate={"type": "BuyCard", "entity_sid": buy, "target_sids": []},
              rr78={"rerolls": 0, "next": "trade", "sell_sid": sell, "buy_sid": buy})
    return deal, ex, rc.split(s)[0], d


REF_FIELDS = (("first_action", "entity_sid"), ("candidate", "entity_sid"), ("rr78", "sell_sid"), ("rr78", "buy_sid"))


def _relabel(pub: dict, desc: dict, perm: dict) -> tuple[dict, dict]:
    p = _rebind(pub, perm)
    for path in rc.MULTISET_PATHS:
        key = rc._key(path)
        if key in p:
            p[key] = sorted(p[key], key=rc.canon)
    d = copy.deepcopy(desc)
    for lvl, f in REF_FIELDS:
        if d[lvl] is not None and d[lvl][f] is not None:
            d[lvl][f] = perm[d[lvl][f]]
    return p, d


def test_a3_6_canonical_ids_follow_the_area_order_and_rebind_every_reference():
    """A3 item 6: on every development state of the first 15 files (Fortune Teller or Satellite boards excluded), the
    canonical ids are consecutive in the frozen area order (deck and discard by canonical text without the sort id),
    every sort id in the rebuilt state is a canonical id, `sim.next_sort_id` is above all of them, and
    `Rebuilt.descriptor` is the descriptor with each reference rebound."""
    m = _need("A3.6", "round32_p2_map", "rebuild")
    _need_dev()
    bad, n = [], 0
    for deal, ex in _dev_states():
        pub, _ = rc.split(ex["snapshot"])
        if _private(pub):
            continue
        n += 1
        tag = f"deal {deal} visit {ex['visit']}"
        rb = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), SEED)
        ids = {int(k): int(v) for k, v in rb.ids.items()}
        order = _canonical_order(pub)
        got = [ids.get(s) for s in order]
        if None in got or got != list(range(got[0], got[0] + len(got))):
            bad.append(f"{tag}: canonical ids are not consecutive in the A3 item 6 order")
            continue
        d = rc.jsonable(rb.game.to_dict())
        stray = sorted(set(_sids(d["areas"])) - set(ids.values()))
        if stray:
            bad.append(f"{tag}: rebuilt sort ids {stray[:5]} are not canonical ids")
        if int(d["sim"]["next_sort_id"]) <= max(ids.values()):
            bad.append(f"{tag}: sim.next_sort_id {d['sim']['next_sort_id']} is not above every assigned id")
    assert n >= 50, f"A3.6 test construction: only {n} development states"
    deal, ex, pub, desc = _ref_state()
    rb = m.rebuild(copy.deepcopy(pub), copy.deepcopy(desc), SEED)
    ids = {int(k): int(v) for k, v in rb.ids.items()}
    want = copy.deepcopy(desc)
    for lvl, f in REF_FIELDS:
        want[lvl][f] = ids[desc[lvl][f]]
    if rc.canon(rb.descriptor) != rc.canon(want):
        bad.append(f"deal {deal}: Rebuilt.descriptor {rb.descriptor!r:.160} is not the rebound descriptor")
    assert not bad, f"A3.6: {len(bad)} canonical-id failures; first {bad[:5]}"


def test_a3_6_each_reference_needs_exactly_one_match():
    """A3 item 6: each reference of the descriptor (first action, candidate, RR78 sell and buy) refuses, with
    Unsupported or ValueError, when it matches no public card, and when a deck card is given the same captured id so
    that it matches two."""
    m = _need("A3.6", "round32_p2_map", "rebuild", "Unsupported")
    _need_dev()
    deal, ex, pub, desc = _ref_state()
    m.rebuild(copy.deepcopy(pub), copy.deepcopy(desc), SEED)
    absent = max(_sids(pub)) + 1000
    bad = []
    for lvl, f in REF_FIELDS:
        d = copy.deepcopy(desc)
        d[lvl][f] = absent
        try:
            m.rebuild(copy.deepcopy(pub), d, SEED)
            bad.append(f"{lvl}.{f} with no match was accepted")
        except (m.Unsupported, ValueError):
            pass
        p = copy.deepcopy(pub)
        p["areas/deck"][0]["sort_id"] = desc[lvl][f]
        p["areas/deck"] = sorted(p["areas/deck"], key=rc.canon)
        try:
            m.rebuild(p, copy.deepcopy(desc), SEED)
            bad.append(f"{lvl}.{f} with two matches was accepted")
        except (m.Unsupported, ValueError):
            pass
    assert not bad, f"A3.6: references without exactly one match were accepted: {bad}"


def test_a3_6_rebuild_is_invariant_to_the_captured_sort_ids():
    """A3 item 6 (canonical ids depend only on public content): for three random relabelings of every captured sort id
    (the public record, its sorted multisets and the descriptor's references rebound together), the rebuilt state,
    legal actions and `Rebuilt.descriptor` are identical, and the new `ids` compose with the relabeling."""
    m = _need("A3.6", "round32_p2_map", "rebuild")
    _need_dev()
    states = [(_ref_state()[:2]), *[(d, ex) for d, ex in _p3_states()[:2]]]
    bad = []
    for deal, ex in states:
        pub = rc.split(ex["snapshot"])[0]
        desc = _ref_state()[3] if (deal, ex) == states[0] else _desc(ex["visit"])
        base = m.rebuild(copy.deepcopy(pub), copy.deepcopy(desc), SEED)
        b_out = (rc.canon(base.game.to_dict()), [repr(a) for a in base.game.legal_actions()], rc.canon(base.descriptor))
        sids = sorted(set(_sids(pub)))
        for seed in (1, 2, 3):
            new = random.Random(seed).sample(range(1_000_000, 1_000_000 + 50 * len(sids)), len(sids))
            perm = dict(zip(sids, new))
            p2, d2 = _relabel(pub, desc, perm)
            rb = m.rebuild(p2, d2, SEED)
            out = (rc.canon(rb.game.to_dict()), [repr(a) for a in rb.game.legal_actions()], rc.canon(rb.descriptor))
            if out != b_out:
                bad.append(f"deal {deal} visit {ex['visit']} relabeling {seed}: the rebuild changed")
            ids2 = {int(k): int(v) for k, v in rb.ids.items()}
            if any(ids2.get(perm[s]) != int(base.ids[s]) for s in sids):
                bad.append(f"deal {deal} visit {ex['visit']} relabeling {seed}: ids do not compose")
    assert not bad, f"A3.6: rebuild depends on the captured sort ids: {bad[:5]}"


# ------------------------------------------------------------------------------------------------ gate refusals
def _head() -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                          check=True).stdout.strip()


def _map_sha() -> str:
    return hashlib.sha256(MAP_MD.read_bytes()).hexdigest() if MAP_MD.exists() else "0" * 64


def _freeze_log(path: Path, head: str | None, map_sha: str | None) -> Path:
    rows = ["ts\tphase\tdecision\twhy\tevidence\tresult",
            "2026-11-25T00:00:00Z\tfreeze\tAmendment frozen (not the gate row)\t\t\t"]
    if head is not None:
        rows.append(f"2026-11-25T01:00:00Z\tfreeze\tPhase 2 replay gate frozen: gate_head={head} "
                    f"map_sha256={map_sha}\tsynthetic test row\t\t")
    path.write_text("\n".join(rows) + "\n")
    return path


def _gate_refuses(gate, tmp_path: Path, log: Path, word: str, verdict: Path | None = None) -> list[str]:
    verdict = verdict or tmp_path / "out" / "verdict.json"
    verdict.parent.mkdir(exist_ok=True)
    before = sorted(p.name for p in verdict.parent.iterdir())
    cap = tmp_path / "capture"
    cap.mkdir(exist_ok=True)
    try:
        gate.run(verdict=verdict, capture=cap, replay_list=REPLAY_LIST, campaign_log=log)
        return [f"{word}: the gate ran"]
    except (Exception, SystemExit) as e:  # noqa: BLE001
        bad = [] if word in str(e) else [f"{word}: the refusal does not name {word!r}: {e!r:.160}"]
    after = sorted(p.name for p in verdict.parent.iterdir())
    return bad + ([] if after == before else [f"{word}: the refusal wrote {sorted(set(after) - set(before))}"])


def test_gate_refuses_off_the_frozen_row():
    """Gate (brief deliverable 5): with no gate freeze row, with gate_head not the repository HEAD, and with
    map_sha256 not the sha256 of phase2_map.md, `run` raises naming the cause and writes nothing."""
    gate = _need("GATE", "round32_replay_gate", "run")
    import tempfile
    bad = []
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        bad += _gate_refuses(gate, t, _freeze_log(t / "log0.tsv", None, None), "gate_head")
        bad += _gate_refuses(gate, t, _freeze_log(t / "log1.tsv", "0" * 40, _map_sha()), "head")
        bad += _gate_refuses(gate, t, _freeze_log(t / "log2.tsv", _head(), "f" * 64), "map")
    assert not bad, f"GATE: refusals wrong: {bad}"


def test_gate_refuses_after_a_start_marker():
    """Gate: with a matching frozen row and an existing start marker `<verdict>.started` (a run that started and wrote
    no verdict), `run` raises naming the marker and writes nothing, so no verdict appears."""
    gate = _need("GATE", "round32_replay_gate", "run")
    import tempfile
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        verdict = t / "out" / "verdict.json"
        verdict.parent.mkdir()
        marker = verdict.with_name(verdict.name + ".started")
        marker.write_text("started\n")
        bad = _gate_refuses(gate, t, _freeze_log(t / "log.tsv", _head(), _map_sha()), marker.name, verdict)
        assert not verdict.exists(), "GATE: a run after a start marker wrote a verdict"
    assert not bad, f"GATE: {bad}"


def test_gate_writes_only_its_marker_and_one_atomic_verdict(capfd):
    """Gate: a run at the frozen row over an empty capture folder (every fixture and record unavailable) writes the
    start marker, then the verdict once, through a temporary file in the verdict's folder renamed onto it as the last
    write; it writes no other file, prints no firing key of the replay list, and the verdict does not pass, with
    every comparison incomplete and no failure; it reports an empty fresh set and A5's note."""
    gate = _need("GATE", "round32_replay_gate", "run")
    import csv
    import tempfile
    keys = [f"{r['copy']}:{r['deal']}:{r['visit']}:{r['step']}" for r in csv.DictReader(REPLAY_LIST.open(), delimiter="\t")]
    with tempfile.TemporaryDirectory() as t:
        t = Path(t)
        verdict = t / "out" / "verdict.json"
        verdict.parent.mkdir()
        (t / "capture").mkdir()
        log = _freeze_log(t / "log.tsv", _head(), _map_sha())
        _GUARD["writes"] = []
        try:
            gate.run(verdict=verdict, capture=t / "capture", replay_list=REPLAY_LIST, campaign_log=log)
        finally:
            writes, _GUARD["writes"] = _GUARD["writes"], None
        printed = "".join(capfd.readouterr())
        marker = verdict.with_name(verdict.name + ".started")
        assert marker.exists(), "GATE: the run left no start marker"
        assert verdict.exists(), "GATE: the run wrote no verdict"
        renames = [w for w in writes if w[0] == "rename" and Path(w[2]) == verdict]
        assert len(renames) == 1 and writes[-1] == renames[0], "GATE: the verdict was not written by one final rename"
        tmp = Path(renames[0][1])
        assert tmp.parent == verdict.parent, "GATE: the verdict's temporary file is not in the verdict's folder"
        allowed = {str(marker), str(tmp)}
        other = sorted({w[1] for w in writes if w[0] == "write" and w[1] not in allowed})
        assert not other, f"GATE: the run wrote other files {other[:5]}"
        assert all(w[0] == "write" or w == renames[0] for w in writes), "GATE: the run renamed another file"
        shown = [k for k in keys if k in printed]
        assert not shown, f"GATE: the run printed firing keys {shown[:3]}"
        v = json.loads(verdict.read_text())
        assert v["pass"] is False and v["incomplete"] and not v["failures"], \
            f"GATE: an all-unavailable run gave pass {v.get('pass')}, failures {v.get('failures')!r:.80}"
        assert v.get("fresh_set", {}).get("population_size") == 0 and "1:980607:16:111" in str(v.get("a5_note")), \
            "GATE: the verdict lacks A5's fresh-set size or its note naming firing 1:980607:16:111"


# ------------------------------------------------------------------------------------------------ AO v1 on a bare Game
def test_ao_apply_steps_ao_v1_target_order_on_bare_games():
    """AO (brief deliverable 4, plan 6.2 "AO v1 on a bare Game", as facts/ao_bare.py): on the face-up boards of the
    first 40 development files, `ao_apply` returns only SwapJokersLeft actions, one per swap of
    `swap_plan(target(board).perm)`, leaves the board in AO v1's target order, and replaying its actions on a fresh
    copy gives the same state hash; a no-op board (`noop_reason`) returns [] and is unchanged."""
    rb = _need("AO", "round32_rr_bare", "ao_apply")
    _need_dev()
    bad, moved, noop = [], 0, 0
    for deal, ex in _dev_states(40):
        s = ex["snapshot"]
        if any(c.get("facing") == "back" for c in s["areas"]["jokers"]):
            continue
        d = rc.jsonable(s)
        ctx = jor.board_ctx(d)
        board = [jor.classify(c, ctx) for c in d["areas"]["jokers"]]
        tag = f"deal {deal} visit {ex['visit']}"
        g = _game(s)
        acts = rb.ao_apply(g)
        final = [int(c["sort_id"]) for c in g.to_dict()["areas"]["jokers"]]
        if jor.noop_reason(board):
            noop += 1
            if acts != [] or final != [j.sid for j in board]:
                bad.append(f"{tag}: a no-op board gave {acts!r:.80}")
            continue
        perm = jor.target(board).perm
        moved += 1
        if not all(isinstance(a, SwapJokersLeft) for a in acts) or len(acts) != len(jor.swap_plan(perm)):
            bad.append(f"{tag}: actions {acts!r:.80} are not the {len(jor.swap_plan(perm))} SwapJokersLeft swaps")
        if final != [board[i].sid for i in perm]:
            bad.append(f"{tag}: board {final} is not AO v1's target order")
        h = _game(s)
        for a in acts:
            h.step(a)
        if h.state_hash() != g.state_hash():
            bad.append(f"{tag}: replaying the returned actions gives another state")
    assert moved >= 100 and noop >= 1, f"AO test construction: {moved} reorderable and {noop} no-op boards"
    assert not bad, f"AO: {len(bad)} boards wrong; first {bad[:4]}"


# ------------------------------------------------------------------------------------------------ exact_history guard
def test_exact_history_is_refused_on_a_rebuilt_game():
    """EXH: construction: a rebuilt game carries its analysis seed in `run.seed` (C6), a marker in the game state
    itself, and `fire` raises ValueError naming exact_history, stepping nothing, when exact_history=True meets a game
    whose run seed starts with "round32-p2-". Checked on rebuilt games for two draws, also after laundering through
    `to_dict` and `from_dict`; the default call on the same game runs."""
    m = _need("EXH", "round32_p2_map", "rebuild")
    rb = _need("EXH", "round32_rr_bare", "fire")
    _need_dev()
    deal, ex, _ = _trade_state()
    pub = rc.split(_snap(ex, dollars=1000))[0]
    bad = []
    for seed in (SEED, "round32-p2-B:3"):
        g = m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), seed).game
        run_seed = g.to_dict()["run"]["seed"]
        if not str(run_seed).startswith(seed):
            bad.append(f"{seed}: the rebuilt run seed {run_seed!r} does not start with the draw seed")
        for name, game in (("rebuilt", g), ("laundered", Game.from_dict(_from_json(rc.jsonable(g.to_dict()))))):
            before = game.state_hash()
            try:
                rb.fire(game, 7, int(ex["visit"]), exact_history=True)
                bad.append(f"{seed} {name}: exact_history=True was accepted")
            except ValueError as e:
                if "exact_history" not in str(e):
                    bad.append(f"{seed} {name}: the refusal does not name exact_history: {e!r:.100}")
            if game.state_hash() != before:
                bad.append(f"{seed} {name}: the refused call stepped the game")
        rb.fire(g, 7, int(ex["visit"]))
    assert not bad, f"EXH: {bad}"


# ------------------------------------------------------------------------------------------------ A5: Check 2 mode
def _ft_offer_state():
    def ok(deal, ex):
        s = _snap(ex, dollars=200)
        if not _full(s) or set(PRIVATE_JOKERS) & _held(s) or not any(c["center"] == "j_fortune_teller"
                                                                      for c in s["areas"]["shop_jokers"]):
            return False
        g = _game(s)
        return not pv.gate_j(g) and any(p["buy_key"] == "j_fortune_teller" for p in _eligible(s, g))

    hit = _find(ok)
    assert hit, "A5 test construction: no full development board with an eligible Fortune Teller buy"
    deal, ex = hit
    s = _snap(ex, dollars=200)
    p = next(p for p in _eligible(s, _game(s)) if p["buy_key"] == "j_fortune_teller")
    return deal, ex, rc.split(s)[0], p


def test_a5_check2_mode_scores_fortune_teller_trials_on_merit():
    """A5: on a rebuilt (draw A:0) full board where a pair buying Fortune Teller is eligible, scoring's `fire` returns
    the "private history" refusal, while `check2_fire` runs the trial: no refusal, and its first evaluation lists the
    Fortune Teller pair (canonical ids) among the eligible pairs. A recorded trade buying Fortune Teller is refused by
    `fire` and executed by `check2_fire` (both legs by identity)."""
    m = _need("A5", "round32_p2_map", "rebuild")
    rb = _need("A5", "round32_rr_bare", "fire")
    gate = _need("A5", "round32_replay_gate", "check2_fire")
    _need_dev()
    deal, ex, pub, p = _ft_offer_state()
    visit = int(ex["visit"])
    new = lambda: m.rebuild(copy.deepcopy(pub), _desc(visit), SEED)  # noqa: E731
    r0 = new()
    sell, buy = r0.ids[p["sell_sid"]], r0.ids[p["buy_sid"]]
    f = rb.fire(r0.game, deal, visit)
    assert f.refusal == "private history", f"A5: scoring's fire gave refusal {f.refusal!r} on a Fortune Teller trial"
    f = gate.check2_fire(new().game, deal, visit)
    assert f.refusal is None and f.evals, f"A5: check2_fire refused a Fortune Teller trial: {f.refusal!r}"
    assert [sell, buy] in [list(map(int, x)) for x in f.evals[0]["eligible"]], \
        "A5: check2_fire's first evaluation does not list the eligible Fortune Teller pair"
    trade = {"next": "trade", "sell_sid": sell, "buy_sid": buy}
    g = new().game
    before = g.state_hash()
    f = rb.fire(g, deal, visit, recorded=trade)
    assert f.refusal == "private history" and not f.actions and g.state_hash() == before, \
        f"A5: scoring's fire did not refuse a recorded Fortune Teller buy ({f.refusal!r})"
    g = new().game
    f = gate.check2_fire(g, deal, visit, recorded=trade)
    assert f.refusal is None and _acts(f) == [("SellCard", sell), ("BuyCard", buy)], \
        f"A5: check2_fire did not execute the recorded Fortune Teller buy (refusal {f.refusal!r}, {_acts(f)})"
    assert "j_fortune_teller" in _held(g.to_dict()), "A5: Fortune Teller not held after the Check 2 trade"


_A5_CHILD = """
import importlib, inspect, json, sys
sys.path.insert(0, sys.argv[1])
for name in ("round32_p2_map", "round32_p2_check", "round32_rr_bare"):
    importlib.import_module(name)
import round32_rr_bare as rb
print(json.dumps({"gate_loaded": "round32_replay_gate" in sys.modules,
                  "fire": list(inspect.signature(rb.fire).parameters)}))
"""


def test_a5_scoring_path_cannot_enter_check2_mode():
    """A5: importing every scoring module (round32_p2_map, round32_p2_check, round32_rr_bare) in a fresh process does
    not load round32_replay_gate, and `fire` takes exactly C7's parameters, so no scoring call can reach Check 2 mode.
    `check2_fire` raises ValueError on a game rebuilt from another draw (B:0, A:1) and on a full fixture snapshot."""
    _need("A5", "round32_p2_map", "rebuild")
    _need("A5", "round32_p2_check", "scorable")
    _need("A5", "round32_rr_bare", "fire")
    gate = _need("A5", "round32_replay_gate", "check2_fire")
    m = importlib.import_module("round32_p2_map")
    _need_dev()
    r = subprocess.run([sys.executable, "-c", _A5_CHILD, str(ROOT / "scripts")], capture_output=True, text=True,
                       timeout=600)
    assert r.returncode == 0, f"A5: importing the scoring modules failed: {r.stderr[-400:]}"
    got = json.loads(r.stdout.strip().splitlines()[-1])
    assert got["gate_loaded"] is False, "A5: a scoring module imports round32_replay_gate (Check 2 mode)"
    assert got["fire"] == ["game", "deal", "visit", "rerolls", "recorded", "exact_history"], \
        f"A5: fire's parameters {got['fire']} are not C7's"
    deal, ex, pub, _ = _ft_offer_state()
    games = [(s, m.rebuild(copy.deepcopy(pub), _desc(ex["visit"]), s).game) for s in ("round32-p2-B:0", "round32-p2-A:1")]
    fx = _fixtures()
    if fx:
        games.append(("fixture", _game(fx[0]["snapshot"])))
    bad = []
    for name, g in games:
        before = g.state_hash()
        try:
            gate.check2_fire(g, deal, int(ex["visit"]))
            bad.append(f"{name}: accepted")
        except ValueError:
            pass
        if g.state_hash() != before:
            bad.append(f"{name}: the refused call stepped the game")
    assert not bad, f"A5: check2_fire ran outside the Check 2 draw: {bad}"


# ------------------------------------------------------------------------------------------------ A5: fresh validation set
DISCLOSED = [(1, 980052), (1, 980254), (1, 980607)]


@functools.lru_cache(maxsize=None)
def _replay_rows() -> tuple:
    import csv
    return tuple(csv.DictReader(REPLAY_LIST.open(), delimiter="\t"))


def _fresh_hash(key: str, k: int) -> str:
    return hashlib.sha256(f"round32-a5-fresh-v1:{key}:{k}".encode()).hexdigest()


def _synthetic_game(copy_: int, deal: int, specs: list[dict]) -> dict:
    """One synthetic records document. Each spec is one firing evaluation: ante, board keys, and the buy keys of its
    eligible pairs. Every two specs share a firing (k = 0, 1)."""
    decisions, firings, pairs = [], [], []
    for n in range(0, len(specs), 2):
        visit, step = 9 + n, 60 + n
        key = f"{copy_}:{deal}:{visit}:{step}"
        evals = []
        for k, spec in enumerate(specs[n:n + 2]):
            row = len(decisions)
            decisions.append({"copy": copy_, "deal": deal, "row": row, "kind": "a" if k == 0 else "b", "visit": visit,
                              "step": step, "ante": spec["ante"],
                              "board": [{"sort_id": 10 + i, "key": b} for i, b in enumerate(spec["board"])]})
            evals.append({"k": k, "rerolls_before": k, "outcome": "no_pass", "next": "reroll" if k == 0 else "stop:floor",
                          "decision_row": row, "pairs": len(spec["buys"]), "eval": _row("no_pass", len(spec["buys"]))})
            for j, b in enumerate(spec["buys"]):
                pairs.append({**_pair(key, k, 11, 31 + j, False), "buy_key": b})
        firings.append({"key": key, "copy": copy_, "deal": deal, "visit": visit, "step": step, "stop": "floor",
                        "evaluations": len(evals), "rerolls": len(evals) - 1, "swap_k": -1, "evals": evals,
                        "helpers": []})
    return {"schema": rc.RECORDS_SCHEMA, "copy": copy_, "deal": deal, "decisions": decisions, "rr_firings": firings,
            "r_pairs": pairs}


GOOD = {"ante": 6, "board": ["j_joker", "j_banner"], "buys": ["j_greedy_joker", "j_fortune_teller"]}
EXCLUDED = {"ante 3": {**GOOD, "ante": 3},
            "board holds Fortune Teller": {**GOOD, "board": ["j_fortune_teller", "j_banner"]},
            "board holds Satellite": {**GOOD, "board": ["j_satellite", "j_banner"]},
            "no Fortune Teller or Satellite buy": {**GOOD, "buys": ["j_greedy_joker", "j_stencil"]}}


def _qualifies(spec: dict) -> bool:
    return (4 <= spec["ante"] <= 8 and not set(spec["board"]) & set(PRIVATE_JOKERS)
            and bool(set(spec["buys"]) & set(PRIVATE_JOKERS)))


def _fresh_records(normal_games: int = 8, disclosed: bool = True) -> tuple[list[dict], set]:
    """Records whose population (the set returned) is known by construction: in normal games, qualifying evaluations
    (Fortune Teller or Satellite buys, Antes 4-8) mixed with one evaluation of each excluded class; the six replay
    games and the disclosed copy-deals hold only qualifying evaluations, excluded by game. `disclosed=False` counts
    the disclosed copy-deals that are not replay games into the population (the selector run with no disclosed
    list)."""
    recs, population = [], set()
    replay = {(int(r["copy"]), int(r["deal"])) for r in _replay_rows()}
    extra = [{**GOOD, "ante": 4 + (g % 5)} for g in range(normal_games)]
    for copy_, deal in sorted(replay | set(DISCLOSED)):
        doc = _synthetic_game(copy_, deal, [GOOD, {**GOOD, "buys": ["j_satellite"]}])
        recs.append(doc)
        if not disclosed and (copy_, deal) not in replay:
            population |= {(f["key"], e["k"]) for f in doc["rr_firings"] for e in f["evals"]}
    for g in range(normal_games):
        specs = [extra[g], {**GOOD, "buys": ["j_satellite"], "ante": 8}, *EXCLUDED.values(), {**GOOD, "ante": 5},
                 {**GOOD, "board": ["j_cavendish"]}]
        doc = _synthetic_game(2, 990000 + g, specs)
        recs.append(doc)
        for f in doc["rr_firings"]:
            for e in f["evals"]:
                if _qualifies(specs[(f["visit"] - 9) + e["k"]]):
                    population.add((f["key"], e["k"]))
    return recs, population


def _members(res) -> list[tuple]:
    return [(str(f), int(k)) for f, k in res["members"]]


def test_a5_fresh_set_is_the_frozen_population_order_and_cut(capfd):
    """A5 option (ii), Freeze readings 1-2: on synthetic records, the members are exactly the first 20 of the
    population (every exclusion class tested: replay games, disclosed copy-deals, Antes outside 4-8, a board holding
    Fortune Teller or Satellite, no Fortune Teller or Satellite buy) by ascending SHA-256 hex of
    round32-a5-fresh-v1:<firing key>:<k>; all members when fewer than 20; the same for any order of records, firings
    and pair rows; the population size is reported; and the selector prints nothing."""
    gate = _need("A5-fresh", "round32_replay_gate", "fresh_set")
    rows = [dict(r) for r in _replay_rows()]
    bad = []
    for games in (8, 2, 0):
        recs, pop = _fresh_records(games)
        want = sorted(pop, key=lambda x: _fresh_hash(*x))[:20]
        res = gate.fresh_set(copy.deepcopy(recs), copy.deepcopy(rows), list(DISCLOSED))
        if not (isinstance(res, dict) and {"members", "population_size", "definition"} <= set(res)):
            pytest.fail(f"A5-fresh: fresh_set returned {res!r:.120}", pytrace=False)
        if _members(res) != want:
            extra = set(_members(res)) - pop
            bad.append(f"{games} games: members differ (outside the population: {sorted(extra)[:3]})")
        if res["population_size"] != len(pop):
            bad.append(f"{games} games: population_size {res['population_size']} != {len(pop)}")
        if not isinstance(res["definition"], str) or not res["definition"]:
            bad.append(f"{games} games: no population definition")
        for seed in (1, 2):
            rnd = random.Random(seed)
            shuffled = copy.deepcopy(recs)
            rnd.shuffle(shuffled)
            for doc in shuffled:
                rnd.shuffle(doc["rr_firings"])
                rnd.shuffle(doc["r_pairs"])
            if _members(gate.fresh_set(shuffled, copy.deepcopy(rows), list(DISCLOSED))) != want:
                bad.append(f"{games} games: the members depend on the record order (shuffle {seed})")
        _, pop_open = _fresh_records(games, disclosed=False)
        res = gate.fresh_set(copy.deepcopy(recs), copy.deepcopy(rows), [])
        want_open = sorted(pop_open, key=lambda x: _fresh_hash(*x))[:20]
        if res["population_size"] != len(pop_open) or _members(res) != want_open:
            bad.append(f"{games} games: with no disclosed list, the population is not the replay-only exclusion")
    assert len(_fresh_records(8)[1]) > 20 and len(_fresh_records(2)[1]) < 20, "A5-fresh test construction: sizes"
    printed = "".join(capfd.readouterr())
    keys = [f["key"] for doc in _fresh_records(8)[0] for f in doc["rr_firings"]]
    assert not [k for k in keys if k in printed], "A5-fresh: fresh_set printed member data"
    assert not bad, f"A5-fresh: {bad[:6]}"


def test_a5_verdict_reports_the_exception_and_the_fresh_set():
    """A5 Freeze reading 3: the verdict lists every evaluation the Check 2 exception applied to (among the 49 and in
    the fresh set), gives the fresh set's definition, population size and members, and its A5 note names firing
    1:980607:16:111 and states that its Fortune Teller pair statistics were seen."""
    gate = _need("A5-fresh", "round32_replay_gate", "gate_verdict")
    evals, c2, firings, c1 = _gate_lists()
    fresh, fr = _fresh_fixture(4)
    fresh["population_size"] = 37
    c2 = copy.deepcopy(c2)
    for i in (3, 17):
        c2[i]["exception"] = True
    fr = copy.deepcopy(fr)
    fr[2]["exception"] = False
    v = gate.gate_verdict(evals, c2, firings, c1, copy.deepcopy(fresh), fr)
    want = {(c2[i]["firing"], c2[i]["k"]) for i in (3, 17)} | {(r["firing"], r["k"]) for r in fr if r["exception"]}
    got = {(str(f), int(k)) for f, k in v.get("exception_evaluations") or []}
    assert got == want, f"A5-fresh: exception_evaluations {sorted(got)[:4]} != the {len(want)} flagged evaluations"
    fs = v.get("fresh_set") or {}
    assert fs.get("definition") == fresh["definition"] and fs.get("population_size") == 37 \
        and [list(x) for x in fs.get("members") or []] == fresh["members"], f"A5-fresh: fresh_set report {fs!r:.160}"
    note = str(v.get("a5_note"))
    assert "1:980607:16:111" in note and "pair statistics" in note, f"A5-fresh: the A5 note is {note!r:.160}"
