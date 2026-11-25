"""Round 32 Phase 2 replay gate: Check 1 and Check 2 over `lists/rr78_replay20.tsv` (plan 6.2 as amended by A3 v3
item 3 and A5 v3 option (ii); build stage 1 brief deliverable 5; code review r1 G1-G6, r2 G1-G6c and r3).

    python scripts/round32_replay_gate.py --verdict OUT.json --capture OUT/capture --campaign-log LOG.tsv \
        [--replay-list notes/decisions/rust_port/round32/lists/rr78_replay20.tsv]

`run` refuses (GateRefused), writing nothing, unless:
- the replay list's bytes hash to the plan's pin, `rust_scripted_shop.ROUND32_LIST_SHA256["rr78_replay20"]`;
- the last campaign-log row of phase "freeze" carrying `gate_head=<40 hex>` and `map_sha256=<64 hex>` names the
  repository HEAD, and every file the gate loads from `scripts/` (`implementation_files`), the map and the list are the
  bytes of that commit (`git ls-tree HEAD`), and the map hashes to map_sha256;
- every loaded `scripts/` module runs the code of its verified source (`_unverified_code`, r2 and r3 G5). Importing
  the gate (the CLI or any other process) first records the provenance of every `scripts/` module already loaded, the
  gate included (`_provenance`: refused if a bytecode file the source loader would accept, under any cache prefix or
  invalidation mode, holds other code), then installs a loader that compiles every later `scripts/` import from its
  source bytes and never reads or writes a `.pyc` (`_source_only_imports`). A module loaded later by anything else is
  refused. Bytecode changed, moved or removed after the import changes nothing;
- `capture` is an existing directory and the OUT verifies (`input_snapshot`: `accepted_games` and the capture folder
  its rows bind, r2 and r3 G6c), before any claim is spent;
- the verdict does not exist, and the claim is free (`_claim`).

**One binding execution per freeze and input** (r2 G6a, G6b). The claim is keyed on content, not on paths: the frozen
(gate_head, map_sha256), the pinned list digest and the OUT's verified input snapshot, which hashes only the canonical
verified inputs (r3 G6a: line basename and sha256, bound absences, coverage basename and sha256). It lives in the repository's
git common directory, `round32-gate-claims/inputs/<key>/`, so a copied or moved campaign log, verdict path or OUT
resolves to the same claim, and removing the log's or the verdict's folder frees nothing. A second index,
`round32-gate-claims/outs/<freeze and OUT path>/`, names each input snapshot this freeze has claimed at one OUT
location; a run over the same OUT whose accepted inputs changed since an attempt is refused. A run takes an exclusive
lock (`flock`) on both folders and holds it through computation and publication, so no other run, thread or process,
gets past the claim while an attempt runs; the lock ends when the attempt returns, raises or its process dies. Under
the lock, state is made with `mkdir`: `attempt-1` (with a folder named by the digest of its verdict, capture and
campaign-log paths), `attempt-2` (the one pre-declared retry) and `published`. The winning run writes its start marker
`<verdict>.started` (`.retry.started` for the retry) holding its inputs, computes everything in memory over the games
it verified and claimed (r3 G6b: `compute` reads the claimed acceptance rows, and every part read must hash to them),
prints no per-evaluation result, refuses to publish if the input snapshot changed during the run, and publishes the
verdict once: `publishing`, then a temporary file in the verdict's folder renamed onto the verdict (refused if a
verdict appeared meanwhile), then `published`. The first verdict, complete or incomplete, binds, also when the
process stopped after the rename and before `published`: the retry finds `publishing` with no temporary file. The retry runs only after attempt 1 ended without a verdict, with a
campaign-log row of phase "gate_retry" naming the same gate_head and map_sha256, over the same input snapshot and
the same verdict, capture and campaign-log paths. A refused run spends neither the attempt nor the retry. The claim
is per machine (per repository): a run on another machine's clone has its own registry.

**Inputs from acceptance** (G3). `capture` is the `capture/` folder of the production dispatcher OUT. The games are
`round32_check.accepted_games(OUT, "census")`, each re-verified against its acceptance row, and every part is read at
the path its row binds and parsed from bytes that hash to the bound sha256 (`_accepted_part`); a part changed after
acceptance stops the run. Replay and fresh inputs come only from accepted games, and an accepted game's records
document must name that game (its copy and deal, every firing key, every decision row; `_foreign`, r2 G3), or the
fresh population is unknown.

- **Check 1** (per firing): the fixture's full snapshot, `round32_rr_bare.fire(exact_history=True)` with the original
  deal and visit; the initial hash, the ordered helper actions (type, entity sort id and card selection, r2 G1),
  every post-step hash and the
  stop compare with the fixture. A fixture or archived firing whose stop and reroll count are not its replay-list
  row's (`firing_stop`, `rerolls`) makes that firing's comparisons unavailable (`_listed`).
- **Check 2** (per evaluation k, 49 in all; `_check2`): the evaluation's decision row is bound to its firing, visit,
  count, point (the kind (a) exit at k = 0, the kind (b) post-reroll point at k >= 1; one row at that full point, r3
  G2), artifact keys (each full key one record per artifact document, r2 G2) and public digest (`bound_decision`,
  G2). Its public part is rebuilt by the frozen map with draw `round32-p2-A:0`, after the scorability checker passes it with the archived RR78 visit facts; then `check2_fire` runs with the original deal and
  visit at count k and never sees the archived decision. Outcome, the full eligible set, the chosen pair, both trade
  legs and the next decision compare with the archive through the canonical rebinding (`compare_evaluation`), which
  first validates the archived firing as one consistent record (`archived_firing`, G1).
- **A5's Check 2 mode** lives only here (`check2_fire`): an R trial whose post-trade board holds Fortune Teller or
  Satellite runs at the reconstructed usage and is compared on merit, and a chosen or recorded trade buying either
  executes. A decision state holding either joker stays "private history". The scoring modules never import this module.
- **A5's fresh validation set** (`fresh_set`), evaluated like Check 2, must also match. A missing or ambiguous
  selection fact, an evaluation whose r_pairs rows are not its archived `pairs` count with distinct pair identities
  (r2 G4), or an accepted game whose records part is absent, unreadable or another game's, leaves the population
  unknown: `fresh_set["incomplete"]`, and the verdict does not pass (G4). So do an incomplete firing inventory, a buy key that is
  not a nonempty string, an in-scope evaluation without a private buy whose eligible set is short (R's current_fail
  included), and a verified coverage receipt failing `firings` or `values` (r3 G4).

Statuses: a comparison is "equal", "mismatch" (a failure), or "unavailable", "unscorable" or "ambiguous" (incomplete).
An unexpected exception inside one comparison is recorded as "unavailable" with its type: incomplete, never a pass.
"""
from __future__ import annotations

import argparse
import ast
import contextvars
import csv
import functools
import gzip
import hashlib
import io
import json
import os
import re
import subprocess
import sys
from pathlib import Path


def _pyc_code(cfile: Path, source: Path, src: bytes):
    """The code object the standard source loader would take from `cfile` for `source` (CPython's validation: magic,
    then a timestamp pyc's source mtime and size, or a hash pyc's source hash unless unchecked), or None when it would
    compile the source instead."""
    import _imp
    import marshal
    from importlib.util import MAGIC_NUMBER, source_hash
    try:
        data = cfile.read_bytes()
    except OSError:
        return None
    if len(data) < 16 or data[:4] != MAGIC_NUMBER:
        return None
    flags = int.from_bytes(data[4:8], "little")
    if flags & 1:
        mode = _imp.check_hash_based_pycs
        if mode != "never" and (flags & 2 or mode == "always") and data[8:16] != source_hash(src):
            return None
    else:
        st = source.stat()
        if int.from_bytes(data[8:12], "little") != int(st.st_mtime) & 0xFFFFFFFF or \
                int.from_bytes(data[12:16], "little") != st.st_size & 0xFFFFFFFF:
            return None
    try:
        return marshal.loads(data[16:])
    except (EOFError, ValueError, TypeError):
        return _UNREADABLE                          # bytecode the loader cannot read is never the source's code


_UNREADABLE = object()


@functools.lru_cache(maxsize=256)
def _source_code(src: bytes, path: str):
    return compile(src, path, "exec", dont_inherit=True)


