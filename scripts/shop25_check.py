"""shop25 (notes/decisions/rust_port/shop25_plan.md sections 3-9, frozen): rule RR (replacement_rule's R plus up to 5
score-checked rerolls at the agent's shop exit) on the fixed shop13c finals (+ov2), greedy, no training. Pins, validity
(evidence gates), Stage A's diagnostic readout (stop rules and the sizing record), Stage B's verdict, and the
cross-machine identity comparison with coverage. Plays nothing, trains nothing, never calls git. `pins` needs the
engine; the rest reads JSON.

    shop25_check.py pins     --stage A|B --out E25.json [--copies 1 2 3]
    shop25_check.py validity --stage A|B --results R.json [R2.json ...] --expected E25.json --json-out V.json
                             [--sizing SIZING.json --council-confirmed REF (Stage B)] [--manifest chunks.tsv]
                             [--test-block START N] [--copies K..]
    shop25_check.py stage-a  --validity V.json --results R.json [..] --out READOUT.json [--sizing-out SIZING.json]
                             [--mac-seconds-per-game S --linux-seconds-per-game S --mac-cutoff ISO [--mac-start ISO]
                              [--tail-factor F]] [--test-block START N] [--copies K..]
    shop25_check.py stage-b  --validity V.json --results R.json [..] --sizing SIZING.json --out READOUT.json
                             [--council-confirmed REF] [--test-block START N] [--copies K..]
    shop25_check.py identity --a OUT_A [OUT_A2 ..] --b OUT_B [OUT_B2 ..] --out ID.json [--supplement]

**Cells.** Stage A: `shop13c_sK+ov2` on RAO (control) and RRAO, block 963100-963249. Stage B: LH2RAOa4 (control) and
LH2RRAOa4, deals 964000 to 964000 + N - 1 with N from Stage A's sizing record. Identity deals 963010-963019 (copy s1,
both Stage B arms), supplement 963030-963059 (copy s1, LH2RRAOa4 only), smoke 963000-963009, tests 963020-963029.

**Combine** (`--results`, one file per `--out` folder: `results.json` or a finalized `results.json.gz`): the jobs of
each (agent, arm) are merged across files; a (copy, deal, arm) present twice is refused; a declared rule stream missing
from any part (control: rao_log, rao_track; RR arm: rr_log, rr_track) fails. **Chunks:** every results file must hold
the same contiguous deal set for every (copy, arm) of the stage (a partial chunk fails). `--manifest` (the chunk
manifest, columns chunk start n owner out status) additionally checks that the chunks with status `done` / `counted`
tile the block exactly once, that each one's `out` folder is one of the results files' folders (by path, else the
one results folder with the same name, for Mac outputs copied into jobs/shop25/from_mac/) and that its results
hold exactly its deals; chunks with status `excluded`, `not_counted`, `reassigned`, `cancelled` or `partial` are not
counted and their folders must not be given; any other status word refuses (the manifest is not reconciled).

**Gates** (each a boolean in `gates`; None = not applicable, only in a test block without the control arm):
- `validity`: the combine and the chunk checks; exactly the jobs; per cell each EXPECTED deal once (masked 0, no dead
  end, one game_end row, none truncated); the control's accounting as shop21's; the RR arm's: no rao_ fields, engine
  steps = steps = agent steps + AO swaps + rr_steps, rr_steps = rr_rerolls + 2 x rr_swaps, AO counters = the AO log,
  RR firings = AO firings at Antes 4-6; the rr_log parsed into firings (eval k=0, then (reroll k, eval k) pairs with
  consecutive k; one boundary and one firing summary per firing; at most one swap, on the last evaluation; no reroll
  after an evaluation that was not no_pass / no_offer or that counted a pre-flight or scorer failure; stop reasons
  consistent); every rr_ counter = the log; swap rows = track rows (k of each track row = its firing's swap k); every
  reroll row: price = dollars_before - dollars_after, interest_cap present, floor = max(25, interest_cap),
  dollars_after >= floor, the next evaluation's dollars = dollars_after; every swap row passing (r >= 0.15, lb > 0,
  a >= 25) with its two steps; Stage B also LH's scope (Antes 4-8).
- `pins`: every part's identity equals the expected cell's with the engine set aside, its engine is a platform
  identity, its model sha256 its pin.
- `exits` (firing completeness against the shop exits): per game per arm, the in-scope exits are the events with phase
  `shop`, action `NextRound`, rule '' and ante 4-6, in order; exactly one R row (control) / RR k=0 row per exit, in
  order, with events_before in the exit's segment (after the previous shop NextRound, at most the exit's index), the
  firing's ante = the exit's, and the events between events_before and the exit exactly the firing's rule steps (one
  `RR` Reroll per reroll row, then `RAO` SellJoker, BuyCard for a swap); totals of `RR` / `RAO` events = the logs'.
- `firing_match`: per (copy, deal), up to and including the RR arm's first firing with a reroll (or the whole game
  without one) the RAO and RR firings pair one to one with equal visit, step, blinds_done, events_before, hash_before,
  and RR's k=0 row equals RAO's row in every R field except `seconds`.
- `prefix`: with a rerolling firing F: the RR arm's event at index F.events_before is its first `RR` Reroll (no
  earlier `RR` event), the two arms' first events_before events are equal, and the complete blind rows with
  blind_no <= F.blinds_done are equal (that many on both sides). Without one: the game row without the rao_ / rr_
  fields and the timing keys, every blind row, the complete ordered events and the step count are equal.
- `loophole`: beaten blind rows = the game row's blinds, 0 <= blinds <= 24, won iff 24 blinds; no RR reroll leaves
  dollars below its floor. Mr. Bones saves are listed in the readout.

**stage-a** (no verdict). Any gate failed: INVALID EVIDENCE, no stop-rule reading, no sizing. Stop rules (plan section
4): 1 exposure (pooled RRAO games with an RR-only swap (k >= 1) >= ceil(0.10 x games) = 45 of 450, every copy >=
ceil(0.05 x 150) = 8; equality passes); 2 R's failure share (shop21 rule 2: current + pre-flight + scorer failures over
current + pre-flight attempts) over every RR evaluation > 1% (strict; no attempts: not applicable); 3 upgrades undone
(RR-only bought jokers with >= 1 completed blind after, gated at >= 30: >= 50% sold by the agent within 1 blind
fires); 4 harm under AO (the upper end of RRAO - RAO's 95% interval < 0). Else PASS and the sizing record (section 5):
s_A = sd over the deals of the deal-mean (over copies) RRAO - RAO difference, s_plan = max(s_A x 1.0533 x 1.129,
0.933), N = ceil(7.85 s_plan^2 / 0.15^2) rounded up to a multiple of 50, at least 400; status SIZED (N <= 600),
COUNCIL_CONFIRM (600 < N <= 1000: the council confirms before any Stage B game) or BLOCK_AMENDMENT (N > 1000: the
block amendment is settled and logged first; no deals). With the machine prices given, the record holds the projected
games and hours: the Mac (W=12) takes whole 50-deal chunks from the block start, then 10-deal chunks, while they fit
before `--mac-cutoff`; Linux (W=8) the rest.

**stage-b.** P = LH2RRAOa4 - LH2RAOa4, deal-paired copies-mean, 95% half-width 1.96 sd / sqrt(N). Order (section 5):
INVALID EVIDENCE; the all-deal estimate and the games with any RR reroll and with an RR-only swap, per copy and pooled,
always; HURTS = upper < 0 whatever the exposure; HELPS = lower > 0 and every copy >= ceil(0.10 N) games with an RR-only
swap, else INSUFFICIENT SWAP EXPOSURE; otherwise NO MEASURED READING. R's failure fraction by arm. Routes of section 5.

**identity** (section 6): the outputs of two machines (`results.json[.gz]` and `ckpt/*.jsonl[.gz]` of each `--out`
folder, several folders per side allowed), per (agent, arm, deal): the game row and every stream the arm writes plus
events and hand_events, equal after removing only `TIMING_KEYS` at any depth. Each REQUIRED (deal, arm) (963010-963019
x {LH2RAOa4, LH2RRAOa4}, copy s1; with `--supplement` also 963030-963059 x LH2RRAOa4) appears exactly once on each side
in both the results and the checkpoints; anything else is unexpected. Coverage (printed): matched RR games with a reroll
row followed by an evaluation with a scoring attempt (current_attempt 1 or a pre-flight attempt), and matched executed
post-reroll (k >= 1) swaps; both must be at least 1, else FAIL (run the supplement).

`--test-block START N` (the smoke, 963000-963009; the tests' 963020-963029) reads a block outside both reserved
blocks, the panel, the identity and supplement deals; it may hold only the RR arm (copy 1 with `--copies 1`); other
arms in the file are ignored; every output is labelled TEST BLOCK and takes no reading, no sizing and no verdict.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
import gzip
import hashlib
import json
import math
import re
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import replacement_rule as rao  # noqa: E402
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop16_check as s16  # noqa: E402
import shop20_check as s20  # noqa: E402
import shop21_check as c21  # noqa: E402
import shop22_check as c22  # noqa: E402

COPIES = (1, 2, 3)
STAGES = {"A": {"ref": "RAO", "new": "RRAO", "block": range(963_100, 963_250)},
          "B": {"ref": "LH2RAOa4", "new": "LH2RRAOa4", "block": range(964_000, 965_250)}}   # amendment A1
RR_ARMS = ("RRAO", "LH2RRAOa4")
PANEL = range(100_000, 100_300)
SMOKE, IDENTITY_DEALS, TEST_DEALS = range(963_000, 963_010), range(963_010, 963_020), range(963_020, 963_030)
SUPPLEMENT = range(963_030, 963_060)
PINS = s20.PINS
PLATFORM_ENGINES = c22.PLATFORM_ENGINES
#: the only keys the identity comparison and the no-reroll identity remove, at any depth (plan section 6)
TIMING_KEYS = (*c22.TIMING_KEYS, "rr_seconds")
DRIVER_STREAMS = ("events", "hand_events")
GATES = ("validity", "pins", "exits", "firing_match", "prefix", "loophole")
PAIRED_GATES = ("firing_match", "prefix")
R_ANTES = (4, 5, 6)
WIN_BLINDS = 24
MARGIN, RESERVE, FLOOR_MIN, MAX_REROLLS = 0.15, 25, 25, 5
EXPO_POOLED, EXPO_COPY, EXPO_B = 10, 5, 10          # percent (plan sections 4 and 5)
FAIL_MAX = 0.01                                     # failure share above 1% (strict)
UNDONE_MIN = 30                                     # rule 3 gated with >= 30 eligible RR-only buys; >= 50% fires
# sizing (plan section 5)
S_MULT, S_RATIO, S_FLOOR, MEI, N_COEF, N_MIN, N_STEP = 1.0533, 1.129, 0.933, 0.15, 7.85, 400, 50
N_COUNCIL, N_BLOCK = 600, 1000
W_MAC, W_LINUX, GAMES_PER_DEAL, CHUNK, LAST_CHUNK = 12, 8, 6, 50, 10
Z95 = 1.96
INVALID, STOP, PASS = "INVALID EVIDENCE", "STOP", "PASS"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "INSUFFICIENT SWAP EXPOSURE"
SIZED, COUNCIL, AMEND = "SIZED", "COUNCIL_CONFIRM", "BLOCK_AMENDMENT"
ROUTE_HELPS = "RR replaces R in the reference shop rule (LH2RRAOa4) and is the next baseline"
ROUTE_LITTLE = ("rerolls at this budget and check add little on these finals; the next lever is chosen by the council "
                "from the facts (Antes 3 and 7 scope, packs, the hand player)")
ROUTE_OTHER = "recorded; not rerun without a new reason"
COUNTED, NOT_COUNTED = ("done", "counted"), ("excluded", "not_counted", "reassigned", "cancelled", "partial")
MANIFEST_COLUMNS = ("chunk", "start", "n", "owner", "out", "status")
PINS_TOOL, VALIDITY_TOOL, A_TOOL, B_TOOL, SIZING_TOOL, IDENTITY_TOOL = (
    "shop25_check pins", "shop25_check validity", "shop25_check stage-a", "shop25_check stage-b",
    "shop25_check sizing", "shop25_check identity")
Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
by_seed, drop = s20.by_seed, s20.drop
ceil_pct = c21.ceil_pct
_num = c21._num  # noqa: SLF001
read_results_file, engine_platform, identity_failures = c22.read_results_file, c22.engine_platform, c22.identity_failures


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def arms(stage: str) -> tuple[str, str]:
    return STAGES[stage]["ref"], STAGES[stage]["new"]


def is_rr(arm: str) -> bool:
    return arm in RR_ARMS


def strip_timing(x):
    """`x` without the TIMING_KEYS at any depth (nothing else removed)."""
    if isinstance(x, dict):
        return {k: strip_timing(v) for k, v in x.items() if k not in TIMING_KEYS}
    if isinstance(x, list):
        return [strip_timing(v) for v in x]
    return x


def rule_free(row: dict | None) -> dict:
    """A game row without the rule fields (rao_*, rr_*) and the timing keys."""
    return strip_timing({k: v for k, v in (row or {}).items() if not (k.startswith("rao_") or k.startswith("rr_"))})


def _i(x, default=None):
    v = _num(x)
    return default if v is None else int(v)


def block_of(stage: str, test_block, copies, sizing: dict | None = None, council_confirmed: str | None = None) -> range:
    """The deals: Stage A its block, Stage B the sized first N of its block, or a test block (outside both reserved
    blocks, the panel, the identity and supplement deals; the only way to use fewer copies)."""
    copies = tuple(sorted(copies))
    if not test_block:
        if copies != COPIES:
            raise Refused(f"--copies {list(copies)}: a production block needs all three copies (only a test block may "
                          f"use fewer)")
        if stage == "A":
            return STAGES["A"]["block"]
        if not sizing or sizing.get("tool") != SIZING_TOOL or sizing.get("status") not in (SIZED, COUNCIL, AMEND):
            raise Refused("Stage B needs a shop25 sizing record (--sizing) with status SIZED or COUNCIL_CONFIRM (a "
                          "BLOCK_AMENDMENT needs the amendment and an updated checker)")
        if sizing.get("status") in (COUNCIL, AMEND) and not council_confirmed:
            raise Refused("N > 600: the council's confirmation must be logged first; name it with --council-confirmed")
        lo, n = STAGES["B"]["block"].start, int(sizing["N"])
        if sizing.get("status") == AMEND:            # amendment A1: N > 1000 on the extended block, deals None
            if sizing.get("deals") is not None or not N_BLOCK < n <= len(STAGES["B"]["block"]) or n % N_STEP:
                raise Refused(f"BLOCK_AMENDMENT N {n} does not fit the amended block {STAGES['B']['block']}")
        elif sizing.get("deals") != [lo, lo + n] or not N_MIN <= n <= N_BLOCK or n % N_STEP:
            raise Refused(f"the sizing record's deals {sizing.get('deals')} are not 964000 + N, N {n}")
        return range(lo, lo + n)
    b = range(int(test_block[0]), int(test_block[0]) + int(test_block[1]))
    for r in (STAGES["A"]["block"], STAGES["B"]["block"], PANEL, IDENTITY_DEALS, SUPPLEMENT):
        if b.start <= r[-1] and r.start <= b[-1]:
            raise Refused(f"--test-block {b.start}+{len(b)} overlaps {r.start}-{r[-1]}")
    if len(b) < 2:
        raise Refused(f"--test-block {b.start}+{len(b)}: at least 2 deals")
    return b


# ------------------------------------------------------------------------------------------------ results and combine
def load_results(paths: list[str]) -> tuple[list[tuple[str, dict]], list[dict]]:
    """([(file, job)], [{path, sha256}]): every job of every file, the file named with it."""
    jobs, files = [], []
    seen = set()
    for x in paths:
        p = resolve(x)
        if p.resolve() in seen:
            raise Refused(f"a results file is named more than once: {rel(p)}")
        seen.add(p.resolve())
        doc, raw = read_results_file(p)
        files.append({"path": rel(p), "sha256": hashlib.sha256(raw).hexdigest()})
        jobs += [(rel(p), j) for j in doc["results"]]
    return jobs, files


STREAM_KEYS = ("rows", "events", "hand_events", "blinds", "hands", "game_end", "af_changes", "af_sales", "ao_log",
               "lh_log", "rao_log", "rao_track", "rr_log", "rr_track")
RULE_STREAMS = ("rao_log", "rao_track", "rr_log", "rr_track")


def arm_rule_streams(arm: str) -> tuple[str, ...]:
    return ("rr_log", "rr_track") if is_rr(arm) else ("rao_log", "rao_track")


def combine(jobs: list[tuple[str, dict]]) -> tuple[list[dict], list[str]]:
    """Merge the jobs of each (agent, arm) across files. Failures: a (copy, deal, arm) in two parts, parts whose
    identities differ beyond the engine, a declared rule stream missing from a part. Each merged job keeps `parts`."""
    groups: dict[tuple, list] = collections.defaultdict(list)
    for f, j in jobs:
        groups[(j.get("agent"), j.get("arm"))].append((f, j))
    out, bad = [], []
    for (ag, arm), parts in groups.items():
        seen: dict[int, str] = {}
        m = {"agent": ag, "arm": arm, "identity": parts[0][1].get("identity"), "parts": [],
             "seconds": 0.0, **{k: [] for k in STREAM_KEYS}}
        for f, j in parts:
            deals = [int(r["seed"]) for r in j.get("rows", [])]
            for s in deals:
                if s in seen:
                    bad.append(f"duplicate (copy, deal, arm): {ag} {arm} deal {s} in {seen[s]} and {f}")
                seen[s] = f
            if canonical(drop(j.get("identity"), "engine")) != canonical(drop(m["identity"], "engine")):
                bad.append(f"{ag} {arm}: parts {parts[0][0]} and {f} differ in identity beyond the engine "
                           f"({sc.differing_keys(drop(j.get('identity'), 'engine'), drop(m['identity'], 'engine'))})")
            for k in arm_rule_streams(arm):
                if k not in j:
                    bad.append(f"{ag} {arm}: declared stream {k} missing from {f}")
            m["parts"].append({"file": f, "identity": j.get("identity"), "deals": len(deals),
                               "seconds": float(j.get("seconds") or 0.0)})
            m["seconds"] += float(j.get("seconds") or 0.0)
            for k in STREAM_KEYS:
                m[k] += list(j.get(k, []))
        for k in RULE_STREAMS:
            if k not in arm_rule_streams(arm) and not any(k in j for _, j in parts):
                m.pop(k)
        out.append(m)
    return out, bad


def stage_jobs(jobs: list[tuple[str, dict]], stage: str, test_block) -> list[tuple[str, dict]]:
    """In a test block, only the stage's arms are read (a smoke file may hold both stages' RR arms)."""
    return [(f, j) for f, j in jobs if j.get("arm") in arms(stage)] if test_block else jobs


def wanted_jobs(stage: str, copies, present_arms=None) -> set[tuple[str, str]]:
    ref, new = arms(stage)
    use = (ref, new) if present_arms is None else tuple(a for a in (ref, new) if a in present_arms)
    return {(agent(k), arm) for k in copies for arm in use}


def structure(jobs: list[dict], stage: str, copies, test_block) -> tuple[dict[str, dict], list[str], tuple]:
    """(cells by name, failures, the arms read). A production block needs both arms; a test block the RR arm."""
    ref, new = arms(stage)
    present = {j.get("arm") for j in jobs}
    use = (ref, new) if (not test_block or ref in present) else (new,)
    want = wanted_jobs(stage, copies, use)
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs: {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    return ({} if bad else {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}), bad, use


def chunk_failures(jobs: list[tuple[str, dict]], stage: str, copies, use) -> tuple[list[str], dict[str, list[int]]]:
    """Every results file holds the same contiguous deal set for every (copy, arm) read (no partial chunk).
    Returns (failures, {file: its deals})."""
    by_file: dict[str, list[dict]] = collections.defaultdict(list)
    for f, j in jobs:
        by_file[f].append(j)
    want = wanted_jobs(stage, copies, use)
    bad, deals = [], {}
    for f, js in by_file.items():
        sets = {(j.get("agent"), j.get("arm")): sorted(int(r["seed"]) for r in j.get("rows", [])) for j in js}
        if missing := sorted(want - set(sets)):
            bad.append(f"partial chunk {f}: jobs {missing} absent")
        vals = list(sets.values())
        if any(v != vals[0] for v in vals):
            bad.append(f"partial chunk {f}: the (copy, arm) jobs hold different deals "
                       f"({ {f'{a} {b}': len(v) for (a, b), v in sets.items()} })")
        d = vals[0] if vals else []
        if d and d != list(range(d[0], d[0] + len(d))):
            bad.append(f"partial chunk {f}: deals not contiguous ({d[0]}..{d[-1]}, {len(d)} deals)")
        deals[f] = d
    return bad, deals


def read_manifest(path) -> list[dict]:
    p = resolve(path)
    with open(p, newline="") as fh:
        rows = list(csv.DictReader(fh, delimiter="\t"))
    if not rows or any(c not in rows[0] for c in MANIFEST_COLUMNS):
        raise Refused(f"{rel(p)}: not a chunk manifest (columns {list(MANIFEST_COLUMNS)})")
    bad = [f"{rel(p)} chunk {r['chunk']}: status {r['status']!r} is neither counted {COUNTED} nor not counted "
           f"{NOT_COUNTED} (reconcile the manifest first)" for r in rows
           if r["status"].strip() not in COUNTED + NOT_COUNTED]
    if bad:
        raise Refused(bad)
    return rows


def manifest_failures(rows: list[dict], file_deals: dict[str, list[int]], deals: range) -> list[str]:
    """The counted chunks tile the block exactly once; each one's out folder is one results file's folder with exactly
    its deals; no results file outside the counted chunks."""
    bad, cover = [], collections.Counter()
    folder_of = {resolve(f).resolve().parent: f for f in file_deals}
    used = set()
    for r in rows:
        if r["status"].strip() not in COUNTED:
            if resolve(r["out"]).resolve() in folder_of:
                bad.append(f"chunk {r['chunk']} ({r['status']}): its output {r['out']} is not counted but was given")
            continue
        lo, n = int(r["start"]), int(r["n"])
        cover.update(range(lo, lo + n))
        f = folder_of.get(resolve(r["out"]).resolve())
        if f is None:                                # a Mac out read from jobs/shop25/from_mac/: by folder name, once
            named = [x for p, x in folder_of.items() if p.name == Path(r["out"]).name]
            f = named[0] if len(named) == 1 else None
        if f is None:
            bad.append(f"chunk {r['chunk']}: counted but its output {r['out']} is not among the results")
            continue
        used.add(f)
        if file_deals[f] != list(range(lo, lo + n)):
            bad.append(f"chunk {r['chunk']}: incomplete or wrong deals in {f} ({len(file_deals[f])} of {n})")
    if dup := sorted(s for s, c in cover.items() if c > 1):
        bad.append(f"counted chunks overlap at deals {dup[:5]}")
    if set(cover) != set(deals):
        bad.append(f"counted chunks cover {len(set(cover) & set(deals))} of the {len(deals)} block deals"
                   f"{' and deals outside it' if set(cover) - set(deals) else ''}")
    if extra := sorted(set(file_deals) - used):
        bad.append(f"results files outside the counted chunks: {extra}")
    return bad


# ------------------------------------------------------------------------------------------------ pins
def control_identity(stage: str, k: int) -> tuple[dict, str]:
    return c22.control_identity(stage, k)


def cmd_pins(a) -> int:
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    ref, new = arms(a.stage)
    copies = tuple(sorted(a.copies))
    bad, seen, cells, models, src = [], [], {}, {}, {}
    if rss.ARMS.get(new) != {**{k: v for k, v in rss.ARMS.get(ref, {}).items() if k != "rao"}, "rr": True}:
        bad.append(f"rust_scripted_shop.ARMS[{new}] {rss.ARMS.get(new)!r} is not {ref}'s with rr for rao")
    if rao.ACTIVE != rao.CONFIG or rao.RR_ACTIVE != rao.RR_CONFIG:
        bad.append("replacement_rule is not the frozen R / RR (ACTIVE, RR_ACTIVE)")
    for k in copies:
        try:
            path, flags = rsp.agent_row(agent(k))
            h = sha256_file(resolve(path))
            models[str(k)] = h
            seen.append(f"copy {k}: model {path} sha256 {h} ({'pinned' if h == PINS[k] else 'OFF ITS PIN'})")
            if h != PINS[k]:
                bad.append(f"copy {k}: model sha256 {h[:16]} is not the pin {PINS[k][:16]}")
            i_ref, i_new = rsp.identity(path, flags, ref), rsp.identity(path, flags, new)
            want, wsha = control_identity(a.stage, k)
            src[str(k)] = wsha
        except (Refused, OSError, ValueError, KeyError, SystemExit) as e:
            bad.append(f"copy {k}: identity not built ({e!r})")
            continue
        bad += identity_failures(f"copy {k} {ref}", i_ref, want)
        if canonical(drop(i_new, "rr")) != canonical(drop(i_ref, "rao")):
            bad.append(f"copy {k}: {new} identity without rr differs from {ref}'s without rao in "
                       f"{sc.differing_keys(drop(i_new, 'rr'), drop(i_ref, 'rao'))}")
        if canonical(i_new.get("rr")) != canonical(rao.rr_config()) or canonical(i_ref.get("rao")) != canonical(rao.config()):
            bad.append(f"copy {k}: the rr / rao blocks are not replacement_rule.rr_config() / config()")
        cells[cell(k, ref)], cells[cell(k, new)] = i_ref, i_new
        seen.append(f"copy {k}: {ref} identity sha256 {sc.identity_sha256(i_ref)[:16]}; engine platform "
                    f"{engine_platform(i_ref.get('engine'))}; {new} rr digest {str((i_new.get('rr') or {}).get('digest'))[:16]}")
    if not bad:
        out = resolve(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(s10.text_json({"tool": PINS_TOOL, "stage": a.stage, "copies": list(copies), "cells": cells,
                                      "models": models, "control_source_sha256": src,
                                      "rao_digest": rao.config()["digest"], "rr_digest": rao.rr_config()["digest"],
                                      "platform_engines": PLATFORM_ENGINES}))
        seen.append(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)[:16]}); {len(cells)} cells")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"pins: {'PASS' if not bad else 'FAIL (nothing written)'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ RR firings
BOUND_KEYS = ("seed", "visit", "step", "blinds_done", "events_before", "hash_before")
R_COMPARE = tuple(k for k in rao.R_FIELDS if k != "seconds")


def parse_firings(rows: list[dict]) -> tuple[list[dict], list[str]]:
    """One game's rr_log rows (stream order) -> firings [{head, evals, rerolls, rows}], structural failures."""
    firings, bad = [], []
    for e in rows:
        kind, k = e.get("kind"), _i(e.get("k"), -1)
        if kind == "eval" and k == 0:
            firings.append({"head": e, "evals": [e], "rerolls": [], "rows": [e]})
            continue
        if kind not in rao.RR_KINDS:
            bad.append(f"an rr_log row of kind {kind!r} (visit {e.get('visit')})")
            continue
        if not firings:
            bad.append(f"an rr_log {kind} row k {k} before any k=0 evaluation (visit {e.get('visit')})")
            continue
        f = firings[-1]
        last = f["rows"][-1]
        if kind == "reroll":
            if last.get("kind") != "eval" or k != len(f["rerolls"]) + 1:
                bad.append(f"reroll k {k} out of order (visit {e.get('visit')}): after a {last.get('kind')} row, "
                           f"{len(f['rerolls'])} rerolls so far")
            f["rerolls"].append(e)
        else:
            if last.get("kind") != "reroll" or k != len(f["rerolls"]):
                bad.append(f"evaluation k {k} out of order (visit {e.get('visit')}): not right after reroll k {k}")
            f["evals"].append(e)
        f["rows"].append(e)
    return firings, bad


