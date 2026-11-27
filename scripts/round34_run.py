"""Round 34 stage driver (round34/prereg.md v4 sections 4, 5, 10 and 13 item 3; build_design.md).

    python scripts/round34_run.py manifest --out OUT --stage smoke|pilot|fresh|panel [--workers W] \
        [--fresh-receipt-sha256 SHA]
    python scripts/round33_watchdog.py --out OUT --time-cap S --disk-cap B -- \
        python scripts/round34_run.py run --out OUT --manifest-sha256 SHA [--fresh-receipt-sha256 SHA]
    python scripts/round34_run.py certify --out OUT
    python scripts/round34_run.py price --workers W

One OUT per stage (per host for the smoke). `manifest` derives everything a launch binds from the committed lists, the
model pins, this checkout, this host and the committed receipts of earlier stages (`round34_check.py receipt` writes
them), reserves the stage key on the launch ledger (LEDGER: host, OUT, manifest sha256) on top of the ledger
published at AUTH_REF (fetched: network), pins OUT/manifest.json and prints the watchdog command; commit and push the
ledger row before `run`. `run` admits the manifest and its ledger row again (a first launch fetches AUTH_REF and needs
the row published there; a resume reads the local AUTH_REF, no network), defers when the Mac window cannot give its W, refuses a resume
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
checkpoint set hashes and the watchdog ledger certification (`certified_ledger`). The launch ledger is Round 34's
own, committed (`LEDGER`), so both hosts see one launch identity per stage. See build_design.md.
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
REGISTRY = "round34_launches.tsv"               # the committed launch ledger's file name (LEDGER)
RECEIPT_SCHEMA = "round34-receipt-v1"
RECEIPT_DIR = ROOT / "notes" / "decisions" / "rust_port" / "round34" / "receipts"
LEDGER = RECEIPT_DIR.parent / REGISTRY           # committed: one launch identity per stage key across OUTs and hosts
LEDGER_COLUMNS = ("key", "host", "out", "manifest_sha256", "utc")
AUTH_REF = "origin/round34-run"                  # the shared branch: a launch identity counts once published there
#: every script a Round 34 game, check or export runs beyond round33_run.code_pins (tests: the loaded-module check)
ROUND34_FILES = ("round34_run.py", "round34_check.py", "lhf_rule.py", "ao_check.py", "finalize_panel.py", "raw_files.py",
                 "round27_check.py", "round28_check.py", "round29_check.py", "round31_check.py", "round31_lists.py",
                 "shop09_check.py", "shop10_check.py", "shop11_check.py", "shop14_check.py", "shop15_check.py",
                 "shop16_check.py", "shop20_check.py", "shop21_check.py", "shop22_check.py", "shop25_check.py")
SCORER_PREFIX = "BALATRO_SCORE_"                 # rust_shop_panel.SCORER_OVERRIDES and any other scorer switch


class Stage(NamedTuple):
    lists: tuple[str, ...]
    hosts: tuple[str, ...]
    chunk_games: int
    time_cap: int | None          # None: from the shared smoke + pilot allocation
    disk_cap: int | None          # None: the shared allocation's balance


#: one game per chunk on every stage: the chunk boundary is the game boundary, so a chunk's check (in the worker, before
#: it can start another game) and its end-to-end timing are one game's (fix round 2, rule 3)
STAGES = {"smoke": Stage(("smoke_parent", "smoke_candidate"), HOSTS, 1, None, None),
          "pilot": Stage(("pilot",), HOSTS, 1, None, None),
          "fresh": Stage(("fresh_candidate", "fresh_parent"), ("mac",), 1, 108_000, 4_000_000_000),
          "panel": Stage(("panel",), ("mac",), 1, 14_400, 500_000_000)}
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
    try:
        return Fraction(str(x)) if isinstance(x, float) else Fraction(x)
    except (ValueError, TypeError, OverflowError, ZeroDivisionError):       # "Infinity", "NaN", inf, any other text
        raise SystemExit(f"round34: {x!r} is not a finite number")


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


# ------------------------------------------------------------------------------------------------ the frozen inputs
def host_key() -> str:
    """'mac' or 'linux' by this host's stable id (round33_run.HOST_PINS); SystemExit on any other host."""
    hid = R.host_id()
    for k, v in R.HOST_PINS.items():
        if v == hid:
            return k
    raise SystemExit(f"round34: host id {hid} is not one of the pinned hosts {R.HOST_PINS}")


def stage_lists(stage: str) -> dict[str, list[int]]:
    """{agent: deals in file order} over the stage's committed list files, each refused unless it hashes to its pin."""
    import rust_scripted_shop as rss
    lists: dict[str, list[int]] = {}
    for name in STAGES[stage].lists:
        rss.round34_list(name)                            # SystemExit unless the bytes hash to the pin
        for a, deals in R.read_list_file(str(rss.round34_list_path(name))).items():
            if a in lists:
                raise SystemExit(f"round34: {a} is on two of {stage}'s lists")
            lists[a] = deals
    return lists


def code_pins() -> dict[str, str]:
    """round33_run's code pins (every file a game runs, the watchdog, the Round 33 driver) and the Round 34 files."""
    here = ROOT / "scripts"
    return {**R.code_pins(), **{f: hashlib.sha256((here / f).read_bytes()).hexdigest() for f in ROUND34_FILES}}


def admission(stage: str, fresh_sha: str | None) -> dict:
    """The Round 34 admission the workers get (rust_scripted_shop.round34_admits)."""
    import rust_scripted_shop as rss
    adm = {"stage": stage, "lists": [{"name": n, "sha256": rss.ROUND34_LIST_SHA256[n]} for n in STAGES[stage].lists]}
    return {**adm, "receipt_sha256": fresh_sha} if stage == "panel" else adm


# ------------------------------------------------------------------------------------------------ receipts
RECEIPT_KEYS = ("smoke_mac", "smoke_linux", "pilot", "fresh", "panel")
SMOKE_KEYS = 12                                          # games per smoke arm (prereg 4)
RECEIPT_TYPES = {"schema": str, "stage": str, "host": str, "key": str, "out": str, "manifest_sha256": str,
                 "lists": (dict, str), "certified": {"done_sha256": str, "ckpt_set_sha256": str, "results_sha256": str,
                                                     "ledger_sha256": str},
                 "watchdog": {"active": str, "peak_bytes": int, "factor": (str, None), "mac_equivalent": str},
                 "workers": int, "status": str, "pass": bool, "outcome": dict}


def receipt_path(key: str) -> Path:
    return RECEIPT_DIR / f"{key}.json"


def check_receipt(doc, key: str) -> None:
    """A `round34-receipt-v1` document for `key`: exactly its fields with their types, and the pinned lists of its
    stage. SystemExit otherwise."""
    import rust_scripted_shop as rss
    if not isinstance(doc, dict) or sorted(doc) != sorted(RECEIPT_TYPES):
        raise SystemExit(f"round34: receipt {key} needs exactly {sorted(RECEIPT_TYPES)}")
    R.check_types(doc, RECEIPT_TYPES, f"receipt {key}")
    if doc["schema"] != RECEIPT_SCHEMA or doc["stage"] not in STAGES or doc["host"] not in HOSTS \
            or key_of(doc["stage"], doc["host"]) != key or doc["key"] != key:
        raise SystemExit(f"round34: receipt {key} is not a {RECEIPT_SCHEMA} receipt of that stage and host")
    if doc["lists"] != {n: rss.ROUND34_LIST_SHA256[n] for n in STAGES[doc["stage"]].lists}:
        raise SystemExit(f"round34: receipt {key} does not bind its stage's pinned lists")


def present_receipts() -> dict[str, tuple[str, dict]]:
    """{key: (sha256 of the bytes, document)} of every receipt file in RECEIPT_DIR, each checked."""
    out = {}
    for key in RECEIPT_KEYS:
        p = receipt_path(key)
        if p.exists():
            raw = p.read_bytes()
            try:
                doc = json.loads(raw)
            except ValueError as e:
                raise SystemExit(f"round34: {p} is not JSON ({e})")
            check_receipt(doc, key)
            out[key] = (hashlib.sha256(raw).hexdigest(), doc)
    if unknown := sorted(p.name for p in RECEIPT_DIR.glob("*.json") if p.stem not in RECEIPT_KEYS) \
            if RECEIPT_DIR.is_dir() else []:
        raise SystemExit(f"round34: {RECEIPT_DIR} holds files that are no receipt: {unknown}")
    return out


def timed(games: dict, field: str = "e2e") -> dict[str, Fraction]:
    """{copy:deal: seconds} of a smoke receipt's per-game table where `field` was measured."""
    return {k: frac(v[field]) for k, v in games.items() if v.get(field) is not None}


def complete_timed(doc: dict, kind: str) -> dict[str, Fraction]:
    """{copy:deal: end-to-end worker-s} of all 12 of a smoke receipt's `kind` games; SystemExit (the pricing or cap that
    needs them stays unresolved) when any is untimed: a partial set never prices or converts."""
    games = doc["outcome"]["games"][kind]
    t = timed(games)
    if len(games) != SMOKE_KEYS or len(t) != len(games):
        raise SystemExit(f"round34: the {doc.get('key', 'smoke')} receipt times {len(t)} of its {len(games)} {kind} games (a stop "
                         f"inside a game leaves it untimed); what needs them stays unresolved")
    return t


