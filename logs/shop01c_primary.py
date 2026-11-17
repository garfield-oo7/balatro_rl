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
--base-suffix (shop08 plan section 4 P): the base agents' suffix, e.g. +shopAO, so ARM_sK{suffix} is paired against
BASE_sK{base-suffix}; default empty (every earlier command prints the same output). --label-ungated (shop08): the output
is an UNGATED STATISTIC (no evaluation validity or exposure gate; every pair present is used); the authoritative verdict
and interval come from scripts/shop08_check.py verdict.
Usage: .balatro/bin/python logs/shop01c_primary.py [--arm shop01c3] [--out data/shop01c/primary.txt]
       .balatro/bin/python logs/shop01c_primary.py --arm shop08r --suffix +shopAO --base shop08c --base-suffix +shopAO \
           --data data/jackdaw_0.2.3/per_seed.csv --label-ungated"""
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
    p.add_argument("--base-suffix", default="", help="suffix of the base agents, e.g. +shopAO (shop08); default none")
    p.add_argument("--label-ungated", action="store_true", help="shop08: label the output an ungated statistic, not a verdict")
    p.add_argument("--out", default=None)
    p.add_argument("--data", default="data/jackdaw_42404f6/per_seed.csv")
    p.add_argument("--panel-offset", type=int, default=100_000, help="the panel's first deal; rows must be exactly "
                   "deals offset..offset+299, one each (shop05 plan 4b, Sol plan r1.4)")
    a = p.parse_args()
    v2 = ["ov2" in f"{n}_s1{s}".split("+")[1:] for n, s in ((a.arm, a.suffix), (a.base, a.base_suffix))]
    if v2[0] != v2[1]:          # shop09 plan 5 (blast 1.6): no cross-version pair here; this reader reads no identity
        raise SystemExit(f"{a.arm}_sK{a.suffix} vs {a.base}_sK{a.base_suffix}: an obs v2 (+ov2) side against an obs v1 "
                         "side; the one pinned v2-vs-v1 comparison is scripts/shop09_check.py verdict")
    r = collections.defaultdict(dict)
    dup = collections.Counter()
    for row in csv.DictReader(open(a.data)):
        if row["mode"] == "greedy":
            if int(row["seed"]) in r[row["agent"]]:
                dup[row["agent"]] += 1
            r[row["agent"]][int(row["seed"])] = float(row["blinds"])
    panel = list(range(a.panel_offset, a.panel_offset + 300))
    lines, diffs = [f"{a.arm}_sK{a.suffix} own shop minus {a.base}_sK{a.base_suffix} own shop, paired per panel seed (greedy rows, {a.data})"], []
    for k in (1, 2, 3):
        own, base = f"{a.arm}_s{k}{a.suffix}", f"{a.base}_s{k}{a.base_suffix}"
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
    if a.label_ungated:         # shop08 plan 4 P: no V / E gate here; shop08_check.py verdict is authoritative
        lines.insert(0, "UNGATED STATISTIC (shop08 plan 4 P): no evaluation-validity or exposure gate, every pair present "
                        "is used; not the verdict, which (with its interval over the valid pairs only) comes from "
                        "scripts/shop08_check.py verdict")
        lines.append(f"UNGATED READING, not a verdict ({a.arm} vs {a.base}): {verdict}")
    else:
        lines.append(f"VERDICT ({a.arm} vs {a.base}): {verdict}")
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
