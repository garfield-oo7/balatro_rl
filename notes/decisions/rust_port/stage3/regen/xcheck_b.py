"""Builder B's Linux/Mac content check: the same game files made on both machines are equal once the wall-clock fields
(every key ending in "seconds", at any depth) and the CLI chunk metadata (`chunk`, `workers`: the Linux check plays
shorter chunks; greedy and greedy-discard draw nothing, so the chunk does not change a decision) are dropped; npz streams compared array by array (the zip bytes carry timestamps).
Usage: xcheck_b.py LINUX_ROOT MAC_ROOT TAG/sSEED [TAG/sSEED ...]   (evalfix: the first N records of the shorter file)"""
from __future__ import annotations

import gzip
import json
import sys
from pathlib import Path

import numpy as np


def strip(v):
    """Drop every wall-clock field (any key ending in "seconds") at any depth."""
    if isinstance(v, dict):
        return {k: strip(x) for k, x in v.items() if not k.endswith("seconds")}
    if isinstance(v, list):
        return [strip(x) for x in v]
    return v


def recs(p: Path) -> list:
    out = []
    with gzip.open(p, "rt") as f:
        for ln in f:
            d = strip(json.loads(ln))
            if d.get("kind") == "end":          # invocation metadata: the Linux check plays shorter chunks
                d.pop("chunk", None)
                d.pop("workers", None)
            out.append(d)
    return out


def main() -> None:
    a, b = Path(sys.argv[1]), Path(sys.argv[2])
    bad = 0
    for name in sys.argv[3:]:
        ra, rb = recs(a / f"{name}.jsonl.gz"), recs(b / f"{name}.jsonl.gz")
        if name.startswith("evalfix/"):
            n = min(len(ra), len(rb))
            ra, rb = ra[:n], rb[:n]
        same = ra == rb
        za, zb = a / f"{name}.npz", b / f"{name}.npz"
        if za.exists() or zb.exists():
            x, y = np.load(za), np.load(zb)
            same = same and sorted(x.files) == sorted(y.files) and all(np.array_equal(x[k], y[k]) for k in x.files)
        bad += int(not same)
        print(f"{name}: {len(ra)} records {'equal' if same else 'DIFFER'}")
    print(f"{len(sys.argv) - 3 - bad} of {len(sys.argv) - 3} equal")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