def smoke_candidate_mean(doc: dict) -> Fraction:
    t = complete_timed(doc, "candidate")
    return sum(t.values(), Fraction(0)) / len(t)


def fresh_price(have: dict, w: int) -> dict:
    """Section 10's fresh price from the committed receipts at W: p from the Mac smoke's parent replays against their
    archived worker-s, c from the pilot (transferred by the two smokes' candidate games after a Linux pilot)."""
    for k in ("smoke_mac", "pilot"):
        if k not in have:
            raise SystemExit(f"round34: the fresh price needs the {k} receipt")
    mac, pilot = have["smoke_mac"][1], have["pilot"][1]
    par = mac["outcome"]["games"]["parent"]
    live = complete_timed(mac, "parent")
    archived = {k: frac(par[k]["archived"]) for k in live}
    p = parent_rate(sum(live.values(), Fraction(0)), sum(archived.values(), Fraction(0)))
    p_in = {"games": sorted(live), "live_s": dec(sum(live.values(), Fraction(0))),
            "archived_s": dec(sum(archived.values(), Fraction(0)))}
    if pilot["outcome"].get("mean_candidate_worker_s") is None:
        raise SystemExit(f"round34: the pilot receipt times {pilot['outcome'].get('timing')} of its games (a stop inside "
                         f"a chunk leaves games untimed); c and the fresh price stay unresolved")
    mean = frac(pilot["outcome"]["mean_candidate_worker_s"])
    if pilot["host"] == "mac":
        c, c_in = mean, {"pilot_host": "mac", "pilot_mean_s": dec(mean)}
    else:
        if "smoke_linux" not in have:
            raise SystemExit("round34: c after a Linux pilot needs the Linux smoke receipt")
        m, lx = complete_timed(mac, "candidate"), complete_timed(have["smoke_linux"][1], "candidate")
        both = sorted(set(m) & set(lx))
        if len(both) != SMOKE_KEYS:
            raise SystemExit("round34: the two smokes' candidate games are not the same 12; c cannot be transferred")
        ms, ls = sum((m[k] for k in both), Fraction(0)), sum((lx[k] for k in both), Fraction(0))
        c = transferred_c(mean, ms, ls)
        c_in = {"pilot_host": "linux", "pilot_mean_s": dec(mean), "games": both, "mac_smoke_s": dec(ms),
                "linux_smoke_s": dec(ls)}
    return {"p": dec(p), "p_inputs": p_in, "c": dec(c), "c_inputs": c_in, **price_route(c, p, w)}


def bytes_per_game(doc: dict, arm: str = "all") -> Fraction:
    return frac(doc["outcome"]["bytes_per_game"][arm])


# ------------------------------------------------------------------------------------------------ what a launch binds
def workers_rule(stage: str, host: str, inputs: dict, have: dict) -> dict:
    """Section 10's worker count from the launch-time readings `inputs` ({machine, machine_workers, available_gb,
    swap_used_gb, requested}): Linux always machine.py's count; the Mac the larger of it and the memory rule's W <= 12,
    with m = 0.37 GB for the smoke and the Mac smoke's measured m (when it covers every segment) for later stages."""
    if host == "linux":
        m, covered, source = None, False, "linux: machine.py's count"
    elif stage == "smoke":
        m, covered, source = SMOKE_M_GB, True, "reference 0.37 GB (sizing the smoke)"
    elif "smoke_mac" in have and have["smoke_mac"][1]["outcome"]["rss"]["m_gb"] is not None:
        rss_ = have["smoke_mac"][1]["outcome"]["rss"]
        m, covered, source = frac(rss_["m_gb"]), rss_["covered"] is True, "the Mac smoke's peak worker RSS"
    else:
        m, covered, source = None, False, "no Mac smoke RSS reading"
    w = mac_workers(inputs["machine_workers"], frac(inputs["available_gb"]), m, covered) if host == "mac" \
        else inputs["machine_workers"]
    if inputs.get("requested") is not None and inputs["requested"] != w:
        raise SystemExit(f"round34: the worker rule gives W={w} ({source}; {inputs['machine']}), not the requested "
                         f"{inputs['requested']}")
    return {"inputs": inputs, "m_gb": None if m is None else dec(m), "m_source": source, "covered": covered,
            "workers": w}


def derive(stage: str, host: str, inputs: dict, fresh_sha: str | None, have: dict) -> dict:
    """Everything a stage's launch binds besides the pins, from the committed receipts `have` (present_receipts): the
    receipts it binds, the worker count, the caps, and the shared balance (smoke, pilot) or the price (fresh).
    SystemExit when the stage may not launch: its own receipt exists, a required receipt is missing or did not pass,
    the balance is exhausted, the projected bytes exceed the cap, or the price misses 27 h at W."""
    st = STAGES[stage]
    if host not in st.hosts:
        raise SystemExit(f"round34: the {stage} stage runs on {st.hosts} only, not {host}")
    key = key_of(stage, host)
    if key in have:
        raise SystemExit(f"round34: {receipt_path(key)} exists; the {key} stage is certified already (one per stage)")
    shared = {k: have[k] for k in ("smoke_mac", "smoke_linux", "pilot") if k in have}
    if stage == "panel":
        if "fresh" not in have or fresh_sha is None or have["fresh"][0] != fresh_sha:
            raise SystemExit(f"round34: the panel needs the committed fresh receipt with the logged sha256 {fresh_sha}")
        if have["fresh"][1]["status"] != "HELPS" or have["fresh"][1]["pass"] is not True:
            raise SystemExit(f"round34: the fresh receipt says {have['fresh'][1]['status']}; the panel opens on HELPS")
        if "pilot" not in have:
            raise SystemExit("round34: the panel needs the committed pilot receipt (its bytes price the panel's disk)")
        # the pilot's bytes price the panel's disk; the Mac smoke's RSS sets its W (workers_rule)
        bound = {k: have[k] for k in ("fresh", "pilot", "smoke_mac") if k in have}
    else:
        if fresh_sha is not None:
            raise SystemExit("round34: only the panel takes the fresh receipt")
        bound = shared
    if failed := sorted(k for k, (_, d) in bound.items() if d["pass"] is not True):
        raise SystemExit(f"round34: the bound receipts {failed} did not pass; the round stops there")
    if stage == "smoke" and host == "linux" and "pilot" in have:
        raise SystemExit("round34: a Linux smoke runs before the pilot only")
    if stage == "pilot" and f"smoke_{host}" not in have:
        raise SystemExit(f"round34: the pilot on {host} needs that host's passed smoke receipt first")
    if stage == "fresh" and ("pilot" not in have or "smoke_mac" not in have):
        raise SystemExit("round34: fresh needs the pilot pass and the Mac smoke receipts")
    if stage in ("pilot", "fresh") and {"smoke_mac", "smoke_linux"} <= set(have) and not any(
            (have[k][1]["outcome"].get("cross_host") or {}).get("pass") is True for k in ("smoke_mac", "smoke_linux")):
        raise SystemExit("round34: both hosts smoked, so the candidates must agree across hosts first (section 5): "
                         "write the second smoke's receipt with --other-smoke")
    rule = workers_rule(stage, host, inputs, have)
    w = rule["workers"]
    later = stage == "smoke" and host == "mac" and "pilot" in have
    if later and w < LATER_MAC_SMOKE_MIN_W:
        raise SystemExit(f"round34: the Mac smoke after a Linux pilot launches only at W >= {LATER_MAC_SMOKE_MIN_W} "
                         f"(the rule gives {w}); wait for an eligible Mac window")
    out = {"receipts": {k: sha for k, (sha, _) in sorted(bound.items())}, "workers": w, "workers_rule": rule,
           "balance": None, "price": None, "fresh_receipt_sha256": fresh_sha}
    if stage in SHARED:
        out["balance"] = shared_balance(stage, host, w, shared, later)
        out["caps"] = {"time_seconds": out["balance"]["time_cap"], "disk_bytes": out["balance"]["disk_available"]}
        return out
    if stage == "fresh":
        out["price"] = fresh_price(have, w)
        if out["price"]["status"] != "launch":
            nxt = (f"wait for a Mac window with W >= {out['price']['fit_workers']}" if out["price"]["status"] == "wait"
                   else "the round closes unresolved (P > 27 h even at W = 15)")
            raise SystemExit(f"round34: fresh price P = {out['price']['P_h']} h at W={w} misses 27 h; {nxt}")
        projected = FRESH_GAMES_PER_ARM * (bytes_per_game(have["pilot"][1]) +
                                           bytes_per_game(have["smoke_mac"][1], "parent"))
    else:
        projected = PANEL_GAMES * bytes_per_game(have["pilot"][1])
    if projected > st.disk_cap:
        raise SystemExit(f"round34: {stage} projects {math.ceil(projected)} bytes over its {st.disk_cap}-byte cap; "
                         f"unresolved, not launched")
    out["projected_bytes"] = math.ceil(projected)
    out["caps"] = {"time_seconds": st.time_cap, "disk_bytes": st.disk_cap}
    return out


