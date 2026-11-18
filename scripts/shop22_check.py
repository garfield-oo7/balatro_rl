"""shop22 (notes/decisions/rust_port/shop22_plan.md sections 3-8, 12, 12b): rule RB (replacement_rule's boss-aware R) on
the fixed shop13c finals (+ov2), greedy, no training. Pins, validity (evidence gates), Stage A's diagnostic readout (stop
rules and the sizing record), Stage B's verdict, and the cross-machine identity comparison. Plays nothing, trains
nothing, never calls git. `pins` needs the engine; the rest reads JSON.

    shop22_check.py pins     --stage A|B --out E22.json [--copies 1 2 3]
    shop22_check.py validity --stage A|B --results R.json [R2.json ...] --expected E22.json --json-out V.json
                             [--sizing SIZING.json (Stage B)] [--test-block START N] [--copies K..]
    shop22_check.py stage-a  --validity V.json --results R.json [..] --out READOUT.json [--sizing-out SIZING.json]
                             [--lh-seconds-per-game S] [--test-block START N] [--copies K..]
    shop22_check.py stage-b  --validity V.json --results R.json [..] --sizing SIZING.json --out READOUT.json
                             [--test-block START N] [--copies K..]
    shop22_check.py identity --a OUT_A --b OUT_B --out ID.json

`--results` takes one or more results files (`results.json` or a finalized `results.json.gz`), one per `--out` folder:
the **combine** merges the jobs of each (agent, arm) across them and refuses a (copy, deal, arm) present twice; a gap
(a deal of the block missing) fails the validity gate.

**Cells.** Stage A: `shop13c_sK+ov2` on RAO (control) and RBAO, block 961100-961249. Stage B: LH2RAOa4 (control) and
LH2RBAOa4, deals 962000 to 962000 + N - 1 with N from Stage A's sizing record.

**pins.** Per copy: the model sha256 equals its pin; the control identity equals the recorded one with the `engine`
block set aside (Stage A: shop17's AO identity.json plus `rao` = replacement_rule.config(); Stage B: shop21's recorded
LH2RAOa4 identity.json), and its engine block is one of the two frozen platform identities (`PLATFORM_ENGINES`: the
Linux manylinux and the Mac arm64 jackdaw 0.2.3 wheels, plan section 6); the RB arm's identity without `rb` equals the
control's without `rao`, and its `rb` block equals `replacement_rule.rb_config()` (R's config + the boss-rule table).

**validity.** Five evidence gates, each a boolean in `gates`:
- `validity`: the combine (no duplicate (copy, deal, arm)), exactly the jobs; per cell each deal once, masked 0, no dead
  end, one game_end row, none truncated; the control's step accounting as shop21's; the RB arm's: engine steps =
  steps = agent steps + AO swaps + RB steps, RB steps = 2 x RB swaps = swap rows = track rows, RB log rows = AO firings
  at Antes 4-6, counters = the log, the schedule (both current attempts, no pre-flight after a current failure, one
  RB and one shadow replacement attempt per good pre-flight), tainted = any failure, divergence = '' when tainted,
  every swap row passing with its two steps; Stage B also LH's scope (Antes 4-8).
- `pins`: every job part's identity equals the expected cell's with the engine set aside, its engine is a platform
  identity, its model sha256 its pin.
- `shadow`: at every RB firing up to and including the game's first divergent firing, the shadow's decision equals
  what the control's R did at the same (copy, deal, visit): the outcome, and for a swap the pair by sort ids.
- `prefix`: no divergent firing: the RB game equals the control end to end (game row without the rao_ / rb_ fields
  and the timing keys, every blind row, the events, the step count). With one: the complete blind rows with
  `blind_no <= blinds_done` at the first divergent firing are equal (inclusive) and the control's first
  `events_before` events of the deal equal the RB arm's (exclusive). A difference after a tainted firing is named.
- `loophole`: beaten blind rows = the game row's blinds, 0 <= blinds <= 24, won iff 24 blinds.

**stage-a** (no verdict). Gates first (any failed: INVALID EVIDENCE, no stop-rule reading, no sizing). Stop rules:
1 exposure (pooled RBAO games with a divergent firing >= ceil(0.10 x games), every copy >= ceil(0.05 x its games);
equality passes); 2 failure share (the five failures over the five attempt counters > 1%, strict; zero attempts: not
applicable); 3 upgrades undone (RB's rb_only and other_pair swaps: gated only with at least 30 having >= 1 completed
blind after, then >= 50% sold by the agent within 1 blind fires; else descriptive). Any fired: STOP. Else PASS and,
outside a test block, the sizing record: s_plan = max(s_A x 1.0533, 0.933), N = ceil(7.85 s_plan^2 / 0.15^2) rounded
up to a multiple of 50, at least 400; a raw N above 1,000 is the owner's decision.

**stage-b.** P = LH2RBAOa4 - LH2RAOa4, deal-paired copies-mean, 95% half-width 1.96 sd / sqrt(N). Order: evidence
gates (INVALID EVIDENCE), exposure (every copy >= ceil(0.10 N) games with a divergent firing, else INSUFFICIENT
EXPOSURE), HELPS / HURTS / NO MEASURED READING (strict); routes of plan section 5. The readout names every input's
sha256, the platform identities seen and the sizing record's sha256.

**identity** (plan section 6): two `--out` folders' raw results (`results.json[.gz]` and `ckpt/*.jsonl[.gz]`), per
(agent, arm, deal): the game row (nested visits) and every stream the arm writes plus events and hand_events, equal
after removing only the keys `TIMING_KEYS` at any depth; a stream missing on either side fails. Identities: equal with
the engine set aside, each engine a platform identity.

`--test-block START N` (the smoke) reads another block outside both reserved blocks, the panel and the identity deals,
labels every output TEST BLOCK and takes no reading, no sizing and no verdict; `--copies` other than 1 2 3 needs it.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import shop09_check as sc  # noqa: E402
import shop10_check as s10  # noqa: E402
import shop11_check as s11  # noqa: E402
import shop14_check as s14  # noqa: E402
import shop16_check as s16  # noqa: E402
import shop20_check as s20  # noqa: E402
import shop21_check as c21  # noqa: E402

COPIES = (1, 2, 3)
STAGES = {"A": {"ref": "RAO", "new": "RBAO", "block": range(961_100, 961_250)},
          "B": {"ref": "LH2RAOa4", "new": "LH2RBAOa4", "block": range(962_000, 963_000)}}
PANEL = range(100_000, 100_300)
SMOKE, IDENTITY_DEALS, REVIEW_DEALS = range(961_000, 961_010), range(961_010, 961_020), range(961_020, 961_030)
PINS = s20.PINS
SHOP17_BASELINE = c21.SHOP17_BASELINE
SHOP21_BASELINE = ROOT / "data" / "shop21_rao_952000" / "shop_baseline"
#: the two frozen engine identities (plan section 6; balatro_wrappers.OFFICIAL_WHEELS)
PLATFORM_ENGINES = {
    "linux": {"version": "0.2.3", "wheel": "jackdaw-0.2.3-cp312-abi3-manylinux_2_28_x86_64.whl",
              "wheel_sha256": "07d093d1ec1669cf76fe2cc6966fb33e35671fc591f442737412ffd16f1025a8"},
    "mac": {"version": "0.2.3", "wheel": "jackdaw-0.2.3-cp312-abi3-macosx_11_0_arm64.whl",
            "wheel_sha256": "cded1ff536fd55edd5ef2499b4710f5123916c282f1970b669793437c17c4cd1"}}
#: the only keys the identity comparison and the no-divergence identity remove, at any depth (plan section 6)
TIMING_KEYS = ("seconds", "rao_seconds", "rb_seconds", "valuation_seconds", "decision_seconds")
DRIVER_STREAMS = ("events", "hand_events")
GATES = ("validity", "pins", "shadow", "prefix", "loophole")
R_ANTES = (4, 5, 6)
WIN_BLINDS = 24
MARGIN, RESERVE = 0.15, 25
EXPO_POOLED, EXPO_COPY, EXPO_B = 10, 5, 10        # percent (plan sections 4 and 5)
FAIL_MAX = 0.01                                   # failure share above 1% (strict)
UNDONE_MIN, UNDONE_MAX = 30, 0.50                 # rule 3 gated with >= 30 eligible swaps; >= 50% fires
# sizing (plan section 5)
S_MULT, S_FLOOR, MEI, N_COEF, N_MIN, N_STEP, N_MAX = 1.0533, 0.933, 0.15, 7.85, 400, 50, 1000
Z95 = 1.96
INVALID, STOP, PASS = "INVALID EVIDENCE", "STOP", "PASS"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "INSUFFICIENT EXPOSURE"
ROUTE_HELPS = "RB replaces R in the reference shop rule (LH2RBAOa4)"
ROUTE_BOUND = ("this RB specification at this margin is bounded on these three finals; other boss-aware estimators are "
               "not shown exhausted, and moving board work on (for example to a clear-the-target objective) is a "
               "resource decision")
ROUTE_OTHER = "recorded; not rerun without a new reason"
#: boss groups for the readout (plan section 1)
GROUPS = {"one_hand": ("bl_flint", "bl_psychic", "bl_head", "bl_goad", "bl_club", "bl_window", "bl_plant", "bl_pillar",
                       "bl_manacle", "bl_arm", "bl_hook", "bl_ox", "bl_tooth"),
          "resources": ("bl_water", "bl_needle", "bl_wall"),
          "other": ("bl_house", "bl_fish", "bl_wheel", "bl_mark", "bl_mouth", "bl_eye", "bl_serpent")}
PINS_TOOL, VALIDITY_TOOL, A_TOOL, B_TOOL, SIZING_TOOL, IDENTITY_TOOL = (
    "shop22_check pins", "shop22_check validity", "shop22_check stage-a", "shop22_check stage-b",
    "shop22_check sizing", "shop22_check identity")
Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
by_seed, drop = s20.by_seed, s20.drop
ceil_pct = c21.ceil_pct
_num = c21._num  # noqa: SLF001


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def arms(stage: str) -> tuple[str, str]:
    return STAGES[stage]["ref"], STAGES[stage]["new"]


def group_of(key: str) -> str:
    return next((g for g, keys in GROUPS.items() if key in keys), "unknown")


def strip_timing(x):
    """`x` without the TIMING_KEYS at any depth (nothing else removed)."""
    if isinstance(x, dict):
        return {k: strip_timing(v) for k, v in x.items() if k not in TIMING_KEYS}
    if isinstance(x, list):
        return [strip_timing(v) for v in x]
    return x


def rule_free(row: dict | None) -> dict:
    """A game row without the rule fields (rao_*, rb_*) and the timing keys."""
    return strip_timing({k: v for k, v in (row or {}).items() if not (k.startswith("rao_") or k.startswith("rb_"))})


def block_of(stage: str, test_block, copies, sizing: dict | None = None) -> range:
    """The deals: Stage A its block, Stage B the sized first N of its block, or a test block (outside both reserved
    blocks, the panel and the identity deals; the only way to use fewer copies)."""
    copies = tuple(sorted(copies))
    if not test_block:
        if copies != COPIES:
            raise Refused(f"--copies {list(copies)}: a production block needs all three copies (only a test block may "
                          f"use fewer)")
        if stage == "A":
            return STAGES["A"]["block"]
        if not sizing or sizing.get("tool") != SIZING_TOOL or sizing.get("status") != "SIZED":
            raise Refused("Stage B needs a SIZED shop22 sizing record (--sizing)")
        lo, n = STAGES["B"]["block"].start, int(sizing["N"])
        if sizing.get("deals") != [lo, lo + n] or not N_MIN <= n <= N_MAX:
            raise Refused(f"the sizing record's deals {sizing.get('deals')} are not 962000 + N, N {n}")
        return range(lo, lo + n)
    b = range(int(test_block[0]), int(test_block[0]) + int(test_block[1]))
    for r in (STAGES["A"]["block"], STAGES["B"]["block"], PANEL, IDENTITY_DEALS):
        if b.start <= r[-1] and r.start <= b[-1]:
            raise Refused(f"--test-block {b.start}+{len(b)} overlaps {r.start}-{r[-1]}")
    if len(b) < 2:
        raise Refused(f"--test-block {b.start}+{len(b)}: at least 2 deals")
    return b


# ------------------------------------------------------------------------------------------------ results and combine
def read_results_file(p: Path) -> tuple[dict, bytes]:
    """(the parsed results document, its raw bytes) of results.json or a finalized results.json.gz."""
    raw = Path(p).read_bytes()
    text = gzip.decompress(raw) if str(p).endswith(".gz") else raw
    return json.loads(text), raw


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
               "lh_log", "rao_log", "rao_track", "rb_log", "rb_track")
RULE_STREAMS = ("rao_log", "rao_track", "rb_log", "rb_track")


def combine(jobs: list[tuple[str, dict]]) -> tuple[list[dict], list[str]]:
    """Merge the jobs of each (agent, arm) across files (plan section 6 "Combine"). Refused cases are returned as
    failures: a (copy, deal, arm) in two parts, or parts whose identities differ beyond the engine. Each merged job
    keeps `parts` [{file, identity, deals, seconds}]."""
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
            m["parts"].append({"file": f, "identity": j.get("identity"), "deals": len(deals),
                               "seconds": float(j.get("seconds") or 0.0)})
            m["seconds"] += float(j.get("seconds") or 0.0)
            for k in STREAM_KEYS:
                m[k] += list(j.get(k, []))
        for k in RULE_STREAMS:                       # a rule stream only when the parts carry it (the arm writes it)
            if not all(k in j for _, j in parts):
                if any(k in j for _, j in parts):
                    bad.append(f"{ag} {arm}: stream {k} present in some parts only")
                m.pop(k)
        out.append(m)
    return out, bad


def structure(jobs: list[dict], stage: str, copies) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in copies for arm in arms(stage)}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs: {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    return ({} if bad else {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}), bad


# ------------------------------------------------------------------------------------------------ pins
def engine_platform(eng) -> str | None:
    """'linux' / 'mac' when `eng` is exactly a frozen platform identity, else None."""
    return next((p for p, e in PLATFORM_ENGINES.items() if canonical(eng) == canonical(e)), None)


def control_identity(stage: str, k: int) -> tuple[dict, str]:
    """(the recorded control identity, the sha256 of the file it came from)."""
    import replacement_rule as rao
    if stage == "A":
        p = SHOP17_BASELINE / f"{agent(k)}+shopAO" / "identity.json"
        return {**sc.strip_record_keys(json.loads(p.read_text())), "rao": rao.config()}, sha256_file(p)
    p = SHOP21_BASELINE / f"{agent(k)}+shopLH2RAOa4" / "identity.json"
    return sc.strip_record_keys(json.loads(p.read_text())), sha256_file(p)


def identity_failures(label: str, got, want) -> list[str]:
    """[] when `got` equals `want` with the engine set aside and `got`'s engine is a platform identity."""
    bad = []
    if canonical(drop(got, "engine")) != canonical(drop(want, "engine")):
        bad.append(f"{label}: identity differs from the expected one in {sc.differing_keys(drop(got, 'engine'), drop(want, 'engine'))}")
    if engine_platform((got or {}).get("engine")) is None:
        bad.append(f"{label}: engine {(got or {}).get('engine')} is not a frozen platform identity")
    return bad


