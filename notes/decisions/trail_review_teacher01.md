# Independent trail review: teacher01

Reviewed 27 Oct 2026 by a thread that did not do the work. Scope: the frozen pre-registration, the campaign log
(`notes/decisions/teacher01_campaign.tsv`, 23 rows), the three advisor notes, lab-notebook entry 33
(`site/lab_notebook.html`, `id="teacher01"`), the README row (`README.md` line 44), `git log`, the panel CSVs, the
`bc_log.json` files, the recorded games, the logs and the systemd journal. Read-only; the only file written is this one.
Checks ran with `.balatro/bin/python` on 2 cores (recomputations from CSVs and npz files, a re-evaluation of four
saved clones on seed 1's held-out hand decisions, and the two teacher-route test files).

## Attention

Most serious first. None of these changes the result: every clone + C is below run07 + C, every interval is below
zero, and the gate stop follows the amendment's rule. The flags are about wording that goes past the evidence, and
pre-registered readouts that are missing without a note.

1. **"Half the teacher's labels are ties" is wrong. About 29% of hand-play labels are ties.** This is in `README.md`
   line 44 ("half the teacher's labels are ties") and in entry 33's Learn section ("Here half the labels were ties").
   Recomputed from `runs/teacher01_data/*.npz`: 5,112 decisions have v_play == v_discard. That is 46.5% of the 11,001
   *searched* hand decisions, 29.2% of the 17,527 hand decisions, and 17.5% of all 29,198 decisions. The body of entry
   33 gives the correct figure ("46.5% of searched hand decisions"), and so does advisor round 3, line 111 ("about 29%
   of hand decisions"). Only the two short forms are wrong.
2. **"The amended one under-discards" contradicts its own source.** This is in entry 33, section "The amendment and
   the gate". The advisor's table (`teacher01_gate_closeout.md` line 72) gives the amended clone's discard share as
   0.280, against the teacher's 0.269, which is the teacher's level. Entry 33 itself says that lr 3e-3 "brings
   discarding back to the teacher's level". What the table does show is that the amended clone puts its discards in
   the wrong places. It plays where the teacher discards in 0.347 of those states (frozen clone 0.171). Where the
   teacher strongly prefers a discard, it discards in 0.724 of cases (frozen clone 0.836). Suggested wording: "the
   frozen clone over-discards; the amended one discards as often as the teacher but in the wrong states". The thread
   has not recomputed these per-kind figures (log row 2026-10-26T13:23:48Z says so). I could not recompute them
   either without an environment replay, because the npz files do not record each slot's action kind.
3. **"It reaches 90% on its training games" mixes overall agreement into a hand-play claim.** This is in entry 33's
   "Not supported" paragraph and its "train 90%" sentence. The 0.898 figure is D1's *overall* training agreement at
   epoch 200 (`runs/teacher01diag_D1/bc_log.json`). It includes blind_select and round_eval, which are 10,529 of the
   26,255 training decisions and score 100% by construction. Derived hand-play training agreement is (0.898 × 26,255
   − 10,529) / 15,726 ≈ 0.83. The point still holds (the network fits its training games far better than the held-out
   ones), but the number is overstated. The same mix appears in advisor round 3, line 129.
4. **"Agreement on the decisions where the teacher has a preference tracked the panel better" rests on one
   comparison.** This is in entry 33, "What this does and does not mean". The evidence is one pair: frozen against
   amended seed 1. Non-tie agreement was 0.302 for both, and the panel difference was −0.29 ± 0.57, which contains
   zero. A flat measure next to an inconclusive panel result does not show that the measure tracks the panel. Suggested
   wording: "exact agreement rose while play did not; agreement on non-tie decisions stayed flat. One comparison, on
   one seed."
5. **Some pre-registered readouts are skipped without a note.** The pre-registration says a readout that is not run
   is stated as not run (line 46). Entry 33's "Not run" list names readouts 4 (failure bands), 8, 9 and 10, but not
   these:
   - Readout 5, "sales made outside the shop per game" (pre-registration line 49). It appears nowhere: not in the log,
     the entry or the README. `events.csv` records only the shop and pack phases, so the panel CSVs do not hold the
     figure. Jokers held at game end were reported (log row 2026-10-26T15:55:20Z).
   - Readout 2, "on matched panel states" (line 46). The pre-registration allows this to be "stated as not run". It is
     not stated.
   - Readout 6's required caveat: copy-to-copy spread of about ±0.4 (line 75). Entry 33 gives −1.48 ± 0.38 without
     it. The result is well past ±0.4, so this is a completeness point only.
   - Readout 7, seed 2. Entry 33 gives seeds 1 and 3 with no intervals and does not say why seed 2 is missing.
     run10_s2 stopped at 1M, which log row 2026-10-26T15:55:20Z records.
6. **The headline "Stopped before DAgger by a pre-stated gate" is accurate but leaves out context.** The gate was
   stated before the gate run: row 2026-10-26T15:15:28Z, then the gate unit started at 15:17:07Z. But amendment 1
   added the gate after readout 1 (WORSE on all three seeds) was known. Before that, the thread held the frozen
   DAgger step on its own call at row 2026-10-26T12:18:35Z, before any owner answer. Every step is logged, and the
   owner approved the amendment. A reader of the headline should still know that the frozen primary was abandoned by
   an amendment written after a secondary result, not by a stop rule in the frozen file. The entry body says the
   primary was never measured, but not that the gate came in after readout 1.
7. **The diagnosis bar was missed, and the next step went ahead without it.** Row 2026-10-26T12:31:43Z pre-stated
   that "a fix works if held-out hand-play agreement passes 0.493 with train minus held-out under 0.05". No knob
   passed that bar (row 12:45:25Z: D1 0.460, D2 0.448, D3 0.466). The thread then read a tie split instead. Amendment
   1 adopted lr 3e-3 with 70 epochs, a combination no diagnosis run had tested, and the bar was dropped. The advisor
   (round 2, line 125) had suggested exactly that bar as a check before freezing. All of this is logged openly, and
   the panel gate replaced the bar. It is a goalpost move the owner should know about.
8. **The frozen file contradicts itself on readout 1.** In `teacher01_preregistration.md`, lines 66-67 (Settings 2)
   say "Recipe step 4 and secondary readout 1 move to that follow-up". Line 45 defines secondary readout 1 as the
   pre-DAgger clones, which is the readout that was run and that carries the result. This is probably the draft's
   old numbering. It does no harm, but the frozen text is ambiguous, and no log row resolves it.
9. **Two "same as run07" statements are close but not exact.** Both are in entry 33.
   - "Jokers held, matched by the ante a run ends in, are identical (advisor)". Ante 4 enders hold 4.65 to 4.76
     jokers (clones) against 4.67 (run07), but Ante 3 enders hold 4.35 to 4.55 against 3.94 to 4.43. "Close" is
     accurate; "identical" is not.
   - "Clones that reach Ante 4 clear its blinds as well as run07 does". The frozen clones clear Ante 4 in 58 to 62%
     of runs that reach it, against run07's 62 to 64%. The amended clone clears 53%.
10. **Trivial: one log figure is slightly off.** Row 2026-10-26T12:18:35Z says "train within 0.03 of held-out". Seed
    3's gap is 0.033 (0.676 against 0.644).
11. **Open close-out items under protocol step 7.** `notes/decisions/handoff.md` was last committed on 25 Oct and is
    not rewritten. I found no show-me-your-work audit file for teacher01. The owner's chat approvals ("Approve";
    "process with this" on option A) cannot be checked from files; I took them as recorded in the log rows. I checked
    only that the results page mentions teacher01, not its numbers.

## Checks and results

### 1. The frozen file's sha256

- `sha256sum notes/decisions/teacher01_preregistration.md` gives `85325df0…a94aee8b5603`, and so does
  `git show b4922ec:` of the same file. Both match the freeze row (2026-10-26T05:31:33Z, commit b4922ec).
- The file has had no commit since the freeze. **Pass.**

### 2. Amendments took effect only after a row recording the owner's answer

The order of events, all times in UTC and taken from the log, git and `journalctl --user`:

| Event | Time |
|---|---|
| Freeze row and commits b4922ec and dff498d | 05:31:33Z |
| Unit teacher01-record started (command identical to recipe step 1) | 05:31:39Z |
| Code changes before cloning (16e97f6, train_bc per-phase report) | 11:49:46Z |
| Clones teacher01bc-s1..3 started (`--epochs 20 --seed K`, defaults lr 3e-4, vf 0.5, holdout 0.1, as frozen) | 12:16:35Z |
| Diagnosis units D1..D3 started (labelled not experiment seeds) | 12:31:43Z, same as their row |
| Readout 1 unit started | 12:45:25Z, same as its row |
| Owner asked about the amendment | 13:23:48Z |
| Amendment 1 row (owner answer recorded) and commit 104c09f | 15:15:28Z |
| `--keep-best` commit c4971b3 and gate unit teacher01bca-gate started | 15:17:07Z |
| Gate result row | 15:54:35Z |

- Amendment 1 is the only amendment, and its row comes before its effect. The amendment's flags match
  `runs/teacher01bca_s1/bc_log.json` args (lr 0.003, epochs 70, keep_best true, seed 1, vf 0.5).
- No record_teacher.py commit lands while the recording is running. The live-counter fix (54354f0) was committed at
  12:33:36Z, after the recording finished at 12:16Z, and it touches only metadata columns.
- I confirmed that the code changes left training unchanged:
  - `teacher01bc_s1` and D1 (built before and after 16e97f6 respectively) have identical loss and held-out figures
    over epochs 1-20.
  - D3 (before `--keep-best`) and `teacher01bca_s1` (after) are identical over epochs 1-20.
- **Pass**, with Attention items 6 and 7 as context.

### 3. Numbers against the data

Paired differences are per panel seed: mean, with 1.96 × sd / √300. They come from
`data/jackdaw_ca0c061/shop_baseline/*+shopC/runs.csv` and `step0_lookahead_shopC/per_seed.csv` (lookahead, arm C).

| Readout | Recomputed | Write-up | Match |
|---|---|---|---|
| teacher01bc_s1 − run07_s1 | −1.183 ± 0.467 (10.027 vs 11.210) | −1.18 ± 0.47 | yes |
| teacher01bc_s2 − run07_s2 | −2.190 ± 0.562 (9.550 vs 11.740) | −2.19 ± 0.56 | yes |
| teacher01bc_s3 − run07_s3 | −1.057 ± 0.458 (10.320 vs 11.377) | −1.06 ± 0.46 | yes |
| teacher01bca_s1 − run07_s1 | −1.470 ± 0.552 (9.740 vs 11.210) | −1.47 ± 0.55 | yes |
| bca_s1 − bc_s1 | −0.287 ± 0.566, 102 better / 106 worse | −0.29 ± 0.57, 102 / 106 | yes |
| Copies mean (3 clones − 3 run07) | −1.477 ± 0.376 (9.97 vs 11.44) | −1.48 ± 0.38 | yes |
| Clones − lookahead + C | −3.060 ± 0.529, −3.537 ± 0.608, −2.767 ± 0.530 | −3.06, −3.54, −2.77 (log); "−2.8 to −3.5" (entry) | yes |
| bca − lookahead | −3.347 ± 0.545 | −3.35 (advisor) | yes |
| Lookahead − run07_sK | +1.877, +1.347, +1.710 | +1.35 to +1.88 | yes |
| bc_s1 − run10_s1; bc_s3 − run10_s3 | −1.357 ± 0.511; −1.437 ± 0.479 | −1.36 ± 0.51; −1.44 ± 0.48 | yes |
| bc_s2 − run10_s4 (reference) | −1.587 ± 0.549 | −1.59 ± 0.55 | yes |
| Ante 5+ (clones, bca, run07, lookahead) | 38.0 / 37.3 / 38.3; 33.7; 48.0 / 50.0 / 46.7; 66.7% | 38 / 37 / 38; 34; 47-50; 67% | yes |
| Games ended by Ante 2 / by Ante 4 | 73 / 85 / 64, bca 74; run07 40 / 32 / 41; lookahead 23. By Ante 4: 186 / 188 / 185, bca 199; run07 156 / 150 / 160; lookahead 100 | same | yes |
| Jokers at end (clones; run07) | 3.98 / 3.86 / 4.10; 4.22 / 4.39 / 4.26 | same | yes |
| README mean ante (with C) | 3.87 / 3.73 / 3.96, bca 3.80 | 3.73-3.96 | yes |
| README max | 24 blinds | 24 blinds | yes |
| Arm A gate | 0 of 300 seeds differ from the plain greedy row, for all four clones (panel ckpt jsonl against `per_seed.csv`) | "identical" | yes |
| Plain own-shop rows | 2.01 / 1.94 / 2.09, bca 2.37 (`logs/reevaluate_teacher01bc*.log`) | same | yes |
| Recording | 435 games (seeds 0-434), 29,198 decisions (hand 17,527, blind_select 6,053, round_eval 5,618), 0 illegal, 0 student moves, 3 wins, blinds 12.922 ± 0.415, Ante 5+ 66.9%, 40.0 CPU-h, wall 24,270 s = 6 h 44 min | same | yes |
| Teacher settings | `ScriptedHandModel` uses DRAWS, DEPTH = 8, 2 (`lookahead_shop_panel.py:41`); config.json has TEACH prefix, shop C, run10 encoding | as frozen | yes |
| Held-out hand agreement at epoch 20 | 0.429 / 0.462 / 0.399; bca 0.481 at best_epoch 24 (train 0.738, held-out 0.682 overall); menu weights as logged | same | yes |
| Still rising over epochs 15-20 | +0.025 / +0.027 / +0.016 | same | yes |
| D1 / D2 / D3 | peak overall held-out 0.6955 at epochs 71 / 76; 200-epoch train 0.898 / 0.902 against held-out 0.669 / 0.662; final hand 0.460 / 0.448 / 0.466 | same | yes; the "about 0.50 hand play at the peak" is derived (forced phases at 100%), not logged |
| Menu-argmax agreement | 0.515 on all hand decisions; 0.4925 / 0.5285 / 0.4744 on each seed's held-out games | 0.515; 0.493 / 0.529 / 0.474 | yes |
| Ties | 5,112 of 11,001 searched (46.5%) | 46.5% | yes; see Attention 1 for "half" |
| Seed-1 split (frozen / bca / D1 / D3; recomputed by loading the models) | shortcut 0.611 / 0.634 / 0.612 / 0.635; tie 0.358 / 0.513 / 0.489 / 0.495; non-tie 0.302 / 0.302 / 0.283 / 0.272 (n 650 / 505 / 646) | advisor tables | yes (the thread had not recomputed these; now done) |
| Stale counters | `hands_left` is 0 at the first decision of all 435 games | as stated | yes |

Not recomputed: the advisor's discard shares (0.417, 0.280, 0.269), per-kind errors, the 1.3% and 4.7% agreement on
uncovered slots, and the 27.7% / 26.1% coverage figures. All of these need the slot-to-kind map, which the npz files
do not store. Entry 33 labels the coverage figures and the 41.7% / 26.9% as the advisor's.

### 4. Claims beyond the evidence

Attention items 1 to 4 and 9. Everything else entry 33 claims is supported. Its "Not supported" paragraph is sound
(DAgger never run; one network class, one data size, one loss; one-seed gate). The 48.1% is marked optimistic, and the
primary is stated as not measured.

### 5. Unrecorded actions and skipped requirements

- **Actions without a log row:** none found. Every systemd unit in the journal (teacher01-record, teacher01-bc-s1..3,
  teacher01-diag-D1..D3, teacher01bc-eval, teacher01bca-gate) has a row. Every `runs/teacher01*` folder belongs to
  one of those units. No `teacher01_dagger_*` or `teacher01_sK` folder exists.
- **Skipped pre-registered items not stated as skipped:** readout 5's sales, readout 2's matched panel states,
  readout 6's caveat, and the reason readout 7 lacks seed 2 (Attention 5).
- **Stated as not run:** the primary rule, DAgger (recipe step 3), and readouts 4 (failure bands), 8, 9 and 10.
- **Pre-registration wording not followed:** the panel `--out` paths differ from the frozen
  `runs/teacher01_sK_shopC_panel`. They are `runs/teacher01bc_shopC_panel` and `runs/teacher01bca_s1_shopC_panel`.
  Neither of these models is the frozen post-DAgger student, so the frozen path never applied. Not a fault.

### 6. Tests for the experiment's code changes

| Commit | Change | Test | Result |
|---|---|---|---|
| 511a88a | failure_analysis.py scripted-player path | `test_failure_analysis_replays_a_scripted_players_recorded_game`, `test_scripted_players_use_the_step0_env` | present |
| 05b005a | diagnose_hand_play.py `--player` | `test_diagnose_hand_play_takes_a_scripted_player` | present |
| 16e97f6 | train_bc.py per-phase held-out | `test_train_bc_reports_heldout_agreement_per_phase` | present |
| 54354f0 | record_teacher.py live counters | replay test extended (live counters, fresh blind shows 4 hands) | present |
| c4971b3 | train_bc.py `--keep-best` | `test_train_bc_keep_best_saves_the_best_heldout_hand_play_epoch` (checks that the saved model reproduces the best epoch's figure) | present |
| 511a88a, c4971b3 | scripted_shop.py RECIPE_FLAGS and reevaluate.py rows for teacher01, teacher01bc, teacher01bca | no unit test; registration only. Arm A matches the plain rows on 0 of 300 differing seeds for every clone, which checks it end to end | acceptable |

`pytest -q tests/test_teacher_route.py tests/test_recipe_readouts.py` on 2 cores: **20 passed** in 214 s.