def shared_balance(stage: str, host: str, w: int, shared: dict, later: bool) -> dict:
    """The shared smoke + pilot time and disk (section 10) after every receipt in `shared`, and this launch's caps."""
    charges = {k: Charge(d["host"], frac(d["watchdog"]["active"]),
                         None if d["watchdog"]["factor"] is None else frac(d["watchdog"]["factor"]))
               for k, (_, d) in sorted(shared.items())}
    balance = time_balance(list(charges.values()))
    mac_passed = "smoke_mac" in shared
    factor, f_in = None, None
    if host == "linux" and stage == "smoke":
        factor, f_in = linux_smoke_factor(w), {"rule": "(12 / 103.449) / (W_Linux / 258.6)", "w_linux": w}
    elif host == "linux":
        lx = smoke_candidate_mean(shared["smoke_linux"][1])
        mac = (shared["smoke_mac"][1]["workers"], smoke_candidate_mean(shared["smoke_mac"][1])) if mac_passed else None
        factor = linux_pilot_factor(w, lx, mac)
        f_in = {"rule": "R_Mac / R_Linux", "w_pilot": w, "linux_smoke_candidate_s": dec(lx),
                "r_mac": "Mac smoke W / candidate s" if mac else "12 / 103.449",
                **({"mac_smoke_w": mac[0], "mac_smoke_candidate_s": dec(mac[1])} if mac else {})}
    if factor is not None:                               # the pinned decimal is the factor everywhere after this
        factor = frac(dec(factor))
    cap = shared_time_cap(host, balance, factor, mac_passed, later)
    if cap < 1:
        raise SystemExit(f"round34: the shared smoke + pilot balance is exhausted ({dec(balance)} Mac-equivalent s "
                         f"left); the {stage} is unresolved")
    peaks = {k: d["watchdog"]["peak_bytes"] for k, (_, d) in sorted(shared.items())}
    available = disk_available(list(peaks.values()))
    if stage == "smoke":
        projected = SMOKE_GAMES * ARCHIVE_BYTES_PER_GAME
    else:
        projected = math.ceil(PILOT_GAMES * bytes_per_game(shared[f"smoke_{host}"][1]))
    if projected > available:
        raise SystemExit(f"round34: the {stage} projects {projected} bytes over the {available} left of the shared "
                         f"disk allocation; unresolved, not launched")
    return {"allocation_s": ALLOCATION_S,
            "charges": {k: {"host": c.host, "active": dec(c.active), "factor": None if c.factor is None else dec(c.factor),
                            "mac_equivalent": dec(mac_equivalent(c))} for k, c in charges.items()},
            "remaining_s": dec(balance), "reserve_s": MAC_SMOKE_RESERVE_S if host == "linux" and not mac_passed else 0,
            "later_mac_smoke": later, "factor": None if factor is None else dec(factor), "factor_inputs": f_in,
            "time_cap": cap, "disk_allocation": SHARED_DISK, "peaks": peaks, "disk_available": available,
            "projected_bytes": projected}


# ------------------------------------------------------------------------------------------------ the manifest
MANIFEST_TYPES = {"tool": str, "stage": str, "host_key": str, "arm": str, "arms": (list, str), "agents": (list, str),
                  "models": (dict, str), "training_manifests": (dict, str),
                  "deals": {"lists": dict, "list_sha256": str, "files": (dict, str)}, "code": (dict, str), "git": str,
                  "trees": (dict, str), "host": {"id": str, "name": str}, "engine": dict, "workers": int,
                  "workers_rule": dict, "chunk_games": int, "caps": {"time_seconds": int, "disk_bytes": int},
                  "receipts": (dict, str), "balance": None, "price": None, "projected_bytes": None,
                  "fresh_receipt_sha256": (str, None), "admission": dict}


def model_pins() -> dict[str, tuple[str, str]]:
    import round34_check as c34
    return c34.MODEL_PINS


def build_manifest(stage: str, inputs: dict, fresh_sha: str | None = None) -> dict:
    """The manifest of one stage on this host: the pinned lists, all six model and training-manifest pins, the code,
    the git trees, the host and its wheel, and `derive`'s bindings from the committed receipts."""
    import shop22_check
    import rust_scripted_shop as rss
    R.refuse_optimized("admission")
    if stage not in STAGES:
        raise SystemExit(f"round34: stage {stage!r} is not one of {list(STAGES)}")
    host = host_key()
    lists = stage_lists(stage)
    pins = model_pins()
    der = derive(stage, host, inputs, fresh_sha, present_receipts())
    return {"tool": TOOL, "stage": stage, "host_key": host, "arm": ARM, "arms": [ARM], "agents": list(lists),
            "models": {a: v[0] for a, v in pins.items()}, "training_manifests": {a: v[1] for a, v in pins.items()},
            "deals": {"lists": lists, "list_sha256": R.list_sha(lists),
                      "files": {n: rss.ROUND34_LIST_SHA256[n] for n in STAGES[stage].lists}},
            "code": code_pins(), "git": R.git_head(), "trees": R.git_trees(), "host": R.host(),
            "engine": shop22_check.PLATFORM_ENGINES[host], "chunk_games": STAGES[stage].chunk_games,
            "projected_bytes": None, **der, "admission": admission(stage, fresh_sha)}


def check_static(doc: dict) -> None:
    """The frozen stage pins a manifest must carry wherever it is read (launch, resume, certification, receipts): its
    shape; the stage's hosts, the host's pinned id and wheel; the arm; the stage's committed lists exactly; the six
    model and training-manifest pins; the pinned chunking with a chunk for every worker; the worker admission; the
    fresh receipt binding (panel only); and the caps: the stage's fixed caps, or the shared balance's."""
    import shop22_check
    import rust_scripted_shop as rss
    if not isinstance(doc, dict) or sorted(doc) != sorted(MANIFEST_TYPES) or doc.get("tool") != TOOL:
        raise SystemExit(f"round34: the manifest needs exactly {sorted(MANIFEST_TYPES)} with tool {TOOL!r}")
    R.check_types(doc, MANIFEST_TYPES, "manifest")
    stage, host = doc["stage"], doc["host_key"]
    if stage not in STAGES or host not in STAGES[stage].hosts:
        raise SystemExit(f"round34: stage {stage!r} on host {host!r} is not in the stage table")
    if doc["host"]["id"] != R.HOST_PINS[host]:
        raise SystemExit(f"round34: the manifest's host id {doc['host']['id']} is not the {host} pin")
    if doc["engine"] != shop22_check.PLATFORM_ENGINES[host]:
        raise SystemExit(f"round34: the manifest's wheel {doc['engine']} is not the {host} pin")
    if doc["arm"] != ARM or doc["arms"] != [ARM]:
        raise SystemExit(f"round34: every stage plays {ARM} only")
    lists = stage_lists(stage)
    if doc["deals"] != {"lists": lists, "list_sha256": R.list_sha(lists), "files": {
            n: rss.ROUND34_LIST_SHA256[n] for n in STAGES[stage].lists}} \
            or doc["agents"] != list(lists):
        raise SystemExit(f"round34: the manifest's deals or agents are not the committed {stage} lists exactly")
    pins = model_pins()
    if doc["models"] != {a: v[0] for a, v in pins.items()} or \
            doc["training_manifests"] != {a: v[1] for a, v in pins.items()}:
        raise SystemExit("round34: the manifest's model or training-manifest sha256s are not facts 1.3's pins")
    games, chunks = sum(len(v) for v in lists.values()), len(R.chunks(doc))
    if doc["chunk_games"] != STAGES[stage].chunk_games or not 1 <= doc["workers"] <= min(games, chunks) \
            or (doc["workers_rule"] or {}).get("workers") != doc["workers"]:
        raise SystemExit(f"round34: W={doc['workers']} for {games} games in {chunks} chunks of the pinned "
                         f"{STAGES[stage].chunk_games}; every worker needs a chunk, and W is the worker rule's")
    fresh_sha = doc["fresh_receipt_sha256"]
    if (fresh_sha is not None) != (stage == "panel") or (stage == "panel" and doc["receipts"].get("fresh") != fresh_sha):
        raise SystemExit("round34: only the panel binds the fresh receipt, and it binds it in its receipts too")
    if doc["admission"] != admission(stage, fresh_sha):
        raise SystemExit("round34: the manifest's worker admission is not this stage's")
    st, bal = STAGES[stage], doc["balance"]
    want = ({"time_seconds": bal.get("time_cap"), "disk_bytes": bal.get("disk_available")} if isinstance(bal, dict)
            else None) if stage in SHARED else {"time_seconds": st.time_cap, "disk_bytes": st.disk_cap}
    if doc["caps"] != want:
        raise SystemExit(f"round34: the manifest's caps {doc['caps']} are not the ones the committed receipts give for "
                         f"{stage} ({want})")


