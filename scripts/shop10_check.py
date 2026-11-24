"""shop10 evaluation side (notes/decisions/rust_port/shop09_next_plan.md sections 3, 4.1, 4.3, 6): the stage-one pins, the
shop09 freeze check, the stage-two finals check, validity of the 12 obs v2 cells, recording from the validated bytes,
and the descriptive readouts R1-R4. Plays nothing, trains nothing, never calls git. Only `pins`, `freeze-check` and
`expect-smoke` need the engine (they hash models through `rust_shop_panel.identity`); `record` needs it to write rows.

    shop10_check.py pins          [--out-dir notes/decisions/rust_port/shop10/pins] [--overwrite]
    shop10_check.py verify-pins   [--pins-dir ...] [--data data/jackdaw_0.2.3]
    shop10_check.py freeze-check  [--data data/jackdaw_0.2.3]
    shop10_check.py finals        --out EXPECTED.json --report REPORT.txt [--runs RUNS] [--pins-dir ...] [--data ...]
    shop10_check.py expect-smoke  --out SMOKE_EXPECTED.json [--pins-dir ...] [--data ...]
    shop10_check.py validity      --expected E.json --results DIR/results.json [...] --json-out V.json
                                  [--seeds 300 --seed-offset 100000] [--pins-dir ...] [--data ...]
    shop10_check.py record        --validity V.json --results DIR/results.json [...] --data-out DATA_DIR --entry E
                                  [--smoke] [--ownshop-name +ownshop] [--overwrite] [--pins-dir ...] [--data ...]
    shop10_check.py readout       --validity V.json --expected E.json --results DIR/results.json [...] --out READOUT_DIR
                                  [--pins-dir ...] [--data data/jackdaw_0.2.3]

**The pin chain.** `finals`, `expect-smoke`, `validity`, `record` and `readout` first run the `verify-pins` check of
the stage-one pins (pins.sha256 and every file it lists, the template derivation, the reference manifest recomputed
from --data) and refuse on any difference; each pin file they then read must still have its listed sha256. The finals
file records the sha256 of the shop08c file, the templates file and pins.sha256; the readout (and a production record)
refuses a finals file whose recorded hashes differ from pins.sha256 or whose 12 cells are not the derivation from the
verified pins and its recorded final.zip hashes, and the pair capability's expected identities are that derivation.

**Cells.** The panel plays `shop10v_sK+ov2` and `shop08c_sK+ov2` (K = 1-3) on arms A and AO: 12 cells, named as
`rust_shop_panel.record` names rows (`<agent>` for A, `<agent>+shopAO` for AO). The comparator (i) cells
`shop04c_sK+ov2(+shopAO)` are the six recorded shop09 cells, bound by the reference manifest.

**pins (stage one).** Writes, under --out-dir, in canonical JSON (sorted keys, indent 1, trailing LF):
- `shop08c_expected.json`: the six `shop08c_sK+ov2(+shopAO)` identities, each exactly `rust_shop_panel.identity` of the
  registry row; each model sha256 must equal `rust_port/shop08/results/training/finals_shop08c.sha256`.
- `shop10v_templates.json`: the six `shop10v_sK+ov2(+shopAO)` identities with `model_sha256` null. They are DERIVED from
  the shop08c identity of the same copy and arm with trained_obs_version set to v2: `identity()` cannot be computed
  without a model file, and the two runs share every other input (registry flags, engine, AO, recorder, digest). The
  derivation is checked on a real smoke shop10v model by `expect-smoke` (plan 4.3a).
- `v2_digest.txt`: `public_view.digest()`, which must be the frozen 7d6e2895...
- `shop09_reference_manifest.json`: per recorded shop09 cell, the sha256 of its per_seed rows (shop09's canonical form:
  `seed,blinds` lines sorted by seed, LF, trailing LF), the deal range (exactly 100000-100299 once each), the sha256 of
  its `identity.json` bytes, its runs.csv sha256 (whose pairs must equal the rows), and the canonical sha256 of the
  identity without `model`/`thresholds`, which must equal the shop09 expected identity (file sha256 aa597138...).
- `pins.sha256`: a sha256sum listing of the four files.

**verify-pins.** Recomputes the reference manifest from --data and the template derivation from the shop08c file
(engine-free), and checks pins.sha256; exit 1 on any difference.

**freeze-check.** Regenerates the six shop09 identities now and compares them like with like with the recorded
identity.json (minus `model`, `thresholds`, as scripts/shop09_check.py:580-582) and with the shop09 expected file.

**finals (stage two; exit 0 written, 1 refused, nothing written).** Per copy K (`RUNS/shop10v_sK`), against the frozen
recipe: START = the shop04c_sK final's counter (pinned sha256, rust_port/shop05/start_models.sha256), T = START +
1,000,000, B = 2,560 (the LOADED n_steps x n_envs of every zip read). The manifest's args equal shop08c's recipe
(`manifest_shop08c_s1.json` args with this copy's run name, seed, start zip and target, plus obs_version v2); init_from
is the shop04c final with its pinned hash; engine: native, module sha256 a6471310..., obs v2, the frozen v2 digest, a
clean native tree; effective lr 1e-4 and entropy 0.01; milestone anchor START. Final counter: START + 1,000,960 without
a recovery; with the one permitted recovery from checkpoint counter C <= T, C + B x ceil((T - C) / B), where C is the
recovery entry's checkpoint counter, equal to the checkpoint zip's and its sidecar's, the checkpoint is a milestone of
this run (sidecar milestone and original anchor), its file hash equals the recorded one (not substituted), the
lane recorded it in `shop10v_sK.recovery_attempt` before the resume (its latest_ckpt choice: checkpoint, milestone, C,
sha256, target, START, no earlier recovery; the highest of the required `complete_milestones`) and reconciled it in
`shop10v_sK.recovery_reconciled`, and the recovery's args (but `resume`), engine and runtime equal the launch's. At most one
recovery entry and one attempt file. Every gate pass record (untrunk/health/stop at START + 250k/500k/750k, untrunk on
the final) and lane_done; the lane's final S1-S3 readout record `stop_sK_final.readout` (the check's JSON line and
`exit 0` or `exit 3`; a readout, not a gate: its value is reported, never judged); no fired, waived or stopped file.
Then it inserts the three final.zip hashes into the templates and writes the 12-cell expected file (tool `shop10_check
finals`, with the stage-one pin hashes it was derived from) and the report.

**expect-smoke (plan 4.3a).** The 12 identities computed now by `rust_shop_panel.identity` (a smoke clone whose
`runs/.../shop10v_sK` are smoke runs), each shop10v identity checked equal to its template but for the model hash. Tool
`shop10_check expect-smoke`: accepted by validity and record, refused by the readout.

**validity (exit 0 PASS, 1 INVALID RUN).** Exactly one job per (agent, arm) of the 12 cells. Per cell:
`shop07_check.validity` over the given deal range (default exactly the panel; the range is a parameter for the smoke):
deals once each, masked_taken 0, no dead end, one game_end row per deal and none truncated, AO's step and firing
accounting (shop07_check.py:173-200); the v2 provenance (eval v2; trained v2 for shop10v, v1 for shop08c; the frozen
digest; flags.obs_version; the name; AO's config only in AO); both arms of a copy played by one model; the identity
equal to the --expected cell (canonical JSON); a shop10v identity equal to its template but for the model hash. Writes a
JSON with the results files' sha256 (hashed before anything is recorded), the expected file's sha256 and tool, the deal
range, and per cell the status, failures, identity_sha256 and per-deal blinds.

**record.** Only after validity PASS, and only from the results files validity examined (sha256): it reads them
(`rust_shop_panel.load_results_for_record`, never rewritten) and calls `rust_shop_panel.record(..., export_a=True)`
into the explicit --data-out folder, then re-hashes them (unchanged or exit 1). A production record (the default)
needs a validity over exactly the panel 100000-100299 whose --expected file is a `finals` file, unchanged (sha256) and
derived from the verified pins. `--smoke` records a smoke validity (any deal range, a smoke or finals file) into a
folder that is not the production data folder data/jackdaw_0.2.3.

**readout (exit 0 written, 1 refused; descriptive, no decision).** Refuses before any statistic unless: the stage-one
pins verify (the reference manifest recomputes from --data and each shop04c cell's recorded identity, minus
model/thresholds, equals the shop09 expected identity); validity is this tool's, PASS, on the panel, for the given
--expected file (a `finals` file, never a smoke file, derived from the verified pins: the pin chain above) and the given
results files; every cell covers the panel once, equals its expected identity and validity's identity_sha256 and
validated blinds; and `obs_version.check_pair(..., cross_trained=...)` admits each pair. Then, for R1 (shop10v + AO minus shop04c + AO), R2 (shop10v + AO minus shop08c + AO) and R3 (the same on arm A):
per copy the means, d +/- 1.96 sd / sqrt(300), better/worse/same and wins; D = the copies-mean per deal with its CI and
half-width h (logs/shop01c_primary.py `ci`); "descriptive; no decision rule; no base gate"; and, for scale only and
inapplicable to this pass (round 11 Q4), the boundary D < h - 0.3 at which a shop09-style rule would have fired. R4:
per cell counts (no CIs): exposure counters, where games end (ante and end phase), shop actions, loophole counts; a
counter absent from any row prints as missing, never as 0. Training curves are the training thread's; the final S1-S3
readout is in the stage-two report (each copy's `stop_sK_final.readout`). Writes command.txt,
inputs.json and readout.txt to --out (a new or empty folder).
"""
from __future__ import annotations

