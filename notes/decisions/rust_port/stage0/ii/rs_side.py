"""PROTOTYPE, Stage 0 item (ii), Rust side (jackdaw 0.2.3). Run after py_side.py:
    ~/.cache/jdvenvs/py-rust023/bin/python -I notes/decisions/rust_port/stage0/ii/rs_side.py
For every board written by py_side.py (`out/live_<board>.json`, the live 42404f6 state converted to a Rust snapshot):
  T1  NOPEEK<n> board (nopeek_board.py) -> Game.from_dict -> for every combo, the real play on a clone (what
      preview_play does, plus record_scoring for the events) -> score, events, stream states after the play;
  T2  (hand-play boards) the same board, three successive real plays (the cards Python played, by sort id), RNG carried;
  P   provenance: every live rng.streams value and the run seed mutated before the build -> T1 predictions unchanged,
      and the board's rng section equal to the seed-only one; control: copy mode (clone of the live game) changes.
  H   hashed_seed: nopeek_board.pseudohash vs Rust's own hash for a game started with that seed (Game.new).
Writes out/rs_<board>.json and out/rs_hash.json."""
from __future__ import annotations

import copy
import json
import sys
from itertools import combinations
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from nopeek_board import nopeek_board, pseudohash, seeded_board  # noqa: E402

from jackdaw.core import Game  # noqa: E402
from jackdaw.engine.actions import PlayHand  # noqa: E402

OUT = HERE / "out"
NOPEEK = [0, 1, 2, 700001, 700002, 700003]


def all_combos(n: int):
    return [c for k in range(1, min(5, n) + 1) for c in combinations(range(n), k)]


def play(g: Game, idx) -> dict:
    t = g.clone()
    t.record_scoring = True
    t.step(PlayHand(card_indices=tuple(idx)))
    s, p = t.last_score, t.last_play
    d = t.to_dict()
    ev = [{"kind": e.kind, "card": e.card, "chips": e.chips, "mult": e.mult, "x_mult": e.x_mult, "dollars": e.dollars}
          for e in p.events] if p is not None else []
    return {"hand_type": s.hand_type, "chips": s.chips, "mult": s.mult, "total": s.total, "dollars": s.dollars,
            "streams": d["rng"]["streams"], "events": ev, "next": t}


def t1(live: dict, py_hand_ids: list[int]) -> dict:
    res = {}
    for n in NOPEEK:
        bd = nopeek_board(live, n)
        b = Game.from_dict(bd)
        rs_ids = [c.sort_id for c in b.hand]
        pos = {sid: i for i, sid in enumerate(rs_ids)}
        rows = []
        for c in all_combos(len(py_hand_ids)):
            idx = sorted(pos[py_hand_ids[i]] for i in c)
            r = play(b, idx)
            r.pop("next")
            rows.append({"combo": list(c), **r})
        res[str(n)] = {"board_rng_after_load": b.to_dict()["rng"], "rows": rows}
    return res


def t2(live: dict, py_t2: dict) -> dict:
    res = {}
    for n in NOPEEK:
        g = Game.from_dict(nopeek_board(live, n))
        plays = []
        for p in py_t2.get(str(n), []):
            pos = {c.sort_id: i for i, c in enumerate(g.hand)}
            idx = sorted(pos[s] for s in p["played_sort_ids"])
            r = play(g, idx)
            g = r.pop("next")
            d = g.to_dict()
            plays.append({**r, "phase": d["phase"], "game_dollars": d["game"]["dollars"],
                          "hand_sort_ids": [c["sort_id"] for c in d["areas"]["hand"]]})
        res[str(n)] = plays
    return res