def derive_failures(doc: dict, have: dict) -> list[str]:
    """`derive` again from the receipts `have`, against the manifest's bindings, worker rule, caps, balance and price."""
    want = derive(doc["stage"], doc["host_key"], (doc["workers_rule"] or {}).get("inputs") or {},
                  doc["fresh_receipt_sha256"], have)
    return sorted(k for k in (*want, "projected_bytes") if doc.get(k) != want.get(k))


def check_committed(have: dict, keys) -> None:
    """Each receipt `keys` names is committed (HEAD) as the bytes `have` holds (present_receipts reads the working
    tree): an attestation, a reconciliation or an export reads committed evidence only. SystemExit otherwise."""
    for k in sorted(keys):
        raw = committed(receipt_path(k))
        if raw is None or hashlib.sha256(raw).hexdigest() != have[k][0]:
            raise SystemExit(f"round34: the {k} receipt {receipt_path(k)} is not committed as these bytes; commit it "
                             f"first (evidence is read from commits)")


def check_bindings(doc: dict, have: dict) -> None:
    """At certification, at a receipt and before every export: the receipts the manifest bound at launch, each present
    at the sha256 it bound and committed as those bytes (receipts committed later and not bound stay compatible), and
    `derive` from exactly those reproduces the manifest (so its balance, factor, caps and price follow the prereg rule
    from them)."""
    for k, sha in sorted(doc["receipts"].items()):
        if k not in have or have[k][0] != sha:
            raise SystemExit(f"round34: the {k} receipt the manifest bound at launch (sha256 {sha}) is "
                             f"{'missing' if k not in have else 'not those bytes now'}; commit the bound receipts first")
    check_committed(have, doc["receipts"])
    if diff := derive_failures(doc, {k: have[k] for k in doc["receipts"]}):
        raise SystemExit(f"round34: the manifest's {diff} are not the ones its bound receipts give")


def check_manifest(doc: dict, fresh_sha: str | None = None) -> None:
    """Every refusal of a Round 34 launch or resume, before any game: no scorer override; the frozen pins
    (`check_static`); the six model files and training manifests on disk against their pins (a missing manifest
    blocks); the code, the git trees, this host and its wheel; a clean tree with the bound receipts committed; the
    launch input; and `derive` again from the committed receipts, equal to the manifest's bindings and caps.
    `fresh_sha`: the panel's logged fresh receipt sha256 (a launch input)."""
    import round34_check as c34
    R.refuse_optimized("admission")
    if over := sorted(k for k in os.environ if k.startswith(SCORER_PREFIX)):
        raise SystemExit(f"round34: a stage runs without scorer overrides (they are in no identity); unset {over}")
    check_static(doc)
    host = doc["host_key"]
    if bad := [m for a in model_pins() for m in c34.model_failures(a)]:
        raise SystemExit("round34: " + "; ".join(bad))
    if doc["code"] != code_pins():
        diff = sorted(k for k in set(code_pins()) | set(doc["code"]) if code_pins().get(k) != doc["code"].get(k))
        raise SystemExit(f"round34: code sha256 differs from the manifest for {diff}")
    if doc["trees"] != R.git_trees():
        raise SystemExit(f"round34: this checkout's git trees {R.git_trees()} are not the manifest's {doc['trees']}")
    if host != host_key():
        raise SystemExit(f"round34: the manifest is for {host} ({doc['host']['id']}); this host is {R.host_id()}")
    if R.runtime_env()["engine"] != doc["engine"]:
        raise SystemExit(f"round34: the runtime's wheel {R.runtime_env()['engine']} is not the {host} pin")
    if not R.tree_clean(ROOT, [f"scripts/{f}" for f in sorted(doc["code"])]):
        raise SystemExit(f"round34: a stage launches from a clean tree (a tracked file differs from HEAD {doc['git']}, "
                         f"or a pinned file is untracked); commit first")
    if fresh_sha != doc["fresh_receipt_sha256"]:
        raise SystemExit(f"round34: the launch input fresh receipt sha256 {fresh_sha} is not the manifest's "
                         f"{doc['fresh_receipt_sha256']}")
    have = present_receipts()
    check_committed(have, set(doc["receipts"]) & set(have))      # a missing bound receipt: derive differs below
    if diff := derive_failures(doc, have):
        raise SystemExit(f"round34: the manifest's {diff} are not the ones the committed receipts give now")


