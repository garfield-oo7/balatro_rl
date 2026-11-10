"""shop01c, the primary rule (notes/decisions/shop01c_preregistration.md): the sell rule's effect on the trained heads.
Per seed K, ARM_sK own shop minus shop01b_sK own shop (the same weights without the rule), paired per panel seed, from
data/jackdaw_42404f6/per_seed.csv (greedy rows); mean and 95% CI 1.96 sd (ddof 1) / sqrt(300). Copies-mean: the
per-panel-seed mean of the three differences, with its CI.
  HELPS               all three seeds present and the copies-mean CI entirely above 0
  HURTS               the copies-mean CI entirely below 0 (over the seeds present)
  NO MEASURED READING otherwise
A pair with either copy absent (stopped by its own gate, or not run) is left out and named; a partial or mismatched
panel (rows present but not the same 300 seeds) still fails. No pairs: NO MEASURED READING.
The primary arm is shop01c (mass rule); --arm shop01c3 (SellJoker logits + ln 3) prints the same statistic for the
secondary arm. Beside it: games changed (row differs from shop01b's), wins per copy paired with shop01b's (new, lost).
Usage: .balatro/bin/python logs/shop01c_primary.py [--arm shop01c3] [--out data/shop01c/primary.txt]"""
import argparse
import collections
import csv
import math
from pathlib import Path

import numpy as np


def ci(x):
    return float(x.mean()), 1.96 * float(x.std(ddof=1)) / math.sqrt(len(x))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--arm", default="shop01c")
    p.add_argument("--base", default="shop01b")
    p.add_argument("--suffix", default="", help="checkpoint suffix of the arm's agents, e.g. @2M (shop02 extension); default none")
    p.add_argument("--out", default=None)
    p.add_argument("--data", default="data/jackdaw_42404f6/per_seed.csv")
    p.add_argument("--panel-offset", type=int, default=100_000, help="the panel's first deal; rows must be exactly "
                   "deals offset..offset+299, one each (shop05 plan 4b, Sol plan r1.4)")
    a = p.parse_args()
    r = collections.defaultdict(dict)
    dup = collections.Counter()
    for row in csv.DictReader(open(a.data)):
        if row["mode"] == "greedy":
            if int(row["seed"]) in r[row["agent"]]:
                dup[row["agent"]] += 1
            r[row["agent"]][int(row["seed"])] = float(row["blinds"])
    panel = list(range(a.panel_offset, a.panel_offset + 300))
    lines, diffs = [f"{a.arm}_sK{a.suffix} own shop minus {a.base}_sK own shop, paired per panel seed (greedy rows, {a.data})"], []
    for k in (1, 2, 3):
        own, base = f"{a.arm}_s{k}{a.suffix}", f"{a.base}_s{k}"
        missing = [n for n in (own, base) if n not in r]
        if missing:     # a copy stopped by its own gate (either side): that pair is absent, reported, never a pass
            lines.append(f"seed {k}: no {' / '.join(missing)} row (stopped or not run); pair left out")
            continue
        seeds = sorted(r[base])
        assert sorted(r[own]) == seeds and len(seeds) == 300, "rows must cover the same 300 panel seeds"
        for n in (own, base):           # input validation (shop05): one row per deal, exactly the panel's deals
            assert not dup[n], f"{n}: {dup[n]} duplicate deal rows in {a.data}"
            assert sorted(r[n]) == panel, f"{n}: rows are not exactly deals {panel[0]}..{panel[-1]}"
        x, y = np.array([r[own][s] for s in seeds]), np.array([r[base][s] for s in seeds])
        d = x - y
        diffs.append(d)
        m, h = ci(d)
        won_own, won_base = {s for s in seeds if r[own][s] >= 24}, {s for s in seeds if r[base][s] >= 24}
        lines.append(f"seed {k}: {x.mean():.2f} vs {y.mean():.2f}; d {m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f}); "
                     f"better {int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())}; sd {d.std(ddof=1):.2f}")
        lines.append(f"   wins: {own} {sorted(won_own)}; {base} {sorted(won_base)}; new {sorted(won_own - won_base)}; "
                     f"lost {sorted(won_base - won_own)}")
    if diffs:
        m, h = ci(np.mean(diffs, 0))
        lines.append(f"copies-mean over {len(diffs)} seeds: {m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f})")
        if len(diffs) == 3 and m - h > 0:
            verdict = "HELPS"
        elif m + h < 0:
            verdict = "HURTS"
        else:
            verdict = "NO MEASURED READING" + ("" if len(diffs) == 3 else " (fewer than three seeds)")
    else:
        verdict = "NO MEASURED READING (no rows)"
    lines.append(f"VERDICT ({a.arm} vs {a.base}): {verdict}")
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
