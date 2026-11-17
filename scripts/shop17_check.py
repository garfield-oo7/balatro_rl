"""shop17 evaluation side (notes/decisions/rust_port/shop17_plan.md sections 3-7; owner_questions.md Round 18; Sol plan
r1 AGREE with four should-fixes, advisor/shop17_plan_sol_r1.md): LH v2 with AO (arm LH2AO, exactly as shop11 ran it) on
the shop13c finals (obs v2), test time, no training. Pins, the six expected identities, validity, recording, the readout
(one primary with the exposure gate, descriptives, the Obelisk tracking line), the two decisions, the smoke report and
the calibration report. Plays nothing, trains nothing, never calls git. `verify-pins` and `expected` need the engine;
`record` needs it to write rows; `readout` imports rust_scripted_shop for the diagnostics; the rest read JSON only.
Built on shop11_check (accounting, Ante 1-4 check, gate, verdict, diagnostics), shop14_check (pins, shop13 record,
basic checks, the AO control), shop15_check (contrast) and shop16_check (the Obelisk line).

    shop17_check.py verify-pins        [--shop13-results S13.json] [--shop11-results S11_LH2AO.json]
    shop17_check.py expected           --out out/E17.json [--shop13-results ...] [--shop11-results ...]
    shop17_check.py validity           --results R.json --expected out/E17.json --json-out V.json [--seed-offset 100000]
                                       [--shop13-results ...]
    shop17_check.py record             --validity V.json --results R.json --data-out DIR [--seed-offset 100000]
                                       [--entry E] [--shop13-results ...]
    shop17_check.py readout            --validity V.json --results R.json --out READOUT.json [--seed-offset 100000]
                                       [--shop13-results ...]
    shop17_check.py decide             --panel-readout P.json --panel-loophole clean|pending
                                       [--confirm-readout C.json --confirm-loophole clean|pending]
    shop17_check.py smoke-report       --results SMOKE/results.json [--json-out S.json] [--shop11-results ...]
    shop17_check.py calibration-report --results CAL/results.json [--json-out C.json]

**Cells and blocks.** Agents `shop13c_sK+ov2` (K = 1-3) on LH2AO (lh=2, ao=True) and the AO rerun: six cells per
block. Two blocks, each a separate validated dataset (Sol S1): the panel 100000-100299 (`--seed-offset 100000`, the
default), whose comparator is shop13's recorded AO (pinned results.json, b3a281f4...; the rerun must equal it row for
row), and the confirmation 910000-910299 (`--seed-offset 910000`, run only when the panel triggers it), whose
comparator is its own AO rerun. Nothing pools the two.

**Identity (plan 5.1 and 5.4; Sol S2).** AO equals shop13's recorded AO identity of the same copy. LH2AO without its
`lh` block equals that recorded AO identity; LH2AO without `model_sha256` equals shop11's recorded LH2AO identity
without `model_sha256` (shop11's panel_LH2AO results.json, pinned 06b76494..., its three copies equal apart from the
model); and its `lh` block equals the LH2AO lh block of shop11's E11.json (committed). The confirmation block reuses
E17 (the same identities).

**validity (plan section 5).** Per cell, deals of the block once each, masked_taken 0, no dead end, one game_end row
per deal, none truncated (`shop14_check.basic_failures`); AO step / firing accounting on both arms (ao flag:
`shop11_check.accounting_failures`); identity equal to E17. AO on the panel: every game row and blind-stream row
(`shop14_check.control_failures`) and every hand row (`hands_failures`; a deal without hand rows on either side fails)
equal to shop13's record. LH2AO against the AO cell of the same copy and block: `shop11_check.early_failures` (blind
rows with ante <= 4; a game ending by Ante 4 has every AO row field equal and its lh_* counters 0) plus
`stream_early_failures`: hand, event, hand-event and AO-firing rows with ante <= 4 equal, and on a game ending by Ante 4
every stream equal throughout and no LH log row. (Ante never falls within a game in shop13's recorded AO streams:
checked on the Mac, 14 Nov 2026, so the ante filter is the "before LH acts" prefix.) LH scope (`lh_scope_failures`,
the automatic part of the loophole review, plan 5.6): per game LH log rows = lh_decisions = lh_replaced, changed rows =
lh_changed, every log row at Ante 5 or later, net and LH action types PlayHand (0) / Discard (1) only, n_face_down 0
and lh_face_down 0. The LH log carries per-decision seconds and is never compared across runs.

**record.** Only from a PASS validity of the same block, from the validated bytes. Panel: the three new LH2AO cells
into --data-out (rows `<agent>+shopLH2AO`); AO is shop13's recorded rows already and is not re-exported. Confirmation:
LH2AO and AO into a --data-out that is not the panel's data folder (`rust_shop_panel.record` replaces summary rows by
agent, so a confirmation recording never goes where the panel's rows live).

**readout (plan section 4; Sol S3).** Blinds beaten, deal-paired: per deal the copies-mean of (LH2AO - AO), its mean
and 1.96 x sd (ddof 1, the observed sd) / sqrt(300). Panel: P = LH2AO minus shop13's recorded AO. Confirmation: C =
LH2AO minus the AO rerun of the confirmation deals. Exposure gate first (every copy >= 30 games with lh_changed > 0,
`shop11_check.gate`); HELPS (gate met, three copies, lower > 0; subject to the loophole review) / HURTS (upper < 0) /
NO MEASURED READING (`shop11_check.verdict`). The panel interval is a nominal exploratory 95% interval on a reused panel
(LH's gain was first read on these deals with other copies, shop11), conditional on these three trained copies, k = 1,
not campaign-wide or post-selection coverage. Descriptive: Antes 1-4 (must be 0), blinds from Ante 5, wins, the
final-blind distribution, losses at The Needle and The Wall, discards unused at the lost blind, LH counters (decisions,
changed, stepped aside, games changed), dollars at Ante 6+ shops, the loophole numbers (minimum LH ante, action types,
face-down maximum, steps per blind reached; no threshold), the Obelisk tracking line (shop16_check's code) and
shop11_check's diagnostics.

**decide (Sol S4).** Two decisions from unrounded endpoints. Confirmation trigger: the panel readout is valid, its gate
met, its verdict HELPS and its loophole review clean. Teacher eligibility: the trigger, the panel lower end >= 0.17, and
the confirmation readout valid, gated, loophole-clean, verdict HELPS (lower > 0). The loophole review is a person's
reading of the readout's loophole numbers; it is passed in as `clean` or `pending`.

**smoke-report.** Non-panel deals 900000-909999 only. Per (agent, LH2AO / AO) pair: basic checks, accounting, the Ante
1-4 checks on every stream, LH scope; identities (LH2AO minus lh = the smoke's AO; minus model = shop11's recorded
LH2AO; lh = E11's); provenance; LH counters, changed games and seconds per game. Records nothing.

**calibration-report.** Non-panel deals 900000-909999 only (910000+ stays unseen), three copies, LH2AO and AO: the
smoke's checks per copy, changed games per copy, the paired sd of the per-deal copies-mean of (LH2AO - AO) and the 95%
forecast half-width 1.96 x sd / sqrt(300) for the 300-deal panel, seconds per LH game, the Obelisk line. Sets AM1's
forecast only; records nothing.
"""
from __future__ import annotations

