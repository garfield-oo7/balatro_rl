"""shop20 primary (notes/decisions/rust_port/shop20_plan.md sections 3-5 and 9): LH v2 from Ante 4 (arm LH2AOa4) against
LH2AO on the fixed shop13c finals (+ov2), block 951000-951799, greedy, no training. Pins, validity and the readout.
Plays nothing, trains nothing, never calls git. `pins` needs the engine; `validity` imports rust_scripted_shop for the
AO accounting; `readout` reads JSON only.

    shop20_check.py pins     --out E20.json [--copies 1 2 3]
    shop20_check.py validity --results R.json --expected E20.json --json-out V.json [--test-block START N] [--copies K..]
    shop20_check.py readout  --validity V.json --results R.json --out READOUT.json [--test-block START N] [--copies K..]

**Cells.** `shop13c_sK+ov2` (K = 1-3) on LH2AO and LH2AOa4: six jobs, each over the block's deals once each.

**pins.** Per copy: the model file's sha256 equals its full pin (164f0d2c / e0a25f7e / 68de30e4); the registry row
points at it; the LH2AO identity built now (`rust_shop_panel.identity`: model, engine wheel, flags with obs v2, AO, LH,
recorder, obs block) equals shop17's recorded LH2AO identity of the same copy
(data/shop17_confirm910000/shop_baseline/shop13c_sK+ov2+shopLH2AO/identity.json without the recorder's `model` and
`thresholds`); LH2AOa4's identity without `lh` equals LH2AO's without `lh`; its `lh` equals
`lookahead_hand_rule.config_v2_variant(8, 2, 4, False, 8)` and differs from LH2AO's only in from_ante (4), to_ante (8)
and the variant note. Writes E20.json (the six expected identities) only on PASS.

**validity.** Four gates, each reported on its own:
- `validity`: exactly the six jobs; per cell the deals once each, masked_taken 0, no dead end, one game_end row per deal,
  none truncated (`shop14_check.basic_failures`), AO step accounting (`shop11_check.accounting_failures`); LH scope: per
  game LH log rows = lh_decisions = lh_replaced, changed rows = lh_changed, no face-down card, action types PlayHand /
  Discard only, every LH row at the arm's ante range (LH2AO 5-8, LH2AOa4 4-8).
- `pins`: every cell's identity equal to E20.json's.
- `prefix` (plan section 9.4): per copy and deal, the complete sequence of blind rows with ante < 4 (every recorded
  field, entry and end boards included; a missing or extra row fails) equal between LH2AO and LH2AOa4; the first Ante 4
  blind's entry fields equal (its end fields are not compared); both games reach Ante 4 or neither; a game that ends
  before Ante 4 has no LH row in either arm and the same game row (fields other than lh_*). The first logged LH row is
  never taken as the first routed call (step-asides are not logged).
- `loophole` (the automatic part): per game the beaten blind rows equal the game row's blinds (runs.csv), no win below
  24 blinds and no 24 without a win.

**readout.** P = LH2AOa4 - LH2AO, blinds beaten, deal-paired: per deal the mean over the copies of (a4 - LH2AO); P its
mean, 95% half-width 1.96 x sd (ddof 1) / sqrt(n), unrounded endpoints. Exposure gate (plan 9.5): per copy, distinct
LH2AOa4 games with an LH row at ante == 4 and changed == 1, >= 100 of 800 (a test block scales it by n / 800). Gates
first (plan section 4): a failed validity, pins, prefix or loophole gate prints GATE FAILED and why, and no verdict and
no route. A failed exposure gate is printed and blocks HELPS / HURTS (verdict NOT EXPOSED, no route). Else HELPS (lower
> 0, subject to the person's loophole review) / HURTS (upper < 0) / NO MEASURED READING; the routes of section 4 (both
HELPS and "upper < +0.15" can apply). Descriptive: per-copy differences, wins per arm, Antes 1-3 (0 by the prefix
gate), Ante 4 Boss, LH counters by ante, seconds per game, Mr. Bones saves, the Obelisk tracking line (shop16_check).

`--test-block START N` (the smoke) reads another block outside 951000-951799 and the panel, labels every output TEST
BLOCK and takes no reading; `--copies` other than 1 2 3 needs it.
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

COPIES = (1, 2, 3)
REF, NEW = "LH2AO", "LH2AOa4"
ARMS = (REF, NEW)
FROM_ANTE = {REF: 5, NEW: 4}
A4_VAR = (8, 2, 4, False, 8)
ARM_FLAGS = {REF: dict(scripted=False, money=False, lh=2, ao=True),
             NEW: dict(scripted=False, money=False, lh=2, ao=True, lh_var=A4_VAR)}
LH_KEYS_ALLOWED_TO_DIFFER = {"from_ante", "to_ante", "variant"}
BLOCK = range(951_000, 951_800)
PANEL = range(100_000, 100_300)
N_BLOCK = len(BLOCK)
GATE_MIN = 100
Z95 = 1.96
BOUND = 0.15
WIN_BLINDS = 24
PINS = {1: "164f0d2cc0358cbb461d181a39eacd54ff9136a05db58c9041a531fd376eaa20",
        2: "e0a25f7e0112ce558d0700d635a9a056391ad1c06aceb923a2cbbd2e1e174d02",
        3: "68de30e4347998cc0929ccb4fe9cd1202d3e400f49612e49aae8fd640087e7ce"}
SHOP17_IDENTITY = ROOT / "data" / "shop17_confirm910000" / "shop_baseline"
ENTRY_FIELDS = ("seed", "blind_no", "ante", "slot", "blind_index", "blind_key", "boss", "target", "entry_step",
                "entry_dollars", "entry_hands_left", "entry_discards_left", "n_jokers_entry", "entry_board")
LH_TYPES = {"0", "1"}                                                # PlayHand, Discard
GATES = ("validity", "pins", "prefix", "loophole")
PINS_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop20_check pins", "shop20_check validity", "shop20_check readout"
HELPS, HURTS, NMR, NEX = "HELPS", "HURTS", "NO MEASURED READING", "NOT EXPOSED"
ROUTE_HELPS = ("LH2AOa4 becomes the reference hand player for the fixed agents; later hand-play or shop tests measure "
               "against it")
ROUTE_BOUND = ("this Ante 4 extension of this LH (depth 2, 8 draws) is bounded below +0.15 on the three fixed shop13c "
               "finals; further earlier-ante LH work is deprioritized and shop21 moves to board strength (a resource "
               "decision; other hand-play mechanisms are not shown exhausted)")
ROUTE_OTHER = "recorded; not rerun without a new reason"
ROUTE_NEX = "none: the exposure gate failed (no HELPS / HURTS); reported for diagnosis"
ROUTE_ALWAYS = "shop21's direction is chosen from the board-strength facts (plan section 6) and this result together"

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt


def agent(k: int) -> str:
    return f"shop13c_s{k}+ov2"


def model_path(k: int) -> str:
    return f"{s10.RUNS}/shop13c_s{k}/final.zip"


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells(copies=COPIES) -> list[str]:
    return [cell(k, arm) for k in copies for arm in ARMS]


def drop(ident, *keys) -> dict:
    return {k: v for k, v in (ident or {}).items() if k not in keys}


def by_seed(rows) -> dict[int, list]:
    out = collections.defaultdict(list)
    for r in rows or []:
        out[int(r["seed"])].append(r)
    return out


def block_of(test_block, copies) -> range:
    copies = tuple(sorted(copies))
    if not test_block:
        if copies != COPIES:
            raise Refused(f"--copies {list(copies)}: the primary block needs all three copies (only a test block may "
                          f"use fewer)")
        return BLOCK
    b = range(int(test_block[0]), int(test_block[0]) + int(test_block[1]))
    if len(b) < 2 or (b.start <= BLOCK[-1] and BLOCK.start <= b[-1]) or (b.start <= PANEL[-1] and PANEL.start <= b[-1]):
        raise Refused(f"--test-block {b.start}+{len(b)}: at least 2 deals, outside {BLOCK.start}-{BLOCK[-1]} and the panel")
    return b


def gate_min(n: int) -> int:
    """The exposure gate's minimum: 100 of 800 games, scaled by n / 800 on a test block."""
    return GATE_MIN if n == N_BLOCK else math.ceil(GATE_MIN * n / N_BLOCK)