def firing_failures(f: dict) -> list[str]:
    """One RR firing's internal consistency (module docstring, `validity`)."""
    bad = []
    h, evals, rr = f["head"], f["evals"], f["rerolls"]
    v = h.get("visit")
    fail = lambda m: bad.append(f"firing at visit {v}: {m}")  # noqa: E731
    for r in f["rows"]:
        if canonical({x: r.get(x) for x in BOUND_KEYS}) != canonical({x: h.get(x) for x in BOUND_KEYS}):
            fail("rows differ in the firing boundary (visit, step, blinds_done, events_before, hash_before)")
            break
    for r in f["rows"]:
        if _i(r.get("ante")) not in R_ANTES:
            fail(f"a row at Ante {r.get('ante')}")
            break
    summ = {x: h.get(x) for x in rao.RR_FIRING_FIELDS}
    if any(canonical({x: r.get(x) for x in rao.RR_FIRING_FIELDS}) != canonical(summ) for r in f["rows"]):
        fail("rows differ in the firing summary")
    if f["rows"][-1].get("kind") != "eval":
        fail("the firing ends with a reroll (no evaluation of the new shop)")
    swaps = [e for e in evals if e.get("outcome") == "swap"]
    stop = h.get("firing_stop")
    if stop not in rao.RR_STOPS:
        fail(f"unknown stop {stop!r}")
    if _i(h.get("firing_evaluations")) != len(evals) or _i(h.get("firing_rerolls")) != len(rr) or \
            _i(h.get("firing_spend")) != sum(_i(r.get("price"), 0) for r in rr):
        fail(f"summary evaluations {h.get('firing_evaluations')} / rerolls {h.get('firing_rerolls')} / spend "
             f"{h.get('firing_spend')} disagree with the rows ({len(evals)}, {len(rr)}, "
             f"{sum(_i(r.get('price'), 0) for r in rr)})")
    if len(swaps) > 1 or (swaps and swaps[0] is not evals[-1]):
        fail("more than one swap, or a swap not on the last evaluation")
    swap_k = _i(swaps[0].get("k")) if swaps else -1
    if _i(h.get("firing_swap_k")) != swap_k or (stop == "swap") != bool(swaps):
        fail(f"firing_swap_k {h.get('firing_swap_k')} / stop {stop} disagree with the swap rows (k {swap_k})")
    if len(rr) > MAX_REROLLS or (stop == "cap5" and len(rr) != MAX_REROLLS):
        fail(f"{len(rr)} rerolls with stop {stop}")
    for e in evals[:-1]:
        if e.get("outcome") not in ("no_pass", "no_offer") or _i(e.get("preflight_fail"), 1) or _i(e.get("scorer_fail"), 1):
            fail(f"a reroll after evaluation k {e.get('k')} with outcome {e.get('outcome')} or a scoring failure")
    last = evals[-1]
    if (stop == "outcome") != (last.get("outcome") not in ("swap", "no_pass", "no_offer")):
        fail(f"stop {stop} with a last outcome {last.get('outcome')}")
    if stop == "failure" and not (_i(last.get("preflight_fail"), 0) or _i(last.get("scorer_fail"), 0)):
        fail("stop failure without a pre-flight or scorer failure")
    if last.get("outcome") in ("no_pass", "no_offer") and (_i(last.get("preflight_fail"), 0) or
                                                          _i(last.get("scorer_fail"), 0)) and stop != "failure":
        fail(f"an evaluation with a scoring failure stopped as {stop}, not failure")
    for e in evals:
        if _i(e.get("preflight_ok"), 0) + _i(e.get("preflight_fail"), 0) != _i(e.get("preflight_attempts"), -1) or \
                _i(e.get("scorer_fail"), 0) + _i(e.get("degenerate"), 0) > _i(e.get("preflight_ok"), 0) or \
                _i(e.get("current_fail"), 0) > _i(e.get("current_attempt"), 0) or \
                (_i(e.get("current_fail"), 0) and _i(e.get("preflight_attempts"), 0)):
            fail(f"R failure counters not disjoint (k {e.get('k')})")
        if e.get("outcome") == "swap" and not (_num(e.get("r")) is not None and float(e["r"]) >= MARGIN and
                                               (_num(e.get("lb")) or 0) > 0 and (_i(e.get("a"), -1)) >= RESERVE and
                                               e.get("sale_hash") and e.get("buy_hash")):
            fail(f"a swap row without a passing pair or its two steps (k {e.get('k')})")
    for j, r in enumerate(rr):
        fail_r = lambda m, r=r: fail(f"reroll k {r.get('k')}: {m}")  # noqa: E731
        cap, fl = _num(r.get("interest_cap")), _num(r.get("floor"))
        p, b, a_ = _num(r.get("price")), _num(r.get("dollars_before")), _num(r.get("dollars_after"))
        if cap is None:
            fail_r(f"interest_cap missing ({r.get('interest_cap')!r})")
            continue
        if None in (fl, p, b, a_):
            fail_r("price / dollars / floor missing")
            continue
        if p != b - a_:
            fail_r(f"price {p} != dollars_before {b} - dollars_after {a_}")
        if fl != max(FLOOR_MIN, cap):
            fail_r(f"floor {fl} != max(25, interest_cap {cap})")
        if a_ < max(FLOOR_MIN, cap):
            fail_r(f"dollars after {a_} below the floor {max(FLOOR_MIN, cap)}")
        if j + 1 < len(evals) and _num(evals[j + 1].get("dollars")) != a_:
            fail_r(f"the next evaluation's dollars {evals[j + 1].get('dollars')} != dollars_after {a_}")
    return bad


