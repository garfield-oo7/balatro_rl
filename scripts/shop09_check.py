"""shop09 re-evaluation readout (notes/decisions/shop09_plan.md sections 5 and 6): the pinned v1 reference manifest, the
frozen expected identities of the six obs v2 cells, the validity of those cells, and the 6b rule. Plays nothing, trains
nothing, never calls git; only `expect` reads model files (to hash them, through `rust_shop_panel.identity`). Writes
only its manifest, its expected-identities file, its validity JSON and its readout folder.

    shop09_check.py manifest        --baseline-commit SHA [--data data/jackdaw_0.2.3]
                                    [--start-models notes/decisions/rust_port/shop05/start_models.sha256]
                                    [--out notes/decisions/rust_port/shop09/v1_reference_manifest.json] [--overwrite]
    shop09_check.py verify-manifest [--manifest M.json] [--data ...] [--start-models ...]
    shop09_check.py expect          --out notes/decisions/rust_port/shop09/expected_identities.json
    shop09_check.py validity        --expected E.json --results DIR/results.json [DIR2/results.json ...]
                                    --json-out V.json [--seeds 300 --seed-offset 100000]
    shop09_check.py verdict         --validity V.json --expected E.json --results DIR/results.json [...]
                                    [--per-seed CSV [--baseline DIR] [--ownshop-name +ownshop]] --out READOUT_DIR
                                    [--manifest M.json] [--data ...] [--start-models ...]

The panel run: `rust_shop_panel.py --agents shop04c_s1+ov2 shop04c_s2+ov2 shop04c_s3+ov2 --arms A AO --fresh --out DIR`
(or one --out per arm; validity and verdict accept several results.json files).

**manifest.** Pins the historical v1 references, per copy K = 1, 2, 3 (blast/README.md, arm-A correction):
- AO reference: per_seed.csv rows `shop04c_sK+shopAO` (greedy) and the folder `shop_baseline/shop04c_sK+shopAO`;
- A reference: per_seed.csv rows `shop04c_sK` (the plain greedy row; per_seed.csv holds no `+ownshopG0` rows) and the
  folder `shop_baseline/shop04c_sK+ownshopG0`, whose runs.csv (seed, blinds) pairs must equal those rows.
Each entry holds the sha256 of the extracted rows (canonical form: `seed,blinds` lines sorted by integer seed, LF line
ends, CR stripped, a trailing LF after the last line), the deal count and range (exactly 100000-100299 once each), the
sha256 of identity.json (file bytes and canonical JSON) and runs.csv, the engine fields, and the labels
eval_obs_version=v1, trained_obs_version=v1. Per copy: the model path and sha256 from identity.json, cross-checked
against start_models.sha256. Also the --baseline-commit given. Paths are stored repo-relative; no timestamp, so a rebuild
from the same inputs is byte-identical. An existing manifest is never overwritten without --overwrite.

**verify-manifest.** Recomputes the manifest from --data and --start-models (default: the repo's) and the stored
baseline commit, and refuses (exit 1, each mismatching field named) on any difference.

**expect (Sol code r1 finding 1).** Writes `{"tool": "shop09_check expect", "cells": {cell name: identity}}` for the six
cells, each identity exactly `rust_shop_panel.identity(*rust_shop_panel.agent_row(shop04c_sK+ov2), arm)`: model sha256,
engine, flags, bell guard, recorder, AO config (AO cells) and the obs block with the v2 digest. Canonical formatting
(sorted keys, indent 1, trailing LF), so the same code and models give the same bytes. The build runs it once, last, from
the frozen clean clone, commits the file as notes/decisions/rust_port/shop09/expected_identities.json and puts its sha256
in the pre-registration. A later change to the v2 implementation, engine, flags or AO changes an identity, so the old
file refuses the new cells: a new digest needs an amendment and a new expected file.

**validity (plan section 6; exit 0 PASS, 1 INVALID RUN).** Exactly one job per (shop04c_sK+ov2, arm) for K = 1-3 and
arms A and AO, nothing else. Per cell: `shop07_check.validity` (deals exactly 100000-100299 once each, masked_taken 0, no
dead end, one game_end row per deal and none truncated; for AO: steps = engine_steps = agent_steps + rule_swaps,
rule_swaps = ao_swaps, firings = firing-log rows, every firing in Antes 3-8, no-op firings without swaps); the identity
carries the v2 fields of `obs_version.V2_FIELDS` with eval_obs_version v2 and trained_obs_version v1, and flags.obs_version
equal to eval_obs_version; the name matches the provenance; a model sha256; AO's config in the AO cell only; both cells of
a copy played by one model file; and the identity equals the --expected file's identity for that cell exactly (canonical
JSON; a difference names the top-level keys). So all six cells carry the pinned v2 digest, engine, flags and AO config.
Writes a JSON with the expected file's path and sha256 and, per cell, the status, failures, provenance, the canonical
identity sha256 (`identity_sha256`, sha256 of sorted compact JSON) and the per-deal blinds. A missing or malformed --expected
file (not JSON, another tool, a missing cell, a pin that fails the provenance checks) still writes a non-PASS JSON.

**verdict (exit 0 KEEP_BASE, 2 ESCALATE_TO_OWNER, 1 refused).** Before computing anything it refuses, naming the reason:
a manifest that does not verify; a validity JSON that is not shop09's, not on the panel, not PASS, missing a cell, or
without the expected file's sha256 or a cell's identity_sha256; no --expected or no --results; an --expected file whose
sha256 differs from the one validity used; --results files other than the ones validity examined (sha256); a missing copy
or cell; missing, duplicate or extra deals; a cell whose provenance fails the validity provenance checks, differs from the
expected identity or hashes to another identity_sha256 than validity stored; a model sha256 that differs from the
manifest's for that copy; per-deal blinds that differ from the validated cell; sources that disagree; a reference that
`obs_version.check_pair` refuses. Then, with v2 = `shop04c_sK+ov2+shopAO` and v1 = the pinned `shop04c_sK+shopAO`:
D per deal = the mean over the three copies of (v2 blinds minus v1 blinds); mean D +/- 1.96 sd (ddof 1) / sqrt(300),
exactly as logs/shop01c_primary.py `ci` and its copies-mean (`np.mean(diffs, 0)`). It prints D, its CI, each copy's
difference and CI, and one decision: ESCALATE_TO_OWNER when the lower CI end is strictly below -0.3, KEEP_BASE when it is
-0.3 or above. A refused input never yields a decision. The A arm (v2 `shop04c_sK+ov2` minus the v1 plain `shop04c_sK`)
is printed as a descriptive readout, never a rule. The command line, the sha256 of every input file and the output are
saved to --out (a new or empty folder).

**Where the v2 cells are read from.** `--results` (required): the results.json that `rust_shop_panel.py --out DIR` writes
once every job has finished. It is the merged form of the per-game cache lines (`DIR/ckpt/<agent>_<arm><tag>.jsonl`) and
carries each job's agent, arm, identity and rows. The JSONL cache itself is not read: agent and arm exist there only in
the file name, chunks carry `_partNofK` tags, and lines played under other thresholds can sit in the same file, so
reading it would re-implement `run_job`'s filter. `--per-seed` (optional cross-check): the greedy rows
`shop04c_sK+ov2+shopAO` and `shop04c_sK+ov2` that `--record` writes, with each cell's provenance from
`<baseline>/<folder>/identity.json` (folders `shop04c_sK+ov2+shopAO` and `shop04c_sK+ov2<ownshop-name>`); each recorded
identity, without the `model` and `thresholds` keys `record()` adds, must equal the expected identity, and its rows must
equal the results' blinds deal for deal. There is no per-seed-only route (Sol code r1 finding 2): matching final blinds
do not tie recorded rows to the run validity examined, so the hash-bound results files are always the source. Both arms
are required: an absent A cell refuses the verdict, as the plan halts on any incomplete cell.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import re
import shlex
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import obs_version as ov  # noqa: E402
import raw_files as rf  # noqa: E402

COPIES = (1, 2, 3)
ARMS = ("A", "AO")
PANEL = range(100_000, 100_300)
THRESHOLD = -0.3
ESCALATE, KEEP = "ESCALATE_TO_OWNER", "KEEP_BASE"
DEFAULT_DATA = ROOT / "data" / "jackdaw_0.2.3"
DEFAULT_START_MODELS = ROOT / "notes" / "decisions" / "rust_port" / "shop05" / "start_models.sha256"
DEFAULT_MANIFEST = ROOT / "notes" / "decisions" / "rust_port" / "shop09" / "v1_reference_manifest.json"
MANIFEST_TOOL, VALIDITY_TOOL = "shop09_check manifest", "shop09_check validity"
EXPECT_TOOL = "shop09_check expect"


class Refused(Exception):
    """Input the tool will not use; `reasons` names each problem."""

    def __init__(self, reasons):
        self.reasons = [reasons] if isinstance(reasons, str) else list(reasons)
        super().__init__("; ".join(self.reasons))


# ------------------------------------------------------------------------------------------------ names and paths
def ref_names(k: int) -> dict[str, tuple[str, str]]:
    """{arm: (per_seed agent name, shop_baseline folder)} of copy k's pinned v1 references."""
    return {"AO": (f"shop04c_s{k}+shopAO", f"shop04c_s{k}+shopAO"),
            "A": (f"shop04c_s{k}", f"shop04c_s{k}+ownshopG0")}


