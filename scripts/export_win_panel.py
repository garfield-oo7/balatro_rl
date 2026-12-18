"""Win panel rows (shop04 pre-registration, secondary 5; owner round 5 Q5 = A): one row per game of the 3,000-deal win
panel (deals 400000-402999) in data/jackdaw_<installed jackdaw>/win_panel.csv (reevaluate.data_dir: the 0.2.3 rows
in data/jackdaw_0.2.3/, 1.3.0 rows in data/jackdaw_1.3.0/), separate from the 300-deal panel CSVs, plus each
copy's win rate with its Wilson 95% interval. Pooled counts across copies are descriptive only (the copies play the
same deals, so their games are not independent trials).

    export_win_panel.py DIR [DIR ...] [--data data/jackdaw_<installed jackdaw>/win_panel.csv] [--print-only]

DIR is a `rust_shop_panel.py --seeds 3000 --seed-offset 400000 --out DIR` folder: its `ckpt/<agent>_<arm>*.jsonl`
games are read (chunks merged). Every (agent, arm) found must hold exactly the 3,000 deals 400000-402999; rows already
in the CSV for the same (agent, arm) are replaced, other rows kept.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEALS = range(400_000, 403_000)
COLUMNS = ("agent", "arm", "seed", "blinds", "won")


def wilson(wins: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return 0.0, 0.0
    p = wins / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def read_dir(d: Path) -> dict[tuple[str, str], dict[int, dict]]:
    games: dict[tuple[str, str], dict[int, dict]] = defaultdict(dict)
    for f in sorted((d / "ckpt").glob("*.jsonl")):
        stem = re.sub(r"_part\d+of\d+$", "", f.name[:-len(".jsonl")])   # <agent>_<arm>[_partKofN]
        agent, _, arm = stem.rpartition("_")
        if not agent or not arm:
            raise SystemExit(f"{f}: not a rust_shop_panel checkpoint name")
        key = (agent, arm)
        for line in open(f):
            row = json.loads(line)["row"]
            games[key][int(row["seed"])] = {"blinds": int(row["blinds"]), "won": int(row["won"])}
    return games


def default_data() -> Path:
    """The win panel CSV of the installed jackdaw: a game on one engine version is no record of another."""
    sys.path.insert(0, str(ROOT / "scripts"))
    from reevaluate import data_dir
    return data_dir() / "win_panel.csv"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("dirs", nargs="+")
    p.add_argument("--data", default=str(default_data()))
    p.add_argument("--print-only", action="store_true")
    args = p.parse_args()
    new: dict[tuple[str, str], dict[int, dict]] = {}
    for d in args.dirs:
        for key, g in read_dir(Path(d)).items():
            if key in new:
                raise SystemExit(f"{key} found in two folders")
            if sorted(g) != list(DEALS):
                raise SystemExit(f"{key}: {len(g)} games, not exactly the deals 400000-402999")
            new[key] = g
    for (agent, arm), g in sorted(new.items()):
        w = sum(x["won"] for x in g.values())
        lo, hi = wilson(w, len(g))
        b = sum(x["blinds"] for x in g.values()) / len(g)
        print(f"{agent} arm {arm}: {w}/{len(g)} wins = {100 * w / len(g):.2f}% (Wilson 95% {100 * lo:.2f}-{100 * hi:.2f}%), "
              f"{b:.2f} blinds per game")
    if args.print_only:
        return
    path = Path(args.data)
    path.parent.mkdir(parents=True, exist_ok=True)   # data/jackdaw_1.3.0/ may not exist yet (checkpoint 3, Neon)
    keep = [r for r in csv.DictReader(open(path)) if (r["agent"], r["arm"]) not in new] if path.exists() else []
    rows = keep + [{"agent": a, "arm": arm, "seed": s, "blinds": x["blinds"], "won": x["won"]}
                   for (a, arm), g in sorted(new.items()) for s, x in sorted(g.items())]
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {path} ({len(rows)} rows)")


if __name__ == "__main__":
    sys.exit(main())
