"""shop20 facts follow-up: does LH's honest preview of its chosen play overestimate the real hand?

Usage: python scripts/shop20_preview_check.py RESULTS.json [RESULTS.json ...]

Reads the peek arms' LH logs (fields `best_score`, `need`, `lh_type`) and the recorded `hands` stream of the same games.
For every LH decision where LH plays (lh_type 0) and its preview of the best play reaches `need` (the preview says the
blind clears with this hand), it finds the hand row with the same seed and the next step (hand rows carry step + 1) and compares the real
total with the preview. Prints counts per arm and per blind key: previews that cleared, real hands that fell short, and
the median real/preview ratio among the shortfalls. Read-only; no games.
"""
from __future__ import annotations

import json
import statistics
import sys
from collections import defaultdict


def main(paths: list[str]) -> None:
    for path in paths:
        with open(path) as f:
            doc = json.load(f)
        for res in doc["results"]:
            arm = res["arm"]
            if not arm.startswith("LH2AOpk"):
                continue
            agg = defaultdict(lambda: [0, 0, []])   # key -> [cleared previews, real short, ratios]
            unmatched = 0
            if True:   # the hands and lh_log streams are kept per cell, keyed by seed and step
                hands = {(h["seed"], h["step"]): h for h in res.get("hands", [])}
                for d in res.get("lh_log", []):
                    bs = d.get("best_score")
                    if d.get("lh_type") != 0 or bs is None or bs < 0 or bs < d["need"]:
                        continue
                    h = hands.get((d["seed"], d["step"] + 1))   # a hand row carries the step after its decision
                    if h is None:
                        unmatched += 1
                        continue
                    for key in (d["blind_key"], "ALL"):
                        a = agg[key]
                        a[0] += 1
                        if h["total"] < d["need"]:
                            a[1] += 1
                            a[2].append(h["total"] / bs if bs else 0.0)
            print(f"== {res['agent']} {arm}: unmatched {unmatched}")
            for key, (n, short, ratios) in sorted(agg.items(), key=lambda kv: -kv[1][1]):
                if short == 0 and key != "ALL":
                    continue
                med = statistics.median(ratios) if ratios else float("nan")
                print(f"   {key:14s} preview clears {n:5d}  real short {short:4d} ({short / n:.3f})  median real/preview {med:.3f}")


if __name__ == "__main__":
    main(sys.argv[1:])
