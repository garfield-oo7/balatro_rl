# Stage 2b r1 tests-only report: Sol r1 as red tests

Brief: `p2_stage2b_r1_tests_brief.md`. Review: `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md`. Code
head: `6bba67463`. `git diff --stat 6bba67463 -- scripts/` and `git status --short scripts/` are both empty at this
commit, so no script has changed since the reviewed head. `validation_drop_pass` and the failure veto are left out,
because they belong to A8.

## Counts

| File | Tests | New | Red at head |
|---|---|---|---|
| `tests/test_round32_p2_stage2b_r1.py` | 24 | 24 | 24 |
| `tests/test_round32_p2_load.py` | 39 | 0 | 0 (one setup change, below) |
| `tests/test_round32_p2_stage2b.py` | 97 | 0 | 0 (not edited) |

Run: `~/.cache/jdvenvs/py-rust023/bin/python -m pytest tests/test_round32_p2_stage2b_r1.py --basetemp
jobs/round32_p2_stage2b_r1_tests/tmp` (about 45 s on 4 cores). All three files together give 24 failed and 136
passed.

Each test runs every member before it fails, so the failure message lists every failing member. A member marked
"guard" passes at this head. It stops a fix that refuses too much or drops a kept behaviour. No guard or fixture check
fails at this head.

## Interface

- **Unit validator.** `round32_p2_dispatch.validate_unit(doc, bound) -> None`, which raises ValueError.
  - This is the name in the stage 2a r2 fix brief (`p2_stage2a_r2_fix_brief.md`, lines 46-52), which came after the
    r2 tests.
  - The r2 tests test D6 through `unit_problems`, which the loader calls now.
  - The tests never build `bound`. The L4 tests go through `load`.
- **Receipt validator.** `round32_p2_dlog.verify_receipt(receipt, dlog) -> None`, the name in both briefs.
  - `verify_dlog` reads the current host, the current tree and the live ledger, so it is not the portable check.
- **Loader fixture.** Every loader test uses `_case`. This is `Case` with these changes, so a stricter receipt check
  cannot turn a test green by refusing the fixture:
  - a complete timing receipt with a wall time of 300 s;
  - D, the forecast and the caps set to what `choose_D` gives for that receipt (D 32 at the full caps, forecast
    720 s, remaining cap 900 s of 1000 s);
  - a ledger record charging 100 s, at a path that does not exist.

  Each loader test first checks that the unmutated case loads.
- **Seam.** The loader must look both validators up on their modules at call time, so that `patch.object` reaches
  them. A `from ... import` would not.
- **Interface tests exercised.** At this head the two interface tests stop at "not built". I ran their bodies against
  a throwaway stub (`jobs/round32_p2_stage2b_r1_tests/stub/r1stub.py`, git-ignored, never under `scripts/`). The stub
  exposes both validators: the receipt check runs `check_receipt` and compares the digest, host and identity, and the
  loader calls both. With it, the two interface tests and both L3 tests pass.

## Finding-to-test map and red reasons

| Finding or call | Test | Red reason at head |
|---|---|---|
| E1; calls 3, 14 | `test_unpaired_support` | The probe's K1 passes with pooled loss support 10. A loss-only K2 frame changes K1's pooled AUC interval from [0.670, 1] to [0.6875, 1], because its deal enters the union. |
| E2; calls 8, 15 | `test_pooled_reason` | The validation check is open with zero mass and no "reconstruction gap". The reason names no pooled or own-label support clause. |
| E2; call 15 | `test_pooled_e_floor` | The E floor check has gap mass 0 (want 1). In the dedup member it has 1 (want 2). |
| E2 | `test_fixed_auc_mass` | The fixed validation check shows no mass for K2's refused clear. |
| E3; call 22 | `test_ignores_descriptor` | A changed descriptor token raises "document token differs from the bound descriptor". |
| E4 | `test_net_point` | `net` has no `estimate` in any of the 3 worlds. |
| E5 | `test_voucher_unknown` | No `unknown` key when every loss unit has a voucher. |
| E5; call 11 | `test_cash_caveat_scope` | The cash caveat rides on "direction mismatch". |
| E6; call 24 | `test_wrong_worker_host` | Foreign-host rows are priced (240). In the mixed member each unit has a bound-host row and a later foreign row; it gives 3750 (want 240). |
| T1 | `test_markdown_data` | All 7 labels are missing. An unavailable world prints "None" in 4 places. |
| L1 | `test_missing_exit_list`, `test_wrong_exit_list_type` | `missing` absent, None, false, {}, "" or 0, and `finished` as an object, all load. |
| L2 | `test_bogus_shortfall` | "false", "true", 0, 1 and None each give a shortfall verdict. |
| L2 | `test_inconsistent_shortfall` | A flag flipped on a D = 32 log, or flag and D flipped, gives a shortfall verdict. So does the documented form with a changed allocation or a wrong allocation digest. |
| L3; call 29 | `test_absent_implementation` | A null, empty or string identity loads. |
| L3; call 29 | `test_wrong_receipt_digest` | A receipt changed after hashing loads. So do receipt workers, host, D or `complete` that differ, with the digest recomputed. |
| L3, brief item 3 | `test_portable_receipt_validator` | `round32_p2_dlog.verify_receipt` does not exist. |
| L4, brief item 3 | `test_portable_unit_validator` | `round32_p2_dispatch.validate_unit` does not exist. |
| L4; call 22 | `test_foreign_pair_token` | A foreign pair token, or another unit's token, loads. |
| L4 | `test_incomplete_cell_records` | These load: empty results in every arm, a null record, an outcome outside its domain, a save that is not a boolean, a record with no reason key. |
| L4 | `test_incomplete_arm_flags` | These load: missing flags (one arm, the control, or every arm), a missing `refused_rr78` or `face_down`, a missing `exit_cash`. |
| L4 | `test_wrong_document_cells` | A document cell list that is wrong, empty or absent loads. |
| L5 | `test_optional_keys` | Rows without `units` are refused: "selected unit keys differ". |
| L6 | `test_sample_unbound` | A weight changed to 20, or an extra row, loads under the same pin. |