import argparse
import collections
import copy
import hashlib
import json
import math
import re
import shlex
import sys
import zipfile
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import raw_files as rf  # noqa: E402
import obs_version as ov  # noqa: E402
import shop09_check as sc  # noqa: E402  (read-only reuse: ci, canonical forms, identity comparison, row readers)

COPIES = (1, 2, 3)
ARMS = ("A", "AO")
PANEL = range(100_000, 100_300)
NEW_RUNS = ("shop10v", "shop08c")
TRAINED = {"shop10v": "v2", "shop08c": "v1", "shop04c": "v1"}
RUNS = "runs/jackdaw_0.2.3+scoreapi.597d581"                     # reevaluate.SHOP03_RUNS
V2_DIGEST = "7d6e289596972040c4f5ca082a0321488bdee785b700c3f759ca685051e50357"
MODULE_SHA256 = "a64713100c134368ddf360bf8a3bb3ddb236151253da72703b782fe4e5b26061"   # the shop10 module (build row)
LANE_STEPS, ROLLOUT, N_STEPS, N_ENVS = 1_000_000, 2_560, 512, 5
MILESTONE = 50_000
GATE_OFFSETS = (250_000, 500_000, 750_000)
LR, ENT = 1e-4, 0.01
SCALE = -0.3                                                     # shop09's rule threshold, printed for scale only

NOTES = ROOT / "notes" / "decisions" / "rust_port"
DEFAULT_PINS = NOTES / "shop10" / "pins"
DEFAULT_DATA = ROOT / "data" / "jackdaw_0.2.3"
START_MODELS = NOTES / "shop05" / "start_models.sha256"
FINALS_SHOP08C = NOTES / "shop08" / "results" / "training" / "finals_shop08c.sha256"
RECIPE_REF = NOTES / "shop08" / "results" / "training" / "manifest_shop08c_s1.json"
SHOP09_EXPECTED = NOTES / "shop09" / "expected_identities.json"
SHOP09_EXPECTED_SHA256 = "aa597138825dd71a6955d978fa7795779ed6028a9063f4c97cf53b48203ad333"

SHOP08C_FILE, TEMPLATES_FILE, DIGEST_FILE, REFERENCE_FILE, PINS_LIST = (
    "shop08c_expected.json", "shop10v_templates.json", "v2_digest.txt", "shop09_reference_manifest.json", "pins.sha256")
SHOP08C_TOOL, TEMPLATES_TOOL, REFERENCE_TOOL = "shop10_check pins shop08c", "shop10_check pins templates", "shop10_check reference"
FINALS_TOOL, SMOKE_TOOL, VALIDITY_TOOL = "shop10_check finals", "shop10_check expect-smoke", "shop10_check validity"

Refused = sc.Refused
rel, resolve, sha256_file, canonical = sc.rel, sc.resolve, sc.sha256_file, sc.canonical


# ------------------------------------------------------------------------------------------------ names
def agent(run: str, k: int) -> str:
    return f"{run}_s{k}+ov2"


def cell(run: str, k: int, arm: str) -> str:
    return sc.cell_name(agent(run, k), arm)


def cells_of(run: str) -> list[str]:
    return [cell(run, k, arm) for k in COPIES for arm in ARMS]


def new_cells() -> list[str]:
    return [c for run in NEW_RUNS for c in cells_of(run)]


def parse_cell(name: str) -> tuple[str, int, str]:
    """(run, K, arm) of a cell name of the three runs; ValueError otherwise."""
    for run in (*NEW_RUNS, "shop04c"):
        for k in COPIES:
            for arm in ARMS:
                if name == cell(run, k, arm):
                    return run, k, arm
    raise ValueError(f"{name}: not a shop10 cell")


def model_path(run: str, k: int) -> str:
    return f"{RUNS}/{run}_s{k}/final.zip"


#: R1-R3 (plan section 3): (label, arm, v1-trained comparator run); the v2-trained side is always shop10v
CONTRASTS = (("R1", "AO", "shop04c"), ("R2", "AO", "shop08c"), ("R3 (R1 on arm A)", "A", "shop04c"),
             ("R3 (R2 on arm A)", "A", "shop08c"))
CONTRAST_TEXT = {"R1": "the deployed system against its v2 starting point (extra training mixed with adaptation to v2)",
                 "R2": "at equal budget (still includes every v2 change in F6 and the build/runtime differences)",
                 "R3 (R1 on arm A)": "R1 without AO (the policy alone)", "R3 (R2 on arm A)": "R2 without AO (the policy alone)"}


def allow_list() -> frozenset:
    """The frozen R1-R3 pairs (v2-trained name, v1-trained name)."""
    return frozenset((cell("shop10v", k, arm), cell(base, k, arm)) for _, arm, base in CONTRASTS for k in COPIES)


def ident_wo_model(ident) -> dict:
    return {k: v for k, v in (ident or {}).items() if k != "model_sha256"}


def text_json(doc) -> str:
    """Canonical file form (sorted keys, indent 1, trailing LF), as shop09's pins."""
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


# ------------------------------------------------------------------------------------------------ provenance
def provenance_failures(name: str, arm: str, ident, trained: str) -> list[str]:
    """The v2 provenance checks of one cell's identity (shop09_check.provenance_failures with the trained version a
    parameter and the frozen digest)."""
    ident = ident if isinstance(ident, dict) else {}
    f = ov.obs_fields(ident)
    bad = []
    missing = [k for k in ov.V2_FIELDS if not f.get(k)]
    if missing:
        bad.append(f"{name}: provenance lacks the v2 fields {missing}")
    if f.get(ov.EVAL) is not None and f.get(ov.EVAL) != "v2":
        bad.append(f"{name}: {ov.EVAL} {f.get(ov.EVAL)!r}, expected 'v2'")
    if f.get(ov.TRAINED) is not None and f.get(ov.TRAINED) != trained:
        bad.append(f"{name}: {ov.TRAINED} {f.get(ov.TRAINED)!r}, expected {trained!r}")
    if f.get(ov.DIGEST) and f.get(ov.DIGEST) != V2_DIGEST:
        bad.append(f"{name}: {ov.DIGEST} {str(f.get(ov.DIGEST))[:16]} is not the frozen {V2_DIGEST[:16]}")
    try:
        ov.name_matches_provenance(name, ident)
    except ov.ObsVersionError as e:
        bad.append(str(e))
    if not ident.get("model_sha256"):
        bad.append(f"{name}: identity has no model_sha256")
    if ("ao" in ident) != (arm == "AO"):
        bad.append(f"{name}: identity {'lacks' if arm == 'AO' else 'carries'} AO's config")
    flags = ident.get("flags")
    flag_v = flags.get("obs_version") if isinstance(flags, dict) else None
    if flag_v != f.get(ov.EVAL):
        bad.append(f"{name}: flags.obs_version {flag_v!r} differs from {ov.EVAL} {f.get(ov.EVAL)!r}")
    return bad


def coverage(name: str, seeds: list[int], deals: range) -> list[str]:
    """Reasons the seeds are not exactly `deals` once each (shop09_check.coverage with the range a parameter)."""
    if not seeds:
        return [f"{name}: no rows (missing)"]
    c = collections.Counter(seeds)
    dup = sorted(s for s, n in c.items() if n > 1)
    miss = sorted(set(deals) - set(c))
    extra = sorted(set(c) - set(deals))
    out = []
    if dup:
        out.append(f"{name}: duplicate deals {dup[:5]}")
    if miss:
        out.append(f"{name}: missing deals ({len(miss)}) {miss[:5]}")
    if extra:
        out.append(f"{name}: extra deals outside {deals.start}..{deals.stop - 1} {extra[:5]}")
    return out


# ------------------------------------------------------------------------------------------------ pin files
def load_doc(path: Path, tool) -> tuple[dict, str]:
    """(document, file sha256) of a JSON pin file whose `tool` is `tool` (or one of a tuple); Refused otherwise."""
    path = Path(path)
    if not path.exists():
        raise Refused(f"{rel(path)}: not found")
    raw = path.read_bytes()
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise Refused(f"{rel(path)}: not JSON ({e})") from None
    tools = tool if isinstance(tool, tuple) else (tool,)
    if not isinstance(doc, dict) or doc.get("tool") not in tools:
        raise Refused(f"{rel(path)}: not a {' / '.join(tools)} file")
    return doc, hashlib.sha256(raw).hexdigest()


def check_cells(path: Path, cells, names: list[str], template: bool = False) -> list[str]:
    """Reasons a pin file's cells are not exactly `names`, each a valid v2 identity of its run (templates: model null)."""
    if not isinstance(cells, dict):
        return [f"{rel(path)}: no cells"]
    bad = [f"{rel(path)}: no cell {n}" for n in names if n not in cells]
    bad += [f"{rel(path)}: unexpected cell {n}" for n in sorted(set(cells) - set(names))]
    for n in names:
        if n not in cells:
            continue
        c = cells[n]
        if not isinstance(c, dict):
            bad.append(f"{rel(path)}: cell {n} is not an identity object")
            continue
        run, _, arm = parse_cell(n)
        if template:
            if c.get("model_sha256") is not None:
                bad.append(f"{rel(path)}: template {n} carries a model hash")
            c = {**c, "model_sha256": "template"}
        bad += [f"{rel(path)}: {r}" for r in provenance_failures(n, arm, c, TRAINED[run])]
    return bad