def cmd_pins(a) -> int:
    import replacement_rule as rao
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    ref, new = arms(a.stage)
    copies = tuple(sorted(a.copies))
    bad, seen, cells, models, src = [], [], {}, {}, {}
    if rss.ARMS.get(new) != {**{k: v for k, v in rss.ARMS.get(ref, {}).items() if k != "rao"}, "rb": True}:
        bad.append(f"rust_scripted_shop.ARMS[{new}] {rss.ARMS.get(new)!r} is not {ref}'s with rb for rao")
    if rao.RB_BUILDER is not True or rao.ACTIVE != rao.CONFIG:
        bad.append("replacement_rule is not the frozen RB (builder on, CONFIG)")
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
        if canonical(drop(i_new, "rb")) != canonical(drop(i_ref, "rao")):
            bad.append(f"copy {k}: {new} identity without rb differs from {ref}'s without rao in "
                       f"{sc.differing_keys(drop(i_new, 'rb'), drop(i_ref, 'rao'))}")
        if canonical(i_new.get("rb")) != canonical(rao.rb_config()) or canonical(i_ref.get("rao")) != canonical(rao.config()):
            bad.append(f"copy {k}: the rb / rao blocks are not replacement_rule.rb_config() / config()")
        cells[cell(k, ref)], cells[cell(k, new)] = i_ref, i_new
        seen.append(f"copy {k}: {ref} identity sha256 {sc.identity_sha256(i_ref)[:16]}; engine platform "
                    f"{engine_platform(i_ref.get('engine'))}; {new} rb digest {str((i_new.get('rb') or {}).get('digest'))[:16]}")
    if not bad:
        out = resolve(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(s10.text_json({"tool": PINS_TOOL, "stage": a.stage, "copies": list(copies), "cells": cells,
                                      "models": models, "control_source_sha256": src,
                                      "rao_digest": rao.config()["digest"], "rb_digest": rao.rb_config()["digest"],
                                      "platform_engines": PLATFORM_ENGINES}))
        seen.append(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)[:16]}); {len(cells)} cells")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"pins: {'PASS' if not bad else 'FAIL (nothing written)'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ validity checks
def rb_accounting_failures(name: str, job: dict, deals) -> list[str]:
    """Coverage, masked / dead end / game_end / truncation, and the RB arm's accounting (module docstring)."""
    import replacement_rule as rao
    bad = s14.basic_failures(name, job, deals)
    aol, blog, btr = by_seed(job.get("ao_log", [])), by_seed(job.get("rb_log", [])), by_seed(job.get("rb_track", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if any(f"rb_{k}" not in r for k in ("steps", "swaps", "firings")) or any(k.startswith("rao_") for k in r):
            fail("RB counters missing from the game row, or R's fields in it")
            continue
        bs = int(r["rb_steps"])
        if not (int(r["engine_steps"]) == int(r["steps"]) == int(r["agent_steps"]) + int(r["rule_swaps"]) + bs):
            fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} AO swaps {r['rule_swaps']} "
                 f"RB steps {bs}")
        if int(r["rule_swaps"]) != int(r["ao_swaps"]) or int(r["ao_firings"]) != len(aol.get(s, [])):
            fail("AO counters disagree with the firing log")
        lg, tr = blog.get(s, []), btr.get(s, [])
        scoped = sum(1 for f in aol.get(s, []) if int(f["ante"]) in R_ANTES)
        swaps = sum(1 for e in lg if e["outcome"] == "swap")
        if not (len(lg) == int(r["rb_firings"]) == scoped):
            fail(f"RB log rows {len(lg)}, rb_firings {r['rb_firings']}, AO firings at Antes 4-6 {scoped}")
        if not (bs == 2 * int(r["rb_swaps"]) and int(r["rb_swaps"]) == swaps == len(tr)):
            fail(f"RB steps {bs}, RB swaps {r['rb_swaps']}, swap rows {swaps}, track rows {len(tr)}")
        for o in rao.RB_OUTCOMES:
            if int(r.get(f"rb_out_{o}", -1)) != sum(1 for e in lg if e["outcome"] == o):
                fail(f"rb_out_{o} {r.get(f'rb_out_{o}')} disagrees with the log")
        for k in (*rao.ATTEMPTS, *rao.FAILURES, *rao.RB_PAIR_COUNTS, "tainted", "boss_changed"):
            fk = k if k.startswith("rb_") else f"rb_{k}"
            if int(r.get(fk, -1)) != sum(int(e[k]) for e in lg):
                fail(f"{fk} {r.get(fk)} disagrees with the log")
        if int(r.get("rb_divergent", -1)) != sum(1 for e in lg if e["divergence"]):
            fail("rb_divergent disagrees with the log")
        for e in lg:
            st = e.get("step")
            i = lambda k: int(e[k])  # noqa: E731
            if int(e["ante"]) not in R_ANTES:
                fail(f"an RB row at Ante {e['ante']} (step {st})")
            cur = i("current_fail") + i("shadow_current_fail")
            sched = (i("rb_current_attempts") == i("shadow_current_attempts") <= 1
                     and i("current_fail") <= i("rb_current_attempts") and i("shadow_current_fail") <= i("shadow_current_attempts")
                     and (not cur or i("preflight_attempts") == 0)
                     and i("preflight_ok") + i("preflight_fail") == i("preflight_attempts")
                     and i("rb_scorer_attempts") == i("shadow_scorer_attempts") == i("preflight_ok")
                     and i("scorer_fail") <= i("rb_scorer_attempts") and i("shadow_scorer_fail") <= i("shadow_scorer_attempts")
                     and (i("preflight_attempts") == 0 or i("rb_current_attempts") == 1))
            if not sched:
                fail(f"RB attempt / failure counters break the schedule (step {st})")
            tainted = int(any(i(k) for k in rao.FAILURES))
            if i("tainted") != tainted or (tainted and e["divergence"]) or \
                    (not tainted and e["divergence"] != e["raw_divergence"]):
                fail(f"RB tainted / divergence fields inconsistent (step {st})")
            if e["divergence"] and e["divergence"] not in rao.DIVERGENCE:
                fail(f"unknown divergence {e['divergence']!r} (step {st})")
            if e["outcome"] == "swap" and not (_num(e["r"]) is not None and float(e["r"]) >= MARGIN and
                                               float(e["lb"]) > 0 and int(e["a"]) >= RESERVE and
                                               e.get("sale_hash") and e.get("buy_hash")):
                fail(f"a swap row without a passing pair or its two steps (step {st})")
        for t in tr:
            if _num(t.get("blinds_done")) is None or int(t["blinds_done"]) < 0 or _num(t.get("end_blinds_done")) is None:
                fail(f"a track row without the recorder counter (swap {t.get('swap_no')})")
    if extra := sorted((set(blog) | set(btr)) - {int(r["seed"]) for r in job.get("rows", [])}):
        bad.append(f"{name}: RB rows for deals without a game row {extra[:5]}")
    return bad


def first_divergence(rb_log: list[dict]) -> dict | None:
    """The game's first divergent firing (by visit), None without one."""
    lg = sorted(rb_log, key=lambda e: int(e["visit"]))
    return next((e for e in lg if e["divergence"]), None)


def _events_of(job: dict) -> dict[int, list]:
    return by_seed(job.get("events", []))


def shadow_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 4 shadow check: through the first divergent firing, the shadow's decision = the control's R."""
    bad = []
    rl, bl = by_seed(ref.get("rao_log", [])), by_seed(new.get("rb_log", []))
    n_cmp = 0
    for s in deals:
        r_at = {int(e["visit"]): e for e in rl.get(s, [])}
        fd = first_divergence(bl.get(s, []))
        upto = int(fd["visit"]) if fd else None
        for e in sorted(bl.get(s, []), key=lambda e: int(e["visit"])):
            v = int(e["visit"])
            if upto is not None and v > upto:
                break
            if not e["shadow_decision"]:
                continue                                 # not reached (RB's current board failed): tainted, prefix
            x = r_at.get(v)
            if x is None:
                bad.append(f"{name} deal {s} visit {v}: an RB firing with no control R firing at the same visit")
                continue
            n_cmp += 1
            same = e["shadow_decision"] == x["outcome"] and (
                x["outcome"] != "swap" or (str(e["shadow_sell_sid"]), str(e["shadow_buy_sid"])) ==
                (str(x["sell_sid"]), str(x["buy_sid"])))
            if not same:
                bad.append(f"{name} deal {s} visit {v}: shadow {e['shadow_decision']} ({e['shadow_sell_sid']}, "
                           f"{e['shadow_buy_sid']}) but the control's R {x['outcome']} ({x['sell_sid']}, {x['buy_sid']})"
                           + (" at the first divergence" if fd is e else ""))
    return bad, {"compared": n_cmp, "failures": len(bad)}


def prefix_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 4 prefix identity (module docstring)."""
    bad = []
    rb_, nb = by_seed(ref.get("blinds", [])), by_seed(new.get("blinds", []))
    re_, ne = _events_of(ref), _events_of(new)
    rr = {int(r["seed"]): r for r in ref.get("rows", [])}
    nr = {int(r["seed"]): r for r in new.get("rows", [])}
    bl = by_seed(new.get("rb_log", []))
    n_div = n_same = 0
    for s in deals:
        lg = sorted(bl.get(s, []), key=lambda e: int(e["visit"]))
        fd = first_divergence(lg)
        taint = [e for e in lg if int(e["tainted"]) and (fd is None or int(e["visit"]) <= int(fd["visit"]))]
        note = (f" (after a tainted firing at visit {taint[0]['visit']}: an arm difference there is an evidence failure)"
                if taint else "")
        fail = lambda m: bad.append(f"{name} deal {s}: {m}{note}")  # noqa: E731
        x, y = sorted(rb_.get(s, []), key=c21._blind_key), sorted(nb.get(s, []), key=c21._blind_key)  # noqa: SLF001
        ex, ey = re_.get(s, []), ne.get(s, [])
        if fd is not None:
            n_div += 1
            b, eb = int(fd["blinds_done"]), int(fd["events_before"])
            xs, ys = [r for r in x if int(r["blind_no"]) <= b], [r for r in y if int(r["blind_no"]) <= b]
            if b < 0 or len(xs) != b or len(ys) != b:
                fail(f"blind rows through the first divergence: {len(xs)} control, {len(ys)} RB, recorder count {b}")
            elif canonical(xs) != canonical(ys):
                i = next(i for i, (u, v) in enumerate(zip(xs, ys)) if canonical(u) != canonical(v))
                fail(f"blind rows through the first divergence differ (row {i + 1}: {sc.differing_keys(xs[i], ys[i])})")
            if eb < 0 or len(ex) < eb or len(ey) < eb:
                fail(f"events before the first divergence: events_before {eb}, control {len(ex)}, RB {len(ey)}")
            elif canonical(ex[:eb]) != canonical(ey[:eb]):
                i = next(i for i, (u, v) in enumerate(zip(ex[:eb], ey[:eb])) if canonical(u) != canonical(v))
                fail(f"the shop-action prefix differs before the first divergence (event {i + 1} of {eb})")
        else:
            n_same += 1
            if canonical(rule_free(rr.get(s))) != canonical(rule_free(nr.get(s))):
                fail(f"no divergence but the game rows differ in {sc.differing_keys(rule_free(rr.get(s)), rule_free(nr.get(s)))}")
            if canonical(x) != canonical(y):
                fail(f"no divergence but the blind rows differ ({len(x)} control, {len(y)} RB)")
            if canonical(ex) != canonical(ey):
                fail(f"no divergence but the events differ ({len(ex)} control, {len(ey)} RB)")
            if int((rr.get(s) or {}).get("steps", -1)) != int((nr.get(s) or {}).get("steps", -2)):
                fail("no divergence but the step counts differ")
    return bad, {"deals": len(deals), "with_divergence": n_div, "no_divergence": n_same, "failures": len(bad)}


def validity_doc(jobs: list[tuple[str, dict]], stage: str, deals, copies, expected: dict, out: dict) -> tuple[dict, list[str]]:
    ref, new = arms(stage)
    merged, cbad = combine(jobs)
    cells, sbad = structure(merged, stage, copies)
    fails = {g: [] for g in GATES}
    fails["validity"] += cbad + sbad
    out["structure_failures"] = list(cbad + sbad)
    out.setdefault("cells", {})
    lines = []
    platforms = set()
    for k in copies if cells else ():
        for arm in (ref, new):
            n, job = cell(k, arm), cells[cell(k, arm)]
            rows = job.get("rows", [])
            try:
                b = c21.accounting_failures(n, job, deals, True) if arm == ref else rb_accounting_failures(n, job, deals)
                if stage == "B":
                    b += s20.lh_scope_failures(n, job, 4)
                lb = c21.loophole_failures(n, job)
            except (KeyError, TypeError, ValueError) as e:
                b, lb = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"], []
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
            out["cells"][n] = {"copy": k, "agent": job.get("agent"), "arm": arm, "games": len(rows),
                               "failures": {"validity": b, "pins": pb, "loophole": lb},
                               "identity_sha256": sc.identity_sha256(drop(job.get("identity"), "engine")),
                               "parts": [{"file": p["file"], "deals": p["deals"], "seconds": p["seconds"],
                                          "platform": engine_platform((p["identity"] or {}).get("engine"))}
                                         for p in job.get("parts", [])],
                               "seconds": job.get("seconds")}
            lines.append(f"{n}: games {len(rows)}; validity failures {len(b)}, identity/pin failures {len(pb)}, "
                         f"loophole failures {len(lb)}")
    out["shadow"], out["prefix"] = {}, {}
    for k in copies if cells else ():
        r_, n_ = cells[cell(k, ref)], cells[cell(k, new)]
        for g, fn in (("shadow", shadow_failures), ("prefix", prefix_failures)):
            try:
                gb, summ = fn(f"copy {k}", r_, n_, deals)
            except (KeyError, TypeError, ValueError) as e:
                gb, summ = [f"copy {k}: {g} check unreadable ({e!r})"], {}
            fails[g] += gb
            out[g][str(k)] = summ
        lines.append(f"copy {k}: shadow {out['shadow'][str(k)]}; prefix {out['prefix'][str(k)]}")
    out["platforms"] = sorted(platforms)
    out["gates"] = {g: not fails[g] and bool(cells) for g in GATES}
    out["gate_failures"] = fails
    out["status"] = PASS if all(out["gates"].values()) else INVALID
    for g in GATES:
        lines += [f"FAIL [{g}] {x}" for x in fails[g][:30]] + ([f"... {len(fails[g]) - 30} more [{g}]"]
                                                               if len(fails[g]) > 30 else [])
    lines.append("gates: " + ", ".join(f"{g} {'PASS' if out['gates'][g] else 'FAIL'}" for g in GATES))
    lines.append(f"validity Stage {stage} (deals {deals.start}..{deals[-1]}): {out['status']}")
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
        deals = block_of(a.stage, a.test_block, copies, sizing)
        expected, esha = s10.load_doc(resolve(a.expected), PINS_TOOL)
        if expected.get("stage") != a.stage or sorted(expected.get("copies", [])) != list(copies):
            raise Refused(f"{a.expected}: pins of stage {expected.get('stage')} copies {expected.get('copies')}, not "
                          f"{a.stage} {list(copies)}")
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)]))
              + "\nvalidity: FAIL (nothing checked)")
        return 1
    out = {"tool": VALIDITY_TOOL, "stage": a.stage, "seeds": [deals.start, deals.stop], "test_block": bool(a.test_block),
           "copies": list(copies), "expected": {rel(resolve(a.expected)): esha}, "sizing": sin, "results": [],
           "cells": {}, "status": INVALID, "gates": {g: False for g in GATES}}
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
    V, lines = validity_doc(jobs, a.stage, deals, copies, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join((["TEST BLOCK (not a production block)"] if a.test_block else []) + lines))
    return 0 if V["status"] == PASS else 1