# ------------------------------------------------------------------------------------------------ pins
def shop17_identity(k: int) -> tuple[dict, str]:
    p = SHOP17_IDENTITY / f"{agent(k)}+shop{REF}" / "identity.json"
    return sc.strip_record_keys(json.loads(p.read_text())), sha256_file(p)


def lh_variant_failures(name: str, lh_new, lh_ref) -> list[str]:
    """LH2AOa4's lh block: the variant config, one change against LH2AO's (the start ante; to_ante 8; the note)."""
    import lookahead_hand_rule as lhr
    bad = []
    if canonical(lh_new) != canonical(lhr.config_v2_variant(*A4_VAR)):
        bad.append(f"{name}: lh block is not config_v2_variant{A4_VAR}")
    diff = set(sc.differing_keys(lh_new, lh_ref))
    if not diff <= LH_KEYS_ALLOWED_TO_DIFFER:
        bad.append(f"{name}: lh block differs from LH2AO's beyond the start ante: {sorted(diff - LH_KEYS_ALLOWED_TO_DIFFER)}")
    if (lh_new or {}).get("from_ante") != 4 or (lh_new or {}).get("to_ante") != 8 or \
            [(lh_new or {}).get(x) for x in ("draws", "depth")] != [(lh_ref or {}).get(x) for x in ("draws", "depth")]:
        bad.append(f"{name}: from_ante / to_ante / draws / depth not 4 / 8 / LH2AO's")
    return bad


