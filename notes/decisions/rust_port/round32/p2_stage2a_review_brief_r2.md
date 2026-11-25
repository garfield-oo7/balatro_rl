# Code review brief r2: Round 32 Phase 2 build stage 2a (fresh Sol)

Same goal, spec, verdict format and limits as round 1 (`round32/p2_stage2a_review_brief.md`). Round 1's verdict:
`notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`. It was FIX on both stages, A1-A5 and D1-D7, with the
call changes and the writer properties. Your probes are in `facts/p2s2a_cr_sol1/`.

**What changed.**
- A tests-only child turned round 1 into red tests:
  - `tests/test_round32_p2_stage2a_r1.py` (26: the findings and storage);
  - `tests/test_round32_p2_writers.py` (9: the writer properties).

  Brief: `round32/p2_stage2a_r1_tests_brief.md`.
- The coordinator ruled on 12 test readings and on storage. Both are in `round32/p2_stage2a_r1_fix_brief.md`, with
  the campaign-log rows of 25 Nov 2026.
- A fix child made everything green at code head `bd6e6f5b1` (report commit `1585acf28`):
  - 40 stage 2a tests;
  - 26 r1 tests;
  - 9 writer tests;
  - 9 extra tests in its own `tests/test_round32_p2_stage2a_r1_extra.py`;
  - 117 other Round 32 tests.
- New modules: `scripts/round32_p2_units.py` and `scripts/round32_p2_dlog.py`. Changed: `round32_p2_arms.py`,
  `round32_p2_policy.py` and `round32_p2_dispatch.py`.
- The fix report is the "r1 fixes" section of `round32/p2_stage2a_build_report.md`, with 7 new judgment calls.

**Rule on these.**
1. Each round 1 finding, closed as a property. Try new members, not only the tests' examples. Rerun your round 1
   probes unchanged and report each result.
2. The 7 new judgment calls: ACCEPT, or CHANGE with the required behaviour. Give explicit rulings on these:
   - **Call 1.** One setup line edited in a stage 2a resume test (`bb2e04060`), beyond rulings 1-2, with no assertion
     changed.
   - **Call 2.** Two stage 2a checks now look for `.json` files that no longer exist, so they check nothing. The
     extra file covers the behaviour on `.json.gz`. Should they be repaired in a tests-only edit?
   - **Call 5.** Deny roots are always added, and a missing `--deny` is not refused.
   - **Call 6.** A4 binds a Boss clear to ante + 1 at `round_eval`.
3. The coordinator's 12 rulings and the storage ruling: are any of them unfaithful to the frozen texts?
4. Is the head fit to freeze?

   **If yes,** the coordinator will:
   - write the stage 2a freeze row;
   - wire the writers' real loaders: the Phase 1 result, sample rows, `docs_of` and `units_of`;
   - write UNITS and the D log;
   - run the timing batch on the Mac.

   **Name the properties those loaders must meet** that the writer tests do not already enforce.
5. Anything that needs an interpretation the frozen texts do not settle: name it as AMENDMENT NEEDED.

**Note.** Stage 2b is being built in the same worktree (`round32_p2_estimate.py`, `round32_p2_table.py`,
`round32_p2_load.py`, `tests/test_round32_p2_stage2b.py`, amendment A7). It is out of scope for this review.

**Pre-declared route.** This is round 2 of 3. After a FIX, a tests-only child turns your probes into red tests, and
then a fix child makes them green. After round 3, the coordinator applies only fixes whose acceptance is a named
probe. Anything that needs judgment goes to the Sol + Opus council.

**Limits.** These are as round 1, plus:
- Linux, at most 2 cores.
- Do not use `/tmp`. Use `--basetemp` under your probe folder.
- Never open `runs/round32_phase1/` or `runs/round32_phase2/`.

**Output:** `notes/decisions/advisor/round32_p2s2a_code_review_sol_r2.md`. Put probes under
`notes/decisions/rust_port/round32/facts/p2s2a_cr_sol2/`. Write one verdict line per stage.
