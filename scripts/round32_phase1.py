"""Round 32 Phase 1 driver (code review r2, "Before Phase 1 gates"; fix brief D item 5).

Turns one finalized, checked accepted-run snapshot of the Phase 1 production run into each rule's table, gates,
statuses, estimates and readouts, bound to its inputs:

1. `adapt(snapshot)`: the only code that reads the snapshot's shape (`round32_check.accepted_snapshot(OUT)` on fix C,
   `73f328f67`). It refuses an invalidated, incomplete, non-production, altered or inconsistent snapshot and returns a
   `Snapshot`: every accepted game with its line, capture directory and coverage verdict per field.
2. The pinned inputs: the sample.tsv labels (`rust_scripted_shop.round32_list`, sha256-pinned), the world's
   conversion table (`round32_rules.world_outcomes`, the Round 29 archive), and the plan, A1 and A2 documents, each
   refused unless its bytes hash to the pinned sha256 (`PINS`).
3. Per rule (and the readouts): `round32_rules.rule_acceptance` derives the field-checked census and prefix from the
   rule's required coverage fields, the archive-checked prefix of amendment A2 item 3, and the coverage ledger. A game
   blocked for a rule is carried by its archived label, never read and never counted as zero exposure.
4. Only games usable for some rule are loaded (`round32_rules.load_game`: records and public parts; never the hidden
   part, never a raw folder). Then `phase1_table` (gates and statuses with A2 item 3's coverage test),
   `phase1_estimates` (A2 items 4-6) and `readouts` (sample and census scopes, checked populations only).
5. Before writing, the snapshot is rebuilt (`rebuild`) and must have the same digest; the result is written as JSON
   bound to the snapshot, list, document, conversion and code digests and to its own digest (`verify_result`).

Usage: round32_phase1.py OUT --json RESULT.json [--no-recheck-coverage] [--allow-dirty]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round32_rules as R  # noqa: E402

SCHEMA = "round32-phase1-v1"
SNAPSHOT_SCHEMA = "round32-accepted-snapshot-v1"          # round32_check.SNAPSHOT_SCHEMA (fix C)
FINAL = ("complete", "capped")                            # round32_check.FINAL: a finalized run's disposition
NOTES = ROOT / "notes" / "decisions" / "rust_port"
DOCS = {"plan": NOTES / "round32_plan.md", "a1": NOTES / "round32" / "amendment_A1.md",
        "a2": NOTES / "round32" / "amendment_A2.md"}
PINS = {"plan": "3945a7c15515f20f6c98fb8e87c78b7fccbad6834d471a17b000b58db22bb84e",    # plan v4, frozen
        "a1": "3c0efa458b2d1a16058c1580be4aa7cf1a60f190cb649a22baff1907fdd3a08e",      # A1 v2, frozen
        "a2": "39659fdaf4ad27554b0aad226f7bf1defa89601beae3f94827aebf7e3bef650a"}      # A2 v4, frozen
CODE = ("scripts/round32_rules.py", "scripts/round32_phase1.py")


class Refused(ValueError):
    """An input the driver will not read: nothing is computed or written."""


def canonical(x) -> str:
    """Canonical JSON (sorted keys, compact), the form `round32_check` hashes the snapshot in."""
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def sha(x) -> str:
    return hashlib.sha256(canonical(x).encode()).hexdigest()


# ------------------------------------------------------------------------------------------------ the adapter
@dataclass(frozen=True)
class AcceptedGame:
    key: tuple[int, int]
    line: dict
    capture_dir: Path
    coverage: dict                                         # field -> True when the game passes it (every field)
    line_sha256: str


@dataclass(frozen=True)
class Snapshot:
    digest: str
    out: str
    disposition: str                                       # "complete" or "capped"
    ledger_sha256: str
    head: str                                              # the capture head the run was launched at
    games: dict                                            # (copy, deal) -> AcceptedGame


def _key(s: str) -> tuple[int, int]:
    a, b = s.split(":")
    return int(a), int(b)


def adapt(snap: dict) -> Snapshot:
    """The driver's adapter to fix C's finalized accepted-run snapshot, `{"doc", "games": {"production": {(copy, deal):
    {"line", "ledger", "capture_dir", "coverage"}}}}`. Refuses (`Refused`) unless:
    - the doc has the snapshot schema, production mode and a finalized disposition (complete or capped);
    - its digest recomputes (an altered or stale doc refuses);
    - the doc's production cell and the accepted games name the same games;
    - each game's line hash is its acceptance record's, its coverage receipt names this line and game, and the doc's
      per-field verdicts equal the receipt's (every coverage field, a bool each).
    Fix C's `accepted_snapshot` itself refuses an invalid or still-running OUT and re-verifies every accepted file."""
    try:
        doc, cell = snap["doc"], snap["games"]["production"]
    except (KeyError, TypeError) as e:
        raise Refused(f"not an accepted-run snapshot ({e!r})") from None
    if doc.get("schema") != SNAPSHOT_SCHEMA:
        raise Refused(f"snapshot schema {doc.get('schema')!r} is not {SNAPSHOT_SCHEMA}")
    if doc.get("mode") != "production":
        raise Refused(f"snapshot of a {doc.get('mode')!r} run, not production")
    if doc.get("disposition") not in FINAL:
        raise Refused(f"the run is {doc.get('disposition')!r}, not finalized ({' or '.join(FINAL)})")
    body = {k: v for k, v in doc.items() if k != "digest"}
    if sha(body) != doc.get("digest"):
        raise Refused("the snapshot doc does not hash to its digest (altered or stale)")
    cells = doc.get("cells", {}).get("production") or {}
    if {_key(k) for k in cells} != set(cell):
        raise Refused("the snapshot doc and its accepted games name different games")
    games = {}
    for key, g in sorted(cell.items()):
        d = cells[f"{key[0]}:{key[1]}"]
        led, rec = g.get("ledger") or {}, g.get("coverage")
        if rec is None or d.get("coverage") is None:
            raise Refused(f"game {key}: a production game with no coverage receipt")
        if led.get("sha256") != d.get("line_sha256") or rec.get("record_sha256") != d.get("line_sha256") or \
                [rec.get("copy"), rec.get("deal")] != list(key) or [led.get("copy"), led.get("deal")] != list(key):
            raise Refused(f"game {key}: the line, its acceptance record and its coverage receipt do not agree")
        verdict = {f: not v for f, v in (rec.get("fields") or {}).items()}
        if set(verdict) != set(R.COVERAGE_FIELDS) or verdict != d["coverage"] or \
                not all(isinstance(v, bool) for v in d["coverage"].values()):
            raise Refused(f"game {key}: the coverage verdicts are not the receipt's over every field")
        games[key] = AcceptedGame(key, g["line"], Path(g["capture_dir"]), dict(d["coverage"]), d["line_sha256"])
    return Snapshot(doc["digest"], str(doc.get("out")), doc["disposition"], str(doc.get("ledger_sha256")),
                    str(doc.get("head")), games)


