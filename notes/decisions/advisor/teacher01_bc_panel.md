# Advisor note: teacher01 pre-DAgger panel (read 26 Oct 2026, round 2)

Evidence: `data/jackdaw_ca0c061/shop_baseline/teacher01bc_sK+shopC/runs.csv` and `run07_sK+shopC/runs.csv` (K = 1, 2, 3,
300 panel seeds each, paired by seed), `data/jackdaw_ca0c061/step0_lookahead_shopC/per_seed.csv` (lookahead + C),
`logs/shop_panel_teacher01bc.log`, `runs/teacher01bc_s1..3/bc_log.json`, `runs/teacher01diag_D1..D3/bc_log.json` and
`final.zip` (diagnosis clones, seed 1, not experiment seeds), `runs/teacher01_data/` (seed 1's 44 held-out games),
the last rows of `notes/decisions/teacher01_campaign.tsv`, and my first note `teacher01_data.md`. Diagnostics run
here (read-only, one core each): the paired per-seed tables below, and the frozen s1, D1 and D3 models evaluated on
seed 1's 1,801 held-out hand decisions split by the teacher's action kind, by position within the blind and by tie
status, against the honest-menu argmax on the same splits.

## Summary

1. The clones lose to run07 + C in Antes 1 to 3, not later. Deaths by the end of Ante 2: 73 / 85 / 64 games against
   run07's 40 / 32 / 41 (lookahead 23). Per-blind clear rates are 2 to 4 points lower on blinds 1 to 9 and equal from
   blind 10 on; boards (jokers at end, matched by ante) are the same because shop C makes them; the students spend
   0.3 to 0.6 more actions per blind beaten. On the teacher's own held-out states the frozen clone discards in 41.7% of
   hand decisions against the teacher's 26.9%, and it identifies the teacher's "play the best hand" action in only 61%
   of the states where that is all the teacher does. Both are fit defects on the teacher's distribution, visible
   before any compounding. The gap to lookahead + C (2.8 to 3.5) is run07's own gap (1.7 to 1.9) plus this one.
2. The diagnosis clones say the frozen recipe is short of steps, and that more steps alone plateau: D1 (200 epochs)
   and D2 (200 epochs, vf 0.1) both peak at held-out overall 0.696 near epoch 71 to 76 and then over-fit
   (train 0.898 / 0.902 against held-out 0.669 / 0.662 at 200); D3 (lr 3e-3, 20 epochs) reaches 0.673 overall, hand
   play 0.466, with the teacher's discard rate (0.279 against 0.269). No knob passes the 0.493 menu-argmax bar on
   hand play; all three move the kind decision (play or discard) from 0.760 to 0.80 to 0.81 right.
3. Recommendation: do not spend the 5 h DAgger on the 20-epoch students. Amend the cloning recipe first (my preferred
   candidate: lr 3e-3 with about 70 epochs and the checkpoint at the best held-out hand-play agreement, tested as one
   more seed-1 diagnosis and one 10-minute panel before anything is frozen), then run DAgger on the amended students
   for all three seeds. If the amended seed-1 clone + C is still a blind or more below run07 + C, cloning into this
   policy class is the limit and DAgger will not close it; the verdict should then be written on the pre-DAgger
   evidence and the next pre-registration should change the policy class, not the schedule.

## 1. Where the clones lose

**Paired per-seed differences** (300 seeds each; mean +/- 95% CI):

| K | student + C | run07_sK + C | lookahead + C | vs run07 | vs lookahead | student > / = / < run07 (seeds) |
|---|---|---|---|---|---|---|
| 1 | 10.03 | 11.21 | 13.09 | -1.18 +/- 0.47 | -3.06 +/- 0.53 | 66 / 92 / 142 |
| 2 | 9.55 | 11.74 | 13.09 | -2.19 +/- 0.56 | -3.54 +/- 0.61 | 54 / 84 / 162 |
| 3 | 10.32 | 11.38 | 13.09 | -1.06 +/- 0.46 | -2.77 +/- 0.53 | 77 / 88 / 135 |

**The loss is early.** Games ended by the end of Ante 2: students 73 / 85 / 64, run07 40 / 32 / 41, lookahead 23.
Games ended by Ante 4: 186 / 188 / 185 against run07's 156 / 150 / 160 and the lookahead's 100. Ante 5+: 114 / 112 /
115 (38%) against 144 / 150 / 140 (48%) and 200 (67%). Per-blind clear rate (games clearing blind j over games
reaching it, mean of the three seeds), blinds 1 to 15:

```
student  0.96 0.97 0.94 0.98 0.96 0.91 0.99 0.96 0.88 0.96 0.92 0.69 0.89 0.78 0.55
run07    0.99 0.99 0.97 0.98 0.97 0.95 0.98 0.98 0.91 0.97 0.91 0.72 0.90 0.77 0.52
look     0.99 1.00 0.99 1.00 0.97 0.97 0.99 0.99 0.96 0.98 0.96 0.81 0.90 0.82 0.63
```

Blinds 1 to 9: students 2 to 4 points below run07 on most of them, 7 points on blind 9 against the lookahead. From
blind 10 on the students and run07 are indistinguishable (0.96 / 0.92 / 0.69 / 0.89 / 0.78 / 0.55 against 0.97 /
0.91 / 0.72 / 0.90 / 0.77 / 0.52); the lookahead's extra 2 blinds come from blinds 9, 11, 12 and 15 (0.96, 0.96,
0.81, 0.63). The students that survive to Ante 4 play it as well as run07; the ones that do not are the deficit.

