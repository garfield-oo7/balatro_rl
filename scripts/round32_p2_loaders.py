"""Round 32 Phase 2 production loaders: the pinned campaign artifacts and the `docs_of` and `units_of` loaders the two
writers take (`round32_p2_units.write_units`, `round32_p2_dlog.write_dlog`). Stage 2a review round 2 (Sol r2
"Coordinator rulings and loader contract"); the W3 interface of `tests/test_round32_p2_writers.py`. Not stage 2b's
results loader (`round32_p2_load.py`).

    pins = Pins(record)                  # record: {"phase1_result", "sample", "coverage", "gate", "capture_index":
                                         #          PIN, "ledger": path, "outputs": [paths]}; PIN = {path, sha256, bytes}
    pins.read(name) -> bytes             # PinError unless the bytes at the pin's path are the pin's
    pins.ledger -> Path                  # the one host ledger, resolved (timing and scoring)
    pins.deny_roots() -> [str]           # resolved roots covering every source path the record names
    pins.inventory(prior=None) -> {"outputs", "bytes"}
    docs_of(pins) -> (copy, deal) -> docs | None
    units_of(pins, gate) -> (allocation) -> UNITS

Rules (Sol r2):
- A pinned artifact is read only through `Pins.read`, which checks its sha256 and size; a new file at the expected
  path never substitutes for it (PinError, a ValueError). `Pins(record)` checks every pin once when built.
- A game resolves only through the pinned capture index: one entry for the copy and deal, whose records, public and
  hidden parts (gzipped JSON) match their own pins before they are parsed, whose documents carry the capture writer's
  schema tag for their part (the public part also passes the reader's validator; Sol r3 D2), and whose documents name
  that game (the records, public and hidden documents' copy and deal, every decision row's and every artifact record's
  game). A missing, resized, changed, unparseable, foreign-schema or foreign-game part gives None: a refused row
  downstream, with its allocation weight (`round32_p2_dispatch.build_units`).
- `units_of` re-checks every campaign pin before it prepares anything: a changed Phase 1 result, sample list,
  coverage, gate verdict or capture index is a launch refusal (PinError), never a refused row. The gate verdict it is
  given must be the pinned one. The first keys come from the pinned Phase 1 result's roster windows
  (`round32_p2_units.first_keys`), so the full-cap call and a shrink use the same keys and the same capture pins.
- The deny roots are the resolved folders of every pinned file, every capture part, the ledger and every output
  (a relocated or symlinked root resolves to where its files are). The inventory counts every file under every
  listed output now, plus the outputs of an earlier inventory (`prior`), so a resume keeps them.

This module opens only the paths the record names.
"""
from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path

import round32_capture as rc
import round32_p2_dispatch as dispatch
import round32_p2_units as p2units

PINNED = ("phase1_result", "sample", "coverage", "gate", "capture_index")
PARTS = ("records", "public", "hidden")
PART_SCHEMAS = {"records": rc.RECORDS_SCHEMA, "public": rc.SCHEMA + "/public", "hidden": rc.SCHEMA + "/hidden"}


class PinError(ValueError):
    """A pinned artifact whose bytes are not its pin's: a launch refusal."""


def _check(pin, what: str) -> bytes:
    if not isinstance(pin, dict) or not isinstance(pin.get("path"), str) or not isinstance(pin.get("sha256"), str) \
            or not isinstance(pin.get("bytes"), int) or isinstance(pin.get("bytes"), bool):
        raise PinError(f"{what}: not a pin {{path, sha256, bytes}}")
    try:
        data = Path(pin["path"]).read_bytes()
    except OSError as e:
        raise PinError(f"{what}: {type(e).__name__} reading the pinned path") from None
    if len(data) != pin["bytes"] or hashlib.sha256(data).hexdigest() != pin["sha256"]:
        raise PinError(f"{what}: the bytes at the pinned path are not the pinned artifact")
    return data