def cmd_pins(a) -> int:
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    copies = tuple(sorted(a.copies))
    bad, seen, cells, models, s17 = [], [], {}, {}, {}
    for arm in ARMS:
        if rss.ARMS.get(arm) != ARM_FLAGS[arm]:
            bad.append(f"rust_scripted_shop.ARMS[{arm}] is {rss.ARMS.get(arm)!r}, not {ARM_FLAGS[arm]!r}")
    for k in copies:
        try:
            path, flags = rsp.agent_row(agent(k))
            if path != model_path(k):
                bad.append(f"{agent(k)}: registry model {path} is not {model_path(k)}")
                continue
            h = sha256_file(resolve(path))
            models[str(k)] = h
            seen.append(f"copy {k}: model {path} sha256 {h} ({'pinned' if h == PINS[k] else 'OFF ITS PIN ' + PINS[k][:8]})")
            if h != PINS[k]:
                bad.append(f"copy {k}: model sha256 {h[:16]} is not the pin {PINS[k][:16]}")
            ref, new = rsp.identity(path, flags, REF), rsp.identity(path, flags, NEW)
            want, wsha = shop17_identity(k)
            s17[str(k)] = wsha
        except (Refused, OSError, ValueError, KeyError, SystemExit) as e:
            bad.append(f"copy {k}: identity not built ({e!r})")
            continue
        if canonical(ref) != canonical(want):
            bad.append(f"copy {k}: LH2AO identity differs from shop17's recorded LH2AO in {sc.differing_keys(ref, want)}")
        if canonical(drop(new, "lh")) != canonical(drop(ref, "lh")):
            bad.append(f"copy {k}: LH2AOa4 identity without lh differs from LH2AO's in "
                       f"{sc.differing_keys(drop(new, 'lh'), drop(ref, 'lh'))}")
        bad += lh_variant_failures(cell(k, NEW), new.get("lh"), ref.get("lh"))
        if (ref.get("flags") or {}).get("obs_version") != "v2" or \
                [(ref.get("obs") or {}).get(x) for x in ("eval_obs_version", "trained_obs_version")] != ["v2", "v2"]:
            bad.append(f"copy {k}: not an obs v2 identity (flags / obs block)")
        cells[cell(k, REF)], cells[cell(k, NEW)] = ref, new
        e = ref.get("engine", {})
        seen.append(f"copy {k}: engine {e.get('version')} {e.get('wheel')} sha256 {str(e.get('wheel_sha256'))[:16]}; obs "
                    f"{ref.get('obs', {}).get('eval_obs_version')}/{ref.get('obs', {}).get('trained_obs_version')} digest "
                    f"{str(ref.get('obs', {}).get('v2_digest'))[:16]}; LH2AO identity sha256 {sc.identity_sha256(ref)[:16]} "
                    f"(= shop17 {'yes' if canonical(ref) == canonical(want) else 'NO'}); lh LH2AO "
                    f"{sc.identity_sha256(ref.get('lh'))[:16]} from_ante {ref['lh'].get('from_ante')}, LH2AOa4 "
                    f"{sc.identity_sha256(new.get('lh'))[:16]} from_ante {new['lh'].get('from_ante')} to_ante "
                    f"{new['lh'].get('to_ante')}; lh keys differing {sc.differing_keys(new.get('lh'), ref.get('lh'))}")
    if not bad:
        out = resolve(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(s10.text_json({"tool": PINS_TOOL, "copies": list(copies), "cells": cells, "models": models,
                                      "shop17_identity_sha256": s17}))
        seen.append(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)[:16]}); {len(cells)} cells")
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"pins: {'PASS' if not bad else 'FAIL (nothing written)'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ validity checks
def lh_scope_failures(name: str, job: dict, from_ante: int) -> list[str]:
    """Per game LH log rows = lh_decisions = lh_replaced, changed rows = lh_changed, nothing face down, PlayHand /
    Discard only, every row at Antes from_ante-8; no log row without a game row."""
    bad = []
    logs = by_seed(job.get("lh_log", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        lg = logs.get(s, [])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if not (len(lg) == int(r.get("lh_decisions", -1)) == int(r.get("lh_replaced", -1))):
            fail(f"LH log rows {len(lg)}, lh_decisions {r.get('lh_decisions')}, lh_replaced {r.get('lh_replaced')}")
        if sum(int(e["changed"]) for e in lg) != int(r.get("lh_changed", -1)):
            fail(f"changed log rows {sum(int(e['changed']) for e in lg)} != lh_changed {r.get('lh_changed')}")
        if int(r.get("lh_face_down", 0)) != 0 or any(int(e["n_face_down"]) for e in lg):
            fail("an LH decision with face-down cards")
        for e in lg:
            if not from_ante <= int(e["ante"]) <= 8:
                fail(f"an LH decision at Ante {e['ante']} (step {e['step']}), outside {from_ante}-8")
            if str(e["net_type"]) not in LH_TYPES or str(e["lh_type"]) not in LH_TYPES:
                fail(f"an LH decision on action types {e['net_type']} / {e['lh_type']} (step {e['step']})")
    if extra := sorted(set(logs) - {int(r["seed"]) for r in job.get("rows", [])}):
        bad.append(f"{name}: LH log rows for deals without a game row {extra[:5]}")
    return bad


def loophole_failures(name: str, job: dict) -> list[str]:
    """Beaten blind rows = the game row's blinds (runs.csv); no win below 24 blinds, no 24 without a win."""
    bad = []
    beaten = collections.Counter(int(b["seed"]) for b in job.get("blinds", []) if b["outcome"] == "beaten")
    for r in job.get("rows", []):
        s, n, won = int(r["seed"]), int(r["blinds"]), int(r["won"])
        if beaten.get(s, 0) != n:
            bad.append(f"{name} deal {s}: {beaten.get(s, 0)} beaten blind rows, game row blinds {n}")
        if bool(won) != (n >= WIN_BLINDS):
            bad.append(f"{name} deal {s}: won {won} with {n} blinds")
    return bad


def mr_bones(job: dict) -> int:
    """Beaten blinds with chips below the target (a save, blind_recorder)."""
    return sum(1 for b in job.get("blinds", []) if b["outcome"] == "beaten" and int(b["chips"]) < int(b["target"]))


def _lh_free_row(r: dict) -> dict:
    return {k: v for k, v in (r or {}).items() if not k.startswith("lh_")}


def prefix_failures(name: str, ref: dict, new: dict, deals) -> tuple[list[str], dict]:
    """Plan section 9.4 (module docstring): blind rows with ante < 4 equal as a complete keyed sequence; the first Ante 4
    blind's entry fields equal; a game ending before Ante 4 without LH rows and with the same game row."""
    bad = []
    rb, nb = by_seed(ref.get("blinds", [])), by_seed(new.get("blinds", []))
    rl, nl = by_seed(ref.get("lh_log", [])), by_seed(new.get("lh_log", []))
    rr = {int(r["seed"]): r for r in ref.get("rows", [])}
    nr = {int(r["seed"]): r for r in new.get("rows", [])}
    n_ante4, n_before = 0, 0
    for s in deals:
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        key = lambda b: (int(b["blind_no"]), int(b["ante"]), str(b["slot"]))  # noqa: E731
        x = sorted((b for b in rb.get(s, []) if int(b["ante"]) < 4), key=key)
        y = sorted((b for b in nb.get(s, []) if int(b["ante"]) < 4), key=key)
        if not x or not y:
            fail(f"no Ante 1-3 blind rows ({len(x)} LH2AO, {len(y)} LH2AOa4)")
        elif canonical(x) != canonical(y):
            i = next((i for i, (u, v) in enumerate(zip(x, y)) if canonical(u) != canonical(v)), min(len(x), len(y)))
            what = sc.differing_keys(x[i], y[i]) if i < min(len(x), len(y)) else ["<row count>"]
            fail(f"Ante 1-3 blind rows differ ({len(x)} vs {len(y)} rows; first at row {i + 1}: {what})")
        f4 = [min((b for b in g.get(s, []) if int(b["ante"]) == 4), key=key, default=None) for g in (rb, nb)]
        if (f4[0] is None) != (f4[1] is None):
            fail(f"Ante 4 reached in one arm only (LH2AO {f4[0] is not None}, LH2AOa4 {f4[1] is not None})")
        elif f4[0] is not None:
            n_ante4 += 1
            ex, ey = ({k: b.get(k) for k in ENTRY_FIELDS} for b in f4)
            if canonical(ex) != canonical(ey):
                fail(f"the first Ante 4 blind's entry fields differ in {sc.differing_keys(ex, ey)}")
        else:
            n_before += 1
            if rl.get(s) or nl.get(s):
                fail(f"ended before Ante 4 with LH rows ({len(rl.get(s, []))} LH2AO, {len(nl.get(s, []))} LH2AOa4)")
            if canonical(_lh_free_row(rr.get(s))) != canonical(_lh_free_row(nr.get(s))):
                fail(f"ended before Ante 4 but the game rows differ in "
                     f"{sc.differing_keys(_lh_free_row(rr.get(s)), _lh_free_row(nr.get(s)))}")
            if any(isinstance(v, (int, float)) and v for k, v in (nr.get(s) or {}).items() if k.startswith("lh_")):
                fail("ended before Ante 4 but LH2AOa4's lh_* counters are not 0")
        for arm, lg in ((REF, rl), (NEW, nl)):
            if any(int(e["ante"]) < 4 for e in lg.get(s, [])):
                fail(f"{arm} has an LH row before Ante 4")
    return bad, {"deals": len(deals), "reached_ante4": n_ante4, "ended_before_ante4": n_before, "failures": len(bad)}


def exposure(job: dict) -> int:
    """Distinct games with an LH row at ante == 4 and changed == 1 (plan section 9.5)."""
    return len({int(e["seed"]) for e in job.get("lh_log", []) if int(e["ante"]) == 4 and int(e["changed"]) == 1})


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict], copies) -> tuple[dict[str, dict], list[str]]:
    want = {(agent(k), arm) for k in copies for arm in ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs: {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs: {missing}")
    return ({} if bad else {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}), bad


def validity_doc(jobs: list[dict], deals: range, copies, expected: dict, out: dict) -> tuple[dict, list[str]]:
    cells, sbad = structure(jobs, copies)
    fails = {g: [] for g in GATES}
    fails["validity"] += sbad
    out["structure_failures"] = list(sbad)
    lines = []
    for k in copies if cells else ():
        for arm in ARMS:
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident, rows = job.get("identity"), job.get("rows", [])
            try:
                b = s14.basic_failures(n, job, deals) + s11.accounting_failures(n, job, deals)
                b += lh_scope_failures(n, job, FROM_ANTE[arm])
                lb = loophole_failures(n, job)
            except (KeyError, TypeError, ValueError) as e:
                b, lb = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"], []
            pb = sc.identity_mismatch(n, ident, (expected.get("cells") or {}).get(n))
            if not str((ident or {}).get("model_sha256")) == PINS[k]:
                pb.append(f"{n}: model sha256 {str((ident or {}).get('model_sha256'))[:16]} is not the pin {PINS[k][:16]}")
            fails["validity"] += b
            fails["pins"] += pb
            fails["loophole"] += lb
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "games": len(rows),
                               "failures": {"validity": b, "pins": pb, "loophole": lb},
                               "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident), "seconds": job.get("seconds"),
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            lines.append(f"{n}: games {len(rows)}, masked {sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends "
                         f"{sum(int(r.get('dead_end', 0)) for r in rows)}, truncated "
                         f"{sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}; validity "
                         f"failures {len(b)}, identity/pin failures {len(pb)}, loophole failures {len(lb)}; LH rows "
                         f"{len(job.get('lh_log', []))} (min ante "
                         f"{min((int(e['ante']) for e in job.get('lh_log', [])), default=None)})")
    out["prefix"] = {}
    for k in copies if cells else ():
        try:
            pb, summ = prefix_failures(f"copy {k}", cells[cell(k, REF)], cells[cell(k, NEW)], deals)
        except (KeyError, TypeError, ValueError) as e:
            pb, summ = [f"copy {k}: prefix check unreadable ({e!r})"], {}
        fails["prefix"] += pb
        out["prefix"][str(k)] = summ
        lines.append(f"prefix identity copy {k} (LH2AOa4 vs LH2AO, blind rows ante < 4 + first Ante 4 entry): "
                     f"{'holds' if not pb else 'FAILS'} on {summ.get('deals')} deals ({summ.get('reached_ante4')} reach "
                     f"Ante 4, {summ.get('ended_before_ante4')} end before it; failures {len(pb)})")
    out["gates"] = {g: not fails[g] and bool(cells) for g in GATES}
    out["gate_failures"] = fails
    out["status"] = "PASS" if all(out["gates"].values()) else "INVALID RUN"
    for g in GATES:
        lines += [f"FAIL [{g}] {x}" for x in fails[g][:30]] + ([f"... {len(fails[g]) - 30} more [{g}] (all in --json-out)"]
                                                               if len(fails[g]) > 30 else [])
    lines.append("gates: " + ", ".join(f"{g} {'PASS' if out['gates'][g] else 'FAIL'}" for g in GATES))
    lines.append(f"validity (deals {deals.start}..{deals[-1]}, {len(all_cells(copies))} cells): "
                 f"{'PASS' if out['status'] == 'PASS' else 'FAIL (INVALID RUN: no verdict, no route; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    copies = tuple(sorted(a.copies))
    head = []
    try:
        deals = block_of(a.test_block, copies)
        expected, esha = s10.load_doc(resolve(a.expected), PINS_TOOL)
        if sorted(expected.get("copies", [])) != list(copies):
            raise Refused(f"{a.expected}: pinned copies {expected.get('copies')} are not {list(copies)}")
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)]))
              + "\nvalidity: FAIL (nothing checked)")
        return 1
    if a.test_block:
        head.append("TEST BLOCK (not the primary block)")
    out = {"tool": VALIDITY_TOOL, "seeds": [deals.start, deals.stop], "test_block": bool(a.test_block),
           "copies": list(copies), "expected": {rel(resolve(a.expected)): esha}, "results": [], "cells": {},
           "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        jobs, files = sc.load_results(a.results)
        out["results"] = files
    except (OSError, ValueError, LookupError, TypeError) as e:
        out["structure_failures"] = [f"REFUSED unreadable results: {e!r}"]
        p.write_text(s10.text_json(out))
        print("\n".join(head + out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, deals, copies, expected, out)
    p.write_text(s10.text_json(V))
    print("\n".join(head + lines))
    return 0 if V["status"] == "PASS" else 1


# ------------------------------------------------------------------------------------------------ readout
def primary(xs: list, ys: list, z: float = Z95) -> dict:
    """P = mean over deals of the per-deal copies-mean of (x - y); half-width z x sd (ddof 1) / sqrt(n); per copy its
    own mean difference and half-width. `xs`, `ys`: per copy, blinds per deal in one deal order."""
    xs, ys = [np.asarray(x, dtype=float) for x in xs], [np.asarray(y, dtype=float) for y in ys]
    d = np.mean([x - y for x, y in zip(xs, ys)], axis=0)
    n = len(d)
    sd = float(d.std(ddof=1))
    h = z * sd / math.sqrt(n)
    m = float(d.mean())
    per = []
    for x, y in zip(xs, ys):
        e = x - y
        per.append({"mean_x": float(x.mean()), "mean_y": float(y.mean()), "d": float(e.mean()),
                    "h": z * float(e.std(ddof=1)) / math.sqrt(n), "better": int((e > 0).sum()),
                    "worse": int((e < 0).sum()), "same": int((e == 0).sum())})
    return {"n": n, "P": m, "sd": sd, "h": h, "lower": m - h, "upper": m + h, "copies": per}


def verdict(lower: float, upper: float, exposed: bool) -> str:
    """Plan sections 3-4, after the four gates passed: the exposure gate blocks HELPS / HURTS; HELPS lower > 0 (0 is not
    above 0); HURTS upper < 0; else NO MEASURED READING."""
    if not exposed:
        return NEX
    if lower > 0:
        return HELPS
    if upper < 0:
        return HURTS
    return NMR


def route(v: str, upper: float) -> list[str]:
    """Plan section 4: HELPS -> the reference; upper < +0.15 (valid, exposed) -> the bound; both can apply."""
    if v == NEX:
        return [ROUTE_NEX]
    out = []
    if v == HELPS:
        out.append(ROUTE_HELPS)
    if upper < BOUND:
        out.append(ROUTE_BOUND)
    if not out:
        out.append(ROUTE_OTHER)
    return out + [ROUTE_ALWAYS]


def vec(job: dict, deals) -> np.ndarray:
    b = {int(r["seed"]): float(r["blinds"]) for r in job["rows"]}
    return np.array([b[s] for s in deals])


def early(job: dict, deals, max_ante: int = 3) -> np.ndarray:
    beaten = collections.Counter(int(b["seed"]) for b in job.get("blinds", [])
                                 if b["outcome"] == "beaten" and int(b["ante"]) <= max_ante)
    return np.array([float(beaten.get(s, 0)) for s in deals])


def arm_desc(job: dict) -> dict:
    rows, lg, bl = job["rows"], job.get("lh_log", []), job.get("blinds", [])
    boss4 = [b for b in bl if int(b["ante"]) == 4 and str(b["slot"]) == "Boss"]
    n = max(1, len(rows))
    return {"games": len(rows), "mean_blinds": float(np.mean([float(r["blinds"]) for r in rows])),
            "wins": sum(int(r["won"]) for r in rows),
            "wins_deals": sorted(int(r["seed"]) for r in rows if int(r["won"])),
            "ante4_boss": {"reached": len(boss4), "beaten": sum(b["outcome"] == "beaten" for b in boss4)},
            "lh_decisions": {"ante4": sum(int(e["ante"]) == 4 for e in lg), "ante5plus": sum(int(e["ante"]) >= 5 for e in lg)},
            "lh_changed": {"ante4": sum(int(e["ante"]) == 4 and int(e["changed"]) == 1 for e in lg),
                           "ante5plus": sum(int(e["ante"]) >= 5 and int(e["changed"]) == 1 for e in lg)},
            "lh_stepped_aside": sum(int(r.get("lh_stepped_aside", 0)) for r in rows),
            "games_changed_at_ante4": exposure(job),
            "seconds_per_game": float(job.get("seconds") or 0.0) / n,
            "lh_seconds_per_game": sum(float(e["seconds"]) for e in lg) / n,
            "mr_bones_saves": mr_bones(job)}


def compute(cells: dict, deals: list[int], copies, test_block: bool) -> dict:
    xs = [vec(cells[cell(k, NEW)], deals) for k in copies]
    ys = [vec(cells[cell(k, REF)], deals) for k in copies]
    P = primary(xs, ys)
    for k, c in zip(copies, P["copies"]):
        c["copy"] = k
    P["antes_1_3"] = primary([early(cells[cell(k, NEW)], deals) for k in copies],
                             [early(cells[cell(k, REF)], deals) for k in copies])["P"]
    gm = gate_min(len(deals))
    expo = {str(k): exposure(cells[cell(k, NEW)]) for k in copies}
    P["exposure"] = {"min_games": gm, "of": len(deals), "copies": expo,
                     "met": len(expo) == len(COPIES) and all(v >= gm for v in expo.values())
                     if not test_block else all(v >= gm for v in expo.values())}
    P["verdict"] = verdict(P["lower"], P["upper"], P["exposure"]["met"])
    P["route"] = route(P["verdict"], P["upper"])
    desc = {str(k): {arm: arm_desc(cells[cell(k, arm)]) for arm in ARMS} for k in copies}
    ob = {}
    for arm in ARMS:
        per_c = {k: s16.obelisk_stats(cells[cell(k, arm)].get("blinds", []), cells[cell(k, arm)].get("hands", []))
                 for k in copies}
        p, r = s16.obelisk_lines(arm, per_c, label=lambda k, arm=arm: cell(k, arm))
        ob[arm] = {"pooled": p, "per_copy": r}
    return {"z": Z95, "bound": BOUND, "n_deals": len(deals), "primary": P, "descriptive": desc, "obelisk": ob}


def text(R: dict, gates: dict, test_block: bool) -> list[str]:
    P, n = R["primary"], R["n_deals"]
    failed = [g for g in GATES if not gates.get(g)]
    L = [f"Primary P = LH2AOa4 minus LH2AO, blinds beaten, deal-paired copies-mean over {n} deals (z 1.96, 95%; deal "
         f"uncertainty for these fixed copies)"]
    for c in P["copies"]:
        L.append(f"   copy {c['copy']}: LH2AOa4 {c['mean_x']:.3f} vs LH2AO {c['mean_y']:.3f}; d {fmt(c['d'], c['h'])}; "
                 f"better {c['better']} / worse {c['worse']} / same {c['same']}")
    L.append(f"   P: {fmt(P['P'], P['h'])} (sd {P['sd']:.4f}; unrounded lower {P['lower']!r}, upper {P['upper']!r})")
    L.append(f"   Antes 1-3 blinds, a4 - LH2AO: {P['antes_1_3']:+.3f} (0 by the prefix gate)")
    e = P["exposure"]
    L.append(f"   exposure gate (every copy >= {e['min_games']} of {e['of']} LH2AOa4 games with an Ante 4 LH row that changed "
             f"the network's choice): {'MET' if e['met'] else 'NOT MET'}; "
             + ", ".join(f"copy {k} {v}" for k, v in e["copies"].items()))
    if test_block:
        L.append("   TEST BLOCK: no verdict and no route are taken")
    elif failed:
        L.append(f"   GATE FAILED: {', '.join(failed)} (see the validity output); no verdict and no route")
    else:
        L.append(f"   VERDICT: {P['verdict']}" + (" (subject to the person's loophole review)" if P["verdict"] == HELPS else ""))
        L += [f"   route (plan section 4): {r}" for r in P["route"]]
    L.append("Descriptive (counts, no CIs):")
    for k, arms in R["descriptive"].items():
        for arm, d in arms.items():
            L.append(f"   copy {k} {arm}: mean {d['mean_blinds']:.3f}; wins {d['wins']} {d['wins_deals']}; Ante 4 Boss "
                     f"{d['ante4_boss']['beaten']}/{d['ante4_boss']['reached']}; LH decisions Ante 4 "
                     f"{d['lh_decisions']['ante4']} (changed {d['lh_changed']['ante4']}, games {d['games_changed_at_ante4']}) "
                     f"Ante 5+ {d['lh_decisions']['ante5plus']} (changed {d['lh_changed']['ante5plus']}); stepped aside "
                     f"{d['lh_stepped_aside']}; s/game {d['seconds_per_game']:.1f} (LH {d['lh_seconds_per_game']:.1f}); "
                     f"Mr. Bones saves {d['mr_bones_saves']}")
    for arm in ARMS:
        w = sum(R["descriptive"][k][arm]["wins"] for k in R["descriptive"])
        g = sum(R["descriptive"][k][arm]["games"] for k in R["descriptive"])
        L.append(f"   wins {arm}: {w} of {g} games")
    L.append("Obelisk tracking line (standing owner item; shop16_check's code):")
    for o in R["obelisk"].values():
        L += [f"   {x}" for x in o["pooled"] + o["per_copy"]]
    return L


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    copies = tuple(sorted(a.copies))
    inputs: dict[str, str] = {}
    try:
        deals = block_of(a.test_block, copies)
        head = [f"shop20 readout: LH2AOa4 vs LH2AO on the shop13c finals (+ov2), greedy, deals {deals.start}..{deals[-1]}, "
                f"copies {list(copies)}"] + (["TEST BLOCK (not the primary block): no reading is taken"] if a.test_block else [])
        vp = resolve(a.validity)
        V = json.loads(vp.read_text())
        inputs[rel(vp)] = sha256_file(vp)
        if V.get("tool") != VALIDITY_TOOL or V.get("seeds") != [deals.start, deals.stop] or \
                bool(V.get("test_block")) != bool(a.test_block) or V.get("copies") != list(copies):
            raise Refused(f"--validity {rel(vp)} is not a {VALIDITY_TOOL} JSON of this block and these copies")
        ps, raw, hashes = s11.read_bound(a.results, V)
        inputs.update({rel(p): s for p, s in zip(ps, hashes)})
        cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]], copies)
        if bad:
            raise Refused(bad)
        for nme, j in cells.items():
            if sc.identity_sha256(j.get("identity")) != V["cells"][nme]["identity_sha256"]:
                raise Refused(f"{nme}: identity differs from the validated cell's")
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        print("\n".join([f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"])]
                        + ["NO READOUT"]))
        return 1
    R = compute(cells, list(deals), copies, bool(a.test_block))
    gates = V.get("gates") or {}
    R.update(gates=gates, test_block=bool(a.test_block), copies=list(copies),
             issued=not a.test_block and all(gates.get(g) for g in GATES))
    if not R["issued"]:
        R["primary"]["verdict"], R["primary"]["route"] = None, []
    lines = head + ["inputs: " + ", ".join(f"{p} {s[:16]}" for p, s in inputs.items())] + text(R, gates, bool(a.test_block))
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    out.with_suffix(".txt").write_text("\n".join(lines) + "\n")
    return 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("pins", "validity", "readout"):
        s = sub.add_parser(name)
        s.add_argument("--copies", nargs="+", type=int, default=list(COPIES), choices=COPIES)
        if name == "pins":
            s.add_argument("--out", required=True)
            continue
        s.add_argument("--results", nargs="+", required=True)
        s.add_argument("--test-block", nargs=2, type=int, default=None, metavar=("START", "N"),
                       help="the smoke only: another block, labelled TEST BLOCK; no reading is taken")
        if name == "validity":
            s.add_argument("--expected", required=True)
            s.add_argument("--json-out", required=True)
        else:
            s.add_argument("--validity", required=True)
            s.add_argument("--out", required=True)
    a = p.parse_args(argv)
    return {"pins": cmd_pins, "validity": cmd_validity, "readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