def rr_accounting_failures(name: str, job: dict, deals) -> list[str]:
    """Coverage, masked / dead end / game_end / truncation, and the RR arm's accounting (module docstring)."""
    bad = s14.basic_failures(name, job, deals)
    aol, rlog, rtr = by_seed(job.get("ao_log", [])), by_seed(job.get("rr_log", [])), by_seed(job.get("rr_track", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if any(f"rr_{k}" not in r for k in rao.RRTracker.COLUMNS) or any(k.startswith("rao_") for k in r):
            fail("RR counters missing from the game row, or R's fields in it")
            continue
        q = lambda k: int(r[f"rr_{k}"])  # noqa: E731
        if not (int(r["engine_steps"]) == int(r["steps"]) == int(r["agent_steps"]) + int(r["rule_swaps"]) + q("steps")):
            fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} AO swaps {r['rule_swaps']} "
                 f"RR steps {q('steps')}")
        if q("steps") != q("rerolls") + 2 * q("swaps"):
            fail(f"RR steps {q('steps')} != rerolls {q('rerolls')} + 2 x swaps {q('swaps')}")
        if int(r["rule_swaps"]) != int(r["ao_swaps"]) or int(r["ao_firings"]) != len(aol.get(s, [])):
            fail("AO counters disagree with the firing log")
        for f in aol.get(s, []):
            if not 3 <= int(f["ante"]) <= 8 or (f["reason"] and int(f["swaps"])):
                fail(f"AO firing out of scope or a no-op with swaps (step {f['step']})")
        firings, pb = parse_firings(rlog.get(s, []))
        bad += [f"{name} deal {s}: {x}" for x in pb]
        for f in firings:
            bad += [f"{name} deal {s}: {x}" for x in firing_failures(f)]
        evals = [e for f in firings for e in f["evals"]]
        rrs = [x for f in firings for x in f["rerolls"]]
        swap_f = [f for f in firings if _i(f["head"].get("firing_swap_k"), -1) >= 0]
        scoped = sum(1 for f in aol.get(s, []) if int(f["ante"]) in R_ANTES)
        want = {"firings": len(firings), "evaluations": len(evals), "rerolls": len(rrs),
                "spend": sum(_i(x.get("price"), 0) for x in rrs), "swaps": len(swap_f),
                "swaps_k0": sum(1 for f in swap_f if _i(f["head"]["firing_swap_k"]) == 0),
                "swaps_rr": sum(1 for f in swap_f if _i(f["head"]["firing_swap_k"]) >= 1),
                **{f"out_{o}": sum(1 for e in evals if e.get("outcome") == o) for o in rao.OUTCOMES},
                **{f"stop_{t}": sum(1 for f in firings if f["head"].get("firing_stop") == t) for t in rao.RR_STOPS},
                "current_attempts": sum(_i(e.get("current_attempt"), 0) for e in evals),
                "current_fails": sum(_i(e.get("current_fail"), 0) for e in evals),
                **{k: sum(_i(e.get(k), 0) for e in evals) for k in rao.PAIR_COUNTS}}
        if diff := sorted(k for k, v in want.items() if _i(r.get(f"rr_{k}")) != v):
            fail(f"rr_ counters disagree with the log: {[(k, r.get(f'rr_{k}'), want[k]) for k in diff[:6]]}")
        if not (len(firings) == scoped):
            fail(f"RR firings {len(firings)}, AO firings at Antes 4-6 {scoped}")
        tr = rtr.get(s, [])
        if len(tr) != q("swaps"):
            fail(f"RR swaps {q('swaps')}, track rows {len(tr)}")
        ks = {_i(f["head"].get("visit")): _i(f["head"].get("firing_swap_k")) for f in swap_f}
        for t in tr:
            if _num(t.get("blinds_done")) is None or int(t["blinds_done"]) < 0 or _num(t.get("end_blinds_done")) is None:
                fail(f"a track row without the recorder counter (swap {t.get('swap_no')})")
            if _i(t.get("k"), -2) != ks.get(_i(t.get("visit")), -3):
                fail(f"track row (swap {t.get('swap_no')}, visit {t.get('visit')}) k {t.get('k')!r} is not its firing's "
                     f"swap k")
    if extra := sorted((set(rlog) | set(rtr)) - {int(r["seed"]) for r in job.get("rows", [])}):
        bad.append(f"{name}: RR rows for deals without a game row {extra[:5]}")
    return bad


