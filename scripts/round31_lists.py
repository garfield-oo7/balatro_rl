"""Round 31 list files (round31_plan.md v3 sections 1, 3 F6 and F8, 4; amendment A1): the shadow, smoke, screen and
pilot cell lists from the pinned Round 29 LHF world (`round30_check.world`), each a '<agent> <deal>' line per game in
dispatch order, plus `manifest.json` with every file's sha256 and counts. The plan's counts are asserted; a count that
does not reproduce stops the script.

Definitions (plan section 1). A candidate row is an `lh_log` row with hands_left 1, discards_left > 0, lh_type 0 and
best_value 0; plain means path != "hidden", n_face_down 0 and m_size 0 or absent. A trigger game has a plain candidate
row; its trigger is the terminal plain candidate (the game's last blind, lost, step + 1 == end_step). Screened-out
games are the hidden-only (candidate rows, none plain) and the no-candidate games. Hashes are
sha256("<tag>:<copy>:<deal>") (`round27_check.h`), ascending.

Lists:
- shadow (F6): (i) the trigger games whose trigger blind is The Hook or whose blind entry or end board holds a joker in
  `rust_score.CHANCE_JOKERS` (377), by "round31-shadow" hash; (ii) the first 60 other trigger games by that hash;
  (iii) the first 10 hidden-only by "round31-screen-h" and the first 20 no-candidate by "round31-screen" (467).
- smoke (F8): the first 36 trigger games by "round31-smoke".
- screen (Stage P): the first 20 hidden-only by "round31-screen-h", then the first 40 no-candidate by "round31-screen".
- pilot_NN_<cell> (Stage P): the trigger games of each of the 14 cells, in the plan's cell order, by "round31-pilot"
  hash within a cell (the plan names no namespace for it; build report open point).

Usage: python scripts/round31_lists.py [--out DIR] [--check]   (--check: regenerate and compare with DIR)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

OUT = ROOT / "notes" / "decisions" / "rust_port" / "round31" / "lists"
COPIES = (1, 2, 3)
ROLL_JOKERS = frozenset({"j_misprint", "j_bloodstone", "j_space"})
HOOK = "bl_hook"
CELLS = (("a8_boss", 8, "Boss", 152), ("a8_big", 8, "Big", 16), ("a8_small", 8, "Small", 1),
         ("a7_boss", 7, "Boss", 195), ("a7_big", 7, "Big", 150), ("a7_small", 7, "Small", 8),
         ("a6_boss", 6, "Boss", 340), ("a6_big", 6, "Big", 108), ("a6_small", 6, "Small", 2),
         ("a5_boss", 5, "Boss", 200), ("a5_big", 5, "Big", 19), ("a5_small", 5, "Small", 4),
         ("a4_boss", 4, "Boss", 43), ("a4_big", 4, "Big", 7))
COUNTS = {"trigger": 1245, "by_copy": {1: 399, 2: 427, 3: 419}, "deals": 729, "a8_boss": 152, "a8_boss_deals": 107,
          "hidden_only": 138, "none": 1617, "shadow_i": 377, "shadow_ii": 60, "shadow_iii": 30, "shadow_a8_boss": 40,
          "smoke": 36, "screen_h": 20, "screen_n": 40, "hook": 12, "roll_board": 334}
TAGS = {"shadow": "round31-shadow", "screen_h": "round31-screen-h", "screen": "round31-screen",
        "smoke": "round31-smoke", "pilot": "round31-pilot"}


class CountError(SystemExit):
    """A plan count did not reproduce."""


def h(tag: str, k: int, deal: int) -> str:
    return hashlib.sha256(f"{tag}:{k}:{deal}".encode("ascii")).hexdigest()


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def candidate(r: dict) -> bool:
    return r.get("row") is None and r.get("hands_left") == 1 and (r.get("discards_left") or 0) > 0 and \
        r.get("lh_type") == 0 and r.get("best_value") == 0


def plain(r: dict) -> bool:
    return r.get("path") != "hidden" and (r.get("n_face_down") or 0) == 0 and not (r.get("m_size") or 0)


def board_keys(b: dict) -> set[str]:
    out = set()
    for side in ("entry_board", "end_board"):
        x = b.get(side) or "[]"
        for j in (json.loads(x) if isinstance(x, str) else x):
            out.add(str(j.get("key")))
    return out


def blind_of(g: dict, r: dict) -> dict:
    bs = [b for b in g["blinds"] if b["ante"] == r["ante"] and b["blind_key"] == r["blind_key"]
          and b["entry_step"] <= r["step"] < b["end_step"]]
    if len(bs) != 1:
        raise CountError(f"seed {r['seed']} step {r['step']}: {len(bs)} blinds hold the candidate row")
    return bs[0]


def terminal(g: dict, r: dict) -> bool:
    b = blind_of(g, r)
    return b is g["blinds"][-1] and b["outcome"] == "lost" and r["step"] + 1 == b["end_step"]


REQUIRED = {"step": int, "k": int, "ante": int, "blind_key": str, "hands_left": int, "discards_left": int, "lh_type": int,
            "n_face_down": int, "best_value": (int, float), "best_score": (int, float), "need": int}


def field_failures(key, g: dict) -> list[str]:
    """F2: the archive row fields the screen reads, on every LH decision row (aside rows excluded), its LHF markers
    (`marker_failures`), and the blind and hand fields the trigger lookup reads; a missing or mistyped field stops the
    screen."""
    bad = []
    for r in g.get("lh_log", []):
        if r.get("row") is not None:
            continue
        for f, t in REQUIRED.items():
            if not isinstance(r.get(f), t) or isinstance(r.get(f), bool):
                bad.append(f"{key} step {r.get('step')}: lh_log field {f} = {r.get(f)!r}")
        bad += [f"{key} step {r.get('step')}: {m}" for m in marker_failures(r)]
    for b in g.get("blinds", []):
        for f in ("ante", "entry_step", "end_step", "blind_no"):
            if not isinstance(b.get(f), int):
                bad.append(f"{key}: blind field {f} = {b.get(f)!r}")
    return bad


def marker_failures(r: dict) -> list[str]:
    """The LHF markers `plain` reads: an LHF row has `lhf` 1, `path` "plain" or "hidden" and an integer `m_size` of 0 or
    more; a row without `path` (LH v2's) carries neither `lhf` nor `m_size`."""
    if "path" not in r:
        return [f"LHF marker {f} = {r[f]!r} without a path" for f in ("lhf", "m_size") if f in r]
    m = r.get("m_size")
    bad = [] if r["path"] in ("plain", "hidden") else [f"LHF path {r['path']!r}"]
    if not (isinstance(m, int) and not isinstance(m, bool) and m >= 0):
        bad.append(f"LHF m_size {m!r}")
    if not (isinstance(r.get("lhf"), int) and not isinstance(r.get("lhf"), bool) and r["lhf"] == 1):
        bad.append(f"LHF marker lhf {r.get('lhf')!r}")
    return bad


def classify(W: dict) -> dict:
    """{(copy, deal): {"kind": "trigger" | "hidden_only" | "none", and for a trigger: "row", "blind", "cell"}}."""
    import rust_score as rs
    out = {}
    if bad := [m for key, g in W.items() for m in field_failures(key, g)]:
        raise CountError(f"archive row fields ({len(bad)}): {bad[:3]}")
    for key, g in W.items():
        cands = [r for r in g["lh_log"] if candidate(r)]
        pl = [r for r in cands if plain(r)]
        if not cands:
            out[key] = {"kind": "none"}
            continue
        if not pl:
            out[key] = {"kind": "hidden_only"}
            continue
        term = [r for r in pl if terminal(g, r)]
        if len(term) != 1:
            raise CountError(f"{key}: {len(term)} terminal plain candidate rows")
        r = term[0]
        b = blind_of(g, r)
        keys = board_keys(b)
        out[key] = {"kind": "trigger", "row": r, "blind": b, "cell": (int(b["ante"]), str(b["slot"])),
                    "hook": b["blind_key"] == HOOK, "chance": bool(keys & rs.CHANCE_JOKERS),
                    "roll": bool(keys & ROLL_JOKERS)}
    return out


def first(keys, tag: str, n: int | None = None) -> list[tuple[int, int]]:
    s = sorted(keys, key=lambda kd: h(tag, *kd))
    return s if n is None else s[:n]


def check(name: str, got, want) -> None:
    if got != want:
        raise CountError(f"plan count {name}: got {got}, the plan says {want}")


def build(W: dict) -> dict[str, list[tuple[int, int]]]:
    c = classify(W)
    trig = [k for k, v in c.items() if v["kind"] == "trigger"]
    hid = [k for k, v in c.items() if v["kind"] == "hidden_only"]
    none = [k for k, v in c.items() if v["kind"] == "none"]
    check("trigger games", len(trig), COUNTS["trigger"])
    check("trigger games by copy", {k: sum(1 for x in trig if x[0] == k) for k in COPIES}, COUNTS["by_copy"])
    check("trigger deals", len({d for _, d in trig}), COUNTS["deals"])
    check("hidden-only games", len(hid), COUNTS["hidden_only"])
    check("no-candidate games", len(none), COUNTS["none"])
    check("Hook triggers", sum(c[k]["hook"] for k in trig), COUNTS["hook"])
    check("roll-board triggers", sum(c[k]["roll"] for k in trig), COUNTS["roll_board"])
    by_cell = {}
    for name, ante, slot, n in CELLS:
        ks = [k for k in trig if c[k]["cell"] == (ante, slot)]
        check(f"cell {name}", len(ks), n)
        by_cell[name] = ks
    check("cells cover the trigger games", sum(len(v) for v in by_cell.values()), len(trig))
    check("Ante 8 Boss deals", len({d for _, d in by_cell["a8_boss"]}), COUNTS["a8_boss_deals"])
    s_i = [k for k in trig if c[k]["hook"] or c[k]["chance"]]
    check("shadow (i)", len(s_i), COUNTS["shadow_i"])
    rest = [k for k in trig if k not in set(s_i)]
    s_ii = first(rest, TAGS["shadow"], COUNTS["shadow_ii"])
    s_iii = first(hid, TAGS["screen_h"], 10) + first(none, TAGS["screen"], 20)
    check("shadow (iii)", len(s_iii), COUNTS["shadow_iii"])
    a8 = set(by_cell["a8_boss"])
    check("shadow Ante 8 Boss games", sum(k in a8 for k in s_i + s_ii), COUNTS["shadow_a8_boss"])
    screen = first(hid, TAGS["screen_h"], COUNTS["screen_h"]) + first(none, TAGS["screen"], COUNTS["screen_n"])
    lists = {"shadow": first(s_i, TAGS["shadow"]) + s_ii + s_iii, "smoke": first(trig, TAGS["smoke"], COUNTS["smoke"]),
             "screen": screen}
    if not set(s_iii) <= set(screen):
        raise CountError("the shadow's 30 screened-out games are not all pilot screen games")
    for i, (name, *_rest) in enumerate(CELLS, 1):
        lists[f"pilot_{i:02d}_{name}"] = first(by_cell[name], TAGS["pilot"])
    return lists


def text(pairs: list[tuple[int, int]]) -> str:
    import rust_scripted_shop as rss
    return rss.round31_list_text([(agent(k), d) for k, d in pairs])


def manifest(lists: dict[str, list[tuple[int, int]]]) -> dict:
    return {"plan_sha256": "9999c71ab8af52829fcc78ed828a562522c58c79576bad49279582b5e6be4fc2",
            "hash_tags": TAGS, "cells": [list(x) for x in CELLS],
            "files": {f"{n}.txt": {"sha256": hashlib.sha256(text(p).encode()).hexdigest(), "games": len(p)}
                      for n, p in lists.items()}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--check", action="store_true", help="regenerate and compare with --out; write nothing")
    a = ap.parse_args(argv)
    import round30_check as r30
    W, _ = r30.world()
    lists = build(W)
    out = Path(a.out)
    man = manifest(lists)
    if a.check:
        bad = [n for n, p in lists.items() if (out / f"{n}.txt").read_text() != text(p)]
        on_disk = json.loads((out / "manifest.json").read_text())
        if bad or on_disk != man:
            print(f"MISMATCH: {bad or 'manifest.json'}")
            return 1
        print(f"OK: {len(lists)} lists match {out}")
        return 0
    out.mkdir(parents=True, exist_ok=True)
    for n, p in lists.items():
        (out / f"{n}.txt").write_text(text(p))
    (out / "manifest.json").write_text(json.dumps(man, indent=1, sort_keys=True) + "\n")
    for n, v in man["files"].items():
        print(f"{v['sha256']}  {v['games']:5d}  {n}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
