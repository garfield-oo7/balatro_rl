# Stage 2b r1 tests-only brief: turn Sol's 2b review into red tests

**Input.** Sol's code review of stage 2b, `notes/decisions/advisor/round32_p2s2b_code_review_sol_r1.md`, has the verdict
FIX on the estimator, the table and the loader. Its probes are in
`notes/decisions/rust_port/round32/facts/p2s2b_cr_sol1/probes.py`. The code head under test is `6bba67463`.

**Scope.** Every finding except `validation_drop_pass` and the failure-veto question. Those two go to amendment A8,
whose council is running. Write nothing for them.

## What to write

1. `tests/test_round32_p2_stage2b_r1.py`: one test per named probe, with the probe's name.
   - **Estimator E1:** `unpaired_support`.
   - **Estimator E2:** `pooled_reason`, `pooled_e_floor`, `fixed_auc_mass`.
   - **Estimator E3:** `ignores_descriptor`.
   - **Estimator E4:** `net_point`.
   - **Estimator E5:** `voucher_unknown`, `cash_caveat_scope`.
   - **Estimator E6:** `wrong_worker_host`.
   - **Table T1:** `markdown_data`.
   - **Loader L1:** `missing_exit_list`, `wrong_exit_list_type`.
   - **Loader L2:** `bogus_shortfall`, `inconsistent_shortfall`.
   - **Loader L3:** `absent_implementation`, `wrong_receipt_digest`.
   - **Loader L4:** `foreign_pair_token`, `incomplete_cell_records`, `incomplete_arm_flags`, `wrong_document_cells`.
   - **Loader L5:** `optional_keys`.
   - **Loader L6:** `sample_unbound`.

   Each test asserts the review's required behaviour as a property. Quote the required-behaviour sentence in its
   docstring. Where it is cheap, add a second member that varies the example.
2. The call rulings that change behaviour are calls 8, 11, 22, 24 and 29. Cover each with a test where the finding
   above does not already cover it.
3. **Stage 2a dependence.** The stage 2a dispatcher is in review round 2. Its unit validator (D6) and its receipt and
   D-log provenance (D4) will change. Write the L3 and L4 tests against a portable validator interface:
   `round32_p2_dispatch.validate_unit(doc, bound)` and `round32_p2_dlog.verify_receipt(receipt, dlog)`. Define the
   interface in the test header. The stage 2a fix child will provide these functions. If the stage 2a r2 tests
   (`tests/test_round32_p2_stage2a_r2.py`, when it lands) already define a different name, use theirs and say so.

## Rules

- **Red now, for the right reason.** Do not edit `scripts/`. Do not edit `tests/test_round32_p2_stage2b.py`, except
  where a Sol ruling explicitly changes an expected value. List each such change.
- **Reading needed.** If a required behaviour needs a reading that the review and the frozen texts do not settle, list
  it as "reading needed" with options, and leave it out.
- **Data.** Use synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- **Machine.** Linux, at most 4 cores. Do not use `/tmp`. Use `--basetemp` under `jobs/round32_p2_stage2b_r1_tests/`,
  never under `notes/`. Python: `~/.cache/jdvenvs/py-rust023/bin/python`.
- **Git.** Commit only your files, with `git commit -- <paths>`. The worktree is shared. Do not push.

**Report:**
- the commit;
- the test count;
- a map from each finding to its tests;
- the red reasons;
- any change to existing tests;
- the "reading needed" list.