def load_cells(path: Path, tool, names: list[str], template: bool = False) -> tuple[dict, str, str]:
    """(cells, sha256, tool) of a pin file holding exactly `names`; Refused on any problem."""
    doc, sha = load_doc(path, tool)
    bad = check_cells(path, doc.get("cells"), names, template)
    if bad:
        raise Refused(bad)
    return doc["cells"], sha, doc["tool"]


def template_of(shop08c_ident: dict) -> dict:
    """The shop10v template derived from the shop08c identity of the same copy and arm (see the module docstring)."""
    t = copy.deepcopy(shop08c_ident)
    t["model_sha256"] = None
    t[ov.OBS_KEY][ov.TRAINED] = "v2"
    return t


def templates_from(shop08c_cells: dict) -> dict:
    return {cell("shop10v", k, arm): template_of(shop08c_cells[cell("shop08c", k, arm)]) for k in COPIES for arm in ARMS}


# ------------------------------------------------------------------------------------------------ reference manifest
def ref_folder(k: int, arm: str) -> str:
    """The recorded shop_baseline folder of a shop09 cell (record(): `<agent>+ownshop` for A)."""
    return f"{agent('shop04c', k)}+ownshop" if arm == "A" else cell("shop04c", k, arm)


def build_reference(data: Path) -> dict:
    """The immutable reference manifest of the six recorded shop09 cells; Refused on any problem."""
    data, shop09_expected, expected_sha = Path(data), SHOP09_EXPECTED, SHOP09_EXPECTED_SHA256
    bad = []
    if not shop09_expected.exists():
        raise Refused(f"{rel(shop09_expected)}: not found")
    esha = sha256_file(shop09_expected)
    if esha != expected_sha:
        raise Refused(f"{rel(shop09_expected)}: sha256 {esha[:16]} is not the frozen shop09 pin {expected_sha[:16]}")
    exp = json.loads(shop09_expected.read_text())["cells"]
    per_seed = data / "per_seed.csv"
    if not per_seed.exists():
        raise Refused(f"{rel(per_seed)}: not found")
    rows = sc.read_greedy(per_seed)
    out = {}
    for k in COPIES:
        for arm in ARMS:
            name = cell("shop04c", k, arm)
            pairs = rows.get(name, [])
            fdir = data / "shop_baseline" / ref_folder(k, arm)
            ident_p, runs_p = fdir / "identity.json", fdir / "runs.csv"
            b = coverage(name, [s for s, _ in pairs], PANEL) + [f"{rel(p)}: not found" for p in (ident_p, runs_p)
                                                                if not rf.exists(p)]
            if b:
                bad += b
                continue
            if not sc.same_pairs(sc.read_runs(runs_p), pairs):
                bad.append(f"{rel(runs_p)}: (seed, blinds) pairs differ from the per_seed rows {name}")
            ident = sc.strip_record_keys(json.loads(ident_p.read_text()))
            bad += sc.identity_mismatch(f"{name} (recorded identity.json)", ident, exp.get(name))
            bad += provenance_failures(name, arm, ident, "v1")
            out[name] = {"copy": k, "arm": arm, "rows_source": rel(per_seed),
                         "rows_sha256": hashlib.sha256(sc.canonical_rows(pairs)).hexdigest(), "n_deals": len(pairs),
                         "deals": [min(s for s, _ in pairs), max(s for s, _ in pairs)], "folder": rel(fdir),
                         "identity_sha256": sha256_file(ident_p), "identity_canonical_sha256": ov.canonical_sha256(ident),
                         "runs_sha256": rf.content_sha256(runs_p), "model_sha256": ident.get("model_sha256")}
    if bad:
        raise Refused(bad)
    return {"tool": REFERENCE_TOOL, "format": 1, "shop09_expected": {"path": rel(shop09_expected), "sha256": esha},
            "panel": {"first": PANEL.start, "last": PANEL.stop - 1, "n": len(PANEL)},
            "row_hash_form": "seed,blinds lines sorted by integer seed, LF, CR stripped, trailing LF", "cells": out}


def verify_reference(path: Path, data: Path) -> tuple[dict | None, list[str]]:
    try:
        m, _ = load_doc(path, REFERENCE_TOOL)
    except Refused as e:
        return None, e.reasons
    try:
        fresh = build_reference(data)
    except Refused as e:
        return m, [f"recomputation refused: {r}" for r in e.reasons]
    return m, sc.diff(m, fresh)


# ------------------------------------------------------------------------------------------------ stage one
def read_sha_list(path: Path) -> dict[str, str]:
    return sc.read_start_models(path)


def build_stage_one(identity_fn, digest: str, data: Path) -> dict[str, dict | str]:
    """{file name: document or text} of the stage-one pins; Refused on any problem. `identity_fn(agent, arm)` is
    `rust_shop_panel.identity` of the registry row (injected so tests run without the engine)."""
    bad = []
    if digest != V2_DIGEST:
        bad.append(f"public_view.digest() {digest[:16]} is not the frozen v2 digest {V2_DIGEST[:16]}")
    finals = read_sha_list(FINALS_SHOP08C)
    shop08c = {}
    for k in COPIES:
        for arm in ARMS:
            name = cell("shop08c", k, arm)
            ident = json.loads(json.dumps(identity_fn(agent("shop08c", k), arm)))
            want = finals.get(model_path("shop08c", k))
            if ident.get("model_sha256") != want:
                bad.append(f"{name}: model sha256 {str(ident.get('model_sha256'))[:16]} is not "
                           f"{rel(FINALS_SHOP08C)}'s {str(want)[:16]}")
            bad += provenance_failures(name, arm, ident, "v1")
            shop08c[name] = ident
    try:
        ref = build_reference(data)
    except Refused as e:
        bad += e.reasons
        ref = None
    if bad:
        raise Refused(bad)
    return {SHOP08C_FILE: {"tool": SHOP08C_TOOL, "cells": shop08c, "finals": rel(FINALS_SHOP08C)},
            TEMPLATES_FILE: {"tool": TEMPLATES_TOOL, "cells": templates_from(shop08c), "derived_from": SHOP08C_FILE,
                             "rule": "the shop08c identity of the same copy and arm, model_sha256 null, "
                                     "trained_obs_version v2"},
            DIGEST_FILE: digest + "\n", REFERENCE_FILE: ref}


def write_stage_one(files: dict, out: Path, overwrite: bool) -> list[str]:
    taken = [n for n in [*files, PINS_LIST] if (out / n).exists()]
    if taken and not overwrite:
        raise Refused(f"{rel(out)}: {taken} exist (pins are not overwritten without --overwrite)")
    out.mkdir(parents=True, exist_ok=True)
    lines = []
    for n, doc in files.items():
        (out / n).write_text(doc if isinstance(doc, str) else text_json(doc))
        lines.append(f"{sha256_file(out / n)}  {n}")
    (out / PINS_LIST).write_text("\n".join(lines) + "\n")
    return lines


def default_identity_fn(a: str, arm: str) -> dict:
    import rust_shop_panel as rsp                      # only here: other subcommands must not need the engine
    path, flags = rsp.agent_row(a)
    return rsp.identity(path, dict(flags), arm)


def default_digest() -> str:
    import public_view as pv
    return pv.digest()


def cmd_pins(a) -> int:
    out = resolve(a.out_dir)
    try:
        files = build_stage_one(default_identity_fn, default_digest(), resolve(a.data))
        lines = write_stage_one(files, out, a.overwrite)
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\npins: not written")
        return 1
    print("\n".join(lines))
    print(f"stage-one pins written: {rel(out)} (pins.sha256 {sha256_file(out / PINS_LIST)})")
    return 0


def verify_pins(pins: Path, data: Path) -> list[str]:
    bad = []
    listed = read_sha_list(pins / PINS_LIST) if (pins / PINS_LIST).exists() else {}
    if not listed:
        bad.append(f"{rel(pins / PINS_LIST)}: not found or empty")
    for n in (SHOP08C_FILE, TEMPLATES_FILE, DIGEST_FILE, REFERENCE_FILE):
        p = pins / n
        if not p.exists():
            bad.append(f"{rel(p)}: not found")
        elif listed and listed.get(n) != sha256_file(p):
            bad.append(f"{rel(p)}: sha256 differs from {PINS_LIST}")
    if bad:
        return bad
    if (pins / DIGEST_FILE).read_text().strip() != V2_DIGEST:
        bad.append(f"{DIGEST_FILE}: not the frozen v2 digest")
    try:
        s8, _, _ = load_cells(pins / SHOP08C_FILE, SHOP08C_TOOL, cells_of("shop08c"))
        tm, _, _ = load_cells(pins / TEMPLATES_FILE, TEMPLATES_TOOL, cells_of("shop10v"), template=True)
        if canonical(tm) != canonical(templates_from(s8)):
            bad.append(f"{TEMPLATES_FILE}: templates are not the derivation from {SHOP08C_FILE}")
        finals = read_sha_list(FINALS_SHOP08C)
        bad += [f"{n}: model sha256 differs from {rel(FINALS_SHOP08C)}" for n in cells_of("shop08c")
                if s8[n]["model_sha256"] != finals.get(model_path("shop08c", parse_cell(n)[1]))]
    except Refused as e:
        bad += e.reasons
    _, b = verify_reference(pins / REFERENCE_FILE, data)
    return bad + [f"{REFERENCE_FILE}: {x}" for x in b]