**Not the board, not the death type.** Shop C made every shop decision for all three players, and the boards match:
games ending in Ante 4 hold 4.65 to 4.76 jokers for the students and 4.67 for run07; in Ante 5, 4.74 to 4.76 against
4.71 to 4.79. Death blind within the ante is the same mix for all three (Boss 54 to 58%, Big 27 to 31%, Small 12 to
18%; run07 Boss 56 to 61%, lookahead 57%). So the students lose on hand play in Antes 1 to 3 with the same boards.

**Where run07 is strong, the students are weakest.** On seeds where run07 scored 12 to 17 (123 to 137 seeds per K),
the students score 1.9 to 3.1 blinds less (12.17 / 11.28 / 12.45 against 14.08 / 14.35 / 14.26); where run07 scored
18+, 3 to 6 less. On seeds where run07 died early (0 to 5 blinds, 32 to 41 seeds), the students are ahead by 1.7 to
2.0 (about 5 against 3.2 to 3.7; lookahead 9.4 to 10.2). The students' early deaths are their own, not run07's hard
seeds: their outcome is less correlated with run07's than run07's copies are with each other.

**Actions per blind.** Steps per blind beaten: students 8.51 / 8.64 / 8.57 against run07 8.30 / 8.03 / 8.19. In the
same end ante the per-blind figures are close, so the extra actions sit in the early antes where the students die.

## 2. Compounding errors or plain under-fitting?

Both are present; the under-fit is measured, the compounding is its consequence. On seed 1's 44 held-out games
(1,801 hand decisions the teacher visited, so no distribution shift):

| | frozen s1 | D1 (200 ep) | D3 (lr 3e-3) | menu argmax |
|---|---|---|---|---|
| exact agreement | 0.429 | 0.460 | 0.466 | 0.493 |
| play-or-discard right | 0.760 | 0.813 | 0.795 | |
| student discard share (teacher 0.269) | 0.417 | 0.246 | 0.279 | 0 |
| teacher play, student discards | 0.266 | 0.112 | 0.147 | |
| teacher discard, student plays | 0.171 | 0.390 | 0.362 | |
| shortcut states (teacher plays best hand, n 650) | 0.611 | 0.612 | 0.635 | 0.646 |
| searched, non-tie (n 646) | 0.302 | 0.283 | 0.272 | 0.166 (plays 0.660, discards 0) |
| tie states (n 505) | 0.358 | 0.489 | 0.495 | 0.713 |
| by position in blind 1 / 2 / 3 / 4 | 0.44 / 0.39 / 0.43 / 0.42 | 0.48 / 0.40 / 0.42 / 0.49 | 0.49 / 0.42 / 0.46 / 0.40 | |

Three readings:

- **The frozen clone over-discards on the teacher's own states**: 41.7% discards against 26.9%, and it discards where
  the teacher plays in 26.6% of such states. A discard where a play was due costs a discard now and a hand later; in
  Ante 1 to 3 blinds, where the teacher clears in two or three plays, that is how a 4% death rate on blind 1 arises
  (students 0.96 against 0.99 for both run07 and the teacher, on states every player sees in every game). This is
  the one defect that the 20-epoch schedule causes and both diagnosis knobs remove (0.246 and 0.279).
- **Nobody, network or rule, reliably finds the teacher's exact best play.** On the 650 shortcut states the honest
  menu's argmax matches the teacher's exact best play 64.6% of the time (the menu is a lower score bound, not the
  score), and no clone beats 0.635 there. The remaining 35% needs the network to score hands from the flattened card
  features; 20 or 200 epochs on 26k decisions did not teach it (the D1 over-fit from epoch 71 says the data, not the
  capacity, ran out). This is a fit limit on the teacher's distribution, not compounding.
