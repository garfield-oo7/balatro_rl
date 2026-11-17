"""PROTOTYPE, Stage 0 item (vii): first divergence per seed between out/py_<kind>.json and out/rs_<kind>[suffix].json.
    python3 notes/decisions/rust_port/stage0/vii/compare.py [suffix]  > out/compare[suffix].txt
Fields compared at every step: phase, ante, blind, hand (fronts, in order), action (type and fronts); and, in
selecting_hand only, chips, hands_left and discards_left (outside a round the two engines keep different leftovers in
these counters); dollars at every step. The end of the episode is compared as a last pseudo-step."""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

OUT = Path(__file__).resolve().parent / "out"
ALWAYS = ("phase", "ante", "blind", "hand", "action", "dollars")
IN_ROUND = ("chips", "hands_left", "discards_left")


def first_diff(ps: list, rs: list):
    for i in range(max(len(ps), len(rs))):
        if i >= len(ps) or i >= len(rs):
            return i, "length", len(ps), len(rs), (ps[i] if i < len(ps) else None), (rs[i] if i < len(rs) else None)
        p, r = ps[i], rs[i]
        for f in ALWAYS + (IN_ROUND if p["phase"] == "selecting_hand" else ()):
            if p[f] != r[f]:
                return i, f, p[f], r[f], p, r
    return None


def main() -> None:
    suffix = sys.argv[1] if len(sys.argv) > 1 else ""
    for kind in ("greedy", "greedy-discard"):
        py = json.loads((OUT / f"py_{kind}.json").read_text())
        rs = json.loads((OUT / f"rs_{kind}{suffix}.json").read_text())
        print(f"## {kind} (Rust file rs_{kind}{suffix}.json)")
        print("| seed | game seed py / rs | steps py / rs | blinds py | first divergence: step | ante | blind | field | Python | Rust |")
        print("|---|---|---|---|---|---|---|---|---|---|")
        dist = Counter()
        fields = Counter()
        same = 0
        for p, r in zip(py, rs):
            assert p["seed"] == r["seed"]
            d = first_diff(p["steps"], r["steps"])
            if d is None and p["end"]["phase"] == r["end"]["phase"] and p["end"]["dollars"] == r["end"]["dollars"]:
                same += 1
                print(f"| {p['seed']} | {p['game_seed']} / {r['game_seed']} | {len(p['steps'])} / {len(r['steps'])} | {p['end']['blinds']} | none | | | | | |")
                dist["none"] += 1
                continue
            if d is None:
                d = (len(p["steps"]), "end", p["end"], r["end"], None, None)
            i, f, a, b, ps, rs_ = d
            st = ps or rs_ or {}
            fields[f] += 1
            dist[f"step {i}"] += 1
            sa = " ".join(a) if isinstance(a, list) and f == "hand" else a
            sb = " ".join(b) if isinstance(b, list) and f == "hand" else b
            print(f"| {p['seed']} | {p['game_seed']} / {r['game_seed']} | {len(p['steps'])} / {len(r['steps'])} | {p['end']['blinds']} | {i} | "
                  f"{st.get('ante')} | {st.get('blind')} | {f} | {sa} | {sb} |")
        print(f"\nidentical to the end: {same} of {len(py)}; first divergent field: {dict(fields)}")
        dec = eq = combos = ceq = 0
        for p, r in zip(py, rs):
            for a, b in zip(p["steps"], r["steps"]):
                if a.get("totals") is None and b.get("totals") is None:
                    continue
                dec += 1
                eq += a.get("best") == b.get("best")
                for (ca, ta), (cb, tb) in zip(a["totals"] or [], b["totals"] or []):
                    combos += 1
                    ceq += ca == cb and ta == tb
        print(f"hand decisions with scores: {dec}; best score equal: {eq}; combos scored: {combos}, combo and total equal: {ceq}")
        notes = Counter(n for r in rs for n in r.get("notes", []))
        print(f"Rust player notes: {dict(notes) or 'none'}\n")


if __name__ == "__main__":
    main()