# ------------------------------------------------------------------------------------------------ the launch ledger
def committed(path: Path, ref: str = "HEAD") -> bytes | None:
    """`path`'s bytes in commit `ref` of the git repository holding it, None when that commit has no such file. The one
    reader of committed evidence (the receipts a check binds, the launch ledger): what a launch, a certificate or an
    export attests is in a commit, never only in a working tree. SystemExit when there is no such repository or
    commit."""
    path = Path(path).absolute()
    cwd = next(p for p in path.parents if p.is_dir())
    git = ["git", "-C", str(cwd)]
    if subprocess.run([*git, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"], capture_output=True).returncode:
        raise SystemExit(f"round34: no git commit {ref} in the repository holding {path}")
    got = subprocess.run([*git, "cat-file", "blob", f"{ref}:./{os.path.relpath(path, cwd)}"], capture_output=True)
    return got.stdout if got.returncode == 0 else None


def fetch() -> None:
    """AUTH_REF brought up to date from its remote, fast-forward only. SystemExit when that fails (no network, or the
    shared branch was rewritten). Only a reservation and a first launch need the network."""
    remote, branch = AUTH_REF.split("/", 1)
    try:
        got = subprocess.run(["git", "-C", str(LEDGER.parent), "fetch", "--quiet", remote,
                              f"refs/heads/{branch}:refs/remotes/{AUTH_REF}"], capture_output=True, text=True,
                             timeout=300)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise SystemExit(f"round34: git fetch of {AUTH_REF} failed ({e})")
    if got.returncode:
        raise SystemExit(f"round34: git fetch of {AUTH_REF} failed ({got.stderr.strip()[:300]}); a reservation and a "
                         f"first launch read the launch ledger published there")


def ledger_committed() -> bool:
    """The working tree's launch ledger is HEAD's bytes (absent from both counts)."""
    return (LEDGER.read_bytes() if LEDGER.exists() else None) == committed(LEDGER)


def ledger_rows(ref: str = AUTH_REF) -> list[dict]:
    """The launch ledger's rows in commit `ref` ([] when it has none). SystemExit when the working tree's ledger is not
    HEAD's (an uncommitted row) or the ledger is malformed."""
    if not ledger_committed():
        raise SystemExit(f"round34: {LEDGER} has uncommitted changes, so its launch rows are not committed; commit and "
                         f"push it first")
    raw = committed(LEDGER, ref)
    if raw is None:
        return []
    try:
        lines = [ln.split("\t") for ln in raw.decode().splitlines()]
    except UnicodeDecodeError:
        lines = []
    if not lines or lines[0] != list(LEDGER_COLUMNS) or any(len(x) != len(LEDGER_COLUMNS) for x in lines):
        raise SystemExit(f"round34: {LEDGER} at {ref} is not a launch ledger with columns {LEDGER_COLUMNS}")
    return [dict(zip(LEDGER_COLUMNS, x)) for x in lines[1:]]


def launch_identity(key: str, ref: str = AUTH_REF) -> dict | None:
    """The stage key's launch identity in commit `ref`: its last ledger row, after every row of the key is checked to
    name one host and one OUT (a manifest may be replaced on that OUT only before it records a game). None when
    unlaunched. A reservation and a first launch need it whole; a resume and certification need only their own row
    (`own_row`), so a losing row pushed later cannot strand an OUT that played."""
    rows = [r for r in ledger_rows(ref) if r["key"] == key]
    if len({(r["host"], r["out"]) for r in rows}) > 1:
        raise SystemExit(f"round34: {LEDGER} names {key} on more than one host or OUT "
                         f"{sorted({(r['host'], r['out']) for r in rows})} at {ref}; one launch identity per stage")
    return rows[-1] if rows else None


def own_row(key: str, host: str, out: str, ref: str = AUTH_REF) -> dict | None:
    """The last ledger row in commit `ref` of the key on `host` whose OUT is the resolved path `out`, None when there is
    none."""
    return next((r for r in reversed(ledger_rows(ref)) if (r["key"], r["host"], r["out"]) == (key, host, out)), None)


def published_row(key: str, host: str, name: str, sha: str) -> dict | None:
    """For certification (a copied OUT is known by its basename `name`): the row at AUTH_REF that is the last row of its
    own OUT path among the key's rows on `host` with that basename and names the manifest `sha`; None otherwise."""
    last = {r["out"]: r for r in ledger_rows() if r["key"] == key and r["host"] == host and Path(r["out"]).name == name}
    return next((r for r in last.values() if r["manifest_sha256"] == sha), None)


def never_played(out: Path) -> bool:
    """OUT has recorded no game and was never finished, capped or found invalid: its manifest may still be replaced."""
    out = Path(out)
    return wd.ckpt_newlines(out) == 0 and not any((out / n).exists() for n in ("done.json", wd.CAPPED, "invalid.json"))


def reserve(out: Path, key: str, host: str, sha: str) -> None:
    """At `manifest`: append (key, host, OUT, manifest sha256) to the launch ledger, on top of the ledger published at
    AUTH_REF (fetched now). Refused while this checkout's ledger is not AUTH_REF's (not pulled, or a reservation whose
    push was rejected), when the key is on the ledger under another host or OUT, or when its OUT has recorded a game
    under another manifest. The coordinator commits and pushes the row before `run`."""
    fetch()
    if committed(LEDGER) != committed(LEDGER, AUTH_REF):
        raise SystemExit(f"round34: this checkout's committed {LEDGER.name} is not {AUTH_REF}'s; pull first, or drop a "
                         f"reservation commit whose push was rejected (a launch identity counts once published there)")
    out_abs = str(Path(out).resolve())
    row = launch_identity(key)
    if row is not None and (row["host"], row["out"]) != (host, out_abs):
        raise SystemExit(f"round34: {key} was launched already as {row['host']}:{row['out']} ({LEDGER}); one launch "
                         f"identity per stage across OUTs and hosts, and a resume reopens that OUT")
    if row is not None and row["manifest_sha256"] == sha:
        return
    if row is not None and not never_played(out):
        raise SystemExit(f"round34: {out} has recorded games under manifest {row['manifest_sha256']}; a resume keeps it")
    old = LEDGER.read_bytes() if LEDGER.exists() else ("\t".join(LEDGER_COLUMNS) + "\n").encode()
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    tmp = LEDGER.with_name(f".{LEDGER.name}.tmp")        # all or nothing: never a torn row
    with open(tmp, "wb") as f:
        f.write(old + f"{key}\t{host}\t{out_abs}\t{sha}\t{wd.utc(time.time())}\n".encode())
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, LEDGER)


def write_manifest(out: Path, doc: dict, fresh_sha: str | None = None) -> str:
    """Admit `doc`, pin it as OUT/manifest.json, then reserve its stage key on the launch ledger (`reserve`). The pin
    comes first, so a stop between the two is retried with the same inputs; a pin alone never admits (`admit` needs the
    published row). A different pin already on OUT is replaced only while OUT has recorded no game (a deferred first
    launch). Returns its sha256."""
    check_manifest(doc, fresh_sha)
    out, key = Path(out), key_of(doc["stage"], doc["host_key"])
    text = json.dumps(doc, indent=1, sort_keys=True) + "\n"
    sha = hashlib.sha256(text.encode()).hexdigest()
    pin = out / "manifest.json"
    if pin.exists() and pin.read_text() != text and not never_played(out):
        raise SystemExit(f"{pin}: a different manifest is pinned here and OUT has recorded games; resume it")
    if not pin.exists() or pin.read_text() != text:
        out.mkdir(parents=True, exist_ok=True)
        tmp = out / "manifest.json.tmp"
        tmp.write_text(text)
        os.replace(tmp, pin)
    reserve(out, key, doc["host_key"], sha)
    return sha


def admit(out: Path, sha256: str, fresh_sha: str | None = None) -> dict:
    """OUT/manifest.json with the logged sha256, admitted, and its launch row: this host, this OUT and this manifest.
    A first launch (OUT has recorded no game) needs the stage key's whole launch identity to be that row both in this
    checkout (HEAD) and, fetched now, at AUTH_REF, so a reservation whose push was rejected, or a second identity
    pushed anyway, never launches. A resume of a played OUT needs no network: its own row at AUTH_REF as this checkout
    last fetched or pushed it (published when the OUT first launched; a row never published is never there)."""
    pin = Path(out) / "manifest.json"
    if not pin.exists():
        raise SystemExit(f"{pin}: no manifest (round34_run.py manifest writes it)")
    if R.manifest_sha(out) != sha256:
        raise SystemExit(f"{pin}: sha256 {R.manifest_sha(out)} is not the logged {sha256}")
    doc = json.loads(pin.read_text())
    check_manifest(doc, fresh_sha)
    key, want = key_of(doc["stage"], doc["host_key"]), (doc["host_key"], str(Path(out).resolve()), sha256)
    first = never_played(out)
    for ref in ("HEAD", AUTH_REF) if first else (AUTH_REF,):
        if first and ref == AUTH_REF:
            fetch()
        row = launch_identity(key, ref) if first else own_row(key, *want[:2], ref)
        if row is None or (row["host"], row["out"], row["manifest_sha256"]) != want:
            raise SystemExit(f"round34: the launch ledger {LEDGER} at {ref} names {key} as {row}, not {want}; one "
                             f"launch identity per stage, published at {AUTH_REF} (round34_run.py manifest reserves "
                             f"it; commit and push it)")
    return doc


# ------------------------------------------------------------------------------------------------ measurement
RSS_INTERVAL = 10.0


def pool_rss_kb(ps_text: str, pids) -> list[int]:
    """The RSS (KB, `ps -A -o pid=,ppid=,rss=`) of the live pool worker processes `pids` only: never the
    multiprocessing resource tracker, the sampler's own `ps`, or any other child of the driver; an exited worker not
    yet reaped (RSS 0) is not a live one."""
    want = {str(p) for p in pids}
    out = []
    for line in ps_text.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] in want and int(parts[2]) > 0:
            out.append(int(parts[2]))
    return out


def proc_table() -> str:
    """Linux: `ps -A -o pid=,ppid=,rss=`'s lines (RSS in KB) read from /proc/<pid>/status, no subprocess."""
    lines = []
    for d in Path("/proc").iterdir():
        if d.name.isdigit():
            try:
                f = dict(ln.split(":", 1) for ln in (d / "status").read_text().splitlines() if ":" in ln)
            except OSError:                              # the process ended while being read
                continue
            rss = f.get("VmRSS", "0 kB").split()[0]
            lines.append(f"{d.name} {f['PPid'].strip()} {rss}")
    return "\n".join(lines) + "\n"


def peak_bytes(ps_max_kb: int, ru_maxrss: int, platform: str) -> int:
    """Section 13 item 3: the larger of the sampled `ps` peak (KB on both hosts) and RUSAGE_CHILDREN's ru_maxrss after
    the pool joins (bytes on macOS, KB on Linux), in bytes."""
    return max(ps_max_kb * 1024, ru_maxrss * (1 if platform == "darwin" else 1024))


def swap_used_gb(platform: str, text: str) -> Fraction:
    """Swap in use, in machine.py's GB (2^30 bytes): /proc/meminfo's SwapTotal - SwapFree on Linux; `sysctl -n
    vm.swapusage`'s `used = <n>M` on macOS."""
    if platform == "darwin":
        used = text.split("used =", 1)[1].split()[0]
        scale = {"K": Fraction(1, 2**20), "M": Fraction(1, 1024), "G": Fraction(1)}[used[-1]]
        return Fraction(used[:-1]) * scale
    kb = {ln.split(":")[0]: int(ln.split()[1]) for ln in text.splitlines() if ln.startswith(("SwapTotal", "SwapFree"))}
    return Fraction(kb["SwapTotal"] - kb["SwapFree"], 2**20)