# ------------------------------------------------------------------------------------------------ pinned inputs
def sample_labels() -> tuple[dict, str]:
    """The sample.tsv rows by (copy, deal) and the file's sha256 (refused unless it is the pinned one)."""
    import rust_scripted_shop as rss
    rows = rss.round32_list("sample")
    return {(int(r["copy"]), int(r["deal"])): dict(r) for r in rows}, rss.ROUND32_LIST_SHA256["sample"]


def doc_digests(docs: dict, pins: dict) -> dict:
    """Each pinned document's sha256, refused unless the bytes at its path hash to the pin."""
    out = {}
    for name, pin in pins.items():
        p = Path(docs[name])
        if not p.exists():
            raise Refused(f"{name}: {p} missing")
        got = hashlib.sha256(p.read_bytes()).hexdigest()
        if got != pin:
            raise Refused(f"{name}: {p} hashes to {got[:12]}, not the frozen {pin[:12]}")
        out[name] = got
    return out


def code_head() -> dict:
    """The analysis checkout's head and whether the driver's own code differs from it."""
    head = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain", "--", *CODE], capture_output=True,
                           text=True).stdout.strip()
    return {"head": head, "dirty": bool(dirty)}


# ------------------------------------------------------------------------------------------------ the run
TARGETS = (*R.RULES, "readouts")


def _k(key) -> str:
    return f"{key[0]}:{key[1]}"


def default_load(g: AcceptedGame, label: dict) -> dict:
    """A game for the rules: its records and public parts (never the hidden part) and its label."""
    return R.load_game(g.line, g.capture_dir, label)


def rule_summary(target: str, acc: R.Acceptance, snap: Snapshot) -> dict:
    """What the JSON must show for one rule: its coverage fields, census, the prefix it used (k, deals) and the
    archive-checked prefix (k', deals), the design denominators, each accepted game blocked on one of its fields with
    the fields, and the coverage ledger."""
    fields = R.RULE_FIELDS[target]
    blocked = {_k(k): [f for f in fields if not g.coverage.get(f)] for k, g in sorted(snap.games.items())
               if not all(g.coverage.get(f) for f in fields)}
    arr = [k for k in acc.weights if R._arrival(acc.labels.get(k, {}))]  # noqa: SLF001
    return {"fields": list(fields),
            "census": {"complete": acc.census_complete, "missing": sorted(_k(k) for k in acc.blocked),
                       "arrivals_weighed": len(arr)},
            "prefix": {"k": acc.k, "deals": list(acc.prefix_deals),
                       "non_arrival_weight": None if not acc.k else 1000.0 / acc.k,
                       "archive_k": None if acc.archive is None else acc.archive.k,
                       "archive_deals": [] if acc.archive is None else list(acc.archive.deals),
                       "archive_blocked": [] if acc.archive is None else sorted(_k(k) for k in acc.archive.blocked)},
            "denominators": {"world_games": R.WORLD_GAMES, "weighed_games": len(acc.weights),
                             "weight_sum": sum(acc.weights.values())},
            "withheld": acc.withheld(), "blocked_fields": blocked,
            "coverage_ledger": [{"game": _k(k), "design_weight": v["design_weight"], "fields": v["fields"],
                                 "end_cell": v["label"].get("end_cell"), "won": v["label"].get("won")}
                                for k, v in acc.ledger.items()]}


