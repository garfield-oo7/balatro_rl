"""Support for the Stage 2 step 4 tests (py-rust023): per-field parity of `rust_score.Scorer` against 42404f6's
`pure_score.Scorer` on the 2.1 golden states and the 2.3 fixtures, and the classification of every difference.
No tests here (pytest collects none).

Records (42404f6 side): 2.1 golden walks (`answers`: legacy `score` per combo, honest `low` / `high` per combo with
`view_combo`, `tooth_patch`, `high_is_low`); 2.3 fixtures (`legacy`, `honest` in the same forms) from fixtures_py.py
and this build's export54_py.py. Python's ScoreResult fields come as tests/parity/exporter.py `score_json` writes
them: cards as positions in the hand the Scorer froze, jokers as positions in the live jokers.

Field comparison (rust_score.COMPARED_FIELDS; Q1 decided, stage2.md decision 1): numbers by value (42404f6 writes chips and
mult as floats, Rust's Score as JSON numbers), hand type as a string, `cards_destroyed` as a set of positions (42404f6
lists them in scoring order, the stepped clone in combo order), `joker_creates` through `creates_from_python` /
`creates_from_rust`, `saved` as a bool (a Rust result without it, full=False, never equals). `breakdown` is not
produced (NOT_PRODUCED) and is reported apart.

Every difference must fall in one named class with its own reproduction, else it is "unexplained":
  dollar_buffer   Bull / Bootstraps held: the pre-named rule fix (plan:117-125). Reproduced when the same board with
                  every in-hand dollar source switched off gives 42404f6's total (Scorer.switched_off).
  dna_held_copy   DNA's copy is in the hand while the hand scores (Lua card.lua:3501-3509 `G.hand:emplace`, Rust
                  joker/batch_d.rs:333), so held-card effects count it; 42404f6 makes the copy after scoring
                  (game.py:740-743). Reproduced when the board with DNA debuffed gives 42404f6's result.
  red_seal_held   A held card's Red seal repeats only if the card had an effect on its first pass (Lua
                  state_events.lua:812-818 `next(effects[1]) or #effects > 1`, Rust scoring.rs:460-463); 42404f6
                  repeats it always (scoring.py:779-784). Reproduced by 42404f6's rule computed offline on the
                  board's own `parking` stream (rust_rng): the dollars equal 42404f6's.
  ox_matador      The Ox triggers during scoring (Lua blind.lua:560, Rust blind.rs:324-333), so Matador pays; 42404f6
                  sets `triggered` after score_hand (game.py:745-760). Reproduced when the board with Matador's
                  payout set to 0 gives 42404f6's result.
  crimson_stencil Stencil / Swashbuckler count a debuffed joker on Crimson Heart (Rust cards.rs:333-342, Lua
                  card.lua:4203-4207, 4240-4247; 42404f6 jokers.py:1123, 1995 skip it): the step 9 candidate.
                  Classified when the board has Crimson Heart, a debuffed joker and Stencil or Swashbuckler, and the
                  difference is in mult / total only (step 9 writes the reproducer).
"""
from __future__ import annotations

import collections
import copy
import gzip
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402
import rust_rng as rr  # noqa: E402
import rust_score as rs  # noqa: E402
from jackdaw.core import Game  # noqa: E402

S2 = Path(os.environ.get("JRU_S2DATA", "/tmp/jru/stage2_testdata"))
S54 = Path(os.environ.get("JRU_S54DATA", "/tmp/jru/stage2_54"))
FIXTURE_FILES = (S2 / "fixtures" / "fixtures.jsonl.gz", S54 / "fixtures54.jsonl.gz", S54 / "ranks54.jsonl.gz")
CLASSES = ("dollar_buffer", "dna_held_copy", "red_seal_held", "ox_matador", "crimson_stencil")


def lines(p):
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def snap_of(rec) -> dict:
    return canon.from_json_compatible(rec["snap"])


def golden_records(mode: str):
    for p in sorted((S2 / "golden" / mode).glob("s*.jsonl.gz")):
        for r in lines(p):
            if r["answers"]:
                yield r


def fixture_records():
    for p in FIXTURE_FILES:
        yield from lines(p)


def rid(rec) -> str:
    return rec.get("id") or f"{rec['seed']}:{rec['step']}"