def read_swap() -> str | None:
    """This host's swap in use (GB) as a decimal string, None when it cannot be read (never fails a run)."""
    try:
        if sys.platform == "darwin":
            text = subprocess.run(["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True, check=True).stdout
        else:
            text = Path("/proc/meminfo").read_text()
        return dec(swap_used_gb(sys.platform, text))
    except Exception:                                    # noqa: BLE001  (a reading, never a reason to stop)
        return None


def memory_reading() -> dict:
    import machine
    try:
        avail = machine.available_memory_gb()
    except Exception:                                    # noqa: BLE001
        avail = None
    return {"available_gb": None if avail is None else str(avail), "swap_used_gb": read_swap()}


class RssSampler:
    """Samples the pool workers' RSS every RSS_INTERVAL s, by their PIDs, from the moment the pool's workers exist
    (`start`, called by round33_run.play once every chunk is submitted) until after the pool joins (`stop`), in a
    thread of the driver (the pool starts its workers by spawn: no fork while this thread runs). Any failure only
    marks the reading uncovered: measurement never stops a run."""

    def __init__(self, interval: float = RSS_INTERVAL):
        self.interval, self.max_kb, self.samples, self.max_gap, self.errors = interval, 0, 0, 0.0, []
        self.worker_samples = 0                           # samples that saw at least one pool worker
        self.alive = 0                                    # pool workers seen by the latest sample
        self.pids: frozenset[int] = frozenset()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._last = None

    def sample(self) -> None:
        """One reading of the pool workers' RSS: /proc on Linux; `ps` on macOS, its output in a temporary file."""
        import tempfile
        try:
            if sys.platform == "darwin":
                with tempfile.TemporaryFile("w+") as f:
                    subprocess.run(["ps", "-A", "-o", "pid=", "-o", "ppid=", "-o", "rss="], stdout=f, stderr=subprocess.DEVNULL,
                                   stdin=subprocess.DEVNULL, check=True, timeout=30)
                    f.seek(0)
                    text = f.read()
            else:
                text = proc_table()
            kids = pool_rss_kb(text, self.pids)
            self.alive = len(kids)
            self.worker_samples += bool(kids)
            self.max_kb = max([self.max_kb, *kids])
            now = time.monotonic()
            self.max_gap = max(self.max_gap, now - self._last)
            self._last = now
            self.samples += 1
        except Exception as e:                           # noqa: BLE001
            self.errors.append(f"{type(e).__name__}: {e}"[:200])

    def _loop(self) -> None:
        self.sample()
        while not self._stop.wait(self.interval):
            self.sample()

    def start(self, pids) -> "RssSampler":
        """Sample the worker processes `pids` (the pool's, once they exist)."""
        self.pids = frozenset(pids)
        self._last = time.monotonic()                     # a gap counts from the start, so a stuck sample shows
        self._thread.start()
        return self

    def stop(self, joined: bool) -> dict:
        """The segment's reading. `joined`: the pool finished and joined, so RUSAGE_CHILDREN holds every worker.
        Covered only when the sampler saw a pool worker, sampled without a gap over 2 intervals through the workers'
        exit (the last sample, after the join, sees none alive), and both readings succeeded."""
        started = self._thread.is_alive() or self._last is not None
        if started:
            self._stop.set()
            self._thread.join(60)
            self.sample()
        try:
            import resource
            ru = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        except Exception as e:                           # noqa: BLE001
            ru, self.errors = None, [*self.errors, f"getrusage: {e}"]
        peak = None if ru is None else peak_bytes(self.max_kb, ru, sys.platform)
        covered = joined and started and not self.errors and ru is not None and self.samples >= 2 \
            and self.worker_samples >= 1 and self.alive == 0 and self.max_gap <= 2 * self.interval
        return {"ps_max_kb": self.max_kb, "ru_maxrss": ru, "ru_unit": "bytes" if sys.platform == "darwin" else "KB",
                "peak_bytes": peak, "m_gb": None if peak is None else dec(Fraction(peak, 2**30)), "samples": self.samples,
                "worker_samples": self.worker_samples, "pool_pids": len(self.pids), "alive_at_stop": self.alive,
                "max_gap_s": round(self.max_gap, 3), "errors": self.errors, "covered": covered}


def line_failures(lab: str, job: tuple, i: int, line: bytes, host: str, digest: str) -> list[str]:
    """Line `i` (from 0) of a chunk's checkpoint as the completion scan checks it: the deal dispatched at that position
    of the chunk, as an exact integer (a line past the chunk's deals is extra), and the game valid on the launch `host`
    (round34_check.game_failures: its identity pins and wheel, no masked action, no dead end, no truncation). Never
    raises: a malformed line is a failure."""
    import round34_check as c34
    try:
        g = json.loads(line)
        deal = g["row"]["seed"]
    except Exception as e:                               # noqa: BLE001
        return [f"{lab} line {i + 1}: malformed checkpoint line ({type(e).__name__}: {e})"[:300]]
    want = job[3][i] if i < len(job[3]) else None
    if type(deal) is not int or deal != want:
        return [f"{lab} line {i + 1}: deal {deal!r} is not the chunk's dispatched deal {want!r}"]
    return c34.game_failures(f"{job[0]} deal {deal}", job[0], g, digest, host)


def chunk_failures(path: Path, job: tuple, start: int, host: str, digest: str) -> list[str]:
    """The games one chunk recorded now (its checkpoint's complete lines from `start` on), each by `line_failures`:
    round33_run.play_chunk's `check`, run in the worker after run_job returns, so a recorded invalid or misplaced game
    sets the pool's stop flag before that worker can start another game."""
    raw = Path(path).read_bytes() if Path(path).exists() else b""
    lines = raw.split(b"\n")[:-1]
    return [m for i in range(start, len(lines)) for m in line_failures(Path(path).name, job, i, lines[i], host, digest)]


def game_check(doc: dict):
    """The per-chunk check the pool's workers run, pickled by reference to the module `round34_run` (also when this
    file runs as __main__), the path the tests and the end-to-end check ran."""
    import functools

    import round34_check as c34
    import round34_run
    return functools.partial(round34_run.chunk_failures, host=doc["host_key"], digest=c34.approved_v2())


class LineWatch:
    """The driver's look at the recorded games (`round33_run.play`'s `poll`), beside the workers' own check at each game
    boundary (`game_check`): at every look, each checkpoint line completed since the last look is checked by
    `line_failures` against its chunk's dispatched deal at that position. Lines already on disk at the start passed the
    resume preflight. Returns the failures (a malformed line or a file of no chunk is one)."""

    def __init__(self, out: Path, doc: dict):
        import round34_check as c34
        self.dir, self.host, self.digest = Path(out) / "ckpt", doc["host_key"], c34.approved_v2()
        self.jobs = {f"{job[0]}_{job[1]}{tag}.jsonl": job for job, tag in R.chunks(doc)}
        self.seen = {f.name: (f.stat().st_size, f.read_bytes().count(b"\n")) for f in self.dir.glob("*.jsonl")} \
            if self.dir.is_dir() else {}

    def __call__(self) -> list[str]:
        bad = []
        for f in sorted(self.dir.glob("*.jsonl")) if self.dir.is_dir() else []:
            (off, n), size = self.seen.get(f.name, (0, 0)), f.stat().st_size
            if size <= off:
                continue
            with open(f, "rb") as fh:
                fh.seek(off)
                got = fh.read(size - off)
            end = got.rfind(b"\n")
            if end < 0:
                continue                                  # a line still being written
            lines = got[:end].split(b"\n")
            job = self.jobs.get(f.name)
            for i, line in enumerate(lines, n):
                bad += [f"{f.name}: a checkpoint of no chunk of this manifest"] if job is None else \
                    line_failures(f.name, job, i, line, self.host, self.digest)
            self.seen[f.name] = (off + end + 1, n + len(lines))
        return bad


TIMINGS = "timings"                                      # OUT/timings/<segment>.jsonl: each finished chunk's timing


class TimingLog:
    """Each finished chunk's (agent, tag, end-to-end worker-s, games played now) appended to OUT/timings/<segment>.jsonl
    as the chunk finishes (flushed and synced), so a segment stopped by its watchdog keeps the timings of its
    finished chunks for the pricing (prereg 10)."""

    def __init__(self, out: Path, segment: int, timings: list):
        self.path, self.timings, self.n = Path(out) / TIMINGS / f"{segment}.jsonl", timings, 0

    def __call__(self) -> None:
        new = self.timings[self.n:]
        if not new:
            return
        self.path.parent.mkdir(exist_ok=True)
        with open(self.path, "a") as f:
            f.write("".join(json.dumps([a, tag, round(sec, 3), n]) + "\n" for a, tag, sec, n in new))
            f.flush()
            self.n += len(new)                            # written: a retry after a failed sync never writes them twice
            os.fsync(f.fileno())


def all_timings(out: Path) -> list[list]:
    """Every timed chunk of every segment of OUT (OUT/timings/*.jsonl; a torn last line is dropped), games played > 0,
    in segment order."""
    rows = []
    for f in sorted((Path(out) / TIMINGS).glob("*.jsonl"), key=lambda x: int(x.stem)) \
            if (Path(out) / TIMINGS).is_dir() else []:
        for line in f.read_text().split("\n")[:-1]:
            try:
                a, tag, sec, n = json.loads(line)
            except (ValueError, TypeError):
                continue
            if isinstance(a, str) and isinstance(tag, str) and type(sec) in (int, float) and math.isfinite(sec) \
                    and type(n) is int and n > 0:            # a malformed row is no sample (the game stays untimed)
                rows.append([a, tag, sec, n])
    return rows


# ------------------------------------------------------------------------------------------------ the run
def cached_line_failures(lab: str, g, name: str, want: dict, doc: dict, digest: str) -> list[str]:
    """One cached checkpoint line before any worker plays: the exact thresholds and identity `run_job` resumes on
    (`want`: {"thresholds", "identity", "streams"}; any other identity makes run_job stop the chunk), the stream shape it
    requires (event lists, the arm's recorder streams, the Round 29 hand-event steps), and the game's validity on the
    manifest's host (round34_check.game_failures: its pins and wheel, no masked action, no dead end, no truncation).
    Never raises: a malformed line is a failure."""
    import round34_check as c34
    import rust_shop_panel as rsp
    if not isinstance(g, dict) or not isinstance(g.get("identity"), dict) or not isinstance(g.get("row"), dict):
        return [f"{lab}: malformed line (no identity or row object)"]
    bad = []
    try:
        if g.get("thresholds") != want["thresholds"] or g["identity"] != want["identity"]:
            bad.append(f"{lab}: mismatched thresholds or model identity (not the line run_job resumes on this host: "
                       f"{sorted(k for k in set(g['identity']) | set(want['identity']) if g['identity'].get(k) != want['identity'].get(k))})")
        if not all(isinstance(g.get(k), list) for k in ("events", "hand_events", *want["streams"])):
            bad.append(f"{lab}: cached without its event or recorder streams")
        if type(g.get("seconds")) not in (int, float) or not math.isfinite(g["seconds"]):
            bad.append(f"{lab}: seconds {g.get('seconds')!r} is not the finite number run_job sums")
        bad += rsp.round29_hand_step_failures(lab, g)
        bad += c34.game_failures(lab, name, g, digest, doc["host_key"])
    except Exception as e:                               # noqa: BLE001  (a malformed line refuses, never crashes)
        bad.append(f"{lab}: malformed line ({type(e).__name__}: {e})"[:300])
    return bad


def resume_failures(out: Path, doc: dict) -> list[str]:
    """Before any worker plays, every checkpoint under OUT/ckpt against the manifest's chunks: no file outside them
    (extra), no torn or unreadable line, no deal twice in a file (duplicate), a file's deals a prefix of its chunk's
    deals in order (more lines than the chunk is extra), and every line the one run_job resumes, valid on the
    manifest's host (`cached_line_failures`; mismatched)."""
    from dataclasses import asdict

    import round34_check as c34
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    d = Path(out) / "ckpt"
    if not d.exists():
        return []
    want = {f"{job[0]}_{job[1]}{tag}.jsonl": job for job, tag in R.chunks(doc)}
    th, bad, idents = asdict(rss.THRESHOLDS), [], {}
    digest = c34.approved_v2()
    for f in sorted(d.iterdir()):
        if f.name not in want or not f.is_file():
            bad.append(f"{f}: extra, not a checkpoint of this manifest's chunks")
            continue
        raw, job = f.read_bytes(), want[f.name]
        if raw and not raw.endswith(b"\n"):
            bad.append(f"{f}: torn last line")
            continue
        if job[0] not in idents:
            try:
                path, flags = rsp.agent_row(job[0])
                idents[job[0]] = {"thresholds": th, "identity": rsp.identity(path, flags, job[1]),
                                  "streams": rsp.arm_streams(job[1], flags)}
            except BaseException as e:                   # noqa: BLE001  (a missing model refuses the resume)
                idents[job[0]] = f"{job[0]}: its resume identity cannot be computed ({type(e).__name__}: {e})"[:300]
        if isinstance(idents[job[0]], str):
            bad.append(f"{f}: {idents[job[0]]}")
            continue
        seeds = []
        for i, line in enumerate(raw.decode(errors="replace").split("\n")[:-1], 1):
            try:
                g = json.loads(line)
                seed = g["row"]["seed"]
            except (ValueError, KeyError, TypeError):
                bad.append(f"{f} line {i}: torn or unreadable")
                break
            if type(seed) is not int:                    # run_job keys its cache by the line's own value
                bad.append(f"{f} line {i}: deal {seed!r} is not an integer (run_job would replay it)")
                break
            seeds.append(seed)
            bad += cached_line_failures(f"{f} line {i}", g, job[0], idents[job[0]], doc, digest)
        if len(set(seeds)) != len(seeds):
            bad.append(f"{f}: a deal twice (duplicate)")
        elif seeds != list(job[3])[:len(seeds)]:
            bad.append(f"{f}: deals {seeds[:5]} are not a prefix of the chunk's {list(job[3])[:5]} (extra or mismatched)")
    return bad


def verify(out: Path, doc: dict, data: dict) -> list[str]:
    """The finished stage before results.json: finalize_panel's list check (results and checkpoints against the pinned
    lists and the stage's committed list files), the joker reorder rule, and every game's validity and identity on this
    host (round34_check.scan_output)."""
    import ao_check
    import finalize_panel
    import round34_check as c34
    import rust_scripted_shop as rss
    finalize_panel.list_pairs(Path(out), data, [rss.round34_list_path(n) for n in STAGES[doc["stage"]].lists])
    return ao_check.failures(data) + c34.scan_output(Path(out), doc["deals"]["lists"], doc["host_key"])["failures"]


def run(out: Path, sha256: str, fresh_sha: str | None = None) -> dict:
    """Admit, refuse a bad resume, play (resuming) under the stage's Round 34 admission, verify, then write
    results.json and done.json as round33_run.run does (done.json renamed in only while the watchdog is this driver's
    parent; the done.json of a segment that did not exit 0, stopped or crashed after writing it, is re-verified under
    the next segment, which alone can certify). Each segment whose pool joins
    records its peak worker RSS in OUT/rss/<segment>.json."""
    from dataclasses import asdict

    import machine
    import rust_scripted_shop as rss
    out = Path(out)
    for name, why in ((wd.CAPPED, "a capped stage never starts again"), ("invalid.json", "an unresolved stage never "
                                                                                          "starts again")):
        if (out / name).exists():
            raise SystemExit(f"round34: {out / name} exists; {why}")
    if os.environ.get(wd.ENV) is None:
        raise SystemExit("round34: every stage starts only under round33_watchdog.py with its manifest's caps")
    segment = R.watchdog_segment()
    if (out / "done.json").exists():
        seg = json.loads((out / "done.json").read_text()).get("segment")
        if type(segment) is not int or type(seg) is not int or seg >= segment or \
                any(r["event"] == "exit" and r["segment"] == str(seg) and r["code"] == "0"
                    for r in wd.read_ledger(out).rows):
            raise SystemExit(f"round34: {out / 'done.json'} exists from segment {seg!r}, which exited 0; a finished "
                             f"stage is never run again (round34_run.py certify)")
        print(f"round34: re-verifying the interrupted segment {seg}'s done.json under segment {segment}", flush=True)
    doc = admit(out, sha256, fresh_sha)
    watchdog_pid = R.check_watchdog(out, doc)
    key = key_of(doc["stage"], doc["host_key"])
    if bad := resume_failures(out, doc):
        raise SystemExit("round34: refusing to resume:\n  " + "\n  ".join(bad))
    have = present_receipts()
    window = window_check(doc, launch_inputs(None), {k: have[k] for k in doc["receipts"]}, wd.ckpt_newlines(out) == 0)
    os.environ[rss.ROUND34_ADMISSION_ENV] = json.dumps(doc["admission"], sort_keys=True)
    games = sum(len(v) for v in doc["deals"]["lists"].values())
    print(f"round34 run {key}: {games} games on {doc['workers']} workers; manifest {sha256}; [machine] "
          f"{machine.summary()}", flush=True)
    mem0, timings = memory_reading(), []
    watch, log = LineWatch(out, doc), TimingLog(out, segment, timings)

    def poll() -> list[str]:
        log()
        return watch()
    t0 = time.perf_counter()
    sampler, joined = RssSampler(), False
    try:
        results, worker_s, played = R.play(out, doc, timings, started=lambda pool: sampler.start(pool._processes),
                                           poll=poll, context="spawn", check=game_check(doc))
        joined = True
    finally:
        reading = sampler.stop(joined)
        log()
    (out / "rss").mkdir(exist_ok=True)
    R.write_atomic(out, f"rss/{segment}.json", json.dumps({**reading, "segment": segment}, indent=1) + "\n")
    t1 = time.perf_counter()
    data = {"thresholds": asdict(rss.THRESHOLDS), "seed_offset": None, "n": games,
            "deal_list_sha256": doc["deals"]["list_sha256"],
            "round34": {"tool": TOOL, "stage": doc["stage"], "key": key, "manifest_sha256": sha256}, "results": results}
    if bad := verify(out, doc, data):
        R.write_atomic(out, "invalid.json", json.dumps({"problems": bad}, indent=1) + "\n")
        raise SystemExit("round34: the finished stage fails its checks:\n  " + "\n  ".join(bad[:20]))
    text = json.dumps(data)
    (out / "results.json").unlink(missing_ok=True)
    R.write_atomic(out, "results.json", text)
    ck = R.ckpt_sha256(out)
    size = wd.tree_bytes(out)
    finished = time.perf_counter()
    ws, wpg = R.worker_time(worker_s, played)
    done = {"manifest_sha256": sha256, "stage": doc["stage"], "key": key, "games": games, "played": played,
            "results_sha256": hashlib.sha256(text.encode()).hexdigest(), "validity": [], "ao_check": "pass",
            "ckpt_sha256": ck, "ckpt_set_sha256": R.ckpt_set_sha256(ck), "segment": segment, "cached": games - played,
            "workers": doc["workers"], "chunks": len(R.chunks(doc)), "wall_seconds": round(finished - t0, 3),
            "finish_seconds": round(finished - t1, 3), "worker_seconds": ws, "worker_s_per_game": wpg,
            "timings": all_timings(out), "rss": reading,
            "memory": {"start": mem0, "end": memory_reading()}, "bytes": size, "bytes_per_game": round(size / games, 1),
            "results_bytes": (out / "results.json").stat().st_size, "ckpt_bytes": wd.tree_bytes(out / "ckpt"),
            "machine": machine.summary(), "window": window}
    R.write_atomic(out, "done.json", json.dumps(done, indent=1, sort_keys=True) + "\n", watchdog_pid)
    print(f"round34 done: {json.dumps({k: v for k, v in done.items() if k not in ('ckpt_sha256', 'timings')})}",
          flush=True)
    return done


def certify(out: Path) -> dict:
    """OUT certified, else SystemExit: no capped.json or invalid.json; OUT's manifest carries the frozen stage pins
    (`check_static`: lists, arm, models, host, wheel, chunking, caps); its balance, factor, caps and price derived
    again from the receipts it bound, committed at those sha256s (`check_bindings`); done.json bound to OUT's Round 34
    manifest, the
    results bytes and the exact checkpoint set, with no validity problem and ao_check "pass"; the committed launch
    ledger published at AUTH_REF (and committed here) names this host, OUT (by basename: a copied OUT certifies in
    another checkout) and manifest for its stage key; and the producing watchdog segment's successful exit is the watchdog ledger's last row within both caps, kept
    under the manifest host's rule, with its checkpoint lines equal to the complete listed game count
    (round33_run.certified_ledger). Reads OUT, the committed receipts and the launch ledger. Returns what a receipt
    binds."""
    out = Path(out)
    for name, why in ((wd.CAPPED, "capped"), ("invalid.json", "unresolved")):
        if (out / name).exists():
            raise SystemExit(f"round34: {out / name} exists; {out} is {why}, never certified")
    if not (out / "done.json").exists():
        raise SystemExit(f"round34: {out} has no done.json; not finished")
    raw = (out / "done.json").read_bytes()
    done, man, msha = json.loads(raw), json.loads((out / "manifest.json").read_text()), R.manifest_sha(out)
    check_static(man)                                    # the frozen stage pins, before anything is attested
    key = key_of(man["stage"], man["host_key"])
    games = sum(len(v) for v in man["deals"]["lists"].values())
    if done.get("manifest_sha256") != msha or (done.get("stage"), done.get("key")) != (man["stage"], key):
        raise SystemExit(f"round34: done.json is not bound to OUT's manifest {msha} ({key})")
    ck = R.ckpt_sha256(out)
    if done.get("ckpt_sha256") != ck or done.get("ckpt_set_sha256") != R.ckpt_set_sha256(ck):
        raise SystemExit(f"round34: the checkpoints under {out / 'ckpt'} are not the ones done.json binds")
    import raw_files
    results = raw_files.read_bytes(out / "results.json")
    if done.get("results_sha256") != hashlib.sha256(results).hexdigest():
        raise SystemExit("round34: done.json's results_sha256 is not results.json's bytes")
    if done.get("validity") != [] or done.get("ao_check") != "pass" or done.get("games") != games:
        raise SystemExit(f"round34: done.json records validity {done.get('validity')}, ao_check {done.get('ao_check')} "
                         f"and {done.get('games')} of {games} games")
    if published_row(key, man["host_key"], out.resolve().name, msha) is None:
        raise SystemExit(f"round34: the launch ledger {LEDGER} at {AUTH_REF} does not name this OUT and manifest for "
                         f"{key} as the last row of its OUT")
    check_bindings(man, present_receipts())              # the caps and factor again from the bound committed receipts
    if type(done.get("segment")) is not int:
        raise SystemExit("round34: done.json names no watchdog segment; a stage certifies only by its producing one")
    rows = R.certified_ledger(out, done["segment"], man["caps"], games)
    if rows[-1]["rule"] != man["host_key"]:
        raise SystemExit(f"round34: {out / wd.LEDGER} was kept under the {rows[-1]['rule']} rule, the manifest's host "
                         f"is {man['host_key']}")
    return {"key": key, "manifest": man, "manifest_sha256": msha, "done": done,
            "done_sha256": hashlib.sha256(raw).hexdigest(), "ckpt_set_sha256": done["ckpt_set_sha256"],
            "results_sha256": done["results_sha256"],
            "ledger_sha256": hashlib.sha256((out / wd.LEDGER).read_bytes()).hexdigest(), "active": rows[-1]["active"],
            "peak_bytes": max(int(r["bytes"]) for r in rows),
            "segments": sorted({int(r["segment"]) for r in rows if r["event"] == "spawn"})}


def rss_over_segments(out: Path, segments: list[int]) -> dict:
    """m over a stage's watchdog segments (each writes OUT/rss/<segment>.json once its pool has joined): the largest
    recorded peak, and `covered` only when every segment has a covered reading through worker exit. A segment with no
    reading (killed with its pool, deferred or refused before any pool, or a file lost in a copy) leaves the coverage
    incomplete: the override then falls back to machine.py's count (prereg 13 item 3)."""
    readings = {}
    for s in segments:
        p = Path(out) / "rss" / f"{s}.json"
        try:
            readings[s] = json.loads(p.read_text()) if p.exists() else None
        except ValueError:
            readings[s] = None
    good = {s: r for s, r in readings.items() if isinstance(r, dict) and type(r.get("peak_bytes")) is int}
    peak = max((r["peak_bytes"] for r in good.values()), default=None)
    return {"peak_bytes": peak, "m_gb": None if peak is None else dec(Fraction(peak, 2**30)),
            "covered": bool(segments) and all(s in good and good[s].get("covered") is True for s in segments),
            "segments": {str(s): r for s, r in readings.items()}}


# ------------------------------------------------------------------------------------------------ CLI
def launch_inputs(requested: int | None) -> dict:
    """The worker rule's readings (machine.py's line, its count and available memory, swap), from one memory reading:
    machine.py's count is recomputed from the same available memory (machine.recommended_workers' formula), so the
    count and the memory rule never see two readings."""
    import machine
    avail = machine.available_memory_gb()
    count = max(1, min(machine.physical_cores(), int((avail - machine.RESERVE_GB) // machine.PER_WORKER_GB)))
    return {"machine": machine.summary(), "machine_workers": count, "available_gb": str(avail),
            "swap_used_gb": read_swap(), "requested": requested}


def window_check(doc: dict, reading: dict, have: dict, initial: bool) -> dict:
    """Section 10's worker rule in the current Mac window (Linux: machine.py's count, pinned at the manifest), before
    any worker starts. The first launch (no game recorded yet) needs the rule to give the manifest's W now, so its
    price and caps, computed at that W, are the window's; a resume keeps W and the other pinned inputs and needs the
    window to support W (the rule gives W or more). Otherwise SystemExit: wait for a window (or, before any game,
    write the manifest again). Returns the current rule."""
    if doc["host_key"] != "mac":
        return {}
    rule = workers_rule(doc["stage"], "mac", {**reading, "requested": None}, have)
    w, now = doc["workers"], rule["workers"]
    if (initial and now != w) or now < w:
        raise SystemExit(f"round34: deferred: the worker rule gives W={now} in this window ({reading['machine']}; "
                         f"available {reading['available_gb']} GB), the manifest W={w}; "
                         + ("wait for a window where it gives W, or write the manifest again on this OUT"
                            if initial else "a resume keeps W; wait for a window that supports it"))
    return rule


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("manifest", help="derive, admit and pin OUT/manifest.json; print the watchdog command")
    m.add_argument("--out", required=True, type=Path)
    m.add_argument("--stage", required=True, choices=list(STAGES))
    m.add_argument("--workers", type=int, default=None, help="must equal the worker rule's count when given")
    r = sub.add_parser("run", help="admit OUT's manifest, play every game (resuming), write results.json and done.json")
    r.add_argument("--out", required=True, type=Path)
    r.add_argument("--manifest-sha256", required=True, help="the logged sha256 of OUT/manifest.json")
    for q in (m, r):
        q.add_argument("--fresh-receipt-sha256", default=None, help="panel: the logged sha256 of receipts/fresh.json")
    c = sub.add_parser("certify", help="exit 0 only for a certified OUT (prints what a receipt binds)")
    c.add_argument("--out", required=True, type=Path)
    pr = sub.add_parser("price", help="print the fresh price inputs and result from the committed receipts")
    pr.add_argument("--workers", required=True, type=int)
    a = p.parse_args(argv)
    if a.cmd == "manifest":
        doc = build_manifest(a.stage, launch_inputs(a.workers), a.fresh_receipt_sha256)
        sha = write_manifest(a.out, doc, a.fresh_receipt_sha256)
        print(json.dumps({k: doc[k] for k in ("stage", "host_key", "workers", "workers_rule", "caps", "receipts",
                                              "balance", "price", "projected_bytes")}, indent=1))
        fresh = f" --fresh-receipt-sha256 {a.fresh_receipt_sha256}" if a.fresh_receipt_sha256 else ""
        py = sys.executable
        print(f"round34 manifest {a.out / 'manifest.json'} sha256 {sha}\nreserved on {LEDGER}: commit and push it, "
              f"then launch:\n  {py} scripts/round33_watchdog.py "
              f"--out {a.out} --time-cap {doc['caps']['time_seconds']} --disk-cap {doc['caps']['disk_bytes']} -- "
              f"{py} scripts/round34_run.py run --out {a.out} --manifest-sha256 {sha}{fresh}")
    elif a.cmd == "run":
        run(a.out, a.manifest_sha256, a.fresh_receipt_sha256)
    elif a.cmd == "certify":
        got = certify(a.out)
        print(json.dumps({k: v for k, v in got.items() if k not in ("manifest", "done")}, indent=1, sort_keys=True))
    else:
        have = present_receipts()
        got = fresh_price(have, a.workers)
        print(json.dumps({**got, "limits": {str(w): dec(candidate_limit(frac(got["p"]), w)) for w in (10, 11, 12, 15)}},
                         indent=1))


if __name__ == "__main__":
    main()
