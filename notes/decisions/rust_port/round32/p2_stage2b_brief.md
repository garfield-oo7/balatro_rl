# Round 32 Phase 2, build stage 2b brief: estimator, AUC, statuses, rule table

**Goal.** Turn the Phase 2 dispatcher's output (per work unit, per bank and draw, the B1 pair results from
`round32_p2_arms.play_pair`) into the plan's verdict for each of the 8 roster rules (K1, K2, K4, K5, K7, K9, K11,
K12, late window). The verdict is the section 7 status with its reason, and the section 8 rule table that the owner
reads. Stage 2b is built and reviewed while the Phase 2 runs play. It must not read a Phase 2 outcome until its code
is frozen. Develop on synthetic dispatcher outputs only.

**Frozen texts, in precedence:** `round32/amendment_A6.md` v3, `amendment_A5.md` v3, `amendment_A4.md` v3 (items 3,
4, 5, 7, 10 above all), `amendment_A3.md` v3, A2 v4, A1 v2, plan v4 (`rust_port/round32_plan.md`) sections 6.4,
6.5 (estimator, missing data, winners), 7 and 8. Roster: `round32/phase2_roster.md`. Phase 1 inputs:
`round32/results/phase1_result_v2.json.gz` (census weights, E_max, conversion per cell, winner ledger; check the digest
against the roster). Allocation: `scripts/round32_p2_alloc.py` and its logged frame counts and inclusion
probabilities. Dispatcher output format: `scripts/round32_p2_dispatch.py` and `round32/p2_stage2a_build_report.md`.

**Builds on (import, do not fork):** `round32_p2_alloc` (frames, inclusion probabilities, pooled frame membership
counts), `round32_p2_dispatch` (reading `--out`, resume binding, the exit marker), and the Phase 1 result reader in
`scripts/round32_phase1.py`. Do not edit stage 1, stage 2a, allocator or Phase 1 files.

## Deliverables (module names bind the tests)

1. `scripts/round32_p2_estimate.py`:
   - `estimate(out, allocation, phase1) -> dict`, a pure function of its inputs that reads no capture or fixture
     path.
   - Per rule and cell it computes:
     - the paired change in reach-and-clear for bank A and bank B;
     - the stratum estimator with missing-data bounds (6.5);
     - AUC per rule and pooled per cell, with validated cells (6.4);
     - E_max within validated reach and over all later cells;
     - E (main, undiscounted, heavier), with bounds;
     - W as a bound and from scored winners only (A4 item 4);
     - the A4 item 10 harm readout;
     - the direction check;
     - the 2,000-draw deal bootstrap (seed 32);
     - the status and reason (section 7, verbatim, "class" read as "candidate rule").
2. `scripts/round32_p2_table.py`:
   - `table(estimate) -> (markdown, rows)` builds the section 8 rule table.
   - It writes a TSV under `data/` with the project's export conventions, and a markdown table under
     `round32/results/`.
   - Beside the table, it gives the count of rules tested and passing (26 plus 13 early rows), and the one-pilot and
     fresh-deal reservation notes.

## Acceptance properties (a tests-only child turns each into tests, red first)

- **E1 estimator.**
  - On a synthetic allocation with known paired changes, each allocated stratum gives its Phase 1 weight times the
    weighted sample mean, with the allocated count as the denominator.
  - Missing pairs keep their draw weight with the change in [-1, +1].
  - A zero-allocation stratum carries its full weight on [-1, +1].
  - A capped interruption leaves every unfinished allocated unit missing.
- **E2 E and conversions.**
  - E uses bank A on validated cells, at the main conversion (half the clear-to-win fraction), undiscounted (the full
    fraction) and heavier (a quarter). The Ante 8 Boss is 1 in all three.
  - Sums run over every later loss cell with losses, not only the named cells.
  - Each value matches a hand-computed value.
- **E3 AUC (6.4 verbatim).**
  - Pooled weights use the frozen frame-membership count, including frames with zero allocation.
  - Ties get half credit.
  - The pooled statistic needs at least 10 distinct scored copy-deals per label and an AUC of at least 0.70. A rule
    needs both labels in its own frame. A rule's own AUC applies when it has at least 10 distinct copy-deals per label.
  - Missing comparisons are bounded in [0, 1]. A cell whose validation coverage can change goes unvalidated.
  - After validation, E_max and E are recomputed on validated cells. A rule that falls below the floor gets
    "unvalidated horizon".
- **E4 winners (6.5, A4 item 4).**
  - Every triggered winner is charged once, at the Ante 8 Boss, with its census weight.
  - These winners count as a full loss in the W bound: those without a usable estimate, every possibly triggered
    winner, and every winner whenever the rule's Ante 8 Boss cell is unvalidated. In the last case the row says
    "Ante 8 Boss not validated".
  - The scored-only W is reported separately.
- **E5 direction (section 7, A4 item 10).** Bank B's sign must match bank A's. A bank B E of exactly 0 does not match.
  When coverage can change the sign, direction is unresolved.
- **E6 status (section 7 verbatim).**
  - A rule passes only when E >= 0.363, direction matches, E - W >= 0.363, and coverage cannot change any of these.
  - A rule fails only when adequate coverage establishes that the all-later-loss E_max is below the floor.
  - Every other rule is unresolved, with the specific reason: incomplete coverage, reconstruction gap, unvalidated
    horizon, Phase 2 effect below the floor, winner risk, or recurrence.
  - Where E is unavailable, the row publishes the ceiling and the W bound, and says whether exposure outside validated
    reach could close the gap.
- **E7 harm readout and intervals (A4 item 10).**
  - Matched non-winner clear harm and its bounds are computed as written.
  - The bootstrap resamples the union of distinct deals with shared multiplicity. Inclusion weights, denominators,
    frame counts, validated cells and zero-allocation mass stay fixed.
  - AUC replicates with no eligible comparison are counted as undefined.
  - Bootstrap numbers are readouts and never change a status.
- **E8 refusals and unsupported.** Unsupported, refused and missing pairs never become scores. Their weight appears as
  "refused and unknown weight" in the table, and the A6 item 6 `refused_recorded` count is shown.
- **E9 table.** Every section 8 column is present for each of the 8 rules, and the early and mid rows carry their
  Phase 1 status unchanged.
- **E10 purity.** The same inputs give byte-identical outputs. The estimator opens no capture, fixture or archive path,
  and changing a hidden part of a capture leaves its output unchanged.

## Firewall and limits

- Synthetic dispatcher outputs only. Phase 1's published result, roster and allocation may be read, since they are
  frozen inputs.
- Do not open a Phase 2 OUT, even a partial one, until the stage 2b code is frozen by a review verdict and a freeze
  row.
- Linux only, at most 4 cores, with no scratch under `/tmp`: it is a quota-limited tmpfs, so use `--basetemp` under
  the session scratch area or `jobs/`.