import argparse
import collections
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
import shop15_check as s15  # noqa: E402
import shop16_check as s16  # noqa: E402

COPIES = s14.COPIES
NEW_ARM, CONTROL_ARM = "LH2AO", "AO"
ARMS = (NEW_ARM, CONTROL_ARM)
LH2AO_FLAGS = dict(scripted=False, money=False, lh=2, ao=True)
PANEL = s14.PANEL
CONFIRM = range(910_000, 910_300)
BLOCKS = {PANEL.start: PANEL, CONFIRM.start: CONFIRM}
N_DEALS = 300
NONPANEL_FROM, UNSEEN_FROM = 900_000, 910_000
EARLY_ANTE = 4
GATE_MIN = 30
K_PRIMARIES = 1
Z95 = 1.96
TEACH_LOWER = 0.17
EARLY_STREAMS = ("hands", "events", "hand_events", "ao_log")
WHOLE_STREAMS = ("blinds", "hands", "events", "hand_events", "ao_log", "game_end")
LH_COUNTERS = ("decisions", "replaced", "changed", "face_down", "stepped_aside")
NEEDLE_WALL = ("bl_needle", "bl_wall")
LH_ACTION_TYPES = {"0", "1"}                                       # PlayHand, Discard
NOTES = ROOT / "notes" / "decisions" / "rust_port"
SHOP11_RESULTS_PIN = NOTES / "shop11" / "results" / "results.sha256"
SHOP11_LH2AO_SHA256 = "06b76494c5b092007abef289bd539da300df98e4ca6ec56fe1ac447b5f3ff844"
SHOP11_E11 = NOTES / "shop11" / "results" / "E11.json"
DEFAULT_SHOP11 = Path.home() / "jru" / "shop11_run" / "out" / "panel_LH2AO" / "results.json"
PANEL_DATA = ROOT / "data" / "jackdaw_0.2.3"
EXPECTED_TOOL, VALIDITY_TOOL, READOUT_TOOL = "shop17_check expected", "shop17_check validity", "shop17_check readout"
DEFAULT_ENTRY = {PANEL.start: "shop17 LH v2 headroom on shop13c (LH2AO)",
                 CONFIRM.start: "shop17 confirmation 910000-910299 (LH2AO, AO)"}
HELPS, HURTS, NMR, INADEQUATE = s11.HELPS, s11.HURTS, s11.NMR, s11.INADEQUATE
CAVEAT = {PANEL.start: ("Blinds beaten. A nominal exploratory 95% interval (z 1.96, k = 1) on a reused panel: LH's gain "
                        "was first read on these deals (shop11, other copies). It is deal uncertainty conditional on "
                        "these three trained copies, from the observed sd over the 300 deals; not campaign-wide or "
                        "post-selection coverage. Confirmation needs the fresh deals 910000-910299."),
          CONFIRM.start: ("Blinds beaten. Confirmation on fresh deals 910000-910299 (never played before this block), "
                          "comparator the AO rerun of the same deals, its own 95% interval (z 1.96, k = 1) from the "
                          "observed sd over the 300 deals, conditional on these three trained copies; not pooled with "
                          "the panel.")}

Refused = sc.Refused
rel, resolve, sha256_file, canonical, fmt = sc.rel, sc.resolve, sc.sha256_file, sc.canonical, sc.fmt
agent, model_path, by_seed = s14.agent, s14.model_path, s14.by_seed
load_shop13, recorded = s14.load_shop13, s14.recorded


def cell(k: int, arm: str) -> str:
    return sc.cell_name(agent(k), arm)


def all_cells() -> list[str]:
    return [cell(k, arm) for k in COPIES for arm in ARMS]


def block_of(offset: int) -> range:
    if int(offset) not in BLOCKS:
        raise Refused(f"--seed-offset {offset}: only the panel {PANEL.start} or the confirmation {CONFIRM.start}")
    return BLOCKS[int(offset)]


def block_name(block: range) -> str:
    return "panel" if block == PANEL else "confirmation"


def drop(ident, *keys) -> dict:
    return {k: v for k, v in (ident or {}).items() if k not in keys}


def _ante(r: dict) -> int | None:
    x = str(r.get("ante", "")).strip()
    return int(float(x)) if x else None


# ------------------------------------------------------------------------------------------------ shop11 references
def load_shop11(path: Path) -> tuple[dict, str]:
    """(shop11's recorded LH2AO identity without model_sha256, the file's sha256) from shop11's panel_LH2AO
    results.json; Refused when missing, off its pin, without exactly the three shop10v LH2AO jobs, or when those differ
    in anything but the model."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"shop11 results {rel(path)}: not found")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    pinned = [ln.split()[0] for ln in SHOP11_RESULTS_PIN.read_text().splitlines()
              if ln.strip().endswith("panel_LH2AO/results.json")]
    if sha != SHOP11_LH2AO_SHA256 or pinned != [SHOP11_LH2AO_SHA256]:
        raise Refused(f"shop11 results {rel(path)}: sha256 {sha[:16]} is not the pinned {SHOP11_LH2AO_SHA256[:16]}")
    return shop11_reference(json.loads(raw)["results"]), sha


def shop11_reference(jobs: list[dict]) -> dict:
    got = sorted((j.get("agent"), j.get("arm")) for j in jobs)
    want = sorted((s11.agent(k), "LH2AO") for k in COPIES)
    if got != want:
        raise Refused(f"shop11 results: jobs {got} are not {want}")
    refs = {canonical(drop(j.get("identity"), "model_sha256")) for j in jobs}
    if len(refs) != 1:
        raise Refused("shop11 results: the three LH2AO identities differ in more than model_sha256")
    return json.loads(refs.pop())


def e11_lh_block(path: Path = SHOP11_E11) -> dict:
    """The lh block of shop11's committed expected identities (E11.json), equal over the three LH2AO cells."""
    doc, _ = s10.load_doc(path, s11.EXPECTED_TOOL)
    blocks = {canonical((doc.get("cells") or {}).get(s11.cell(k, "LH2AO"), {}).get("lh")) for k in COPIES}
    if len(blocks) != 1 or blocks == {canonical(None)}:
        raise Refused(f"{rel(path)}: the LH2AO lh blocks are missing or differ between copies")
    return json.loads(blocks.pop())


