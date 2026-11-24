# Round 32 fix brief E (all r3 items; the tests are fixed in advance)

Read /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/worker.md before anything else.
pstack poteto-mode: /home/lostcase/.claude/plugins/cache/cursor-plugins/pstack/0.15.44/skills/poteto-mode/SKILL.md
(read the Claude Code adapter `docs/harness/claude-code.md` in the same plugin first).

**Goal.** Make the r3 acceptance tests pass by fixing the code, so the 30-pair identity batch, the Phase 1 capture
and the Phase 1 analysis can run. This is the last fix round: there is no fourth review. Acceptance is:
1. the r3 acceptance tests pass, with their assertions unchanged;
2. the whole Round 32 suite passes, with zero unexpected skips;
3. Sol r3's probe scripts, repointed only at the saved copies, fail no check.

**Where.** Work in the existing worktree `/home/lostcase/.t3/worktrees/balatro_rl/round32-r3`. Do not create another
worktree: each is a 4 GB copy, and the owner is short of disk. Branch `t3/round32-r3fix` from
`origin/t3/round32-r3tests` (head ad7f892b0).

**Read.**
- The review: `git show origin/round32:notes/decisions/rust_port/advisor/round32_code_review_sol_r3.md`, with its
  11 blocking items, open points and should-fix items.
- The test report `notes/decisions/rust_port/round32/test_report_r3.md` on your branch. It names each test, the
  failure line, the names the test writer invented, and the old tests a correct fix will have to change.
- `round32/process_note_review_rounds.md` (why r1-r3 did not converge).
- The frozen plan, amendment A1 v2, and **amendment A2 v4**. Items 1 and 2 of A2 bind the capture; items 3-6 bind the
  analysis.
- `round32/fix_report_C.md` and `round32/fix_report_D.md`, for what exists.

## How to fix

1. **The new tests are the specification, so do not edit their assertions.** If a test is wrong against the frozen
   plan or A2, stop that item, write why in your report with evidence, and go on. The coordinator decides.
   - You may change old tests that a correct fix necessarily changes; the test report lists them. Explain each one in
     your report.
   - The test writer invented some names: `sample.partial`, `sample.omitted`, `inputs.snapshot.recheck_coverage`,
     `inputs.snapshot.checker_head`, and the capped state from a refused resume. The test writer also read two
     review points: `foreign_cell_row` (certification refuses an identity output whose ledger holds a
     production-cell row) and `sibling_ledger` (the snapshot refuses an identity run bound to a file beside the
     campaign ledger). Both readings are accepted.
2. **One run state, one function.** Items 1, 5, 7 and 8 are one defect: certification, the snapshot, `read_prefix`
   and the driver's `adapt` each work out a run's state from ledger rows on their own.
   - Write one checker function that returns the latest attempt's disposition with its host, mode, head, closure
     (stop, settle or interruption), charge evidence and cap evidence.
   - Every reader calls that function. No reader parses ledger rows itself.
   - `test_one_ledger_state_gives_every_reader_the_same_disposition` is the acceptance.
3. **B2: close the remaining open key sets.** Grep the public validator for every place it accepts an open key set,
   or a value-named key (`extra`, edition kinds, anything else). Close each one against a pinned set, or justify it
   in the report.
4. **B3: join decisions and artifacts one to one.** Compare key presence before values, and treat no sentinel value
   as a stand-in for a missing key.
5. **B4: stable failure codes.** Use stable field failure codes with relative part identities. The staging and
   publication paths share one check. A line whose capture bytes are missing still publishes with a receipt that
   binds that absence. Check the fixture-list pin at the point of use.
6. **B5 and item 6: the lifecycle and the limits.**
   - A broken pipe and an EOF are interrupted launches: terminate immediately, verify the cleanup, and charge the
     time.
   - A verified settlement is terminal host evidence.
   - The hard deadline is enforced in the launcher, outside the dispatcher process, at the frozen cap with no grace
     before workers stop. Cleanup time comes after the workers stop.
   - Disk output is bounded in aggregate.
   - On the Mac, the same three guarantees hold without systemd (fix C point 5).
7. **Analysis items 9-11, fix D point 2 and the should-fix, as the review states.**
   - The K11 share credits only a voucher that can be first at the shared anchor, and the unrestricted voucher walk
     skips an illegal first slot.
   - An RR78 stop is kept separate from the AO swap that follows it.
   - R's best pair reconciles against the archived `rr_log` (identity, indices, sort IDs and the reported scalars);
     the readout is withheld on a disagreement.
   - The coverage recheck is on by default and recorded in the output.
   - The readout scope carries explicit counts of partial and omitted games.

## Rules

- Pinned files and rule modules stay untouched (`build_brief.md`). AO stays in the arm.
- **No games.** No writes to `~/personal_projects/balatro_rl/runs/round32_phase1/` except through test fixtures
  that use temporary ledgers. Read `saved_smokes/` only.
- **Do not print rule counts, exposure values or gate outcomes** from saved games.
- At most 4 cores with `nice -n 10`; Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`. Keep scratch
  small: `/tmp` is memory-backed and has a quota.
- Commit in small verified units and push. Do not merge.
- **Report** `round32/fix_report_E.md`:
  - item by item, which commit fixes each, and its test;
  - the full suite result: test_round32, _dispatch, _rules and _phase1, test_ao_rule, test_round31_dispatch,
    test_round31 and test_round30;
  - the `mac_only` tests listed for the coordinator to run;
  - every old test you changed, with the reason;
  - every new constant, numbered.

**Final message:** branch, head SHA, the test results, the `mac_only` list, and the open points.