def heads_of(job: dict) -> dict[int, list[dict]]:
    """{deal: the game's firings in order}: control rao_log rows as firings {head, evals, rerolls}, RR parsed."""
    if is_rr(job["arm"]):
        return {s: parse_firings(rows)[0] for s, rows in by_seed(job.get("rr_log", [])).items()}
    return {s: [{"head": e, "evals": [e], "rerolls": [], "rows": [e]} for e in rows]
            for s, rows in by_seed(job.get("rao_log", [])).items()}


def _swap_k(f: dict, rr: bool) -> int:
    if rr:
        return _i(f["head"].get("firing_swap_k"), -1)
    return 0 if f["head"].get("outcome") == "swap" else -1


def exit_failures(name: str, job: dict, deals) -> tuple[list[str], dict]:
    """Plan section 4 firing completeness against the shop exits (module docstring, `exits`)."""
    bad, n_exits, n_fir = [], 0, 0
    rr = is_rr(job["arm"])
    ev_by, fir_by = by_seed(job.get("events", [])), heads_of(job)
    for s in deals:
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        ev = ev_by.get(s, [])
        nr = [i for i, e in enumerate(ev) if e.get("phase") == "shop" and e.get("action") == "NextRound"]
        ex = [i for i in nr if ev[i].get("rule") == "" and _i(ev[i].get("ante")) in R_ANTES]
        fir = fir_by.get(s, [])
        n_exits += len(ex)
        n_fir += len(fir)
        if len(fir) != len(ex):
            fail(f"{len(fir)} firings for {len(ex)} in-scope shop exits")
        visits = [_i(f["head"].get("visit")) for f in fir]
        if any(b is None or a is None or b <= a for a, b in zip(visits, visits[1:])):
            fail(f"firing visits not unique and increasing: {visits}")
        for j, (f, xi) in enumerate(zip(fir, ex)):
            h = f["head"]
            eb = _i(h.get("events_before"), -1)
            prev = max([i for i in nr if i < xi], default=-1)
            if not (prev < eb <= xi):
                fail(f"firing {j + 1} (visit {h.get('visit')}): events_before {h.get('events_before')} outside its exit's "
                     f"segment ({prev + 1}..{xi})")
                continue
            if _i(h.get("ante")) != _i(ev[xi].get("ante")):
                fail(f"firing {j + 1}: ante {h.get('ante')} but the exit's {ev[xi].get('ante')}")
            want = [("Reroll", rao.RR_LABEL)] * len(f["rerolls"]) + \
                   ([("SellJoker", rao.RULE_LABEL), ("BuyCard", rao.RULE_LABEL)] if _swap_k(f, rr) >= 0 else [])
            got = [(e.get("action"), e.get("rule")) for e in ev[eb:xi]]
            if got != want:
                fail(f"firing {j + 1} (visit {h.get('visit')}): events {got} before the exit, not its rule steps {want}")
        n_rr = sum(len(f["rerolls"]) for f in fir)
        n_sw = sum(1 for f in fir if _swap_k(f, rr) >= 0)
        lab = collections.Counter(e.get("rule") for e in ev)
        if lab.get(rao.RR_LABEL, 0) != n_rr or lab.get(rao.RULE_LABEL, 0) != 2 * n_sw:
            fail(f"events labelled RR {lab.get(rao.RR_LABEL, 0)} / RAO {lab.get(rao.RULE_LABEL, 0)}, the log's rerolls "
                 f"{n_rr} / swap steps {2 * n_sw}")
    return bad, {"exits": n_exits, "firings": n_fir, "failures": len(bad)}


def first_reroll(fir: list[dict]) -> int | None:
    return next((j for j, f in enumerate(fir) if f["rerolls"]), None)


def firing_match_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 4 firings match up to the first reroll (module docstring, `firing_match`)."""
    bad, n_cmp = [], 0
    rf, nf = heads_of(ref), heads_of(new)
    for s in deals:
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        x, y = rf.get(s, []), nf.get(s, [])
        fr = first_reroll(y)
        upto = len(y) if fr is None else fr + 1
        if fr is None and len(x) != len(y):
            fail(f"no RR reroll but {len(x)} RAO firings and {len(y)} RR firings")
        for j in range(upto):
            if j >= len(x):
                fail(f"RR firing {j + 1} (visit {y[j]['head'].get('visit')}) has no RAO firing to pair with")
                break
            a, b = x[j]["head"], y[j]["head"]
            n_cmp += 1
            if d := [k for k in BOUND_KEYS if k not in a or k not in b or canonical(a[k]) != canonical(b[k])]:
                fail(f"firing {j + 1}: boundary differs in {d}")
            if d := [k for k in R_COMPARE if k not in a or k not in b or canonical(a[k]) != canonical(b[k])]:
                fail(f"firing {j + 1} (visit {b.get('visit')}): RR's k=0 row differs from RAO's in {d[:8]}")
    return bad, {"compared": n_cmp, "failures": len(bad)}


def prefix_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 4 prefix identity (module docstring, `prefix`)."""
    bad = []
    rb_, nb = by_seed(ref.get("blinds", [])), by_seed(new.get("blinds", []))
    re_, ne = by_seed(ref.get("events", [])), by_seed(new.get("events", []))
    rr = {int(r["seed"]): r for r in ref.get("rows", [])}
    nr = {int(r["seed"]): r for r in new.get("rows", [])}
    nf = heads_of(new)
    n_rr = n_same = 0
    for s in deals:
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        x, y = sorted(rb_.get(s, []), key=c21._blind_key), sorted(nb.get(s, []), key=c21._blind_key)  # noqa: SLF001
        ex, ey = re_.get(s, []), ne.get(s, [])
        fir = nf.get(s, [])
        fr = first_reroll(fir)
        if fr is not None:
            n_rr += 1
            h = fir[fr]["head"]
            b, eb = _i(h.get("blinds_done"), -1), _i(h.get("events_before"), -1)
            xs, ys = [r for r in x if int(r["blind_no"]) <= b], [r for r in y if int(r["blind_no"]) <= b]
            if b < 0 or len(xs) != b or len(ys) != b:
                fail(f"blind rows through the first reroll: {len(xs)} control, {len(ys)} RR, recorder count {b}")
            elif canonical(xs) != canonical(ys):
                i = next(i for i, (u, v) in enumerate(zip(xs, ys)) if canonical(u) != canonical(v))
                fail(f"blind rows before the first reroll differ (row {i + 1}: {sc.differing_keys(xs[i], ys[i])})")
            if eb < 0 or len(ex) < eb or len(ey) <= eb:
                fail(f"events before the first reroll: events_before {eb}, control {len(ex)}, RR {len(ey)}")
                continue
            if (ey[eb].get("action"), ey[eb].get("rule")) != ("Reroll", rao.RR_LABEL) or \
                    any(e.get("rule") == rao.RR_LABEL for e in ey[:eb]):
                fail(f"the RR arm's event {eb} is not its first RR reroll ({ey[eb].get('action')}, {ey[eb].get('rule')!r})")
            if canonical(ex[:eb]) != canonical(ey[:eb]):
                i = next(i for i, (u, v) in enumerate(zip(ex[:eb], ey[:eb])) if canonical(u) != canonical(v))
                fail(f"the shop-action prefix differs before the first reroll (event {i + 1} of {eb})")
        else:
            n_same += 1
            if canonical(rule_free(rr.get(s))) != canonical(rule_free(nr.get(s))):
                fail(f"no RR reroll but the game rows differ in {sc.differing_keys(rule_free(rr.get(s)), rule_free(nr.get(s)))}")
            if canonical(x) != canonical(y):
                fail(f"no RR reroll but the blind rows differ ({len(x)} control, {len(y)} RR)")
            if canonical(ex) != canonical(ey):
                fail(f"no RR reroll but the events differ ({len(ex)} control, {len(ey)} RR)")
            if int((rr.get(s) or {}).get("steps", -1)) != int((nr.get(s) or {}).get("steps", -2)):
                fail("no RR reroll but the step counts differ")
    return bad, {"deals": len(deals), "with_reroll": n_rr, "no_reroll": n_same, "failures": len(bad)}


def loophole_failures(name: str, job: dict) -> list[str]:
    bad = c21.loophole_failures(name, job)
    for x in job.get("rr_log", []):
        if x.get("kind") == "reroll":
            cap, a_ = _num(x.get("interest_cap")), _num(x.get("dollars_after"))
            if cap is None or a_ is None or a_ < max(FLOOR_MIN, cap):
                bad.append(f"{name} deal {x.get('seed')} visit {x.get('visit')} reroll k {x.get('k')}: dollars after "
                           f"{x.get('dollars_after')} below the floor (interest_cap {x.get('interest_cap')!r})")
    return bad