def lh_identity_failures(name: str, ident, ao_ident, shop11_ref: dict | None, e11_lh: dict | None) -> list[str]:
    """Plan 5.4 / Sol S2: LH2AO minus lh = the AO identity; minus model_sha256 = shop11's recorded LH2AO (when given);
    lh = E11's lh block (when given)."""
    bad = []
    if not isinstance(ident, dict) or "lh" not in ident:
        return [f"{name}: identity has no lh block"]
    if canonical(drop(ident, "lh")) != canonical(ao_ident):
        bad.append(f"{name}: identity without lh differs from the AO identity in "
                   f"{sc.differing_keys(drop(ident, 'lh'), ao_ident)}")
    if shop11_ref is not None and canonical(drop(ident, "model_sha256")) != canonical(shop11_ref):
        bad.append(f"{name}: identity without model_sha256 differs from shop11's recorded LH2AO in "
                   f"{sc.differing_keys(drop(ident, 'model_sha256'), shop11_ref)}")
    if e11_lh is not None and canonical(ident.get("lh")) != canonical(e11_lh):
        bad.append(f"{name}: lh block is not shop11's (E11.json)")
    return bad


# ------------------------------------------------------------------------------------------------ verify-pins
def cmd_verify_pins(a) -> int:
    seen: list[str] = []
    bad = s14.pins_failures(resolve(a.shop13_results), seen)
    try:
        ref, sha = load_shop11(resolve(a.shop11_results))
        seen.append(f"{rel(resolve(a.shop11_results))} sha256 {sha} (shop11 LH2AO, pin {rel(SHOP11_RESULTS_PIN)})")
        lh = e11_lh_block()
        seen.append(f"{rel(SHOP11_E11)} sha256 {sha256_file(SHOP11_E11)}; LH2AO lh block version {lh.get('version')}")
        if canonical(ref.get("lh")) != canonical(lh):
            bad.append("shop11's recorded LH2AO lh block differs from E11.json's")
    except (Refused, OSError, ValueError) as e:
        bad += e.reasons if isinstance(e, Refused) else [f"shop11 inputs unreadable: {e!r}"]
    print("\n".join(seen + [f"FAIL {b}" for b in bad] + [f"verify-pins: {'PASS' if not bad else 'FAIL'}"]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ expected
def expected_failures(cells: dict, shop13: dict, shop11_ref: dict, e11_lh: dict) -> list[str]:
    bad = []
    for k in COPIES:
        base = recorded(shop13, k, "AO").get("identity")
        bad += sc.identity_mismatch(cell(k, "AO"), cells[cell(k, "AO")], base)
        bad += lh_identity_failures(cell(k, NEW_ARM), cells[cell(k, NEW_ARM)], base, shop11_ref, e11_lh)
    return bad


def cmd_expected(a) -> int:
    import rust_scripted_shop as rss
    import rust_shop_panel as rsp
    try:
        shop13, sha = load_shop13(resolve(a.shop13_results))
        ref, sha11 = load_shop11(resolve(a.shop11_results))
        lh = e11_lh_block()
    except (Refused, OSError, ValueError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nexpected: nothing written")
        return 1
    bad = [] if rss.ARMS.get(NEW_ARM) == LH2AO_FLAGS else [f"ARMS[{NEW_ARM}] is {rss.ARMS.get(NEW_ARM)!r}"]
    cells = {}
    for k in COPIES:
        path, flags = rsp.agent_row(agent(k))
        if path != model_path(k):
            bad.append(f"{agent(k)}: registry model {path} is not {model_path(k)}")
            continue
        for arm in ARMS:
            cells[cell(k, arm)] = rsp.identity(path, flags, arm)
    bad += [] if bad else expected_failures(cells, shop13, ref, lh)
    if bad:
        print("\n".join(f"REFUSED {b}" for b in bad) + "\nexpected: nothing written")
        return 1
    out = resolve(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(s10.text_json({"tool": EXPECTED_TOOL, "cells": cells, "shop13_results_sha256": sha,
                                  "shop11_lh2ao_results_sha256": sha11}))
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)}); {len(cells)} cells; LH2AO = recorded "
          f"shop13 AO + lh, lh = shop11's (E11 and the recorded LH2AO, which differ from these only in model_sha256)")
    return 0


# ------------------------------------------------------------------------------------------------ equality checks
def hands_failures(name: str, job: dict, rec: dict, deals) -> list[str]:
    """Plan 5.2 / Sol S2: every hand row of the AO rerun equal to shop13's recorded AO; a deal without hand rows on
    either side fails."""
    bad = []
    mine, theirs = by_seed(job.get("hands", [])), by_seed(rec.get("hands", []))
    for s in deals:
        x, y = mine.get(s, []), theirs.get(s, [])
        if not x or not y:
            bad.append(f"{name} deal {s}: no hand rows ({len(x)} rerun, {len(y)} recorded)")
        elif canonical(x) != canonical(y):
            bad.append(f"{name} deal {s}: hand rows differ from shop13's recorded cell ({len(x)} vs {len(y)} rows)")
    return bad


def ended_early(r: dict | None, b: dict | None, max_ante: int = EARLY_ANTE) -> bool:
    return r is not None and b is not None and min(int(r["ante"]), int(b["ante"])) <= max_ante


def stream_early_failures(name: str, job: dict, base: dict, deals, max_ante: int = EARLY_ANTE) -> list[str]:
    """Plan 5.3 beyond shop11's blind check: hand, event, hand-event and AO-firing rows with ante <= max_ante equal the
    base cell's; a game ending by max_ante (either game row) equal in every stream throughout, without LH log rows."""
    bad = []
    rows = {int(r["seed"]): r for r in job.get("rows", [])}
    brows = {int(r["seed"]): r for r in base.get("rows", [])}
    early = lambda rs: [r for r in rs if (a := _ante(r)) is None or a <= max_ante]  # noqa: E731
    for key in EARLY_STREAMS:
        mine, theirs = by_seed(job.get(key, [])), by_seed(base.get(key, []))
        for s in deals:
            x, y = early(mine.get(s, [])), early(theirs.get(s, []))
            if canonical(x) != canonical(y):
                bad.append(f"{name} deal {s}: {key} rows of Antes 1-{max_ante} differ from the base cell's "
                           f"({len(x)} vs {len(y)} rows)")
    lh = by_seed(job.get("lh_log", []))
    for s in deals:
        if not ended_early(rows.get(s), brows.get(s), max_ante):
            continue
        for key in WHOLE_STREAMS:
            if canonical(by_seed(job.get(key, [])).get(s, [])) != canonical(by_seed(base.get(key, [])).get(s, [])):
                bad.append(f"{name} deal {s}: ended by Ante {max_ante} but its {key} rows differ from the base cell's")
        if lh.get(s):
            bad.append(f"{name} deal {s}: ended by Ante {max_ante} but has {len(lh[s])} LH log rows")
    return bad


def early_all_failures(name: str, job: dict, base: dict, deals) -> list[str]:
    return s11.early_failures(name, job, base, deals) + stream_early_failures(name, job, base, deals)


