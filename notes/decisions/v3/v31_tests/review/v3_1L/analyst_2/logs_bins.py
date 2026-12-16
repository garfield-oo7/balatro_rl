"""Independent parse of the SB3 log tables of arm L, A2 and v3.1 (read-only on jobs/).

Usage: logs_bins.py OUT_DIR
Writes OUT_DIR/log_bins.csv: per recipe, copy and 0.5M bin (lo, hi], the mean of each metric over the logged updates
in the bin. Resumed launches: files are read in launch-timestamp order and a later launch's rows replace every row at
or after its first total_timesteps (written here from scratch, then checked against kl_analysis/parse_logs.series).
Also prints the gate window (4.5M, 5.0M] with two noise estimates per copy:
  se_nonoverlap: sd of every other row (each row is a 200-episode mean, about 106 episodes per rollout, so neighbours
                 overlap about half) / sqrt(n)
  half windows:  the means over (4.5M, 4.75M] and (4.75M, 5.0M]
"""
import csv
import glob
import re
import sys

import numpy as np

JOBS = "/Users/garfield007/personal_projects/balatro_rl/jobs"
RECIPES = {"L": f"{JOBS}/v31t/run/logs/v3_1L_s{{k}}.*.log", "A2": f"{JOBS}/v3a2/run/logs/v3_0_short_s{{k}}.*.log",
           "v31": f"{JOBS}/v31/run/logs/v3_1_s{{k}}.*.log"}
METRICS = ["balatro/mean_ante_reached", "balatro/mean_rounds_beaten", "balatro/win_rate", "train/approx_kl",
           "train/clip_fraction", "train/entropy_loss", "train/explained_variance", "train/value_loss",
           "actions/SkipBlind", "actions/SellJoker", "actions/BuyCard", "actions/Reroll", "run/agent_steps"]
LINE = re.compile(r"^\|\s+(\S+)\s+\|\s+(\S*)\s+\|$")
HEAD = re.compile(r"^\|\s+(\S+/)\s+\|\s+\|$")


def tables(path):
    cur, sect = {}, ""
    for raw in open(path, errors="replace"):
        s = raw.rstrip("\n")
        h = HEAD.match(s)
        if h:
            sect = h.group(1)
            continue
        m = LINE.match(s)
        if m:
            try:
                cur[sect + m.group(1)] = float(m.group(2))
            except ValueError:
                pass
            continue
        if cur:
            yield cur
            cur, sect = {}, ""
    if cur:
        yield cur


def rows_of(pattern):
    files = sorted(glob.glob(pattern), key=lambda p: re.search(r"\.(\d{4}_\d{6})\.n\d+\.log$", p).group(1))
    out = {}
    for f in files:
        got = [t for t in tables(f) if "time/total_timesteps" in t]
        if not got:
            continue
        first = got[0]["time/total_timesteps"]
        out = {k: v for k, v in out.items() if k < first}
        out.update({t["time/total_timesteps"]: t for t in got})
    return [out[k] for k in sorted(out)], files


def wmean(rows, lo, hi, m):
    v = [r[m] for r in rows if lo < r["time/total_timesteps"] <= hi and m in r]
    return (float(np.mean(v)), len(v)) if v else (float("nan"), 0)


def main(out):
    allrows = {}
    with open(f"{out}/log_bins.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["recipe", "copy", "lo", "hi", "updates"] + METRICS)
        for name, pat in RECIPES.items():
            for k in (1, 2, 3):
                rows, files = rows_of(pat.format(k=k))
                allrows[(name, k)] = rows
                for b in range(10):
                    lo, hi = b * 500_000, (b + 1) * 500_000
                    vals = [wmean(rows, lo, hi, m) for m in METRICS]
                    w.writerow([name, k, lo, hi, vals[0][1]] + [f"{v[0]:.5g}" for v in vals])
    print("gate window (4.5M, 5.0M], ante; approx_kl; clip_fraction")
    for name in RECIPES:
        for k in (1, 2, 3):
            rows = allrows[(name, k)]
            sel = [r for r in rows if 4_500_000 < r["time/total_timesteps"] <= 5_000_000]
            a = np.array([r["balatro/mean_ante_reached"] for r in sel])
            se = np.std(a[::2], ddof=1) / np.sqrt(len(a[::2]))
            h1 = wmean(rows, 4_500_000, 4_750_000, "balatro/mean_ante_reached")[0]
            h2 = wmean(rows, 4_750_000, 5_000_000, "balatro/mean_ante_reached")[0]
            prev = wmean(rows, 4_000_000, 4_500_000, "balatro/mean_ante_reached")[0]
            kl = wmean(rows, 4_500_000, 5_000_000, "train/approx_kl")[0]
            cf = wmean(rows, 4_500_000, 5_000_000, "train/clip_fraction")[0]
            print(f"  {name:4} s{k}: ante {a.mean():.3f} (n={len(a)}, se_nonoverlap {se:.3f}, halves {h1:.3f}/{h2:.3f}, "
                  f"prev window {prev:.3f}, last row T={int(rows[-1]['time/total_timesteps'])})  "
                  f"approx_kl {kl:.4f}  clip {cf:.3f}")


if __name__ == "__main__":
    main(sys.argv[1])
