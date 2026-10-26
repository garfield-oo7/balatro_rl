# Advisor note: teacher01 dataset and the first clones (read 26 Oct 2026)

Evidence: `runs/teacher01_data/game_*.npz` and `.json` (435 games, 29,198 decisions), `runs/teacher01_data/config.json`,
`runs/teacher01bc_s1..3/bc_log.json` and `logs/teacher01bc_s1..3.log` (the three finished 20-epoch clones),
`/tmp/bc_smoke/bc_log.json` (the 1-epoch smoke), `scripts/record_teacher.py`, `scripts/train_bc.py`,
`scripts/baselines.py` (ScriptedPlayer.hand_action), `notes/decisions/teacher01_preregistration.md`. Diagnostics run
here: a read-only pass over every npz (label, mask, return, phase and option-value statistics), the argmax of each
recorded menu against the teacher's label, and a replay of games 0-39 through `make_teacher_env` with shop C to type
every hand label (268 s, one core). No training, no panel, no code edits.

## Summary

1. The dataset is fit to clone from. Labels are legal, games are not degenerate, the teacher scores as it does on the
   panel, and hand play has real content: 17,527 hand decisions with about 407 legal actions each, 76% plays and 24%
   discards. Two phases are near-trivial (blind_select always label 0; round_eval one legal action) and should stay
   out of the headline agreement, as the thread already does. One recorded column is wrong: `hands_left` and
   `discards_left` read jackdaw's stale top-level field, not the live counter. The teacher itself reads the live one.
2. The clones are under-fit, not over-fit. Held-out selecting_hand agreement 0.399 to 0.462 is *below* 0.515, the
   agreement a plain argmax of the recorded honest menu gets against the same labels, and the five menu weights ended
   at about 0.89 / 0.89 / 0.09 / 0.29 / 0.36 against run10's 6.2 for the play weights. Adam moves a parameter by at
   most about one learning rate per update; 20 epochs is about 2,060 updates, so a weight that starts at 0.5 cannot
   pass about 1.1. The recipe cannot reach the policy it is supposed to clone within its own step budget. Train and
   held-out accuracy are within 0.03 and both still rising at epoch 20.
3. The DAgger round should wait for the owner's decision on an amendment. Its retrain uses the same 20-epoch recipe
   from a fresh initialisation, so it would reproduce the under-fit, and its 300 teacher-labelled games (about 5 h)
   would be collected on the states of a student that is weaker than the menu-argmax baseline.

## 1. Is the dataset fit to clone from?