def lh_scope_failures(name: str, job: dict) -> list[str]:
    """Plan 5.6, the automatic part: per game LH log rows = lh_decisions = lh_replaced, changed rows = lh_changed,
    every log row at Ante 5+, action types PlayHand / Discard only, nothing face down."""
    bad = []
    logs = by_seed(job.get("lh_log", []))
    for r in job.get("rows", []):
        s = int(r["seed"])
        lg = logs.get(s, [])
        fail = lambda m: bad.append(f"{name} deal {s}: {m}")  # noqa: E731
        if not (len(lg) == int(r["lh_decisions"]) == int(r["lh_replaced"])):
            fail(f"LH log rows {len(lg)}, lh_decisions {r['lh_decisions']}, lh_replaced {r['lh_replaced']}")
        if sum(int(e["changed"]) for e in lg) != int(r["lh_changed"]):
            fail(f"changed log rows {sum(int(e['changed']) for e in lg)} != lh_changed {r['lh_changed']}")
        if int(r["lh_face_down"]) != 0 or any(int(e["n_face_down"]) for e in lg):
            fail("an LH decision with face-down cards")
        for e in lg:
            if int(e["ante"]) <= EARLY_ANTE:
                fail(f"an LH decision at Ante {e['ante']} (step {e['step']})")
            if str(e["net_type"]) not in LH_ACTION_TYPES or str(e["lh_type"]) not in LH_ACTION_TYPES:
                fail(f"an LH decision on action types {e['net_type']} / {e['lh_type']} (step {e['step']})")
    logged = {int(e["seed"]) for e in job.get("lh_log", [])}
    if extra := sorted(logged - {int(r["seed"]) for r in job.get("rows", [])}):
        bad.append(f"{name}: LH log rows for deals without a game row {extra[:5]}")
    return bad


def changed_games(job: dict) -> int:
    return sum(1 for r in job.get("rows", []) if int(r["lh_changed"]) > 0)


def lh_counts(job: dict) -> dict:
    rows = job.get("rows", [])
    out = {k: sum(int(r.get(f"lh_{k}", 0)) for r in rows) for k in LH_COUNTERS}
    out["games_changed"] = changed_games(job)
    out["games_with_decisions"] = sum(1 for r in rows if int(r.get("lh_decisions", 0)) > 0)
    return out


def loophole_numbers(job: dict) -> dict:
    """The loophole review's numbers (no thresholds): steps per blind reached, and for an LH cell the minimum LH
    ante, the action types, the face-down maximum."""
    rows = job.get("rows", [])
    nb = len(job.get("blinds", []))
    out = {"games": len(rows), "mean_steps": float(np.mean([int(r["steps"]) for r in rows])) if rows else None,
           "blind_rows": nb, "steps_per_blind_reached": sum(int(r["steps"]) for r in rows) / nb if nb else None}
    lg = job.get("lh_log", [])
    if lg or any("lh_decisions" in r for r in rows):
        out.update(lh_min_ante=min((int(e["ante"]) for e in lg), default=None),
                   net_types=sorted({str(e["net_type"]) for e in lg}), lh_types=sorted({str(e["lh_type"]) for e in lg}),
                   max_n_face_down=max((int(e["n_face_down"]) for e in lg), default=0),
                   lh_face_down=sum(int(r.get("lh_face_down", 0)) for r in rows))
    return out


def pair_failures(n_lh: str, lh: dict, n_ao: str, ao: dict, deals) -> list[str]:
    """Every check one (LH2AO, AO) pair of the same copy gets on any block (no record comparison)."""
    b = s14.basic_failures(n_lh, lh, deals) + s11.accounting_failures(n_lh, lh, deals)
    b += s14.basic_failures(n_ao, ao, deals) + s11.accounting_failures(n_ao, ao, deals)
    b += early_all_failures(n_lh, lh, ao, deals) + lh_scope_failures(n_lh, lh)
    return b


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    return s15.structure(jobs, ARMS)


