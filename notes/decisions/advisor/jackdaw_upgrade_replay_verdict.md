# Advisor verdict: the 42404f6 replay, the write-up and the merge

Written 1 Nov 2026 by a fresh Claude Fable advisor (read-only; every number below recomputed from
`data/jackdaw_42404f6/per_seed.csv` against `data/jackdaw_ca0c061/per_seed.csv` with a stdlib script, then checked
against the files cited).

**Verdict: APPROVED FOR MERGE after three wording fixes (one in the README, two in entry 37), none of which changes
a number or a conclusion. The replay meets the plan's success criteria, the escalation rule did not trigger, and
"no conclusion changes" is justified. Recommend the owner sign off the merge now, with steps (b) and (c) swapped.**

## 1. Does the evidence meet the plan? Yes.

Plan requirements (`notes/decisions/advisor/jackdaw_upgrade_plan.md`, steps 9-10 and the escalation rule at lines
125-131) against what exists:

- **Plain rows.** 121 rows on 42404f6 in `data/jackdaw_42404f6/per_seed.csv` (136 rows total = 121 plain + 15 +C;
  the file has 40,800 games = 136 x 300). Of the 121, 112 have a ca0c061 partner and 9 are sampled rows never recorded
  on ca0c061 (`reevaluate_42404f6_paired.txt:133`); recomputed: the same 9. Baselines `baseline_greedy.json` and
  `baseline_greedy-discard.json` exist and their summaries (0.99 and 2.31 blinds) equal ca0c061's. The paired file
  exists (step 9 "done when").
- **+C minimum set.** run07_s1-3, run08_s1-3, gapw01_s1-3, slot01_s1-3, ft01_s1-3@1M: 15 rows, all present (paired
  file lines 6, 9, 12, 15, 17, 19, 61, 65, 69, 72, 76, 80, 116, 118, 120). Step 10 asked for "ft01's final rows (plain
  + C)"; both are there (`ft01_sK@1M` greedy and `+shopC`).
- **Escalation rule.** Honest agents (run07 on, 88 comparable rows): exactly one differing seed in all 26,400 paired
  games, gapw01_s2+shopC seed 100276, 23 -> 24 blinds. 23 >= 21, so it is an Ante 8 game; the row's win count moves by
  1 against 4 Ante 8 games (rule: not more than the Ante 8 count). No honest seed below 21 blinds differs. **Not
  triggered**, as the file says (`reevaluate_42404f6_paired.txt:134`) and the TSV row 37 says.
- **The one changed game.** `notes/decisions/reevaluate_42404f6/boss_replay_output.txt` shows the same jokers and the
  same Ante 8 boss (`bl_final_acorn`) on both versions, 23 blinds / 0 wins on ca0c061 and 24 / 1 on 42404f6. Amber
  Acorn's blanked joker rows are the one #30 change that reaches honest agents (facts §4, lines 81-86), so the
  attribution is the only candidate; it is inferred from the facts, not observed in the observation arrays, and the
  entry's wording ("so the network saw less and played differently") is acceptable for that.
- **Ante 8 bound.** Plan §0.2 bounded any +C mean shift at 0.08 blinds; observed 1/300 = 0.003 (paired file line 17,
  `+0.00  0.01`). Wins over the 15 +C rows 42 -> 43; wins in every other comparable row 0 -> 0; wins in the 9 new-only
  rows 0.
- **run01-run06 (legacy observation, unbounded a priori).** 36 greedy rows: 192 changed games, 1 to 12 per row; mean
  shifts -0.040 (run05_s1@2M-real) to +0.027 (run05_s2@2M-real, run05r_s2@2M), all inside their CIs. run02 sampled: 155
  changed games, +0.200, CI 0.234 (paired file line 24). run01 sampled: 1 game, seed 100016, 0 -> 1 blind (line 22).
  None of these rows carries a README conclusion within 0.2 blinds of flipping; the README table's run01-run06
  rows are history, not comparisons.
- **Second opinion.** TSV row 39: Sol recomputed 127 rows, the single honest difference, 155/300 for run02 sampled,
  9 new-only rows, 42 -> 43, and 58 not-replayed old rows. My recount agrees on every one of those numbers (58
  old-only rows = 57 +C/scripted rows + the plain `lookahead scripted` row).
- **Suite.** `logs/jdu/suite_42404f6.txt` ends "162 passed, 1 warning in 398.10s"; 0 skipped. Matches TSV row 36.

**"No conclusion changes" is justified.** Every pre-registered verdict in the README table is a within-version paired
comparison on rows whose blinds are identical game for game on both versions (honest agents), so each verdict's
numbers are literally unchanged. The only number that moves anywhere in the headline material is one win.

**What the comparison does not cover (all pre-stated in plan §B, none blocking):**
1. The 58 old rows not replayed (other shop arms B/C2/C2s/D/D2/E2 for run07, +C for older checkpoints, teacher01 and
   slot01both, ft01@500k+C, the scripted lookahead and greedy rows). Declared, and comparisons stay within one version.
2. The lookahead + C panel (plan step 13 / §F.2): a 42404f6 agent's `failure_analysis` would pair across versions
   until it runs; `scripts/failure_analysis.py:73-74` now prints the caveat. Must be in the shop01 handoff as an open
   item.