def _provenance(scripts: Path) -> dict[str, str | None]:
    """At the gate's import (code review r3 G5): for every `scripts/` module already loaded, the gate itself included,
    None when its code is its source's as far as the files on disk at this moment show, else why not: loaded from a
    non-source file or by another loader, or a bytecode file at its cache path (any prefix, any invalidation mode)
    that the source loader would accept holds other code. A module whose bytecode is gone by then shows nothing."""
    from importlib.machinery import SourceFileLoader
    from importlib.util import cache_from_source
    out: dict[str, str | None] = {}
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if not f or Path(f).resolve().parent != scripts:
            continue
        p, spec = Path(f).resolve(), getattr(m, "__spec__", None)
        loader, why = getattr(spec, "loader", None), None
        if p.suffix != ".py":
            why = f"loaded from {p.name}"
        elif spec is None:
            why = None if m is sys.modules.get("__main__") else "no import spec"
        elif getattr(loader, "round32_source_only", False):
            why = None
        elif type(loader) is not SourceFileLoader:
            why = f"loader {type(loader).__name__}"
        else:
            src = p.read_bytes()
            for c in dict.fromkeys(x for x in (spec.cached, cache_from_source(str(p))) if x):
                code = _pyc_code(Path(c), p, src)
                if code is not None and code != _source_code(src, str(p)):
                    why = f"bytecode {c} is not its source's"
        out[name] = why
    return out


def _source_only_imports(scripts: Path) -> None:
    """Every `scripts/` module this process imports from now on is compiled from its source bytes, never read from a
    `.pyc` (whatever its invalidation mode or cache prefix), and none is written (code review r2 and r3 G5). Installed
    when the gate is imported, before it imports any other `scripts/` module."""
    from importlib.machinery import SOURCE_SUFFIXES, FileFinder, SourceFileLoader
    if any(getattr(h, "round32_scripts", None) == scripts for h in sys.path_hooks):
        return

    class SourceOnlyLoader(SourceFileLoader):
        round32_source_only = True

        def path_stats(self, path):                 # without stats, SourceLoader.get_code compiles the source
            raise OSError("a verified scripts/ module is compiled from its source, never from bytecode")

    def hook(path):
        if Path(path or ".").resolve() != scripts:
            raise ImportError("not the scripts folder")
        return FileFinder(path, (SourceOnlyLoader, SOURCE_SUFFIXES))

    hook.round32_scripts = scripts
    sys.path_hooks.insert(0, hook)
    sys.path_importer_cache.clear()


_SCRIPTS = Path(__file__).resolve().parent
_PROVENANCE = _provenance(_SCRIPTS)                 # before any other scripts/ import (r3 G5)
_source_only_imports(_SCRIPTS)

import replacement_rule as rr  # noqa: E402 (after the source-only import path, G5)
import round32_capture as rc
import round32_check as acceptance
import round32_p2_check as checker
import round32_p2_map as pm
import round32_rr_bare as rb
import rust_scripted_shop as rss
from jackdaw.engine.actions import BuyCard, SellCard

ROOT = Path(__file__).resolve().parents[1]          # the checkout whose HEAD the freeze names (tests patch it)
SOURCE = Path(__file__).resolve().parents[1]        # where this process loaded the gate from
MAP_REL = "notes/decisions/rust_port/round32/phase2_map.md"
LIST_REL = "notes/decisions/rust_port/round32/lists/rr78_replay20.tsv"
MAP_MD, REPLAY_LIST = SOURCE / MAP_REL, SOURCE / LIST_REL
LIST_SHA256 = rss.ROUND32_LIST_SHA256["rr78_replay20"]
CHECK2_DRAW = "round32-p2-A:0"
EXPECTED_EVALS, EXPECTED_FIRINGS, FRESH_MAX = 49, 20, 20
DISCLOSED = ((1, 980052), (1, 980254), (1, 980607))               # A5 Freeze reading 2
NEXT_ROUND = {"type": "NextRound", "entity_sid": None, "target_sids": []}
FRESH_DEFINITION = ("every R evaluation k of an RR78 firing in a Phase 1 game the production dispatcher OUT accepted "
                    "(round32_check.accepted_games, records read at the bytes the acceptance row binds) whose decision "
                    "row has ante 4-8 and a board holding neither Fortune Teller nor Satellite, and whose r_pairs rows "
                    "at (firing, k) include a buy of either, outside the six games of rr78_replay20.tsv and the "
                    "disclosed copy-deals (copy 1 of 980052, 980254, 980607); members: the first 20 by ascending "
                    "SHA-256 hex of round32-a5-fresh-v1:<firing key>:<k>")
A5_NOTE = ("A5 v3 (option (ii)) was adopted after its trigger was seen: firing 1:980607:16:111 is the case known before "
           "the gate ran, and the coordinator had seen that firing's Fortune Teller pair statistics. The Check 2 "
           "exception tests the reconstructed-usage approximation; it does not license it in scoring.")


class GateRefused(RuntimeError):
    """The gate does not run (another list, head, implementation or map, an earlier verdict or claim)."""


class ArchiveGap(ValueError):
    """Archived evidence that is missing, malformed, inconsistent ("unavailable") or ambiguous ("ambiguous")."""

    def __init__(self, why: str, status: str = "unavailable") -> None:
        super().__init__(why)
        self.status = status


def _int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _need(cond, why: str, status: str = "unavailable") -> None:
    if not cond:
        raise ArchiveGap(why, status)


def _fields(v, keys: tuple, where: str) -> dict:
    _need(isinstance(v, dict), f"{where}: not an object")
    _need(not (missing := [k for k in keys if k not in v]), f"{where}: missing {missing if isinstance(v, dict) else ''}")
    return v


def _ints(v: dict, keys: tuple, where: str) -> None:
    _need(all(_int(v[k]) for k in keys), f"{where}: {[k for k in keys if not _int(v[k])]} not ints")


def _key_parts(key) -> tuple[int, int, int, int]:
    """(copy, deal, visit, step) of a firing key `copy:deal:visit:step`."""
    parts = key.split(":") if isinstance(key, str) else []
    _need(len(parts) == 4 and all(p.isdigit() for p in parts), f"firing key {key!r} is not copy:deal:visit:step")
    return tuple(int(p) for p in parts)


# ------------------------------------------------------------------------------------------------ Check 2 mode
def check2_fire(game, deal: int, visit: int, rerolls: int = 0, recorded: dict | None = None) -> rb.Firing:
    """A5's Check 2 mode on a game rebuilt with the Check 2 draw: the first R evaluation (after `recorded`, if given)
    and the trade it commits; Fortune Teller and Satellite trials and trades on merit, a board holding either refused.
    Raises ValueError on any other run seed (another draw, a full fixture snapshot) and on inputs outside the RR78
    domain. Composed here from the adapter's guard-free blocks, so the scoring modules hold no relaxed mode."""
    seed = rb.run_seed(game)
    if seed != CHECK2_DRAW and not seed.startswith(CHECK2_DRAW + ":"):
        raise ValueError(f"check2_fire: run seed {seed!r} is not the Check 2 draw {CHECK2_DRAW}")
    rb.check_inputs(rerolls, recorded)
    out, k = rb.Firing(), rerolls
    if rb.holds_private(game):
        out.refusal = rb.PRIVATE_HISTORY
        return out
    if recorded is not None:
        why, plan = rb.recorded_plan(game, k, recorded, forbid=())   # A5: trades on merit
        if why:
            out.refusal = why
            return out
        k = rb.apply_recorded(game, out, k, recorded, plan)
        if out.stop:
            return out
        if rb.holds_private(game):
            out.refusal = rb.PRIVATE_HISTORY
            return out
    trials: list[set] = []

    def pre(d0, i, c_sid, a):
        post = rr.preflight(d0, i, c_sid, a)
        trials.append({rr.key_of(c) for c in post["areas"]["jokers"]})
        return post

    ev, rec, stop = rb.evaluation(game, k, lambda d, **kw: rr.evaluate(d, deal=deal, visit=visit, cfg=rr.CONFIG,
                                                                        pre=pre, **kw))
    if any(t & set(rb.PRIVATE) for t in trials):
        out.private_trials.append(0)
    out.evals.append(ev)
    if ev["next"] == "trade":
        p = rec.choice
        rb.trade(game, out, p["i"], p["buy_sid"], p["a"], p["post"])
        out.stop = "swap"
    else:
        out.stop = stop
    return out


# ------------------------------------------------------------------------------------------------ archived firings (G1)
FIRING_KEYS = ("key", "stop", "swap_k", "rerolls", "evaluations", "evals", "helpers")
EVAL_KEYS = ("k", "rerolls_before", "outcome", "next", "decision_row", "pairs", "eval")
PAIR_KEYS = ("firing", "k", "sell_sid", "buy_sid")
HELPER_KEYS = ("type", "entity_sid", "cards", "card_sids")      # the resolved action's full shape (code review r2 G1)
ROW_COUNTS = tuple(c for c in rr.PAIR_COUNTS if c == "pairs_legal" or c.startswith("inel_"))