def validity_doc(jobs: list[dict], block: range, shop13: dict | None, expected: dict, out: dict,
                 e11_lh: dict | None) -> tuple[dict, list[str]]:
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        na = cell(k, CONTROL_ARM)
        for arm in (CONTROL_ARM, NEW_ARM):
            n, job = cell(k, arm), cells[cell(k, arm)]
            ident = job.get("identity")
            extra: dict = {}
            try:
                b = s14.basic_failures(n, job, block) + s11.accounting_failures(n, job, block)
                if arm == CONTROL_ARM and shop13 is not None:
                    b += s14.control_failures(n, job, recorded(shop13, k, arm))
                    b += hands_failures(n, job, recorded(shop13, k, arm), block)
                if arm == NEW_ARM:
                    eb = early_all_failures(n, job, cells[na], block)
                    sb = lh_scope_failures(n, job)
                    b += eb + sb
                    b += lh_identity_failures(n, ident, cells[na].get("identity"), None, e11_lh)
                    extra = {"early_failures": len(eb), "scope_failures": len(sb), "changed_games": changed_games(job),
                             "lh": lh_counts(job), "loophole": loophole_numbers(job)}
            except (KeyError, TypeError, ValueError) as e:
                b = [f"{n}: malformed job, a field the checks read is missing or wrong ({e!r})"]
            b += sc.identity_mismatch(n, ident, expected.get(n))
            rows = job.get("rows", [])
            out["cells"][n] = {"copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                               "games": len(rows), "model_sha256": (ident or {}).get("model_sha256"),
                               "identity_sha256": sc.identity_sha256(ident), **extra,
                               "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
            what = ("checked against shop13's record (game, blind, hand rows)" if arm == CONTROL_ARM and shop13 is not None
                    else "the block's comparator (no record)" if arm == CONTROL_ARM
                    else f"Ante 1-4 and early-ending checks against {na}: {extra.get('early_failures')} failures; LH "
                         f"scope failures {extra.get('scope_failures')}; changed games {extra.get('changed_games')}")
            lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked "
                         f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends "
                         f"{sum(int(r.get('dead_end', 0)) for r in rows)}, truncated "
                         f"{sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}; {what}")
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity ({block_name(block)} deals {block.start}..{block.stop - 1}, {len(all_cells())} cells): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: nothing is recorded; keep every file)'}")
    return out, lines


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    s13path, epath = resolve(a.shop13_results), resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": None, "block": None, "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "shop13_results": {"path": rel(s13path), "sha256": None}, "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        block = block_of(a.seed_offset)
        out["seeds"], out["block"] = [block.start, block.stop], block_name(block)
        shop13 = None
        if block == PANEL:
            shop13, sha = load_shop13(s13path)
            out["shop13_results"]["sha256"] = sha
        edoc, _ = s10.load_doc(epath, EXPECTED_TOOL)
        expected = edoc.get("cells") or {}
        if sorted(expected) != sorted(all_cells()):
            raise Refused(f"{rel(epath)}: cells are not the six cells")
        e11 = e11_lh_block()
    except (Refused, OSError, ValueError) as e:
        out["structure_failures"] = [f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])]
        p.write_text(s10.text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (nothing checked)")
        return 1
    V, lines = validity_doc(jobs, block, shop13, expected, out, e11)
    p.write_text(s10.text_json(V))
    print("\n".join(lines))
    return 0 if V["status"] == "PASS" else 1


def load_validity(path: Path, block: range, shop13_path: Path) -> dict:
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    V = json.loads(path.read_text())
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    bad = []
    if V.get("seeds") != [block.start, block.stop]:
        bad.append(f"validity deals {V.get('seeds')} are not the {block_name(block)} {block.start}..{block.stop - 1}")
    if V.get("status") != "PASS":
        bad.append("validity status is not PASS (nothing is recorded or read out)")
    if sorted(V.get("cells", {})) != sorted(all_cells()):
        bad.append("validity JSON does not hold exactly the six cells")
    if block == PANEL:
        _, sha = load_shop13(shop13_path)
        if sha != (V.get("shop13_results") or {}).get("sha256"):
            bad.append("the shop13 results file is not the one validity read")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ record
def record_plan(block: range, data_out: Path) -> tuple[str, ...]:
    """The arms recorded from a block; Refused for a confirmation recording into the panel's data folder."""
    if block == PANEL:
        return (NEW_ARM,)                                # AO is shop13's recorded rows already (not re-exported)
    if Path(data_out).resolve() == PANEL_DATA.resolve():
        raise Refused(f"--data-out {rel(data_out)} is the panel's data folder; the confirmation is recorded apart")
    return ARMS


def cmd_record(a) -> int:
    try:
        block = block_of(a.seed_offset)
        arms = record_plan(block, resolve(a.data_out))
        V = load_validity(resolve(a.validity), block, resolve(a.shop13_results))
        ps, raw, hashes = s11.read_bound(a.results, V)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp
    results, th = [], None
    for p in ps:
        data = json.loads(raw[p])
        t, res = rsp.check_results_for_record(data, str(p), sorted({j["agent"] for j in data["results"]}),
                                              sorted({j["arm"] for j in data["results"]}), N_DEALS, block.start)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    new = [r for r in results if r["arm"] in arms]
    out = rsp.record(new, th, a.entry or DEFAULT_ENTRY[block.start], out=resolve(a.data_out))
    changed = [rel(p) for p, s in zip(ps, hashes) if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(new)} cells ({' '.join(arms)}, {block_name(block)}) into {out}; results files unchanged: "
          + ", ".join(f"{rel(p)} {s[:16]}" for p, s in zip(ps, hashes)))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def primary(x: list[np.ndarray], y: list[np.ndarray], changed: dict[int, int], deals: list[int]) -> dict:
    """LH2AO minus the block's AO: s15.contrast at z 1.96 (per-deal copies-mean, observed sd), gate, verdict."""
    c = s15.contrast(x, y, deals, Z95)
    ok = s11.gate(changed, GATE_MIN)
    c["gate"] = {"min": GATE_MIN, "changed_games": {str(k): n for k, n in sorted(changed.items())}, "met": ok}
    c["verdict"] = s11.verdict(c["lower"], c["upper"], ok, len(x))
    return c


def final_blind(blinds: list[dict], won) -> str:
    """'A<ante> <slot>' of the lost blind (the game's last blind row, outcome lost), 'WIN', or 'other <outcome>'."""
    b = sorted(blinds, key=lambda r: int(r["blind_no"]))
    if b and b[-1]["outcome"] == "lost":
        return f"A{b[-1]['ante']} {b[-1]['slot']}"
    return "WIN" if int(won) else f"other {b[-1]['outcome'] if b else 'no blinds'}"


def endings(job: dict, deals) -> dict:
    """Final-blind distribution, losses at The Needle / The Wall, losses with a discard unused, dollars at Ante 6+
    shops (visits' dollars_in)."""
    bl = by_seed(job.get("blinds", []))
    rows = {int(r["seed"]): r for r in job.get("rows", [])}
    dist = collections.Counter()
    losses = nw = unused = 0
    nw_keys = collections.Counter()
    for s in deals:
        b = sorted(bl.get(s, []), key=lambda r: int(r["blind_no"]))
        dist[final_blind(b, rows[s]["won"])] += 1
        if b and b[-1]["outcome"] == "lost":
            losses += 1
            unused += int(int(b[-1]["discards_left"]) > 0)
            if b[-1]["blind_key"] in NEEDLE_WALL:
                nw += 1
                nw_keys[b[-1]["blind_key"]] += 1
    d6 = [float(v["dollars_in"]) for s in deals for v in rows[s].get("visits", []) if int(v["ante"]) >= 6]
    return {"final_blind": dict(sorted(dist.items())), "losses": losses, "losses_needle_wall": nw,
            "losses_by_needle_wall": dict(sorted(nw_keys.items())), "losses_discard_unused": unused,
            "ante6_shop_visits": len(d6), "ante6_dollars_mean": float(np.mean(d6)) if d6 else None,
            "ante6_dollars_median": float(np.median(d6)) if d6 else None}


def assemble(x_jobs: dict[int, dict], y_jobs: dict[int, dict], deals: list[int], y_label: str) -> dict:
    """Every readout statistic from the LH2AO jobs and the block's AO jobs by copy."""
    vec = lambda j: np.array([float({int(r["seed"]): r["blinds"] for r in j["rows"]}[s]) for s in deals])  # noqa: E731
    x, y = [vec(x_jobs[k]) for k in COPIES], [vec(y_jobs[k]) for k in COPIES]
    R: dict = {"z": Z95, "k": K_PRIMARIES, "y": y_label}
    R["primary"] = {"x": NEW_ARM, "y": y_label, **primary(x, y, {k: changed_games(x_jobs[k]) for k in COPIES}, deals)}
    ex = [s14.early_blinds(x_jobs[k], deals) for k in COPIES]
    ey = [s14.early_blinds(y_jobs[k], deals) for k in COPIES]
    R["antes_1_4"] = {**s15.contrast(ex, ey, deals), "deals_differing": int(sum(int((a != b).sum()) for a, b in zip(ex, ey)))}
    R["from_ante_5"] = s15.contrast([a - b for a, b in zip(x, ex)], [a - b for a, b in zip(y, ey)], deals)
    R["endings"] = {arm: {str(k): endings(j[k], deals) for k in COPIES} for arm, j in ((NEW_ARM, x_jobs), (CONTROL_ARM, y_jobs))}
    R["lh"] = {str(k): lh_counts(x_jobs[k]) for k in COPIES}
    R["loophole"] = {arm: {str(k): loophole_numbers(j[k]) for k in COPIES}
                     for arm, j in ((NEW_ARM, x_jobs), (CONTROL_ARM, y_jobs))}
    ob = {}
    for arm, j in ((CONTROL_ARM, y_jobs), (NEW_ARM, x_jobs)):
        per = {k: s16.obelisk_stats(j[k].get("blinds", []), j[k].get("hands", [])) for k in COPIES}
        p, r = s16.obelisk_lines(arm, per, label=lambda k, arm=arm: cell(k, arm))
        ob[arm] = {"pooled": p, "per_copy": r}
    R["obelisk"] = ob
    return R


