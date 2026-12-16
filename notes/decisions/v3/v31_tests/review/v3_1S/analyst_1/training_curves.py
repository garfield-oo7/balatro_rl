"""Training-log curves 0-5M for A2, v3.1, arm L and arm S, per copy, in 0.5M bins. Read-only.

Usage: python training_curves.py OUT_DIR   (writes training_bins.csv, prints the gate window and noise checks)
Logs parsed with notes/decisions/v3/v31/kl_analysis/parse_logs.series, as gate_5m.py does. Every logged value is a
rollout-end reading: balatro/* and actions/* are means over the last 200 finished training episodes (sampled play),
train/* describe the update after the previous rollout.
"""
import csv
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[7]
sys.path.insert(0, str(REPO / "notes/decisions/v3/v31/kl_analysis"))
import parse_logs  # noqa: E402

JOBS = Path.home() / "personal_projects/balatro_rl/jobs"
parse_logs.RUNS.update({"A2": str(JOBS / "v3a2/run/logs/v3_0_short_s{k}.*.log"),
                        "v3.1": str(JOBS / "v31/run/logs/v3_1_s{k}.*.log"),
                        "L": str(JOBS / "v31t/run/logs/v3_1L_s{k}.*.log"),
                        "S": str(JOBS / "v31t/run/logs/v3_1S_s{k}.*.log")})
RECIPES = ("A2", "v3.1", "L", "S")
COLS = ("balatro/mean_ante_reached", "balatro/mean_rounds_beaten", "train/approx_kl", "train/clip_fraction",
        "train/entropy_loss", "train/explained_variance", "actions/SellJoker", "actions/SkipBlind", "actions/Reroll",
        "actions/BuyCard", "actions/OpenBooster", "run/agent_steps")
EDGES = np.arange(0, 5_000_001, 500_000)


def main(out):
    out = Path(out)
    series = {(r, k): parse_logs.series(r, k) for r in RECIPES for k in (1, 2, 3)}
    rows = []
    for (r, k), s in series.items():
        ts = np.array([x["time/total_timesteps"] for x in s])
        for lo, hi in zip(EDGES[:-1], EDGES[1:]):
            sel = np.flatnonzero((ts > lo) & (ts <= hi))
            rows.append([r, k, hi] + [float(np.nanmean([s[i].get(c, np.nan) for i in sel])) for c in COLS] + [len(sel)])
    with open(out / "training_bins.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["recipe", "copy", "bin_end"] + [c.split("/")[1] for c in COLS] + ["updates"])
        w.writerows(rows)

    def get(r, k, end, col):
        i = COLS.index(col)
        return next(x[3 + i] for x in rows if x[0] == r and x[1] == k and x[2] == end)

    print("## Bar 1 recomputed: mean ante reached over (4.5M, 5.0M], per copy, plus noise checks")
    print("| Recipe | copy | updates | ante (4.5-5.0M) | ante (4.0-4.5M) | half-window means (4.5-4.75 / 4.75-5.0) | "
          "SE from every 2nd reading | approx_kl | clip fraction | entropy loss |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for r in RECIPES:
        for k in (1, 2, 3):
            s = series[(r, k)]
            ts = np.array([x["time/total_timesteps"] for x in s])
            a = np.array([x.get("balatro/mean_ante_reached", np.nan) for x in s])
            sel = (ts > 4_500_000) & (ts <= 5_000_000)
            h1 = a[(ts > 4_500_000) & (ts <= 4_750_000)].mean()
            h2 = a[(ts > 4_750_000) & (ts <= 5_000_000)].mean()
            every2 = a[sel][::2]
            print(f"| {r} | s{k} | {sel.sum()} | {a[sel].mean():.3f} | {get(r, k, 4_500_000, 'balatro/mean_ante_reached'):.3f} "
                  f"| {h1:.2f} / {h2:.2f} | {every2.std(ddof=1) / np.sqrt(len(every2)):.3f} | "
                  f"{get(r, k, 5_000_000, 'train/approx_kl'):.4f} | {get(r, k, 5_000_000, 'train/clip_fraction'):.3f} | "
                  f"{get(r, k, 5_000_000, 'train/entropy_loss'):.2f} |")
        antes = [get(r, k, 5_000_000, "balatro/mean_ante_reached") for k in (1, 2, 3)]
        print(f"| {r} | mean ± sd | | {np.mean(antes):.3f} ± {np.std(antes, ddof=1):.3f} | copies >= 3.65: "
              f"{sum(a >= 3.65 for a in antes)} | | | | | |")

    print("\n## Training ante curve, mean of 3 copies (per-copy range), 0.5M bins")
    print("| bin end | " + " | ".join(RECIPES) + " |")
    print("|---|" + "---|" * len(RECIPES))
    for end in EDGES[1:]:
        cells = []
        for r in RECIPES:
            v = [get(r, k, end, "balatro/mean_ante_reached") for k in (1, 2, 3)]
            cells.append(f"{np.mean(v):.2f} ({min(v):.2f}-{max(v):.2f})")
        print(f"| {end / 1e6:.1f}M | " + " | ".join(cells) + " |")

    for col, fmt in (("train/approx_kl", ".4f"), ("train/clip_fraction", ".3f"), ("actions/SkipBlind", ".4f"),
                     ("actions/SellJoker", ".4f"), ("actions/Reroll", ".4f"), ("actions/BuyCard", ".4f")):
        print(f"\n## {col}, per copy s1 / s2 / s3, 1M bins (training, sampled play)")
        print("| bin end | " + " | ".join(RECIPES) + " |")
        print("|---|" + "---|" * len(RECIPES))
        for end in (1_000_000, 2_000_000, 3_000_000, 4_000_000, 5_000_000):
            cells = []
            for r in RECIPES:
                v = [np.mean([get(r, k, e, col) for e in (end - 500_000, end)]) for k in (1, 2, 3)]
                cells.append(" / ".join(f"{x:{fmt}}" for x in v))
            print(f"| {end / 1e6:.0f}M | " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main(sys.argv[1])
