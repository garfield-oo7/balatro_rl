"""Round 32 Phase 2 allocator: the loss and clear units of the 8 late-window rules, rule quotas, stratum quotas and
the hash selection (plan v4 6.5 and 6.6, amendment A4 v3 items 5, 7 and 8, `round32/phase2_roster.md`).

Quotas come from frame counts and design weights alone; units are then ranked by the SHA-256 of their A4 key. The
full-cap allocation must reproduce the frozen roster table (`check_roster`); a difference stops Phase 2 before timing.
Readings the spec leaves open are fixed in `tests/test_round32_p2_alloc.py`'s header (I1-I6, R1-R5).

    python scripts/round32_p2_alloc.py      # checks the full-cap allocation against the frozen roster
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R32 = ROOT / "notes" / "decisions" / "rust_port" / "round32"
RESULT = R32 / "results" / "phase1_result_v2.json.gz"
SAMPLE = R32 / "lists" / "sample.tsv"
ROSTER_MD = R32 / "phase2_roster.md"
PREFIX = "round32-phase2-v1"
CELLS = ("Small", "Big", "Boss")
A8_BOSS = 23
CAP = 600
MINIMUM = 5
FIFTEEN = ("K1", "K9")  # Sol r2: 15 ordinary clear strata each (A4 item 7)


def rule_order(rule: str) -> int:
    return int(rule[1:])


def cell_name(i: int) -> str:
    return f"A{i // 3 + 1}-{CELLS[i % 3]}"


def cell_order(target: str) -> tuple[int, int]:
    ante, cell = target.split("-")
    return int(ante[1:]), CELLS.index(cell)


@dataclass(frozen=True)
class Unit:
    rule: str
    copy: int
    deal: int
    target: str
    label: str
    design_weight: float

    @property
    def stratum(self) -> tuple[int, str]:
        return self.copy, self.target

    @property
    def key(self) -> str:
        return f"{PREFIX}:{self.rule}:{self.copy}:{self.deal}:{self.target}:{self.label}"

    @property
    def hash(self) -> str:
        return hashlib.sha256(self.key.encode("ascii")).hexdigest()


@dataclass(frozen=True)
class RuleFrames:
    loss: list[Unit]
    clear: list[Unit]  # ordinary clear frame, winner frame excluded
    winner: list[Unit]  # in-horizon Ante 8 Boss winner units


@dataclass(frozen=True)
class Stratum:
    N: int
    n: int
    p: float
    size: float
    selected: tuple[Unit, ...]


@dataclass(frozen=True)
class Allocation:
    loss_cap: int
    clear_cap: int
    loss_quota: dict[str, int]
    clear_quota: dict[str, int]
    reserve: dict[str, tuple[int, int]]
    ordinary_quota: dict[str, int]
    strata: dict[tuple, Stratum]
    weights: dict[str, float]
    log: dict


# ------------------------------------------------------------------------------------------------ frames
def frames(result: dict, sample_rows: list[dict]) -> dict[str, RuleFrames]:
    """Plan 6.5 units of every rule on the scoring roster, from its roster window's first qualifying states. A loss
    unit: a lost game whose terminal cell lies in the horizon. Clear units: the horizon cells before the terminal cell,
    and for a won game the Ante 8 Boss (the winner frame)."""
    labels = {(int(r["copy"]), int(r["deal"])): r for r in sample_rows}
    out = {}
    for row in sorted(result["table"], key=lambda t: rule_order(t["rule"])):
        rule = row["rule"]
        windows = [w for w in row["windows"] if w["roster"]]
        if not windows:
            continue
        if len(windows) > 1:
            raise ValueError(f"{rule}: on the roster in more than one window")
        loss, clear, winner = [], [], []
        for g in windows[0]["games"]:
            if g["blocked"]:
                raise ValueError(f"{rule}: a blocked game in the roster window has no plan 6.5 unit reading")
            if not g["anchors"]:
                continue
            if not (g["exists"] and g["first"] is not None and len(g["anchors"]) == 1):
                raise ValueError(f"{rule}: an exposed game's first qualifying state is not settled to one cell")
            copy, deal = int(g["copy"]), int(g["deal"])
            lab = labels[(copy, deal)]
            won = lab["won"] == "1"
            term = A8_BOSS if won or not lab["end_cell"] else _sample_cell(lab["end_cell"])
            dw = float(lab["design_weight"])
            first = g["anchors"][0]
            last = min(3 * (first // 3 + 2) - 1, A8_BOSS)

            def unit(cell: int, label: str) -> Unit:
                return Unit(rule=rule, copy=copy, deal=deal, target=cell_name(cell), label=label, design_weight=dw)

            if not won and first <= term <= last:
                loss.append(unit(term, "loss"))
            clear += [unit(c, "clear") for c in range(first, min(last, term - 1) + 1)]
            if won and last == A8_BOSS:
                winner.append(unit(A8_BOSS, "clear"))
        out[rule] = RuleFrames(loss=loss, clear=clear, winner=winner)
    return out


def _sample_cell(name: str) -> int:
    ante, cell = name.split("_")
    return (int(ante[1:]) - 1) * 3 + CELLS.index(cell)


# ------------------------------------------------------------------------------------------------ quotas
def rule_quotas(sizes: dict[str, int], cap: int) -> dict[str, int]:
    """Equal shares in numeric rule order, remainders to the first rules; slots a frame cannot use are redistributed
    the same way, each round restarting in rule order (R1)."""
    order = sorted(sizes, key=rule_order)
    q = {r: 0 for r in order}
    while (left := cap - sum(q.values())) > 0:
        open_ = [r for r in order if q[r] < sizes[r]]
        if not open_:
            break
        share, rem = divmod(left, len(open_))
        for i, r in enumerate(open_):
            q[r] += min(share + (i < rem), sizes[r] - q[r])
    return q


def stratum_quotas(groups: dict[tuple, list[Unit]], q: int) -> dict[tuple, int]:
    """A4 item 7 within one rule's frame: the minimum step (or cycling when q falls short of it, R2), then the
    residual by capped largest remainders on remaining capacity x original mean design weight (R3)."""
    tie = {s: (s[0], *cell_order(s[1])) for s in groups}
    N = {s: len(us) for s, us in groups.items()}
    size = {s: sum(Fraction(u.design_weight) for u in us) for s, us in groups.items()}
    floor_ = {s: min(N[s], MINIMUM) for s in groups}
    if q < sum(floor_.values()):
        n = {s: 0 for s in groups}
        order = sorted(groups, key=lambda s: (-size[s], tie[s]))
        while q:
            for s in order:
                if q and n[s] < floor_[s]:
                    n[s] += 1
                    q -= 1
        return n
    n = dict(floor_)
    residual = q - sum(n.values())
    weight = {s: (N[s] - n[s]) * size[s] / N[s] for s in groups}
    open_ = {s for s in groups if N[s] > n[s]}
    while residual:
        total = sum(weight[s] for s in open_)
        share = {s: residual * weight[s] / total for s in open_}
        full = [s for s in open_ if share[s] >= N[s] - n[s]]
        if not full:
            break
        for s in full:
            residual -= N[s] - n[s]
            n[s] = N[s]
            open_.discard(s)
    if residual:
        base = {s: math.floor(share[s]) for s in open_}
        for s in open_:
            n[s] += base[s]
        left = residual - sum(base.values())
        for s in sorted(open_, key=lambda s: (-(share[s] - base[s]), tie[s]))[:left]:
            n[s] += 1
    return n


# ------------------------------------------------------------------------------------------------ allocation
def allocate(frames: dict[str, RuleFrames], loss_cap: int = CAP, clear_cap: int = CAP) -> Allocation:
    rules = sorted(frames, key=rule_order)
    loss_quota = rule_quotas({r: len(frames[r].loss) for r in rules}, loss_cap)
    clear_quota = rule_quotas({r: len(frames[r].clear) + len(frames[r].winner) for r in rules}, clear_cap)
    reserve = {r: (min(clear_quota[r], len(frames[r].winner)), len(frames[r].winner)) for r in rules}
    ordinary = {r: clear_quota[r] - reserve[r][0] for r in rules}
    strata, weights, log_strata = {}, {}, []

    def add(rule: str, frame: str, stratum, units: list[Unit], n: int) -> None:
        N = len(units)
        p = n / N
        selected = tuple(sorted(units, key=lambda u: u.hash)[:n])
        size = float(sum(u.design_weight for u in units))
        strata[(rule, frame, stratum)] = Stratum(N=N, n=n, p=p, size=size, selected=selected)
        weights.update((u.key, u.design_weight / p) for u in selected)
        copy, target = stratum if stratum is not None else (None, None)
        log_strata.append({"rule": rule, "frame": frame, "copy": copy, "target": target, "N": N, "n": n, "p": p,
                           "size": size})

    for r in rules:
        for frame, units, q in (("loss", frames[r].loss, loss_quota[r]), ("clear", frames[r].clear, ordinary[r])):
            groups = {}
            for u in units:
                groups.setdefault(u.stratum, []).append(u)
            n = stratum_quotas(groups, q)
            for s in sorted(groups, key=lambda s: (s[0], *cell_order(s[1]))):
                add(r, frame, s, groups[s], n[s])
        if frames[r].winner:
            add(r, "winner", None, frames[r].winner, reserve[r][0])

    log = {"caps": {"loss": loss_cap, "clear": clear_cap},
           "rules": {r: {"loss_frame": len(frames[r].loss), "clear_frame": len(frames[r].clear) + reserve[r][1],
                         "loss": loss_quota[r], "clear": clear_quota[r], "reserve_m": reserve[r][0],
                         "reserve_M": reserve[r][1], "ordinary": ordinary[r]} for r in rules},
           "strata": log_strata}
    return Allocation(loss_cap, clear_cap, loss_quota, clear_quota, reserve, ordinary, strata, weights, log)


def shrink(frames: dict[str, RuleFrames], fraction: float) -> Allocation:
    """A4 item 8: both caps cut by the same fraction to one equal integer cap, rounded down (R5)."""
    if not 0 < fraction < 1:
        raise ValueError(f"shrink fraction must lie in (0, 1), got {fraction}")
    c = math.floor(CAP * fraction)
    return allocate(frames, c, c)


# ------------------------------------------------------------------------------------------------ roster check
ROSTER_COLS = ("loss_frame", "clear_frame", "loss", "clear", "reserve_m", "reserve_M", "ordinary")


def frozen_roster(path: Path = ROSTER_MD) -> tuple[dict[str, dict[str, int]], dict[str, int]]:
    """phase2_roster.md's allocation table: {rule: {column: int}} and its totals row."""
    rows, total = {}, {}
    for line in path.read_text().splitlines():
        if not line.startswith("|"):
            continue
        c = [x.strip().replace(",", "").replace("*", "") for x in line.strip().strip("|").split("|")]
        if re.fullmatch(r"K\d+", c[0]):
            m, M = c[5].split("/")
            rows[c[0]] = dict(zip(ROSTER_COLS, map(int, (c[1], c[2], c[3], c[4], m, M, c[6]))))
        elif c[0] == "Total":
            total = dict(zip(("loss", "clear", "reserve_m", "ordinary"), map(int, (c[3], c[4], c[5], c[6]))))
    return rows, total