def readout(a, inputs: dict) -> tuple[dict, range]:
    block = block_of(a.seed_offset)
    s13path = resolve(a.shop13_results)
    V = load_validity(resolve(a.validity), block, s13path)
    inputs[rel(resolve(a.validity))] = sha256_file(resolve(a.validity))
    ps, raw, hashes = s11.read_bound(a.results, V)
    inputs.update({rel(p): s for p, s in zip(ps, hashes)})
    cells, bad = structure([j for p in ps for j in json.loads(raw[p])["results"]])
    if bad:
        raise Refused(bad)
    shop13 = None
    if block == PANEL:
        shop13, sha = load_shop13(s13path)
        inputs[rel(s13path)] = sha
    deals = list(block)
    x_jobs, y_jobs = {}, {}
    for k in COPIES:
        for arm in ARMS:
            n = cell(k, arm)
            j = cells[n]
            b = {int(r["seed"]): float(r["blinds"]) for r in j["rows"]}
            bad += s10.coverage(n, list(b), block)
            if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
                bad.append(f"{n}: identity differs from the validated cell's")
            if any(float(V["cells"][n]["blinds"].get(str(s), "nan")) != b.get(s) for s in deals):
                bad.append(f"{n}: per-deal blinds differ from the validated cell")
        x_jobs[k] = cells[cell(k, NEW_ARM)]
        y_jobs[k] = recorded(shop13, k, CONTROL_ARM) if shop13 is not None else cells[cell(k, CONTROL_ARM)]
        bad += s10.coverage(f"{cell(k, CONTROL_ARM)} comparator", [int(r["seed"]) for r in y_jobs[k]["rows"]], block)
    if bad:
        raise Refused(bad)
    R = assemble(x_jobs, y_jobs, deals, "AO (shop13 recorded)" if shop13 is not None else "AO (rerun, same deals)")
    R["block"], R["deals"], R["caveat"], R["valid"] = block_name(block), [block.start, block.stop - 1], CAVEAT[block.start], True
    R["diagnostics"] = {cell(k, arm): s11.diagnostics(j[k]) for k in COPIES
                        for arm, j in ((NEW_ARM, x_jobs), (CONTROL_ARM, y_jobs))}
    return R, block


def decisions(panel: dict, panel_clean: bool, confirm: dict | None = None, confirm_clean: bool = False) -> dict:
    """Sol S4, from unrounded endpoints. `panel` / `confirm`: readout JSONs (valid, block, primary with gate, verdict,
    lower). Confirmation trigger: panel valid, gate met, HELPS, loophole clean. Teacher eligibility: the trigger, panel
    lower >= 0.17, and the confirmation valid, gated, HELPS (lower > 0), loophole clean."""
    def ok(R, clean, block):
        P = (R or {}).get("primary") or {}
        return bool(R and R.get("valid") is True and R.get("block") == block and (P.get("gate") or {}).get("met") is True
                    and P.get("verdict") == HELPS and clean)
    trig = ok(panel, panel_clean, "panel")
    lower = float((panel.get("primary") or {}).get("lower", float("nan")))
    conf = ok(confirm, confirm_clean, "confirmation") and float(confirm["primary"]["lower"]) > 0
    teach = trig and lower >= TEACH_LOWER and conf
    return {"confirmation_trigger": trig, "panel_lower": lower, "panel_lower_ge_threshold": lower >= TEACH_LOWER,
            "threshold": TEACH_LOWER, "confirmation_given": confirm is not None, "confirmation_confirms": conf,
            "teacher_eligible": teach}


def contrast_lines(label: str, c: dict, n: int) -> list[str]:
    lines = [f"{label} = {c['x']} minus {c['y']}, deal-paired, blinds beaten"] if "x" in c else [f"{label}, deal-paired"]
    for p in c["copies"]:
        lines.append(f"   copy {p['copy']}: {p['mean_x']:.3f} vs {p['mean_y']:.3f}; d {fmt(p['d'], p['h'])} (95%); better "
                     f"{p['better']} / worse {p['worse']} / same {p['same']}; wins {p['wins_x']} vs {p['wins_y']} "
                     f"(new {p['wins_new']}, lost {p['wins_lost']})")
    lines.append(f"   D (copies-mean per deal, {n} deals): {fmt(c['D'], c['h95'])} (95%, sd {c['sd']:.4f}; unrounded "
                 f"lower {c['lower95']!r}, upper {c['upper95']!r})")
    return lines