class Pins:
    """The reviewed campaign artifacts, pinned by sha256 and size (module docstring)."""

    def __init__(self, record: dict):
        if not isinstance(record, dict) or any(k not in record for k in (*PINNED, "ledger", "outputs")):
            raise PinError("the pin record lacks a pinned artifact, the ledger or the outputs")
        if not isinstance(record["outputs"], list) or not all(isinstance(o, str) for o in record["outputs"]):
            raise PinError("outputs: not a list of paths")
        self.record = record
        for name in PINNED:
            _check(record[name], name)

    def read(self, name: str) -> bytes:
        if name not in PINNED:
            raise PinError(f"{name} is not a pinned artifact")
        return _check(self.record[name], name)

    @property
    def ledger(self) -> Path:
        return Path(os.path.realpath(str(self.record["ledger"])))

    def index(self) -> list[dict]:
        """The pinned capture index's games."""
        try:
            games = json.loads(self.read("capture_index"))["games"]
        except (ValueError, KeyError, TypeError) as e:
            if isinstance(e, PinError):
                raise
            raise PinError(f"capture_index: unreadable ({type(e).__name__})") from None
        if not isinstance(games, list):
            raise PinError("capture_index: games is not a list")
        return games

    def deny_roots(self) -> list[str]:
        paths = [self.record[n]["path"] for n in PINNED]
        for g in self.index():
            for part in ((g.get("parts") or {}) if isinstance(g, dict) else {}).values():
                if isinstance(part, dict) and isinstance(part.get("path"), str):
                    paths.append(part["path"])
        roots = [os.path.dirname(os.path.realpath(p)) for p in paths]
        roots.append(os.path.dirname(str(self.ledger)))
        roots += [os.path.realpath(o) for o in self.record["outputs"]]
        return list(dict.fromkeys(roots))

    def inventory(self, prior: dict | None = None) -> dict:
        outs = [os.path.realpath(o) for o in self.record["outputs"]]
        if isinstance(prior, dict):
            outs += [os.path.realpath(o) for o in prior.get("outputs") or []]
        outs = list(dict.fromkeys(outs))
        total = 0
        for o in outs:
            for dirpath, _, files in os.walk(o):
                for f in files:
                    try:
                        total += os.lstat(os.path.join(dirpath, f)).st_size
                    except OSError:
                        pass
        return {"outputs": outs, "bytes": total}


def _game_of(doc: dict, copy_: int, deal: int, part: str) -> bool:
    """The document is the capture writer's `part` of game (copy, deal): its schema tag is the writer's for that part
    (the public part also passes `round32_capture.public_doc_failures`, the reader's validator; Sol r3 D2), and its
    own copy and deal, and every decision row's or artifact record's, name that game."""
    if not isinstance(doc, dict) or doc.get("schema") != PART_SCHEMAS[part] or \
            [doc.get("copy"), doc.get("deal")] != [copy_, deal]:
        return False
    if part == "public":
        try:
            if rc.public_doc_failures(doc):
                return False
        except (TypeError, ValueError, KeyError, AttributeError):       # a parseable but malformed document
            return False
    items = doc.get("decisions") if part == "records" else doc.get("records")
    if not isinstance(items, list):
        return False
    if part == "records":
        return all(isinstance(r, dict) and [r.get("copy"), r.get("deal")] == [copy_, deal] for r in items)
    return all(isinstance(r, dict) and isinstance(r.get("key"), list) and r["key"][:2] == [copy_, deal]
               for r in items)


def docs_of(pins: Pins):
    """(copy, deal) -> that game's capture documents through the pinned capture index, or None (module docstring).
    A capture index that no longer matches its own pin raises PinError."""
    def load(copy_, deal):
        copy_, deal = int(copy_), int(deal)
        hits = [g for g in pins.index() if isinstance(g, dict) and [g.get("copy"), g.get("deal")] == [copy_, deal]]
        if len(hits) != 1 or not isinstance(hits[0].get("parts"), dict):
            return None
        docs = {}
        for part in PARTS:
            try:
                doc = json.loads(gzip.decompress(_check(hits[0]["parts"].get(part), part)))
            except (PinError, OSError, EOFError, ValueError):
                return None
            if not _game_of(doc, copy_, deal, part):
                return None
            docs[part] = doc
        return docs
    return load


def units_of(pins: Pins, gate: str):
    """(allocation) -> UNITS: `round32_p2_dispatch.build_units` with the pinned capture documents and the pinned Phase
    1 result's first keys (module docstring). Every campaign pin is checked first (PinError: a launch refusal)."""
    def build(allocation):
        for name in PINNED:
            pins.read(name)
        try:
            verdict = json.loads(pins.read("gate")).get("verdict")
        except (ValueError, AttributeError) as e:
            if isinstance(e, PinError):
                raise
            raise PinError("gate: unreadable") from None
        if verdict != gate:
            raise PinError(f"the gate verdict {gate!r} is not the pinned verdict {verdict!r}")
        phase1 = json.loads(gzip.decompress(pins.read("phase1_result")))
        firsts = p2units.first_keys(phase1)

        def first_of(rule: str, copy_: int, deal: int):
            hits = firsts.get((rule, int(copy_), int(deal)), [])
            return list(hits[0]) if len(hits) == 1 and isinstance(hits[0], (list, tuple)) else None
        return dispatch.build_units(allocation, docs_of(pins), first_of, gate)
    return build
