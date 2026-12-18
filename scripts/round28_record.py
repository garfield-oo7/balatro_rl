"""Round 28: record the Stage 1 pilot as one row per (copy, deal) pair in data/round28_b1_stage1/pairs.csv, and check
that the record reproduces the committed readout (notes/decisions/rust_port/round28/stage1/stage1_readout.json).

    round28_record.py check [--data-out DIR]

`build` (removed in the AO cut, 18 Dec 2026, with round28_check.py; it wrote the committed pairs.csv) read the two raw outs (Stage 1a, the LH2RR78AOa4 reruns; Stage 1b, LH2RR78B1AOa4) through round28_check's
loaders. It refuses unless their results.json sha256 equal the readout's `inputs.rerun` and `inputs.b1`, the pair set
equals the committed stage1_list.txt, and the pool equals the Round 27 facts TSVs. The control columns come from the
Stage 1a rerun, as in the readout (the rerun equals the Mac record on all 388 pairs: identity_1a.json). It never
overwrites pairs.csv, then runs `check`.

`check` reads only pairs.csv and the readout (no raw files), so it still runs after the raw outs leave jobs/. It
recomputes P1 (zero-filled over the 1,850 deals, pooled, per block, per copy) to 1e-9, the flips, the trades, the stops,
the looks, the spend, the cash at the Ante 8 Boss and the bought and sold jokers, and prints PASS or each mismatch.
"""
from __future__ import annotations

import argparse
import collections
import csv
import itertools
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
S1 = ROOT / "notes" / "decisions" / "rust_port" / "round28" / "stage1"
READOUT, LIST = S1 / "stage1_readout.json", S1 / "stage1_list.txt"
DATA = ROOT / "data" / "round28_b1_stage1"
BLOCKS = {"A": range(964_000, 965_250), "B": range(966_000, 966_600)}
COPIES = (1, 2, 3)
TOL = 1e-9
FIELDS = ("copy", "deal", "kind", "firing", "boss_key", "control_blinds", "control_won", "b1_blinds", "b1_won",
          "win_diff", "b1_looks", "b1_rerolls", "b1_spend", "b1_trades", "b1_trade_look", "b1_sold", "b1_bought",
          "b1_stop", "b1_stop_cash", "b1_stop_next_price", "control_boss_cash", "b1_boss_cash", "control_boss_chips",
          "b1_boss_chips")


# ------------------------------------------------------------------------------------------------ check
def interval(v: np.ndarray) -> dict:
    n, m = len(v), float(v.mean())
    sd = float(v.std(ddof=1))
    hw = 1.96 * sd / math.sqrt(n)
    return {"n": n, "P": m, "sd": sd, "lower": m - hw, "upper": m + hw, "nonzero_deals": int((v != 0).sum())}


def sign_flip(net) -> dict:
    x = [int(v) for v in net if int(v) != 0]
    S = abs(sum(x))
    hits = sum(abs(sum(s * v for s, v in zip(signs, x))) >= S for signs in itertools.product((1, -1), repeat=len(x)))
    return {"S": S, "m": len(x), "p": hits / 2 ** len(x)}


def flips(rows) -> dict:
    return {"gains": sum(r["win_diff"] > 0 for r in rows), "losses": sum(r["win_diff"] < 0 for r in rows),
            "net": sum(r["win_diff"] for r in rows)}


def summary(v) -> dict:
    return {"n": len(v), "median": float(np.median(v)), "mean": float(np.mean(v))}


