# shop10 review-diff r1: disposition of the findings

14 Nov 2026. Findings: `review_diff_r1_spec.md` (Spec 1-9) and `review_diff_r1_standards.md` (bugs 1-3, judgement
calls, RL smells). Fixes in four commits on `jackdaw-rust-upgrade`:

| Commit | What |
|---|---|
| `f8e67f1` | `scripts/shop10_check.py` and `tests/test_shop10_check.py`: pin chain, record guard, the final readout in stage two, `parse_attempt`, R4 |
| `ecb1c90` | `scripts/shop10_mac_lanes.sh`, `tests/test_shop10_lanes.py`, `build/smoke_check.py`: the nrec0 refusal and the final readout record |
| `40da236` | `build/idsmoke.sh`: `--smoke`, refusal steps judged on their message, the negative edit as a loop |
| `69dc70c` | docstrings of `scripts/obs_version.py` (and its `DIGEST` constant) and `scripts/rust_shop_panel.py` |

The Linux box ran git and edits only. The Mac ran the tests in a fresh clone (`~/jru/shop10_work/devFix`) at
`69dc70c`: the clone was clean, and `runs/jackdaw_0.2.3+scoreapi.597d581` was a read-only symlink into
`~/jru/wt_launch`. That checkout stayed at `4bbcc87` and clean.

| File | Interpreter | Result | Before (A, B reports) |
|---|---|---|---|
| `tests/test_shop10_lanes.py` | `~/jru/shop10_work/module/venv/bin/python` | 62 passed | 59 passed |
| `tests/test_shop10_check.py` | `~/jru/venvs/py-rust023/bin/python` | 72 passed | |
| `tests/test_shop10_registry.py` | same | 8 passed | |
| `tests/test_shop09_check.py` | same | 40 passed | |
| `tests/test_shop09_versioning.py` | same | 25 passed | |

The four `py-rust023` files total 145 passed. B reported 132 at `1940c35`; the count just before these commits was 133,
so these fixes add 12 tests there and 3 in the lane file. (133 is 145 minus the 12 new tests, not a separate run.) No
test was skipped.

Order of work: the brief asked for tests first. I wrote the code and the tests in the same pass, then ran the
mutation checks below to show that each new behaviour test fails without its fix.

`/bin/bash -n` (bash 3.2.57) passes on the lane script and on `idsmoke.sh`.

Mutation checks, made in devFix before the commits and then reverted:
- With the duplicate-key check off, the two duplicate-key tests fail.
- When the readout uses `--expected`'s cells instead of the derived chain, the not-derived test fails.
- With `record_guard` skipped, the record-guard and not-derived tests fail.
- With the lane's nrec0 refusal off, its lane test fails.

The stage-one pins did not change. `pins.sha256` is still
`3bf6a1cce4aec7871fb72c209a0f0817824a503e026769cd53d7139cefa59e74`, and `test_committed_stage_one_pins_verify` passes.

## Spec axis

| Finding | Disposition | Where and how tested |
|---|---|---|
| 1. Pin chain not closed | **FIXED** `f8e67f1` | See note 1 below. Tests: `test_a_tampered_stage_one_pin_refuses_every_later_step[shop10v_templates.json]`, `[shop08c_expected.json]` (finals, validity, record and the readout each refuse); `test_an_expected_file_not_derived_from_the_pins_refuses` (three cases, note 1); `test_readout_refusals` r5/r6 now reach the reference check through the pin verification. |
| 2. `record` accepts a non-panel or smoke validity | **FIXED** `f8e67f1`, `40da236` | See note 2 below. Tests: `test_record_guard_production_needs_the_panel_and_the_finals_file`; `test_record_from_the_validated_bytes` (needs the engine: production refuses the smoke validity, and `--smoke` records it into a temporary folder); `test_an_expected_file_not_derived_from_the_pins_refuses` (a production record refuses a file that is not derived from the pins). |
| 3. The lane allows an attempt when nrec0 > 0 | **FIXED** `ecb1c90` | The lane refuses when `manifest.recoveries` is non-empty, before it writes the attempt file and before the spawn. Test: `test_a_manifest_that_already_records_a_recovery_is_refused_before_the_attempt`. |
| 4. Final S1-S3 readout not guaranteed | **FIXED** `ecb1c90`, `f8e67f1` | See note 3 below. Tests: `test_a_fresh_copy_trains_on_v2_and_passes_every_gate` (the record and its `exit 0`); `test_the_final_stop_readout_is_recorded_and_never_stops_the_copy[3]`, `[2]`; `test_finals_requires_the_final_stop_readout` (4 cases); `test_finals_reports_a_fired_final_readout_without_judging_it`. |
| 5. Freeze, regression and Sol reviews pending | **NO CHANGE** | These are later build steps (plan 4.4-4.6), not a code defect. |
| 6. New stop: the fired rollout gate | **NO CHANGE** | Traces to Sol r3 finding 6 and is stricter than the spec. Disclose it in the pre-registration. |
| 7. Launcher extras | **NO CHANGE** | Each extra is stricter than the spec. Disclose them in the pre-registration. |
| 8. New `record` subcommand | **NO CHANGE** | It replaces `--record-from` and binds the record to validity's sha256; it is now also bound to the panel and the pin chain (Spec 2). Disclose it in the pre-registration. |
| 9. A shop09 test was edited | **NO CHANGE** | The plan's registry row requires the edit. It is disclosed in `B_report.md` deviation 2. |

