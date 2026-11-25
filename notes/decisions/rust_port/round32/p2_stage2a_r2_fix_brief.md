# Stage 2a r2 fix brief: make the r2 tests green and build the loaders

**Goal.** Close Sol's stage 2a review r2 (`notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md`). Its verdict is
FIX on both stages. The work is done when all of these pass at your final head, with no assertion edited:

| Tests | Count |
|---|---|
| `tests/test_round32_p2_stage2a_r2.py` (red at `b009b659d`) | 17 |
| `tests/test_round32_p2_writers.py`, including 6 loader tests (red) | 15 |
| `tests/test_round32_p2_stage2a.py` | 40 |
| `tests/test_round32_p2_stage2a_r1.py` | 26 |
| `tests/test_round32_p2_stage2a_r1_extra.py` | 9 |
| The other Round 32 suites | unchanged |

The tests report is `round32/p2_stage2a_r2_tests_report.md`.

**Read first:** the review, the tests report, the tests' headers, the r1 fix brief's rulings (`p2_stage2a_r1_fix_brief.md`)
and the frozen texts (A6, A5, A4, A3; plan v4 sections 4.2, 6.2-6.6, 9 and 10).

## Coordinator rulings on the tests child's "reading needed" items (binding)

1. **Option (a).** Setup-only edits are authorized wherever a fixture builds a D log by hand or relies on an uncharged
   receipt. These sites are named:
   - the four D-log tests in the writers file;
   - the r1 `_bound_setup` users;
   - the two tests in the r1 extra file;
   - every `_cli` run, and the stage 2a resume test.

   Switch these fixtures to the r2 `_genuine` pattern: a real timing launch on the run's own ledger, then `write_dlog`.
   The ledger assertions that count rows may count run-mode rows only. Fix `extra._trade_docs` in one line so the last
   row's scripted exclusions match. Change no assertion beyond that. List every edit.
2. **`verify_dlog` refuses a D smaller than the largest D that fits** (plan 6.6: "D is then the largest of 256, 128,
   64, 32 whose forecast ... fits"). The shrink path follows A6 item 3.
3. **An isolation failure stops Phase 2** (A6 item 20). It bars every further Phase 2 launch on that host ledger, in
   the same output folder or a new one, and the exit marker names it. A crash that is not an isolation failure leaves
   the run interrupted, and the run may resume.
4. **The disk cap is held at the first launch's value.** A raised `--disk-cap-bytes` on resume is refused.
5. **An out-of-scope kind (a) exit that carries RR78 facts is refused at admission.** A kind (a) point carries RR78
   facts only at an in-scope exit (Sol r2, A5).
6. **One pinned host ledger.** `write_dlog` and the launcher refuse a ledger at any path other than the pinned one,
   even a byte-identical copy.

## Portable validators for stage 2b

The stage 2b results loader (`scripts/round32_p2_load.py`) must validate the accepted artifacts on another machine,
without the current source tree or host (Sol 2b r1, L3 and L4). Expose two pure functions and use them inside your own
checks:
- `round32_p2_dispatch.validate_unit(doc, bound) -> None` raises ValueError on any D6 violation.
- `round32_p2_dlog.verify_receipt(receipt, dlog) -> None` covers the D4 receipt and D-log provenance that can be checked
  offline.

A stage 2b tests child is writing tests against these names. Keep the names and signatures.

## Loaders

Build `scripts/round32_p2_loaders.py` (`Pins`, `PinError`, `docs_of`, `units_of`) against the writers header and the
review's "Coordinator rulings and loader contract" bullets. Test it on synthetic pinned artifacts only. The coordinator
runs it on real Phase 1 data after review round 3.

## Rules

- Do not edit the r2 test file, or the assertions of any test. Test edits are limited to ruling 1.
- Do not edit stage 1, the allocator, Phase 1 files, or stage 2b's `round32_p2_estimate.py`, `round32_p2_table.py` and
  `round32_p2_load.py`.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`.
- Linux, at most 4 cores. No `/tmp`: point pytest's `--basetemp` under `jobs/round32_p2_stage2a_r2_fix/`, never under
  `notes/`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared. Do not push.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Report.** Write a section "r2 fixes" in `round32/p2_stage2a_build_report.md`. It covers:
- what changed, per finding;
- every new judgment call;
- every test edit under ruling 1;
- final test counts, with any rerun after an environment error.
