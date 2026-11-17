# shop09_check.py and obs_version.py: design notes

Written on the Linux box; tests run on the Mac only. The Sol code r1 fixes (findings 1 and 2: choices 1, 2, 11-13)
passed `tests/test_shop09_check.py` on the Mac on 13 Nov 2026, from a scratch copy of the uncommitted worktree.

Files:
- `scripts/shop09_check.py`: subcommands `manifest`, `verify-manifest`, `expect`, `validity`, `verdict`.
- `scripts/obs_version.py`: `check_pair`, `name_matches_provenance`, `normalize_pinned`, `versions`, `canonical_sha256`.
- `tests/test_shop09_check.py`: 37 tests on synthetic data, plus 2 tests that are skipped when their inputs are absent:
  the real v1 references (`data/jackdaw_0.2.3`) and the real shop04c finals (`runs/`, for `expect`). On the Mac with
  `runs` linked to `~/jru/wt_launch/runs`, all 39 passed (Sol code r1 fixes, 13 Nov 2026).

## Choices

1. **Where the v2 cells are read from: `results.json` and `per_seed.csv`. The per-game JSONL cache is not read.**
   - `rust_shop_panel.run_job` writes `<out>/ckpt/<agent>_<arm><tag>.jsonl`. In that format:
     - agent and arm exist only in the file name;
     - chunks add `_partNofK` tags;
     - lines played under other thresholds can sit in the same file, and `run_job` filters them out on read.
   - Reading the JSONL would mean re-implementing that filter. `results.json` is the merged form, written once every job
     has finished, and it carries each job's agent, arm, identity and rows. So `--results` reads it, and accepts
     several files (one `--out` per arm is likely).
   - `--per-seed` reads the greedy rows written by `--record`. Each cell's provenance comes from
     `<baseline>/<folder>/identity.json`, with `model` and `thresholds` stripped (`record()` adds them).
   - The verdict always reads `--results`; `--per-seed` is an optional cross-check. With both, they must agree deal
     for deal and in identity, and each recorded identity must equal the expected identity.
   - **The per-seed-only route is removed (Sol code r1 finding 2).** On that route the verdict compared only the blinds
     against validity. A recorded folder from another run or build, with the same final blinds and another digest or
     model, was accepted as the validated cell, because equal final blinds do not tie the recorded rows to the run that
     validity examined. The results files are bound to validity by their sha256, so they are now always the source.
2. **The validity JSON is required by `verdict` and is bound to its inputs.**
   - It must be shop09's JSON, run on the panel, with status PASS and all six cells valid.
   - It must record the sha256 of the `--expected` file and each cell's `identity_sha256`. A validity JSON from
     before this change, or one with those fields removed, is refused.
   - The sha256 of the `--results` files must equal the ones the validity JSON read.
   - The sha256 of the `--expected` file must equal the one the validity JSON recorded.
   - With either source, every cell's per-deal blinds must equal the validated cell's, and its identity must hash to
     the validated cell's `identity_sha256`.
3. **Both arms are required.** An absent or invalid A cell refuses the verdict, even though the A arm is descriptive.
   Reason: the plan says "an invalid or incomplete cell halts the rule". For the `--per-seed` cross-check this
   needs the build's opt-in arm-A export: rows `shop04c_sK+ov2` and folder `shop04c_sK+ov2+ownshop`. The folder
   suffix is `--ownshop-name`.
4. **Exit codes.**
   - `verdict`: 0 KEEP_BASE, 2 ESCALATE_TO_OWNER, 1 refused. A refusal prints neither token and ends with
     "NO READOUT".
   - `validity`: 0 PASS, 1 INVALID RUN.
   - `manifest`, `verify-manifest` and `expect`: 0 OK, 1 refused.
5. **The decision.**
   - `decide(lower)` refuses a non-finite lower end. Only then does it return ESCALATE (`lower < -0.3`) or KEEP
     (`lower >= -0.3`).
   - It compares the unrounded `m - h`, which is printed to 6 decimals.
   - The CI matches `logs/shop01c_primary.py`: z = 1.96, ddof = 1, and the copies-mean is `np.mean(diffs, 0)`. A test
     loads that file and checks equality.