Notes on the fixes:

1. **The pin chain (Spec 1).** `require_pins` (the `verify-pins` check) runs first in `finals`, `expect-smoke`,
   `validity`, `record` and `readout`. Each of them reads a pin file only when its bytes still have the pins.sha256
   hash (`load_pinned`). The finals file now records the sha256 of the shop08c file, of the templates file and of
   `pins.sha256`. `chain_expected` derives the 12 expected identities from the verified pins and the finals file's
   recorded final.zip hashes. The readout refuses a finals file whose recorded hashes or cells differ from that
   derivation. The capability's `expected` is the derivation, not `--expected`. Validity adds only the pin
   verification: the chain check sits in the readout and in a production record, so validity's per-cell failures are
   unchanged.

   The not-derived test has three cases, and validity passes in each:
   - a shop08c cell changed in the expected file;
   - the expected file records hashes other than pins.sha256's, one case each for the templates file, the shop08c file
     and pins.sha256;
   - a final.zip hash that does not match the cells.
2. **The record guard (Spec 2).** A production `record` (the default) needs a validity over exactly 100000-100299
   (`load_validity(panel=True)`). It also needs validity's expected file to be a `finals` file: unchanged since
   validity (sha256) and derived from the verified pins. A smoke record needs `--smoke` and refuses a `--data-out` that
   resolves to `data/jackdaw_0.2.3`, given as a relative or an absolute path. Every refusal comes before the engine
   import and before any write. `idsmoke.sh` now passes `--smoke`.
3. **The final S1-S3 readout (Spec 4).** The lane writes the check's JSON line and then `exit N` to
   `RUN_sK.gates/stop_sK_final.readout`, and still appends the JSON line to `logs/shop10/checks.jsonl`. The readout
   never stops the copy. `lane_done` needs the file to exist and ignores its value. Stage two (`finals`) requires the
   file for each copy and accepts `exit 0` (no rule fired) or `exit 3` (a rule fired), each with a JSON object line. It
   prints the readout in the report on its own line ("a readout, not a gate"). A missing file, any other exit (a broken
   check) or no JSON line refuses, because then the mandatory readout does not exist. The remedy for a broken check is
   to rerun it by hand under an amendment.

   The lane does not retry exit 4: no file under `scripts/` exits with 4 (grep), and `shop02_checks.py main` exits
   0 or 3, or 1 on a traceback. `build/smoke_check.py` also requires the record.

   Requiring JSON and exit 0 or 3 goes beyond the brief, which asked only that stage two require the file and report
   it. The stricter rule matches the real check's behaviour; I confirmed this read-only on the Mac before keeping it.
   - The lane smoke's `logs/shop10/checks.jsonl` holds a JSON stop line for each copy's final call (s1 and s3 at
     3,105,792, s2 at 3,105,392), and its `checks.err` is empty.
   - At production scale, the shop08 lanes' `~/jru/wt_launch/logs/shop08/checks.jsonl` holds the final calls of
     shop08r_s1-s3 at START + 1,000,000, with an empty `checks.err`.

   If the build thread prefers the brief's looser wording, a one-line change in `final_readout` relaxes it.

## Standards axis

