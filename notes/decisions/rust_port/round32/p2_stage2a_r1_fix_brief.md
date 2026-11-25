# Stage 2a r1 fix brief: make the r1 tests green, build the writers and the storage

**Goal.** Close Sol's stage 2a review r1, `notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`. It is FIX on
both stages: A1-A5, D1-D7, the call changes, the storage ruling and the writers. The fix is done when these tests all
pass, with no assertion edited:
- `tests/test_round32_p2_stage2a_r1.py` (26) and `tests/test_round32_p2_writers.py` (9), red at `528f8c615`;
- `tests/test_round32_p2_stage2a.py` (40);
- the other Round 32 suites (117), unchanged.

**Read first.**
- The review itself.
- The r1 tests brief, `round32/p2_stage2a_r1_tests_brief.md`.
- The tests' headers. The writers file's header binds the D log format and the writer signatures.
- Frozen texts, in precedence: A6 (items 2-4, 7, 9, 12, 15-22), A5, A4 (items 1, 8, 9), A3 (items 1, 5), plan v4 6.2-6.6
  and 9-10.
- The stage 2a build report, `round32/p2_stage2a_build_report.md`.

## Coordinator rulings on the tests child's "reading needed" items (binding)

1. The fix child may change only the `_cli` helper in `tests/test_round32_p2_stage2a.py` so that it writes a bound D
   log through the new writer. No assertion changes.
2. In the same file, the three tests that read `units/<unit>.json` (about lines 2237-2242, 2600-2618 and 2680-2684) may
   change only the path and the read call to the gzipped format. No assertion changes.
3. The D log format and the writer signatures in the writers file's header are approved as written. If one cannot be
   met, stop and report. Do not edit the header.
4. **Deny roots** follow A6 item 15. In run and timing modes, the dispatcher requires a deny-root list that covers at
   least:
   - the Phase 1 capture store;
   - the replay fixtures (`notes/decisions/rust_port/round32/lists/` and the fixture folders);
   - the Round 29 archive and the Phase 1 result files it joins;
   - its own units file, allocation log and output folder.

   The automatic roots are added by the dispatcher itself. `_cli` may pass test roots (ruling 1). Add your own test
   for it in a new file, `tests/test_round32_p2_stage2a_r1_extra.py`.
5. **Overlapping launches on one host:** take an exclusive `fcntl.flock` on the host ledger for the whole launch. A
   second launch refuses at once. Test it in the extra file.
6. **K5 and K9** rank only legal visible tuples (Sol A3, "the same legality-first requirement"). When no legal
   preferred tuple exists, behave as for K4: keep the card and continue P32. An unknown fact that could change the
   action stops the pair as unsupported. Test it in the extra file.
7. A5's strict reading stands: an inconsistent rule, candidate and point kind is refused at `prepare`, before any step.
8. The tests child's reading of "duplicate targets" stands.
9. **Stage 2b's reader of the gzipped units is not in this fix.** Put one small function,
   `round32_p2_dispatch.read_unit(path) -> dict`, beside the writer, and use it in resume validation.
10. A4's stop with reason "blind progression" stands (A6 item 21).
11. D7: "mark the launch failed" means the ledger row's status.
12. **The runtime check binds** `engine_provenance()` (the jackdaw wheel identity), `sys.version` and the interpreter
    path into the output binding. A change refuses a resume. Test it in the extra file.

The items left out of the r1 tests are reviewed by Sol r2 from the code: the deadline recheck after a power probe,
trade-leg helper checks, and atomic publish. Do them anyway, with a test in the extra file where it is cheap.

## Writers

`scripts/round32_p2_units.py` and `scripts/round32_p2_dlog.py` have the signatures in the writers header. They read
the Phase 1 result and the accepted capture documents through injected loaders. Their tests use synthetic inputs.
Do not run them on real Phase 1 data. The coordinator does that after review.

## Rules

- Do not edit `tests/test_round32_p2_stage2a_r1.py` or `tests/test_round32_p2_writers.py`. Do not edit
  `tests/test_round32_p2_stage2a.py` except as rulings 1 and 2 allow. Do not edit stage 1, the allocator or Phase 1
  files.
- Synthetic and Round 24 development inputs only. Never open `runs/round32_phase1/` or `runs/round32_phase2/`. Never
  run an arm, rebuild or dispatcher on a Phase 1 state.
- Linux, at most 4 cores. Do not use `/tmp`; use `--basetemp` under `jobs/round32_p2_stage2a_r1_fix/`.
- Commit only your own files, with `git commit -- <paths>`. The worktree is shared.
- Python: `~/.cache/jdvenvs/py-rust023/bin/python`.

**Report** in a section "r1 fixes" of `round32/p2_stage2a_build_report.md`. It covers:
- per finding, what changed;
- every new judgment call;
- the final test counts, with any rerun after an environment error;
- the measured output size per unit (gzipped, with draws 0-3 traced).