- **No sign that errors concentrate late in a blind on teacher states**: agreement is flat across positions 1 to 7
  (0.39 to 0.51 for every model). Compounding would show on the student's own states, which these are not; the DAgger
  recording is the only place it can be measured (`student_moves` per game and the labels on the student's states).

## 3. The owner's choice

Three options, none decided.

**A. Continue the frozen plan** (DAgger on the 20-epoch students, retrain at 20 epochs, about 5 h plus three panels).
Expected result: primary verdict WORSE. The retrain is the same recipe from a fresh initialisation, so it keeps the
Adam-bounded menu weights (my first note) and the over-discard; the DAgger games add about 15% to the data. The one
thing it would measure is DAgger's own effect on this recipe (readout 1 against the primary), and that at a point where
the recipe is known to be short of steps. Risk of this option: a day of box time for a verdict already readable from
the pre-DAgger panel, and the hypothesis (can this policy class hold the lookahead's decisions?) left untested.

**B. Amend the cloning recipe first, then DAgger on the amended students.** The diagnosis says: more epochs and a
higher learning rate each help a little and plateau in the same place (held-out overall 0.69 to 0.70, hand play
0.46 to 0.47), and the schedule change that matters most to blinds is probably the discard calibration (D3 0.279),
not the agreement. Candidates, with my order:

1. *lr 3e-3, about 70 epochs, checkpoint at the best held-out hand-play agreement* (not the last epoch). D3 shows the
   lr fixes the over-discard and the menu weights (1.95 / 1.98 / 1.03 / 0.31 / 2.41) in 20 epochs; D1 shows the
   plateau sits near epoch 70 at lr 3e-4. The combination is untested; one seed-1 diagnosis (about 5 min) with a
   pre-stated bar (held-out hand play at or above 0.493, discard share within 0.03 of 0.269, train minus held-out
   under 0.05) settles whether it is worth freezing. Risk: at lr 3e-3 the plateau may come earlier and over-fit
   sooner; the checkpoint rule handles that. Early stopping on the held-out games uses them for model selection, so
   readout 2 should then be read as a selected figure.
2. *Epochs about 70 at lr 3e-4* (the coordinator's example). Reaches the plateau (0.696 overall, about 0.50 hand play
   at epoch 71) but D1's final discard share of 0.246 and its 0.390 "teacher discards, student plays" say it swaps
   over-discarding for under-discarding. Safer than 1 on stability, weaker on the calibration that the early deaths
   point to.
3. *The same, with vf-coef 0.1*: D2 is indistinguishable from D1 (0.696 at epoch 76; hand play 0.448); the value
   term is not what limits the clone. Not worth an amendment on its own.

Before committing 5 h of DAgger to any amended recipe, one panel of the amended seed-1 clone + C (10 minutes on 6
workers) against run07_s1 + C is the cheap gate: within +/- 0.5 of run07, run DAgger for all three seeds; a blind or
more below, go to C. Risk of B: a dated amendment after seeing a secondary readout. It is defensible because the defect
(the Adam step bound and the over-discard) is in the recipe, was found before the primary, and the diagnosis runs are
not the experiment's seeds; the amendment row should say exactly that and pre-state the bar.

**C. Pause the DAgger step and write the verdict on the pre-DAgger evidence**, if the amended clone still trails
run07 + C by a blind. The result then is: a 64x64 Tanh ScoredMenuPolicy cloned from 29k lookahead decisions does not
reach run07's level, with agreement plateauing near 0.50 on hand play and the exact best play found in under 65% of
the states where that is the whole decision. That is the "the head cannot express the choice" branch of
run10_s1.md's decision tree, and the next pre-registration is the per-slot action head or a wider network with hand
scoring in the features, cloned from the same data (the data is reusable; only the recorder's two stale columns are
not). Risk: it declares a limit from one policy class and one data size; D1's over-fit at 200 epochs says more
teacher data (another 6.7 h per 435 games) would raise the plateau somewhat, and the note should say so.

**My recommendation: B, candidate 1, with the panel gate, then DAgger; C if the gate fails.** Not A.

## 4. What the result after DAgger would tell apart

Pair the DAgger student with its own pre-DAgger clone on the 300 panel seeds (same encoding, same shop), and read
three numbers beside the primary:

- *Panel gain at or above +0.5 with deaths by Ante 2 falling toward run07's about 40*: compounding mattered; the
  student's own states carried the errors. DAgger did its job, and a second round is the natural follow-up.
- *Panel gain within +/- 0.3 and held-out agreement on the TEACH games unchanged*: the limit is the fit on the
  teacher's distribution (policy class or data size), and more DAgger rounds will not move it. Go to C's next
  pre-registration.
- *Held-out agreement up, panel flat*: the agreement is tracking tie-break labels (29% of hand decisions carry no value
  difference), not blinds; report agreement on non-tie decisions only, as the campaign row of 12:45 already does.

Two readings from the DAgger recording itself: the `student_moves` rate per game (disagreement on the student's own
states) against the 1 - 0.43 = 0.57 on teacher states, and the share of those disagreements on tie states. A
disagreement rate well above 0.57 on the student's states is the direct signature of compounding; near 0.57, of
under-fit.

Housekeeping carried from the first note: when the DAgger folder is added, `train_bc.py` draws a different held-out
set (same `--seed`, longer seed list), so the post-DAgger agreement should be reported on the TEACH games only; the
`hands_left` / `discards_left` fix is in for the DAgger recording and the 435-game set's two columns stay stale.
