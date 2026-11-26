"""Round 34 stage driver (round34/prereg.md v4 sections 4, 5, 10 and 13 item 3; build_design.md).

    python scripts/round34_run.py manifest --out OUT --stage smoke|pilot|fresh|panel [--workers W] \
        [--fresh-receipt-sha256 SHA]
    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B -- \
        python scripts/round34_run.py run --out OUT --manifest-sha256 SHA [--fresh-receipt-sha256 SHA]
    python scripts/round34_run.py certify --out OUT
    python scripts/round34_run.py price --workers W

One OUT per stage (per host for the smoke). `manifest` derives everything a launch binds from the committed lists, the
model pins, this checkout, this host and the committed receipts of earlier stages (`round34_check.py receipt` writes
them), then pins OUT/manifest.json and prints the watchdog command. `run` admits the manifest again, refuses a resume
over torn, duplicate, extra or mismatched checkpoint lines, plays every listed game through round33_run's pool under
the Round 34 admission, and writes results.json and done.json. `certify` accepts only the producing watchdog segment
whose successful exit is the ledger's last row, within both caps. `price` prints the fresh price inputs and result.

**The stage table** (`STAGES`) is the one place a stage's lists, hosts, chunking and fixed caps live. The smoke and the
pilot share one time and disk allocation (prereg 10): their caps are derived from the receipts of the earlier smoke and
pilot outputs, which the manifest binds by sha256. Fresh and panel have fixed caps. Fresh needs the pilot pass, the Mac
smoke and, after a Linux pilot, the Linux smoke and the cross-host candidate comparison, and a price P <= 27 h at the
launch W. Panel needs the committed fresh HELPS receipt, its sha256 given as a launch input.

**Imported from round33_run unchanged:** host id and pins, git trees, clean tree, refuse optimized, list and manifest
sha256, type checks, chunks, the pool (`play`, `play_chunk`, stop), atomic writes, the watchdog env and parent checks,
checkpoint set hashes, the launch registry and the ledger certification (`certified_ledger`). See build_design.md.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import threading
import time
from fractions import Fraction
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import round33_run as R  # noqa: E402
import round33_watchdog as wd  # noqa: E402

TOOL = "round34 run"
ARM = "LHF2RR78AOa4"
HOSTS = ("mac", "linux")
CHUNK_GAMES = 25
REGISTRY = "round34_launches.tsv"
RECEIPT_SCHEMA = "round34-receipt-v1"
RECEIPT_DIR = ROOT / "notes" / "decisions" / "rust_port" / "round34" / "receipts"
ROUND34_FILES = ("round34_run.py", "round34_check.py")


class Stage(NamedTuple):
    lists: tuple[str, ...]
    hosts: tuple[str, ...]
    chunk_games: int
    time_cap: int | None          # None: from the shared smoke + pilot allocation
    disk_cap: int | None          # None: the shared allocation's balance


STAGES = {"smoke": Stage(("smoke_parent", "smoke_candidate"), HOSTS, 1, None, None),
          "pilot": Stage(("pilot",), HOSTS, CHUNK_GAMES, None, None),
          "fresh": Stage(("fresh_candidate", "fresh_parent"), ("mac",), CHUNK_GAMES, 108_000, 4_000_000_000),
          "panel": Stage(("panel",), ("mac",), CHUNK_GAMES, 14_400, 500_000_000)}
SHARED = ("smoke", "pilot")


def key_of(stage: str, host: str) -> str:
    """The stage's launch and receipt key: one per stage, per host for the smoke."""
    return f"smoke_{host}" if stage == "smoke" else stage


# ------------------------------------------------------------------------------------------------ prereg 10 (pure)
ALLOCATION_S = 14_400                       # smoke + pilot, Mac-equivalent seconds
MAC_SMOKE_RESERVE_S = 900
LATER_MAC_SMOKE_MIN_W = 8
SHARED_DISK = 500_000_000                   # decimal bytes
ARCHIVE_BYTES_PER_GAME = 330_000            # facts 6.3: 0.30-0.33 MB per game raw (ckpt line + results), the upper
REF_WORKER_S = Fraction("103.449")          # Mac W=12 archive rate (facts 6.1)
LINUX_REF_WORKER_S = Fraction("258.6")      # Linux W=8 (facts 6.1)
MAC_REF_W = 12
RESERVE_GB = Fraction("1.5")                # machine.RESERVE_GB
HEADROOM = Fraction("1.25")
SMOKE_M_GB = Fraction("0.37")               # m for sizing the smoke itself (Round 33's upper reference)
MAX_OVERRIDE_W = 12
TAIL = Fraction("1.10")
FRESH_GAMES_PER_ARM = 4500
PANEL_GAMES = 900
PILOT_GAMES = 900
SMOKE_GAMES = 24
LAUNCH_MARGIN_H = 27
MAX_W = 15


def frac(x) -> Fraction:
    """An exact number from a JSON value: int, a decimal string, or a float through its shortest repr."""
    if isinstance(x, bool) or x is None:
        raise SystemExit(f"round34: {x!r} is not a number")
    return Fraction(str(x)) if isinstance(x, float) else Fraction(x)