# ------------------------------------------------------------------------------------------------ validity
def validity_doc(jobs: list[tuple[str, dict]], stage: str, deals, copies, expected: dict, out: dict,
                 test_block: bool = False, manifest: list[dict] | None = None) -> tuple[dict, list[str]]:
    ref, new = arms(stage)
    jobs = stage_jobs(jobs, stage, test_block)
    merged, cbad = combine(jobs)
    cells, sbad, use = structure(merged, stage, copies, test_block)
    kbad, file_deals = chunk_failures(jobs, stage, copies, use)
    mbad = manifest_failures(manifest, file_deals, deals) if manifest is not None else []
    fails = {g: [] for g in GATES}
    fails["validity"] += cbad + sbad + kbad + mbad
    out["structure_failures"] = list(cbad + sbad + kbad + mbad)
    out["arms_read"] = list(use)
    out.setdefault("cells", {})
    lines = []
    platforms = set()
    out["exits"] = {}
    for k in copies if cells else ():
        for arm in use:
            n, job = cell(k, arm), cells[cell(k, arm)]
            rows = job.get("rows", [])
            try:
                b = rr_accounting_failures(n, job, deals) if is_rr(arm) else c21.accounting_failures(n, job, deals, True)
                if stage == "B":
                    b += s20.lh_scope_failures(n, job, 4)
                lb = loophole_failures(n, job)
                xb, xs = exit_failures(n, job, deals)
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                b, lb, xb, xs = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"], [], [], {}
            pb = []
            want = (expected.get("cells") or {}).get(n)
            for part in job.get("parts", []):
                ident = part["identity"]
                pb += identity_failures(f"{n} ({part['file']})", ident, want)
                platforms.add(str(engine_platform((ident or {}).get("engine"))))
                if str((ident or {}).get("model_sha256")) != PINS[k]:
                    pb.append(f"{n}: model sha256 {str((ident or {}).get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
            fails["validity"] += b
            fails["pins"] += pb
            fails["loophole"] += lb
            fails["exits"] += xb
            out["exits"][n] = xs
            out["cells"][n] = {"copy": k, "agent": job.get("agent"), "arm": arm, "games": len(rows),
                               "failures": {"validity": b, "pins": pb, "loophole": lb, "exits": xb},
                               "identity_sha256": sc.identity_sha256(drop(job.get("identity"), "engine")),
                               "parts": [{"file": p["file"], "deals": p["deals"], "seconds": p["seconds"],
                                          "platform": engine_platform((p["identity"] or {}).get("engine"))}
                                         for p in job.get("parts", [])],
                               "seconds": job.get("seconds")}
            lines.append(f"{n}: games {len(rows)}; validity failures {len(b)}, identity/pin failures {len(pb)}, "
                         f"loophole failures {len(lb)}, exits {xs}")
    paired = ref in use
    out["firing_match"], out["prefix"] = {}, {}
    for k in copies if (cells and paired) else ():
        r_, n_ = cells[cell(k, ref)], cells[cell(k, new)]
        for g, fn in (("firing_match", firing_match_failures), ("prefix", prefix_failures)):
            try:
                gb, summ = fn(f"copy {k}", r_, n_, deals)
            except (KeyError, TypeError, ValueError, AttributeError) as e:
                gb, summ = [f"copy {k}: {g} check unreadable ({e!r})"], {}
            fails[g] += gb
            out[g][str(k)] = summ
        lines.append(f"copy {k}: firing match {out['firing_match'][str(k)]}; prefix {out['prefix'][str(k)]}")
    out["platforms"] = sorted(platforms)
    out["gates"] = {g: (None if (g in PAIRED_GATES and not paired and test_block) else (not fails[g] and bool(cells)))
                    for g in GATES}
    out["gate_failures"] = fails
    out["status"] = PASS if all(v is not False for v in out["gates"].values()) and cells else INVALID
    for g in GATES:
        lines += [f"FAIL [{g}] {x}" for x in fails[g][:30]] + ([f"... {len(fails[g]) - 30} more [{g}]"]
                                                               if len(fails[g]) > 30 else [])
    lines.append("gates: " + ", ".join(f"{g} {'n/a' if out['gates'][g] is None else ('PASS' if out['gates'][g] else 'FAIL')}"
                                       for g in GATES))
    lines.append(f"validity Stage {stage} (deals {deals.start}..{deals[-1]}, arms {list(use)}): {out['status']}")
    return out, lines


def _load_sizing(path) -> tuple[dict | None, dict]:
    if not path:
        return None, {}
    p = resolve(path)
    doc, sha = s10.load_doc(p, SIZING_TOOL)
    return doc, {rel(p): sha}


def cmd_validity(a) -> int:
    copies = tuple(sorted(a.copies))
    try:
        sizing, sin = _load_sizing(a.sizing)
        deals = block_of(a.stage, a.test_block, copies, sizing, a.council_confirmed)
        expected, esha = s10.load_doc(resolve(a.expected), PINS_TOOL)
        if expected.get("stage") != a.stage or sorted(expected.get("copies", [])) != list(copies):
            raise Refused(f"{a.expected}: pins of stage {expected.get('stage')} copies {expected.get('copies')}, not "
                          f"{a.stage} {list(copies)}")
        manifest = read_manifest(a.manifest) if a.manifest else None
    except (Refused, OSError, ValueError, KeyError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)]))
              + "\nvalidity: FAIL (nothing checked)")
        return 1
    out = {"tool": VALIDITY_TOOL, "stage": a.stage, "seeds": [deals.start, deals.stop], "test_block": bool(a.test_block),
           "copies": list(copies), "expected": {rel(resolve(a.expected)): esha}, "sizing": sin,
           "council_confirmed": a.council_confirmed,
           "manifest": {rel(resolve(a.manifest)): sha256_file(resolve(a.manifest))} if a.manifest else None,
           "results": [], "cells": {}, "status": INVALID, "gates": {g: False for g in GATES}}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        jobs, files = load_results(a.results)
        out["results"] = files
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED unreadable results: {e!r}"]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, a.stage, deals, copies, expected, out, bool(a.test_block), manifest)
    p.write_text(s10.text_json(V))
    print("\n".join((["TEST BLOCK (not a production block)"] if a.test_block else []) + lines))
    return 0 if V["status"] == PASS else 1


# ------------------------------------------------------------------------------------------------ measures
def rr_evals(job: dict) -> list[dict]:
    return [e for e in job.get("rr_log", []) if e.get("kind") == "eval"]


def failure_rate(logs: list[dict]) -> dict:
    """shop21 rule 2: (current + pre-flight + scorer failures) / (current + pre-flight attempts)."""
    return c21.failure_rate(logs)


def _q(v: list[float]) -> dict:
    return {"n": len(v), "mean": float(np.mean(v)) if v else None, "median": float(np.median(v)) if v else None,
            "min": min(v) if v else None, "max": max(v) if v else None}


def _by_ante(rows: list[dict], antes, key: str) -> dict:
    vals = collections.defaultdict(list)
    for r in rows:
        for v in r.get("visits") or []:
            if _i(v.get("ante")) in antes and _num(v.get(key)) is not None:
                vals[_i(v["ante"])].append(float(v[key]))
    return {str(a): {"n": len(x), "mean": float(np.mean(x)), "sum": float(np.sum(x))} for a, x in sorted(vals.items())}


def arm_measures(job: dict) -> dict:
    """Arm-level descriptive measures from the game rows (both arms)."""
    rows = job.get("rows", [])
    n = max(1, len(rows))
    return {"games": len(rows), "blinds_mean": float(np.mean([float(r["blinds"]) for r in rows])) if rows else None,
            "wins": sum(int(r["won"]) for r in rows),
            "wins_deals": sorted(int(r["seed"]) for r in rows if int(r["won"])),
            "losses_by_ante": dict(sorted(collections.Counter(str(r.get("ante")) for r in rows if not int(r["won"])).items())),
            "dollars_at_shop_entry_by_ante": _by_ante(rows, range(1, 9), "dollars_in"),
            "ante78": {"dollars_in": _by_ante(rows, (7, 8), "dollars_in"),
                       "agent_joker_buys_per_game": sum(v["sum"] for v in _by_ante(rows, (7, 8), "joker_buys").values()) / n,
                       "agent_rerolls_per_game": sum(v["sum"] for v in _by_ante(rows, (7, 8), "rerolls").values()) / n},
            "mr_bones_saves": s20.mr_bones(job),
            "mr_bones_deals": sorted({int(b["seed"]) for b in job.get("blinds", [])
                                      if b["outcome"] == "beaten" and int(b["chips"]) < int(b["target"])}),
            "worker_seconds_per_game": float(job.get("seconds") or 0.0) / n}