3. Plan §A's optional Cerulean Bell readout (how many +C games met the Bell at Ante 8): not done; the
   `shop_baseline/*/runs.csv` files carry no boss field, so it was not cheap. Fine to leave out; say so if anyone asks.
4. Plan §F.6's upstream note on the filtered action table: not written (nothing new under `notes/upstream/`). A goal-3
   follow-up, not part of the merge.

## 2. Is the write-up accurate? Three sentences overclaim.

Checked: entry 37 (`site/lab_notebook.html` id `jackdaw-42404f6`), `README.md:40`, `scripts/build_results_page.py:149-160`.
The table in entry 37 (73 / 15 / 36 / 1 rows; 0 / 1 / 0-12 / 155 changed games; 0.00 / 0.00 / -0.04 to +0.03 /
+0.20 +/- 0.23; wins 0->0 / 42->43 / 0->0 / 0->0) recomputes exactly. The speed numbers (1,800 -> 2,269, 721 -> 813,
104 -> 112, 859 -> 899, 25 -> 32) match TSV row 25. The page card states the run02 sampled exception correctly.

Required fixes:

1. **README.md:40** "run01–run06 means moved by at most 0.04 blinds" is false for run02's sampled row (+0.20).
   Fix: "run01–run06 greedy means moved by at most 0.04 blinds (run02's sampled row +0.20 ± 0.23, one shared random
   stream)".
2. **Entry 37, paragraph "run01 to run06 change a little"**: "The changed games end at 5 to 8 blinds, at those bosses"
   is wrong. 5 to 8 is the *lowest* changed game per row (the paired file's `min!=` column). The 192 changed games end
   anywhere from 5 to 19 blinds (e.g. run06: 16 -> 19, 14 -> 8), and the per-seed data records no boss, so "at those
   bosses" is not shown. Fix: "In every row the earliest changed game ends at 5 to 8 blinds (an Ante 2 or 3 boss);
   changed games then run on to as many as 19 blinds, because a changed observation changes the rest of that game."
3. **Entry 37 title**: "Every replayed agent plays the same, except one extra win at an Ante 8 boss" is true only from
   run07 on; run01-run06 have 192 changed games. Fix: "From run07 on every agent plays the same, game for game,
   except one extra win at an Ante 8 boss; older agents move by at most 0.04 blinds; no conclusion changes."

Minor, optional: the entry's table omits run01 sampled (1 game, 0 -> 1 blind) and random (0 changes), so its rows sum
to 125 of the 127 compared; one clause ("plus run01 sampled, one game 0 -> 1, and random, unchanged") closes it. The
"Not replayed" paragraph says "older checkpoints with shop C", which does not cover teacher01bc/bca+C, slot01both+C
or the plain `lookahead scripted` row; "other agents' and checkpoints' shop C rows, and the scripted lookahead and
greedy rows" does.

## 3. Sign off now? Yes, with (b) and (c) swapped and three items added.

Recommend the owner signs off the merge after the three fixes above land on the branch. The data is complete, the
pre-stated rule was applied, a second model recomputed it, and the suite is green on 42404f6.

Order: **(a) pin switch on the branch -> (c) merge -> (b) rebuild main's venv and run the suite in main -> (d) handoff.**
Reason: main's `.balatro` still holds ca0c061 (its `direct_url.json` says `commit_id ca0c061...`), and main's code
has no 42404f6 fixes until the merge; rebuilding main's venv before merging would make main's suite fail with the
`TypeError` of facts §2 for the whole gap. The suite already passed on 42404f6 in the worktree, so nothing is lost by
merging first. This is also the plan's own order (step 12).

Add to the brief's list (all from plan step 12, missing from (a)-(d)):
- After the rebuild, check `direct_url.json` in main's `.balatro` reads `42404f6...` before running the suite.
- Give the owner the two published URLs (README lines 30-31) *after* the merge: the pages are served from main's
  `site/`, so entry 37 and the upgrade card are not visible until then (plan step 11's "done when" is not yet met).
- Close out: delete the jackdaw-upgrade heartbeat (TSV row 5), write the TSV close row, and put two open items in the
  shop01 handoff: the lookahead + C panel on 42404f6 (about 6 h) and the upstream note on the filtered action table.
- Commit `requirements.txt` with the exact comment the plan gives ("from 2026-10-31; results before that used
  ca0c061"); `tests/fixtures/42404f6/*.npz` are already tracked.

## 4. For the owner: what this means for the win-rate goal

- Nothing about the goal moved. The win rate with shop C is still about 1% (43 of 4,500 games in the 15 replayed
  shop C rows; 42 before), and no agent has won with its own shop. The one extra win is a *simulator* change on one
  game, not a better agent, and it is counted as a version difference, never as progress.
- The two things 42404f6 does change at Ante 8 (hiding face-down jokers under Amber Acorn; the Cerulean Bell flag fix)
  touch only the blind that decides a win. From now on, compare a 42404f6 agent only with 42404f6 rows, which is why
  every main row was replayed before shop01 starts.
- Speed: training is about 5% faster for run07's recipe and about 28% for ft01's (one short run); that buys a little
  box time, not a better policy. A Rust port was measured and declined for now (entry 37, "What this does and does
  not mean").
- The path to a higher win rate is unchanged: the shop must be learned (L2, shop01 next; `notes/decisions/handoff.md`).