def text(R: dict) -> list[str]:
    n = R["deals"][1] - R["deals"][0] + 1
    P = R["primary"]
    lab = "P" if R["block"] == "panel" else "C"
    lines = [f"{'Primary' if lab == 'P' else 'Confirmation'} (k = {R['k']}, z = {R['z']:.2f}, 95%)", f"   {R['caveat']}"]
    lines += contrast_lines(lab, P, n)
    g = P["gate"]
    lines.append(f"   exposure gate: games with lh_changed > 0 per copy {g['changed_games']} (minimum {g['min']}): "
                 f"{'MET' if g['met'] else INADEQUATE}")
    lines.append(f"   VERDICT {lab}: {P['verdict']}" + (" (subject to the loophole review)" if P["verdict"] == HELPS else ""))
    d = decisions(R, True) if lab == "P" else None
    if d is not None:
        lines.append(f"   if the loophole review is clean: confirmation trigger {'MET' if d['confirmation_trigger'] else 'not met'}; "
                     f"panel lower end >= {TEACH_LOWER}: {'yes' if d['panel_lower_ge_threshold'] else 'no'} (teacher "
                     f"eligibility also needs the confirmation; `decide` gives both decisions)")
    e = R["antes_1_4"]
    lines.append(f"Antes 1-4 blinds (must be 0): D {fmt(e['D'], e['h95'])}; per-copy deal differences {e['deals_differing']}")
    lines += contrast_lines("Blinds from Ante 5 (descriptive)", {**R["from_ante_5"]}, n)
    lines.append("Endings per copy (descriptive): final blind, losses at The Needle / The Wall, losses with a discard "
                 "unused, dollars at Ante 6+ shops")
    for arm, per in R["endings"].items():
        for k, x in per.items():
            lines.append(f"   {cell(int(k), arm)}: losses {x['losses']}, Needle/Wall {x['losses_needle_wall']} "
                         f"{x['losses_by_needle_wall']}, discard unused at the lost blind {x['losses_discard_unused']}; "
                         f"Ante 6+ shops {x['ante6_shop_visits']} visits, dollars mean {x['ante6_dollars_mean']} "
                         f"median {x['ante6_dollars_median']}")
            lines.append(f"      final blind {json.dumps(x['final_blind'], sort_keys=True)}")
    lines.append("LH counters per copy (LH2AO):")
    for k, c in R["lh"].items():
        lines.append(f"   copy {k}: {json.dumps(c, sort_keys=True)}")
    lines.append("Loophole review numbers (no thresholds; a person reads them):")
    for arm, per in R["loophole"].items():
        for k, x in per.items():
            lines.append(f"   {cell(int(k), arm)}: {json.dumps(x, sort_keys=True)}")
    lines.append("Obelisk tracking line (standing owner item; descriptive; shop16_check's code; holding inferred from "
                 f"the blind's entry board; AO = {R['y']}):")
    for o in R["obelisk"].values():
        lines += [f"   {x}" for x in o["pooled"]]
    for o in R["obelisk"].values():
        lines += [f"   {x}" for x in o["per_copy"]]
    lines.append("Diagnostics (counts, no CIs):")
    for nm, dg in R["diagnostics"].items():
        lines.append(f"   {nm}: games {dg['games']}, wins {dg['wins']}, 18+ blinds {dg['games_18plus']}, mean steps "
                     f"{dg['mean_steps']:.0f}, final ante {dg['final_ante']}; LH {dg['lh']}; loophole {dg['loophole']}")
    lines.append(f"Intervals: deal uncertainty over the {n} deals, conditional on these three copies. {R['caveat']}")
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists():
        print(f"REFUSED --out {rel(out)} exists (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = [f"shop17 readout: LH v2 + AO (LH2AO) on the shop13c finals (obs v2), deals from {a.seed_offset}, greedy"]
    try:
        R, block = readout(a, inputs)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        print("\n".join(lines + ["NO READOUT"]))
        return 1
    lines += text(R)
    print("\n".join(lines))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(s11.to_json({"tool": READOUT_TOOL, "inputs": inputs, **R}), indent=1, sort_keys=True) + "\n")
    return 0


def cmd_decide(a) -> int:
    def load(p):
        R = json.loads(resolve(p).read_text())
        if R.get("tool") != READOUT_TOOL:
            raise Refused(f"{p} is not a {READOUT_TOOL} JSON")
        return R
    try:
        P = load(a.panel_readout)
        C = load(a.confirm_readout) if a.confirm_readout else None
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])))
        return 1
    d = decisions(P, a.panel_loophole == "clean", C, a.confirm_loophole == "clean")
    print(f"panel: verdict {P['primary']['verdict']}, gate {'MET' if P['primary']['gate']['met'] else 'NOT MET'}, lower "
          f"{d['panel_lower']!r}, loophole review {a.panel_loophole}")
    print(f"confirmation trigger (valid, gated, clean HELPS on the panel): {'MET: run 910000-910299' if d['confirmation_trigger'] else 'NOT MET: no confirmation'}")
    if C is not None:
        print(f"confirmation: verdict {C['primary']['verdict']}, lower {float(C['primary']['lower'])!r}, loophole review "
              f"{a.confirm_loophole}; confirms: {d['confirmation_confirms']}")
    print(f"teacher eligibility (trigger, panel lower >= {TEACH_LOWER}, confirmation lower > 0): "
          f"{'ELIGIBLE: next pass teaches hand play' if d['teacher_eligible'] else 'NOT ELIGIBLE: hand-play teaching set aside'}"
          + ("" if C is not None or not d["confirmation_trigger"] else " (confirmation not yet run)"))
    print(json.dumps(d, sort_keys=True))
    return 0


# ------------------------------------------------------------------------------------------------ smoke / calibration
def nonpanel(data: dict) -> range:
    off, n = int(data["seed_offset"]), int(data["n"])
    if off < NONPANEL_FROM or off + n > UNSEEN_FROM:
        raise Refused(f"deals {off}..{off + n - 1} are not inside {NONPANEL_FROM}..{UNSEEN_FROM - 1} (panel and "
                      f"confirmation deals are never smoke or calibration deals)")
    return range(off, off + n)


def pair_summary(k: int, lh: dict, ao: dict, deals, shop11_ref: dict | None, e11_lh: dict | None) -> tuple[dict, list[str]]:
    n_lh, n_ao = cell(k, NEW_ARM), cell(k, CONTROL_ARM)
    b = pair_failures(n_lh, lh, n_ao, ao, deals)
    b += lh_identity_failures(n_lh, lh.get("identity"), ao.get("identity"), shop11_ref, e11_lh)
    rl = {int(r["seed"]): r["blinds"] for r in lh["rows"]}
    ra = {int(r["seed"]): r["blinds"] for r in ao["rows"]}
    s = {"games": len(lh["rows"]), "changed_games": changed_games(lh), "lh": lh_counts(lh),
         "seconds_per_game": {NEW_ARM: lh["seconds"] / max(1, len(lh["rows"])), CONTROL_ARM: ao["seconds"] / max(1, len(ao["rows"]))},
         "blinds": {NEW_ARM: [rl.get(x) for x in deals], CONTROL_ARM: [ra.get(x) for x in deals]},
         "games_blinds_differ": sum(1 for x in deals if rl.get(x) != ra.get(x)), "loophole": loophole_numbers(lh),
         "failures": len(b)}
    return s, b


def smoke_summary(data: dict, shop11_ref: dict | None, e11_lh: dict | None) -> tuple[dict, list[str], list[str]]:
    deals = nonpanel(data)
    jobs = {(j["agent"], j["arm"]): j for j in data["results"]}
    S, lines, bad = {}, [], []
    copies = sorted(k for k in COPIES if (agent(k), NEW_ARM) in jobs or (agent(k), CONTROL_ARM) in jobs)
    if not copies:
        bad.append("no shop13c LH2AO / AO jobs")
    for k in copies:
        lh, ao = jobs.get((agent(k), NEW_ARM)), jobs.get((agent(k), CONTROL_ARM))
        if lh is None or ao is None:
            bad.append(f"copy {k}: arm {NEW_ARM if lh is None else CONTROL_ARM} missing")
            continue
        s, b = pair_summary(k, lh, ao, deals, shop11_ref, e11_lh)
        S[str(k)] = s
        bad += b
        ident = lh.get("identity") or {}
        lines.append(f"{'PASS' if not b else 'FAIL'} copy {k}: basic, accounting, Ante 1-4 (blinds, hands, events, hand "
                     f"events, AO log; early-ending games throughout), LH scope, identity ({len(b)} failures)")
        lines.append(f"   provenance: model {lh.get('model')} sha256 {str(ident.get('model_sha256'))[:16]}, obs "
                     f"{json.dumps(ident.get('obs'), sort_keys=True)}, lh version {(ident.get('lh') or {}).get('version')}, "
                     f"ao version {(ident.get('ao') or {}).get('version')}, engine {json.dumps(ident.get('engine'), sort_keys=True)}")
        lines.append(f"   identity: LH2AO minus lh = this smoke's AO; minus model_sha256 = shop11's recorded LH2AO"
                     f"{'' if shop11_ref is not None else ' (NOT CHECKED: no shop11 file)'}; lh = E11's")
        lines.append(f"   {json.dumps(s, sort_keys=True)}")
    lines += [f"FAIL {x}" for x in bad[:40]] + [f"smoke checks: {'PASS' if not bad else 'FAIL'}"]
    return S, lines, bad