def v2_agent(k: int) -> str:
    return f"shop04c_s{k}+ov2"


def cell_name(agent: str, arm: str) -> str:
    """The row name of a panel job: `<agent>+shop<arm>` for AO, the agent for A (`rust_shop_panel.record`)."""
    return agent if arm == "A" else f"{agent}+shop{arm}"


def cell_names() -> list[str]:
    """The six v2 cell names, copy by copy, A before AO."""
    return [cell_name(v2_agent(k), arm) for k in COPIES for arm in ARMS]


def rel(p: Path) -> str:
    """Repo-relative path when under the repo, else absolute."""
    p = Path(p).resolve()
    try:
        return p.relative_to(ROOT).as_posix()
    except ValueError:
        return str(p)


def resolve(s) -> Path:
    p = Path(s)
    return p if p.is_absolute() else ROOT / p


def sha256_file(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------ rows
def read_greedy(path: Path) -> dict[str, list[tuple[int, str]]]:
    """{agent: [(seed, blinds as written)]} of a per_seed.csv's greedy rows, duplicates kept (CRLF handled by csv)."""
    rows: dict[str, list[tuple[int, str]]] = collections.defaultdict(list)
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if row["mode"].strip() == "greedy":
                rows[row["agent"].strip()].append((int(row["seed"]), row["blinds"].strip()))
    return rows


def read_runs(path: Path) -> list[tuple[int, str]]:
    with rf.open_text(path, newline="") as f:
        return [(int(r["seed"]), r["blinds"].strip()) for r in csv.DictReader(f)]


def coverage(name: str, seeds: list[int]) -> list[str]:
    """Reasons the seeds are not exactly the panel's deals once each (empty when they are)."""
    if not seeds:
        return [f"{name}: no rows (missing)"]
    c = collections.Counter(seeds)
    dup = sorted(s for s, n in c.items() if n > 1)
    miss = sorted(set(PANEL) - set(c))
    extra = sorted(set(c) - set(PANEL))
    out = []
    if dup:
        out.append(f"{name}: duplicate deals {dup[:5]}{'...' if len(dup) > 5 else ''}")
    if miss:
        out.append(f"{name}: missing deals ({len(miss)}) {miss[:5]}{'...' if len(miss) > 5 else ''}")
    if extra:
        out.append(f"{name}: extra deals outside {PANEL.start}..{PANEL.stop - 1} {extra[:5]}")
    return out


def canonical_rows(pairs: list[tuple[int, str]]) -> bytes:
    """`seed,blinds` lines sorted by integer seed, LF ends, a trailing LF (the manifest's row hash input)."""
    return "".join(f"{s},{b}\n" for s, b in sorted(pairs, key=lambda x: x[0])).encode()


def same_pairs(x: list[tuple[int, str]], y: list[tuple[int, str]]) -> bool:
    return sorted((s, float(b)) for s, b in x) == sorted((s, float(b)) for s, b in y)


def read_start_models(path: Path) -> dict[str, str]:
    """{model path: sha256} from a `sha256sum` listing."""
    out = {}
    for line in Path(path).read_text().splitlines():
        if line.strip():
            sha, p = line.split(None, 1)
            out[p.strip().lstrip("*")] = sha
    return out


# ------------------------------------------------------------------------------------------------ manifest
def build_manifest(data: Path, start_models: Path, baseline_commit: str) -> dict:
    """The pinned v1 reference manifest from the files as they are now; Refused on any problem."""
    bad: list[str] = []
    if not re.fullmatch(r"[0-9a-f]{7,40}", baseline_commit or ""):
        bad.append(f"--baseline-commit {baseline_commit!r} is not a git commit hash (7-40 lowercase hex)")
    per_seed = data / "per_seed.csv"
    for p in (per_seed, start_models):
        if not p.exists():
            bad.append(f"{rel(p)}: not found")
    if bad:
        raise Refused(bad)
    rows = read_greedy(per_seed)
    starts = read_start_models(start_models)
    copies = {}
    for k in COPIES:
        refs, models = {}, set()
        for arm, (name, folder) in ref_names(k).items():
            pairs = rows.get(name, [])
            fdir = data / "shop_baseline" / folder
            ident_p, runs_p = fdir / "identity.json", fdir / "runs.csv"
            b = coverage(name, [s for s, _ in pairs]) + [f"{rel(p)}: not found" for p in (ident_p, runs_p) if not rf.exists(p)]
            if b:
                bad += b
                continue
            ident = json.loads(ident_p.read_text())
            ev, tv = ov.versions(ident)
            if ev not in (None, "v1") or tv not in (None, "v1"):
                bad.append(f"{folder}/identity.json: obs versions {ev!r} / {tv!r}; a v1 reference must be v1 or unlabelled")
            if not same_pairs(read_runs(runs_p), pairs):
                bad.append(f"{folder}/runs.csv: (seed, blinds) pairs differ from the per_seed rows {name}")
            model, msha = ident.get("model"), ident.get("model_sha256")
            if not model or not msha:
                bad.append(f"{folder}/identity.json: no model or model_sha256")
            elif starts.get(model) != msha:
                bad.append(f"{folder}/identity.json: model sha256 {msha[:16]} of {model} differs from "
                           f"{rel(start_models)} ({(starts.get(model) or 'no line for that path')[:16]})")
            models.add((model, msha))
            refs[arm] = {"name": name, "arm": arm, "mode": "greedy", "rows_source": rel(per_seed),
                         "rows_sha256": hashlib.sha256(canonical_rows(pairs)).hexdigest(), "n_deals": len(pairs),
                         "deals": [min(s for s, _ in pairs), max(s for s, _ in pairs)], "folder": rel(fdir),
                         "identity_sha256": sha256_file(ident_p), "identity_canonical_sha256": ov.canonical_sha256(ident),
                         "runs_sha256": rf.content_sha256(runs_p), "engine": ident.get("engine"),
                         "eval_obs_version": "v1", "trained_obs_version": "v1"}
        if len(models) > 1:
            bad.append(f"copy {k}: the AO and A references name different models {sorted(map(str, models))}")
        if len(refs) == len(ARMS) and len(models) == 1:
            model, msha = models.pop()
            copies[str(k)] = {"model": model, "model_sha256": msha, "refs": refs}
    if bad:
        raise Refused(bad)
    return {"tool": MANIFEST_TOOL, "format": 1, "baseline_commit": baseline_commit,
            "eval_obs_version": "v1", "trained_obs_version": "v1",
            "panel": {"first": PANEL.start, "last": PANEL.stop - 1, "n": len(PANEL)},
            "data_dir": rel(data), "per_seed": rel(per_seed), "start_models": rel(start_models),
            "row_hash_form": "seed,blinds lines sorted by integer seed, LF, CR stripped, trailing LF",
            "copies": copies}


def manifest_text(m: dict) -> str:
    return json.dumps(m, indent=1, sort_keys=True) + "\n"


def diff(a, b, path: str = "") -> list[str]:
    """Each field where a (the manifest) and b (the recomputation) differ."""
    if isinstance(a, dict) and isinstance(b, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a:
                out.append(f"{path}{k}: absent from the manifest")
            elif k not in b:
                out.append(f"{path}{k}: absent from the recomputation")
            else:
                out += diff(a[k], b[k], f"{path}{k}.")
        return out
    return [] if a == b else [f"{path.rstrip('.')}: manifest {a!r}, recomputed {b!r}"]


def verify_manifest(path: Path, data: Path, start_models: Path) -> tuple[dict | None, list[str]]:
    """(the manifest, the reasons it does not verify); empty reasons when every field recomputes equal."""
    if not path.exists():
        return None, [f"manifest {rel(path)}: not found"]
    try:
        m = json.loads(path.read_text())
    except json.JSONDecodeError as e:
        return None, [f"manifest {rel(path)}: not JSON ({e})"]
    if m.get("tool") != MANIFEST_TOOL:
        return None, [f"manifest {rel(path)}: not a {MANIFEST_TOOL} file"]
    try:
        fresh = build_manifest(data, start_models, m.get("baseline_commit", ""))
    except Refused as e:
        return m, [f"recomputation refused: {r}" for r in e.reasons]
    return m, diff(m, fresh)


def pinned_names(m: dict) -> set[str]:
    return {ref["name"] for c in m["copies"].values() for ref in c["refs"].values()}


def cmd_manifest(a) -> int:
    out = resolve(a.out)
    if out.exists() and not a.overwrite:
        print(f"REFUSED {rel(out)} exists (a pinned manifest is not overwritten without --overwrite)")
        return 1
    try:
        m = build_manifest(resolve(a.data), resolve(a.start_models), a.baseline_commit)
    except Refused as e:
        print("\n".join(f"REFUSED {r}" for r in e.reasons) + "\nmanifest: not written")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(manifest_text(m))
    for k, c in m["copies"].items():
        print(f"copy {k}: model {c['model_sha256'][:16]}; " + "; ".join(
            f"{r['name']} rows {r['rows_sha256'][:16]} ({r['n_deals']} deals), {Path(r['folder']).name} identity "
            f"{r['identity_sha256'][:16]}" for r in c["refs"].values()))
    print(f"manifest written: {rel(out)} (sha256 {sha256_file(out)})")
    return 0


def cmd_verify_manifest(a) -> int:
    path = resolve(a.manifest)
    _, bad = verify_manifest(path, resolve(a.data), resolve(a.start_models))
    if bad:
        print("\n".join(f"MISMATCH {b}" for b in bad) + f"\nverify-manifest: REFUSED ({len(bad)} mismatches)")
        return 1
    print(f"verify-manifest: OK ({rel(path)}, sha256 {sha256_file(path)})")
    return 0


# ------------------------------------------------------------------------------------------------ expected identities
_ABSENT = object()


def canonical(x) -> str:
    """Canonical JSON text (sorted keys, compact): the form identities are compared and hashed in."""
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def identity_sha256(ident) -> str:
    """sha256 of an identity's canonical JSON (`obs_version.canonical_sha256`); stored by validity as `identity_sha256`."""
    return ov.canonical_sha256(ident)


def differing_keys(got, want) -> list[str]:
    """The top-level keys whose values differ in canonical JSON, a key present on one side only included; ['<not a
    dict>'] when either side is not a dict."""
    if not isinstance(got, dict) or not isinstance(want, dict):
        return [] if canonical(got) == canonical(want) else ["<not a dict>"]
    return sorted(k for k in set(got) | set(want)
                  if (got.get(k, _ABSENT) is _ABSENT) != (want.get(k, _ABSENT) is _ABSENT)
                  or (k in got and k in want and canonical(got[k]) != canonical(want[k])))


def identity_mismatch(label: str, got, want) -> list[str]:
    """[] when `got` equals the expected identity `want` exactly (canonical JSON), else one reason naming the keys."""
    if canonical(got) == canonical(want):
        return []
    return [f"{label}: identity differs from the expected identity in {differing_keys(got, want)}"]


def expected_identities() -> dict:
    """The expected-identities document: each cell's `rust_shop_panel.identity` as the panel computes it now (hashes
    the model files; needs the engine)."""
    import rust_shop_panel as rsp                    # only here: the other subcommands must not need the engine
    cells = {}
    for k in COPIES:
        model_path, flags = rsp.agent_row(v2_agent(k))
        for arm in ARMS:
            cells[cell_name(v2_agent(k), arm)] = rsp.identity(model_path, dict(flags), arm)
    return {"tool": EXPECT_TOOL, "cells": cells}


def expected_text(doc: dict) -> str:
    """Canonical file form of the expected-identities document (as the manifest: sorted keys, indent 1, trailing LF)."""
    return json.dumps(doc, indent=1, sort_keys=True) + "\n"


def load_expected(path: Path) -> tuple[dict, str]:
    """(the cells {name: identity}, the file's sha256) of an expected-identities file; Refused on any problem."""
    if not path.exists():
        raise Refused(f"--expected {rel(path)}: not found")
    raw = path.read_bytes()
    try:
        doc = json.loads(raw)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise Refused(f"--expected {rel(path)}: not JSON ({e})") from None
    if not isinstance(doc, dict) or doc.get("tool") != EXPECT_TOOL:
        raise Refused(f"--expected {rel(path)}: not a {EXPECT_TOOL} file")
    cells = doc.get("cells")
    if not isinstance(cells, dict):
        raise Refused(f"--expected {rel(path)}: no cells")
    want = set(cell_names())
    bad = [f"--expected {rel(path)}: no cell {n}" for n in sorted(want - set(cells))]
    bad += [f"--expected {rel(path)}: unexpected cell {n}" for n in sorted(set(cells) - want)]
    bad += [f"--expected {rel(path)}: cell {n} is not an identity object" for n in sorted(want & set(cells))
            if not isinstance(cells[n], dict)]
    if bad:
        raise Refused(bad)
    for n in cell_names():                           # the pin itself must be a v2 identity of the right arm
        bad += [f"--expected {rel(path)}: {r}" for r in provenance_failures(n, "AO" if n.endswith("+shopAO") else "A", cells[n])]
    if bad:
        raise Refused(bad)
    return cells, hashlib.sha256(raw).hexdigest()


def cmd_expect(a) -> int:
    out = resolve(a.out)
    doc = expected_identities()
    bad = [r for n in cell_names() for r in provenance_failures(n, "AO" if n.endswith("+shopAO") else "A", doc["cells"][n])]
    if bad:
        print("\n".join(f"REFUSED {r}" for r in bad) + "\nexpect: not written")
        return 1
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(expected_text(doc))
    for n in cell_names():
        c = doc["cells"][n]
        print(f"{n}: model {c['model_sha256'][:16]}, v2 digest {str(ov.obs_fields(c).get('v2_digest'))[:16]}, "
              f"identity {identity_sha256(c)[:16]}")
    print(f"expected identities written: {rel(out)} (sha256 {sha256_file(out)})")
    return 0


# ------------------------------------------------------------------------------------------------ validity
def load_results(paths: list[str]) -> tuple[list[dict], list[dict]]:
    """(every job of every file, [{path, sha256}] of the files)."""
    jobs, files = [], []
    for p in paths:
        raw = resolve(p).read_bytes()
        files.append({"path": rel(resolve(p)), "sha256": hashlib.sha256(raw).hexdigest()})
        jobs += json.loads(raw)["results"]
    return jobs, files


def structure(jobs: list[dict]) -> tuple[dict[tuple[int, str], dict], list[str]]:
    """{(copy, arm): job} when the jobs are exactly one per (shop04c_sK+ov2, arm); else ({}, the reasons)."""
    want = {(v2_agent(k), arm): (k, arm) for k in COPIES for arm in ARMS}
    got = collections.Counter((j.get("agent"), j.get("arm")) for j in jobs)
    bad = []
    dup = sorted(k for k, n in got.items() if n > 1)
    if dup:
        bad.append(f"duplicate jobs: {dup}")
    extra = sorted(k for k in got if k not in want)
    if extra:
        bad.append(f"unexpected jobs (only shop04c_s1-3+ov2, arms A and AO): {extra}")
    missing = sorted(k for k in want if k not in got)
    if missing:
        bad.append(f"missing jobs (a copy or cell not evaluated): {missing}")
    if bad:
        return {}, bad
    return {want[(j["agent"], j["arm"])]: j for j in jobs}, []


def provenance_failures(name: str, arm: str, ident: dict | None) -> list[str]:
    """The v2 provenance checks of one cell's identity."""
    ident = ident or {}
    f = ov.obs_fields(ident)
    bad = []
    missing = [k for k in ov.V2_FIELDS if not f.get(k)]
    if missing:
        bad.append(f"{name}: provenance lacks the v2 fields {missing}")
    if f.get(ov.EVAL) is not None and f.get(ov.EVAL) != "v2":
        bad.append(f"{name}: {ov.EVAL} {f.get(ov.EVAL)!r}, expected 'v2'")
    if f.get(ov.TRAINED) is not None and f.get(ov.TRAINED) != "v1":
        bad.append(f"{name}: {ov.TRAINED} {f.get(ov.TRAINED)!r}, expected 'v1' (the shop04c finals were trained on v1)")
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
    if flag_v != f.get(ov.EVAL):                    # Sol code r1 finding 1: the played flag and the label must agree
        bad.append(f"{name}: flags.obs_version {flag_v!r} differs from {ov.EVAL} {f.get(ov.EVAL)!r}")
    return bad


def cell_validity(job: dict, seeds: range, expected: dict) -> list[str]:
    import shop07_check as s7                      # shop07 plan section 5 checks, name-agnostic (shop07_check.py:173-203)
    name = cell_name(job["agent"], job["arm"])
    try:
        bad = s7.validity(job, seeds)
    except (KeyError, TypeError, ValueError) as e:
        bad = [f"{name}: malformed job, a field shop07_check.validity reads is missing or wrong ({e!r})"]
    return (bad + provenance_failures(name, job["arm"], job.get("identity"))
            + identity_mismatch(name, job.get("identity"), expected[name]))


def cmd_validity(a) -> int:
    jobs, files = load_results(a.results)
    seeds = range(a.seed_offset, a.seed_offset + a.seeds)
    epath = resolve(a.expected)
    out = {"tool": VALIDITY_TOOL, "results": files, "seeds": [seeds.start, seeds.stop], "structure_failures": [],
           "expected": {"path": rel(epath), "sha256": sha256_file(epath) if epath.exists() else None},
           "cells": {}, "status": "INVALID RUN"}
    try:
        expected, _ = load_expected(epath)
    except Refused as e:                           # fail closed: a non-PASS JSON replaces any earlier one
        out["structure_failures"] = [f"REFUSED {r}" for r in e.reasons]
        p = resolve(a.json_out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
        print("\n".join(out["structure_failures"]) + "\nvalidity: FAIL (no usable --expected file; nothing checked)")
        return 1
    cells, bad = structure(jobs)
    out["structure_failures"] = list(bad)
    lines = []
    for k in COPIES if cells else ():
        shas = {(cells[(k, arm)].get("identity") or {}).get("model_sha256") for arm in ARMS}
        if len(shas) != 1:
            bad.append(f"copy {k}: the A and AO cells were played by different model files")
            out["structure_failures"].append(bad[-1])
        for arm in ARMS:
            job = cells[(k, arm)]
            name = cell_name(job["agent"], arm)
            b = cell_validity(job, seeds, expected)
            ev, tv = ov.versions(job.get("identity"))
            out["cells"][name] = {"copy": k, "agent": job["agent"], "arm": arm, "valid": not b, "failures": b,
                                  "games": len(job.get("rows", [])), "model_sha256": (job.get("identity") or {}).get("model_sha256"),
                                  "eval_obs_version": ev, "trained_obs_version": tv,
                                  "identity_sha256": identity_sha256(job.get("identity")),
                                  "blinds": {str(int(r["seed"])): r["blinds"] for r in job.get("rows", [])}}
            rows = job.get("rows", [])
            lines.append(f"{name}: {'valid' if not b else f'INVALID ({len(b)} failures)'}; games {len(rows)}, masked_taken "
                         f"{sum(int(r.get('masked_taken', 0)) for r in rows)}, dead ends {sum(int(r.get('dead_end', 0)) for r in rows)}, "
                         f"truncated {sum(1 for g in job.get('game_end', []) if g.get('outcome') == 'truncated')}; "
                         f"obs {ev}/{tv}")
            bad += b
    out["status"] = "PASS" if not bad else "INVALID RUN"
    p = resolve(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, indent=1, sort_keys=True) + "\n")
    lines += [f"FAIL {b}" for b in bad[:60]] + ([f"... {len(bad) - 60} more failures (all in --json-out)"] if len(bad) > 60 else [])
    lines.append(f"validity: {'PASS' if not bad else 'FAIL (INVALID RUN: stop, keep every file; a rerun needs a reviewed amendment)'}")
    print("\n".join(lines))
    return 0 if not bad else 1


# ------------------------------------------------------------------------------------------------ verdict
def ci(x) -> tuple[float, float]:
    """mean, 1.96 sd (ddof 1) / sqrt(n): logs/shop01c_primary.py `ci`."""
    x = np.asarray(x, dtype=float)
    return float(x.mean()), 1.96 * float(x.std(ddof=1)) / math.sqrt(len(x))


def copies_mean_ci(diffs: list) -> tuple[float, float]:
    """The per-deal mean of the copy differences, then `ci` over the deals (logs/shop01c_primary.py: ci(np.mean(diffs, 0)))."""
    return ci(np.mean(np.asarray(diffs, dtype=float), 0))


def decide(lower: float) -> str:
    """ESCALATE when the lower CI end is strictly below -0.3, KEEP when it is -0.3 or above; a non-finite end is refused."""
    lower = float(lower)
    if not math.isfinite(lower):
        raise Refused(f"the lower CI end is not finite ({lower}); no decision")
    if lower < THRESHOLD:
        return ESCALATE
    if lower >= THRESHOLD:
        return KEEP
    raise Refused(f"the lower CI end {lower!r} compares neither below nor at/above {THRESHOLD}")


def fmt(m: float, h: float) -> str:
    return f"{m:+.3f} +/- {h:.3f} (CI {m - h:+.3f} to {m + h:+.3f})"


def strip_record_keys(ident: dict) -> dict:
    """A recorded identity.json without the keys `record()` adds around the panel identity (model, thresholds)."""
    return {k: v for k, v in ident.items() if k not in ("model", "thresholds")}


def read_json(path: Path, inputs: dict, what: str) -> dict:
    if not path.exists():
        raise Refused(f"{what} {rel(path)}: not found")
    inputs[rel(path)] = sha256_file(path)
    return json.loads(path.read_text())


def cells_from_results(paths: list[str], inputs: dict) -> tuple[dict, list[dict], list[str]]:
    """{cell name: {copy, arm, pairs, prov}} from results.json files, their file list, refusals."""
    jobs, files = load_results(paths)
    for f in files:
        inputs[f["path"]] = f["sha256"]
    cells, bad = structure(jobs)
    out = {}
    for (k, arm), j in cells.items():
        out[cell_name(j["agent"], arm)] = {"copy": k, "arm": arm, "prov": j.get("identity") or {},
                                           "pairs": [(int(r["seed"]), str(r["blinds"])) for r in j.get("rows", [])]}
    return out, files, bad


def cells_from_per_seed(path: Path, baseline: Path, ownshop: str, inputs: dict) -> tuple[dict, list[str]]:
    """{cell name: {copy, arm, pairs, prov}} from recorded per_seed rows and shop_baseline identity files, refusals."""
    if not path.exists():
        return {}, [f"--per-seed {rel(path)}: not found"]
    inputs[rel(path)] = sha256_file(path)
    rows = read_greedy(path)
    out, bad = {}, []
    for k in COPIES:
        for arm in ARMS:
            name = cell_name(v2_agent(k), arm)
            folder = baseline / (f"{v2_agent(k)}{ownshop}" if arm == "A" else name)
            ident_p = folder / "identity.json"
            if not ident_p.exists():
                bad.append(f"{name}: no provenance ({rel(ident_p)} not found)")
                prov = None
            else:
                inputs[rel(ident_p)] = sha256_file(ident_p)
                prov = strip_record_keys(json.loads(ident_p.read_text()))
            out[name] = {"copy": k, "arm": arm, "prov": prov, "pairs": rows.get(name, [])}
    return out, bad


def load_validity(path: Path, inputs: dict) -> dict:
    V = read_json(path, inputs, "--validity")
    bad = []
    if V.get("tool") != VALIDITY_TOOL:
        raise Refused(f"--validity {rel(path)} is not a {VALIDITY_TOOL} JSON")
    if V.get("seeds") != [PANEL.start, PANEL.stop]:
        bad.append(f"validity was not run on the panel (deals {V.get('seeds')}, expected {PANEL.start}..{PANEL.stop - 1})")
    if V.get("status") != "PASS":
        bad += [f"INVALID {x}" for x in V.get("structure_failures", [])]
        bad += [f"INVALID cell {n}: {len(c['failures'])} failures, first: {c['failures'][0]}"
                for n, c in sorted(V.get("cells", {}).items()) if not c.get("valid")]
        bad.append("validity status is not PASS (an invalid or incomplete cell halts the rule; keep every file)")
    for k in COPIES:
        for arm in ARMS:
            name = cell_name(v2_agent(k), arm)
            c = V.get("cells", {}).get(name)
            if c is None:
                bad.append(f"validity JSON has no cell {name}")
            elif not c.get("valid"):
                if V.get("status") == "PASS":
                    bad.append(f"INVALID cell {name} in a PASS validity JSON")
            elif not isinstance(c.get("identity_sha256"), str) or not c["identity_sha256"]:
                bad.append(f"validity JSON cell {name} has no identity_sha256 (an old or edited validity JSON)")
    e = V.get("expected")
    if not isinstance(e, dict) or not isinstance(e.get("sha256"), str) or not e["sha256"]:
        bad.append("validity JSON records no --expected sha256 (an old or edited validity JSON)")
    if bad:
        raise Refused(bad)
    return V


def verdict(a, inputs: dict) -> tuple[list[str], str]:
    """The readout lines and the decision; Refused before any statistic on a problem with the inputs."""
    data, start_models = resolve(a.data), resolve(a.start_models)
    mpath = resolve(a.manifest)
    m, bad = verify_manifest(mpath, data, start_models)
    if mpath.exists():
        inputs[rel(mpath)] = sha256_file(mpath)
    if bad:
        raise Refused([f"manifest: {b}" for b in bad] + ["the pinned v1 reference changed or is missing"])
    inputs[rel(start_models)] = sha256_file(start_models)
    V = load_validity(resolve(a.validity), inputs)

    # the frozen expected identities, bound to the file validity used
    req = []
    if not a.expected:
        req.append("--expected is required (the frozen expected identities, Sol code r1 finding 1)")
    if not a.results:
        req.append("--results is required: the per-seed-only route is removed (Sol code r1 finding 2); --per-seed is "
                   "only a cross-check beside the hash-bound results files validity examined")
    if req:
        raise Refused(req)
    epath = resolve(a.expected)
    expected, esha = load_expected(epath)
    inputs[rel(epath)] = esha
    if esha != V["expected"]["sha256"]:
        raise Refused(f"--expected {rel(epath)} (sha256 {esha[:16]}) is not the expected-identities file validity used "
                      f"({V['expected'].get('path')}, sha256 {V['expected']['sha256'][:16]})")

    # the v2 cells: --results always, --per-seed as an optional cross-check
    sources, bad = [], []
    cells, files, b = cells_from_results(a.results, inputs)
    bad += b
    if sorted(f["sha256"] for f in files) != sorted(f["sha256"] for f in V.get("results", [])):
        bad.append("validity was computed on other results files than --results (sha256 differ)")
    sources.append(("--results", cells))
    if a.per_seed:
        ps = resolve(a.per_seed)
        baseline = resolve(a.baseline) if a.baseline else ps.parent / "shop_baseline"
        cells, b = cells_from_per_seed(ps, baseline, a.ownshop_name, inputs)
        bad += b
        sources.append(("--per-seed", cells))
    if bad:
        raise Refused(bad)
    for label, cells in sources:
        for name, c in sorted(cells.items()):
            bad += [f"{label} {r}" for r in coverage(name, [s for s, _ in c["pairs"]])]
    if len(sources) == 2:
        (_, x), (_, y) = sources
        for name in sorted(x):
            if not same_pairs(x[name]["pairs"], y[name]["pairs"]):
                bad.append(f"{name}: --results and --per-seed blinds differ")
            if canonical(x[name]["prov"]) != canonical(y[name]["prov"]):
                bad.append(f"{name}: --results identity differs from the recorded identity.json in "
                           f"{differing_keys(y[name]['prov'], x[name]['prov'])}")

    # every source: provenance, the expected identity, validity's identity hash, the model hash, the validated blinds
    # (collected with the reasons above, so each is named)
    for label, src in sources:
        for name, c in sorted(src.items()):
            k = c["copy"]
            what = f"{label} {name}" + (" (recorded identity.json)" if label == "--per-seed" else "")
            bad += [f"{label} {r}" for r in provenance_failures(name, c["arm"], c["prov"])]
            bad += identity_mismatch(what, c["prov"], expected[name])
            if identity_sha256(c["prov"]) != V["cells"][name]["identity_sha256"]:
                bad.append(f"{what}: canonical identity sha256 {identity_sha256(c['prov'])[:16]} differs from the "
                           f"validated cell's {V['cells'][name]['identity_sha256'][:16]}")
            want = m["copies"][str(k)]["model_sha256"]
            got = (c["prov"] or {}).get("model_sha256")
            if got != want:
                bad.append(f"{name}: model sha256 {str(got)[:16]} differs from the manifest's copy {k} model {want[:16]}")
            validated = V["cells"][name]["blinds"]
            blinds = {s: float(b) for s, b in c["pairs"]}
            off = [s for s in PANEL if validated.get(str(s)) is None or float(validated[str(s)]) != blinds.get(s)]
            if off:
                bad.append(f"{label} {name}: per-deal blinds differ from the validated cell on {len(off)} deals "
                           f"(first {off[0]})")
    if bad:
        raise Refused(bad)
    cells = sources[0][1]

    # the pairing check against the pinned reference
    pinned = pinned_names(m)
    v2, ref = {}, {}
    ref_rows = read_greedy(data / "per_seed.csv")
    inputs[rel(data / "per_seed.csv")] = sha256_file(data / "per_seed.csv")
    for name, c in sorted(cells.items()):
        k, arm = c["copy"], c["arm"]
        blinds = {s: float(b) for s, b in c["pairs"]}
        r = m["copies"][str(k)]["refs"][arm]
        ident_p = data / "shop_baseline" / Path(r["folder"]).name / "identity.json"
        inputs[rel(ident_p)] = sha256_file(ident_p)
        try:
            ref_prov = ov.normalize_pinned(json.loads(ident_p.read_text()), r)
            ov.check_pair(name, c["prov"], r["name"], ref_prov, allow_pinned=pinned)
        except ov.ObsVersionError as e:
            bad.append(str(e))
        v2[(k, arm)] = blinds
        ref[(k, arm)] = {s: float(b) for s, b in ref_rows[r["name"]]}
    if bad:
        raise Refused(bad)

    # the statistic (plan section 6b): D per deal = mean over copies of (v2 + AO minus v1 + shopAO)
    panel = list(PANEL)
    lines = [f"manifest {rel(mpath)} verified (baseline commit {m['baseline_commit']}); validity PASS; "
             f"six identities equal {rel(epath)} (sha256 {esha[:16]}); cells from {', '.join(label for label, _ in sources)}"]
    diffs = []
    for k in COPIES:
        d = np.array([v2[(k, "AO")][s] - ref[(k, "AO")][s] for s in panel])
        diffs.append(d)
        x, y = np.mean([v2[(k, "AO")][s] for s in panel]), np.mean([ref[(k, "AO")][s] for s in panel])
        lines.append(f"copy {k}: {cell_name(v2_agent(k), 'AO')} {x:.3f} vs {ref_names(k)['AO'][0]} {y:.3f}; d {fmt(*ci(d))}; "
                     f"better {int((d > 0).sum())} / worse {int((d < 0).sum())} / same {int((d == 0).sum())}")
    mD, hD = copies_mean_ci(diffs)
    lower = mD - hD
    decision = decide(lower)
    lines.append(f"D (v2+AO minus v1 +shopAO, copies-mean per deal, {len(panel)} deals): {fmt(mD, hD)}")
    lines.append(f"D lower CI end {lower:+.6f}; the rule escalates only when it is strictly below {THRESHOLD}")
    lines.append("DESCRIPTIVE ONLY, not a rule: arm A, v2 shop04c_sK+ov2 minus v1 plain shop04c_sK (no AO), deal-paired")
    adiffs = []
    for k in COPIES:
        d = np.array([v2[(k, "A")][s] - ref[(k, "A")][s] for s in panel])
        adiffs.append(d)
        lines.append(f"   descriptive copy {k}: {cell_name(v2_agent(k), 'A')} minus {ref_names(k)['A'][0]}: d {fmt(*ci(d))}")
    lines.append(f"   descriptive copies-mean over 3 copies: {fmt(*copies_mean_ci(adiffs))}")
    lines.append("D mixes removed information, withheld public information, a different discard sample and inputs the "
                 "v1-trained weights never saw; it is not a measure of exploitation (plan section 6)")
    lines.append(f"DECISION: {decision}")
    return lines, decision


def cmd_verdict(a) -> int:
    out = resolve(a.out)
    if out.exists() and any(out.iterdir()):
        print(f"REFUSED --out {rel(out)} is not empty (a readout is never overwritten)")
        return 1
    inputs: dict[str, str] = {}
    lines = ["shop09 6b readout: obs v2 + AO minus the pinned v1 shop04c_sK+shopAO, blinds beaten, deal-paired"]
    try:
        body, decision = verdict(a, inputs)
        lines += body
        code = 2 if decision == ESCALATE else 0
    except (Refused, OSError, ValueError, LookupError, TypeError) as e:   # unreadable input is a refusal too
        lines += [f"REFUSED {r}" for r in e.reasons] if isinstance(e, Refused) else [f"REFUSED unreadable input: {e!r}"]
        lines.append("NO READOUT: refused before computing D (missing or invalid input never yields a decision)")
        code = 1
    text = "\n".join(lines) + "\n"
    print(text, end="")
    out.mkdir(parents=True, exist_ok=True)
    (out / "command.txt").write_text(shlex.join(["scripts/shop09_check.py", *a.argv]) + "\n")
    (out / "inputs.json").write_text(json.dumps(inputs, indent=1, sort_keys=True) + "\n")
    (out / "readout.txt").write_text(text)
    return code


# ------------------------------------------------------------------------------------------------ CLI
def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else list(argv)
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = p.add_subparsers(dest="cmd", required=True)

    def pinned_inputs(s):
        s.add_argument("--data", default=str(DEFAULT_DATA), help="data/jackdaw_<version> holding per_seed.csv and shop_baseline/")
        s.add_argument("--start-models", default=str(DEFAULT_START_MODELS))

    s = sub.add_parser("manifest")
    pinned_inputs(s)
    s.add_argument("--baseline-commit", required=True)
    s.add_argument("--out", default=str(DEFAULT_MANIFEST))
    s.add_argument("--overwrite", action="store_true")
    s = sub.add_parser("verify-manifest")
    pinned_inputs(s)
    s.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    s = sub.add_parser("expect")
    s.add_argument("--out", required=True, help="the expected-identities JSON to write")
    s = sub.add_parser("validity")
    s.add_argument("--expected", required=True, help="the JSON of `shop09_check.py expect` (the frozen pin)")
    s.add_argument("--results", nargs="+", required=True, help="results.json of rust_shop_panel.py --out DIR")
    s.add_argument("--seeds", type=int, default=len(PANEL))
    s.add_argument("--seed-offset", type=int, default=PANEL.start)
    s.add_argument("--json-out", required=True)
    s = sub.add_parser("verdict")
    pinned_inputs(s)
    s.add_argument("--manifest", default=str(DEFAULT_MANIFEST))
    s.add_argument("--validity", required=True, help="the JSON of `shop09_check.py validity`")
    s.add_argument("--expected", default=None, help="required: the expected-identities file validity used")
    s.add_argument("--results", nargs="*", default=[], help="required: results.json of the v2 panel run(s) validity examined")
    s.add_argument("--per-seed", default=None, help="optional cross-check: per_seed.csv holding the recorded v2 rows")
    s.add_argument("--baseline", default=None, help="shop_baseline folder of the v2 identities (default: beside --per-seed)")
    s.add_argument("--ownshop-name", default="+ownshop", help="arm A's folder suffix used by --record")
    s.add_argument("--out", required=True, help="readout folder (new or empty)")
    a = p.parse_args(argv)
    a.argv = argv
    return {"manifest": cmd_manifest, "verify-manifest": cmd_verify_manifest, "expect": cmd_expect,
            "validity": cmd_validity, "verdict": cmd_verdict}[a.cmd](a)


if __name__ == "__main__":
    raise SystemExit(main())