# ------------------------------------------------------------------------------------------------ measures
def failure_share(logs: list[dict]) -> dict:
    """Plan section 3: the five failures over the five attempt counters (every attempt counted)."""
    import replacement_rule as rao
    att = sum(int(e[k]) for e in logs for k in rao.ATTEMPTS)
    fl = sum(int(e[k]) for e in logs for k in rao.FAILURES)
    by = {k: sum(int(e[k]) for e in logs) for k in (*rao.ATTEMPTS, *rao.FAILURES)}
    return {"attempts": att, "failures": fl, "rate": fl / att if att else None, "counters": by}


def exit_position(e: dict, blinds: dict[int, list]) -> str:
    """The slot of the last completed blind before the firing ('after_Small' / 'after_Big' / 'after_Boss')."""
    b = int(e["blinds_done"])
    row = next((x for x in blinds.get(int(e["seed"]), []) if int(x["blind_no"]) == b), None)
    return f"after_{row['slot']}" if row else "unknown"


def divergent_tracks(job: dict, types=("rb_only", "other_pair")) -> list[dict]:
    """RB's track rows of swaps made at firings of the given divergence types (joined on deal and visit)."""
    lg = {(int(e["seed"]), int(e["visit"])): e for e in job.get("rb_log", [])}
    return [t for t in job.get("rb_track", []) if (lg.get((int(t["seed"]), int(t["visit"]))) or {}).get("divergence")
            in types]