# ------------------------------------------------------------------------------------------------- field comparison
def field_eq(f: str, py: dict, r: rs.RsScore, d: dict) -> bool:
    a = py["dollars_earned"] if f == "dollars" else py[f]
    b = getattr(r, f)
    if f in ("total", "chips", "mult", "dollars"):
        return float(a) == float(b)
    if f == "hand_type":
        return str(a) == str(b)
    if f == "debuffed":
        return bool(a) == bool(b)
    if f == "saved":
        return isinstance(b, bool) and bool(a) == b
    if f == "cards_destroyed":
        return sorted(a) == sorted(b)
    if f == "joker_creates":
        return rs.creates_from_python(a, len(d["areas"]["consumables"]), int(d["game"]["consumable_slots"])) == b
    return list(a) == list(b)


def diff_fields(py: dict, r: rs.RsScore, d: dict, fields=rs.COMPARED_FIELDS) -> list[str]:
    return [f for f in fields if not field_eq(f, py, r, d)]


# ------------------------------------------------------------------------------------------------- classes
def _board_variant(sc: rs.Scorer, edit, which: str, combo):
    """The scorer's `which` board ("base", "low", "high") with an extra edit, scored (full fields)."""
    played = [sc._d["areas"]["hand"][i] for i in combo]  # noqa: SLF001

    def e(d):
        if which == "high":
            rs._apply_high(d)  # noqa: SLF001
        elif which == "low":
            rs._apply_low(d, rs._LowPlan(sc._d, played))  # noqa: SLF001
        edit(d)
    board, d = sc._board(("variant", which, id(edit), tuple(combo)), e)  # noqa: SLF001
    return sc._play(board, d, combo, True)  # noqa: SLF001


def _py_parking_dollars(d: dict, combo) -> float:
    """42404f6's Reserved Parking money on this play, by 42404f6's rule (every held face card rolled once per
    repetition, a Red seal repeating unconditionally, scoring.py:779-784), on the board's own stream (rust_rng)."""
    held = [c for i, c in enumerate(d["areas"]["hand"]) if i not in set(combo) and not c.get("debuff")]
    jokers = [j for j in d["areas"]["jokers"] if j["center"] == "j_reserved_parking" and not j.get("debuff")]
    pareidolia = any(j["center"] == "j_pareidolia" and not j.get("debuff") for j in d["areas"]["jokers"])
    s = rr.stream_start("parking", d["rng"]["streams"].get("parking"), d["rng"]["seed"])
    normal = float(d["game"]["probabilities_normal"])
    dollars = 0.0
    for c in held:
        face = pareidolia or int(c["base"]["id"]) in (11, 12, 13)
        for _ in range(1 + (c.get("seal") == "Red")):
            for j in jokers:
                if face:
                    s = rr.advance(s)
                    if rr.roll_of(s, d["rng"]["hashed_seed"]) < normal / float(j["ability"]["extra"]["odds"]):
                        dollars += float(j["ability"]["extra"]["dollars"])
    return dollars


def classify(sc: rs.Scorer, which: str, combo, py: dict, r: rs.RsScore, bad: list[str]) -> str | None:
    """The class that reproduces this difference (module docstring), or None (unexplained)."""
    d = sc._d  # noqa: SLF001
    live_jokers = [j for j in d["areas"]["jokers"] if not j.get("debuff")]
    keys = {j["center"] for j in live_jokers}
    blind = (d.get("blind") or {}).get("key")
    if keys & rs.DOLLAR_JOKERS and set(bad) <= {"total", "chips", "mult"}:
        if float(sc.switched_off(combo, which).total) == float(py["total"]):
            return "dollar_buffer"
    if "j_dna" in keys and len(combo) == 1 and d["current_round"]["hands_played"] == 0:
        def off(dd):
            for j in dd["areas"]["jokers"]:
                if j["center"] == "j_dna":
                    j["debuff"] = True
        v = _board_variant(sc, off, which, combo)
        if not diff_fields(py, v, d, [f for f in rs.COMPARED_FIELDS if f != "joker_creates"]):
            return "dna_held_copy"
    if "j_reserved_parking" in keys and bad == ["dollars"] and which == "base" and rs.rng_mode() == "copy" \
            and any(c.get("seal") == "Red" for i, c in enumerate(d["areas"]["hand"]) if i not in set(combo)):
        if _py_parking_dollars(d, combo) == float(py["dollars_earned"]):
            return "red_seal_held"
    if blind == "bl_ox" and "j_matador" in keys and set(bad) <= {"dollars"}:
        def zero(dd):
            for j in dd["areas"]["jokers"]:
                if j["center"] == "j_matador":
                    j["ability"]["extra"] = 0
        if not diff_fields(py, _board_variant(sc, zero, which, combo), d):
            return "ox_matador"
    if blind == "bl_final_heart" and set(bad) <= {"total", "mult"} and any(j.get("debuff") for j in d["areas"]["jokers"]) \
            and keys & {"j_stencil", "j_swashbuckler"}:
        return "crimson_stencil"
    return None