def check_roster(allocation: Allocation) -> list[str]:
    """Every difference from the frozen roster table, and from Sol r2's 15 ordinary clear strata for K1 and K9
    (A4 item 7 names both reproductions). Empty when everything reproduces."""
    rows, total = frozen_roster()
    got = allocation.log["rules"]
    diffs = []
    if sorted(rows) != sorted(got):
        diffs.append(f"rules: roster {sorted(rows, key=rule_order)}, got {sorted(got, key=rule_order)}")
    for r in sorted(set(rows) & set(got), key=rule_order):
        diffs += [f"{r} {c}: roster {rows[r][c]}, got {got[r][c]}" for c in ROSTER_COLS if rows[r][c] != got[r][c]]
    for c, want in total.items():
        have = sum(got[r][c] for r in got)
        if have != want:
            diffs.append(f"Total {c}: roster {want}, got {have}")
    for r in FIFTEEN:
        if sum(1 for k in allocation.strata if k[:2] == (r, "clear")) != 15:
            diffs.append(f"{r}: ordinary clear strata are not Sol r2's 15")
    return diffs


def load_frames() -> dict[str, RuleFrames]:
    with gzip.open(RESULT, "rt") as f:
        result = json.load(f)
    with open(SAMPLE, newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t"))
    return frames(result, rows)


def main() -> int:
    a = allocate(load_frames())
    print("| Late rule | " + " | ".join(ROSTER_COLS) + " |")
    for r, e in a.log["rules"].items():
        print(f"| {r} | " + " | ".join(str(e[c]) for c in ROSTER_COLS) + " |")
    diffs = check_roster(a)
    for d in diffs:
        print("DIFFERENCE", d)
    print("roster reproduces" if not diffs else "roster DIFFERS: Phase 2 stops before timing")
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
