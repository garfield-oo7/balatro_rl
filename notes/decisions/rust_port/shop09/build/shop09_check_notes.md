# shop09_check.py and obs_version.py: design notes

Written on the Linux box by static reading only. No Python, pytest or build ran. Everything below is unverified until
`tests/test_shop09_check.py` passes on the Mac.

Files:
- `scripts/shop09_check.py`: subcommands `manifest`, `verify-manifest`, `validity`, `verdict`.
- `scripts/obs_version.py`: `check_pair`, `name_matches_provenance`, `normalize_pinned`, `versions`, `canonical_sha256`.
- `tests/test_shop09_check.py`: 25 tests on synthetic data, plus 1 real-data test that is skipped when the data is
  absent.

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
   - The verdict accepts either source or both. With both, they must agree deal for deal and in identity.
2. **The validity JSON is required by `verdict` and is bound to its inputs.**
   - It must be shop09's JSON, run on the panel, with status PASS and all six cells valid.
   - With `--results`, the sha256 of the results files must equal the ones the validity JSON read.
   - With either source, every cell's per-deal blinds must equal the validated cell's.
3. **Both arms are required.** An absent or invalid A cell refuses the verdict, even though the A arm is descriptive.
   Reason: the plan says "an invalid or incomplete cell halts the rule". On the per_seed route this needs the build's
   opt-in arm-A export: rows `shop04c_sK+ov2` and folder `shop04c_sK+ov2+ownshop`. The folder suffix is
   `--ownshop-name`.
4. **Exit codes.**
   - `verdict`: 0 KEEP_BASE, 2 ESCALATE_TO_OWNER, 1 refused. A refusal prints neither token and ends with
     "NO READOUT".
   - `validity`: 0 PASS, 1 INVALID RUN.
   - `manifest` and `verify-manifest`: 0 OK, 1 refused.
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
- **The six v2 cells are not required to share one `v2_digest`.** Plan section 5 treats a new digest as a new cache,
  so the build may want `validity` to refuse cells with differing digests. That check is not built.
- **Relative paths resolve against the repo root, not the working directory.** `shop08_check.py` resolves them
  against the working directory. Run the tool from the repo root, or pass absolute paths.
- **Unreadable input is refused.** A missing or garbled file, or a job without rows, prints `REFUSED unreadable
  input: ...` and saves the readout folder; it never yields a decision.
- `logs/shop01c_primary.py` and `shop08_check.py` do not call the validator yet. The reader map recommends it, but that
  was outside this task.