def archived_firing(firing, r_pairs) -> dict:
    """The one validated view of an archived RR78 firing that every comparison reads (code review r1 G1), or
    ArchiveGap. The record must be what `round32_capture.Capture.after_rr` writes from `fire_rr`:
    - identity: a `copy:deal:visit:step` key, any copy/deal/visit/step field equal to it;
    - evaluations k = 0..n-1 in order, n = `evaluations` >= 1, each with `rerolls_before` k, a decision in the RR78
      domain that is "reroll" exactly before the last, distinct decision rows, an R row with the evaluation's outcome
      and integer pair counts; a swap outcome is the trade branch and its row names the chosen pair;
    - the firing: `rerolls` n-1, `stop` the last decision's ("swap" for a trade), `swap_k` its k or -1;
    - helpers in order: one Reroll (no entity) per reroll decision, then for a trade one sale then one buy whose
      entities are the chosen pair; none carries a card selection (`cards` and `card_sids` present and None, r2 G1);
    - the firing's r_pairs rows: each at an evaluation k, integer ids, a unique (sale, buy) identity per k, as many as
      the evaluation's `pairs`.
    Returns {"key", "copy", "deal", "visit", "step", "evals": [{**evaluation, "rows": pair rows}], "legs"}."""
    f = _fields(firing, FIRING_KEYS, "firing")
    ident = dict(zip(("copy", "deal", "visit", "step"), _key_parts(f["key"])))
    _need(all(f[x] == v for x, v in ident.items() if x in f), f"firing {f['key']}: identity fields differ from its key")
    evals = f["evals"]
    _need(isinstance(evals, list) and evals, "firing: no evaluations")
    _ints(f, ("evaluations", "rerolls", "swap_k"), "firing")
    n = len(evals)
    _need(f["evaluations"] == n, f"firing: evaluations {f['evaluations']} with {n} evaluation records")
    out = []
    for j, e in enumerate(evals):
        where = f"evaluation {j}"
        _fields(e, EVAL_KEYS, where)
        _ints(e, ("k", "rerolls_before", "decision_row", "pairs"), where)
        _need(e["k"] == j and e["rerolls_before"] == j, f"{where}: k {e['k']}, rerolls_before {e['rerolls_before']}")
        _need(e["next"] in rb.NEXT_DECISIONS and (e["next"] == "reroll") == (j < n - 1),
              f"{where}: next {e['next']!r} (only the last evaluation ends the firing)")
        _need((e["outcome"] == "swap") == (e["next"] == "trade"), f"{where}: outcome {e['outcome']!r}, next {e['next']!r}")
        row = _fields(e["eval"], ("outcome", *ROW_COUNTS), f"{where} R row")
        _need(row["outcome"] == e["outcome"], f"{where}: R row outcome {row['outcome']!r} != {e['outcome']!r}")
        _need(all(_int(row[c]) and row[c] >= 0 for c in ROW_COUNTS), f"{where}: R row pair counts not counts")
        if e["outcome"] == "swap":
            _fields(row, ("sell_sid", "buy_sid"), f"{where} R row")
            _ints(row, ("sell_sid", "buy_sid"), f"{where} R row")
        out.append({**e, "rows": []})
    _need(len({e["decision_row"] for e in evals}) == n, "firing: two evaluations share a decision row")
    last = evals[-1]
    is_trade = last["next"] == "trade"
    _need(f["rerolls"] == n - 1 and f["stop"] == ("swap" if is_trade else last["next"][len("stop:"):])
          and f["swap_k"] == (n - 1 if is_trade else -1),
          f"firing: rerolls {f['rerolls']}, stop {f['stop']!r}, swap_k {f['swap_k']} with {n} evaluations")
    helpers = f["helpers"]
    _need(isinstance(helpers, list), "firing: helpers not a list")
    want = [rc.REROLL] * (n - 1) + ([rc.SELL_JOKER, rc.BUY] if is_trade else [])
    for i, h in enumerate(helpers):
        _helper_domain(h, f"helper {i}")
        _need(h["cards"] is None and h["card_sids"] is None, f"helper {i}: a Reroll, sale or buy with a card selection")
    _need([h["type"] for h in helpers] == want, f"firing: helper types {[h['type'] for h in helpers]} are not {want}")
    _need(all(h["entity_sid"] is None for h in helpers[:n - 1]), "firing: a reroll helper names an entity")
    legs = None
    if is_trade:
        legs = [helpers[n - 1]["entity_sid"], helpers[n]["entity_sid"]]
        chosen = [last["eval"]["sell_sid"], last["eval"]["buy_sid"]]
        _need(all(_int(x) for x in legs) and legs == chosen, f"firing: trade legs {legs} are not the chosen {chosen}")
    _need(isinstance(r_pairs, list), "r_pairs: not a list")
    for i, p in enumerate(r_pairs):
        if not isinstance(p, dict) or p.get("firing") != f["key"]:
            _need(isinstance(p, dict) and "firing" in p, f"r_pairs row {i}: no firing key")
            continue
        _fields(p, PAIR_KEYS, f"r_pairs row {i}")
        _ints(p, ("k", "sell_sid", "buy_sid"), f"r_pairs row {i}")
        _need(0 <= p["k"] < n, f"r_pairs row {i}: k {p['k']} is not an evaluation of the firing")
        out[p["k"]]["rows"].append(p)
    for e in out:
        ident_pairs = [(p["sell_sid"], p["buy_sid"]) for p in e["rows"]]
        _need(len(set(ident_pairs)) == len(ident_pairs), f"evaluation {e['k']}: a pair identity appears twice",
              "ambiguous")
        _need(len(ident_pairs) == e["pairs"], f"evaluation {e['k']}: {len(ident_pairs)} pair rows, pairs {e['pairs']}")
    return {"key": f["key"], **ident, "evals": out, "legs": legs}


def _eligible_complete(ev: dict) -> bool:
    """The archived eligible set is complete when its r_pairs rows number pairs_legal minus the inel_* counts (R's
    current_fail stops before recording them)."""
    row = ev["eval"]
    return len(ev["rows"]) == row["pairs_legal"] - sum(row[c] for c in ROW_COUNTS if c.startswith("inel_"))


def compare_evaluation(firing: dict, k: int, r_pairs: list, got: dict, ids: dict) -> dict:
    """One archived evaluation against the adapter's (C8): outcome, the full eligible set, the chosen pair, both trade
    legs and the next decision, captured ids joined to canonical ids through `ids`. "unavailable" (with `why`) when
    the archived firing is not one complete, consistent record (`archived_firing`), lacks evaluation k or its full
    eligible set, or names an id outside `ids`; "ambiguous" for a duplicated pair identity. Never compares a partial
    record."""
    try:
        f = archived_firing(firing, r_pairs)
        _need(_int(k) and 0 <= k < len(f["evals"]), f"no evaluation k={k!r}")
        ev = f["evals"][k]
        if not _eligible_complete(ev):
            return {"status": "unavailable", "fields": ["eligible"], "why": "the archived eligible set is partial"}

        def bind(sid) -> int:
            _need(sid in ids, f"captured id {sid} is outside the canonical map")
            return int(ids[sid])

        legs = f["legs"] if ev["next"] == "trade" else None
        want = {"outcome": ev["outcome"], "eligible": sorted([bind(p["sell_sid"]), bind(p["buy_sid"])]
                                                             for p in ev["rows"]),
                "chosen": [bind(ev["eval"]["sell_sid"]), bind(ev["eval"]["buy_sid"])] if ev["outcome"] == "swap"
                else None,
                "legs": None if legs is None else [bind(x) for x in legs], "next": ev["next"]}
    except ArchiveGap as e:
        return {"status": e.status, "fields": ["archive"], "why": str(e)}
    have = {"outcome": got.get("outcome"), "eligible": sorted([int(a), int(b)] for a, b in got.get("eligible") or []),
            "chosen": None if got.get("chosen") is None else [int(x) for x in got["chosen"]],
            "legs": None if got.get("legs") is None else [int(x) for x in got["legs"]], "next": got.get("next")}
    fields = [x for x in want if want[x] != have[x]]
    return {"status": "mismatch" if fields else "equal", "fields": fields}


def _helper_domain(h, where: str) -> dict:
    """One archived helper's shape and identity domain (code review r2 and r3 G1), or ArchiveGap: the four shape fields
    present; `type` an int (not a bool, float or string) naming Reroll, SellCard or BuyCard; `entity_sid` None for a
    Reroll and an int for a sale or buy. A card selection is compared, not refused here."""
    _fields(h, HELPER_KEYS, where)
    _need(_int(h["type"]) and h["type"] in (rc.REROLL, rc.SELL_JOKER, rc.BUY), f"{where}: type {h['type']!r} is not "
          "an integer Reroll, SellCard or BuyCard type")
    _need(h["entity_sid"] is None if h["type"] == rc.REROLL else _int(h["entity_sid"]),
          f"{where}: entity_sid {h['entity_sid']!r} is not {'null' if h['type'] == rc.REROLL else 'an integer'}")
    return h