def rb_measures(cells: dict, stage: str, deals, copies) -> dict:
    """Stage A / B descriptive measures of RB's firings, divergence, swaps, failures and runtime (plan section 4)."""
    ref, new = arms(stage)
    out = {"copies": {}}
    logs_all, div_tracks = [], []
    by_type, by_pos, by_group = collections.Counter(), collections.Counter(), collections.Counter()
    keys = {t: collections.Counter() for t in ("rb_only", "r_only", "other_pair")}
    for k in copies:
        j, c = cells[cell(k, new)], cells[cell(k, ref)]
        rows, logs = j["rows"], j.get("rb_log", [])
        blinds = by_seed(j.get("blinds", []))
        n = max(1, len(rows))
        scored = [e for e in logs if int(e["rb_current_attempts"])]
        div = [e for e in logs if e["divergence"]]
        for e in logs:
            by_group[(group_of(e["boss"]), "scored" if int(e["rb_current_attempts"]) else "not_scored",
                      "disabled" if int(e["boss_disabled"]) else "active")] += 1
        for e in div:
            by_type[e["divergence"]] += 1
            by_pos[(e["divergence"], exit_position(e, blinds))] += 1
            t = e["divergence"]
            if t in ("rb_only", "other_pair"):
                keys[t][(e["sell_key"], e["buy_key"])] += 1
            if t in ("r_only", "other_pair"):
                keys["r_only" if t == "r_only" else "other_pair"][("R:", e["shadow_sell_key"], e["shadow_buy_key"])] += 1
        out["copies"][str(k)] = {
            "games": len(rows), "games_divergent": sum(1 for r in rows if int(r.get("rb_divergent", 0)) > 0),
            "firings": len(logs), "scored_firings": len(scored),
            "boss_changed_firings": sum(int(e["boss_changed"]) for e in logs), "divergent_firings": len(div),
            "tainted_firings": sum(int(e["tainted"]) for e in logs),
            "swaps": {new: sum(int(r.get("rb_swaps", 0)) for r in rows), ref: sum(int(r.get("rao_swaps", 0)) for r in c["rows"])},
            "games_swapped": {new: sum(1 for r in rows if int(r.get("rb_swaps", 0)) > 0),
                              ref: sum(1 for r in c["rows"] if int(r.get("rao_swaps", 0)) > 0)},
            "rb_seconds_per_game": sum(float(r.get("rb_seconds", 0.0)) for r in rows) / n,
            "rb_seconds_per_scored_firing": (float(np.mean([float(e["seconds"]) for e in scored])) if scored else None),
            "worker_seconds_per_game": {new: float(j.get("seconds") or 0.0) / n,
                                        ref: float(c.get("seconds") or 0.0) / max(1, len(c["rows"]))},
            "mr_bones_saves": {new: s20.mr_bones(j), ref: s20.mr_bones(c)},
            "wins": {new: sum(int(r["won"]) for r in rows), ref: sum(int(r["won"]) for r in c["rows"])},
            "wins_deals": {new: sorted(int(r["seed"]) for r in rows if int(r["won"])),
                           ref: sorted(int(r["seed"]) for r in c["rows"] if int(r["won"]))}}
        logs_all += logs
        div_tracks += divergent_tracks(j)
    out["divergence_by_type"] = dict(by_type)
    out["divergence_by_exit"] = {f"{t} {p}": v for (t, p), v in sorted(by_pos.items())}
    out["firings_by_group"] = {" ".join(g): v for g, v in sorted(by_group.items())}
    out["divergent_keys"] = {t: [[list(x), v] for x, v in c.most_common(20)] for t, c in keys.items()}
    out["failure_share"] = failure_share(logs_all)
    out["retention_divergent"] = c21.retention(div_tracks)
    ob = {}
    for arm in (ref, new):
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
        L.append(f"   copy {k}: {new} games {c['games']}, with a divergent firing {c['games_divergent']}; firings "
                 f"{c['firings']} (scored {c['scored_firings']}, boss changed a score {c['boss_changed_firings']}, "
                 f"divergent {c['divergent_firings']}, tainted {c['tainted_firings']}); swaps {c['swaps']}; games "
                 f"swapped {c['games_swapped']}")
        sf = c["rb_seconds_per_scored_firing"]
        L.append(f"      RB s/game {c['rb_seconds_per_game']:.3f}; RB s per scored firing "
                 f"{'n/a' if sf is None else f'{sf:.3f}'}; worker s/game {c['worker_seconds_per_game']}; wins "
                 f"{c['wins']} (deals {c['wins_deals']}); Mr. Bones saves {c['mr_bones_saves']}")
    L.append(f"   divergence by type {M['divergence_by_type']}; by exit position {M['divergence_by_exit']}")
    L.append(f"   firings by boss group {M['firings_by_group']}")
    for t, v in M["divergent_keys"].items():
        L.append(f"   {t} keys (sold, bought; R: the shadow's) {v}")
    f = M["failure_share"]
    rate = "n/a" if f["rate"] is None else f"{f['rate']:.4f}"
    L.append(f"   failures {f['failures']} of {f['attempts']} attempts (RB and shadow R): {rate}; {f['counters']}")
    r = M["retention_divergent"]
    sh = lambda a, b: "n/a" if not b else f"{a / b:.2f}"  # noqa: E731
    L.append(f"   retention of rb_only / other_pair swaps ({r['swaps']}): eligible (>= 1 blind after) {r['eligible1']}, "
             f"censored {r['censored1']}, sold by the agent within 1 blind {r['sold1']} ({sh(r['sold1'], r['eligible1'])}); "
             f"removals {r['by']}; held to the end {r['held_to_end']}")
    L.append("Obelisk tracking line (standing owner item; shop16_check's code):")
    for o in M["obelisk"].values():
        L += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    return L