def mutate(live: dict) -> dict:
    m = copy.deepcopy(live)
    m["rng"]["streams"] = {k: float(f"{(v * 7.31 + 0.123456789) % 1:.13f}") for k, v in m["rng"]["streams"].items()}
    for extra in ("lucky_mult", "lucky_money", "bloodstone", "space", "misprint", "business", "parking", "8ball", "glass"):
        m["rng"]["streams"].setdefault(extra, 0.5123456789012)   # live streams the scoring keys would read if copied
    m["rng"]["seed"] = m["run"]["seed"] = "MUTATED_LIVE"
    m["rng"]["hashed_seed"] = pseudohash("MUTATED_LIVE")
    return m


def provenance(live: dict, py_hand_ids: list[int]) -> dict:
    out = {}
    mut = mutate(live)
    live_vals = set(live["rng"]["streams"].values()) | set(mut["rng"]["streams"].values()) | {
        live["rng"]["hashed_seed"], mut["rng"]["hashed_seed"], live["rng"]["seed"], mut["rng"]["seed"]}
    g_live, g_mut = Game.from_dict(live), Game.from_dict(mut)
    for n in NOPEEK:
        a, bm = nopeek_board(live, n), nopeek_board(mut, n)
        expect = {"seed": f"NOPEEK{n}", "hashed_seed": pseudohash(f"NOPEEK{n}"), "streams": {}}
        ga, gb = Game.from_dict(a), Game.from_dict(bm)
        same_rng = a["rng"] == expect and bm["rng"] == expect and ga.to_dict()["rng"] == expect and gb.to_dict()["rng"] == expect
        copied = [v for v in (a["rng"]["seed"], a["rng"]["hashed_seed"], *a["rng"]["streams"].values()) if v in live_vals]
        rest_equal = {k: v for k, v in a.items() if k not in ("rng", "run")} == {k: v for k, v in bm.items() if k not in ("rng", "run")}
        pos = {c.sort_id: i for i, c in enumerate(ga.hand)}
        diff_board = diff_copy = 0
        combos = all_combos(len(py_hand_ids))
        for c in combos:
            idx = sorted(pos[py_hand_ids[i]] for i in c)
            ra, rb = play(ga, idx), play(gb, idx)
            key = lambda r: (r["hand_type"], r["chips"], r["mult"], r["total"], r["dollars"], json.dumps(r["streams"], sort_keys=True))  # noqa: E731
            diff_board += key(ra) != key(rb)
            ca, cb = play(g_live, idx), play(g_mut, idx)
            diff_copy += (ca["total"], ca["dollars"]) != (cb["total"], cb["dollars"])
        out[str(n)] = {"rng_section_seed_only": same_rng, "values_copied_from_live": copied,
                       "non_rng_sections_equal": rest_equal, "combos": len(combos),
                       "board_predictions_changed": diff_board, "copy_mode_predictions_changed": diff_copy}
    return out


def hashes() -> dict:
    seeds = [f"NOPEEK{n}" for n in list(range(0, 1000)) + list(range(700000, 700100))] + \
            [f"SEQ{k}" for k in (0, 1, 700001000, 700001001)] + ["S0II_1", "S0II_2", "S0II_3", "700001", "MUTATED_LIVE"]
    rows = []
    for s in seeds:
        rust = Game.new(seed=s).to_dict()["rng"]["hashed_seed"]
        mine = pseudohash(s)
        rows.append({"seed": s, "rust_hex": float.hex(rust), "copy_hex": float.hex(mine), "equal": rust == mine})
    return {"rows": rows, "n": len(rows), "equal": sum(r["equal"] for r in rows)}


def main() -> None:
    names = [p.stem[5:] for p in sorted(OUT.glob("live_*.json"))]
    for name in names:
        live = json.loads((OUT / f"live_{name}.json").read_text())
        py = json.loads((OUT / f"py_{name}.json").read_text())
        out = {"t1": t1(live, py["hand_sort_ids"]), "t2": t2(live, py["t2"]), "provenance": provenance(live, py["hand_sort_ids"])}
        (OUT / f"rs_{name}.json").write_text(json.dumps(out))
        print(name, "done", flush=True)
    (OUT / "rs_hash.json").write_text(json.dumps(hashes()))


if __name__ == "__main__":
    main()