def compare_check1(fixture: dict, initial_hash: str, firing) -> dict:
    """Check 1 (A3 item 3): the initial hash, every resolved helper action in order with its full shape (type, entity
    sort id and card selection: the adapter's Reroll, SellCard and BuyCard carry none, code review r2 G1), each
    post-step hash and the stop. A fixture helper lacking a shape field or outside the identity domain
    (`_helper_domain`, r3 G1) is "unavailable"; `index`, `trace_index` and `step` are wrapper metadata and not
    compared."""
    helper_types = {rc.REROLL: "Reroll", rc.SELL_JOKER: "SellCard", rc.BUY: "BuyCard"}
    trace = fixture["helper_trace"]
    try:
        for i, h in enumerate(trace):
            _helper_domain(h, f"fixture helper {i}")
    except ArchiveGap as e:
        return {"status": e.status, "fields": ["fixture"], "why": str(e)}
    want = [(helper_types[h["type"]], h["entity_sid"], h["cards"], h["card_sids"]) for h in trace]
    have = [(type(a["action"]).__name__, a["entity_sid"], None, None) for a in firing.actions]
    fields = [name for name, bad in (("initial_hash", initial_hash != fixture["pre_hash"]),
                                     ("refusal", firing.refusal is not None),
                                     ("actions", have != want),
                                     ("hashes", list(firing.hashes) != [h["hash_after"] for h in trace]),
                                     ("stop", firing.stop != fixture["stop"])) if bad]
    return {"status": "mismatch" if fields else "equal", "fields": fields}


# ------------------------------------------------------------------------------------------------ decision rows (G2)
def bound_decision(docs: dict, key: str, k: int, deal: int) -> dict:
    """Evaluation k of firing `key` bound to its own decision row and artifact records (code review r1 G2), or
    ArchiveGap. The records document is game (copy, deal) of the key and of `deal`; the firing record is unique and
    valid (`archived_firing`); its evaluation's decision row is unique and is that firing's point at count k (the
    capture writer's row): same copy, deal and visit, step = firing step + k, phase shop, kind "a" with the NextRound
    exit proposal at k = 0, kind "b" with `rr_k` = k and no proposal at k >= 1, linked to the firing (`rr_firing`, and
    `rr_next` and `scripted_exclusions` where present). Its full key [copy, deal, step, order, kind] names exactly one
    record in each artifact document ("ambiguous" otherwise, code review r2 G2), and its `public_ref` names that public
    and hidden record, whose blobs hash to their names, and whose parts hash to the row's
    `public_sha256`. Returns {"record", "firing", "evaluation", "row", "public", "hidden", "rr78"}: the archived
    firing as stored and validated, and `rr78`, the archived visit facts (count k and the recorded decision) for the
    checker only."""
    records, public, hidden = docs["records"], docs["public"], docs["hidden"]
    copy_, gdeal, visit, step = _key_parts(key)
    _fields(records, ("copy", "deal", "rr_firings", "decisions", "r_pairs"), "records document")
    _need([records["copy"], records["deal"], deal] == [copy_, gdeal, gdeal],
          f"records document {records['copy']}:{records['deal']} (deal argument {deal}) is not the game of {key}")
    firings = [x for x in records["rr_firings"] if isinstance(x, dict) and x.get("key") == key]
    _need(firings, f"no firing record {key}")
    _need(len(firings) == 1, f"{len(firings)} firing records {key}", "ambiguous")
    f = archived_firing(firings[0], records["r_pairs"])
    _need(_int(k) and 0 <= k < len(f["evals"]), f"no evaluation k={k!r}")
    ev = f["evals"][k]
    rows = [r for r in records["decisions"] if isinstance(r, dict) and r.get("row") == ev["decision_row"]]
    _need(rows, f"no decision row {ev['decision_row']}")
    _need(len(rows) == 1, f"{len(rows)} decision rows {ev['decision_row']}", "ambiguous")
    row = _fields(rows[0], ("copy", "deal", "visit", "step", "order", "kind", "phase", "proposal", "rr_firing",
                            "public_ref", "public_sha256"), "decision row")
    point = [row["copy"], row["deal"], row["step"], row["order"], row["kind"]]
    at = sum(1 for r in records["decisions"] if isinstance(r, dict) and
             [r.get(x) for x in ("copy", "deal", "step", "order", "kind")] == point)
    _need(at == 1, f"{at} decision rows at the full capture point {point}", "ambiguous")          # r3 G2
    kind = "a" if k == 0 else "b"
    _need([row["copy"], row["deal"], row["visit"], row["step"], row["phase"], row["kind"], row["rr_firing"]]
          == [copy_, gdeal, visit, step + k, "shop", kind, key],
          f"decision row {row['row']} is not the kind ({kind}) point of {key} at k={k}")
    if k == 0:
        _need(isinstance(row["proposal"], dict) and row["proposal"].get("type") == rc.NEXT_ROUND and
              row.get("rr_k") is None, f"decision row {row['row']}: not the NextRound exit proposal")
    else:
        _need(row["proposal"] is None and row.get("rr_k") == k, f"decision row {row['row']}: not post-reroll point {k}")
    _need(row.get("rr_next", ev["next"]) == ev["next"], f"decision row {row['row']}: rr_next is not the firing's")
    sx = row.get("scripted_exclusions")
    if sx is not None:
        _need(isinstance(sx, dict) and [sx.get(x) for x in ("rule", "firing", "k", "outcome", "next")]
              == ["RR78", key, k, ev["outcome"], ev["next"]], f"decision row {row['row']}: scripted exclusions differ")
    ref, want_key = row["public_ref"], [copy_, gdeal, row["step"], row["order"], kind]
    _need([public.get("copy"), public.get("deal")] == [copy_, gdeal] and
          all(hidden.get(x, v) == v for x, v in (("copy", copy_), ("deal", gdeal))),
          "an artifact document is not this game's")
    for name, doc in (("public", public), ("hidden", hidden)):
        recs = doc.get("records")
        _need(isinstance(recs, list), f"{name} records absent")
        same = sum(1 for r in recs if isinstance(r, dict) and r.get("key") == want_key)
        _need(same <= 1, f"{same} {name} records under the full key {want_key}", "ambiguous")      # r2 G2
        _need(_int(ref) and 0 <= ref < len(recs) and isinstance(doc.get("blobs"), dict), f"{name} record {ref} absent")
        _fields(recs[ref], ("key", "parts"), f"{name} record {ref}")
        _need(recs[ref]["key"] == want_key, f"{name} record {ref}: key {recs[ref]['key']} is not {want_key}")
    pparts, hparts = public["records"][ref]["parts"], hidden["records"][ref]["parts"]
    _need(isinstance(pparts, dict) and isinstance(_fields(hparts, ("tree", "perm"), "hidden parts")["tree"], dict),
          "artifact parts malformed")
    _need(row["public_sha256"] == rc.public_sha(pparts), f"decision row {row['row']}: public digest differs")
    names = list(pparts.values()) + list(hparts["tree"].values()) + [hparts["perm"]]
    blobs = [public["blobs"]] * len(pparts) + [hidden["blobs"]] * (len(names) - len(pparts))
    _need(all(h in b and rc.sha(b[h]) == h for h, b in zip(names, blobs)), "an artifact blob does not hash to its name")
    legs = f["legs"] if ev["next"] == "trade" else [None, None]
    return {"record": firings[0], "firing": f, "evaluation": ev, "row": row, "public": public, "hidden": hidden,
            "rr78": {"rerolls": k, "next": ev["next"], "sell_sid": legs[0], "buy_sid": legs[1]}}


def _listed(found: dict, row: dict | None, where: str) -> None:
    """The archived firing (or fixture) is the replay list's row: its stop and reroll count (code review r1 call 19)."""
    if row is not None:
        _need([found.get("stop"), found.get("rerolls")] == [row["firing_stop"], int(row["rerolls"])],
              f"{where}: stop {found.get('stop')!r}, rerolls {found.get('rerolls')!r} are not the replay list's "
              f"{row['firing_stop']!r}, {row['rerolls']}")


def _check2(game_docs: dict, key: str, k: int, deal: int, listed: dict | None = None) -> dict:
    """One Check 2 evaluation (A3 item 3, A5) from its bound decision row's public and hidden parts; `listed`, the
    replay-list row of a replay firing (None for a fresh member)."""
    if any(game_docs.get(x) is None for x in ("records", "public", "hidden")):
        return {"status": "unavailable", "why": "capture part absent"}
    try:
        b = bound_decision(game_docs, key, k, deal)
        _listed(b["record"], listed, "the archived firing")
    except ArchiveGap as e:
        return {"status": e.status, "why": str(e)}
    pub, hid = rc.record_state(b["public"], b["hidden"], int(b["row"]["public_ref"]))
    visit = b["firing"]["visit"]
    desc = {"token": "check2", "shape": "shop", "kind": b["row"]["kind"], "visit": visit, "rule": None,
            "candidate": None, "first_action": dict(NEXT_ROUND), "rr78": b["rr78"]}
    chk = checker.scorable(pub, hid, desc)
    if not chk["ok"]:
        return {"status": "unscorable", "why": chk["reason"]}
    built = pm.rebuild(pub, desc, CHECK2_DRAW)
    f = check2_fire(built.game, deal, visit, rerolls=k)
    if f.refusal is not None or not f.evals:
        return {"status": "unscorable", "why": f.refusal or "no evaluation"}
    ev = f.evals[0]
    legs = [a["entity_sid"] for a in f.actions if isinstance(a["action"], (SellCard, BuyCard))]
    got = {**ev, "legs": legs if ev["next"] == "trade" else None}
    res = compare_evaluation(b["record"], k, game_docs["records"]["r_pairs"], got, built.ids)
    exception = 0 in f.private_trials
    diag = [s for s in ev["stats"] if s["buy_key"] in rb.PRIVATE] if exception else []
    return {**res, "exception": exception, "diagnostics": diag}