def dec(x: Fraction) -> str:
    """A Fraction as a JSON-stable string (exact when it is a terminating decimal, else 12 places)."""
    from decimal import Decimal, localcontext
    x = Fraction(x)
    with localcontext() as ctx:
        ctx.prec = 60
        exact = Decimal(x.numerator) / Decimal(x.denominator)
    return format(exact.normalize(), "f") if Fraction(exact) == x else f"{exact:.12f}"


def linux_smoke_factor(w_linux: int) -> Fraction:
    """Linux seconds per Mac-equivalent second for the Linux smoke: (12 / 103.449) / (W_Linux / 258.6)."""
    return (MAC_REF_W / REF_WORKER_S) / (Fraction(w_linux) / LINUX_REF_WORKER_S)


def linux_pilot_factor(w_pilot: int, linux_cand_s: Fraction, mac_smoke: tuple[int, Fraction] | None) -> Fraction:
    """R_Mac / R_Linux for the Linux pilot: R_Linux = the pilot's W / the Linux smoke's mean candidate worker-s; R_Mac =
    the passed Mac smoke's W / its mean candidate worker-s, else 12 / 103.449."""
    r_mac = Fraction(mac_smoke[0]) / mac_smoke[1] if mac_smoke else MAC_REF_W / REF_WORKER_S
    return r_mac / (Fraction(w_pilot) / linux_cand_s)


class Charge(NamedTuple):
    host: str
    active: Fraction              # audited watchdog seconds on that host
    factor: Fraction | None       # the conversion factor pinned at a Linux launch


def mac_equivalent(c: Charge) -> Fraction:
    """A completed stage's charge: Mac at face value, Linux divided by its launch factor."""
    return c.active if c.host == "mac" else c.active / c.factor


def time_balance(charges: list[Charge]) -> Fraction:
    return ALLOCATION_S - sum((mac_equivalent(c) for c in charges), Fraction(0))


def shared_time_cap(host: str, balance: Fraction, factor: Fraction | None, mac_smoke_passed: bool,
                    later_mac_smoke: bool) -> int:
    """The next smoke or pilot watchdog cap from the remaining balance: on the Mac the balance itself (the later Mac
    smoke, after a Linux pilot: the lesser of 900 s and the balance); on Linux (balance - the 900 s Mac smoke reserve
    while no Mac smoke has passed) x the launch factor, floored."""
    if host == "mac":
        return math.floor(min(Fraction(MAC_SMOKE_RESERVE_S), balance) if later_mac_smoke else balance)
    reserve = 0 if mac_smoke_passed else MAC_SMOKE_RESERVE_S
    return math.floor((balance - reserve) * factor)


def disk_available(peaks: list[int]) -> int:
    return SHARED_DISK - sum(peaks)


def worker_limit_gb(w: int, available_gb: Fraction) -> Fraction:
    """The largest m at which W workers fit: (available - RESERVE_GB) / (W x 1.25)."""
    return (available_gb - RESERVE_GB) / (w * HEADROOM)


def mac_workers(machine_count: int, available_gb: Fraction, m_gb: Fraction | None, covered: bool) -> int:
    """machine.py's count, or the largest W <= 12 with available >= 1.5 + W x 1.25 x m when that beats it; machine.py's
    count when m does not cover every smoke segment."""
    if m_gb is None or not covered:
        return machine_count
    fit = [w for w in range(1, MAX_OVERRIDE_W + 1) if available_gb >= RESERVE_GB + w * HEADROOM * m_gb]
    return max([machine_count, *fit])


def fresh_price_h(c: Fraction, p: Fraction, w: int) -> Fraction:
    """P = 1.10 x 4,500 x (c + p) / (3,600 x W), active Mac hours."""
    return TAIL * FRESH_GAMES_PER_ARM * (c + p) / (3600 * w)


def parent_rate(live_s: Fraction, archived_s: Fraction) -> Fraction:
    """p = 103.449 x (sum of the Mac smoke's parent worker-s) / (sum of the same games' archived worker-s)."""
    return REF_WORKER_S * live_s / archived_s


def transferred_c(linux_pilot_mean: Fraction, mac_smoke_cand_s: Fraction, linux_smoke_cand_s: Fraction) -> Fraction:
    """c after a Linux pilot: the Linux pilot mean x (Mac smoke candidate worker-s) / (Linux smoke, same games)."""
    return linux_pilot_mean * mac_smoke_cand_s / linux_smoke_cand_s


def price_route(c: Fraction, p: Fraction, w: int) -> dict:
    """The launch rule: launch at W when P <= 27 h; else wait for the smallest W <= 15 that fits; close unresolved when
    even W = 15 misses it."""
    fits = [x for x in range(1, MAX_W + 1) if fresh_price_h(c, p, x) <= LAUNCH_MARGIN_H]
    status = "launch" if fresh_price_h(c, p, w) <= LAUNCH_MARGIN_H else "wait" if fits else "close"
    return {"P_h": dec(fresh_price_h(c, p, w)), "P_h_w15": dec(fresh_price_h(c, p, MAX_W)), "workers": w,
            "status": status, "fit_workers": fits[0] if fits else None}


def candidate_limit(p: Fraction, w: int) -> Fraction:
    """How much more a candidate game may cost than a parent game (c / p - 1) at P = 27 h and W."""
    return (LAUNCH_MARGIN_H * 3600 * w / (TAIL * FRESH_GAMES_PER_ARM) - p) / p - 1
