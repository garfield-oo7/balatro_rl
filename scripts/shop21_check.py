"""shop21 (notes/decisions/rust_port/shop21_plan.md sections 3-6, 12, 12b): rule R (replacement_rule) on the fixed shop13c
finals (+ov2), greedy, no training. Pins, validity, Stage A's diagnostic readout (stop rules and the sizing record) and
Stage B's readout. Plays nothing, trains nothing, never calls git. `pins` needs the engine; the rest reads JSON.

    shop21_check.py pins     --stage A|B --out E21.json [--copies 1 2 3]
    shop21_check.py validity --stage A|B --results R.json [R2.json ...] --expected E21.json --json-out V.json
                             [--sizing SIZING.json (Stage B)] [--test-block START N] [--copies K..]
    shop21_check.py stage-a  --validity V.json --results R.json --out READOUT.json [--sizing-out SIZING.json]
                             [--test-block START N] [--copies K..]
    shop21_check.py stage-b  --validity V.json --results R.json --sizing SIZING.json --out READOUT.json
                             [--test-block START N] [--copies K..]

**Cells.** Stage A: `shop13c_sK+ov2` on AO (control) and RAO, block 933150-933299. Stage B: LH2AOa4 (control) and
LH2RAOa4, deals 952000 to 952000 + N - 1 with N from Stage A's sizing record.

**pins.** Per copy: the model sha256 equals its pin; the control identity equals the recorded one (Stage A: shop17's AO
identity.json; Stage B: shop20's E20.json LH2AOa4 cell); the R arm's identity without `rao` equals the control's, and
its `rao` block equals `replacement_rule.config()` (margin, z, samples, reserve, classes, seeds; its digest).

**validity.** Four evidence gates, each a boolean in `gates` (Sol shop20 SF3: structured fields, never string matching):
- `validity`: exactly the jobs; per cell each deal once, masked_taken 0, no dead end, one game_end row, none truncated;
  step accounting (engine steps = steps = agent steps + AO swaps + R steps; AO swaps = the AO log; R steps = 2 x R
  swaps; R log rows = the AO firings at Antes 4-6; R track rows = R swaps; outcome and pair counters = the log; every
  R row at Antes 4-6; every swap row with r >= 0.15, lb > 0, a >= 25, disjoint failure counters); Stage B also LH's
  scope (shop20's check, Antes 4-8).
- `pins`: every cell's identity equals the expected one and its model sha256 its pin.
- `prefix` (strong form, plan section 6): per copy and deal, the R game and the control are identical until R's first
  executed swap: the complete blind rows with blind_no <= the recorder count at that swap are equal; a game with no
  executed swap equals the control end to end (the game row without the rao_* fields, every blind row, the step count).
- `loophole`: beaten blind rows = the game row's blinds, 0 <= blinds <= 24 (explicit), won iff 24 blinds.

**stage-a** (no verdict). Gates first: any failed gate is INVALID EVIDENCE (no stop-rule reading, no sizing; the blinds
CI is printed as non-inferential). Else the stop rules (plan section 4): 1 exposure (pooled games with a swap >=
ceil(0.10 x games), every copy >= ceil(0.05 x its games); equality passes), 2 failure rate (current + pre-flight +
scorer failures over current + pre-flight attempts > 1%, strict; no attempts: not applicable), 3 upgrades undone
(bought jokers with >= 1 completed blind observed after the buy sold by the agent within 1 blind >= 50%; none eligible:
not applicable), 4 next blind (matched first-swap pairs with both scores present, finite and unequal: at least 30 and
RAO higher in < 55%). Any rule fires: STOP, no sizing. Else PASS and, on the primary block, the sizing record:
`s_plan = max(s_A x sqrt(149 / 134.311), 1.109)`, `N = ceil(7.85 s_plan^2 / 0.15^2)` rounded up to a multiple of 50, at
least 400; a raw N above 1,000 is the owner's decision (status OWNER_DECISION, no N).

**stage-b.** P = LH2RAOa4 - LH2AOa4, blinds, deal-paired copies-mean, 95% half-width 1.96 sd / sqrt(N). Order: evidence
gates (INVALID EVIDENCE), exposure (every copy >= ceil(0.10 N) games with a swap, else INSUFFICIENT EXPOSURE), then
HELPS (lower > 0) / HURTS (upper < 0) / NO MEASURED READING; routes of plan section 5. Wins, per-copy differences,
Mr. Bones saves, swaps with a > dollars and the Obelisk tracking line are descriptive.

`--test-block START N` (the smoke) reads another block outside both reserved blocks and the panel, labels every output
TEST BLOCK and takes no reading, no sizing and no verdict; `--copies` other than 1 2 3 needs it.
"""
from __future__ import annotations

import argparse
import collections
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

COPIES = (1, 2, 3)
STAGES = {"A": {"ref": "AO", "new": "RAO", "block": range(933_150, 933_300)},
          "B": {"ref": "LH2AOa4", "new": "LH2RAOa4", "block": range(952_000, 953_000)}}