def cmd_verify_pins(a) -> int:
    bad = verify_pins(resolve(a.pins_dir), resolve(a.data))
    if bad:
        print("\n".join(f"MISMATCH {b}" for b in bad) + f"\nverify-pins: REFUSED ({len(bad)})")
        return 1
    print(f"verify-pins: OK ({rel(resolve(a.pins_dir) / PINS_LIST)}, sha256 {sha256_file(resolve(a.pins_dir) / PINS_LIST)})")
    return 0


def require_pins(pins: Path, data: Path) -> dict[str, str]:
    """The stage-one pin verification every later step runs first (Spec 1 of review-diff r1): `verify_pins`, refused on
    any difference. Returns pins.sha256's listing (file name: sha256) plus pins.sha256's own sha256 under PINS_LIST."""
    bad = verify_pins(pins, data)
    if bad:
        raise Refused([f"stage-one pins: {b}" for b in bad])
    return {**read_sha_list(pins / PINS_LIST), PINS_LIST: sha256_file(pins / PINS_LIST)}


def load_pinned(pins: Path, listed: dict[str, str], name: str, tool: str, names: list[str],
                template: bool = False) -> tuple[dict, str]:
    """(cells, sha256) of a verified stage-one pin file, refused unless its bytes still have pins.sha256's hash."""
    cells, sha, _ = load_cells(pins / name, tool, names, template)
    if sha != listed.get(name):
        raise Refused(f"{rel(pins / name)}: sha256 {sha[:16]} is not {PINS_LIST}'s {str(listed.get(name))[:16]}")
    return cells, sha


def chain_expected(doc: dict, pins: Path, listed: dict[str, str]) -> tuple[dict, list[str]]:
    """(the 12 expected identities derived from the verified stage-one pins and the final.zip hashes a finals file
    records, reasons the file is not that derivation). The finals file must record the verified hashes of the shop08c
    file, the templates file and pins.sha256, and its cells must equal the derivation (canonical JSON)."""
    bad = []
    recorded = doc.get("pins") if isinstance(doc.get("pins"), dict) else {}
    for n in (SHOP08C_FILE, TEMPLATES_FILE, PINS_LIST):
        if recorded.get(n) != listed.get(n):
            bad.append(f"the expected file records {n} sha256 {str(recorded.get(n))[:16]}, not the verified "
                       f"{str(listed.get(n))[:16]} (not derived from these stage-one pins)")
    s8, _ = load_pinned(pins, listed, SHOP08C_FILE, SHOP08C_TOOL, cells_of("shop08c"))
    tm, _ = load_pinned(pins, listed, TEMPLATES_FILE, TEMPLATES_TOOL, cells_of("shop10v"), template=True)
    finals = doc.get("finals") if isinstance(doc.get("finals"), dict) else {}
    derived = dict(s8)
    for k in COPIES:
        h = finals.get(model_path("shop10v", k))
        if not (isinstance(h, str) and re.fullmatch(r"[0-9a-f]{64}", h)):
            bad.append(f"the expected file records no final.zip sha256 for {model_path('shop10v', k)}")
        for arm in ARMS:
            derived[cell("shop10v", k, arm)] = {**tm[cell("shop10v", k, arm)], "model_sha256": h}
    cells = doc.get("cells") if isinstance(doc.get("cells"), dict) else {}
    bad += [f"the expected cell {n} is not the derivation from the verified stage-one pins and the recorded final.zip "
            "hashes" for n in new_cells() if canonical(cells.get(n)) != canonical(derived[n])]
    return derived, bad


def freeze_check(identity_fn, data: Path) -> tuple[list[str], list[str]]:
    """(report lines, mismatches) of the shop09 freeze check: the six identities regenerated now against the recorded
    identity.json (minus model and thresholds) and the shop09 expected file."""
    exp = json.loads(SHOP09_EXPECTED.read_text())["cells"]
    lines, bad = [f"shop09 expected file {rel(SHOP09_EXPECTED)} sha256 {sha256_file(SHOP09_EXPECTED)}"], []
    for k in COPIES:
        for arm in ARMS:
            name = cell("shop04c", k, arm)
            got = json.loads(json.dumps(identity_fn(agent("shop04c", k), arm)))
            p = Path(data) / "shop_baseline" / ref_folder(k, arm) / "identity.json"
            rec = sc.strip_record_keys(json.loads(p.read_text()))
            d1, d2 = sc.differing_keys(got, rec), sc.differing_keys(got, exp.get(name))
            lines.append(f"{name}: regenerated vs recorded {'EQUAL' if not d1 else f'DIFFER {d1}'}; vs shop09 expected "
                         f"{'EQUAL' if not d2 else f'DIFFER {d2}'}; identity {sc.identity_sha256(got)[:16]}")
            bad += [f"{name}: {k_} regenerated {canonical(got.get(k_))[:200]} recorded {canonical(rec.get(k_))[:200]}"
                    for k_ in d1]
            if d2:
                bad.append(f"{name}: differs from the shop09 expected cell in {d2}")
    lines.append("freeze check: " + ("ALL SIX EQUAL" if not bad else f"{len(bad)} MISMATCHES (diagnose first; plan 3)"))
    return lines, bad


def cmd_freeze_check(a) -> int:
    lines, bad = freeze_check(default_identity_fn, resolve(a.data))
    print("\n".join(lines + [f"MISMATCH {b}" for b in bad]))
    return 1 if bad else 0


# ------------------------------------------------------------------------------------------------ stage two
def zip_data(path: Path) -> dict:
    """The SB3 zip's `data` member (plain JSON for the counters and rollout size); no torch."""
    with zipfile.ZipFile(path) as z:
        return json.loads(z.read("data"))


def recipe_args(k: int, start_path: str, target: int) -> dict:
    """The frozen args of copy K: shop08c's recipe (manifest_shop08c_s1.json args) with this copy's run name, seed, start
    zip and target, plus obs_version v2 (plan section 2: the recipe is shop08c's with --obs-version v2 and nothing else)."""
    a = dict(json.loads(RECIPE_REF.read_text())["args"])
    a.update(run_name=f"shop10v_s{k}", seed=k, init_from=start_path, timesteps=target, obs_version="v2", resume=None)
    return a


def expected_final(start: int, c: int | None) -> int:
    """The frozen final-counter rule: START + B x ceil(1,000,000 / B) without a recovery (START + 1,000,960); from a
    recovery at checkpoint counter C <= T, C + B x ceil((T - C) / B)."""
    t = start + LANE_STEPS
    c = start if c is None else c
    return c + ROLLOUT * math.ceil((t - c) / ROLLOUT)


def dict_diff(got, want, label: str) -> list[str]:
    if not isinstance(got, dict):
        return [f"{label}: missing or not an object"]
    absent = object()
    keys = sorted(k for k in set(got) | set(want) if got.get(k, absent) != want.get(k, absent))
    return [f"{label}.{k}: {got.get(k, '<absent>')!r}, frozen {want.get(k, '<absent>')!r}" for k in keys]


def engine_failures(e, label: str) -> list[str]:
    e = e if isinstance(e, dict) else {}
    want = {"route": "native", "module_sha256": MODULE_SHA256, "obs_version": "v2", "v2_digest": V2_DIGEST,
            "native_dirty": False, "threads": 4}
    return [f"{label}.engine.{k}: {e.get(k, '<absent>')!r}, frozen {v!r}" for k, v in want.items() if e.get(k) != v]


def effective_failures(eff, label: str) -> list[str]:
    eff = eff if isinstance(eff, dict) else {}
    bad = []
    for k, v in (("learning_rate", LR), ("ent_coef", ENT)):
        x = eff.get(k)
        if not isinstance(x, (int, float)) or not math.isclose(float(x), v, rel_tol=1e-12):
            bad.append(f"{label}.effective.{k}: {x!r}, frozen {v}")
    if eff.get("freeze_trunk") is not False:
        bad.append(f"{label}.effective.freeze_trunk: {eff.get('freeze_trunk')!r}, frozen False")
    return bad


def rollout_failures(d: dict, label: str) -> list[str]:
    n, e = d.get("n_steps"), d.get("n_envs")
    if n != N_STEPS or e != N_ENVS or not isinstance(n, int) or not isinstance(e, int) or n * e != ROLLOUT:
        return [f"{label}: loaded rollout n_steps {n!r} x n_envs {e!r} is not the frozen {N_STEPS} x {N_ENVS} = {ROLLOUT}"]
    return []


def parse_attempt(text: str) -> dict:
    """The lane's attempt record (scripts/shop10_mac_lanes.sh: one line `attempt <time> lane_pid P checkpoint PATH
    milestone M num_timesteps C sha256 S target T start START recoveries_before N complete_milestones M1,M2,...`);
    {} when unreadable, so the binding fails: not one line, an odd key/value count, a key given twice (the `attempt`
    key included), or a value that should be an integer and is not."""
    lines = text.strip().splitlines()
    tok = lines[0].split() if len(lines) == 1 else []
    if len(tok) < 2 or tok[0] != "attempt" or len(tok[2:]) % 2:
        return {}
    keys = ["attempt", *tok[2::2]]
    if len(set(keys)) != len(keys):
        return {}
    d = {"attempt": tok[1], **dict(zip(tok[2::2], tok[3::2]))}
    for key in ("milestone", "num_timesteps", "target", "start", "recoveries_before", "lane_pid"):
        if key in d:
            try:
                d[key] = int(d[key])
            except ValueError:
                return {}
    if "complete_milestones" in d:
        try:
            d["complete_milestones"] = [int(x) for x in str(d["complete_milestones"]).split(",") if x]
        except ValueError:
            return {}
    return d