**Integrity.** Every label is legal under its recorded mask and `acted == label` in all 29,198 decisions (beta 1.0;
checked for every file). Returns reproduce the per-decision discount (the test `test_recorder_saves_legal_labels...`
covers this; the recorder's `return_` loop is the same code). No game hit the 600-step cap (max 183 env steps).
Games have 9 to 133 decisions (mean 67.1). The three 0-blind games (seeds 205, 282, 408) each have exactly 8 hand
decisions in the first Small blind, 4 hands and 4 discards used: hard deals, not a broken recorder.

**Teacher quality on the TEACH deals.** Blinds 12.92 +/- 0.41 (sd 4.41 over 435 games), 3 wins, Ante 5+ 291 of 435 =
67%, against lookahead + C on the panel 13.09 +/- 0.49 and 67% (campaign row 2026-10-26T12:16:35Z). The blinds
histogram is bimodal at 11 to 14 (233 games) with a tail to 24; 16 games ended at 3 blinds or fewer.

**Phase composition** (all 435 games):

| phase | decisions | share | legal actions per decision | label |
|---|---|---|---|---|
| selecting_hand | 17,527 | 60.0% | mean 407.5 (min 18, max 543); 0 forced | 0.756 PlayHand, 0.244 Discard (replay of 40 games, 1,670 decisions) |
| blind_select | 6,053 | 20.7% | mean 5.5 (1 to 10); 0.2% forced | always action 0 (SelectBlind), 6,053 of 6,053 |
| round_eval | 5,618 | 19.2% | 99.8% have one legal action | always action 0 (CashOut) |

So blind_select is not forced by the mask (the other 4 or 5 legal actions are joker and consumable sales; shop C
does not restrict them), but it is forced by the teacher's constant choice. round_eval is forced by the mask.
Both are learnt to 1.000 after one epoch (smoke, `/tmp/bc_smoke/bc_log.json`) and contribute 40% of the overall
accuracy for free; the overall 0.651 / 0.675 / 0.644 of the clones is therefore 0.40 + 0.60 x selecting_hand. The
thread's decision to report selecting_hand on its own (campaign row 2026-10-26T11:49:46Z) is right. One number from
blind_select still matters: its held-out nll, 0.012 to 0.021 at epoch 20, means the student puts about 1 to 2% of
its probability on a sale at each blind select. Greedy rows never see it; the sampled rows (readout 9) and readout 5
(sales outside the shop) will, at roughly one sale per 50 to 100 blind selects.

**Hand labels.** The lookahead labels are 75.6% plays and 24.4% discards; discards are mostly of 4 or 5 cards (366 of
408), plays mostly of 4 or 5 cards (754 of 1,262) with 180 single-card plays. Among plays and discards offered, the
table lists about 205 plays and 194 discards per decision, so the teacher's label is one of about 400; the
majority label (action 435, 9.4%) is a five-card discard. Chance agreement is 0.0025, the majority class 0.094.

**Reference agreement without any network.** The argmax of the recorded honest menu (`obs_menu`, the lower
score bound of each play) agrees with the teacher's label in 0.515 of hand decisions; `obs_menu_high` 0.511; the
discard menus 0.066 and 0.112; the hidden menu 0.052. So about half of the teacher's decisions are "play the best
play on offer", which a single menu weight reproduces; the rest (when to discard, and which keep set) is what the
network has to add.

**Return and value scale.** Rewards are -0.02 per recorded step, +0.98 per blind cleared, +1.98 with an ante, -1.02
at a loss, and 11.98 at a win (the shop's -0.02 steps are folded into the preceding cash-out decision: -0.06, -0.08,
-0.10). Returns (gamma 0.99 per recorded decision) have mean 5.08, sd 4.79, variance 22.9, range -1.18 to 24.4. A
constant critic therefore has MSE 22.9, times vf-coef 0.5 = 11.5, which is the epoch-1 loss of 12.6 to 13.1 minus a
policy nll of about 2.6. At epoch 20 the loss is 4.66 to 4.79 with train nll 1.82 to 1.85, so the value term is
about 2.9 (MSE about 5.9, 74% of the return variance explained) and 61% of the total loss. One mismatch to note for
the follow-up fine-tune only: `return_` discounts per recorded decision while PPO discounts per env step, with
shop C's steps in between, so the cloned critic's scale is a little higher than PPO's own targets.

**Where the teacher is indifferent.** The option values are recorded for 62.8% of hand decisions (the rest are the
shortcut: a clearing play or no discard left). Where both are present, `v_discard == v_play` exactly in 46.5% of
decisions and within 0.05 in 65.8%; the tie-break picks play (`baselines.py` line 231: `(kv[1], kv[0][0] == "play")`).
So in about 29% of all hand decisions the play-or-discard label is a tie-break with no value behind it. The label is
still deterministic given the state, but a student that disagrees there loses nothing in the game. Held-out
agreement therefore under-states the student's quality; readout 2 would read better weighted by `|v_play - v_discard|`
or restricted to decisions with a gap above 0.05 (a readout, not a recipe change).

**The one bad column.** `hands_left` and `discards_left` are read from `raw.get("hands_left")`, jackdaw's top-level
field, which is `None` until the first play of a game and otherwise lags (a fresh env after selecting the first blind:
top-level `None`, `raw["current_round"]["hands_left"]` 4; after one play, top-level 3). In the data, the first hand
decision of a blind shows (3, 4) 1,695 times, (2, 4) 1,294, (0, 0) 534 and (4, 4) never; 867 of the 1,438
first-blind decisions read (0, 0). The teacher is unaffected: `ScriptedPlayer.hand_action` goes through
`prepare_state` (jackdaw's `scoring_view`), and it searched in 987 of those 1,438 first-blind decisions (68.6%,
against 62.3% later), which it could not do if it saw `discards_left == 0`. The test in `tests/test_teacher_route.py`
asserts the recorded value equals `raw.get("hands_left")`, so it passes while both are wrong. Consequences: the
timing analysis the recorder's docstring promises needs `current_round` (as `failure_analysis.py` lines 221 and 281
already do), and nothing in the cloning loss touches these columns. Observations, masks and labels are unaffected.

## 2. Reading the clones: under-fit, over-fit, or value swamping?

