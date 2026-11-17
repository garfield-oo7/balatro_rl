"""Stage 2 decision 8, G40 native lockstep reproducer, the 42404f6 side (py-42404f6, one core).

For each recorded Stage 1 P1-format tape (tape, t) whose state at row t is a blind select with the Orbital Tag on the
Small or Big blind on deck (15 such rows in the Stage 2 re-export, none of them skipped by the tape's own policy), the
run is replayed from reset by 42404f6's engine step (exporter.Replay.p1, the history kept) to row t, then SkipBlind is
played. Recorded: the converted state at t (`pre`, Stage 2 converter; its next action is the skip, so it is passed as
None: the record is for comparison only and never loaded to be skipped), the hand levels after the skip and the hand
42404f6 levelled. The Rust test replays the same tape natively on the Rust env from the same game seed (Stage 1's T)
and plays its own SkipBlind at t.
Usage: g40_native_py.py OUT.jsonl.gz"""
from __future__ import annotations

import copy
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[4] / "tests" / "parity"), str(HERE)]
import exporter as X  # noqa: E402
import convert as C  # noqa: E402
from jackdaw.engine import actions as A  # noqa: E402

T1 = "/tmp/jru/stage1_testdata"
CASES = [("deep_tapes", "710047_b200_a640", 92), ("tapes", "710020_b200_a500", 40), ("tapes", "710020_b200_a500", 41),
         ("tapes3", "710062_b200_a640", 25), ("tapes3", "710062_b218_a500", 25), ("tapes3", "710062_b218_a640", 25),
         ("tapes3", "710085_b200_a500", 28), ("tapes3", "710085_b200_a640", 26), ("tapes3", "710085_b218_a500", 28),
         ("tapes3", "710085_b218_a640", 27), ("tapes3", "710086_b200_a500", 28), ("tapes3", "710086_b200_a640", 27),
         ("tapes3", "710086_b218_a500", 27), ("tapes3", "710086_b218_a640", 29), ("tapes3", "710087_b218_a640", 91)]


def levels(gs) -> dict:
    out = {}
    for ht, st in gs["hand_levels"]._states.items() if hasattr(gs["hand_levels"], "_states") else []:
        out[ht.value] = st.level
    if not out:
        snap = C.convert(gs)
        out = {h: v["level"] for h, v in snap["hands"].items()}
    return out


def main():
    out_path = sys.argv[1]
    recs = []
    for d, name, t in CASES:
        tape = os.path.join(T1, d, f"p1_{name}.jsonl.gz")
        walk = os.path.join(T1, d, f"w{name}.jsonl.gz")
        head = next(X.lines(tape))
        rows = {r["t"]: r for r in X.lines(walk)}
        assert not X.forbidden(head["seed"])
        rp = X.Replay.p1(head)
        for k in range(t):
            rp.step(rows[k]["action"])
        gs = rp.gs
        slot = C.orbital_skip_tag(gs)
        assert slot is not None, (name, t)
        pre = X.snap(gs, rp.hist)
        before = levels(gs)
        g2 = copy.deepcopy(gs)
        g2 = rp.tracker.step(g2, A.SkipBlind())
        after = levels(g2)
        up = sorted(h for h in after if after[h] != before[h])
        recs.append({"dir": d, "name": name, "t": t, "seed": head["seed"], "slot": slot,
                     "ante": gs["round_resets"]["ante"], "tape_action": rows[t]["action"], "pre": pre,
                     "levels_before": before, "levels_after": after, "py_hand": up,
                     "visible": {h: v["visible"] for h, v in pre["hands"].items()}})
        print(name, t, slot, up, flush=True)
    with X.gz_writer(out_path) as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    print("DONE", len(recs))


if __name__ == "__main__":
    main()