Calls 8, 11, 22, 24 and 29 are covered by the tests named in their rows. They need no tests of their own.

## Changes to existing tests

1. **`tests/test_round32_p2_load.py::test_timing_shortfall_gives_every_roster_rule_the_shortfall_reason`.** I changed
   the setup only. The D log is now the documented no-fitting-allocation form:
   - a complete receipt with wall time 1e9;
   - D, caps, forecast and units digest are None, with `order` [] and `work_units` 0.

   The old setup flipped the flag on a scoring log, which L2 now requires the loader to reject. The assertions are
   unchanged, and the test passes at this head.

There are no other edits, and `tests/test_round32_p2_stage2b.py` is untouched.

## Readings taken (asserted)

1. **E2.** The test asserts what the probe asserts, plus the cell name:
   - the reason holds "pooled", "support" and "A8-Boss";
   - in the own-label member it holds the whole word "own", "support" and "A8-Boss".

   Case, hyphens and underscores are ignored. Call 8's format is checked with `test_round32_p2_stage2b._reasons`.
2. **E5.** The `unknown` voucher row is always present, as in the probe. Its `cash_diff` is not asserted.
3. **E6.** The bound host is `out["timing"]["host"]`, which the loader sets from the D log.
4. **L3 spy.** The loader calls `verify_receipt` at least once, and every call is on the D log's receipt. A fix may
   verify both copies of the D log.
5. **L6.** The test uses the probe's seam: `load` gets parsed rows, and the pin is taken over those rows written as
   tab-separated text (header from the row keys, "\n" line ends). See reading needed 1.

## Reading needed (left out)

0. **`Case` in `tests/test_round32_p2_load.py` collides with the L3 fix.** `Case._dlog` builds a receipt with two
   keys (`implementation`, `host`). A correct `verify_receipt` refuses it. Then every existing loader test that
   expects `Case` to load goes red, and its rejection cases pass for the wrong reason. I left `Case` alone, because
   Sol's probes import it and stage 2a D4 may still change what a valid receipt is. Options:
   - (a) authorize the fix child to make a setup-only change to `Case._dlog`, copying `_case` in the r1 file: a
     complete receipt whose `choose_D` result is the D log's. This is the same kind of ruling as stage 2a
     coordinator ruling 1.
   - (b) L3 accepts a partial receipt. This contradicts the review.

   I recommend (a).

1. **L6 seam.** The pin `inputs.lists.sample` is the sha256 of the file bytes, but `load` takes parsed rows. Options:
   - (a) `load` writes the rows back out as the probe does. The test is written this way. It breaks if the real
     file's column order or line ends differ.
   - (b) `load` takes the sample bytes or path, then hashes and parses them itself.
   - (c) `main` hashes the file, and `load` trusts what it is given.

   I recommend (b), with a setup-only change to `test_sample_unbound`.
2. **L2 dispositions that need more inputs.** Two checks are left out:
   - Refuse a no-receipt shortfall when the units file has rows with ok=true. This needs the full-cap units file, which
     a shortfall does not write.
   - Refuse a receipt shortfall whose receipt would fit at some D. This needs `choose_D` to be run again from the
     receipt, the remaining cap and the frames.

   Options: check both, or check the documented form only. The tests check the form, the boolean flag and the frozen
   allocation.
3. **L3 against stage 2a D4.** `_case` hand-builds its receipt, and its ledger record points at a missing file. The
   reading taken: `verify_receipt` checks only what the D log carries, because the review says to avoid live-ledger
   comparisons. If D4 requires the ledger bytes offline, the fixture needs the genuine timing pattern from the r2
   tests. Options: (a) offline checks use only the D log; (b) the ledger bytes become a pinned loader input.
4. **The shape of `bound` in `validate_unit`.** It is not built here. When it is fixed, a direct unit test can be
   added.
5. **E1 pooled *possible* support.** Should a frame with no unit of one label also be left out of pooled possible
   support? A7 item 2 ("A frame with no eligible unit for a required label cannot gain that label through coverage")
   suggests yes. The probe asserts observed support only, so possible support is not asserted.
6. **E1 with zero-allocation clears.** Is a frame whose only clears are zero-allocation units a contributing frame for
   pooled *observed* loss support? The review keeps their positive-weight comparisons but does not say. Not tested.
7. **E6 worker rows without a `host` field.** Are they usable or not? Not tested.
8. **T1 text.** Number formats and the wording for "counted refusal flags" are not settled. Only labels are asserted,
   plus the absence of "None".
9. **Receipt units.** Must the loader check that the receipt's units are the first 20 passing full-cap units? This is
   D4's binding. On a shrink the units file holds the scoring units, not the timing units. Not tested.
