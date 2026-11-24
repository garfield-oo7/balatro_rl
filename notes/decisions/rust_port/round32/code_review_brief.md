# Round 32 Phase 1 code review brief (round 1, fresh Sol)

**Goal.** Decide whether the Phase 1 build on branch `t3/round32-build` (head
eabbfa9474b4cbf64ea3c162034f6ec4b83c202d) implements the frozen plan faithfully enough to run the identity batch and
Phase 1 capture. You did not write this code.

Read:
- The frozen plan `notes/decisions/rust_port/round32_plan.md` (v4, sha256 3945a7c15515f20f...), sections 2-5, 7, 9-11
  (section 6 only for what Phase 1 must record). The lever text `round32/lever_decision.md`.
- The build brief `round32/build_brief.md` and the build report `round32/build_report.md` (smoke numbers, 19 open
  points).
- The diff: `git diff round32...t3/round32-build` (11 files: `scripts/round32_{capture,check,dispatch,rules}.py`,
  changes in `scripts/rust_scripted_shop.py` and `scripts/rust_shop_panel.py`, `tests/test_round32*.py`,
  `tests/test_ao_rule.py`).
- Facts: `round32/facts/phase0_code.md` (hook points, reads that must never be called, risks C8).

Review for, in order:
1. **Identity and neutrality.** Capture off is byte-identical to the baseline route; capture on changes no action,
   hash or common stream; no forbidden read (`action_table`, `observation`, `Game.check`, `preview_play`); the
   pre-action boundary hash rule (3.2 item 4); the post-reset hash; pinned files and rule modules untouched.
2. **Capture completeness against 3.2 and 5(c)**: decision points (a), (b) every RR78 post-reroll shelf, (c); tag
   packs; scalar R pair rows; RR78 firing key, reroll count and next decision at each R evaluation; the lossless
   public/hidden partition (hidden = complement of the allowlist); replay fixtures for the 20 anchors; offer fates.
   Would any gap read as zero exposure?
3. **Admission and stops**: exactly `sample.tsv`'s copy-deals on LHF2RR78AOa4; reserved ranges refused; per-game
   archive gate and quarantine; resume refusal; caps, the 1.5 x forecast limit, in-flight termination, per-host
   time; the census-first prefix rule; the Mac launcher (script only).
4. **Rules (section 4)**: the triggers and choices against the frozen text; the qualifying walk, unknowns and
   certain/possible bounds; K13's label; E_max, recurrence, W_1, early rows. **Rule on each of the build report's 19
   open points**: ACCEPT (consistent with the frozen text), or FIX with the change, or AMENDMENT NEEDED (the frozen text
   is silent or ambiguous and the choice could change a first actionable decision; give the text you would freeze).
   Points 2 (Strength tie order), 3, 6 (recurrence), 7 (K12 at RR78 steps), 17 (Hanged Man order) and 18 (Aura) touch
   triggers or choices.
5. **Tests**: do they test behaviour the plan requires, and fail when it breaks?

Verdict: `PASS` (run the identity batch as is), or `FIX` with a numbered list of required changes (each with file:line
and the reason), separating blocking from should-fix, and listing any AMENDMENT NEEDED items with proposed text.

Limits: read-only for the repository; no commits; you may run the tests and small probes (at most 4 cores,
`nice -n 10`, Python `/home/lostcase/.cache/jdvenvs/py-rust023/bin/python`); a capture of at most 2 games from
`round32/lists/identity30.tsv` if you need one (models: the build worktree's `runs/` or
`~/balatro_backup/from_mac/jru/shop19_work/aov/runs/jackdaw_0.2.3+scoreapi.597d581/`). No Mac access. Scratch under
`/tmp/round32_cr_sol1/`. Check the branch out in a separate worktree or read it with `git show`; do not modify the
build worktree.

Output: `notes/decisions/rust_port/advisor/round32_code_review_sol_r1.md` under
`/home/lostcase/.t3/worktrees/balatro_rl/round32` (do not commit). First line exactly `PASS` or `FIX`.
