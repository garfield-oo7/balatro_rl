"""Readers for the Stage 3 step 2 records (stage3/regen/shop_visits_py.py), shared by the step 4-7 tests.

Not a test module. Nothing here imports 42404f6: every 42404f6 answer is read from the recorded files.

- `games(tags)`: one `GameRecords` per recorded game file, in seed order.
- `GameRecords.decisions()`: the game's decision records in order, each with `nsnap` = the converted state with
  42404f6's own sort_ids restored (`native`), so card identity holds across decisions as it does in native Rust play
  (the converter renumbers sort_ids per state; `sids[i]` is the 42404f6 sort_id of snapshot sort_id i + 1).
- `GameRecords.valuation(token)`: the `valuations` record of a Valuation and the decision that created it (a Valuation
  is reused by the later decisions of its visit; its boards name it by `token`).
"""
from __future__ import annotations

import copy
import gzip
import json
import os
import sys
from pathlib import Path
from typing import Any, Iterator

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "notes" / "decisions" / "rust_port" / "stage0" / "upstream_0ca1802"))

import canon  # noqa: E402

DATA = Path(os.environ.get("JRU_S3DATA", "/tmp/jru"))
VISITS = DATA / "stage3_visits"
FIX = DATA / "stage3_fixtures"
STAGE1_TAGS = ("C", "D", "C3", "C3_inject", "run07_s1_C")
STAGE2_TAGS = ("C2", "C2s", "D2", "E2")
HAND_TYPES = ["High Card", "Pair", "Two Pair", "Three of a Kind", "Straight", "Flush", "Full House", "Four of a Kind",
              "Straight Flush", "Five of a Kind", "Flush House", "Flush Five"]       # 42404f6 hand_features.HAND_TYPES


def lines(p: Path) -> Iterator[dict[str, Any]]:
    with gzip.open(p, "rt") as f:
        for ln in f:
            yield json.loads(ln)


def have_visits(tags=STAGE1_TAGS) -> bool:
    return all((VISITS / t).is_dir() and any((VISITS / t).glob("s*.jsonl.gz")) for t in tags)


def native(snap: dict[str, Any], sids: list[int]) -> dict[str, Any]:
    """A copy of the converted snapshot `snap` (canon form already decoded) with 42404f6's sort_ids restored."""
    s = copy.deepcopy(snap)
    for a in s["areas"].values():
        for c in a:
            c["sort_id"] = sids[c["sort_id"] - 1]
    for c in s["sim"]["pending_deck_bottom"]:
        c["sort_id"] = sids[c["sort_id"] - 1]
    s["sim"]["next_sort_id"] = max(sids, default=0) + 1
    return s


class GameRecords:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.tag = path.parent.name
        self.name = f"{self.tag}/{path.name}"
        self.recs = list(lines(path))
        self._vals: dict[int, tuple[dict, dict]] = {}

    def decisions(self) -> Iterator[dict[str, Any]]:
        for r in self.recs:
            if r["kind"] != "decision":
                continue
            if "nsnap" not in r:
                r["nsnap"] = native(canon.from_json_compatible(r["snap"]), r["sids"])
            for v in r.get("valuations") or []:
                self._vals[v["token"]] = (v, r)
            yield r

    def valuation(self, token: int) -> tuple[dict, dict]:
        """(valuations record, creating decision record); the decision must have been passed by `decisions()`."""
        return self._vals[token]

    def end(self) -> dict[str, Any] | None:
        return next((r for r in self.recs if r["kind"] == "end"), None)


def games(tags=STAGE1_TAGS, limit: int | None = None) -> Iterator[GameRecords]:
    for t in tags:
        files = sorted((VISITS / t).glob("s*.jsonl.gz"))
        for p in files[:limit] if limit else files:
            yield GameRecords(p)


def hands_for_levels(hands: dict[str, dict], levels: list[list[int]], level_up) -> tuple[dict | None, str]:
    """The snapshot `hands` section whose (chips, mult) per HandType equal a board record's `levels`: the decision's
    own, or with one hand type levelled (a Planet board). (None, why) if neither."""
    want = {ht: tuple(lv) for ht, lv in zip(HAND_TYPES, levels)}
    have = {ht: (hands[ht]["chips"], hands[ht]["mult"]) for ht in HAND_TYPES}
    if want == have:
        return hands, "live"
    diff = [ht for ht in HAND_TYPES if want[ht] != have[ht]]
    if len(diff) == 1:
        up = level_up(hands, diff[0])
        if (up[diff[0]]["chips"], up[diff[0]]["mult"]) == want[diff[0]]:
            return up, f"level_up {diff[0]}"
    return None, f"levels differ on {diff}"