PANEL = range(100_000, 100_300)
PINS = s20.PINS
SHOP17_BASELINE = ROOT / "data" / "shop17_confirm910000" / "shop_baseline"
E20 = ROOT / "notes" / "decisions" / "rust_port" / "shop20" / "results" / "out" / "E20.json"
GATES = ("validity", "pins", "prefix", "loophole")
R_ANTES = (4, 5, 6)
WIN_BLINDS = 24
MARGIN, Z_PAIR, RESERVE = 0.15, 2.33, 25
# stop rules (plan section 4)
EXPO_POOLED, EXPO_COPY = 10, 5                  # percent: ceil(0.10 x games) pooled, ceil(0.05 x games) per copy
FAIL_MAX = 0.01                                 # failure rate above 1% (strict)
UNDONE_MAX = 0.50                               # >= 50% sold by the agent within 1 blind
NEXT_MIN, NEXT_SHARE = 30, 0.55                 # >= 30 untied pairs and RAO higher in < 55%
BASELINES = {"OSAO rule buys (shop17 diagnosis.md:313)": (0.30, 0.52, 0.33),
             "agent's own non-xMult shop buys (diagnosis.md:310)": (0.04, 0.11, 0.60)}
# sizing (plan section 5)
CHI2_20_149, DF_A = 134.311, 149
S_FLOOR, MEI, N_COEF, N_MIN, N_STEP, N_MAX = 1.109, 0.15, 7.85, 400, 50, 1000
# Stage B
EXPO_B = 10                                     # percent: every copy >= ceil(0.10 N) games with a swap
Z95 = 1.96
INVALID, STOP, PASS = "INVALID EVIDENCE", "STOP", "PASS"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "INSUFFICIENT EXPOSURE"
ROUTE_HELPS = "R becomes part of the reference shop rule for the fixed agents (LH2RAOa4)"
ROUTE_BOUND = ("the one-pair replacement at this margin is bounded on these finals; board work turns to another "
               "mechanism (a resource decision; other replacement rules are not shown exhausted)")
ROUTE_OTHER = "recorded; not rerun without a new reason"
PINS_TOOL, VALIDITY_TOOL, A_TOOL, B_TOOL, SIZING_TOOL = ("shop21_check pins", "shop21_check validity",
                                                         "shop21_check stage-a", "shop21_check stage-b",
                                                         "shop21_check sizing")
Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
by_seed, drop = s20.by_seed, s20.drop


