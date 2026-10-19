"""Export TensorBoard scalars from runs/<name>/tb into data/training_curves.csv.

Rows for the named runs are replaced (so re-running after a longer run is safe); rows for
other runs are kept. Metric names follow the existing CSV (mean_blinds_beaten is jackdaw's
balatro/mean_rounds_beaten, which RunWrapper fills with honest blinds-beaten counts).

Usage:
    .balatro/bin/python scripts/export_tb_curves.py run03 run02_s1 run02_s2 run02_s3
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "training_curves.csv"
METRICS = {
    "balatro/mean_rounds_beaten": "mean_blinds_beaten",
    "balatro/mean_ante_reached": "mean_ante_reached",
    "balatro/max_ante_reached": "max_ante_reached",
    "train/entropy_loss": "entropy_loss",
    "train/explained_variance": "explained_variance",
    "train/approx_kl": "approx_kl",
    "train/clip_fraction": "clip_fraction",
    "time/fps": "fps",
}
# exported when the run logged them (run08 on: shop in the loop, loophole and stall readouts)
OPTIONAL = {
    "train/value_loss": "value_loss",
    "balatro/dead_ends": "dead_ends",
    "balatro/win_rate": "win_rate",
    "shop/visits": "shop_visits",
    "shop/fallbacks": "shop_fallbacks",
    "run/skips": "skips",
    "run/blind_choices": "blind_choices",
    "run/sells": "sells",
    "time/steps_per_second_window": "steps_per_second_window",
    "balatro/truncations": "truncations",
    "menu/w": "menu_w",                      # scored-menu head weights (entries 20, 22; audit follow-up: they never converged)
    "menu/w_low": "menu_w_low",
    "menu/w_high": "menu_w_high",
    "menu/w_hidden": "menu_w_hidden",
    "menu/w_discard_p": "menu_w_discard_p",     # run10's discard menu
    "menu/w_discard_ratio": "menu_w_discard_ratio",
    **{f"actions/{k}": f"share_{k}" for k in ("PlayHand", "Discard", "SelectBlind", "SkipBlind", "CashOut", "Reroll", "NextRound", "SkipPack",
                                              "BuyCard", "SellJoker", "SellConsumable", "UseConsumable", "RedeemVoucher", "OpenBooster", "PickPackCard")},
}


def export(run: str) -> list[dict]:
    tb_dirs = sorted((ROOT / "runs" / run / "tb").glob("ppo_*"))
    if not tb_dirs:
        raise SystemExit(f"no TensorBoard log under runs/{run}/tb")
    ea = EventAccumulator(str(tb_dirs[-1]), size_guidance={"scalars": 0})
    ea.Reload()
    rows = []
    have = set(ea.Tags()["scalars"])
    for tag, name in {**METRICS, **{t: n for t, n in OPTIONAL.items() if t in have}}.items():
        by_step = {}  # after a resume the overlap is logged twice; the later event file wins
        for ev in sorted(ea.Scalars(tag), key=lambda e: e.wall_time):
            by_step[ev.step] = round(float(ev.value), 4)
        rows += [{"run": run, "step": st, "metric": name, "value": v} for st, v in sorted(by_step.items())]
    return rows


def main(runs: list[str]) -> None:
    with open(OUT, newline="") as f:
        kept = [r for r in csv.DictReader(f) if r["run"] not in runs]
    new = [row for run in runs for row in export(run)]
    with open(OUT, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["run", "step", "metric", "value"])
        w.writeheader()
        w.writerows(kept + new)
    print(f"wrote {OUT}: {len(kept)} kept rows + {len(new)} new rows for {', '.join(runs)}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["run03"])
