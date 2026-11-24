# Round 32 Phase 1 result review, round 2 (fresh Sol)

**Goal.** Decide whether the corrected Phase 1 result is sound, and whether the Phase 2 roster can be frozen.

**Round 1.** `notes/decisions/rust_port/advisor/round32_phase1_sol.md` was NOT SOUND. The recorder left every card's
`set` blank, so K13 never fired, and the readouts grouped by card type collapsed into a single blank category.
Everything else in round 1 was reproduced.

**The fix (fix F).**
- Branch `t3/round32-p1fix` (`b8e9c7d21`), merged into `round32` (`5f4c3b9e3`). It changes only
  `scripts/round32_rules.py`, plus tests; report in `round32/fix_report_F.md`.
- `load_game` derives each card's set from its center key, using the pinned `centers.json`.
- Capture, checker and dispatcher are unchanged, and the capture head is still `cb467126a`.
- The field audit is `round32/fix_F/field_audit.json`.

**The rerun.**
- The driver ran on the Mac analysis copy at `5f4c3b9e3`, on the same snapshot as v1 (`8aeb9e31...`), with the
  coverage recheck on.
- Result digest `6420081d...`; file sha256 `464bc4fb...`.
- The outputs are `round32/results/phase1_table_v2.tsv`, `phase1_result_v2.json.gz` and the v1-to-v2 diff
  `phase1_diff_v1_v2.json`. An uncompressed copy is at
  `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_result_v2.json`.
- The coordinator checked three things:
  - the v2 table is byte-identical to fix F's preview, `fix_F/preview_table.tsv`;
  - v1's table reproduces byte for byte from v1's JSON;
  - the diff touches only `table/12`, which is K13, and `estimates/K13`. Every blank set splits into named sets, the
    3,226 split totals all equal their originals, and no other readout or input changes beyond the code head.

## Questions

1. **Is the fix correct and complete?**
   - Is the set derived correctly, and is a disagreement or an unknown key handled correctly?
   - Is the card set really the only absent field the rules or driver read?
   - Do fix F's tests on the four real K13 anchors test the right thing?
2. **Do the K13 rows follow from the frozen plan and A2?**
   - Mid: unresolved, "unvalidated horizon", gate False.
   - Late: failed.
   - Early: unresolved.

   In particular, is mid's reason correct? Its horizon ceiling of 0.2035 is below the floor and its all-later
   ceiling of 1.186 is above it, so the plan's gate fails but the failure criterion does not apply. Is K13 mid
   correctly off the Phase 2 roster?
3. **Is the Phase 2 roster under section 6.5 now final?** If so, list it. Recompute the frozen allocation (loss and
   clear units per rule, frame limits, the winner reserve) far enough to say whether any rule's slots change.
4. **Is anything else still blocking a freeze?**

## Verdict

The first line is exactly `SOUND` or `NOT SOUND`. Then the findings, the final roster, and one line starting
`RECOMMENDATION:`.

**Limits.** Read-only; no commits; no games; at most 2 cores with `nice -n 10`. Read the raw data from the Linux copy
`~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac` (checksums in `phase1_mac.SHA256SUMS`). Keep
scratch under `/tmp/round32_p1_sol2/`.

**Output:** `notes/decisions/rust_port/advisor/round32_phase1_sol_r2.md` under
`/home/lostcase/.t3/worktrees/balatro_rl/round32`. Do not commit it.