def _check1(fixtures, key: str, deal: int, visit: int, listed: dict | None = None) -> dict:
    from jackdaw.core.game import Game, _from_json
    hits = [f for f in fixtures or [] if f.get("firing") == key]
    if len(hits) != 1:
        return {"status": "unavailable", "why": f"{len(hits)} fixtures"}
    fx = hits[0]
    try:
        _listed(fx, listed, "the fixture")
    except ArchiveGap as e:
        return {"status": e.status, "why": str(e)}
    g = Game.from_dict(_from_json(fx["snapshot"]))
    initial = g.state_hash()
    return compare_check1(fx, initial, rb.fire(g, deal, visit, exact_history=True))


# ------------------------------------------------------------------------------------------------ the verdict (G4)
def _tally(expected: list, results: list, check: str, keyf, failures: list, incomplete: list) -> None:
    for exp in expected:
        hits = [r for r in results if keyf(r) == exp]
        tag = {"check": check, "item": list(exp) if isinstance(exp, tuple) else exp}
        if len(hits) != 1:
            incomplete.append({**tag, "status": "missing" if not hits else "duplicate"})
        elif hits[0]["status"] == "mismatch":
            failures.append({**tag, "status": "mismatch", "fields": hits[0].get("fields", [])})
        elif hits[0]["status"] != "equal":
            incomplete.append({**tag, "status": hits[0]["status"], "why": hits[0].get("why", "")})
    for r in results:
        if keyf(r) not in expected:
            incomplete.append({"check": check, "item": keyf(r), "status": "unexpected"})


def gate_verdict(expected_evals, check2, expected_firings, check1, fresh, fresh_results) -> dict:
    """Pass only with all 49 evaluations and 20 Check 1 firings present once and equal, and a complete fresh set
    whose members are unique, number min(population, 20) > 0, and are each equal (C8, code review r1 G4). Failures
    (mismatches) and incomplete comparisons are listed separately; an incomplete fresh set keeps every comparison."""
    failures: list = []
    incomplete: list = []
    exp_e = [(str(f), int(k)) for f, k in expected_evals]
    exp_f = [str(f) for f in expected_firings]
    members = [(str(f), int(k)) for f, k in fresh["members"]]
    population = fresh["population_size"]
    unknown = list(fresh.get("incomplete") or [])
    if len(set(exp_e)) != EXPECTED_EVALS or len(exp_e) != EXPECTED_EVALS:
        incomplete.append({"check": "check2", "status": f"{len(exp_e)} expected evaluations, not {EXPECTED_EVALS}"})
    if len(set(exp_f)) != EXPECTED_FIRINGS or len(exp_f) != EXPECTED_FIRINGS:
        incomplete.append({"check": "check1", "status": f"{len(exp_f)} expected firings, not {EXPECTED_FIRINGS}"})
    if not members or not _int(population) or population <= 0:
        incomplete.append({"check": "fresh", "status": "empty fresh set (A5 Freeze reading 1)"})
    elif len(set(members)) != len(members) or len(members) != min(population, FRESH_MAX):
        incomplete.append({"check": "fresh", "status": f"{len(members)} members ({len(set(members))} distinct) for a "
                                                       f"population of {population}, not min(population, {FRESH_MAX})"})
    if unknown:
        incomplete.append({"check": "fresh", "status": "the fresh population is unknown", "why": unknown[:20]})
    ek = lambda r: (str(r["firing"]), int(r["k"]))                                     # noqa: E731
    _tally(exp_e, check2, "check2", ek, failures, incomplete)
    _tally(exp_f, check1, "check1", lambda r: str(r["firing"]), failures, incomplete)
    _tally(list(dict.fromkeys(members)), fresh_results, "fresh", ek, failures, incomplete)
    exceptions = [[r["firing"], int(r["k"])] for r in list(check2) + list(fresh_results) if r.get("exception")]
    return {"pass": not failures and not incomplete, "failures": failures, "incomplete": incomplete,
            "exception_evaluations": exceptions,
            "fresh_set": {"definition": fresh["definition"], "population_size": population,
                          "members": [list(m) for m in fresh["members"]], "incomplete": unknown},
            "a5_note": A5_NOTE}


# ------------------------------------------------------------------------------------------------ A5's fresh set (G4)
def fresh_hash(key: str, k: int) -> str:
    return hashlib.sha256(f"round32-a5-fresh-v1:{key}:{int(k)}".encode()).hexdigest()


def selection_facts(doc) -> tuple[tuple[int, int], list[tuple[str, int]], list[str]]:
    """((copy, deal), [(firing key, k) of each evaluation that qualifies], gaps) of one records document, or
    ArchiveGap when a fact the selection needs is missing or ambiguous: every firing (unique key of this game) and
    evaluation (unique k, an integer `decision_row` naming exactly one decision row with an integer ante and a board
    of keyed cards), and every r_pairs row (firing, k and buy_key of an evaluation of this game). `gaps` names each
    evaluation or firing whose evidence is not complete (code review r2 and r3 G4):
    - a firing's evaluations must be exactly k = 0 .. `evaluations` - 1 (the writer's declared count);
    - an evaluation's r_pairs rows must number its archived `pairs`, carry distinct integer (sell_sid, buy_sid)
      identities, and carry a nonempty string `buy_key` each;
    - an evaluation in scope on its row (Ante 4-8, no Fortune Teller or Satellite on the board) whose present rows
      show no private buy counts as nonqualifying only when its eligible set is complete (`_eligible_count`: the R
      row's pairs_legal minus inel_*, which R's current_fail leaves short).
    An evaluation whose present rows already qualify it is selected even under a gap (rows only add private buys)."""
    d = _fields(doc, ("copy", "deal", "decisions", "rr_firings", "r_pairs"), "records document")
    _ints(d, ("copy", "deal"), "records document")
    _need(all(isinstance(d[x], list) for x in ("decisions", "rr_firings", "r_pairs")), "records lists malformed")
    rows: dict[int, list] = {}
    for r in d["decisions"]:
        _need(isinstance(r, dict) and _int(r.get("row")), "a decision row without an integer row id")
        rows.setdefault(r["row"], []).append(r)
    evals: dict[tuple[str, int], dict] = {}
    counts: dict[tuple[str, int], object] = {}
    r_rows: dict[tuple[str, int], object] = {}
    for f in d["rr_firings"]:
        _fields(f, ("key", "evals"), "firing")
        _need(_key_parts(f["key"])[:2] == (d["copy"], d["deal"]), f"firing {f['key']} is not this game's")
        _need(isinstance(f["evals"], list), f"firing {f['key']}: evaluations malformed")
        for e in f["evals"]:
            _fields(e, ("k", "decision_row"), f"firing {f['key']} evaluation")
            _ints(e, ("k", "decision_row"), f"firing {f['key']} evaluation")
            _need((f["key"], e["k"]) not in evals, f"evaluation {f['key']} k={e['k']} appears twice", "ambiguous")
            hits = rows.get(e["decision_row"], [])
            _need(len(hits) == 1, f"evaluation {f['key']} k={e['k']}: {len(hits)} decision rows {e['decision_row']}",
                  "ambiguous" if hits else "unavailable")
            row = _fields(hits[0], ("ante", "board"), f"decision row {e['decision_row']}")
            _need(_int(row["ante"]) and isinstance(row["board"], list) and
                  all(isinstance(b, dict) and isinstance(b.get("key"), str) for b in row["board"]),
                  f"decision row {e['decision_row']}: ante or board malformed")
            evals[(f["key"], e["k"])] = row
            counts[(f["key"], e["k"])] = e.get("pairs")
            r_rows[(f["key"], e["k"])] = e.get("eval")
    rows_of: dict[tuple[str, int], list] = {x: [] for x in evals}
    for p in d["r_pairs"]:
        _fields(p, ("firing", "k"), "r_pairs row")
        _need((p["firing"], p["k"]) in evals, f"r_pairs row of an unknown evaluation {p['firing']} k={p['k']}")
        rows_of[(p["firing"], p["k"])].append(p)
    gaps = []
    for f in d["rr_firings"]:                           # the firing's evaluation inventory (code review r3 G4)
        ks, n = sorted(e["k"] for e in f["evals"]), f.get("evaluations")
        if not (_int(n) and n >= 1 and ks == list(range(n))):
            gaps.append(f"firing {f['key']}: evaluations k={ks} are not 0..evaluations-1 (evaluations {n!r})")
    qual = []
    for x, row in evals.items():
        (f, k), ps = x, rows_of[x]
        ids = [(p.get("sell_sid"), p.get("buy_sid")) for p in ps]
        keys = [p.get("buy_key") for p in ps]
        known = {b for b in keys if isinstance(b, str) and b}
        if len([b for b in keys if isinstance(b, str) and b]) != len(keys):          # r3 G4: usable buy identities
            gaps.append(f"evaluation {f} k={k}: an r_pairs buy_key is not a nonempty string")
        if not _int(counts[x]) or counts[x] != len(ps):                              # r2 G4
            gaps.append(f"evaluation {f} k={k}: {len(ps)} r_pairs rows, archived pairs {counts[x]!r}")
        elif not all(_int(a) and _int(b) for a, b in ids) or len(set(ids)) != len(ids):
            gaps.append(f"evaluation {f} k={k}: r_pairs pair identities missing or repeated")
        if not (4 <= row["ante"] <= 8) or {b["key"] for b in row["board"]} & set(rb.PRIVATE):
            continue                                    # out of scope on its own row's facts
        if known & set(rb.PRIVATE):
            qual.append(x)                              # a present private buy establishes it
        elif not _eligible_count(r_rows[x], len(ps)):  # r3 G4: in scope, nonqualifying only if its set is complete
            gaps.append(f"evaluation {f} k={k}: its eligible set is not complete ({len(ps)} rows), so its "
                        "qualification is not established")
    return (d["copy"], d["deal"]), qual, gaps