def attempt_failures(runs: Path, name: str, ck: dict, mil: int, start: int, t: int) -> list[str]:
    """The recovery's binding to the lane's records: `<name>.recovery_attempt` (written under the copy lock before the
    resume trainer was spawned, naming the checkpoint the lane's latest_ckpt chose) must name this checkpoint, milestone,
    counter C, sha256, target, START and zero earlier recoveries, and list complete_milestones with this checkpoint
    the highest (required). `<name>.recovery_reconciled` (written after the trainer's load) must name the same checkpoint as
    manifest recovery 0. A recovery the lane did not record (a hand-run trainer) refuses."""
    bad = []
    ap = runs / f"{name}.recovery_attempt"
    at = parse_attempt(ap.read_text()) if ap.exists() else {}
    want = {"checkpoint": ck.get("path"), "milestone": mil, "num_timesteps": ck.get("num_timesteps"),
            "sha256": ck.get("sha256"), "target": t, "start": start, "recoveries_before": 0}
    got = {x: at.get(x) for x in want}
    if got != want:
        bad.append(f"{name}: {ap.name} {got} is not this recovery {want} (a non-latest or substituted checkpoint, or a "
                   "recovery the lane did not record)")
    done = at.get("complete_milestones")
    if not done or max(done) != mil:                                       # required (B open issue 1): the lane's list
        bad.append(f"{name}: {ap.name} lists complete milestones up to {max(done) if done else None}, not the checkpoint's "
                   f"{mil} (not the latest complete milestone, or the list is missing)")
    rp =runs / f"{name}.recovery_reconciled"
    try:
        rc = json.loads(rp.read_text()) if rp.exists() else None
    except json.JSONDecodeError:
        rc = None
    if not isinstance(rc, dict) or rc.get("manifest_recovery_index") != 0 or (rc.get("checkpoint") or {}) != \
            {"path": ck.get("path"), "num_timesteps": ck.get("num_timesteps"), "sha256": ck.get("sha256")}:
        bad.append(f"{name}: {rp.name} missing or not reconciled with manifest recovery 0 ({rc!r})")
    return bad


def final_readout(path: Path, name: str) -> tuple[list[str], dict | None]:
    """(failures, {"exit": N, "readout": the check's JSON}) of the lane's final S1-S3 readout record (plan F3: on the
    final, S1-S3 are a mandatory readout, not a stop). The lane writes the check's output and a last line `exit N`.
    Exit 0 (no rule fired) and exit 3 (a rule fired) are both readouts and both accepted; the value is reported, never
    judged. A missing file, another exit code (a broken check) or no JSON object line is no readout and refuses."""
    if not path.exists():
        return [f"{name}: final S1-S3 readout {path.parent.name}/{path.name} missing (mandatory readout, plan F3)"], None
    lines = [x for x in path.read_text().splitlines() if x.strip()]
    m = re.fullmatch(r"exit ([0-9]+)", lines[-1].strip()) if lines else None
    doc = None
    if len(lines) >= 2:
        try:
            doc = json.loads(lines[-2])
        except json.JSONDecodeError:
            doc = None
    if m is None or int(m[1]) not in (0, 3) or not isinstance(doc, dict):
        return [f"{name}: final S1-S3 readout {path.name} is not a readout (a JSON line, then exit 0 or 3): "
                f"{lines[-3:]!r}"], None
    return [], {"exit": int(m[1]), "readout": doc}


RUNTIME_KEYS = ("engine", "device", "torch_threads", "vec_env", "fast_enum", "torch", "python", "platform", "bell_guard",
                "git_commit", "scripts_dirty", "jackdaw_commit")


def copy_failures(k: int, runs: Path, starts: dict[str, str]) -> tuple[list[str], dict]:
    """(failures, info) of the stage-two check of copy K under `runs` (the run folder's parent)."""
    bad: list[str] = []
    name = f"shop10v_s{k}"
    d, base_rel = runs / name, model_path("shop04c", k)
    base = runs / f"shop04c_s{k}" / "final.zip"
    info: dict = {"copy": k}
    if not base.exists():
        return [f"{name}: start model {base} not found"], info
    if sha256_file(base) != starts.get(base_rel):
        bad.append(f"{name}: start model {base_rel} sha256 is not {rel(START_MODELS)}'s")
    start = int(zip_data(base)["num_timesteps"])
    t = start + LANE_STEPS
    info.update(start=start, target=t)
    mp = d / "manifest.json"
    if not mp.exists():
        return bad + [f"{name}: {mp} not found"], info
    m = json.loads(mp.read_text())
    args = m.get("args") or {}
    bad += dict_diff(args, recipe_args(k, base_rel, t), f"{name} manifest args")
    if (m.get("init_from") or {}) != {"path": base_rel, "sha256": starts.get(base_rel)}:
        bad.append(f"{name}: manifest init_from {m.get('init_from')!r} is not {base_rel} with its pinned sha256")
    bad += engine_failures(m.get("engine"), f"{name} manifest")
    bad += effective_failures(m.get("effective"), f"{name} manifest")
    if m.get("milestone_anchor") != start:
        bad.append(f"{name}: manifest milestone_anchor {m.get('milestone_anchor')!r} is not START {start}")
    # the final model
    fz = d / "final.zip"
    if not fz.exists():
        return bad + [f"{name}: {fz} not found (no checkpoint selection, no substitution: the final is final.zip)"], info
    fd = zip_data(fz)
    bad += rollout_failures(fd, f"{name} final.zip")
    # the recovery history
    recs = m.get("recoveries") or []
    attempts = sorted(p.name for p in runs.glob(f"{name}.recovery_attempt*"))
    info.update(recoveries=len(recs), attempts=attempts)
    c = None
    if len(recs) > 1:
        bad.append(f"{name}: {len(recs)} recoveries in the manifest (at most one is permitted)")
    if len(attempts) > 1 or (attempts and attempts != [f"{name}.recovery_attempt"]):
        bad.append(f"{name}: recovery attempt files {attempts} (at most one, {name}.recovery_attempt)")
    if len(recs) == 0 and attempts:
        bad.append(f"{name}: a recovery attempt file without a manifest recovery entry (an attempt that failed before "
                   "the manifest append uses the allowance; the copy stops)")
    if len(recs) == 1 and not attempts:
        bad.append(f"{name}: a manifest recovery entry without the lane's attempt file")
    if len(recs) == 1:
        r = recs[0]
        ck = r.get("checkpoint") or {}
        c = ck.get("num_timesteps")
        mt = re.fullmatch(rf"{re.escape(RUNS)}/{name}/ckpt/ppo_([0-9]+)_steps\.zip", str(ck.get("path")))
        ra = r.get("args") or {}
        bad += dict_diff({**ra, "resume": None}, {**recipe_args(k, base_rel, t), "init_from": None},
                         f"{name} recovery args")
        if ra.get("resume") != ck.get("path"):
            bad.append(f"{name}: recovery args.resume {ra.get('resume')!r} is not its checkpoint {ck.get('path')!r}")
        bad += [f"{name}: recovery {k_} {r.get(k_)!r} differs from the launch's {m.get(k_)!r}" for k_ in RUNTIME_KEYS
                if canonical(r.get(k_)) != canonical(m.get(k_))]
        bad += engine_failures(r.get("engine"), f"{name} recovery")
        bad += effective_failures(r.get("effective"), f"{name} recovery")
        if not isinstance(c, int) or mt is None:
            bad.append(f"{name}: recovery checkpoint {ck!r} is not a milestone checkpoint of this run")
        else:
            mil = int(mt[1])
            info.update(recovery_checkpoint=ck.get("path"), recovery_c=c, recovery_milestone=mil)
            if mil <= start or (mil - start) % MILESTONE:
                bad.append(f"{name}: recovery checkpoint milestone {mil} is not START + j x {MILESTONE}")
            if not mil <= c <= t:
                bad.append(f"{name}: recovery checkpoint counter C {c} is not within [{mil}, T {t}]")
            zp = runs / name / "ckpt" / f"ppo_{mil}_steps.zip"
            sp = runs / name / "ckpt" / f"ppo_{mil}_steps.json"
            if not zp.exists() or not sp.exists():
                bad.append(f"{name}: recovery checkpoint {zp.name} or its sidecar is missing")
            else:
                if sha256_file(zp) != ck.get("sha256"):
                    bad.append(f"{name}: recovery checkpoint {zp.name} sha256 differs from the manifest's (substituted)")
                zd = zip_data(zp)
                if zd.get("num_timesteps") != c:
                    bad.append(f"{name}: recovery checkpoint zip counter {zd.get('num_timesteps')} is not C {c}")
                bad += rollout_failures(zd, f"{name} recovery checkpoint")
                sd = json.loads(sp.read_text())
                if (sd.get("milestone"), sd.get("num_timesteps"), sd.get("anchor")) != (mil, c, start):
                    bad.append(f"{name}: sidecar {sp.name} (milestone, counter, anchor) "
                               f"{(sd.get('milestone'), sd.get('num_timesteps'), sd.get('anchor'))} is not {(mil, c, start)}")
            bad += attempt_failures(runs, name, ck, mil, start, t)
    want = expected_final(start, c if isinstance(c, int) else None)
    info.update(final_counter=fd.get("num_timesteps"), expected_final=want)
    if fd.get("num_timesteps") != want:
        bad.append(f"{name}: final counter {fd.get('num_timesteps')} is not the frozen rule's {want} "
                   f"({'no recovery' if c is None else f'recovery from C {c}'})")
    # the gates
    g = runs / f"{name}.gates"
    need = [f"{chk}_s{k}_{start + o}.pass" for o in GATE_OFFSETS for chk in ("untrunk", "health", "stop")]
    need += [f"untrunk_s{k}_final.pass", "lane_done"]
    bad += [f"{name}: gate record {g.name}/{n} missing" for n in need if not (g / n).exists()]
    readout_bad, info["final_stop_readout"] = final_readout(g / f"stop_s{k}_final.readout", name)
    bad += readout_bad
    for pat in ("shop10v_gate_*.fired", "shop10v_gate_*.waived", f"{name}_stopped_*"):
        bad += [f"{name}: {p.name} present (a fired, waived or stopped gate)" for p in sorted(runs.glob(pat))]
    # the registry and the manifest version (the panel identity's own check)
    import reevaluate
    if reevaluate.TRAINED_OBS_VERSION.get(model_path("shop10v", k)) != "v2":
        bad.append(f"{name}: the registry does not list {model_path('shop10v', k)} as trained on v2")
    info["final_sha256"] = sha256_file(fz)
    return bad, info