The per-epoch rows (`runs/teacher01bc_sK/bc_log.json`):

| | s1 | s2 | s3 |
|---|---|---|---|
| held-out selecting_hand accuracy, epoch 20 | 0.429 (n 1,801) | 0.462 (1,718) | 0.399 (1,775) |
| held-out selecting_hand nll | 3.28 | 3.07 | 3.39 (uniform over 407 legal: 6.0) |
| overall held-out accuracy, epochs 15 / 20 | 0.626 / 0.651 | 0.648 / 0.675 | 0.628 / 0.644 |
| train minus held-out accuracy, epoch 20 | 0.027 | -0.002 | 0.032 |
| loss, epoch 20 | 4.78 | 4.79 | 4.66 |
| menu weights (low, high, hidden, discard p, discard ratio) | 0.88, 0.89, 0.09, 0.29, 0.36 | 0.90, 0.90, 0.09, 0.29, 0.37 | 0.89, 0.89, 0.10, 0.29, 0.37 |

**Verdict: under-fit, by a wide margin.** Four signs, each measured:

- Held-out selecting_hand agreement (0.40 to 0.46) is below the 0.515 of a plain honest-menu argmax on the same
  labels. A policy with one large menu weight and nothing else would beat all three clones.
- Train and held-out move together (gap at most 0.03) and both still climb at epoch 20 (+0.016 to +0.027 over the last
  five epochs). Over-fitting would show the gap opening while held-out flattens; it has not begun.
- The menu weights moved from their initial 0.5 / 0.5 / 0 / 0 / 0 to about 0.89 / 0.89 / 0.09 / 0.29 / 0.36. The
  run10 network that this policy class is meant to hold ended with play weights 6.24 / 6.09 and discard weights
  1.12 / 1.32 (run10_s1.md). Adam's per-parameter step is bounded by about one learning rate when gradients point the
  same way; 20 epochs x ceil(26,255 / 256) = 2,060 updates x 3e-4 = 0.62, and the weights moved 0.39. To reach 6 at
  this learning rate the schedule needs about 18,000 updates, roughly 180 epochs. This is a mechanism, not a guess:
  the recipe cannot express the teacher within its budget whatever the data.
- The 64x64 heads have 546,118 parameters (features 3,875 wide) on 26,255 training decisions, so capacity is not the
  limit; the number of steps is.

**Is the value loss swamping the policy?** Partly, through one channel only. Actor and critic share no parameters
(`CombinedExtractor` has 0 parameters; `share_features_extractor` is True but the extractor only flattens), so the
value gradient cannot pull the policy weights directly. It does couple through `clip_grad_norm_(policy.parameters(),
0.5)`: the clip acts on the global norm over both heads, so while the value gradient is large (MSE 22.9 at the start)
the policy and menu-weight gradients are scaled down by the same factor. The epoch 1 to 2 dip in every seed (overall
accuracy 0.565 to 0.507, which is selecting_hand falling from about 0.27 to about 0.18 while the loss drops 13 to 8)
is consistent with the critic taking the gradient budget first; after epoch 4 the value MSE is small enough for the
policy to climb. The value term is still 61% of the loss at epoch 20. Not proven: grad norms per head are not logged.
A cheap diagnostic without a recipe change is to log the pre-clip norm of the policy and value gradients per epoch.

**Thresholds to watch, under any schedule.**

- Held-out selecting_hand accuracy above 0.515 (the menu-argmax reference) is the first bar: below it, the clone is
  not even using the menu. The ceiling is unknown; the tie-break share (about 29% of hand decisions carry no value
  difference) suggests that agreement far above about 0.8 would mean memorising tie-breaks rather than strategy.
- Under-fit: train minus held-out accuracy under 0.03 and both rising over the last five epochs.
- Over-fit: held-out selecting_hand accuracy falling for 3 consecutive epochs while train rises, or a gap above 0.05;
  the held-out selecting_hand nll rising while train nll falls is the earlier signal.
- Value swamping: a drop in held-out accuracy in the same epochs the loss falls fastest (the epoch 1 to 2 pattern);
  resolved when the value MSE reaches about a quarter of the return variance (about 5 to 6 here) and accuracy climbs.
- Menu weights: the play weights (first two) heading toward run10's 6; the discard weights toward 1 or above.
- blind_select held-out nll below 0.01 before any sampled row is run (1 to 2% sale probability per blind at 0.012 to
  0.021 now).
