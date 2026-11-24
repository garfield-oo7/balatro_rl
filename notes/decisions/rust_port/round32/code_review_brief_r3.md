# Round 32 code review brief (round 3, the last; fresh Sol)

**Goal.** Decide whether the Round 32 code can run the 30-pair identity batch and the Phase 1 capture, and whether the
Phase 1 analysis can compute the gates. You did not write this code. Give **one verdict per stage**:

1. **IDENTITY:** the 30-pair on/off identity batch on Linux, at the capture head.
2. **CAPTURE:** the Phase 1 production capture at the same head, once identity passes.
3. **GATES:** the Phase 1 driver and rules computing the table, gates, statuses, estimates and readouts from a
   finalized capture run.

**Branches.**
- **Capture head:** `t3/round32-fix-c`, head `8a156e3aa1499be22a4eb7ff197feacf42f96190`. Fix C changed the capture,
  checker and dispatcher. The identity batch and production run at this head, so verdicts 1 and 2 are for it.
- **Analysis:** `t3/round32-analysis`, head `32f35a36f`. Fix D changed `round32_rules.py` and added
  `round32_phase1.py` and their tests. It does not touch the capture files.
- **Merged review tree:** `t3/round32-r3`, head `add9def31` = 8a156e3aa merged with 32f35a36f, with no conflicts. Its
  worktree is `/home/lostcase/.t3/worktrees/balatro_rl/round32-r3`, with the three shop13c models in `runs/`. It is
  read only; do not modify it. The capture files in the merge equal 8a156e3aa's. Verdict 3 is for the merged tree,
  where the driver reads fix C's real snapshot.

**Read.**
- Round 2: `notes/decisions/rust_port/advisor/round32_code_review_sol_r2.md`, and the process note
  `round32/process_note_review_rounds.md` (why r1 to r2 did not converge).
- The fix briefs `round32/fix_brief_C.md` and `round32/fix_brief_D.md`, on branch `round32` at
  `/home/lostcase/.t3/worktrees/balatro_rl/round32`.
- The frozen plan `round32_plan.md` (v4, sha256 3945a7c1...), amendment A1 v2 (3c0efa45...), and amendment A2 v4
  FROZEN (`round32/amendment_A2.md`, 39659fda...). A2 sets the crash rule, the capture mask reads, the coverage test
  for blocked games, the Phase 1 bootstrap, the 2.0236 sensitivity, the K11 share, and a disclosure.
- The reports: `round32/fix_report_C.md` (open points 1-8) and `round32/fix_report_D.md` (open points 1-6 and
  interpretations 1-13), both in the merged tree.
- The diffs: `git diff ad3b532b2..8a156e3aa` (capture), `git diff ad3b532b2..32f35a36f` (analysis) and
  `git diff round32...add9def31` (everything).

## Review, in order

1. **Each r2 blocking item B1-B8, and the r2 FIX rulings** (points 1, 8, 10, 12, 13; fix A points 2, 14, 15):
   RESOLVED or still open. Test each property, not the example. The process note explains why: r2 found new
   members of every r1 family, so try a new member of each family yourself, for example:
   - another unlisted key at another level;
   - another record field the comparison was not written for;
   - another way to certify with missing evidence;
   - another way to under-charge time;
   - another competing-offer pattern.

   Tag every finding with the stage it blocks.
2. **A2 as implemented:** items 1-2 on the capture head; items 3-6 in the analysis.
3. **Integration:** the driver's `adapt()` against fix C's `accepted_snapshot`. Fix C open point 1 says the wrapper
   mask's "not applicable" is stored as `None`; the merged rules read `None` at kinds (b) and (c) as not applicable
   (`round32_rules.py` around :1093-1095). Is that consistent with A2 item 2 and plan 3.3?
4. **Open points to rule on:** ACCEPT, FIX (with the change) or AMENDMENT NEEDED (with verbatim text).
   - **Fix C:**
     - 2: R pair statistics are not rebuilt by coverage.
     - 5: Mac settlement and deadline without systemd.
     - 6: interrupted production accepted without testing A2's "caps prevent resume".
     - 7: settlement charges up to now.
     - 8: the smoke was not rerun after the settlement commit.
   - **Fix D:**
     - 2: `--recheck-coverage` is off by default. The coordinator leans towards ON for production analysis; rule.
     - Interpretations 1-13, especially the per-k bootstrap seeding, the K11 share bounds, the coverage fields that
       gate mask classes, the reason codes, and R's best pair by `fire_rr`'s ranking.
5. **What still blocks each stage.**

## Verdict

The first three lines are exactly:

```
IDENTITY: PASS|FIX
CAPTURE: PASS|FIX
GATES: PASS|FIX
```

Then list the blocking items per stage (file:line, the reason, the required change, and a named probe or test that
would show it fixed), then the should-fix items, any AMENDMENT NEEDED texts, and the premises you verified.

**This is the last round** (pre-declared in the process note). After it:
- The coordinator applies each required change whose acceptance is a named probe or test, and that probe becomes a
  regression test.
- Anything that needs judgment goes to the owner with options.

So make every blocking item concrete enough to be checked by a probe.

## Limits

- Read-only for the repository; no commits.
- Tests and small probes: at most 4 cores, `nice -n 10`, Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`.
  The machine is loaded by other work, so keep probes short.
- No new games: use the saved captures, at fix C's smoke `<fix C worktree>/runs/` (path in `fix_report_C.md`), fix
  A's at `/home/lostcase/.t3/worktrees/balatro_rl/t3-7cb1a6bd-61ec7366cec35b4e/runs/round32_fixa_smoke/`, and the
  build's.
- Never write to `~/personal_projects/balatro_rl/runs/round32_phase1/`.
- **Do not print rule counts, exposure values or gate outcomes** from the saved games in your output; report match
  counts and pass/fail of checks only.
- Scratch under `/tmp/round32_cr_sol3/`; keep it small, because `/tmp` has a quota.

**Output:** `notes/decisions/rust_port/advisor/round32_code_review_sol_r3.md` under
`/home/lostcase/.t3/worktrees/balatro_rl/round32`. Do not commit it.
