"""SB3 log tables of v3.1 and A2 -> one CSV row per logged update, and a step-matched summary.

Usage: python parse_logs.py OUT_DIR
Reads jobs/v31/run/logs/v3_1_s{K}.*.log and jobs/v3a2/run/logs/v3_0_short_s{K}.*.log (read-only), in launch order;
a resumed launch's rows replace any earlier rows at or after its first total_timesteps.
Note: SB3 prints the train/ values of the update that ran after the previous rollout, so the train/ row at
total_timesteps T describes the update on the rollout that ended at T - 8192.
"""
import csv
import glob
import os
import re
import sys

import numpy as np

JOBS = os.path.expanduser("~/personal_projects/balatro_rl/jobs")
RUNS = {"v31": f"{JOBS}/v31/run/logs/v3_1_s{{k}}.*.log", "a2": f"{JOBS}/v3a2/run/logs/v3_0_short_s{{k}}.*.log"}
COLS = ["train/approx_kl", "train/clip_fraction", "train/entropy_loss", "train/policy_gradient_loss", "train/value_loss",
        "train/explained_variance", "train/loss", "train/learning_rate", "balatro/mean_rounds_beaten",
        "run/agent_steps", "balatro/win_rate", "menu/w_low", "menu/w_high", "menu/w_hidden", "menu/w_discard_p",
        "menu/w_discard_ratio", "actions/PlayHand", "actions/Discard", "actions/BuyCard", "actions/SkipBlind"]
ROW = re.compile(r"^\|\s*(\S[^|]*?)\s*\|\s*([^|]*?)\s*\|$")


def blocks(path):
    cur, sect = {}, ""
    for line in open(path, errors="replace"):
        m = ROW.match(line.rstrip("\n"))
        if not m:
            if cur:
                yield cur
            cur, sect = {}, ""
            continue
        k, v = m.group(1), m.group(2)
        if k.endswith("/") and v == "":
            sect = k
        else:
            try:
                cur[sect + k] = float(v)
            except ValueError:
                pass
    if cur:
        yield cur


def series(run, k):
    files = sorted(glob.glob(RUNS[run].format(k=k)), key=lambda p: re.search(r"\.(\d{4}_\d{6})\.", p).group(1))
    rows = {}
    for f in files:
        got = [b for b in blocks(f) if "time/total_timesteps" in b]
        if not got:
            continue
        t0 = got[0]["time/total_timesteps"]
        rows = {t: r for t, r in rows.items() if t < t0}
        for b in got:
            rows[b["time/total_timesteps"]] = b
    return [rows[t] for t in sorted(rows)]


def near(rows, t, w=3):
    """Mean of each column over the w updates nearest step t (None past the end)."""
    ts = np.array([r["time/total_timesteps"] for r in rows])
    if len(ts) == 0 or t > ts[-1] + 8192:
        return None
    idx = np.argsort(np.abs(ts - t))[:w]
    return {c: float(np.mean([rows[i].get(c, np.nan) for i in idx])) for c in COLS}


def main(out):
    os.makedirs(out, exist_ok=True)
    allrows = {}
    for run in RUNS:
        for k in (1, 2, 3):
            rows = series(run, k)
            allrows[(run, k)] = rows
            with open(f"{out}/log_{run}_s{k}.csv", "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["total_timesteps"] + COLS)
                for r in rows:
                    w.writerow([int(r["time/total_timesteps"])] + [r.get(c, "") for c in COLS])
    marks = [50_000, 100_000, 180_000, 250_000, 500_000, 1_000_000]
    with open(f"{out}/log_summary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "seed", "step"] + COLS)
        for (run, k), rows in allrows.items():
            for t in marks:
                v = near(rows, t)
                if v:
                    w.writerow([run, k, t] + [f"{v[c]:.5g}" for c in COLS])
    # window means over the steps both runs have, per copy: ratio of v31 to a2
    tmax = min(allrows[("v31", k)][-1]["time/total_timesteps"] for k in (1, 2, 3))
    print(f"v31 reached (min over copies) {int(tmax)} steps")
    for lo, hi in [(0, 100_000), (100_000, 250_000), (250_000, 500_000), (500_000, 1_000_000)]:
        if lo >= tmax:
            break
        hi = min(hi, tmax)
        line = [f"{lo//1000}-{int(hi)//1000}k"]
        for c in ["train/approx_kl", "train/clip_fraction", "train/entropy_loss", "train/policy_gradient_loss",
                  "train/value_loss", "train/explained_variance", "balatro/mean_rounds_beaten", "run/agent_steps"]:
            vals = {}
            for run in RUNS:
                per = [np.mean([r[c] for r in allrows[(run, k)] if lo < r["time/total_timesteps"] <= hi and c in r])
                       for k in (1, 2, 3)]
                vals[run] = per
            line.append(f"{c.split('/')[1]}: v31 " + "/".join(f"{x:.3g}" for x in vals["v31"]) +
                        " | a2 " + "/".join(f"{x:.3g}" for x in vals["a2"]))
        print("\n  ".join(line))


if __name__ == "__main__":
    main(sys.argv[1])


def lag_table(out):
    """Step lag: for v3.1's 3-copy mean of blinds beaten (mean_rounds_beaten, 50k window) at each grid step, the first
    step where A2's 3-copy mean reached the same value. Also the 3-copy mean approx_kl at each grid step."""
    def curve(run, col, w=49_152):
        per = []
        for k in (1, 2, 3):
            rows = [r for r in series(run, k) if col in r]
            ts = np.array([r["time/total_timesteps"] for r in rows])
            vs = np.array([r[col] for r in rows])
            per.append((ts, vs))
        grid = np.arange(50_000, 2_000_001, 50_000)
        out = []
        for g in grid:
            vals = [vs[(ts > g - w) & (ts <= g)].mean() for ts, vs in per if ((ts > g - w) & (ts <= g)).any()]
            out.append(np.mean(vals) if len(vals) == 3 else np.nan)
        return grid, np.array(out)
    g, v31 = curve("v31", "balatro/mean_rounds_beaten")
    _, a2 = curve("a2", "balatro/mean_rounds_beaten")
    _, k31 = curve("v31", "train/approx_kl")
    _, ka2 = curve("a2", "train/approx_kl")
    with open(f"{out}/lag.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["step", "v31_blinds", "a2_blinds", "a2_step_at_v31_level", "v31_approx_kl", "a2_approx_kl"])
        for i, s in enumerate(g):
            if np.isnan(v31[i]) and np.isnan(a2[i]):
                continue
            hit = np.nonzero(a2 >= v31[i])[0] if not np.isnan(v31[i]) else []
            w.writerow([int(s), f"{v31[i]:.3f}", f"{a2[i]:.3f}", int(g[hit[0]]) if len(hit) else "",
                        f"{k31[i]:.4f}", f"{ka2[i]:.4f}"])


if __name__ == "__main__" and len(sys.argv) > 2 and sys.argv[2] == "--lag":
    lag_table(sys.argv[1])