def stage_two(runs: Path, pins: Path, data: Path) -> tuple[dict, list[str]]:
    """(the 12-cell expected document, report lines); Refused on any failure. The stage-one pins verify first."""
    listed = require_pins(pins, data)
    starts = read_sha_list(START_MODELS)
    s8, s8sha = load_pinned(pins, listed, SHOP08C_FILE, SHOP08C_TOOL, cells_of("shop08c"))
    tm, tmsha = load_pinned(pins, listed, TEMPLATES_FILE, TEMPLATES_TOOL, cells_of("shop10v"), template=True)
    bad, lines, finals = [], [f"stage-one pins verified: {rel(pins / PINS_LIST)} sha256 {listed[PINS_LIST]}"], {}
    for k in COPIES:
        b, info = copy_failures(k, runs, starts)
        bad += b
        lines.append(f"shop10v_s{k}: {'OK' if not b else f'{len(b)} FAILURES'}; " + json.dumps(info, sort_keys=True))
        fr = info.get("final_stop_readout")
        if fr is not None:
            lines.append(f"shop10v_s{k} final S1-S3 readout (a readout, not a gate): exit {fr['exit']}, "
                         + json.dumps(fr["readout"], sort_keys=True))
        if not b:
            finals[k] = info["final_sha256"]
    if bad:
        raise Refused(bad)
    cells = dict(s8)
    for n, tmpl in tm.items():
        cells[n] = {**tmpl, "model_sha256": finals[parse_cell(n)[1]]}
    doc = {"tool": FINALS_TOOL, "cells": cells, "finals": {model_path("shop10v", k): finals[k] for k in COPIES},
           "pins": {SHOP08C_FILE: s8sha, TEMPLATES_FILE: tmsha, PINS_LIST: listed[PINS_LIST]}}
    lines += [f"{finals[k]}  {model_path('shop10v', k)}" for k in COPIES]
    return doc, lines


def cmd_finals(a) -> int:
    out, rep = resolve(a.out), resolve(a.report)
    if out.exists() or rep.exists():
        print(f"REFUSED {rel(out)} or {rel(rep)} exists (stage-two pins are not overwritten)")
        return 1
    try:
        doc, lines = stage_two(resolve(a.runs), resolve(a.pins_dir), resolve(a.data))
    except (Refused, OSError, ValueError, LookupError, TypeError, zipfile.BadZipFile) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nfinals: REFUSED, nothing written")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text_json(doc))
    rep.parent.mkdir(parents=True, exist_ok=True)
    text = "\n".join(lines + [f"stage-two expected identities: {rel(out)} sha256 {sha256_file(out)}"]) + "\n"
    rep.write_text(text)
    print(text, end="")
    return 0


def cmd_expect_smoke(a) -> int:
    pins = resolve(a.pins_dir)
    try:
        listed = require_pins(pins, resolve(a.data))
        tm, _ = load_pinned(pins, listed, TEMPLATES_FILE, TEMPLATES_TOOL, cells_of("shop10v"), template=True)
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons))
        return 1
    cells, bad = {}, []
    for n in new_cells():
        run, k, arm = parse_cell(n)
        cells[n] = json.loads(json.dumps(default_identity_fn(agent(run, k), arm)))
        bad += provenance_failures(n, arm, cells[n], TRAINED[run])
        if run == "shop10v":
            bad += [f"{n}: smoke identity differs from its template (but for the model hash) in {x}"
                    for x in [sc.differing_keys(ident_wo_model(cells[n]), ident_wo_model(tm[n]))] if x]
    out = resolve(a.out)
    for n in new_cells():
        print(f"{n}: model {str(cells[n].get('model_sha256'))[:16]}, obs {ov.versions(cells[n])}, identity "
              f"{sc.identity_sha256(cells[n])[:16]}")
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nexpect-smoke: not written")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text_json({"tool": SMOKE_TOOL, "cells": cells}))
    print(f"smoke expected identities written: {rel(out)} (sha256 {sha256_file(out)}); every shop10v smoke identity "
          f"equals its template but for the model hash")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def structure(jobs: list[dict]) -> tuple[dict[str, dict], list[str]]:
    """{cell name: job} when the jobs are exactly one per (agent, arm) of the 12 cells; else ({}, reasons)."""
    want = {(agent(run, k), arm) for run in NEW_RUNS for k in COPIES for arm in ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    if dup := sorted(x for x, n in got.items() if n > 1):
        bad.append(f"duplicate jobs: {dup}")
    if extra := sorted(x for x in got if x not in want):
        bad.append(f"unexpected jobs (only shop10v_s1-3+ov2 and shop08c_s1-3+ov2, arms A and AO): {extra}")
    if missing := sorted(x for x in want if x not in got):
        bad.append(f"missing jobs (a copy or cell not evaluated): {missing}")
    if bad:
        return {}, bad
    return {sc.cell_name(j["agent"], j["arm"]): j for j in jobs}, []


def load_expected(path: Path, tools=(FINALS_TOOL, SMOKE_TOOL)) -> tuple[dict, str]:
    """(document, file sha256) of an expected file holding exactly the 12 cells, each a valid v2 identity; Refused
    otherwise."""
    doc, sha = load_doc(path, tools)
    bad = check_cells(path, doc.get("cells"), new_cells())
    if bad:
        raise Refused(bad)
    return doc, sha


def cell_failures(name: str, job: dict, deals: range, expected: dict, templates: dict) -> list[str]:
    import shop07_check as s7                       # shop07 plan section 5 checks, name-agnostic, the range a parameter
    run, _, arm = parse_cell(name)
    try:
        bad = s7.validity(job, deals)
    except (KeyError, TypeError, ValueError) as e:
        bad = [f"{name}: malformed job, a field shop07_check.validity reads is missing or wrong ({e!r})"]
    ident = job.get("identity")
    bad += provenance_failures(name, arm, ident, TRAINED[run]) + sc.identity_mismatch(name, ident, expected[name])
    if run == "shop10v":
        diff = sc.differing_keys(ident_wo_model(ident), ident_wo_model(templates[name]))
        if diff:
            bad.append(f"{name}: identity differs from its stage-one template (but for the model hash) in {diff}")
    return bad


def cmd_validity(a) -> int:
    jobs, files = sc.load_results(a.results)
    deals = range(a.seed_offset, a.seed_offset + a.seeds)
    epath, pins = resolve(a.expected), resolve(a.pins_dir)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [deals.start, deals.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None, "tool": None},
           "cells": {}, "status": "INVALID RUN"}
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        listed = require_pins(pins, resolve(a.data))
        edoc, _ = load_expected(epath)
        expected, tool = edoc["cells"], edoc["tool"]
        out["expected"]["tool"] = tool
        templates, _ = load_pinned(pins, listed, TEMPLATES_FILE, TEMPLATES_TOOL, cells_of("shop10v"), template=True)
    except Refused as e:                              # fail closed: a non-PASS JSON replaces any earlier one
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p.write_text(text_json(out))
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (unverified pins, or no usable --expected or "
              "templates; nothing checked)")
        return 1
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for run in NEW_RUNS if cells else ():
        for k in COPIES:
            shas = {(cells[cell(run, k, arm)].get("identity") or {}).get("model_sha256") for arm in ARMS}
            if len(shas) != 1:
                bad.append(f"{run}_s{k}: the A and AO cells were played by different model files")
                out["structure_failures"].append(bad[-1])
            for arm in ARMS:
                n = cell(run, k, arm)
                job = cells[n]
                b = cell_failures(n, job, deals, expected, templates)
                rows = job.get("rows", [])
                ev, tv = ov.versions(job.get("identity"))
                out["cells"][n] = {"run": run, "copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                                   "games": len(rows), "model_sha256": (job.get("identity") or {}).get("model_sha256"),
                                   "eval_obs_version": ev, "trained_obs_version": tv,
                                   "identity_sha256": sc.identity_sha256(job.get("identity")),
                                   "blinds": {str(int(r["seed"])): r["blinds"] for r in rows}}
                lines.append(f"{n}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked_taken "
                             f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends "
                             f"{sum(int(r.get('dead_end', 0)) for r in rows)}, truncated "
                             f"{sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}; obs {ev}/{tv}")
                bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    p.write_text(text_json(out))
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity ({tool}, deals {deals.start}..{deals.stop - 1}): "
                 f"{'PASS' if not bad else 'FAIL (INVALID RUN: stop, keep every file; a rerun needs a reviewed amendment)'}")
    print("\n".join(lines))
    return 0 if not bad else 1