| Finding | Disposition | Where and how tested |
|---|---|---|
| Hard violations | **NO CHANGE** | None were found. The edited shell scripts stay bash 3.2 (`/bin/bash -n` on the Mac). |
| Bug 1: idsmoke negative popped a key that does not exist | **NO CHANGE** | Already fixed in `2fcfae2`. `40da236` rewrites the same edit as a plain loop (the "mysterious code" item). |
| Bug 2: idsmoke expected-refusal steps fail open | **FIXED** `40da236` | `refusal NAME RC FILE MESSAGE` writes PASS to STATUS only for a non-zero exit with the specific message (`REFUSED validity was not run on the panel`; `the registry says trained on obs v2 but the training manifest says v1`); anything else is FAIL. There is no automated test (it is a Mac harness), and the harness was not rerun (see "Not done"). |
| Bug 3: `parse_attempt` keeps the last of a repeated key | **FIXED** `f8e67f1` | A repeated key (the `attempt` key included) returns {}, so the binding fails. The "listed milestones" case now replaces the list instead of appending a second key. Tests: `test_parse_attempt_refuses_duplicate_keys`; `test_finals_recovery_refusals[duplicate attempt key]` (a second, valid list appended to the lane's line refuses). |
| No panel guard in `record` | **FIXED** `f8e67f1` | Same fix as Spec 2. |
| Speculative Generality: the JSON branch of `parse_attempt`, the `"copy" in at` check | **FIXED** `f8e67f1` | Both are removed, along with `attempt_failures`'s unused copy argument. `test_parse_attempt_refuses_duplicate_keys` asserts that a JSON attempt gives {}. |
| `obs_version.py` docstring drift (three items) | **FIXED** `69dc70c` | The docstring now says `versions()` and `split_name()` return None by design and that the checks turn None into a refusal. The import line lists `CrossTrained`, `check_cross_trained` and `split_name`. A new `DIGEST` constant replaces the `"v2_digest"` literals in `obs_version.py` (`check_cross_trained`) and in `shop10_check.provenance_failures`. The "only place" claim is corrected: readers go through the constants, and the writers (`rust_shop_panel.identity()`, frozen `shop09_check.py`, validity's output) keep the literals. |
| `rust_shop_panel.py` docstring omits the `identity()` refusal | **FIXED** `69dc70c` | A new bullet: a manifest-bound (shop10v) model is refused unless the registry and the training manifest agree; nothing is added to the identity. This is a docstring change only. `rust_shop_panel.py` is not a V2_SOURCES file and is in no freeze list. |
| Shotgun Surgery (five places say shop10v is v2-trained) | **DEFERRED** | A refactor; the brief excludes it. The five places agree today, and `test_shop10_registry.py` and the capability tests pin them. |
| Duplicated Code (three name parsers; MODULE, NATIVE_TREE and DIGEST in four files; the launcher and smoke preflight loops) | **DEFERRED** | A refactor; the brief excludes it. |
| Mysterious code: idsmoke line 28 | **FIXED** `40da236` | The edit is now a plain `for` loop over the launch and recovery entries. |
| Out of scope: macOS `._*.json` files | **NO CHANGE** | Already removed in `566dab1`; `git ls-files notes/decisions/rust_port/shop10/build/idsmoke` lists none. |
| RL smell: missing counters print as 0 | **FIXED** `f8e67f1` | R4 `count()` prints `missing (n of N rows)` for an absent counter; this covers exposure, masked_taken, dead_end, steps and AO's rule_swaps (arm A prints `n/a (arm A)`). Test: `test_diagnostics_print_missing_never_zero`. |
| RL smell: nothing checks `exposure_*` | **NO CHANGE** | The plan's validity list has no exposure condition, and R4 is descriptive. A missing counter now shows as missing instead of 0. A validity gate on exposure would be a plan change for the owner or the advisor. |
| RL smell: `mean blinds` in a "no CIs" section | **FIXED** `f8e67f1` | The line now reads `mean blinds (descriptive, no CI)`; covered by `test_diagnostics_print_missing_never_zero`. |

## Effects on other threads

- **CLI.**
  - `finals`, `expect-smoke` and `validity` gain `--data` (default `data/jackdaw_0.2.3`).
  - `record` gains `--pins-dir`, `--data` and `--smoke`.
  - `record --data-out` now resolves against the repository root, like every other path argument of the tool,
    instead of the current directory.
  - Production commands are otherwise unchanged. The pre-registration draft (`../preregistration.md`, lines about
    `finals`, `validity`, `record`) should name `--smoke` for smoke records and the new required gate file.
- **Stage two** now needs `RUN_sK.gates/stop_sK_final.readout`. The lane smoke runs and `B_finals_on_smoke_runs.txt`
  predate it, so `finals` on those smoke runs would now refuse with "final S1-S3 readout ... missing".
- **The finals file** now records `pins.sha256`'s hash under `pins`.
- **B_report's 4.3a command list** no longer works as written: `record` of a smoke validity now needs `--smoke`.
  `idsmoke.sh` supersedes it. The 4.3a identity smoke must be rerun at the new commit.
- **Beyond the brief:**
  - the `smoke_check.py` requirement;
  - `record --data-out` resolving against the repository root;
  - the strict exit 0/3 rule for the final readout (note 3).

## Not done

- Neither the identity smoke (`idsmoke.sh`) nor the lane smoke was rerun. The committed `idsmoke/` outputs and
  `lane_smoke.md` describe the code before these fixes. The plan 4.4 dry run and the 4.5 clean-clone regression at the
  candidate freeze commit will exercise the new code.
- The deferred refactors are listed above.
- Mac paths this work created, all outside `~/jru/wt_launch`, for the cleanup at close:
  - `~/jru/shop10_work/devFix`;
  - `~/jru/shop10_work/shop10F.bundle`;
  - `/tmp/fixlogs`, `/tmp/s10_new.py` and `/tmp/lane_new.sh`.
  On the Linux box: `/tmp/shop10F.bundle`, `/tmp/idsmoke_new.sh`, `/tmp/ov_head.txt`, `/tmp/s10_edit.sed`.