def ceil_pct(pct: int, n: int) -> int:
    """ceil(pct / 100 x n) in integers (no float rounding at the thresholds)."""
    return -(-pct * n // 100)


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def arms(stage: str) -> tuple[str, str]:
    return STAGES[stage]["ref"], STAGES[stage]["new"]


def block_of(stage: str, test_block, copies, sizing: dict | None = None) -> range:
    """The deals: Stage A its block, Stage B the sized first N of its block, or a test block (outside both reserved
    blocks and the panel; the only way to use fewer copies)."""
    copies = tuple(sorted(copies))
    if not test_block:
        if copies != COPIES:
            raise Refused(f"--copies {list(copies)}: a production block needs all three copies (only a test block may "
                          f"use fewer)")
        if stage == "A":
            return STAGES["A"]["block"]
        if not sizing or sizing.get("tool") != SIZING_TOOL or sizing.get("status") != "SIZED":
            raise Refused("Stage B needs a SIZED shop21 sizing record (--sizing)")
        lo, n = STAGES["B"]["block"].start, int(sizing["N"])
        if sizing.get("deals") != [lo, lo + n] or not N_MIN <= n <= N_MAX:
            raise Refused(f"the sizing record's deals {sizing.get('deals')} are not 952000 + N, N {n}")
        return range(lo, lo + n)
    b = range(int(test_block[0]), int(test_block[0]) + int(test_block[1]))
    for r in (STAGES["A"]["block"], STAGES["B"]["block"], PANEL, s20.BLOCK):
        if b.start <= r[-1] and r.start <= b[-1]:
            raise Refused(f"--test-block {b.start}+{len(b)} overlaps {r.start}-{r[-1]}")
    if len(b) < 2:
        raise Refused(f"--test-block {b.start}+{len(b)}: at least 2 deals")
    return b


def _num(x):
    """A finite float from a recorder value (number or numeric text), else None."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


# ------------------------------------------------------------------------------------------------ pins
def control_identity(stage: str, k: int) -> tuple[dict, str]:
    """(the recorded control identity, the sha256 of the file it came from)."""
    if stage == "A":
        p = SHOP17_BASELINE / f"{agent(k)}+shopAO" / "identity.json"
        return sc.strip_record_keys(json.loads(p.read_text())), sha256_file(p)
    doc = json.loads(E20.read_text())
    return doc["cells"][cell(k, "LH2AOa4")], sha256_file(E20)


def cmd_pins(a) -> int:
    import replacement_rule as rao
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    ref, new = arms(a.stage)
    copies = tuple(sorted(a.copies))
    bad, seen, cells, models, src = [], [], {}, {}, {}
    if rss.ARMS.get(new) != {**rss.ARMS.get(ref, {}), "rao": True}:
        bad.append(f"rust_scripted_shop.ARMS[{new}] {rss.ARMS.get(new)!r} is not {ref}'s plus rao")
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
        if canonical(i_ref) != canonical(want):
            bad.append(f"copy {k}: {ref} identity differs from the recorded one in {sc.differing_keys(i_ref, want)}")
        if canonical(drop(i_new, "rao")) != canonical(i_ref):
            bad.append(f"copy {k}: {new} identity without rao differs from {ref}'s in "
                       f"{sc.differing_keys(drop(i_new, 'rao'), i_ref)}")
        if canonical(i_new.get("rao")) != canonical(rao.config()):
            bad.append(f"copy {k}: {new}'s rao block is not replacement_rule.config()")
        cells[cell(k, ref)], cells[cell(k, new)] = i_ref, i_new
        seen.append(f"copy {k}: {ref} identity sha256 {sc.identity_sha256(i_ref)[:16]} (= recorded "
                    f"{'yes' if canonical(i_ref) == canonical(want) else 'NO'}); {new} rao digest "
                    f"{str((i_new.get('rao') or {}).get('digest'))[:16]}")
    if not bad:
        out = resolve(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(s10.text_json({"tool": PINS_TOOL, "stage": a.stage, "copies": list(copies), "cells": cells,
                                      "models": models, "control_source_sha256": src,
                                      "rao_digest": rao.config()["digest"]}))
        seen.append(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)[:16]}); {len(cells)} cells")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"pins: {'PASS' if not bad else 'FAIL (nothing written)'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ validity checks
def accounting_failures(name: str, job: dict, deals, has_r: bool) -> list[str]:
    """Coverage, masked / dead end / game_end / truncation, and the step accounting with R (module docstring)."""
    bad = s14.basic_failures(name, job, deals)
    aol, rlog, rtr = by_seed(job.get("ao_log", [])), by_seed(job.get("rao_log", [])), by_seed(job.get("rao_track", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        rs_ = int(r.get("rao_steps", 0)) if has_r else 0
        if has_r and any(f"rao_{k}" not in r for k in ("steps", "swaps", "firings")):
            fail("R counters missing from the game row")
            continue
        if not (int(r["engine_steps"]) == int(r["steps"]) == int(r["agent_steps"]) + int(r["rule_swaps"]) + rs_):
            fail(f"steps {r['steps']} engine {r['engine_steps']} agent {r['agent_steps']} AO swaps {r['rule_swaps']} "
                 f"R steps {rs_}")
        if int(r["rule_swaps"]) != int(r["ao_swaps"]) or int(r["ao_firings"]) != len(aol.get(s, [])):
            fail("AO counters disagree with the firing log")
        for f in aol.get(s, []):
            if not 3 <= int(f["ante"]) <= 8 or (f["reason"] and int(f["swaps"])):
                fail(f"AO firing out of scope or a no-op with swaps (step {f['step']})")
        if not has_r:
            if rlog.get(s) or rtr.get(s) or any(k.startswith("rao_") for k in r):
                fail("R rows or fields in the control arm")
            continue
        lg, tr = rlog.get(s, []), rtr.get(s, [])
        scoped = sum(1 for f in aol.get(s, []) if int(f["ante"]) in R_ANTES)
        swaps = sum(1 for e in lg if e["outcome"] == "swap")
        if not (len(lg) == int(r["rao_firings"]) == scoped):
            fail(f"R log rows {len(lg)}, rao_firings {r['rao_firings']}, AO firings at Antes 4-6 {scoped}")
        if not (rs_ == 2 * int(r["rao_swaps"]) and int(r["rao_swaps"]) == swaps == len(tr)):
            fail(f"R steps {rs_}, R swaps {r['rao_swaps']}, swap rows {swaps}, track rows {len(tr)}")
        for o in ("free_slot", "no_offer", "hidden", "stone", "current_fail", "no_pass", "swap"):
            if int(r.get(f"rao_out_{o}", -1)) != sum(1 for e in lg if e["outcome"] == o):
                fail(f"rao_out_{o} {r.get(f'rao_out_{o}')} disagrees with the log")
        for k in ("pairs_legal", "preflight_attempts", "preflight_ok", "preflight_fail", "scorer_fail", "degenerate",
                  "passing"):
            if int(r.get(f"rao_{k}", -1)) != sum(int(e[k]) for e in lg):
                fail(f"rao_{k} {r.get(f'rao_{k}')} disagrees with the log")
        for e in lg:
            st = e.get("step")
            if int(e["ante"]) not in R_ANTES:
                fail(f"an R row at Ante {e['ante']} (step {st})")
            if int(e["preflight_ok"]) + int(e["preflight_fail"]) != int(e["preflight_attempts"]) or \
                    int(e["scorer_fail"]) + int(e["degenerate"]) > int(e["preflight_ok"]) or \
                    int(e["current_fail"]) > int(e["current_attempt"]) or \
                    (int(e["current_fail"]) and int(e["preflight_attempts"])):
                fail(f"R failure counters not disjoint (step {st})")
            if e["outcome"] == "swap" and not (_num(e["r"]) is not None and float(e["r"]) >= MARGIN and
                                               float(e["lb"]) > 0 and int(e["a"]) >= RESERVE and
                                               e.get("sale_hash") and e.get("buy_hash")):
                fail(f"a swap row without a passing pair or its two steps (step {st})")
        for t in tr:
            if _num(t.get("blinds_done")) is None or int(t["blinds_done"]) < 0 or _num(t.get("end_blinds_done")) is None:
                fail(f"a track row without the recorder counter (swap {t.get('swap_no')})")
    if has_r and (extra := sorted((set(rlog) | set(rtr)) - {int(r["seed"]) for r in job.get("rows", [])})):
        bad.append(f"{name}: R rows for deals without a game row {extra[:5]}")
    return bad


def loophole_failures(name: str, job: dict) -> list[str]:
    """shop20's (beaten rows = blinds; won iff >= 24) plus the explicit 0 <= blinds <= 24 (Sol shop20 SF3)."""
    bad = s20.loophole_failures(name, job)
    for r in job.get("rows", []):
        if not 0 <= int(r["blinds"]) <= WIN_BLINDS:
            bad.append(f"{name} deal {r['seed']}: blinds {r['blinds']} outside 0-{WIN_BLINDS}")
    return bad


def _blind_key(b: dict) -> int:
    return int(b["blind_no"])


def _rule_free(row: dict | None) -> dict:
    return {k: v for k, v in (row or {}).items() if not k.startswith("rao_")}


def first_swap(job: dict) -> dict[int, dict]:
    """{deal: the game's first rao_track row}."""
    out = {}
    for t in job.get("rao_track", []):
        s = int(t["seed"])
        if s not in out or int(t["swap_no"]) < int(out[s]["swap_no"]):
            out[s] = t
    return out


def prefix_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 6 (module docstring): identical until R's first executed swap; no swap: identical end to end."""
    bad = []
    rb, nb = by_seed(ref.get("blinds", [])), by_seed(new.get("blinds", []))
    rr = {int(r["seed"]): r for r in ref.get("rows", [])}
    nr = {int(r["seed"]): r for r in new.get("rows", [])}
    fs = first_swap(new)
    n_swap = n_same = 0
    for s in deals:
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        x, y = sorted(rb.get(s, []), key=_blind_key), sorted(nb.get(s, []), key=_blind_key)
        if s in fs:
            n_swap += 1
            b = int(fs[s]["blinds_done"])
            xs, ys = [r for r in x if _blind_key(r) <= b], [r for r in y if _blind_key(r) <= b]
            if b < 0 or len(xs) != b or len(ys) != b:
                fail(f"blind rows before the first swap: {len(xs)} control, {len(ys)} R, recorder count {b}")
            elif canonical(xs) != canonical(ys):
                i = next(i for i, (u, v) in enumerate(zip(xs, ys)) if canonical(u) != canonical(v))
                fail(f"blind rows before the first swap differ (row {i + 1}: {sc.differing_keys(xs[i], ys[i])})")
        else:
            n_same += 1
            if canonical(_rule_free(rr.get(s))) != canonical(_rule_free(nr.get(s))):
                fail(f"no swap but the game rows differ in {sc.differing_keys(_rule_free(rr.get(s)), _rule_free(nr.get(s)))}")
            if canonical(x) != canonical(y):
                fail(f"no swap but the blind rows differ ({len(x)} control, {len(y)} R)")
            if int((rr.get(s) or {}).get("steps", -1)) != int((nr.get(s) or {}).get("steps", -2)):
                fail("no swap but the step counts differ")
    return bad, {"deals": len(deals), "with_swap": n_swap, "no_swap": n_same, "failures": len(bad)}


def structure(jobs: list[dict], stage: str, copies) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in copies for arm in arms(stage)}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs: {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    return ({} if bad else {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}), bad


def validity_doc(jobs: list[dict], stage: str, deals, copies, expected: dict, out: dict) -> tuple[dict, list[str]]:
    ref, new = arms(stage)
    cells, sbad = structure(jobs, stage, copies)
    fails = {g: [] for g in GATES}
    fails["validity"] += sbad
    out["structure_failures"] = list(sbad)
    out.setdefault("cells", {})
    lines = []
    for k in copies if cells else ():
        for arm in (ref, new):
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident, rows = job.get("identity"), job.get("rows", [])
            try:
                b = accounting_failures(n, job, deals, arm == new)
                if stage == "B":
                    b += s20.lh_scope_failures(n, job, 4)
                lb = loophole_failures(n, job)
            except (KeyError, TypeError, ValueError) as e:
                b, lb = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"], []
            pb = sc.identity_mismatch(n, ident, (expected.get("cells") or {}).get(n))
            if str((ident or {}).get("model_sha256")) != PINS[k]:
                pb.append(f"{n}: model sha256 {str((ident or {}).get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
            fails["validity"] += b
            fails["pins"] += pb
            fails["loophole"] += lb
            out["cells"][n] = {"copy": k, "agent": job.get("agent"), "arm": arm, "games": len(rows),
                               "failures": {"validity": b, "pins": pb, "loophole": lb},
                               "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident), "seconds": job.get("seconds")}
            lines.append(f"{n}: games {len(rows)}; validity failures {len(b)}, identity/pin failures {len(pb)}, "
                         f"loophole failures {len(lb)}; R swaps {sum(int(r.get('rao_swaps', 0)) for r in rows)}")
    out["prefix"] = {}
    for k in copies if cells else ():
        try:
            pb, summ = prefix_failures(f"copy {k}", cells[cell(k, ref)], cells[cell(k, new)], deals)
        except (KeyError, TypeError, ValueError) as e:
            pb, summ = [f"copy {k}: prefix check unreadable ({e!r})"], {}
        fails["prefix"] += pb
        out["prefix"][str(k)] = summ
        lines.append(f"prefix identity copy {k} ({new} vs {ref}): {'holds' if not pb else 'FAILS'} on {summ.get('deals')} "
                     f"deals ({summ.get('with_swap')} with a swap, {summ.get('no_swap')} without; failures {len(pb)})")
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
        jobs, files = sc.load_results(a.results)
        out["results"] = files
    except (OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED unreadable results: {e!r}"]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, a.stage, deals, copies, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join((["TEST BLOCK (not a production block)"] if a.test_block else []) + lines))
    return 0 if V["status"] == PASS else 1


# ------------------------------------------------------------------------------------------------ measures
def best_hand(hands: list[dict]) -> tuple[str, float | None]:
    """('ok', best chips x mult) over a blind's hand rows; ('no_hand', None) with no row; ('null', None) when no row
    has a present, finite score."""
    if not hands:
        return "no_hand", None
    vals = []
    for h in hands:
        if int(h.get("null", 0) or 0):
            continue
        c, m = _num(h.get("chips")), _num(h.get("mult"))
        if c is not None and m is not None and math.isfinite(c * m):
            vals.append(c * m)
    return ("ok", max(vals)) if vals else ("null", None)


def next_blind(pairs: list[tuple[dict, dict]]) -> dict:
    """Plan section 3 next-blind check over (control job, R job) pairs (one per copy): each game's first swap; the
    first blind after it (blind_no = recorder count at the swap + 1) in both arms, matched only on equal blind_index.
    Sign population: matched, both scores present, finite and unequal (zero included); ratio only where old > 0."""
    o = {"first_swaps": 0, "matched": 0, "unmatched": 0, "no_hand": 0, "null": 0, "ties": 0, "n_sign": 0,
         "r_higher": 0, "zero_old": 0, "diffs": [], "ratios": [], "predicted_r": []}
    for ref, new in pairs:
        rb, nb = by_seed(ref.get("blinds", [])), by_seed(new.get("blinds", []))
        rh = collections.defaultdict(list)
        nh = collections.defaultdict(list)
        for h in ref.get("hands", []):
            rh[(int(h["seed"]), int(h["blind_no"]))].append(h)
        for h in new.get("hands", []):
            nh[(int(h["seed"]), int(h["blind_no"]))].append(h)
        for s, t in sorted(first_swap(new).items()):
            o["first_swaps"] += 1
            nbn = int(t["blinds_done"]) + 1
            x = next((b for b in nb.get(s, []) if int(b["blind_no"]) == nbn), None)
            y = next((b for b in rb.get(s, []) if int(b["blind_no"]) == nbn), None)
            if x is None or y is None or int(x["blind_index"]) != int(y["blind_index"]):
                o["unmatched"] += 1
                continue
            o["matched"] += 1
            (ks, vs), (ko, vo) = best_hand(nh.get((s, nbn), [])), best_hand(rh.get((s, nbn), []))
            if "no_hand" in (ks, ko):
                o["no_hand"] += 1
                continue
            if "null" in (ks, ko):
                o["null"] += 1
                continue
            o["diffs"].append(vs - vo)
            if vo > 0:                       # the ratio population includes ties (plan section 3; Sol Stage A SF1)
                o["ratios"].append(vs / vo - 1)
                o["predicted_r"].append(float(t["r"]))
            else:
                o["zero_old"] += 1
            if vs == vo:
                o["ties"] += 1
                continue
            o["n_sign"] += 1
            o["r_higher"] += int(vs > vo)
    o["share_higher"] = o["r_higher"] / o["n_sign"] if o["n_sign"] else None
    return o


def retention(tracks: list[dict]) -> dict:
    """Retention of R's buys by the completed recorder-row counter (plan sections 3-4): agent sales only count as
    undone; censoring by game end and R / destruction removals reported apart."""
    o = {"swaps": len(tracks), "held_to_end": 0, "by": collections.Counter(), "sold1_all": 0, "sold3_all": 0,
         "eligible1": 0, "censored1": 0, "sold1": 0, "eligible3": 0, "censored3": 0, "sold3": 0,
         "held_through1": 0, "held_through3": 0, "bought_back": 0, "picked_back": 0}
    for t in tracks:
        b0 = int(t["blinds_done"])
        end = int(t["end_blinds_done"]) - b0
        how = t.get("removed_by") or ""
        rem = int(t["removed_blinds_done"]) - b0 if how else None
        agent_sale = how in ("agent_shop", "agent_blind")
        o["by"][how or "held"] += 1
        o["held_to_end"] += int(not how)
        o["bought_back"] += int(t.get("bought_back") or 0)
        o["picked_back"] += int(t.get("picked_back") or 0)
        for k in (1, 3):
            sold = agent_sale and rem is not None and rem <= k
            o[f"sold{k}_all"] += int(sold)
            if end >= k:
                o[f"eligible{k}"] += 1
                o[f"sold{k}"] += int(sold)
                o[f"held_through{k}"] += int(not how or rem >= k)
            else:
                o[f"censored{k}"] += 1
    o["by"] = dict(o["by"])
    o["undone_share"] = o["sold1"] / o["eligible1"] if o["eligible1"] else None
    return o


def failure_rate(logs: list[dict]) -> dict:
    att = sum(int(e["current_attempt"]) + int(e["preflight_attempts"]) for e in logs)
    fl = sum(int(e["current_fail"]) + int(e["preflight_fail"]) + int(e["scorer_fail"]) for e in logs)
    return {"attempts": att, "failures": fl, "rate": fl / att if att else None}


def stop_rules(games_per_copy: dict, swapped_per_copy: dict, fr: dict, ret: dict, nb: dict) -> dict:
    """The four Stage A stop rules on valid evidence (plan section 4). Each: {fired, applicable, ...}."""
    total, swapped = sum(games_per_copy.values()), sum(swapped_per_copy.values())
    need_pool = ceil_pct(EXPO_POOLED, total)
    need_copy = {k: ceil_pct(EXPO_COPY, n) for k, n in games_per_copy.items()}
    r1 = {"applicable": True, "pooled": swapped, "of": total, "need_pooled": need_pool, "copies": dict(swapped_per_copy),
          "need_copy": need_copy,
          "fired": swapped < need_pool or any(swapped_per_copy[k] < need_copy[k] for k in games_per_copy)}
    r2 = {"applicable": fr["attempts"] > 0, **fr, "fired": fr["attempts"] > 0 and fr["failures"] > FAIL_MAX * fr["attempts"]}
    r3 = {"applicable": ret["eligible1"] > 0, "eligible": ret["eligible1"], "censored": ret["censored1"],
          "sold_within_1": ret["sold1"], "share": ret["undone_share"],
          "fired": ret["eligible1"] > 0 and 2 * ret["sold1"] >= ret["eligible1"]}
    r4 = {"applicable": nb["n_sign"] >= NEXT_MIN, "n_sign": nb["n_sign"], "r_higher": nb["r_higher"],
          "share": nb["share_higher"],
          "fired": nb["n_sign"] >= NEXT_MIN and nb["r_higher"] < NEXT_SHARE * nb["n_sign"]}
    return {"1_exposure": r1, "2_failure": r2, "3_undone": r3, "4_next_blind": r4}


def sizing(s_a: float) -> dict:
    """Plan section 5: s_plan = max(s_A x sqrt(149 / 134.311), 1.109); N = ceil(7.85 s_plan^2 / 0.15^2) up to a multiple of
    50, at least 400; raw N above 1,000: the owner decides."""
    mult = math.sqrt(DF_A / CHI2_20_149)
    s_plan = max(s_a * mult, S_FLOOR)
    raw = math.ceil(N_COEF * s_plan ** 2 / MEI ** 2 - 1e-9)        # 1e-9: 785.0000000000001 is 785 (exact arithmetic)
    n = max(N_MIN, -(-raw // N_STEP) * N_STEP)
    ok = raw <= N_MAX
    return {"s_A": s_a, "multiplier": mult, "s_plan": s_plan, "n_raw": raw, "N": n if ok else None,
            "status": "SIZED" if ok else "OWNER_DECISION"}


def deal_diff(cells: dict, stage: str, deals, copies) -> dict:
    ref, new = arms(stage)
    xs = [s20.vec(cells[cell(k, new)], deals) for k in copies]
    ys = [s20.vec(cells[cell(k, ref)], deals) for k in copies]
    P = s20.primary(xs, ys)
    for k, c in zip(copies, P["copies"]):
        c["copy"] = k
    return P


def swap_stats(logs: list[dict]) -> dict:
    sw = [e for e in logs if e["outcome"] == "swap"]
    q = lambda v: {"n": len(v), "mean": float(np.mean(v)) if v else None,  # noqa: E731
                   "median": float(np.median(v)) if v else None, "min": min(v) if v else None, "max": max(v) if v else None}
    return {"r": q([float(e["r"]) for e in sw]), "lb": q([float(e["lb"]) for e in sw]),
            "sold": collections.Counter(e["sell_key"] for e in sw).most_common(20),
            "bought": collections.Counter(e["buy_key"] for e in sw).most_common(20),
            "a_above_dollars": sum(1 for e in sw if int(e["a"]) > int(e["dollars"]))}


def r_measures(cells: dict, stage: str, deals, copies) -> dict:
    """Stage A / B descriptive measures of R's firings, swaps, failures and runtime."""
    ref, new = arms(stage)
    out = {"copies": {}}
    logs_all, tracks_all = [], []
    for k in copies:
        j, c = cells[cell(k, new)], cells[cell(k, ref)]
        rows, logs = j["rows"], j.get("rao_log", [])
        n = max(1, len(rows))
        outc = collections.Counter(e["outcome"] for e in logs)
        opp = sum(v for o, v in outc.items() if o not in ("free_slot", "no_offer"))
        out["copies"][str(k)] = {
            "games": len(rows), "games_swapped": sum(1 for r in rows if int(r.get("rao_swaps", 0)) > 0),
            "swaps": sum(int(r.get("rao_swaps", 0)) for r in rows), "firings": len(logs),
            "firings_per_game": len(logs) / n, "opportunities": opp,
            "opportunities_per_firing": opp / len(logs) if logs else None, "outcomes": dict(outc),
            "pairs": {k2: sum(int(e[k2]) for e in logs) for k2 in
                      ("pairs_legal", "inel_class", "inel_neg_capacity", "inel_unaffordable", "inel_reserve",
                       "inel_stone", "preflight_attempts", "preflight_ok", "preflight_fail", "scorer_fail",
                       "degenerate", "passing", "current_attempt", "current_fail")},
            "r_seconds_per_game": sum(float(r.get("rao_seconds", 0.0)) for r in rows) / n,
            "worker_seconds_per_game": {new: float(j.get("seconds") or 0.0) / n,
                                        ref: float(c.get("seconds") or 0.0) / max(1, len(c["rows"]))},
            "mr_bones_saves": {new: s20.mr_bones(j), ref: s20.mr_bones(c)},
            "wins": {new: sum(int(r["won"]) for r in rows), ref: sum(int(r["won"]) for r in c["rows"])}}
        logs_all += logs
        tracks_all += j.get("rao_track", [])
    out["swap_stats"] = swap_stats(logs_all)
    out["failure_rate"] = failure_rate(logs_all)
    out["retention"] = retention(tracks_all)
    out["next_blind"] = next_blind([(cells[cell(k, ref)], cells[cell(k, new)]) for k in copies])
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
        L.append(f"   copy {k}: {new} games {c['games']}, swapped {c['games_swapped']} ({c['swaps']} swaps); firings "
                 f"{c['firings']} ({c['firings_per_game']:.2f}/game), opportunities {c['opportunities']} "
                 f"({(c['opportunities_per_firing'] or 0):.2f}/firing); outcomes {c['outcomes']}")
        L.append(f"      pairs {c['pairs']}")
        L.append(f"      R s/game {c['r_seconds_per_game']:.3f}; worker s/game {c['worker_seconds_per_game']}; wins "
                 f"{c['wins']}; Mr. Bones saves {c['mr_bones_saves']}")
    s = M["swap_stats"]
    L.append(f"   executed swaps: r {s['r']}; lb {s['lb']}; swaps with a > dollars {s['a_above_dollars']}")
    L.append(f"   top sold {s['sold']}")
    L.append(f"   top bought {s['bought']}")
    f = M["failure_rate"]
    rate = "n/a" if f["rate"] is None else f"{f['rate']:.4f}"
    L.append(f"   failures {f['failures']} of {f['attempts']} attempts (current + pre-flight): {rate}")
    r = M["retention"]
    sh = lambda a, b: "n/a" if not b else f"{a / b:.2f}"  # noqa: E731
    L.append(f"   retention ({r['swaps']} swaps; agent sales only count as undone): sold by the agent within 1 blind "
             f"{sh(r['sold1_all'], r['swaps'])}, within 3 {sh(r['sold3_all'], r['swaps'])}, held to the end "
             f"{sh(r['held_to_end'], r['swaps'])}; removals {r['by']}; eligible (>= 1 blind observed) {r['eligible1']}, "
             f"censored {r['censored1']}, undone {r['sold1']} ({sh(r['sold1'], r['eligible1'])}), held through 1 "
             f"{r['held_through1']}/{r['eligible1']}; 3 blinds: eligible {r['eligible3']}, censored {r['censored3']}, "
             f"sold within 3 {r['sold3']}/{r['eligible3']} ({sh(r['sold3'], r['eligible3'])}), held through 3 "
             f"{r['held_through3']}/{r['eligible3']}; bought back "
             f"{r['bought_back']}, picked back {r['picked_back']}")
    L += [f"      baseline {k}: within 1 {v[0]:.2f}, within 3 {v[1]:.2f}, held to the end {v[2]:.2f}"
          for k, v in BASELINES.items()]
    nb = M["next_blind"]
    share = "n/a" if nb["share_higher"] is None else f"{nb['share_higher']:.2f}"
    L.append(f"   next blind: first swaps {nb['first_swaps']}, matched {nb['matched']}, unmatched {nb['unmatched']}, no "
             f"hand {nb['no_hand']}, null/non-finite {nb['null']}, ties {nb['ties']}; sign pairs {nb['n_sign']}, R "
             f"higher {nb['r_higher']} ({share}); "
             f"mean difference {np.mean(nb['diffs']) if nb['diffs'] else float('nan'):.1f}; realized ratio mean "
             f"{np.mean(nb['ratios']) if nb['ratios'] else float('nan'):+.3f} vs predicted r "
             f"{np.mean(nb['predicted_r']) if nb['predicted_r'] else float('nan'):+.3f} (old = 0, ratio only: "
             f"{nb['zero_old']})")
    L.append("Obelisk tracking line (standing owner item; shop16_check's code):")
    for o in M["obelisk"].values():
        L += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    return L


# ------------------------------------------------------------------------------------------------ Stage A
def compute_a(cells: dict, deals, copies, gates: dict, test_block: bool) -> dict:
    """Stage A (module docstring): measures always; stop rules and sizing only on valid evidence."""
    ref, new = arms("A")
    P = deal_diff(cells, "A", list(deals), copies)
    M = r_measures(cells, "A", list(deals), copies)
    valid = all(gates.get(g) for g in GATES)
    R = {"stage": "A", "n_deals": len(deals), "blinds": P, "measures": M, "valid": valid, "test_block": test_block}
    if not valid:
        R.update(status=INVALID, stop_rules=None, sizing=None)
        return R
    games = {k: M["copies"][str(k)]["games"] for k in copies}
    swapped = {k: M["copies"][str(k)]["games_swapped"] for k in copies}
    rules = stop_rules(games, swapped, M["failure_rate"], M["retention"], M["next_blind"])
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
    L.append(f"Blinds RAO - AO, deal-paired copies-mean over {R['n_deals']} deals: {fmt(P['P'], P['h'])} (sd "
             f"{P['sd']:.4f}) -- DESCRIPTIVE ONLY" + (", NON-INFERENTIAL (invalid evidence)" if not R["valid"] else ""))
    for c in P["copies"]:
        L.append(f"   copy {c['copy']}: RAO {c['mean_x']:.3f} vs AO {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}")
    L.append("Measures:")
    L += measure_lines(R["measures"], "A")
    if R["status"] != INVALID:
        L.append("Stop rules (valid evidence):")
        for n, r in R["stop_rules"].items():
            L.append(f"   {n}: {'FIRED' if r['fired'] else 'not fired'}"
                     f"{'' if r['applicable'] else ' (not applicable)'}: "
                     + ", ".join(f"{k} {v}" for k, v in r.items() if k not in ("fired", "applicable")))
        L.append(f"STATUS: {R['status']}" + (f" (rules {R['fired']}): stop shop21 before Stage B, diagnosis to the owner"
                                               if R["status"] == STOP else ""))
        if R.get("sizing"):
            s = R["sizing"]
            L.append(f"Sizing: s_A {s['s_A']:.4f} x {s['multiplier']:.4f} -> s_plan {s['s_plan']:.4f}; raw N "
                     f"{s['n_raw']}; N {s['N']} ({s['status']})" + (" -- TEST BLOCK: no sizing record" if R["test_block"]
                                                                       else ""))
    return L


# ------------------------------------------------------------------------------------------------ Stage B
def verdict_b(valid: bool, exposed: bool, lower: float, upper: float) -> tuple[str, list[str]]:
    """Plan section 5, in order: INVALID EVIDENCE; INSUFFICIENT EXPOSURE; HELPS (lower > 0) / HURTS (upper < 0) / NMR.
    Routes: HELPS -> R joins the reference; HURTS or NMR with upper < +0.15 -> bounded; NMR otherwise -> recorded."""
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
    M = r_measures(cells, "B", list(deals), copies)
    need = ceil_pct(EXPO_B, len(deals))
    expo = {str(k): M["copies"][str(k)]["games_swapped"] for k in copies}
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
    L = [f"Primary P = LH2RAOa4 minus LH2AOa4, blinds beaten, deal-paired copies-mean over {R['n_deals']} deals (z 1.96)"]
    for c in P["copies"]:
        L.append(f"   copy {c['copy']}: LH2RAOa4 {c['mean_x']:.3f} vs LH2AOa4 {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}; "
                 f"better {c['better']} / worse {c['worse']} / same {c['same']}")
    L.append(f"   P: {fmt(P['P'], P['h'])} (sd {P['sd']:.4f}; unrounded lower {P['lower']!r}, upper {P['upper']!r})"
             + ("" if R["valid"] else " -- NON-INFERENTIAL (invalid evidence)"))
    e = P["exposure"]
    L.append(f"   exposure gate (every copy >= {e['need']} of {e['of']} games with an executed R swap): "
             f"{'MET' if e['met'] else 'NOT MET'}; " + ", ".join(f"copy {k} {v}" for k, v in e["copies"].items()))
    if R["test_block"]:
        L.append("   TEST BLOCK: no verdict and no route are taken")
    else:
        L.append(f"   VERDICT: {R['verdict']}" + (" (subject to the person's loophole review)" if R["verdict"] == HELPS else ""))
        L += [f"   route (plan section 5): {r}" for r in R["routes"]] or ["   route: none"]
    L.append("Descriptive (wins, Mr. Bones, R measures):")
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
    ps, raw, hashes = s11.read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]], stage, copies)
    if bad:
        raise Refused(bad)
    for nme, j in cells.items():
        if sc.identity_sha256(j.get("identity")) != V["cells"][nme]["identity_sha256"]:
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
    R.update(gates=gates, copies=list(copies))
    head = [f"shop21 Stage {stage} readout: {' vs '.join(arms(stage)[::-1])} on the shop13c finals (+ov2), greedy, deals "
            f"{deals.start}..{deals[-1]}, copies {list(copies)}"] + (["TEST BLOCK: no reading is taken"] if tb else [])
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items())] + \
        (text_a(R) if stage == "A" else text_b(R))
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
        sp.write_text(s10.text_json(doc))
        print(f"sizing record written: {rel(sp)} ({s['status']}, N {s['N']})")
    return 0


def cmd_stage_a(a) -> int:
    return _readout(a, "A")


def cmd_stage_b(a) -> int:
    return _readout(a, "B")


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
            else:
                s.add_argument("--sizing", default=None)
    a = p.parse_args(argv)
    return {"pins": cmd_pins, "validity": cmd_validity, "stage-a": cmd_stage_a, "stage-b": cmd_stage_b}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