def measures(rows: list[dict]) -> dict:
    """The readout's numbers, rebuilt from the pair rows (zero fill: every unlisted pair has win_diff 0)."""
    diff = {(r["copy"], r["deal"]): r["win_diff"] for r in rows}
    deals = [d for rg in BLOCKS.values() for d in rg]
    m = lambda ds: np.array([[diff.get((k, d), 0) for d in ds] for k in COPIES], dtype=float)  # noqa: E731
    W = {"P": {**interval(m(deals).mean(axis=0)), "sign_flip": sign_flip(m(deals).sum(axis=0))},
         "flips": flips(rows), "blocks": {}, "copies": {}, "by_kind": {}}
    for b, rg in BLOCKS.items():
        W["blocks"][b] = {**interval(m(list(rg)).mean(axis=0)), "sign_flip": sign_flip(m(list(rg)).sum(axis=0)),
                          "flips": flips([r for r in rows if r["deal"] in rg])}
    for k in COPIES:
        v = np.array([diff.get((k, d), 0) for d in deals], dtype=float)
        W["copies"][str(k)] = {**interval(v), "sign_flip": sign_flip(v), "flips": flips([r for r in rows
                                                                                       if r["copy"] == k])}
    for kd in sorted({r["firing"] for r in rows}):
        sub = [r for r in rows if r["firing"] == kd]
        W["by_kind"][kd] = {"pairs": len(sub), **flips(sub)}
    fired = [r for r in rows if r["b1_stop"]]
    M = {"firings": len(fired), "looks": summary([r["b1_looks"] for r in fired]),
         "spend": sum(r["b1_spend"] for r in fired), "stops": dict(collections.Counter(r["b1_stop"] for r in fired)),
         "trades": sum(r["b1_trades"] for r in fired),
         "trades_per_copy": {str(k): sum(r["b1_trades"] for r in fired if r["copy"] == k) for k in COPIES},
         "trades_by_look": dict(collections.Counter(r["b1_trade_look"] for r in fired if r["b1_trade_look"])),
         "cash_at_boss_entry": {"control": summary([r["control_boss_cash"] for r in fired]),
                                "b1": summary([r["b1_boss_cash"] for r in fired])},
         "bought": dict(collections.Counter(r["b1_bought"] for r in fired if r["b1_bought"])),
         "sold": dict(collections.Counter(r["b1_sold"] for r in fired if r["b1_sold"]))}
    return {"wins": W, "mechanism": M}


def mismatches(mine, theirs, path="") -> list[str]:
    """Every leaf of `mine` against the same path in `theirs` (numbers to TOL)."""
    if isinstance(mine, dict):
        if not isinstance(theirs, dict):
            return [f"{path}: not a mapping in the readout"]
        return [x for k, v in mine.items() for x in mismatches(v, theirs.get(k), f"{path}.{k}")]
    if isinstance(mine, (int, float)) and isinstance(theirs, (int, float)) and not isinstance(mine, bool):
        return [] if abs(mine - theirs) <= TOL else [f"{path}: record {mine} vs readout {theirs}"]
    return [] if mine == theirs else [f"{path}: record {mine!r} vs readout {theirs!r}"]


def read_rows(path: Path) -> list[dict]:
    num = set(FIELDS) - {"kind", "firing", "boss_key", "b1_trade_look", "b1_sold", "b1_bought", "b1_stop"}
    with open(path, newline="") as f:
        return [{k: (int(v) if k in num and v != "" else v) for k, v in r.items()} for r in csv.DictReader(f)]


def cmd_check(a) -> int:
    rows = read_rows(Path(a.data_out) / "pairs.csv")
    R = json.loads(READOUT.read_text())
    mine = measures(rows)
    theirs = R["measures"]
    # Mechanism counters the readout keeps beyond these (scorer_failure) are not in the pair rows.
    bad = mismatches(mine, theirs, "measures")
    listed = {(int(k.split("_s")[1][0]), int(d)) for k, d in (ln.split() for ln in LIST.read_text().splitlines())}
    if {(r["copy"], r["deal"]) for r in rows} != listed or len(rows) != len(listed):
        bad.append("the record's pairs are not exactly stage1_list.txt")
    P, F = mine["wins"]["P"], mine["wins"]["flips"]
    print(f"check: {len(rows)} pairs; P1 {P['P']:+.6f} [{P['lower']:+.6f}, {P['upper']:+.6f}] over {P['n']} deals; "
          f"flips {F}; trades {mine['mechanism']['trades']} {mine['mechanism']['trades_per_copy']}; "
          f"stops {mine['mechanism']['stops']}")
    print("\n".join(bad) if bad else "check: PASS (every recomputed number equals stage1_readout.json, tolerance 1e-9)")
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("check")
    c.add_argument("--data-out", default=str(DATA))
    a = ap.parse_args(argv)
    return cmd_check(a)


if __name__ == "__main__":
    sys.exit(main())