def load_validity(path: Path, inputs: dict, panel: bool) -> dict:
    """A PASS validity JSON of this tool (on the panel when `panel`); Refused otherwise."""
    if not path.exists():
        raise Refused(f"--validity {rel(path)}: not found")
    inputs[rel(path)] = sha256_file(path)
    V = json.loads(path.read_text())
    bad = []
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    if panel and V.get("seeds") != [PANEL.start, PANEL.stop]:
        bad.append(f"validity was not run on the panel (deals {V.get('seeds')}, expected {PANEL.start}..{PANEL.stop - 1}); "
                   "the readout pairs only the 300 panel deals")
    if V.get("status") != "PASS":
        bad += [f"INVALID {x}" for x in V.get("structure_failures", [])]
        bad += [f"INVALID cell {n}: {c['failures'][:1]}" for n, c in sorted(V.get("cells", {}).items()) if not c.get("valid")]
        bad.append("validity status is not PASS (an invalid or incomplete cell stops the copy; keep every file)")
    for n in new_cells():
        c = V.get("cells", {}).get(n)
        if c is None:
            bad.append(f"validity JSON has no cell {n}")
        elif c.get("valid") and not c.get("identity_sha256"):
            bad.append(f"validity JSON cell {n} has no identity_sha256")
    e = V.get("expected")
    if not isinstance(e, dict) or not e.get("sha256"):
        bad.append("validity JSON records no --expected sha256")
    if bad:
        raise Refused(bad)
    return V


# ------------------------------------------------------------------------------------------------ record
def record_guard(a, V: dict, pins: Path, listed: dict[str, str]) -> None:
    """Refused unless this record may go where --data-out points (Spec 2 of review-diff r1). A smoke record (--smoke)
    never goes into the production data folder. A production record needs a panel validity (load_validity(panel=True)
    checked the range) whose --expected file is a `finals` file, unchanged since validity (sha256) and derived from the
    verified stage-one pins."""
    if a.smoke:
        if resolve(a.data_out).resolve() == DEFAULT_DATA.resolve():
            raise Refused(f"--smoke records never go into the production data folder {rel(DEFAULT_DATA)}")
        return
    e = V["expected"]
    if e.get("tool") != FINALS_TOOL:
        raise Refused(f"validity used a {e.get('tool')} expected file; a production record needs the stage-two "
                      f"{FINALS_TOOL} file (a smoke record needs --smoke)")
    doc, sha = load_expected(resolve(e.get("path")), tools=(FINALS_TOOL,))
    if sha != e.get("sha256"):
        raise Refused(f"the expected file {e.get('path')} changed since validity (sha256 {sha[:16]}, validity used "
                      f"{str(e.get('sha256'))[:16]})")
    _, bad = chain_expected(doc, pins, listed)
    if bad:
        raise Refused(bad)


def cmd_record(a) -> int:
    inputs: dict = {}
    pins = resolve(a.pins_dir)
    try:
        listed = require_pins(pins, resolve(a.data))
        V = load_validity(resolve(a.validity), inputs, panel=not a.smoke)
        record_guard(a, V, pins, listed)
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        reasons = e.reasons if isinstance(e, Refused) else [f"unreadable input: {e!r}"]
        print("\n".join(f"REFUSED {r}" for r in reasons) + "\nrecord: nothing recorded")
        return 1
    import rust_shop_panel as rsp                      # after the guards: a refusal needs no engine
    paths = [resolve(x) for x in a.results]
    real = [p.resolve() for p in paths]                # Sol code r2 finding 1: a file named twice (or through an alias)
    if len(set(real)) != len(real):                    # would record its jobs twice
        print(f"REFUSED a results file is named more than once: {[rel(p) for p in paths]}\nrecord: nothing recorded")
        return 1
    raw = {p: p.read_bytes() for p in paths}           # Sol code r1 finding 2: each file read once; these bytes are hashed,
    hashes = [hashlib.sha256(raw[p]).hexdigest() for p in paths]        # parsed and recorded (no second read)
    shas = dict(zip(hashes, paths))
    if sorted(hashes) != sorted(f["sha256"] for f in V.get("results", [])):   # multiplicity kept: a byte-identical
        print("REFUSED the --results files are not the ones validity examined (sha256 differ)\nrecord: nothing recorded")
        return 1                                                            # second file refuses too
    seeds, offset = V["seeds"][1] - V["seeds"][0], V["seeds"][0]
    results, th = [], None
    for p in paths:
        data = json.loads(raw[p])
        agents = sorted({j["agent"] for j in data["results"]})
        arms = sorted({j["arm"] for j in data["results"]})
        t, res = rsp.check_results_for_record(data, str(p), agents, arms, seeds, offset)
        if th is not None and t != th:
            print(f"REFUSED {rel(p)}: thresholds differ between results files\nrecord: nothing recorded")
            return 1
        th = t
        results += res
    _, bad = structure(results)                        # exactly the validated twelve cells, once each, reach the writer
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nrecord: nothing recorded")
        return 1
    out = rsp.record(results, th, a.entry, out=resolve(a.data_out), ownshop=a.ownshop_name, overwrite=a.overwrite,
                     export_a=True)
    changed = [rel(p) for s, p in shas.items() if sha256_file(p) != s]
    if changed:
        print(f"ERROR the results files changed while recording: {changed}")
        return 1
    print(f"recorded {len(results)} cells into {out}; results files unchanged: " +
          ", ".join(f"{rel(p)} {s[:16]}" for s, p in shas.items()))
    return 0


# ------------------------------------------------------------------------------------------------ readout
def ci(x) -> tuple[float, float]:
    return sc.ci(x)


def boundary_line(m: float, h: float) -> str:
    return (f"   scale only, INAPPLICABLE to this pass (round 11 Q4): a shop09-style rule would have fired when the lower "
            f"CI end is below {SCALE} (equality does not fire), i.e. D < h - 0.3 = {h + SCALE:+.3f}; here D {m:+.3f}, "
            f"h {h:.3f}")


def contrast_lines(label: str, arm: str, base: str, v2: dict, ref: dict) -> list[str]:
    """One contrast's lines: per copy, then the copies-mean D, its CI, h and the scale line."""
    panel = list(PANEL)
    suffix = sc.cell_name("", arm)                   # "" for A, "+shopAO" for AO
    lines = [f"{label}: shop10v_sK+ov2{suffix} minus {base}_sK+ov2{suffix}, deal-paired, blinds beaten; "
             f"{CONTRAST_TEXT[label]}"]
    diffs = []
    for k in COPIES:
        a_, b_ = cell("shop10v", k, arm), cell(base, k, arm)
        x = np.array([v2[a_][s] for s in panel])
        y = np.array([ref[b_][s] for s in panel])
        d = x - y
        diffs.append(d)
        wx, wy = {s for s in panel if v2[a_][s] >= 24}, {s for s in panel if ref[b_][s] >= 24}
        lines.append(f"   copy {k}: {a_} {x.mean():.3f} vs {b_} {y.mean():.3f}; d {sc.fmt(*ci(d))}; better "
                     f"{int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())}; wins {len(wx)} vs "
                     f"{len(wy)} (new {sorted(wx - wy)}, lost {sorted(wy - wx)})")
    m, h = sc.copies_mean_ci(diffs)
    lines.append(f"   D (copies-mean per deal, {len(panel)} deals): {sc.fmt(m, h)}; h {h:.3f}")
    lines.append("   descriptive; no decision rule; no base gate")
    lines.append(boundary_line(m, h))
    return lines


def count(rows: list[dict], key: str):
    """The sum of a per-row counter, or "missing (n of N rows)" when a row lacks it: an absent field never prints as 0."""
    absent = sum(1 for r in rows if r.get(key) is None)
    return f"missing ({absent} of {len(rows)} rows)" if absent else sum(int(r[key]) for r in rows)