def _eligible_count(row, n: int) -> bool:
    """R recorded every eligible pair: `n` rows equal its row's pairs_legal minus the inel_* counts. False when the row
    is missing or malformed, or R stopped (current_fail) before recording the pairs it counted."""
    return isinstance(row, dict) and all(_int(row.get(c)) for c in ROW_COUNTS) and \
        n == row["pairs_legal"] - sum(row[c] for c in ROW_COUNTS if c.startswith("inel_"))


def fresh_set(records: list, replay_list: list, disclosed, unknown: list | None = None) -> dict:
    """A5 option (ii) with Freeze readings 1 and 2 (`FRESH_DEFINITION`). `incomplete` lists every reason the
    population is not known (a selection fact missing or ambiguous, a game's document twice, `unknown` from the
    caller); the members are then drawn from the known part only. Prints nothing."""
    out_games = {(int(r["copy"]), int(r["deal"])) for r in replay_list} | {(int(c), int(d)) for c, d in disclosed}
    gaps, seen, population = list(unknown or []), set(), set()
    for n, doc in enumerate(records):
        game = (doc.get("copy"), doc.get("deal")) if isinstance(doc, dict) else None
        if game in out_games:
            continue
        try:
            game, qual, partial = selection_facts(doc)
        except ArchiveGap as e:
            gaps.append(f"records document {n} ({game}): {e}")
            continue
        if game in seen:
            gaps.append(f"game {game}: two records documents")
            continue
        seen.add(game)
        gaps += [f"game {game}: {why}" for why in partial]
        population |= set(qual)
    ranked = sorted(population, key=lambda x: fresh_hash(*x))
    return {"members": [list(x) for x in ranked[:FRESH_MAX]], "population_size": len(ranked),
            "definition": FRESH_DEFINITION, "incomplete": gaps}


# ------------------------------------------------------------------------------------------------ accepted inputs (G3)
PARTS = ("records", "public", "hidden", "fixtures")
SELECTION_FIELDS = ("firings", "values")   # coverage fields over firing completeness, pair identities, ante and board


def _parse(part: str, raw: bytes):
    doc = json.loads(gzip.decompress(raw))
    if part == "public":                               # the scorer's read boundary (`round32_capture.load_public`)
        if not isinstance(doc, dict) or doc.get("schema") != rc.SCHEMA + "/public" or rc.public_doc_failures(doc):
            raise ValueError("the public part does not conform to the frozen schema")
    if part == "fixtures" and isinstance(doc, dict):
        return doc.get("fixtures", doc)
    return doc