6. **The manifest is portable and deterministic.**
   - Paths are stored repo-relative, with no timestamp. A rebuild from the same inputs is byte-identical (tested).
   - Verification recomputes from `--data` and `--start-models` (default: the repo's) and the stored baseline commit,
     then names every differing field.
   - It never reads a model file and never calls git. `--baseline-commit` is only checked to be 7-40 hex characters.
   - An existing manifest is not overwritten without `--overwrite`.
7. **Arm-A correction applied.** The A reference is the plain greedy row `shop04c_sK` plus the folder
   `shop04c_sK+ownshopG0`. Building the manifest refuses if that folder's runs.csv (seed, blinds) pairs differ from the
   plain rows. The same check runs for the AO folder against the `+shopAO` rows.
8. **`normalize_pinned` binds by content, not by name.** Each manifest entry stores `identity_canonical_sha256`: the
   sha256 of the parsed identity.json as sorted, compact JSON. A provenance without versions is labelled v1/v1 only
   when its digest equals the entry's. The label also records `pinned: <name>`, which `check_pair` requires before it
   grants the cross-version exception.
9. **`check_pair` always refuses different `trained_obs_version`s**, even for pinned references. The spec only names
   eval versions. This pass compares v1-trained weights only, so the extra refusal costs nothing here. A later
   v2-trained comparison needs an amendment.
10. **Validity reuses `shop07_check.validity` by import.** It is name-agnostic (`shop07_check.py:173-203`). A
    KeyError from a malformed job becomes a named failure instead of a traceback. On top of it, shop09 adds these
    checks:
    - the v2 provenance fields;
    - the name/provenance match;
    - `model_sha256` is present;
    - AO's config appears in the AO cell only;
    - both cells of a copy were played by one model.
11. **The frozen expected identities (Sol code r1 finding 1).** Before this change, `v2_digest` was only checked to be
    non-empty, and AO's config only to be present. Six cells from different v2 builds, or six on an obsolete digest, or
    an AO cell with another rule config, passed validity and reached a decision.
    - `expect --out PATH` writes `{"tool": "shop09_check expect", "cells": {name: identity}}`. Each identity is
      `rust_shop_panel.identity(*rust_shop_panel.agent_row("shop04c_sK+ov2"), arm)`, exactly what the panel stores per
      job. The file is canonical (sorted keys, indent 1, trailing LF), so the same code and models give the same bytes
      (tested on the Mac). `rust_shop_panel` is imported only inside `expect`, so the other subcommands do not need the
      engine. `expect` hashes the model files; no other subcommand reads one.
    - The build runs `expect` once, last, from the frozen clean clone, commits the output as
      `notes/decisions/rust_port/shop09/expected_identities.json` and puts its sha256 in the pre-registration.
    - `validity --expected E` requires each job's identity to equal `E["cells"][name]` in canonical JSON. A difference
      is a cell failure naming the differing top-level keys (a key on one side only counts). So all six cells carry the
      pinned v2 digest, engine, flags, bell guard, recorder and AO config, and a new digest after an amendment cannot
      satisfy the old pin.
    - The expected file itself must name exactly the six cells and pass the same provenance checks (a v1 or
      contradictory pin is refused). A missing or malformed `--expected` still writes a non-PASS validity JSON, so an
      earlier PASS file at `--json-out` does not survive.
    - `identity_sha256` in the validity JSON is the sha256 of the identity as canonical JSON (sorted keys, compact,
      `obs_version.canonical_sha256`). The manifest's `identity_sha256` is different: there it hashes the file bytes of
      identity.json, and the canonical form is `identity_canonical_sha256`.
12. **`flags.obs_version` must equal `eval_obs_version`.** `provenance_failures` refuses an identity whose flag (the
    observation the games were played with) and label disagree, including a missing flag. Defence in depth: the expected
    identity already pins both.
13. **`verdict` requires `--expected` and `--results`, refused inside the tool.** They are not argparse-required, because
    argparse exits with code 2, which is the ESCALATE_TO_OWNER code, and writes no readout folder. A missing one is a
    refusal: exit 1, "NO READOUT", files saved. All reasons from coverage, the cross-check and the identity checks are
    collected and named together.

## Could not determine (the build must confirm)

- **The exact v2 provenance shape.** No `obs_version` code exists at 4217981. The tool follows the proposal in
  `blast/versioning_readers.md` 1.4: `identity["obs"] = {"eval_obs_version", "trained_obs_version", "v2_digest"}`.
  `obs_version.versions()` also accepts the same keys at the top level. If the build uses another block name or digest
  key, edit `OBS_KEY` / `V2_FIELDS` in `scripts/obs_version.py`, the only place they are named.
- **The arm-A export's names.** The tool assumes `record()` exports arm A of `shop04c_sK+ov2` as per_seed rows
  `shop04c_sK+ov2` and folder `shop04c_sK+ov2+ownshop` (the default `--ownshop-name`).
- **Engine evidence beyond identity.json.** The manifest pins each reference's `engine` fields (version, wheel,
  wheel_sha256) and the baseline commit. It does not pin the recording commits, 0e0ea68 (G0) and d890475 (AO), which
  would need git. The pre-registration should name them.
- **The real manifest has not been generated.** It must be built and committed on the Mac, for example:
  `.balatro/bin/python scripts/shop09_check.py manifest --baseline-commit <commit>` (default output
  `notes/decisions/rust_port/shop09/v1_reference_manifest.json`), then `verify-manifest`.
- **The real expected-identities file has not been generated.** The build runs `shop09_check.py expect --out
  notes/decisions/rust_port/shop09/expected_identities.json` last, from the frozen clean clone (see choice 11). Its
  digest depends on the v2 code at that commit, so it must be regenerated after any v2 change before the freeze.
- **Relative paths resolve against the repo root, not the working directory.** `shop08_check.py` resolves them
  against the working directory. Run the tool from the repo root, or pass absolute paths.
- **Unreadable input is refused.** A missing or garbled file, or a job without rows, prints `REFUSED unreadable
  input: ...` and saves the readout folder; it never yields a decision.
- `logs/shop01c_primary.py` and `shop08_check.py` do not call the validator yet. The reader map recommends it, but that
  was outside this task.