# ------------------------------------------------------------------------------------------------- the parity run
class Parity:
    """Per-field counts per pass ("legacy" = Scorer.score on the legacy view; "low" / "high" = Scorer.bounds on the
    honest view), plus the classified and unexplained differences."""

    def __init__(self) -> None:
        self.fields = collections.Counter()      # (pass, field, equal) -> combos
        self.classes = collections.Counter()     # (pass, class) -> combos
        self.by_record = collections.Counter()   # (record, pass, class) -> combos
        self.unexplained: list = []
        self.route_errors: list = []
        self.combos = collections.Counter()      # pass -> combos compared
        self.saved = collections.Counter()       # (pass, 42404f6 saved, Rust saved) -> combos
        self.states = 0

    def add(self, rec, sc, passname, which, combo, py, r, d) -> None:
        self.combos[passname] += 1
        bad = diff_fields(py, r, d)
        self.saved[passname, bool(py["saved"]), r.saved] += 1
        for f in rs.COMPARED_FIELDS:
            self.fields[passname, f, f not in bad] += 1
        if bad:
            cls = classify(sc, which, combo, py, r, bad)
            if cls is None:
                self.unexplained.append((rid(rec), passname, list(combo), bad,
                                         {f: (py["dollars_earned"] if f == "dollars" else py[f], getattr(r, f)) for f in bad}))
            else:
                self.classes[passname, cls] += 1
                self.by_record[rid(rec), passname, cls] += 1

    def run(self, rec, legacy, honest) -> None:
        d = snap_of(rec)
        g = Game.from_dict(d)
        self.states += 1
        if legacy:
            sc = rs.Scorer(g, view="legacy")
            for cb in legacy["combos"]:
                self.add(rec, sc, "legacy", "base", cb["combo"], cb["score"], sc.score(cb["combo"], full=True), sc._d)  # noqa: SLF001
        if honest and honest["combos"]:
            sc = rs.Scorer(g, view="honest")
            for cb in honest["combos"]:
                try:
                    lo, hi = sc.bounds(cb["view_combo"], cb["tooth_patch"], full=True)
                except rs.BoundsRouteError as e:
                    self.route_errors.append((rid(rec), cb["view_combo"], str(e)))
                    continue
                self.add(rec, sc, "low", "low", cb["view_combo"], cb["low"], lo, sc._d)  # noqa: SLF001
                self.add(rec, sc, "high", "high", cb["view_combo"], cb["high"], hi, sc._d)  # noqa: SLF001

    def table(self) -> dict:
        out = {}
        for p in ("legacy", "low", "high"):
            out[p] = {"combos": self.combos[p],
                      **{f: [self.fields[p, f, True], self.fields[p, f, False]] for f in rs.COMPARED_FIELDS},
                      "classes": {c: self.classes[p, c] for c in CLASSES if self.classes[p, c]},
                      "saved_py_rs": {f"{a}/{b}": self.saved[p, a, b] for a in (True, False) for b in (True, False)}}
        out["not_produced"] = list(rs.NOT_PRODUCED)
        out["states"] = self.states
        out["unexplained"] = self.unexplained
        out["route_errors"] = self.route_errors
        out["by_record"] = {"|".join(map(str, k)): v for k, v in sorted(self.by_record.items())}
        return out


def golden_parity() -> Parity:
    rs.set_rng_mode("copy")
    p = Parity()
    for mode in ("legacy", "honest"):
        for rec in golden_records(mode):
            a = rec["answers"]
            p.run(rec, a if mode == "legacy" else None, a if mode == "honest" else None)
    return p


def fixture_parity() -> Parity:
    rs.set_rng_mode("copy")
    p = Parity()
    for rec in fixture_records():
        p.run(rec, rec["legacy"], rec["honest"])
    return p


def deep(x):
    return copy.deepcopy(x)


if __name__ == "__main__":                      # the parity tables for notes_54.md
    out = {"golden_21": golden_parity().table(), "fixtures_23": fixture_parity().table()}
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else S54 / "parity54.json"
    path.write_text(json.dumps(out, indent=1))
    print(json.dumps({k: {p: v[p] for p in ("legacy", "low", "high")} | {"unexplained": len(v["unexplained"]),
                                                                          "route_errors": len(v["route_errors"])}
                      for k, v in out.items()}, indent=1))