def run(snapshot: dict, *, rebuild: Callable[[], dict] | None = None, labels: tuple[dict, str] | None = None,
        conv: dict | None = None, load: Callable[[AcceptedGame, dict], dict] = default_load,
        docs: dict | None = None, pins: dict | None = None, code: dict | None = None,
        provenance: dict | None = None) -> dict:
    """The Phase 1 result for one snapshot (module docstring). `rebuild` re-derives the snapshot from the run's files
    just before the result is returned and must give the same digest. `provenance` is how the snapshot was read
    (fix D point 2: {"recheck_coverage", "checker_head"}), recorded under `inputs.snapshot`. `labels` (rows, sha256),
    `conv`, `load`, `docs`, `pins` and `code` replace the pinned inputs in fixtures."""
    snap = adapt(snapshot)
    labs, list_sha = labels if labels is not None else sample_labels()
    if missing := sorted(set(snap.games) - set(labs)):
        raise Refused(f"accepted games outside the sample list: {missing[:5]}")
    digests = doc_digests(docs or DOCS, pins or PINS)
    conv = conv if conv is not None else R.conversion_table(R.world_outcomes())
    coverage = {k: g.coverage for k, g in snap.games.items()}
    acc = {t: R.rule_acceptance(t, coverage, labs) for t in TARGETS}
    usable = {k for t in TARGETS for k in acc[t].weights} | {k for t in R.RULES if acc[t].archive
                                                            for k in acc[t].archive.weights}
    games = []
    for k in sorted(usable & set(snap.games)):
        g = load(snap.games[k], labs[k])
        g["label"], g["coverage"] = labs[k], dict(snap.games[k].coverage)
        games.append(g)
    rules = {t: rule_summary(t, acc[t], snap) for t in TARGETS}
    table = R.phase1_table(games, acc.__getitem__, conv)
    est = R.phase1_estimates(games, acc.__getitem__, conv)
    ro = R.readouts(games, acc["readouts"])
    ro.pop("all", None)                                    # the unchecked diagnostic scope is not published
    if rebuild is not None and adapt(rebuild()).digest != snap.digest:
        raise Refused("the accepted run changed while the result was computed (stale snapshot)")
    result = {"schema": SCHEMA,
              "inputs": {"snapshot": {"digest": snap.digest, "out": snap.out, "disposition": snap.disposition,
                                      "ledger_sha256": snap.ledger_sha256, "capture_head": snap.head,
                                      "games": len(snap.games), **(provenance or {})},
                         "lists": {"sample": list_sha}, "documents": digests, "conversion_sha256": sha(conv),
                         "code": code if code is not None else code_head()},
              "rules": rules, "table": table, "estimates": est, "readouts": ro}
    result = json.loads(canonical(result))                 # JSON-native (int keys as strings) before hashing
    result["digest"] = sha(result)
    return result


def verify_result(result: dict) -> bool:
    """Whether a result is unaltered: its digest is the hash of everything else."""
    return sha({k: v for k, v in result.items() if k != "digest"}) == result.get("digest")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", help="the production dispatcher OUT")
    ap.add_argument("--json", required=True, help="where to write the result")
    ap.add_argument("--no-recheck-coverage", dest="recheck_coverage", action="store_false",
                    help="skip re-running coverage on every accepted game (fix D point 2: on by default; recorded)")
    ap.add_argument("--allow-dirty", action="store_true", help="run with uncommitted driver or rules code")
    a = ap.parse_args(argv)
    import round32_check as C
    if not hasattr(C, "accepted_snapshot"):
        raise SystemExit("round32_check has no accepted_snapshot: merge fix C (t3/round32-fix-c) first")
    code = code_head()
    if code["dirty"] and not a.allow_dirty:
        raise SystemExit(f"uncommitted changes to {', '.join(CODE)}: commit them (the result binds the head)")
    prov = {"recheck_coverage": a.recheck_coverage, "checker_head": code["head"]}   # one checkout: driver and checker
    try:                       # the second read (`rebuild`) checks the bindings and disposition, not coverage again
        res = run(C.accepted_snapshot(Path(a.out), recheck_coverage=a.recheck_coverage),
                  rebuild=lambda: C.accepted_snapshot(Path(a.out), recheck_coverage=False), code=code, provenance=prov)
    except (Refused, ValueError) as e:
        raise SystemExit(f"refused: {e}") from None
    Path(a.json).write_text(json.dumps(res, indent=1, sort_keys=True))
    print(json.dumps({"written": a.json, "digest": res["digest"], "snapshot": res["inputs"]["snapshot"]["digest"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