def rr_measures(cells: dict, stage: str, copies, use=None) -> dict:
    """Stage A / B descriptive measures (plan section 4): RR firings, rerolls, spend, swaps by k, retention, failures,
    runtime, stops, held cash jokers; per arm money, Ante 7-8, losses, Mr. Bones; next blind for first RR-only swaps."""
    ref, new = arms(stage)
    paired = use is None or ref in use
    out = {"copies": {}, "arms": {}}
    ev_all, rao_all, tr_k0, tr_rr, tr_rao, fir_all = [], [], [], [], [], []
    spend_ante, swaps_k = collections.Counter(), collections.Counter()
    for k in copies:
        j = cells[cell(k, new)]
        c = cells.get(cell(k, ref)) if paired else None
        rows = j["rows"]
        n = max(1, len(rows))
        fir = [f for fs in heads_of(j).values() for f in fs]
        evs = rr_evals(j)
        for f in fir:
            for x in f["rerolls"]:
                spend_ante[str(x.get("ante"))] += _i(x.get("price"), 0)
            if (sk := _i(f["head"].get("firing_swap_k"), -1)) >= 0:
                swaps_k[str(sk)] += 1
        out["copies"][str(k)] = {
            "games": len(rows), "firings": len(fir), "rao_firings": len(c.get("rao_log", [])) if c else None,
            "rerolls": sum(len(f["rerolls"]) for f in fir),
            "rerolls_per_firing": sum(len(f["rerolls"]) for f in fir) / len(fir) if fir else None,
            "rerolls_per_game": sum(len(f["rerolls"]) for f in fir) / n,
            "rerolls_per_firing_hist": dict(sorted(collections.Counter(str(len(f["rerolls"])) for f in fir).items())),
            "spend_per_game": sum(int(r.get("rr_spend", 0)) for r in rows) / n,
            "games_rerolled": sum(1 for r in rows if int(r.get("rr_rerolls", 0)) > 0),
            "games_rr_only_swap": sum(1 for r in rows if int(r.get("rr_swaps_rr", 0)) > 0),
            "rr_only_swaps": sum(int(r.get("rr_swaps_rr", 0)) for r in rows),
            "swaps_k0": sum(int(r.get("rr_swaps_k0", 0)) for r in rows),
            "rao_swaps": sum(int(r.get("rao_swaps", 0)) for r in c["rows"]) if c else None,
            "stops": dict(sorted(collections.Counter(f["head"].get("firing_stop") for f in fir).items())),
            "rr_seconds_per_game": sum(float(r.get("rr_seconds", 0.0)) for r in rows) / n,
            "failure_rate": {new: failure_rate(evs), **({ref: failure_rate(c.get("rao_log", []))} if c else {})}}
        ev_all += evs
        fir_all += fir
        tr_k0 += [t for t in j.get("rr_track", []) if _i(t.get("k"), -1) == 0]
        tr_rr += [t for t in j.get("rr_track", []) if _i(t.get("k"), -1) >= 1]
        if c:
            rao_all += c.get("rao_log", [])
            tr_rao += c.get("rao_track", [])
    for arm in ((ref, new) if paired else (new,)):
        out["arms"][arm] = {str(k): arm_measures(cells[cell(k, arm)]) for k in copies}
    out["spend_by_ante"] = dict(sorted(spend_ante.items()))
    out["swaps_by_k"] = dict(sorted(swaps_k.items(), key=lambda x: int(x[0])))
    out["swap_stats"] = {"k0": c21.swap_stats([e for e in ev_all if _i(e.get("k")) == 0]),
                         "rr_only": c21.swap_stats([e for e in ev_all if _i(e.get("k"), 0) >= 1]),
                         **({ref: c21.swap_stats(rao_all)} if paired else {})}
    out["failure_rate"] = {new: failure_rate(ev_all), **({ref: failure_rate(rao_all)} if paired else {})}
    out["retention"] = {"rr_only": c21.retention(tr_rr), "k0": c21.retention(tr_k0),
                        **({ref: c21.retention(tr_rao)} if paired else {})}
    rer = [f for f in fir_all if f["rerolls"]]
    out["held_per_rerolled_visit"] = {
        "visits": len(rer), **{x: {"visits_holding": sum(1 for f in rer if _i(f["head"].get(x), 0) > 0),
                                   "mean": float(np.mean([_i(f["head"].get(x), 0) for f in rer])) if rer else None}
                               for x in rao.RR_EVAL_FIELDS}}
    out["stops"] = dict(sorted(collections.Counter(f["head"].get("firing_stop") for f in fir_all).items()))
    if paired:
        pairs = []
        for k in copies:
            j = cells[cell(k, new)]
            pairs.append((cells[cell(k, ref)], {"blinds": j.get("blinds", []), "hands": j.get("hands", []),
                                                "rao_track": [t for t in j.get("rr_track", []) if _i(t.get("k"), -1) >= 1]}))
        out["next_blind_rr_only"] = c21.next_blind(pairs)
    out["predicted_r"] = {"k0": _q([float(e["r"]) for e in ev_all if e.get("outcome") == "swap" and _i(e.get("k")) == 0]),
                          "rr_only": _q([float(e["r"]) for e in ev_all if e.get("outcome") == "swap" and _i(e.get("k"), 0) >= 1]),
                          **({ref: _q([float(e["r"]) for e in rao_all if e.get("outcome") == "swap"])} if paired else {})}
    ob = {}
    for arm in ((ref, new) if paired else (new,)):
        per_c = {k: s16.obelisk_stats(cells[cell(k, arm)].get("blinds", []), cells[cell(k, arm)].get("hands", []))
                 for k in copies}
        p, r = s16.obelisk_lines(arm, per_c, label=lambda k, arm=arm: cell(k, arm))
        ob[arm] = {"pooled": p, "per_copy": r}
    out["obelisk"] = ob
    return out


def measure_lines(M: dict, stage: str) -> list[str]:
    ref, new = arms(stage)
    L = []
    for k, c in M["copies"].items():
        L.append(f"   copy {k}: {new} games {c['games']}; firings {c['firings']} (RAO {c['rao_firings']}); rerolls "
                 f"{c['rerolls']} ({c['rerolls_per_game']:.2f}/game, {(c['rerolls_per_firing'] or 0):.2f}/firing, "
                 f"hist {c['rerolls_per_firing_hist']}); spend/game {c['spend_per_game']:.2f}; games rerolled "
                 f"{c['games_rerolled']}; games with an RR-only swap {c['games_rr_only_swap']} ({c['rr_only_swaps']} "
                 f"swaps); k=0 swaps {c['swaps_k0']} (RAO swaps {c['rao_swaps']})")
        L.append(f"      stops {c['stops']}; RR s/game {c['rr_seconds_per_game']:.3f}; R failures {c['failure_rate']}")
    for arm, per in M["arms"].items():
        for k, a in per.items():
            L.append(f"   {arm} copy {k}: blinds {a['blinds_mean']}; wins {a['wins']} {a['wins_deals']}; losses by ante "
                     f"{a['losses_by_ante']}; Mr. Bones saves {a['mr_bones_saves']} {a['mr_bones_deals']}; worker "
                     f"s/game {a['worker_seconds_per_game']:.2f}")
            L.append(f"      dollars at shop entry by ante {{ante: mean}} "
                     f"{ {x: round(v['mean'], 1) for x, v in a['dollars_at_shop_entry_by_ante'].items()} }; Antes 7-8: "
                     f"dollars {({x: round(v['mean'], 1) for x, v in a['ante78']['dollars_in'].items()})}, agent joker "
                     f"buys/game {a['ante78']['agent_joker_buys_per_game']:.2f}, agent rerolls/game "
                     f"{a['ante78']['agent_rerolls_per_game']:.2f}")
    L.append(f"   RR spend by ante {M['spend_by_ante']}; swaps by k {M['swaps_by_k']}; stops {M['stops']}")
    for t, s in M["swap_stats"].items():
        L.append(f"   executed swaps {t}: r {s['r']}; lb {s['lb']}; top sold {s['sold'][:8]}; top bought {s['bought'][:8]}")
    L.append(f"   R failure share (shop21 rule 2) by arm: {M['failure_rate']}")
    sh = lambda a, b: "n/a" if not b else f"{a / b:.2f}"  # noqa: E731
    for t, r in M["retention"].items():
        L.append(f"   retention {t} ({r['swaps']} buys): sold by the agent within 1 completed blind {r['sold1']}/"
                 f"{r['eligible1']} eligible ({sh(r['sold1'], r['eligible1'])}), within 3 {r['sold3']}/{r['eligible3']} "
                 f"({sh(r['sold3'], r['eligible3'])}); held to the end {r['held_to_end']}; removals {r['by']}")
    L.append(f"   held Bull / Bootstraps / Flash per rerolled visit: {M['held_per_rerolled_visit']}")
    L.append(f"   predicted r of executed swaps: {M['predicted_r']}")
    if "next_blind_rr_only" in M:
        nb = M["next_blind_rr_only"]
        L.append(f"   next blind after the first RR-only swap (vs the control's same blind): matched {nb['matched']}, "
                 f"sign pairs {nb['n_sign']}, RR higher {nb['r_higher']} ({nb['share_higher']}); realized ratio mean "
                 f"{np.mean(nb['ratios']) if nb['ratios'] else float('nan'):+.3f} vs predicted r "
                 f"{np.mean(nb['predicted_r']) if nb['predicted_r'] else float('nan'):+.3f}")
    L.append("Obelisk tracking line (standing owner item; shop16_check's code):")
    for o in M["obelisk"].values():
        L += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    return L


def stop_rules(games_per_copy: dict, rr_only_per_copy: dict, fr: dict, ret: dict, upper: float) -> dict:
    """The four Stage A stop rules on valid evidence (plan section 4). Each: {fired, applicable, ...}."""
    total, got = sum(games_per_copy.values()), sum(rr_only_per_copy.values())
    need_pool = ceil_pct(EXPO_POOLED, total)
    need_copy = {k: ceil_pct(EXPO_COPY, n) for k, n in games_per_copy.items()}
    r1 = {"applicable": True, "pooled": got, "of": total, "need_pooled": need_pool, "copies": dict(rr_only_per_copy),
          "need_copy": need_copy,
          "fired": got < need_pool or any(rr_only_per_copy[k] < need_copy[k] for k in games_per_copy)}
    r2 = {"applicable": fr["attempts"] > 0, **fr, "fired": fr["attempts"] > 0 and fr["failures"] > FAIL_MAX * fr["attempts"]}
    gated = ret["eligible1"] >= UNDONE_MIN
    r3 = {"applicable": gated, "eligible": ret["eligible1"], "minimum": UNDONE_MIN, "censored": ret["censored1"],
          "sold_within_1": ret["sold1"], "share": ret["undone_share"],
          "fired": gated and 2 * ret["sold1"] >= ret["eligible1"]}
    r4 = {"applicable": True, "upper": upper, "fired": upper < 0}
    return {"1_exposure": r1, "2_failure": r2, "3_undone": r3, "4_harm": r4}