def stop_rules(games_per_copy: dict, divergent_per_copy: dict, fr: dict, ret: dict) -> dict:
    """The three Stage A stop rules on valid evidence (plan section 4). Each: {fired, applicable, ...}."""
    total, div = sum(games_per_copy.values()), sum(divergent_per_copy.values())
    need_pool = ceil_pct(EXPO_POOLED, total)
    need_copy = {k: ceil_pct(EXPO_COPY, n) for k, n in games_per_copy.items()}
    r1 = {"applicable": True, "pooled": div, "of": total, "need_pooled": need_pool, "copies": dict(divergent_per_copy),
          "need_copy": need_copy,
          "fired": div < need_pool or any(divergent_per_copy[k] < need_copy[k] for k in games_per_copy)}
    r2 = {"applicable": fr["attempts"] > 0, "attempts": fr["attempts"], "failures": fr["failures"], "rate": fr["rate"],
          "fired": fr["attempts"] > 0 and fr["failures"] > FAIL_MAX * fr["attempts"]}
    gated = ret["eligible1"] >= UNDONE_MIN
    r3 = {"applicable": gated, "eligible": ret["eligible1"], "minimum": UNDONE_MIN, "censored": ret["censored1"],
          "sold_within_1": ret["sold1"], "share": ret["undone_share"],
          "fired": gated and 2 * ret["sold1"] >= ret["eligible1"]}
    return {"1_exposure": r1, "2_failure": r2, "3_undone": r3}


