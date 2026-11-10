"""shop04 entropy and critic curves vs shop03 (shop05 plan step 0; round 6 Q8a; facts F).

    python curves.py <tb_root> <out_dir>     # tb_root/<run>/tb/ppo_0/ copied from the Mac runs folder

Reads every event file under each run's tb/ppo_0 (shop04c_s2 has two: the crash, then the resume at 2,552,432); on a
step logged twice the later file (by wall time) wins, as scripts/export_tb_curves.export does. Writes curves.csv
(run, step, metric, value) and prints, per run and metric, the mean over five equal windows of the run's steps.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

RUNS = [f"{r}_s{k}" for r in ("shop03", "shop04c", "shop04s") for k in (1, 2, 3)]
TAGS = {"train/entropy_loss": "entropy_loss", "train/explained_variance": "explained_variance",
        "train/value_loss": "value_loss", "train/approx_kl": "approx_kl", "train/clip_fraction": "clip_fraction",
        "balatro/mean_rounds_beaten": "train_blinds"}


def read(run_dir: Path) -> dict[str, dict[int, float]]:
    out: dict[str, dict[int, float]] = {}
    events = []
    for f in sorted((run_dir / "tb" / "ppo_0").glob("events.out.tfevents.*")):
        ea = EventAccumulator(str(f), size_guidance={"scalars": 0})
        ea.Reload()
        for tag in TAGS:
            if tag in ea.Tags()["scalars"]:
                events += [(tag, e.wall_time, e.step, e.value) for e in ea.Scalars(tag)]
    for tag, _, step, v in sorted(events, key=lambda e: e[1]):
        out.setdefault(TAGS[tag], {})[step] = float(v)
    return out


def main() -> None:
    root, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    rows, summary = [], []
    for run in RUNS:
        data = read(root / run)
        for m, by_step in data.items():
            steps = sorted(by_step)
            rows += [(run, s, m, round(by_step[s], 6)) for s in steps]
            lo, hi = steps[0], steps[-1]
            win = [[by_step[s] for s in steps if lo + (hi - lo) * i / 5 <= s <= lo + (hi - lo) * (i + 1) / 5] for i in range(5)]
            summary.append((run, m, lo, hi, len(steps), [sum(w) / len(w) if w else float("nan") for w in win]))
    with open(out_dir / "curves.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["run", "step", "metric", "value"])
        w.writerows(rows)
    print("mean over five equal step windows of each run (first .. last)")
    for m in TAGS.values():
        print(f"\n{m}")
        for run, mm, lo, hi, n, means in summary:
            if mm == m:
                print(f"  {run:11s} steps {lo:>9,}-{hi:>9,} n={n:4d}  " + "  ".join(f"{x:8.4f}" for x in means))


if __name__ == "__main__":
    main()