def sizing(s_a: float) -> dict:
    """Plan section 5: s_plan = max(s_A x 1.0533 x 1.129, 0.933); N = ceil(7.85 s_plan^2 / 0.15^2) up to a multiple of
    50, at least 400; N > 600: the council confirms; N > 1000: block amendment first."""
    s_plan = max(s_a * S_MULT * S_RATIO, S_FLOOR)
    raw = math.ceil(N_COEF * s_plan ** 2 / MEI ** 2 - 1e-9)        # 1e-9: float noise at an exact integer
    n = max(N_MIN, -(-raw // N_STEP) * N_STEP)
    status = SIZED if n <= N_COUNCIL else (COUNCIL if n <= N_BLOCK else AMEND)
    return {"s_A": s_a, "multiplier": S_MULT, "ratio": S_RATIO, "floor": S_FLOOR, "s_plan": s_plan, "n_raw": raw,
            "N": n, "status": status, "council_confirms": n > N_COUNCIL, "block_amendment": n > N_BLOCK}


def projection(n: int, mac_s: float, linux_s: float, start: dt.datetime, cutoff: dt.datetime,
               tail: float = 1.0) -> dict:
    """Plan sections 5-6: the Mac (W=12) takes whole 50-deal chunks from the block start, then 10-deal chunks, while
    each fits before the cutoff (per-game worker seconds x tail factor); Linux (W=8) plays the rest."""
    per_deal_mac = GAMES_PER_DEAL * mac_s * tail / W_MAC
    per_deal_lin = GAMES_PER_DEAL * linux_s * tail / W_LINUX
    avail = max(0.0, (cutoff - start).total_seconds())
    used, mac_deals, chunks = 0.0, 0, []
    for size in (CHUNK, LAST_CHUNK):
        while mac_deals + size <= n and used + size * per_deal_mac <= avail:
            chunks.append(size)
            mac_deals += size
            used += size * per_deal_mac
    lin = n - mac_deals
    return {"N": n, "games": GAMES_PER_DEAL * n, "mac_seconds_per_game": mac_s, "linux_seconds_per_game": linux_s,
            "tail_factor": tail, "mac_start": start.isoformat(), "mac_cutoff": cutoff.isoformat(),
            "mac_chunks": chunks, "mac_deals": mac_deals, "mac_games": GAMES_PER_DEAL * mac_deals,
            "mac_hours": round(used / 3600, 2), "linux_deals": lin, "linux_games": GAMES_PER_DEAL * lin,
            "linux_hours": round(lin * per_deal_lin / 3600, 2),
            "linux_alone_hours": round(n * per_deal_lin / 3600, 2), "mac_alone_hours": round(n * per_deal_mac / 3600, 2),
            "workers": {"mac": W_MAC, "linux": W_LINUX}}


def _deal_diff(cells: dict, stage: str, deals, copies) -> dict:
    ref, new = arms(stage)
    xs = [s20.vec(cells[cell(k, new)], deals) for k in copies]
    ys = [s20.vec(cells[cell(k, ref)], deals) for k in copies]
    P = s20.primary(xs, ys)
    for k, c in zip(copies, P["copies"]):
        c["copy"] = k
    return P


def _valid(gates: dict) -> bool:
    return bool(gates) and all(v is not False for v in gates.values())


# ------------------------------------------------------------------------------------------------ Stage A
def compute_a(cells: dict, deals, copies, gates: dict, test_block: bool, use=None) -> dict:
    ref, new = arms("A")
    paired = use is None or ref in use
    M = rr_measures(cells, "A", copies, use)
    P = _deal_diff(cells, "A", list(deals), copies) if paired else None
    valid = _valid(gates)
    R = {"stage": "A", "n_deals": len(deals), "blinds": P, "measures": M, "valid": valid, "test_block": test_block}
    if test_block:
        R.update(status="TEST BLOCK", stop_rules=None, sizing=None)
        return R
    if not valid:
        R.update(status=INVALID, stop_rules=None, sizing=None)
        return R
    games = {k: M["copies"][str(k)]["games"] for k in copies}
    rro = {k: M["copies"][str(k)]["games_rr_only_swap"] for k in copies}
    rules = stop_rules(games, rro, M["failure_rate"][new], M["retention"]["rr_only"], P["upper"])
    fired = [n for n, r in rules.items() if r["fired"]]
    R.update(stop_rules=rules, fired=fired, status=STOP if fired else PASS)
    R["sizing"] = sizing(P["sd"]) if not fired else None
    return R


def text_a(R: dict) -> list[str]:
    P = R["blinds"]
    L = []
    if R["status"] == INVALID:
        L.append("STATUS: INVALID EVIDENCE (a gate failed): no stop-rule reading, no Stage B sizing or launch; diagnosis "
                 "to the council")
    if P:
        L.append(f"Blinds RRAO - RAO, deal-paired copies-mean over {R['n_deals']} deals: {fmt(P['P'], P['h'])} (sd "
                 f"{P['sd']:.4f}) -- DESCRIPTIVE except stop rule 4"
                 + (", NON-INFERENTIAL (invalid evidence)" if not R["valid"] else ""))
        for c in P["copies"]:
            L.append(f"   copy {c['copy']}: RRAO {c['mean_x']:.3f} vs RAO {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}")
    L.append("Measures:")
    L += measure_lines(R["measures"], "A")
    if R["status"] in (PASS, STOP):
        L.append("Stop rules (valid evidence):")
        for n, r in R["stop_rules"].items():
            L.append(f"   {n}: {'FIRED' if r['fired'] else 'not fired'}{'' if r['applicable'] else ' (not applicable)'}: "
                     + ", ".join(f"{k} {v}" for k, v in r.items() if k not in ("fired", "applicable")))
        L.append(f"STATUS: {R['status']}" + (f" (rules {R['fired']}): stop shop25 before Stage B; the council reviews "
                                               f"the diagnosis" if R["status"] == STOP else ""))
        if R.get("sizing"):
            s = R["sizing"]
            L.append(f"Sizing: s_A {s['s_A']:.4f} x {s['multiplier']} x {s['ratio']} -> s_plan {s['s_plan']:.4f} (floor "
                     f"{s['floor']}); raw N {s['n_raw']}; N {s['N']} ({s['status']})"
                     + ("; N > 600: the council confirms before any Stage B game" if s["council_confirms"] else "")
                     + ("; N > 1000: the block amendment is settled and logged first" if s["block_amendment"] else ""))
    if R["test_block"]:
        L.append("TEST BLOCK: gates computed; no stop-rule reading, no sizing")
    return L


# ------------------------------------------------------------------------------------------------ Stage B
def verdict_b(valid: bool, exposed: bool, lower: float, upper: float) -> tuple[str, list[str]]:
    """Plan section 5, in order: INVALID EVIDENCE; HURTS (upper < 0, whatever the exposure); HELPS (lower > 0 and the
    exposure gate) else INSUFFICIENT SWAP EXPOSURE; else NO MEASURED READING. Routes: HELPS -> RR replaces R; HURTS or
    NMR with upper < +0.15 -> little added; NMR otherwise -> recorded; INVALID / NEX: none."""
    if not valid:
        return INVALID, []
    if upper < 0:
        return HURTS, [ROUTE_LITTLE]
    if lower > 0:
        return (HELPS, [ROUTE_HELPS]) if exposed else (NEX, [])
    return NMR, [ROUTE_LITTLE if upper < MEI else ROUTE_OTHER]


def compute_b(cells: dict, deals, copies, gates: dict, test_block: bool, use=None) -> dict:
    ref, new = arms("B")
    paired = use is None or ref in use
    M = rr_measures(cells, "B", copies, use)
    P = _deal_diff(cells, "B", list(deals), copies) if paired else None
    need = ceil_pct(EXPO_B, len(deals))
    swap = {str(k): M["copies"][str(k)]["games_rr_only_swap"] for k in copies}
    rer = {str(k): M["copies"][str(k)]["games_rerolled"] for k in copies}
    exposed = all(v >= need for v in swap.values()) and len(swap) == len(COPIES)
    valid = _valid(gates)
    v, routes = verdict_b(valid, exposed, P["lower"], P["upper"]) if P else (None, [])
    if test_block:
        v, routes = None, []
    expo = {"need": need, "of": len(deals), "rr_only_swap": swap, "rr_only_swap_pooled": sum(swap.values()),
            "rerolled": rer, "rerolled_pooled": sum(rer.values()), "met": exposed}
    if P:
        P["exposure"] = expo
    return {"stage": "B", "n_deals": len(deals), "primary": P, "exposure": expo, "measures": M, "valid": valid,
            "verdict": v, "routes": routes, "test_block": test_block}


def text_b(R: dict) -> list[str]:
    P, e = R["primary"], R["exposure"]
    L = []
    if P:
        L.append(f"Primary P = LH2RRAOa4 minus LH2RAOa4, blinds beaten, deal-paired copies-mean over {R['n_deals']} deals "
                 f"(z 1.96)")
        for c in P["copies"]:
            L.append(f"   copy {c['copy']}: LH2RRAOa4 {c['mean_x']:.3f} vs LH2RAOa4 {c['mean_y']:.3f}; d "
                     f"{fmt(c['d'], c['h'])}; better {c['better']} / worse {c['worse']} / same {c['same']}")
        L.append(f"   P: {fmt(P['P'], P['h'])} (sd {P['sd']:.4f}; unrounded lower {P['lower']!r}, upper {P['upper']!r})"
                 + ("" if R["valid"] else " -- NON-INFERENTIAL (invalid evidence)"))
    L.append(f"   games with any RR reroll: per copy {e['rerolled']}, pooled {e['rerolled_pooled']}; games with an RR-only "
             f"swap: per copy {e['rr_only_swap']}, pooled {e['rr_only_swap_pooled']}")
    L.append(f"   exposure gate for HELPS (every copy >= {e['need']} of {e['of']} games with an RR-only swap): "
             f"{'MET' if e['met'] else 'NOT MET'}")
    fr = R["measures"]["failure_rate"]
    L.append("   R failure fraction by arm: " + "; ".join(
        f"{a} {'not applicable (no attempts)' if f['rate'] is None else f'{f['failures']}/{f['attempts']} = {f['rate']:.4f}'}"
        for a, f in fr.items()))
    if R["test_block"]:
        L.append("   TEST BLOCK: no verdict and no route are taken")
    else:
        L.append(f"   VERDICT: {R['verdict']}" + (" (subject to the loophole review)" if R["verdict"] == HELPS else ""))
        L += [f"   route (plan section 5): {r}" for r in R["routes"]] or [
            "   route: none" + ("; diagnosis to the council" if R["verdict"] in (INVALID, NEX) else "")]
    L.append("Descriptive (wins, Mr. Bones, RR measures):")
    L += measure_lines(R["measures"], "B")
    return L


# ------------------------------------------------------------------------------------------------ readout commands
def _read_inputs(a, stage: str, copies):
    inputs: dict[str, str] = {}
    sizing_doc, sin = _load_sizing(getattr(a, "sizing", None))
    inputs.update(sin)
    deals = block_of(stage, a.test_block, copies, sizing_doc, getattr(a, "council_confirmed", None))
    vp = resolve(a.validity)
    V = json.loads(vp.read_text())
    inputs[rel(vp)] = sha256_file(vp)
    if V.get("tool") != VALIDITY_TOOL or V.get("stage") != stage or V.get("seeds") != [deals.start, deals.stop] or \
            bool(V.get("test_block")) != bool(a.test_block) or V.get("copies") != list(copies):
        raise Refused(f"--validity {rel(vp)} is not a {VALIDITY_TOOL} JSON of this stage, block and these copies")
    if stage == "B" and V.get("sizing") != sin:
        raise Refused("the validity JSON was not computed with this sizing record")
    jobs, files = load_results(a.results)
    if sorted(f["sha256"] for f in files) != sorted(f["sha256"] for f in V.get("results", [])):
        raise Refused("the --results files are not the ones validity examined (sha256 differ)")
    inputs.update({f["path"]: f["sha256"] for f in files})
    merged, cbad = combine(stage_jobs(jobs, stage, a.test_block))
    cells, bad, use = structure(merged, stage, copies, a.test_block)
    if bad or cbad:
        raise Refused(cbad + bad)
    if list(use) != V.get("arms_read"):
        raise Refused(f"arms {list(use)} are not the validated {V.get('arms_read')}")
    for nme, j in cells.items():
        if sc.identity_sha256(drop(j.get("identity"), "engine")) != V["cells"][nme]["identity_sha256"]:
            raise Refused(f"{nme}: identity differs from the validated cell's")
    return deals, V, cells, inputs, use


def _iso(s: str | None) -> dt.datetime:
    t = dt.datetime.now(dt.timezone.utc) if not s else dt.datetime.fromisoformat(s)
    return t if t.tzinfo else t.replace(tzinfo=dt.timezone.utc)


def _readout(a, stage: str) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    copies = tuple(sorted(a.copies))
    try:
        deals, V, cells, inputs, use = _read_inputs(a, stage, copies)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join([f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    vg = V.get("gates") or {}
    gates = {g: (None if vg.get(g) is None and g in PAIRED_GATES and a.test_block else
                 (bool(vg.get(g)) and V.get("status") == PASS)) for g in GATES}
    tb = bool(a.test_block)
    R = (compute_a if stage == "A" else compute_b)(cells, deals, copies, gates, tb, use)
    R.update(gates=gates, copies=list(copies), platforms=V.get("platforms"),
             platform_engines={p: PLATFORM_ENGINES.get(p) for p in V.get("platforms") or []},
             council_confirmed=getattr(a, "council_confirmed", None))
    head = [f"shop25 Stage {stage} readout: {' vs '.join(arms(stage)[::-1])} on the shop13c finals (+ov2), greedy, deals "
            f"{deals.start}..{deals[-1]}, copies {list(copies)}, arms read {list(use)}"] + \
        (["TEST BLOCK: no reading is taken"] if tb else [])
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items()),
                    f"engine platforms: {V.get('platforms')}",
                    "gates: " + ", ".join(f"{g} {'n/a' if v is None else ('PASS' if v else 'FAIL')}" for g, v in gates.items())]
    lines += text_a(R) if stage == "A" else text_b(R)
    sp_doc = None
    if stage == "A" and getattr(a, "sizing_out", None) and R.get("sizing") and not tb:
        sp = resolve(a.sizing_out)
        if sp.exists():
            print(f"REFUSED --sizing-out {rel(sp)} exists (a sizing record is never overwritten)")
            return 1
        s = R["sizing"]
        lo = STAGES["B"]["block"].start
        sp_doc = {"tool": SIZING_TOOL, **s, "deals": [lo, lo + s["N"]] if s["N"] <= N_BLOCK else None}
        if a.mac_seconds_per_game and a.linux_seconds_per_game and a.mac_cutoff:
            sp_doc["projection"] = projection(s["N"], a.mac_seconds_per_game, a.linux_seconds_per_game,
                                              _iso(a.mac_start), _iso(a.mac_cutoff), a.tail_factor)
            pj = sp_doc["projection"]
            lines.append(f"Projection (N {s['N']}, {pj['games']} games): Mac {pj['mac_deals']} deals in chunks "
                         f"{pj['mac_chunks']} ({pj['mac_hours']} h before {pj['mac_cutoff']}); Linux {pj['linux_deals']} "
                         f"deals ({pj['linux_hours']} h); Linux alone {pj['linux_alone_hours']} h; tail x{pj['tail_factor']}")
        else:
            sp_doc["projection"] = None
            lines.append("Projection: not priced (give --mac-seconds-per-game, --linux-seconds-per-game, --mac-cutoff)")
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": A_TOOL if stage == "A" else B_TOOL, "inputs": inputs, **R}),
                              indent=1, sort_keys=True, default=str) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    if sp_doc is not None:
        sp_doc["stage_a_readout"] = {rel(out): sha256_file(out)}
        sp.parent.mkdir(parents=True, exist_ok=True)
        sp.write_text(s10.text_json(sp_doc))
        print(f"sizing record written: {rel(sp)} ({sp_doc['status']}, N {sp_doc['N']})")
    return 0


def cmd_stage_a(a) -> int:
    return _readout(a, "A")


def cmd_stage_b(a) -> int:
    return _readout(a, "B")


# ------------------------------------------------------------------------------------------------ identity (section 6)
def required_games(supplement: bool) -> set[tuple[str, str, int]]:
    ref, new = arms("B")
    req = {(agent(1), arm, d) for d in IDENTITY_DEALS for arm in (ref, new)}
    if supplement:
        req |= {(agent(1), new, d) for d in SUPPLEMENT}
    return req


def _ckpt_lines(paths: list[Path]) -> list[tuple[tuple[str, str, int], dict]]:
    """[((agent, arm, deal), line)] from files named <agent>_<arm>[_partXofY].jsonl[.gz], duplicates kept."""
    out = []
    for p in paths:
        stem = p.name[:-len(".jsonl.gz")] if p.name.endswith(".jsonl.gz") else p.name[:-len(".jsonl")]
        stem = re.sub(r"_part\d+of\d+$", "", stem)
        ag, arm = stem.rsplit("_", 1)
        raw = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
        for line in raw.decode().splitlines():
            if line.strip():
                d = json.loads(line)
                out.append(((ag, arm, int(d["row"]["seed"])), d))
    return out


def expected_streams(arm: str, flags: dict) -> tuple[str, ...]:
    import rust_shop_panel as rsp
    return (*DRIVER_STREAMS, *rsp.arm_streams(arm, flags))


def compare_games(label: str, ga: dict, gb: dict, streams) -> list[str]:
    bad = []
    if canonical(strip_timing(ga.get("row"))) != canonical(strip_timing(gb.get("row"))):
        bad.append(f"{label}: game rows differ in {sc.differing_keys(strip_timing(ga.get('row')), strip_timing(gb.get('row')))}")
    for s in streams:
        if s not in ga or s not in gb:
            bad.append(f"{label}: stream {s} missing on side {'a' if s not in ga else 'b'}")
        elif canonical(strip_timing(ga[s])) != canonical(strip_timing(gb[s])):
            bad.append(f"{label}: stream {s} differs")
    return bad


def _side_games(docs: list[dict]) -> tuple[dict, dict, dict]:
    """({key: [game]}, {(agent, arm): identity list}, {(agent, arm): (seconds, games)}) from results documents."""
    games, idents, secs = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
    for doc in docs:
        for j in doc["results"]:
            ka = (j["agent"], j["arm"])
            idents[ka].append(j.get("identity"))
            secs[(ka, "s")] += float(j.get("seconds") or 0.0)
            secs[(ka, "n")] += len(j.get("rows", []))
            streams = expected_streams(j["arm"], (j.get("identity") or {}).get("flags") or {})
            per = {k: by_seed(j[k]) for k in streams if k in j}
            for r in j.get("rows", []):
                s = int(r["seed"])
                games[(*ka, s)].append({"row": r, **{k: per[k].get(s, []) for k in per}})
    return games, idents, secs


def coverage_of(game: dict) -> tuple[int, int]:
    """(1 if a reroll row is followed by an evaluation with a scoring attempt else 0, executed k >= 1 swaps)."""
    lg = game.get("rr_log", [])
    att = any(x.get("kind") == "reroll" and y.get("kind") == "eval" and
              (_i(y.get("current_attempt"), 0) == 1 or _i(y.get("preflight_attempts"), 0) > 0)
              for x, y in zip(lg, lg[1:]))
    sw = sum(1 for e in lg if e.get("kind") == "eval" and e.get("outcome") == "swap" and _i(e.get("k"), 0) >= 1)
    return int(att), sw


def identity_compare(docs_a: list[dict], docs_b: list[dict], ck_a: list | None, ck_b: list | None,
                     supplement: bool = False) -> dict:
    """Plan section 6 (module docstring, identity). Returns {pass, failures, coverage, ...}."""
    bad, cov = [], collections.Counter()
    req = required_games(supplement)
    ga, ia, sa = _side_games(docs_a)
    gb, ib, sb = _side_games(docs_b)
    platforms, secs = {}, {}
    for side, idents, sx in (("a", ia, sa), ("b", ib, sb)):
        for ka, ids in idents.items():
            lab = f"{ka[0]} {ka[1]} side {side}"
            platforms[lab] = sorted({str(engine_platform((i or {}).get("engine"))) for i in ids})
            for i in ids:
                if engine_platform((i or {}).get("engine")) is None:
                    bad.append(f"{lab}: engine {(i or {}).get('engine')} is not a platform identity")
            secs[lab] = sx[(ka, "s")] / max(1, sx[(ka, "n")])
    for ka in sorted(set(ia) | set(ib)):
        all_ids = ia.get(ka, []) + ib.get(ka, [])
        if any(canonical(drop(i, "engine")) != canonical(drop(all_ids[0], "engine")) for i in all_ids):
            bad.append(f"{ka[0]} {ka[1]}: identities differ beyond the engine")
    sources = {"results a": ga, "results b": gb}
    if ck_a is not None and ck_b is not None:
        for nm, lines in (("ckpt a", ck_a), ("ckpt b", ck_b)):
            d = collections.defaultdict(list)
            for key, line in lines:
                d[key].append(line)
            sources[nm] = d
    for nm, src in sources.items():
        for key in sorted(req):
            if len(src.get(key, [])) != 1:
                bad.append(f"{nm}: {key[0]} {key[1]} deal {key[2]} present {len(src.get(key, []))} times (want 1)")
        if extra := sorted(set(src) - req):
            bad.append(f"{nm}: unexpected games {extra[:5]}{' ...' if len(extra) > 5 else ''} (not in the required sets)")
    for key in sorted(req):
        ag, arm, s = key
        lab = f"{ag} {arm} deal {s}"
        x, y = ga.get(key, []), gb.get(key, [])
        if len(x) != 1 or len(y) != 1:
            continue
        ids = (ia.get((ag, arm)) or [{}])[0] or {}
        streams = expected_streams(arm, ids.get("flags") or {})
        b0 = compare_games(f"{lab} (results)", x[0], y[0], streams)
        if "ckpt a" in sources:
            ca, cb = sources["ckpt a"].get(key, []), sources["ckpt b"].get(key, [])
            if len(ca) == 1 and len(cb) == 1:
                b0 += compare_games(f"{lab} (ckpt)", ca[0], cb[0], streams)
        bad += b0
        cov["games_matched"] += int(not b0)
        if is_rr(arm) and not b0:
            att, sw = coverage_of(x[0])
            cov["rr_games_matched"] += 1
            cov["rr_games_reroll_then_scoring"] += att
            cov["rr_post_reroll_swaps"] += sw
    covered = cov["rr_games_reroll_then_scoring"] >= 1 and cov["rr_post_reroll_swaps"] >= 1
    if not covered:
        bad.append("coverage missing: no matched RR game with a reroll followed by a scoring attempt, or no matched "
                   "post-reroll (k >= 1) swap" + ("" if supplement else
                                                   "; play the supplement 963030-963059 (copy s1, LH2RRAOa4) on both "
                                                   "machines and rerun with --supplement"))
    return {"pass": not bad, "failures": bad, "coverage": dict(cov), "covered": covered, "supplement": supplement,
            "required": len(req), "platforms": platforms, "worker_seconds_per_game": secs}


def _out_files(folder: Path) -> tuple[Path | None, list[Path]]:
    return c22._out_files(folder)  # noqa: SLF001


def cmd_identity(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists")
        return 1
    sides, inputs = {}, {}
    try:
        for side, folders in (("a", a.a), ("b", a.b)):
            docs, cks = [], []
            for fo in folders:
                res, ck = _out_files(resolve(fo))
                if res is None:
                    raise Refused(f"no results.json[.gz] in {fo}")
                d, raw = read_results_file(res)
                inputs[rel(res)] = hashlib.sha256(raw).hexdigest()
                docs.append(d)
                cks += _ckpt_lines(ck)
            sides[side] = (docs, cks)
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])) + "\nidentity: FAIL")
        return 1
    R = identity_compare(sides["a"][0], sides["b"][0], sides["a"][1], sides["b"][1], a.supplement)
    R.update(tool=IDENTITY_TOOL, inputs=inputs, timing_keys=list(TIMING_KEYS))
    lines = [f"identity {a.a} vs {a.b}: {'PASS' if R['pass'] else 'FAIL'}",
             f"required games per side {R['required']} (supplement {'in' if a.supplement else 'not given'}); coverage "
             f"{R['coverage']} ({'covered' if R['covered'] else 'NOT COVERED'})",
             f"platforms {R['platforms']}", f"worker seconds per game {R['worker_seconds_per_game']}"]
    lines += [f"FAIL {x}" for x in R["failures"][:40]]
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json(R))
    return 0 if R["pass"] else 1


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("pins", "validity", "stage-a", "stage-b"):
        s = sub.add_parser(name)
        s.add_argument("--copies", nargs="+", type=int, default=list(COPIES), choices=COPIES)
        if name in ("pins", "validity"):
            s.add_argument("--stage", choices=("A", "B"), required=True)
        if name == "pins":
            s.add_argument("--out", required=True)
            continue
        s.add_argument("--results", nargs="+", required=True)
        s.add_argument("--test-block", nargs=2, type=int, default=None, metavar=("START", "N"))
        if name == "validity":
            s.add_argument("--expected", required=True)
            s.add_argument("--json-out", required=True)
            s.add_argument("--sizing", default=None)
            s.add_argument("--council-confirmed", default=None)
            s.add_argument("--manifest", default=None)
        else:
            s.add_argument("--validity", required=True)
            s.add_argument("--out", required=True)
            if name == "stage-a":
                s.add_argument("--sizing-out", default=None)
                s.add_argument("--mac-seconds-per-game", type=float, default=None)
                s.add_argument("--linux-seconds-per-game", type=float, default=None)
                s.add_argument("--mac-start", default=None)
                s.add_argument("--mac-cutoff", default=None)
                s.add_argument("--tail-factor", type=float, default=1.0)
            else:
                s.add_argument("--sizing", default=None)
                s.add_argument("--council-confirmed", default=None)
    s = sub.add_parser("identity")
    s.add_argument("--a", nargs="+", required=True)
    s.add_argument("--b", nargs="+", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--supplement", action="store_true")
    a = p.parse_args(argv)
    return {"pins": cmd_pins, "validity": cmd_validity, "stage-a": cmd_stage_a, "stage-b": cmd_stage_b,
            "identity": cmd_identity}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