def cmd_smoke_report(a) -> int:
    try:
        data = json.loads(resolve(a.results).read_text())
        nonpanel(data)
        ref, _ = load_shop11(resolve(a.shop11_results))
        e11 = e11_lh_block()
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])))
        return 1
    S, lines, bad = smoke_summary(data, ref, e11)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(S), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


def forecast(D: np.ndarray, n_panel: int = N_DEALS, z: float = Z95) -> dict:
    """AM1's forecast: the sd (ddof 1) over calibration deals of the per-deal copies-mean of (LH2AO - AO), and the
    half-width z x sd / sqrt(n_panel) the 300-deal panel would give."""
    m, sd, _ = s15.half(D, z)
    return {"D_mean": m, "sd": sd, "forecast_half_width_95": z * sd / math.sqrt(n_panel), "n_calibration": len(D)}


def calibration(data: dict) -> tuple[dict, list[str], list[str]]:
    deals = nonpanel(data)
    cells, bad = structure(data["results"])
    if bad:
        return {}, [f"FAIL {b}" for b in bad], bad
    C: dict = {"deals": [deals.start, deals.stop - 1], "n": len(deals), "z": Z95, "panel_n": N_DEALS, "copies": {}}
    lines = [f"calibration deals {deals.start}..{deals.stop - 1} ({len(deals)} per copy); forecast half-width = "
             f"{Z95} x sd / sqrt({N_DEALS}), sd over deals of the copies-mean of (LH2AO - AO)"]
    diffs = []
    for k in COPIES:
        lh, ao = cells[cell(k, NEW_ARM)], cells[cell(k, CONTROL_ARM)]
        s, b = pair_summary(k, lh, ao, deals, None, None)
        bad += b
        x = np.array([float(v) for v in s["blinds"][NEW_ARM]])
        y = np.array([float(v) for v in s["blinds"][CONTROL_ARM]])
        diffs.append(x - y)
        C["copies"][str(k)] = {"changed_games": s["changed_games"], "lh": s["lh"], "mean_d": float((x - y).mean()),
                               "seconds_per_game": s["seconds_per_game"], "loophole": s["loophole"], "failures": len(b)}
    D = np.mean(np.asarray(diffs), 0)
    C["forecast"] = forecast(D)
    f = C["forecast"]
    lines.append(f"changed games per copy {[C['copies'][str(k)]['changed_games'] for k in COPIES]} of {len(deals)} "
                 f"(panel gate: >= {GATE_MIN} of {N_DEALS})")
    lines.append(f"paired sd of the copies-mean difference {f['sd']:.4f}; 95% forecast half-width for the panel "
                 f"{f['forecast_half_width_95']:.4f}; calibration D {f['D_mean']:+.3f} (not a result)")
    lines.append("seconds per game " + "; ".join(
        f"copy {k} LH2AO {C['copies'][str(k)]['seconds_per_game'][NEW_ARM]:.1f} AO "
        f"{C['copies'][str(k)]['seconds_per_game'][CONTROL_ARM]:.1f}" for k in COPIES))
    for k in COPIES:
        lines.append(f"   copy {k}: LH {json.dumps(C['copies'][str(k)]['lh'], sort_keys=True)}; loophole "
                     f"{json.dumps(C['copies'][str(k)]['loophole'], sort_keys=True)}")
    lines.append("Obelisk tracking line on the calibration deals (descriptive):")
    C["obelisk"] = {}
    for arm in (CONTROL_ARM, NEW_ARM):
        per = {k: s16.obelisk_stats(cells[cell(k, arm)].get("blinds", []), cells[cell(k, arm)].get("hands", []))
               for k in COPIES}
        p, r = s16.obelisk_lines(arm, per, label=lambda k, arm=arm: cell(k, arm))
        C["obelisk"][arm] = {"pooled": p, "per_copy": r}
        lines += [f"   {x}" for x in p + r]
    lines += [f"FAIL {b}" for b in bad[:40]] + [f"calibration checks: {'PASS' if not bad else 'FAIL'}"]
    C["failures"] = bad
    return C, lines, bad


def cmd_calibration_report(a) -> int:
    try:
        data = json.loads(resolve(a.results).read_text())
        nonpanel(data)
    except (Refused, OSError, ValueError) as e:
        print("\n".join(f"REFUSED {r}" for r in (e.reasons if isinstance(e, Refused) else [repr(e)])))
        return 1
    C, lines, bad = calibration(data)
    print("\n".join(lines))
    if a.json_out:
        resolve(a.json_out).write_text(json.dumps(s11.to_json(C), indent=1, sort_keys=True) + "\n")
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def s13(s):
        s.add_argument("--shop13-results", default=str(s14.DEFAULT_SHOP13), help="shop13's panel results.json (pinned)")

    def s11arg(s):
        s.add_argument("--shop11-results", default=str(DEFAULT_SHOP11), help="shop11's panel_LH2AO results.json (pinned)")

    def off(s):
        s.add_argument("--seed-offset", type=int, default=PANEL.start, help="100000 (panel) or 910000 (confirmation)")

    s = sub.add_parser("verify-pins")
    s13(s)
    s11arg(s)
    s = sub.add_parser("expected")
    s.add_argument("--out", required=True)
    s13(s)
    s11arg(s)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--json-out", required=True)
    off(s)
    s13(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True)
    s.add_argument("--entry", default=None)
    off(s)
    s13(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--out", required=True)
    off(s)
    s13(s)
    s = sub.add_parser("decide")
    s.add_argument("--panel-readout", required=True)
    s.add_argument("--panel-loophole", choices=("clean", "pending"), required=True)
    s.add_argument("--confirm-readout", default=None)
    s.add_argument("--confirm-loophole", choices=("clean", "pending"), default="pending")
    s = sub.add_parser("smoke-report")
    s.add_argument("--results", required=True)
    s.add_argument("--json-out", default=None)
    s11arg(s)
    s = sub.add_parser("calibration-report")
    s.add_argument("--results", required=True)
    s.add_argument("--json-out", default=None)
    a = p.parse_args(argv)
    return {"verify-pins": cmd_verify_pins, "expected": cmd_expected, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout, "decide": cmd_decide, "smoke-report": cmd_smoke_report,
            "calibration-report": cmd_calibration_report}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
