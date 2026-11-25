# Stage 2b r1 fix brief: make the r1 and A8 tests green

**Goal.** Close Sol's stage 2b review r1 (`advisor/round32_p2s2b_code_review_sol_r1.md`, FIX on all three) and
implement amendment A8 v2 FROZEN. The work is done when these pass, with no assertion edited:
- `tests/test_round32_p2_stage2b_r1.py` (24, red at `f87613950`);
- `tests/test_round32_p2_stage2b_a8.py` (red);
- `tests/test_round32_p2_stage2b.py` (97) and `tests/test_round32_p2_load.py` (39), apart from the coordinator's
  rulings on A8 consequences, which are recorded in the campaign log before you start;
- every other Round 32 suite.

**Read first:**
- the review;
- A7 v3 and A8 v2, both FROZEN;
- the test reports `round32/p2_stage2b_r1_tests_report.md` and the A8 tests report;
- the stage 2b build report.

## Coordinator rulings on the r1 tests child's readings (binding)

0. **`Case` receipt.** A setup-only change to the loader tests' `Case`, so that it carries a complete receipt, is
   authorized.
1. **L6.** `load` takes the sample as a path or bytes. It hashes the bytes against the pin, then parses them (Sol: "Bind
   the sample bytes ... before parsing"). Keep an explicit synthetic-input path for tests.
2. **L2.** A shortfall verdict needs its disposition evidence:
   - "no prepared unit": the bound prepared manifest has no `ok` row;
   - "no fitting allocation": `choose_D` rerun on the receipt and the frozen allocation finds no fit.

   The loader takes the manifest, and refuses a shortfall that its evidence does not establish.
3. **L3.** Offline receipt checks use what the D log carries, including the ledger snapshot it records. They check that
   snapshot's rows and seconds against its own bytes (Sol 2a r2, D4). They use no live ledger.
4. **`bound` shape.** The shape of `bound` in `validate_unit` is the stage 2a fix child's definition. Use it as
   committed.
5. **E1, contributing frames.** A frame with no clear unit at all, whether allocated or zero-allocation, is excluded
   from pooled observed support and from pooled possible support.
6. **E1, observed support.** Observed pooled support counts only units in frames that have at least one allocated
   clear and one allocated loss. Zero-allocation units add positive-weight comparison bounds, but no observed support
   (A7 item 7).
7. **E6.** A worker row with no `host` field is not a usable timing source.
8. **T1.** Number formats and the label wording are your choice. List them as judgment calls.
9. **Receipt units.** The loader checks that the receipt's units are the first 20 passing full-cap units in the frozen
   order (A6 item 18). It uses the bound prepared manifest for this.

## Dependence on stage 2a

The stage 2a r2 fix child is adding `round32_p2_dispatch.validate_unit` and `round32_p2_dlog.verify_receipt`. Start
the loader parts only after those are committed; check `git log`. The estimator and table parts can start at once.

## Rules

- Do not edit stage 2a scripts, stage 1 files, the allocator or Phase 1 files.
- Edit existing tests only as ruling 0 and the logged A8-consequence rulings allow.
- Synthetic data only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores. Do not use `/tmp`; point `--basetemp` under `jobs/round32_p2_stage2b_r1_fix/`. Python:
  `~/.cache/jdvenvs/py-rust023/bin/python`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared. Do not push.

**Report.** Write the section "r1 fixes" of `round32/p2_stage2b_build_report.md`. It covers:
- the change made for each finding;
- each new judgment call;
- each test edit;
- the final counts.

## Coordinator rulings on the A8 tests (binding)

The A8 tests are `tests/test_round32_p2_stage2b_a8.py` (10 tests: 6 red, 4 guards; `0b11edf73`, `f325f1209`).

- **A8 consequence list: empty.** No existing "passes" assertion flips under item 1, so no existing test is edited for
  A8. Recheck this after your r1 fixes, because they can change which cells validate. If one does flip, stop and
  report. Do not edit the test.
- **Readings 1-3, 7 and 8:** accepted as the tests encode them:
  - `coverage[check]` is open and carries item 1's masses;
  - the reported direction and E stay on the validated cells;
  - only a sign that is not fixed adds a bank's mass;
  - the plausibility answer and the outside ceiling are unchanged by item 3;
  - "incomplete coverage" is among the reasons.
- **Reading 4:** a coverage-case cell whose lower contribution is zero or more is not in the worst case, since
  min(0, ·) = 0. Its loss mass is not counted.
- **Reading 6:** item 3's correction also applies to the winner-risk condition for eligibility. A7 item 12 applies W to
  "that same augmented lower endpoint", so the endpoint is E's lower bound plus the coverage-case correction plus the
  outside ceiling. Add a test for it in your own extra file, `tests/test_round32_p2_stage2b_r1_extra.py`.