def sizing(s_a: float) -> dict:
    """Plan section 5: s_plan = max(s_A x 1.0533, 0.933); N = ceil(7.85 s_plan^2 / 0.15^2) up to a multiple of 50, at
    least 400; raw N above 1,000: the owner decides."""
    s_plan = max(s_a * S_MULT, S_FLOOR)
    raw = math.ceil(N_COEF * s_plan ** 2 / MEI ** 2 - 1e-9)
    n = max(N_MIN, -(-raw // N_STEP) * N_STEP)
    ok = raw <= N_MAX
    return {"s_A": s_a, "multiplier": S_MULT, "floor": S_FLOOR, "s_plan": s_plan, "n_raw": raw, "N": n if ok else None,
            "status": "SIZED" if ok else "OWNER_DECISION"}


def deal_diff(cells: dict, stage: str, deals, copies) -> dict:
    ref, new = arms(stage)
    xs = [s20.vec(cells[cell(k, new)], deals) for k in copies]
    ys = [s20.vec(cells[cell(k, ref)], deals) for k in copies]
    P = s20.primary(xs, ys)
    for k, c in zip(copies, P["copies"]):
        c["copy"] = k
    return P


# ------------------------------------------------------------------------------------------------ Stage A
def compute_a(cells: dict, deals, copies, gates: dict, test_block: bool) -> dict:
    P = deal_diff(cells, "A", list(deals), copies)
    M = rb_measures(cells, "A", list(deals), copies)
    valid = all(gates.get(g) for g in GATES)
    R = {"stage": "A", "n_deals": len(deals), "blinds": P, "measures": M, "valid": valid, "test_block": test_block}
    if not valid:
        R.update(status=INVALID, stop_rules=None, sizing=None)
        return R
    games = {k: M["copies"][str(k)]["games"] for k in copies}
    div = {k: M["copies"][str(k)]["games_divergent"] for k in copies}
    rules = stop_rules(games, div, M["failure_share"], M["retention_divergent"])
    fired = [n for n, r in rules.items() if r["fired"]]
    R.update(stop_rules=rules, fired=fired, status=STOP if fired else PASS)
    R["sizing"] = sizing(P["sd"]) if not fired else None
    return R


def text_a(R: dict) -> list[str]:
    P = R["blinds"]
    L = []
    if R["status"] == INVALID:
        L.append("STATUS: INVALID EVIDENCE (a gate failed): no stop-rule reading, no Stage B sizing or launch; diagnose "
                 "and go to the owner")
    L.append(f"Blinds RBAO - RAO, deal-paired copies-mean over {R['n_deals']} deals: {fmt(P['P'], P['h'])} (sd "
             f"{P['sd']:.4f}) -- DESCRIPTIVE ONLY" + (", NON-INFERENTIAL (invalid evidence)" if not R["valid"] else ""))
    for c in P["copies"]:
        L.append(f"   copy {c['copy']}: RBAO {c['mean_x']:.3f} vs RAO {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}")
    L.append("Measures:")
    L += measure_lines(R["measures"], "A")
    if R["status"] != INVALID:
        L.append("Stop rules (valid evidence):")
        for n, r in R["stop_rules"].items():
            L.append(f"   {n}: {'FIRED' if r['fired'] else 'not fired'}{'' if r['applicable'] else ' (not applicable)'}: "
                     + ", ".join(f"{k} {v}" for k, v in r.items() if k not in ("fired", "applicable")))
        L.append(f"STATUS: {R['status']}" + (f" (rules {R['fired']}): stop shop22 before Stage B, diagnosis to the owner"
                                               if R["status"] == STOP else ""))
        if R.get("sizing"):
            s = R["sizing"]
            L.append(f"Sizing: s_A {s['s_A']:.4f} x {s['multiplier']} -> s_plan {s['s_plan']:.4f} (floor {s['floor']}); "
                     f"raw N {s['n_raw']}; N {s['N']} ({s['status']})"
                     + (" -- TEST BLOCK: no sizing record" if R["test_block"] else ""))
    return L


# ------------------------------------------------------------------------------------------------ Stage B
def verdict_b(valid: bool, exposed: bool, lower: float, upper: float) -> tuple[str, list[str]]:
    """Plan section 5, in order: INVALID EVIDENCE; INSUFFICIENT EXPOSURE; HELPS (lower > 0) / HURTS (upper < 0) / NMR.
    Routes: HELPS -> RB replaces R; HURTS or NMR with upper < +0.15 -> bounded; NMR otherwise -> recorded."""
    if not valid:
        return INVALID, []
    if not exposed:
        return NEX, []
    if lower > 0:
        return HELPS, [ROUTE_HELPS]
    v = HURTS if upper < 0 else NMR
    return v, [ROUTE_BOUND if upper < MEI else ROUTE_OTHER]


def compute_b(cells: dict, deals, copies, gates: dict, test_block: bool) -> dict:
    P = deal_diff(cells, "B", list(deals), copies)
    M = rb_measures(cells, "B", list(deals), copies)
    need = ceil_pct(EXPO_B, len(deals))
    expo = {str(k): M["copies"][str(k)]["games_divergent"] for k in copies}
    exposed = all(v >= need for v in expo.values()) and (test_block or len(expo) == len(COPIES))
    valid = all(gates.get(g) for g in GATES)
    v, routes = verdict_b(valid, exposed, P["lower"], P["upper"])
    if test_block:
        v, routes = None, []
    P["exposure"] = {"need": need, "of": len(deals), "copies": expo, "met": exposed}
    return {"stage": "B", "n_deals": len(deals), "primary": P, "measures": M, "valid": valid, "verdict": v,
            "routes": routes, "test_block": test_block}


def text_b(R: dict) -> list[str]:
    P = R["primary"]
    L = [f"Primary P = LH2RBAOa4 minus LH2RAOa4, blinds beaten, deal-paired copies-mean over {R['n_deals']} deals (z 1.96)"]
    for c in P["copies"]:
        L.append(f"   copy {c['copy']}: LH2RBAOa4 {c['mean_x']:.3f} vs LH2RAOa4 {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}; "
                 f"better {c['better']} / worse {c['worse']} / same {c['same']}")
    L.append(f"   P: {fmt(P['P'], P['h'])} (sd {P['sd']:.4f}; unrounded lower {P['lower']!r}, upper {P['upper']!r})"
             + ("" if R["valid"] else " -- NON-INFERENTIAL (invalid evidence)"))
    e = P["exposure"]
    L.append(f"   exposure gate (every copy >= {e['need']} of {e['of']} games with a divergent firing): "
             f"{'MET' if e['met'] else 'NOT MET'}; " + ", ".join(f"copy {k} {v}" for k, v in e["copies"].items()))
    if R["test_block"]:
        L.append("   TEST BLOCK: no verdict and no route are taken")
    else:
        L.append(f"   VERDICT: {R['verdict']}" + (" (subject to the person's loophole review)" if R["verdict"] == HELPS else ""))
        L += [f"   route (plan section 5): {r}" for r in R["routes"]] or ["   route: none"]
    L.append("Descriptive (wins, Mr. Bones, RB measures):")
    L += measure_lines(R["measures"], "B")
    return L


# ------------------------------------------------------------------------------------------------ readout commands
def _read_inputs(a, stage: str, copies):
    inputs: dict[str, str] = {}
    sizing, sin = _load_sizing(getattr(a, "sizing", None))
    inputs.update(sin)
    deals = block_of(stage, a.test_block, copies, sizing)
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
    merged, cbad = combine(jobs)
    cells, bad = structure(merged, stage, copies)
    if bad or cbad:
        raise Refused(cbad + bad)
    for nme, j in cells.items():
        if sc.identity_sha256(drop(j.get("identity"), "engine")) != V["cells"][nme]["identity_sha256"]:
            raise Refused(f"{nme}: identity differs from the validated cell's")
    return deals, V, cells, inputs


def _readout(a, stage: str) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    copies = tuple(sorted(a.copies))
    try:
        deals, V, cells, inputs = _read_inputs(a, stage, copies)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join([f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    gates = {g: bool((V.get("gates") or {}).get(g)) and V.get("status") == PASS for g in GATES}
    tb = bool(a.test_block)
    R = (compute_a if stage == "A" else compute_b)(cells, deals, copies, gates, tb)
    R.update(gates=gates, copies=list(copies), platforms=V.get("platforms"),
             platform_engines={p: PLATFORM_ENGINES.get(p) for p in V.get("platforms") or []})
    head = [f"shop22 Stage {stage} readout: {' vs '.join(arms(stage)[::-1])} on the shop13c finals (+ov2), greedy, deals "
            f"{deals.start}..{deals[-1]}, copies {list(copies)}"] + (["TEST BLOCK: no reading is taken"] if tb else [])
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items()),
                    f"engine platforms: {V.get('platforms')}"] + (text_a(R) if stage == "A" else text_b(R))
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": A_TOOL if stage == "A" else B_TOOL, "inputs": inputs, **R}),
                              indent=1, sort_keys=True, default=str) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    if stage == "A" and getattr(a, "sizing_out", None) and R.get("sizing") and not tb:
        sp = resolve(a.sizing_out)
        if sp.exists():
            print(f"REFUSED --sizing-out {rel(sp)} exists (a sizing record is never overwritten)")
            return 1
        s = R["sizing"]
        lo = STAGES["B"]["block"].start
        doc = {"tool": SIZING_TOOL, "stage_a_readout": {rel(out): sha256_file(out)}, **s,
               "deals": [lo, lo + s["N"]] if s["N"] else None}
        if getattr(a, "lh_seconds_per_game", None) and s["N"]:
            g = 6 * s["N"]
            doc["cost"] = {"lh_worker_seconds_per_game": a.lh_seconds_per_game, "games": g, "workers": 8,
                           "hours_at_w8": round(g * a.lh_seconds_per_game / 8 / 3600, 2),
                           "source": "the smoke's measured time (plan section 5)"}
        sp.write_text(s10.text_json(doc))
        print(f"sizing record written: {rel(sp)} ({s['status']}, N {s['N']})")
    return 0


def cmd_stage_a(a) -> int:
    return _readout(a, "A")


def cmd_stage_b(a) -> int:
    return _readout(a, "B")


# ------------------------------------------------------------------------------------------------ identity (section 6)
def _out_files(folder: Path) -> tuple[Path | None, list[Path]]:
    folder = Path(folder)
    res = next((folder / n for n in ("results.json", "results.json.gz") if (folder / n).exists()), None)
    ck = sorted((folder / "ckpt").glob("*.jsonl")) + sorted((folder / "ckpt").glob("*.jsonl.gz"))
    return res, ck


def _ckpt_games(paths: list[Path]) -> dict[tuple[str, str, int], dict]:
    """{(agent, arm, deal): the checkpoint line} from files named <agent>_<arm>[_partXofY].jsonl[.gz]."""
    import re
    out = {}
    for p in paths:
        stem = p.name[:-len(".jsonl.gz")] if p.name.endswith(".jsonl.gz") else p.name[:-len(".jsonl")]
        stem = re.sub(r"_part\d+of\d+$", "", stem)
        ag, arm = stem.rsplit("_", 1)
        raw = gzip.decompress(p.read_bytes()) if p.name.endswith(".gz") else p.read_bytes()
        for line in raw.decode().splitlines():
            if line.strip():
                d = json.loads(line)
                out[(ag, arm, int(d["row"]["seed"]))] = d
    return out


def expected_streams(arm: str, flags: dict) -> tuple[str, ...]:
    import rust_shop_panel as rsp
    return (*DRIVER_STREAMS, *rsp.arm_streams(arm, flags))


def compare_games(label: str, ga: dict, gb: dict, streams) -> list[str]:
    """One game on both sides (row and per-game streams): equal after removing only the timing keys."""
    bad = []
    if canonical(strip_timing(ga.get("row"))) != canonical(strip_timing(gb.get("row"))):
        bad.append(f"{label}: game rows differ in {sc.differing_keys(strip_timing(ga.get('row')), strip_timing(gb.get('row')))}")
    for s in streams:
        if s not in ga or s not in gb:
            bad.append(f"{label}: stream {s} missing on side {'a' if s not in ga else 'b'}")
        elif canonical(strip_timing(ga[s])) != canonical(strip_timing(gb[s])):
            bad.append(f"{label}: stream {s} differs")
    return bad


def identity_compare(res_a: dict, res_b: dict, ck_a: dict | None = None, ck_b: dict | None = None) -> dict:
    """Plan section 6: the raw results of two machines, game by game. Returns {pass, failures, coverage, ...}."""
    bad, cov = [], collections.Counter()
    ja = {(j["agent"], j["arm"]): j for j in res_a["results"]}
    jb = {(j["agent"], j["arm"]): j for j in res_b["results"]}
    if set(ja) != set(jb):
        bad.append(f"jobs differ: {sorted(set(ja) ^ set(jb))}")
    platforms = {}
    secs = {}
    for key in sorted(set(ja) & set(jb)):
        a, b = ja[key], jb[key]
        lab = f"{key[0]} {key[1]}"
        for side, j in (("a", a), ("b", b)):
            platforms[f"{lab} {side}"] = engine_platform((j.get("identity") or {}).get("engine"))
            if platforms[f"{lab} {side}"] is None:
                bad.append(f"{lab} side {side}: engine {(j.get('identity') or {}).get('engine')} is not a platform identity")
            secs[f"{lab} {side}"] = float(j.get("seconds") or 0.0) / max(1, len(j.get("rows", [])))
        if canonical(drop(a.get("identity"), "engine")) != canonical(drop(b.get("identity"), "engine")):
            bad.append(f"{lab}: identities differ beyond the engine in "
                       f"{sc.differing_keys(drop(a.get('identity'), 'engine'), drop(b.get('identity'), 'engine'))}")
        streams = expected_streams(key[1], (a.get("identity") or {}).get("flags") or {})
        for side, j in (("a", a), ("b", b)):
            for s in streams:
                if s not in j:
                    bad.append(f"{lab}: stream {s} missing from side {side}'s results")
        sa = {int(r["seed"]): r for r in a.get("rows", [])}
        sb = {int(r["seed"]): r for r in b.get("rows", [])}
        if set(sa) != set(sb):
            bad.append(f"{lab}: deals differ {sorted(set(sa) ^ set(sb))[:5]}")
        per_a = {s: {"row": sa[s], **{k: [x for x in a.get(k, []) if str(x.get("seed")) == str(s)] for k in streams
                                       if k in a}} for s in sa}
        per_b = {s: {"row": sb[s], **{k: [x for x in b.get(k, []) if str(x.get("seed")) == str(s)] for k in streams
                                       if k in b}} for s in sb}
        for s in sorted(set(sa) & set(sb)):
            bad += compare_games(f"{lab} deal {s} (results)", per_a[s], per_b[s], streams)
            if ck_a is not None and ck_b is not None:
                ca, cb = ck_a.get((key[0], key[1], s)), ck_b.get((key[0], key[1], s))
                if ca is None or cb is None:
                    bad.append(f"{lab} deal {s}: checkpoint line missing on side {'a' if ca is None else 'b'}")
                else:
                    bad += compare_games(f"{lab} deal {s} (ckpt)", ca, cb, streams)
            for e in per_a[s].get("rb_log", []):
                cov["rb_firings"] += 1
                cov["rb_scored"] += int(e["rb_current_attempts"])
                cov["rb_boss_changed"] += int(e["boss_changed"])
                cov["rb_divergent"] += int(bool(e["divergence"]))
            if any(int(e["boss_changed"]) for e in per_a[s].get("rb_log", [])):
                cov["games_boss_changed"] += 1
            cov["games"] += 1
    return {"pass": not bad, "failures": bad, "coverage": dict(cov), "platforms": platforms,
            "worker_seconds_per_game": secs}


def cmd_identity(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists")
        return 1
    try:
        (ra, ca), (rb, cb) = _out_files(resolve(a.a)), _out_files(resolve(a.b))
        if ra is None or rb is None:
            raise Refused(f"no results.json[.gz] in {a.a if ra is None else a.b}")
        da, rawa = read_results_file(ra)
        db, rawb = read_results_file(rb)
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])) + "\nidentity: FAIL")
        return 1
    R = identity_compare(da, db, _ckpt_games(ca), _ckpt_games(cb))
    R.update(tool=IDENTITY_TOOL, inputs={rel(ra): hashlib.sha256(rawa).hexdigest(), rel(rb): hashlib.sha256(rawb).hexdigest()},
             timing_keys=list(TIMING_KEYS))
    lines = [f"identity {rel(ra)} vs {rel(rb)}: {'PASS' if R['pass'] else 'FAIL'}",
             f"coverage (60 games show compatibility on these deals, not equality on every deal): {R['coverage']}",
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
        else:
            s.add_argument("--validity", required=True)
            s.add_argument("--out", required=True)
            if name == "stage-a":
                s.add_argument("--sizing-out", default=None)
                s.add_argument("--lh-seconds-per-game", type=float, default=None)
            else:
                s.add_argument("--sizing", default=None)
    s = sub.add_parser("identity")
    s.add_argument("--a", required=True)
    s.add_argument("--b", required=True)
    s.add_argument("--out", required=True)
    a = p.parse_args(argv)
    return {"pins": cmd_pins, "validity": cmd_validity, "stage-a": cmd_stage_a, "stage-b": cmd_stage_b,
            "identity": cmd_identity}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
