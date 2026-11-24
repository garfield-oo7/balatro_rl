# Round 32 process note: why code review round 2 did not converge (24 Nov 2026)

AGENTS.md "Tests: the minimum, then run" asks for a written cause when review rounds keep changing code.

**What happened.** Code review r1 (Sol) returned FIX with 8 blocking items (B1-B8). Two fix children closed each
item against the probes r1 named. Code review r2 (a new Sol) reopened all 8: each named case now passes, but
new probes in the same families still pass coverage, for example:
- an unreferenced RNG blob in the public file;
- a dealt card's rank changed;
- a visit, helper identity or CashOut altered;
- an empty acceptance ledger that certifies;
- two offers competing for one unresolved row.

Probe saved as `facts/cr_sol2_probe.py` (it needs the fix A smoke output, which lives in the fix A worktree).

**Cause.**
1. The fix briefs listed r1's examples, so the fixes tested examples instead of properties. A checker that compares
   chosen fields lets every unchosen field through. A schema check that lists forbidden keys lets every unlisted key
   through.
2. Analysis items (B6, B8, the rules half of B7, the estimate definitions) were reviewed in the same round as the
   items that gate the identity batch. Every analysis finding held the batch, though the batch does not depend on
   them.
3. Interpretation points went into the fix round before they were frozen. Fix B started from A1 v1 and had to be
   steered to v2.

**Changes from round 3 on.**
1. Each fix is briefed as a property with a construction that makes the probe family fail by design:
   - the public reader accepts exact keys at every level and rejects unreferenced blobs (an allowlist, not a
     denylist);
   - coverage rebuilds each record from the trace and archive and compares whole canonical records;
   - the receipt is recomputed from the accepted files, never read from a summary.
   Each r2 probe becomes a regression test.
2. The work splits by what it gates:
   - **Capture head** (gates the identity batch and capture): B1, B2, B3, B5, the missing-parts receipt half of B4,
     the capture half of B7, and fix A points 3, 5 and 15.
   - **Analysis checkout** (gates only the Phase 1 counts): the rest of B4, B6, B8, the rules half of B7, the
     Phase 1 driver, and the frozen analysis definitions.

   The analysis code stays off the certified capture head, so the same-head guard does not force a second identity
   batch.
3. Amendment A2 (both seats) freezes the crash rule, the mask-read exception and the four analysis definitions
   before any brief that depends on them.
4. Review r3 gives a verdict per stage (identity, capture, gates). r3 is the last round for each half (AGENTS.md:
   a review passes on AGREE, at most 3 rounds, then the owner). If r3 is FIX:
   - The coordinator applies each required change whose acceptance is a named probe. The probe becomes a test.
   - Anything that needs judgment goes to Agam with options and a recommendation.

## Round 3 (24 Nov 2026): FIX on all three stages

Code review r3 (`advisor/round32_code_review_sol_r3.md`) returned FIX for identity, capture and gates: 11 blocking
items, no amendment needed. Briefing properties closed B6, the capture mask reads and A2 items 3-5. B1-B5 stayed
open on new members of the same families:
- certification accepting synthetic archive-free lines and a stale or wrong-mode stop;
- open key sets under `ability.extra` and editions;
- orphan artifact records;
- coverage evidence that is path-dependent;
- broken-pipe and settlement lifecycles;
- deadline grace and aggregate disk.

**Cause.** The fixer wrote its own acceptance tests, so each test covered the cases the fixer thought of. Four
readers derive a run's state from ledger rows separately: certification, the snapshot, the prefix reader and the
driver.

**What follows, as pre-declared: no round 4.**
1. A child that fixes nothing turns Sol r3's probe scripts (`facts/cr_sol3/`) into the 11 named tests, shows them
   red at add9def31, and commits them first.
2. The fix child may not edit those assertions. It writes one checker function that returns the latest attempt's
   disposition with its host and charge evidence, and every reader calls it.
3. Acceptance is the named tests green plus Sol r3's probe scripts rerun unchanged.

Both children work in the existing `round32-r3` worktree, one after the other, so no new 4 GB copy is made. On
24 Nov the owner's clean-up thread removed the finished Round 32 worktrees: the build, fix A, fix B and
round32-fixes. Their branches are on origin. The surviving smoke captures were copied, with sha256, to
`~/personal_projects/balatro_rl/runs/round32_phase1/saved_smokes/`.

## r3 acceptance (24 Nov 2026), the capture head `dc1805e2a` on `t3/round32-r3fix`

Fix E made the r3 tests pass at `29da29b72`; `fix_report_E.md` has the details. The coordinator checked it:
- **Linux, full suite** (test_round32, _dispatch, _rules, _phase1, test_ao_rule, test_round31_dispatch, test_round31,
  test_round30) at `29da29b72`: 539 passed. The 3 skips are the `mac_only` tests.
- **Mac, at `dc1805e2a`** (job copy `jobs/round32/run`): the 3 `mac_only` tests pass, and `center_pin_failures()` is
  `[]`. The only change from `29da29b72` is test cleanup. `_kill` tolerates EPERM for a process group that has
  already exited on macOS. No assertion changed. Before that change, one test raised in its `finally` after its
  assertion had passed.
- **Sol r3's probe scripts, rerun unchanged** in place. Fix C's worktree still holds the paths they name.
  - `probe_dispatch.py`: 9 of 9 PASS, with `tests/` on the path.
  - `probe_r2.py`: 6 of 6 PASS.
  - `probe.py`: 15 of 16 PASS. `reject_changed_r_pair_statistic` fails: it edits `r_pairs[0]`, which on this game
    is not the archived best pair. A coordinator probe confirmed that the edit leaves that exit's readout reconciled.
    Sol r3's own ruling on fix C point 2 accepts this case: "For other pairs, accept the recorded statistics as
    capture-sourced... The archived line has no independent per-pair scores." The probe's best-pair variant,
    `reject_changed_best_pair_stat_in_readout`, passes. This is logged as consistent with the reviewer's own ruling,
    not as a judgment call.