def diagnostics(name: str, job: dict) -> list[str]:
    """R4 for one cell: counts only, no CIs; a counter absent from a row prints as missing."""
    rows = job.get("rows", [])
    blinds = [float(r["blinds"]) for r in rows]
    ante = collections.Counter(int(r["ante"]) if r.get("ante") is not None else "missing" for r in rows)
    bh = collections.Counter(int(b) for b in blinds)                 # blinds beaten: where games end, and the tail
    ends = collections.Counter(f"{g.get('outcome')}@{g.get('end_phase')}" for g in job.get("game_end", []))
    acts = collections.Counter(e.get("action") for e in job.get("events", []))
    hand = collections.Counter(e.get("action") for e in job.get("hand_events", []))
    expo = {k: count(rows, k) for k in ("exposure_decisions", "exposure_conditions", "exposure_diff_any",
                                        "exposure_diff_core")}
    idle = sum(n for a, n in acts.items() if a and ("Sort" in a or "Swap" in a))
    steps = count(rows, "steps")
    steps_txt = (f"mean steps {steps / len(rows):.0f}, max steps {max(int(r['steps']) for r in rows)}"
                 if isinstance(steps, int) and rows else f"steps {steps}")
    swaps = count(rows, "rule_swaps") if job.get("arm") == "AO" else "n/a (arm A)"
    return [f"   {name}: games {len(rows)}, mean blinds (descriptive, no CI) "
            f"{np.mean(blinds) if blinds else float('nan'):.3f}, wins {sum(1 for b in blinds if b >= 24)}, {steps_txt}",
            f"      exposure {expo}",
            f"      blinds-beaten histogram {dict(sorted(bh.items()))}; tail: games at 18+ blinds {sum(n for b, n in bh.items() if b >= 18)}",
            f"      final ante histogram {dict(sorted(ante.items(), key=lambda x: (isinstance(x[0], str), str(x[0]).zfill(4))))}; game ends {dict(sorted(ends.items()))}",
            f"      shop actions {dict(sorted((str(a), n) for a, n in acts.items()))}; hand-phase {dict(sorted(hand.items()))}",
            f"      loophole counts: masked_taken {count(rows, 'masked_taken')}, dead ends {count(rows, 'dead_end')}, "
            f"truncated {sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}, Sort/Swap shop "
            f"actions {idle}, AO rule swaps {swaps}"]


def readout(a, inputs: dict) -> list[str]:
    pins, data = resolve(a.pins_dir), resolve(a.data)
    listed = require_pins(pins, data)                 # the stage-one pins, the reference manifest included, first
    inputs[rel(pins / PINS_LIST)] = listed[PINS_LIST]
    V = load_validity(resolve(a.validity), inputs, panel=True)
    epath = resolve(a.expected)
    edoc, esha = load_expected(epath, tools=(FINALS_TOOL, SMOKE_TOOL))
    tool = edoc["tool"]
    inputs[rel(epath)] = esha
    if tool != FINALS_TOOL:
        raise Refused(f"--expected {rel(epath)} is a {tool} file; the readout reads only the stage-two finals pins")
    if esha != V["expected"]["sha256"]:
        raise Refused(f"--expected {rel(epath)} (sha256 {esha[:16]}) is not the file validity used")
    expected, bad = chain_expected(edoc, pins, listed)   # the capability's identities come from the verified chain
    if bad:
        raise Refused(bad)
    if not a.results:
        raise Refused("--results is required (the hash-bound results files validity examined)")
    jobs, files = sc.load_results(a.results)
    for f in files:
        inputs[f["path"]] = f["sha256"]
    if sorted(f["sha256"] for f in files) != sorted(f["sha256"] for f in V.get("results", [])):
        raise Refused("validity was computed on other results files than --results (sha256 differ)")
    cells, bad = structure(jobs)
    if bad:
        raise Refused(bad)
    v2: dict[str, dict[int, float]] = {}
    for n, j in sorted(cells.items()):
        pairs = [(int(r["seed"]), float(r["blinds"])) for r in j.get("rows", [])]
        bad += coverage(n, [s for s, _ in pairs], PANEL)
        bad += sc.identity_mismatch(n, j.get("identity"), expected[n])
        if sc.identity_sha256(j.get("identity")) != V["cells"][n]["identity_sha256"]:
            bad.append(f"{n}: canonical identity sha256 differs from the validated cell's")
        validated = V["cells"][n]["blinds"]
        b = dict(pairs)
        if [s for s in PANEL if validated.get(str(s)) is None or float(validated[str(s)]) != b.get(s)]:
            bad.append(f"{n}: per-deal blinds differ from the validated cell")
        v2[n] = b
    # comparator (i): the recorded shop09 cells, bound by the reference manifest (verified by require_pins above)
    rpath = pins / REFERENCE_FILE
    inputs[rel(rpath)] = listed[REFERENCE_FILE]
    if bad:
        raise Refused(bad)
    inputs[rel(data / "per_seed.csv")] = sha256_file(data / "per_seed.csv")
    inputs[rel(SHOP09_EXPECTED)] = sha256_file(SHOP09_EXPECTED)
    shop09 = json.loads(SHOP09_EXPECTED.read_text())["cells"]
    rows = sc.read_greedy(data / "per_seed.csv")
    ref: dict[str, dict[int, float]] = {}
    provs = {n: cells[n].get("identity") for n in cells}
    for k in COPIES:
        for arm in ARMS:
            n = cell("shop04c", k, arm)
            p = data / "shop_baseline" / ref_folder(k, arm) / "identity.json"
            inputs[rel(p)] = sha256_file(p)
            provs[n] = sc.strip_record_keys(json.loads(p.read_text()))
            ref[n] = {s: float(x) for s, x in rows[n]}
    ref.update({n: v2[n] for n in cells_of("shop08c")})
    # the pairing capability, after validity (plan section 3, Version exception)
    cap = ov.CrossTrained(allow=allow_list(), v2_digest=V2_DIGEST,
                          expected={**{n: expected[n] for n in new_cells()}, **{n: shop09[n] for n in cells_of("shop04c")}})
    for _, arm, base in CONTRASTS:
        for k in COPIES:
            a_, b_ = cell("shop10v", k, arm), cell(base, k, arm)
            try:
                ov.check_pair(a_, provs[a_], b_, provs[b_], cross_trained=cap)
            except ov.ObsVersionError as e:
                bad.append(str(e))
    if bad:
        raise Refused(bad)
    lines = [f"validity PASS ({rel(resolve(a.validity))}); 12 identities equal {rel(epath)} (sha256 {esha[:16]}); stage-one "
             f"pins and the reference manifest {rel(rpath)} verified, the expected file derived from them; every pair "
             "admitted by the cross-trained capability"]
    for label, arm, base in CONTRASTS:
        lines += contrast_lines(label, arm, base, v2, ref)
    lines.append("The CIs are deal uncertainty, conditional on these three copies. Neither R1 nor R2 estimates reliance on "
                 "private information alone; AO contrasts compare deployed systems (plan section 3).")
    lines.append("R4 diagnostics (counts, no CIs; a missing counter prints as missing; training curves are in the training "
                 "thread's records and the final S1-S3 readout in the stage-two report):")
    for n in new_cells():
        lines += diagnostics(n, cells[n])
    return lines


def cmd_readout(a) -> int:
    out = resolve(a.out)
    if out.exists() and any(out.iterdir()):
        print(f"REFUSED --out {rel(out)} is not empty (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop10 readouts R1-R4 (descriptive): obs v2 continuation shop10v against shop04c (shop09 cells) and shop08c, "
             "all played on obs v2"]
    try:
        lines += readout(a, inputs)
        code = 0
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        lines.append("NO READOUT: refused before computing any contrast")
        code = 1
    text = "\n".join(lines) + "\n"
    print(text, end="")
    out.mkdir(parents=True, exist_ok=True)
    (out / "command.txt").write_text(shlex.join(["scripts/shop10_check.py", *a.argv]) + "\n")
    (out / "inputs.json").write_text(json.dumps(inputs, indent=1, sort_keys=True) + "\n")
    (out / "readout.txt").write_text(text)
    return code


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def pins_arg(s):
        s.add_argument("--pins-dir", default=str(DEFAULT_PINS))

    def data_arg(s):
        s.add_argument("--data", default=str(DEFAULT_DATA))

    s = sub.add_parser("pins")
    s.add_argument("--out-dir", default=str(DEFAULT_PINS))
    s.add_argument("--overwrite", action="store_true")
    data_arg(s)
    s = sub.add_parser("verify-pins")
    pins_arg(s)
    data_arg(s)
    s = sub.add_parser("freeze-check")
    data_arg(s)
    s = sub.add_parser("finals")
    s.add_argument("--runs", default=str(ROOT / RUNS))
    s.add_argument("--out", required=True, help="the stage-two expected identities (12 cells) to write")
    s.add_argument("--report", required=True, help="the finals check report to write")
    pins_arg(s)
    data_arg(s)
    s = sub.add_parser("expect-smoke")
    s.add_argument("--out", required=True)
    pins_arg(s)
    data_arg(s)
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--seeds", type=int, default=len(PANEL))
    s.add_argument("--seed-offset", type=int, default=PANEL.start)
    s.add_argument("--json-out", required=True)
    pins_arg(s)
    data_arg(s)
    s = sub.add_parser("record")
    s.add_argument("--validity", required=True)
    s.add_argument("--results", nargs="+", required=True)
    s.add_argument("--data-out", required=True, help="data folder to record into (production: data/jackdaw_0.2.3)")
    s.add_argument("--entry", required=True)
    s.add_argument("--smoke", action="store_true",
                   help="a smoke record: any deal range, never into the production data folder")
    s.add_argument("--ownshop-name", default="+ownshop")
    s.add_argument("--overwrite", action="store_true")
    pins_arg(s)
    data_arg(s)
    s = sub.add_parser("readout")
    s.add_argument("--validity", required=True)
    s.add_argument("--expected", required=True)
    s.add_argument("--results", nargs="*", default=[])
    s.add_argument("--out", required=True)
    pins_arg(s)
    data_arg(s)
    a = p.parse_args(argv)
    a.argv = argv
    return {"pins": cmd_pins, "verify-pins": cmd_verify_pins, "freeze-check": cmd_freeze_check, "finals": cmd_finals,
            "expect-smoke": cmd_expect_smoke, "validity": cmd_validity, "record": cmd_record,
            "readout": cmd_readout}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