- The hold-out set differs per seed (`rng.choice(seeds, ...)` seeded with `--seed`), 44 games each, so held-out
  accuracies across clones are on different games; the +/- 0.03 spread between s2 and s3 includes that.

**Candidate amendments** (none decided; each is an owner-approved amendment row before it runs). The clone costs
85 s for 20 epochs on one thread, so any of these is minutes.

1. *More epochs* (for example 100 to 200). Addresses the step budget directly, including the Adam bound on the menu
   weights. Risk: over-fitting the 546k-parameter heads on 26k decisions once the menu weights settle; watch the gap
   and the held-out nll. Worked if held-out selecting_hand passes 0.515 and keeps rising with the gap under 0.05, and
   the play weights pass about 3.
2. *Higher cloning learning rate* (for example 1e-3). Same effect, fewer epochs; the menu-weight bound becomes about 2
   per 2,060 updates, still short of 6. Risk: noisier heads, the epoch 1 to 2 dip larger. Worked if the same bar is
   passed by epoch 20 with no held-out decline.
3. *A separate, larger learning rate for the five menu weights* (an Adam parameter group, say 1e-2). Targets the
   mechanism with the smallest change to everything else; the run10 PPO also moved these weights over millions of
   steps. Risk: little; the weights are five scalars, and a bad value shows as weights overshooting then oscillating.
   Worked if the play weights reach 3 to 6 within a few epochs and selecting_hand jumps above 0.515 early.
4. *Lower vf-coef or normalised returns* (divide targets by sd 4.8, or vf-coef 0.1). Removes the clip coupling and
   the epoch 1 to 2 dip. Risk: the saved critic's scale no longer matches PPO's targets for the follow-up fine-tune
   (SB3 does not rescale values; a normalised critic would need the same scaling at fine-tune), and a weaker critic
   is a worse starting point for it. Worked if the early dip disappears and selecting_hand at epoch 20 rises without
   touching the policy learning rate. A variant with the same aim and no scale change: clip the two heads' gradients
   separately.

Only option 3, or option 1 at enough epochs, can reach run10-sized menu weights; options 2 and 4 alone do not. The
cheapest honest test is one clone per option at seed 1 compared on the same held-out games, which is a few minutes
each; the choice of which to make the amended recipe is the owner's.

## 3. What the data says will go wrong in DAgger and the evaluation

- **DAgger should wait for the amendment decision.** Step 3 retrains from a fresh initialisation with the same 20
  epochs on the union, so the primary student inherits the under-fit; the 300 DAgger games cost about 5 h of teacher
  labelling (the recording took 6 h 44 min for 435 games) on the states of a student weaker than the menu argmax, and
  those states would not be the final student's. Secondary readout 1 (pre-DAgger students on the panel) is in the
  frozen plan and is panel compute only; it is informative now (does 0.43 agreement already beat run07 + C?) and does
  not prejudge the amendment.
- **The held-out set changes when the DAgger folder is added.** `train_bc.py` draws the held-out games from the
  sorted list of all seeds with the same `--seed`; adding seeds 10000+ changes the draw, so the post-DAgger held-out
  agreement is on different games and includes student-visited states. Readout 2 should be reported on the TEACH games
  only, or the comparison stated as not paired. Tooling, not recipe.
- **DAgger data share.** About 100 games x fewer decisions than the teacher's 67 (a weaker student dies earlier)
  against 29,198: roughly 15% of the union. One round at beta 0.5 will shift the state distribution only slightly;
  `student_moves` in the DAgger `.json` files gives the on-policy disagreement rate and should be reported.
- **Tie states in DAgger.** The teacher's label at 29% of hand decisions is a tie-break; a student that chooses the
  other option there is not drifting. Reading `student_moves` without the option values will overstate disagreement.
- **Sales at blind select.** With 1 to 2% probability per blind select at the current nll, sampled rows and DAgger
  (student acts deterministically, so not there) will show occasional sales; readout 5 catches it. Greedy rows are
  safe while action 0 has the highest logit, which it does on every held-out blind_select (1.000).
- **Evaluation gate.** Arm A reproducing the plain greedy row is a model-loading check; the encoding gate is the
  bitwise replay test. Neither checks the two stale columns; nothing at evaluation reads them.
- **Fine-tune later:** the return discounting per recorded decision (not per env step) and vf-coef 0.5 mean the
  critic is a little high for PPO's targets; the follow-up pre-registration should state it.
