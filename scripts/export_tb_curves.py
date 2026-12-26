"""Export TensorBoard scalars from runs/<name>/tb into data/training_curves.csv.

Rows for the named runs are replaced (so re-running after a longer run is safe); rows for
other runs are kept. Metric names follow the existing CSV (mean_blinds_beaten is jackdaw's
balatro/mean_rounds_beaten, which RunWrapper fills with honest blinds-beaten counts).

Usage:
    .balatro/bin/python scripts/export_tb_curves.py run03 run02_s1 run02_s2 run02_s3
"""
from __future__ import annotations

import csv
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import TextIO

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
    from tensorboard.backend.event_processing.event_accumulator import EventAccumulator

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


FIELDS = ["run", "step", "metric", "value"]
# Leave only CSV punctuation so each simple record must reduce to three commas and CRLF.
PUNCTUATION = {i: None for i in range(128) if chr(i) not in ',"\r\n'}


def _copy_blocks(source: TextIO, dest: TextIO, runs: list[str]) -> int | None:
    """Copy complete unquoted records. Return None to restart with the CSV parser."""
    if not runs or any(c in run for run in runs for c in ',"\r\n'):
        return None
    limit = min(128 * 1024, csv.field_size_limit())
    if limit <= 0 or source.readline(limit) != ",".join(FIELDS) + "\r\n":
        return None
    target = re.compile("\n(?:" + "|".join(map(re.escape, runs)) + "),[^\n]*")
    kept = 0
    tail = ""
    while chunk := source.read(limit - len(tail)):
        block, newline, tail = (tail + chunk).rpartition("\n")
        if not newline:
            return None
        block += newline
        # Count adjacent CRLF pairs before translation can turn "\ry\n" into "\r\n".
        rows = block.count("\r\n")
        if not block.isascii() or block.translate(PUNCTUATION) != ",,,\r\n" * rows:
            return None
        # Prefix the first row too, so matches only start at record boundaries.
        filtered, removed = target.subn("", "\n" + block)
        dest.write(filtered[1:])
        kept += rows - removed
    return None if tail else kept


def _write_curves(source: TextIO, dest: TextIO, runs: list[str], new: list[dict]) -> int:
    writer = csv.DictWriter(dest, fieldnames=FIELDS)
    writer.writeheader()
    kept = _copy_blocks(source, dest, runs)
    if kept is None:
        source.seek(0)
        dest.seek(0)
        dest.truncate()
        writer.writeheader()
        kept = 0
        for row in csv.DictReader(source):
            if row["run"] not in runs:
                writer.writerow(row)
                kept += 1
    writer.writerows(new)
    return kept


def main(runs: list[str]) -> None:
    # Follow symlinks like an in-place writer. Check write access without truncating.
    target = OUT.resolve()
    with open(target, "r+", newline="") as source:
        new = [row for run in runs for row in export(run)]
        tmp = tempfile.NamedTemporaryFile("w", newline="", dir=target.parent, delete=False)
        try:
            with tmp:
                kept = _write_curves(source, tmp, runs, new)
            info = target.lstat()
            if OUT.resolve() != target or not os.path.samestat(info, os.fstat(source.fileno())):
                raise OSError(f"output changed during export: {OUT}")
            if info.st_nlink > 1:
                raise PermissionError(f"atomic replacement would split hard links: {OUT}")
            if not info.st_mode & 0o222:
                raise PermissionError(f"read-only output: {OUT}")
            os.chmod(tmp.name, info.st_mode & 0o777)
            os.replace(tmp.name, target)
        except BaseException:
            Path(tmp.name).unlink(missing_ok=True)
            raise
    print(f"wrote {OUT}: {kept} kept rows + {len(new)} new rows for {', '.join(runs)}")


if __name__ == "__main__":
    main(sys.argv[1:] or ["run03"])
