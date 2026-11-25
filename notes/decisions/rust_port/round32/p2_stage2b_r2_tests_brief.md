# Stage 2b r2 tests-only brief: turn Sol's 2b review r2 into red tests

**Input.**
- The review: Sol's stage 2b code review r2, `notes/decisions/advisor/round32_p2s2b_code_review_sol_r2.md`. Its verdict
  is FIX on all three parts.
- The probes: `notes/decisions/rust_port/round32/facts/p2s2b_cr_sol2/probes.py`, with their outputs beside them.
- The code head: stage 2b code `e76e126d7`, with the frozen stage 2a at `cbbffa198`.

**Scope.** Every finding except the A8 item 3 pilot formula (`pilot_refusal_flip`). That one is with amendment A9,
whose council is running. Write nothing for it.

## What to write

1. **`tests/test_round32_p2_stage2b_r2.py`**, with one test per probe, named after the probe:

   | Finding | Probes |
   |---|---|
   | E7 | `pilot_bad_timing` |
   | T2 | `auc_interval_table` |
   | L7 | `nonmaximal_shrink`; also check `full_work_units` against the reproduced full manifest, and a receipt-backed shortfall's search |
   | L8 | `charge_binding`, `ledger_path`, `runtime_mismatch` |
   | L9 | `ledger_snapshot` |
   | L10 | `no_receipt_metadata`, `invalid_refusal_reason` |
   | L11 | `malformed_finished_records` |
   | L12 | `implementation_digest` |

   For each test:
   - assert the review's required behaviour as a property, and quote it in the docstring;
   - keep the genuine dispatcher-produced artifacts valid, as guards.
2. **L9 needs a new loader input:** the archived ledger prefix, as a file or as bytes. Define it in the test header as a
   `ledger_prefix` argument to `load`. The loader verifies the prefix's length and digest against the D log's recorded
   snapshot, and rederives the row count, the charge total and the timing charge row from the prefix bytes. Write a
   synthetic test that the frozen dispatcher's real ledger prefix passes. The source host path stays as metadata.
3. **Call 36** (CHANGE) is covered by L9.

## Rules

- **Red, for the right reason.** Every new test must fail at the current head because of the defect it names. Do not
  edit `scripts/`.
- **Existing tests.** Do not edit existing tests, except for setup-only changes that a new loader input forces. List
  each one.
- **Unsettled behaviour.** Where a required behaviour needs a reading that the review and the frozen texts do not
  settle, list it as "reading needed" with the options, and leave that case out.
- **Data.** Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- **Machine.** Linux, at most 4 cores. Do not use `/tmp`. Point `--basetemp` and `TMPDIR` under
  `jobs/round32_p2_stage2b_r2_tests/`.
- **Python:** `~/.cache/jdvenvs/py-rust023/bin/python`.
- **Git.** Commit only your own files, with `git commit -- <paths>`. A wiring child is working in the same tree on
  `scripts/round32_p2_campaign.py`. Do not push.

**Report:**
- the commit;
- the test count;
- a map from each probe to its test;
- each test's red reason;
- each setup edit;
- the "reading needed" list.
