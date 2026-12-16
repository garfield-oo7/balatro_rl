"""Q1: step-matched SB3 log tables, v3.1 against A2, every 1M steps, per copy and 3-copy mean.

Usage: logs_table.py OUT_DIR   (reads the job logs read-only through kl_analysis/parse_logs.series)
Writes OUT_DIR/log_1m.csv (run, seed, bin_end, metric, value: mean over the logged updates in (bin_end - 1M, bin_end])
and OUT_DIR/separation.csv (per metric: the first bin where the 3 v3.1 copies and the 3 A2 copies stop overlapping and
stay apart for the next 2 bins, and the sign). The balatro/* and actions/* values are already means over the last 200
finished training episodes (train_ppo_baseline.stats_callback), so a bin mean is a mean of rolling means.
"""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "kl_analysis"))
from parse_logs import series  # noqa: E402

TRAIN = ["approx_kl", "clip_fraction", "entropy_loss", "explained_variance", "value_loss", "policy_gradient_loss",
         "learning_rate", "loss"]
GAME = ["balatro/win_rate", "balatro/mean_ante_reached", "balatro/mean_rounds_beaten", "run/agent_steps"]
ACTIONS = ["PlayHand", "Discard", "SelectBlind", "SkipBlind", "CashOut", "NextRound", "BuyCard", "SellJoker",
           "SellConsumable", "UseConsumable", "RedeemVoucher", "Reroll", "OpenBooster", "PickPackCard", "SkipPack"]
COLS = [f"train/{c}" for c in TRAIN] + GAME + [f"actions/{a}" for a in ACTIONS]
BINS = np.arange(1_000_000, 30_000_001, 1_000_000)


def main(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    vals = {}                                     # (run, seed, metric) -> array over BINS
    for run in ("v31", "a2"):
        for k in (1, 2, 3):
            rows = series(run, k)
            ts = np.array([r["time/total_timesteps"] for r in rows])
            for c in COLS + ["kl_over_lr2"]:
                if c == "kl_over_lr2":
                    v = np.array([r.get("train/approx_kl", np.nan) / r.get("train/learning_rate", np.nan) ** 2 for r in rows])
                else:
                    v = np.array([r.get(c, np.nan) for r in rows])
                vals[(run, k, c)] = np.array([np.nanmean(v[(ts > b - 1_000_000) & (ts <= b)])
                                              if ((ts > b - 1_000_000) & (ts <= b)).any() else np.nan for b in BINS])
    with open(out / "log_1m.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "seed", "bin_end", "metric", "value"])
        for (run, k, c), arr in vals.items():
            for b, x in zip(BINS, arr):
                w.writerow([run, k, int(b), c, f"{x:.6g}"])
    with open(out / "separation.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["metric", "first_bin_apart", "v31_vs_a2", "bins_apart_of_30"])
        for c in COLS + ["kl_over_lr2"]:
            v = np.stack([vals[("v31", k, c)] for k in (1, 2, 3)])
            a = np.stack([vals[("a2", k, c)] for k in (1, 2, 3)])
            hi = v.min(0) > a.max(0)
            lo = v.max(0) < a.min(0)
            apart = hi | lo
            first = ""
            for i in range(len(BINS) - 2):
                if apart[i] and apart[i + 1] and apart[i + 2] and (hi[i:i + 3].all() or lo[i:i + 3].all()):
                    first = (int(BINS[i]), "higher" if hi[i] else "lower")
                    break
            w.writerow([c, first[0] if first else "", first[1] if first else "", int(apart.sum())])


if __name__ == "__main__":
    main(Path(sys.argv[1]))
