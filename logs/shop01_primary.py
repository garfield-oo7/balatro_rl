"""shop01 stage 2, the primary rule (notes/decisions/shop01_preregistration.md): shop01_sK's own shop minus ft01_sK@1M + C,
paired per panel seed, from data/jackdaw_42404f6/per_seed.csv (greedy rows); non-inferiority at -1.0 blinds:
  REACHES C           every recorded seed's mean above -1.0, all three seeds present, and the copies-mean CI (per-panel-seed
                      mean of the three differences) entirely above -1.0
  FAILS               the copies-mean CI entirely below -1.0
  NO MEASURED READING otherwise (a stopped seed counts as not above -1.0)
Beside it, the wins readout: panel seeds won per copy, paired with the same copy's + C row (new, lost), and the
hand-play identity count (shop01_sK + C vs ft01_sK@1M + C, game for game).
--run shop01b (shop01b pre-registration) applies the same rule to shop01b_sK; the default, shop01, prints what it did.
Usage: .balatro/bin/python logs/shop01_primary.py [--run shop01b] [--out data/shop01/primary.txt]"""
import argparse
import collections
import csv
import math
from pathlib import Path

import numpy as np

BAR = -1.0
ALWAYS_WON = (100079, 100279)          # won by every C arm with every hand player (15 of 15 each; facts section 13)


def ci(x):
    return float(x.mean()), 1.96 * float(x.std(ddof=1)) / math.sqrt(len(x))


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", default=None)
    p.add_argument("--run", default="shop01")
    p.add_argument("--data", default="data/jackdaw_42404f6/per_seed.csv")
    a = p.parse_args()
    r = collections.defaultdict(dict)
    for row in csv.DictReader(open(a.data)):
        if row["mode"] == "greedy":
            r[row["agent"]][int(row["seed"])] = float(row["blinds"])
    lines, diffs, means = [], [], []
    for k in (1, 2, 3):
        own, base = f"{a.run}_s{k}", f"ft01_s{k}@1M+shopC"
        if own not in r:
            lines.append(f"seed {k}: no {own} row (stopped or not run): counts as not above {BAR}")
            means.append(-math.inf)
            continue
        seeds = sorted(r[base])
        assert sorted(r[own]) == seeds and len(seeds) == 300, "rows must cover the same 300 panel seeds"
        x, y = np.array([r[own][s] for s in seeds]), np.array([r[base][s] for s in seeds])
        d = x - y
        diffs.append(d)
        m, h = ci(d)
        means.append(m)
        won_own, won_c = {s for s in seeds if r[own][s] >= 24}, {s for s in seeds if r[base][s] >= 24}
        lines.append(f"seed {k}: own shop {x.mean():.2f} vs + C {y.mean():.2f}; d {m:+.2f} +/- {h:.2f} (CI {m - h:+.2f} to {m + h:+.2f}); "
                     f"better {int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())}")
        lines.append(f"   wins: own {sorted(won_own)}; + C {sorted(won_c)}; new {sorted(won_own - won_c)}; lost {sorted(won_c - won_own)}; "
                     f"always-won seeds kept {[s for s in ALWAYS_WON if s in won_own]}")
        cplus = f"{a.run}_s{k}+shopC"
        if cplus in r:
            same = sum(r[cplus].get(s) == r[base][s] for s in seeds)
            lines.append(f"   hand-play identity (blinds): {cplus} equals {base} on {same} of {len(seeds)} games")
    if len(diffs) == 3:
        m, h = ci(np.mean(diffs, 0))
        lines.append(f"copies-mean: {m:+.2f} +/- {h:.2f} (CI {m - h:+.2f} to {m + h:+.2f})")
        if all(x > BAR for x in means) and m - h > BAR:
            verdict = "REACHES C"
        elif m + h < BAR:
            verdict = "FAILS"
        else:
            verdict = "NO MEASURED READING"
    else:
        verdict = "NO MEASURED READING (fewer than three seeds)"
        if diffs:
            m, h = ci(np.mean(diffs, 0))
            if m + h < BAR:
                verdict = "FAILS"
    lines.append(f"VERDICT (non-inferiority at {BAR}): {verdict}")
    text = "\n".join(lines)
    print(text)
    if a.out:
        Path(a.out).parent.mkdir(parents=True, exist_ok=True)
        Path(a.out).write_text(text + "\n")


if __name__ == "__main__":
    main()
