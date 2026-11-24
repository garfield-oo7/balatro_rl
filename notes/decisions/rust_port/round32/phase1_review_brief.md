# Round 32 Phase 1 result review brief (fresh Sol; campaign protocol step 6)

**Goal.** Judge whether the Phase 1 result is sound as recorded, and say what the next step should be. You did not
build or run any of this.

**What ran.**
- **Capture:** Phase 1 production on the Mac at capture head `cb467126a`, run `20261124T145450-767ddae5`. It accepted
  1,655 of 1,655 games (the 341-game census plus 1,314 others), used 18,337 s of active time against a 20,688 s cap,
  and wrote 437 MB.
- **Analysis:** the driver `scripts/round32_phase1.py` ran from an analysis checkout at `round32` `9610cfad9`. Its
  scripts are identical to `cb467126a`. Coverage recheck was on.
- **Certification:** identity passed on both hosts at `cb467126a`, 30 of 30 pairs with full coverage.
- **Pins:** the plan, A1 and A2 match their pins.

**Read.** Repository root `/home/lostcase/.t3/worktrees/balatro_rl/round32`, branch `round32`.
- `notes/decisions/rust_port/round32_plan.md` (v4) sections 3.1, 3.4, 4, 6.5 and 7; `round32/amendment_A1.md`;
  `round32/amendment_A2.md` (v4); `round32/lever_decision.md` items 9-12.
- The result:
  - `round32/results/phase1_table.tsv`, one row per rule and window;
  - `round32/results/phase1_result.json.gz`, the full driver output with per-game first anchors, estimates and
    readouts;
  - the uncompressed copy at `~/personal_projects/balatro_rl/runs/round32_phase1/phase1_result.json`.
- The campaign log rows of 24-25 Nov in `notes/decisions/jackdaw_rust_upgrade_campaign.tsv`.
- `round32/reprice_note.md`, `round32/disclosure_addendum.md`, `round32/process_note_review_rounds.md`.

**Raw data, read only.** The production output is on the Mac at
`~/personal_projects/balatro_rl/runs/round32_phase1/phase1_mac`. Reach it with `ssh mac` and read it only. Do not
write there, and do not copy it whole. To spot-check games, copy a few named files to `/tmp/round32_p1_sol/`.

## Questions

1. **Soundness.** Do the statuses follow from the frozen plan and A2, given the table and the JSON? Check:
   - the gate floor of 0.363 win-rate points, and its units;
   - the all-later failure criterion;
   - the W_1 roster test and its "winner risk (outside the horizon)" reason in the mid window;
   - the early rows reading "unvalidated horizon".
2. **Surprises.**
   - K13 has zero exposure in every window. Is that a true property of the data (boards full at 95-99% from Ante 4,
     `facts/board_full.out`) or a capture or trigger defect? Spot-check it against a few games.
   - Eight late-window passes have E_max_all between 0.4 and 9.8 points. Are those magnitudes plausible against the
     archive? K2, K5 and K7 cover about 340 deals each. Check a few first anchors in the raw games.
   - Anything else that looks like an artifact.
3. **Next step.** The plan's Phase 2 (section 6) is built only for rules on the roster. Say:
   - which rules and windows go to Phase 2 under section 6.5's frozen allocation;
   - whether anything in the result must be fixed or amended before the Phase 2 build;
   - whether the evidence supports a different next step under the plan's own rules.

## Verdict

The first line is exactly `SOUND`, or `NOT SOUND` with blocking items. Then give your findings with file and line or
JSON path, the Phase 2 roster you derive, and one line starting `RECOMMENDATION:`.

## Limits

- Read-only; no commits; no games.
- At most 2 cores with `nice -n 10`. Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`, with
  `scripts/round32_rules.py` and `round32_phase1.py` importable from `/home/lostcase/.t3/worktrees/balatro_rl/round32`.
- Keep scratch under `/tmp/round32_p1_sol/` small.

**Output:** `notes/decisions/rust_port/advisor/round32_phase1_sol.md` under the root above. Do not commit it.