def _accepted_part(game: dict, part: str):
    """One accepted game's part, parsed from the bytes at the path its acceptance row binds, which must hash to the
    bound sha256 (ValueError otherwise: a part changed after acceptance stops the run). (None, reason) for a part the
    row binds absent or does not bind; (None, reason) for a part whose bytes do not parse; else (document, None)."""
    row = game["ledger"]
    meta = (row.get("parts") or {}).get(part)
    if meta is None or part in (row.get("absent") or []):
        return None, f"{part} part {'bound absent' if meta is not None else 'not captured'}"
    raw = (Path(game["capture_dir"]) / meta["file"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != meta["sha256"]:
        raise ValueError(f"{part} part of an accepted game is not the bytes its acceptance row binds")
    try:
        return _parse(part, raw), None
    except Exception as e:  # noqa: BLE001 (recorded; the comparisons that need it are incomplete)
        return None, f"{part} part unreadable ({type(e).__name__})"


def _load(games: dict, key: tuple, errors: list) -> dict:
    """One game's four accepted parts; a part that is not accepted, absent or unreadable is None."""
    if key not in games:
        return {p: None for p in PARTS}
    out = {}
    for part in PARTS:
        out[part], why = _accepted_part(games[key], part)
        if why and not (part == "fixtures" and why.endswith("not captured")):
            errors.append(f"copy {key[0]} deal {key[1]}: {why}")
    return out


_PINNED: contextvars.ContextVar = contextvars.ContextVar("round32_gate_pinned", default=None)


def _verified_out(capture: Path) -> dict:
    """The accepted games of `capture`'s OUT (`round32_check.accepted_games(OUT, "census")`, each re-verified against
    its acceptance row), refused (ValueError) unless `capture` is the capture folder those rows bind. Inside `run`'s
    computation it is the games `run` verified and claimed, whatever the ledger says meanwhile; every part is still
    read from disk and must hash to the sha256 the claimed row binds (`_accepted_part`)."""
    capture = Path(capture)
    pinned = _PINNED.get()
    if pinned is not None and pinned[0] == capture.resolve():
        return pinned[1]                              # the snapshot `run` verified and claimed (r3 G6b)
    games = acceptance.accepted_games(capture.parent, "census")
    if any(Path(g["capture_dir"]).resolve() != capture.resolve() for g in games.values()):
        raise ValueError(f"{capture} is not the capture folder of its OUT's acceptance rows")
    return games


def _foreign(doc, key: tuple[int, int]) -> str | None:
    """Why an accepted game's records document is not that game's (code review r2 G3), or None: its integer copy and
    deal, every firing key and every decision row's copy and deal name the acceptance key."""
    if not isinstance(doc, dict) or not (_int(doc.get("copy")) and _int(doc.get("deal"))):
        return "the records document has no integer copy and deal"
    if (doc["copy"], doc["deal"]) != key:
        return f"the records document names game {doc['copy']}:{doc['deal']}"
    for f in doc.get("rr_firings") if isinstance(doc.get("rr_firings"), list) else []:
        try:
            game = _key_parts(f.get("key") if isinstance(f, dict) else None)[:2]
        except ArchiveGap:
            return "a firing record without a copy:deal:visit:step key"
        if game != key:
            return f"firing {f['key']} is another game's"
    for r in doc.get("decisions") if isinstance(doc.get("decisions"), list) else []:
        if isinstance(r, dict) and [r.get("copy", key[0]), r.get("deal", key[1])] != list(key):
            return f"decision row {r.get('row')!r} is another game's"
    return None


def _slim(doc):
    """What `selection_facts` reads of one records document, keeping malformed structures as they are."""
    def keep(v, keys):
        return {k: v[k] for k in keys if k in v} if isinstance(v, dict) else v

    d = keep(doc, ("copy", "deal", "decisions", "rr_firings", "r_pairs"))
    if not isinstance(d, dict):
        return d
    if isinstance(d.get("decisions"), list):
        d["decisions"] = [keep(r, ("row", "ante", "board")) for r in d["decisions"]]
        for r in d["decisions"]:
            if isinstance(r, dict) and isinstance(r.get("board"), list):
                r["board"] = [keep(b, ("key",)) for b in r["board"]]
    if isinstance(d.get("rr_firings"), list):
        d["rr_firings"] = [keep(f, ("key", "evals", "evaluations")) for f in d["rr_firings"]]
        for f in d["rr_firings"]:
            if isinstance(f, dict) and isinstance(f.get("evals"), list):
                f["evals"] = [keep(e, ("k", "decision_row", "pairs", "eval")) for e in f["evals"]]
                for e in f["evals"]:
                    if isinstance(e, dict) and isinstance(e.get("eval"), dict):
                        e["eval"] = keep(e["eval"], ROW_COUNTS)
    if isinstance(d.get("r_pairs"), list):
        d["r_pairs"] = [keep(p, ("firing", "k", "buy_key", "sell_sid", "buy_sid")) for p in d["r_pairs"]]
    return d


def compute(capture: Path, replay_rows: list) -> dict:
    """Both checks and the fresh set, in memory; the verdict document. The inputs are the accepted games of the
    production OUT (`capture`'s parent, module docstring). Everything is loaded and the fresh set is selected before
    the first comparison, so a load failure cannot strand a run after the checker has seen a Phase 1 state. A replay
    game that is not accepted, or whose part is absent or unreadable, makes its comparisons unavailable; an accepted
    game outside the exclusions whose records part is absent or unreadable leaves the fresh population unknown."""
    capture = Path(capture)
    games = _verified_out(capture)
    errors: list = []
    replay = {(int(r["copy"]), int(r["deal"])): None for r in replay_rows}
    for key in replay:
        replay[key] = _load(games, key, errors)
        if key not in games:
            errors.append(f"replay game copy {key[0]} deal {key[1]}: not accepted")
    out_games = set(replay) | {(int(c), int(d)) for c, d in DISCLOSED}
    records, unknown = [], []
    for key in sorted(games):
        if key in out_games:
            continue
        fields = (games[key].get("coverage") or {}).get("fields") or {}
        if failed := [x for x in SELECTION_FIELDS if fields.get(x)]:                  # r3 G4
            unknown.append(f"copy {key[0]} deal {key[1]}: its verified coverage receipt fails {failed}, which put "
                           "the game's selection facts in doubt")
            continue
        doc, why = _accepted_part(games[key], "records")
        why = why or _foreign(doc, key)
        if why:
            unknown.append(f"copy {key[0]} deal {key[1]}: {why}")
        else:
            records.append(_slim(doc))
    fresh = fresh_set(records, replay_rows, DISCLOSED, unknown)
    loaded = dict(replay)
    for f, _ in fresh["members"]:
        key = tuple(_key_parts(f)[:2])
        if key not in loaded:
            loaded[key] = _load(games, key, errors)

    expected_firings, expected_evals, check1, check2 = [], [], [], []
    for r in replay_rows:
        copy_, deal, visit, step = int(r["copy"]), int(r["deal"]), int(r["visit"]), int(r["step"])
        key = f"{copy_}:{deal}:{visit}:{step}"
        expected_firings.append(key)
        g = loaded[(copy_, deal)]
        check1.append({"firing": key, **_guarded(_check1, g["fixtures"], key, deal, visit, r)})
        for k in range(int(r["rerolls"]) + 1):
            expected_evals.append((key, k))
            check2.append({"firing": key, "k": k, **_guarded(_check2, g, key, k, deal, r)})
    fresh_results = []
    for key, k in fresh["members"]:
        c, d = _key_parts(key)[:2]
        fresh_results.append({"firing": key, "k": k, **_guarded(_check2, loaded[(c, d)], key, k, d)})
    verdict = gate_verdict(expected_evals, check2, expected_firings, check1, fresh, fresh_results)
    verdict.update(checks={"check1": check1, "check2": check2, "fresh": fresh_results},
                   accepted_games=len(games), load_errors=errors)
    return verdict


def _guarded(fn, *args) -> dict:
    try:
        return fn(*args)
    except Exception as e:  # noqa: BLE001 (an unexpected failure is an incomplete comparison, never a pass)
        return {"status": "unavailable", "why": f"{type(e).__name__}: {str(e)[:200]}"}


# ------------------------------------------------------------------------------------------------ the frozen run (G5)
def _pinned_list(path: Path) -> bytes:
    """The replay list's bytes, refused unless they hash to the plan's pin (code review r1 G5)."""
    try:
        raw = Path(path).read_bytes()
    except OSError as e:
        raise GateRefused(f"replay list {path}: {type(e).__name__}") from None
    if hashlib.sha256(raw).hexdigest() != LIST_SHA256:
        raise GateRefused(f"replay list {path}: its sha256 is not the pinned rr78_replay20 {LIST_SHA256}")
    return raw


@functools.lru_cache(maxsize=1)
def _import_closure() -> frozenset:
    scripts = SOURCE / "scripts"
    seen, todo = set(), [Path(__file__).resolve()]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        for node in ast.walk(ast.parse(p.read_bytes())):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else \
                [node.module] if isinstance(node, ast.ImportFrom) and node.module and not node.level else []
            todo += [q for n in names if (q := scripts / f"{n.split('.')[0]}.py").is_file()]
    return frozenset(seen)


def implementation_files() -> list[str]:
    """Every `scripts/` file the gate's entry point loads or may load: the static import closure of this module over
    `scripts/` (imports inside functions included) and every `scripts/` module this process has loaded."""
    scripts, seen = SOURCE / "scripts", set(_import_closure())
    for m in list(sys.modules.values()):
        f = getattr(m, "__file__", None)
        if f and Path(f).resolve().parent == scripts and Path(f).suffix == ".py":
            seen.add(Path(f).resolve())
    return sorted(str(p.relative_to(SOURCE)) for p in seen)


def _git(*args: str) -> str:
    try:
        return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as e:
        raise GateRefused(f"git {args[0]} at {ROOT} failed ({type(e).__name__})") from None


def _blob(raw: bytes) -> str:
    return hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()


def _unverified_code() -> list[str]:
    """Every loaded `scripts/` module whose code the gate cannot trace to its source (code review r3 G5): one whose
    provenance at the gate's import was not its source (`_PROVENANCE`), or one loaded later by anything but the
    source-only loader. Bytecode changed, moved or removed after the import changes nothing."""
    bad = [f"{name} ({why})" for name, why in _PROVENANCE.items() if why]
    for name, m in list(sys.modules.items()):
        f = getattr(m, "__file__", None)
        if name in _PROVENANCE or not f or Path(f).resolve().parent != _SCRIPTS:
            continue
        spec = getattr(m, "__spec__", None)
        if spec is None and m is sys.modules.get("__main__"):     # the script itself (also aliased __mp_main__)
            continue
        if not getattr(getattr(spec, "loader", None), "round32_source_only", False):
            bad.append(f"{name} (loaded after the gate, not from its source)")
    return bad


def _refuse_unless_frozen(verdict: Path, campaign_log: Path) -> tuple[str, str]:
    """The freeze checks (module docstring): (gate_head, map_sha256), or GateRefused naming the cause."""
    gate_head, map_sha = _freeze_row(campaign_log, "freeze")[-1]
    head = _git("rev-parse", "HEAD").strip()
    if head != gate_head:
        raise GateRefused(f"repository head {head} is not the frozen gate_head {gate_head}")
    rels = implementation_files() + [MAP_REL, LIST_REL]
    tree = {}
    for line in _git("ls-tree", "-z", "HEAD", "--", *rels).split("\0"):
        if line:
            meta, path = line.split("\t", 1)
            tree[path] = meta.split()[2]
    changed = []
    for rel in rels:
        for base in dict.fromkeys((ROOT, SOURCE)):
            f = base / rel
            if rel not in tree or not f.is_file() or _blob(f.read_bytes()) != tree[rel]:
                changed.append(str(f))
    if changed:
        raise GateRefused(f"{len(changed)} implementing, map or list files are not the bytes of the frozen gate_head "
                          f"{gate_head}: {changed[:5]}")
    if stale := _unverified_code():
        raise GateRefused(f"{len(stale)} loaded scripts/ modules are not the code of their verified source at the "
                          f"frozen gate_head {gate_head}: {stale[:5]}")
    if hashlib.sha256((ROOT / MAP_REL).read_bytes()).hexdigest() != map_sha:
        raise GateRefused(f"the sha256 of {Path(MAP_REL).name} is not the frozen map_sha256 {map_sha}")
    if verdict.exists():
        raise GateRefused(f"{verdict.name} exists: the first gate verdict binds and the gate runs once")
    return gate_head, map_sha


def _freeze_row(campaign_log: Path, phase: str) -> list[tuple[str, str]]:
    """(gate_head, map_sha256) of every campaign-log row of `phase` naming both, in log order; GateRefused if none."""
    try:
        rows = list(csv.DictReader(io.StringIO(Path(campaign_log).read_text()), delimiter="\t"))
    except OSError as e:
        raise GateRefused(f"{campaign_log}: {type(e).__name__}") from None
    found = []
    for r in rows:
        dec = r.get("decision") or ""
        h, m = re.search(r"gate_head=([0-9a-f]{40})\b", dec), re.search(r"map_sha256=([0-9a-f]{64})\b", dec)
        if r.get("phase") == phase and h and m:
            found.append((h.group(1), m.group(1)))
    if not found and phase == "freeze":
        raise GateRefused(f"{campaign_log}: no freeze row with gate_head=<40 hex> and map_sha256=<64 hex>")
    return found


# ------------------------------------------------------------------------------------------------ one execution (G6)
SNAPSHOT_SCHEMA = "round32-gate-inputs-v2"
CLAIMS = "round32-gate-claims"


def _snapshot(capture) -> tuple[dict, str]:
    """(accepted games, input snapshot digest) of a verified OUT (code review r2 G6b, r3 G6a and G6c). `capture` must be
    an existing directory (GateRefused otherwise) and the capture folder the acceptance rows bind (`_verified_out`,
    ValueError otherwise). The
    digest is of the canonical verified inputs only: per accepted game, its key, its line's basename and sha256 (the
    line binds every capture part's path, sha256 and size), the parts it binds absent, and its coverage receipt's
    basename and sha256: exactly what `round32_check.accepted_games` reads. A path prefix the reader ignores, the
    row's JSON layout and files outside the receipts do not enter it. An OUT that accepted no game has no content to
    name it, so its digest names its capture folder's resolved path."""
    capture = Path(capture)
    if not capture.is_dir():
        raise GateRefused(f"{capture} is not an existing capture directory: nothing to gate, nothing spent")
    games = _verified_out(capture)
    canon = []
    for k in sorted(games):
        row, cov = games[k]["ledger"], games[k]["ledger"].get("coverage") or {}
        canon.append({"game": list(k), "line": [Path(str(row["file"])).name, row.get("sha256")],
                      "absent": sorted(str(x) for x in row.get("absent") or []),
                      "coverage": None if games[k]["coverage"] is None else
                      [Path(str(cov.get("file"))).name, cov.get("sha256")]})
    body = {"schema": SNAPSHOT_SCHEMA, "games": canon}
    if not games:
        body["empty_capture"] = str(capture.resolve())
    return games, hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def input_snapshot(capture) -> str:
    """The digest of the OUT's verified acceptance input (`_snapshot`); GateRefused or ValueError for an OUT that does not
    verify."""
    return _snapshot(capture)[1]


def _claims_root() -> Path:
    """The persistent claim registry: `round32-gate-claims/` in the git common directory of ROOT, shared by every
    worktree of the repository, outside any path the caller chooses."""
    common = Path(_git("rev-parse", "--git-common-dir").strip())
    return (common if common.is_absolute() else ROOT / common).resolve() / CLAIMS


def _digest(**fields) -> str:
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()


def _write_new(path: Path, text: str) -> None:
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w") as f:
        f.write(text)


def _hold(folder: Path) -> int | None:
    """An exclusive lock on `folder` (made if missing) for as long as this run holds the returned descriptor, or None
    when another run holds it. The lock ends with the descriptor: when the run returns or raises (`_release`), or
    when its process dies."""
    import fcntl
    folder.mkdir(parents=True, exist_ok=True)
    fd = os.open(folder, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None
    return fd


def _release(held: list) -> None:
    for fd in held:
        os.close(fd)


def _claim(frozen: tuple[str, str], snapshot: str, verdict: Path, capture: Path, campaign_log: Path, held: list) -> Path:
    """The freeze's exclusive claim on one verified input (module docstring): its claim folder, with the start marker
    written and both locks appended to `held`, or GateRefused (nothing spent)."""
    gate_head, map_sha = frozen
    key = _digest(gate_head=gate_head, map_sha256=map_sha, list_sha256=LIST_SHA256, inputs=snapshot)
    out = _digest(gate_head=gate_head, map_sha256=map_sha, list_sha256=LIST_SHA256,
                  out=str(Path(capture).resolve().parent))
    root = _claims_root()
    claim, by_out = root / "inputs" / key, root / "outs" / out
    for folder in (by_out, claim):
        fd = _hold(folder)
        if fd is None:
            raise GateRefused("another gate run holds this freeze's claim on these inputs: an attempt is running")
        held.append(fd)
    if others := sorted(p.name for p in by_out.iterdir() if p.name != key):
        raise GateRefused(f"this freeze's gate ran on this OUT over other accepted inputs (claim {others[0][:16]}): its "
                          "input snapshot changed since that attempt")
    if (claim / "published").exists():
        raise GateRefused("this freeze's verdict over these inputs is published: the first gate verdict binds")
    paths = _digest(verdict=str(verdict.resolve()), capture=str(Path(capture).resolve()),
                    campaign_log=str(Path(campaign_log).resolve()))
    inputs = json.dumps({"gate_head": gate_head, "map_sha256": map_sha, "list_sha256": LIST_SHA256,
                         "input_snapshot": snapshot, "claim": str(claim), "campaign_log": str(Path(campaign_log).resolve()),
                         "capture": str(Path(capture).resolve()), "verdict": str(verdict.resolve())},
                        sort_keys=True) + "\n"
    first, retry = verdict.with_name(verdict.name + ".started"), verdict.with_name(verdict.name + ".retry.started")
    if not (claim / "attempt-1").exists():
        if first.exists():
            raise GateRefused(f"{first.name} exists without this freeze's claim: a gate started there")
        _write_new(first, inputs)                     # a verdict folder that cannot take the marker spends nothing
        (by_out / key).mkdir(exist_ok=True)
        (claim / "attempt-1").mkdir()
        (claim / "attempt-1" / paths).mkdir()
        return claim
    # attempt 1 ended (this run holds its lock) without publishing
    if not _freeze_row(campaign_log, "gate_retry").count(frozen):
        raise GateRefused(f"this freeze's attempt published no verdict; one rerun needs a gate_retry row naming the "
                          f"same gate_head and map_sha256")
    if not (claim / "attempt-1" / paths).exists():
        raise GateRefused(f"the retry reruns the first attempt at its verdict, capture and campaign-log paths "
                          f"({first.name})")
    if (claim / "publishing").exists() and not _tmp(verdict).exists():
        (claim / "published").mkdir(exist_ok=True)    # attempt 1 renamed its verdict and stopped before recording it
        raise GateRefused("this freeze's verdict over these inputs was published (renamed into place): the first gate "
                          "verdict binds, wherever it is now")
    if (claim / "attempt-2").exists() or retry.exists():
        raise GateRefused("this freeze's one retry is used")
    _write_new(retry, inputs)
    (claim / "attempt-2").mkdir()
    return claim


def _tmp(verdict: Path) -> Path:
    return verdict.with_name(f".{verdict.name}.tmp")


def _publish(verdict: Path, out: dict, claim: Path) -> None:
    """The verdict once: a temporary file in its folder renamed onto it, refused if a verdict appeared meanwhile. The
    registry records `publishing` before the rename and `published` after it (code review r3 G6b). A process that
    stops between the two leaves `publishing` with its temporary file gone, which the retry reads as published; one
    that stops before the rename leaves the temporary file, and its one retry still runs."""
    tmp = _tmp(verdict)
    tmp.write_text(json.dumps(out, sort_keys=True, default=str) + "\n")
    if verdict.exists():
        os.remove(tmp)
        raise GateRefused(f"{verdict.name} appeared during the run: the first published verdict binds")
    (claim / "publishing").mkdir(exist_ok=True)
    os.rename(tmp, verdict)
    (claim / "published").mkdir(exist_ok=True)


def run(*, verdict, capture, replay_list, campaign_log) -> dict:
    """The gate (module docstring). Returns the verdict it wrote."""
    verdict, capture, campaign_log = Path(verdict), Path(capture), Path(campaign_log)
    raw = _pinned_list(Path(replay_list))
    frozen = _refuse_unless_frozen(verdict, campaign_log)
    games, snapshot = _snapshot(capture)               # the OUT verifies before any claim is spent (r2, r3 G6c)
    held: list = []
    try:
        claim = _claim(frozen, snapshot, verdict, capture, campaign_log, held)
        rows = list(csv.DictReader(io.StringIO(raw.decode()), delimiter="\t"))
        token = _PINNED.set((capture.resolve(), games))
        try:
            out = compute(capture, rows)                # over the claimed snapshot (r3 G6b)
        finally:
            _PINNED.reset(token)
        if input_snapshot(capture) != snapshot:
            raise GateRefused("the OUT's accepted inputs changed during the run: no verdict over other inputs")
        _publish(verdict, out, claim)
    finally:
        _release(held)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--verdict", required=True)
    ap.add_argument("--capture", required=True)
    ap.add_argument("--campaign-log", required=True)
    ap.add_argument("--replay-list", default=str(REPLAY_LIST))
    a = ap.parse_args(argv)
    v = run(verdict=a.verdict, capture=a.capture, replay_list=a.replay_list, campaign_log=a.campaign_log)
    print(f"verdict written to {a.verdict}: pass {v['pass']}, {len(v['failures'])} failures, "
          f"{len(v['incomplete'])} incomplete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
