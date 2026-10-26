# Advisor note: teacher01 amendment 1 gate and close-out (read 27 Oct 2026, round 3)

Evidence: `notes/decisions/teacher01_campaign.tsv` rows 2026-10-26T15:15:28Z (amendment 1), 15:17:07Z (tooling),
15:54:35Z (gate); `runs/teacher01bca_s1/bc_log.json`; `logs/shop_panel_teacher01bca_s1.log`;
`data/jackdaw_ca0c061/shop_baseline/teacher01bca_s1+shopC/runs.csv`, `teacher01bc_s1+shopC/runs.csv`,
`run07_s1+shopC/runs.csv`, `data/jackdaw_ca0c061/step0_lookahead_shopC/per_seed.csv`; `runs/teacher01_data/`;
`scripts/hand_features.py` (structural_combos), `scripts/honest_view.py`, `scripts/scored_menu.py`,
`notes/decisions/training_process_audit.md` item 6. Diagnostics run here (read-only, one core each): the amended and
frozen seed-1 clones on seed 1's 1,801 held-out hand decisions, split by action kind, tie status, value gap and menu
coverage; paired panel tables; menu coverage of the teacher's plays and discards over all 435 games.

## Summary

1. The gate was applied as stated: rule and settings logged at 15:15, before the clone and panel; flags, saved epoch,
   held-out set and pairing all check; -1.47 +/- 0.55 is below the -1.0 line even at the top of its interval.
2. "Higher agreement, worse play" is half noise and half a real mechanism. Against the frozen clone the amended one
   is -0.29 +/- 0.57 (102 seeds better, 106 worse): not worse, not better. The agreement gain (+0.052) came almost
   entirely from the teacher's tie-break states (0.358 to 0.513), where the choice carries no value; on decisions
   where the teacher's two options differ in value, agreement is identical (0.302 both) and the amended clone is
   wrong on the kind more often (213 against 172 of 646). Where the teacher strongly prefers a discard it discards
   less (0.724 against 0.836). Exact agreement with argmax labels is not a proxy for play.
3. The write-up may claim that cloning the lookahead into this network from 29k decisions lands 1 to 2 blinds below
   run07 + C on three seeds, with the loss in Antes 1 to 3 and the same boards; it may not claim that DAgger would
   not have helped, that imitation cannot work, or that the network cannot hold the teacher.
4. Measured ceiling for the next recipe: the honest menu scores about 4 of about 205 legal plays per decision and
   the discard menu about 3 of about 194 discards. 27.7% of the teacher's plays and 26.1% of its discards land on
   slots with no feature at all; on those plays the clones agree 1.3% and 4.7%. My recommendation for the next
   pre-registration is a per-slot action head that scores every slot from that slot's own cards and menu entries
   (audit item 6), cloned from the same data; the alternative is a full menu (bounds for every legal play), which
   costs env speed.

## 1. Was the gate applied as stated?

Yes. Checked:

- **Order.** The amendment row (15:15:28Z) records the owner's approval, the exact flags (`--lr 3e-3 --epochs 70
  --keep-best`), the gate rule (mean >= -0.5 go; <= -1.0 stop; between, back to the owner) and the consequence of
  each branch, before the tooling row (15:17:07Z) and the gate result (15:54:35Z). The pre-registration file has no
  amendment section; its own text says amendments live as dated rows in the TSV, so the TSV row is the record.
- **Flags.** `runs/teacher01bca_s1/bc_log.json` args: lr 0.003, epochs 70, keep_best true, vf_coef 0.5, batch 256,
  seed 1, data `runs/teacher01_data`; 435 games, 26,255 training decisions, 44 held-out games, the same held-out
  seeds as the frozen `teacher01bc_s1` (checked equal), so the two clones' agreement figures are paired.
- **Saved epoch.** `best_epoch` 24; the per-epoch `heldout_hand` at epoch 24 is 0.4808 and the saved model's
  per-phase held-out selecting_hand is 0.481, so the saved weights are the epoch-24 ones. The curve peaks there
  (0.466 at 20, 0.473 at 30, 0.451 at 40, 0.439 at 70; held-out nll rises from 1.677 at 24 to 1.916 at 70), so the
  selection did what the amendment said, and the figure is optimistic by construction, as the row states.
- **Panel.** 300 seeds, greedy, shop C; arm A identical to the plain row (0 seeds differ); paired against the recorded
  `run07_s1+shopC` rows: 9.74 against 11.21, -1.47 +/- 0.55. The interval's top is -0.92, below -0.5, so the stop
  branch holds regardless of the noise. Also -3.35 against lookahead + C.

One remark, not a fault: the gate was one seed, as pre-stated. The frozen clones' three-seed spread was 1.1 blinds
(-1.06 to -2.19), so a one-seed gate at -1.47 could have come out at -0.9 with another seed and sent the thread back
to the owner rather than to stop. The decision is right by the rule; the write-up should say the gate was one seed.

## 2. Why did higher agreement give no better play?

**First, the size of the effect.** On the 300 paired seeds the amended clone scores 9.74 against the frozen clone's
10.03: -0.29 +/- 0.57, better on 102 seeds, equal on 92, worse on 106. The question "why worse" has no measured
answer; the measured answer is "no better". What follows explains why +0.052 agreement bought nothing.

**Where the agreement came from** (seed 1 held-out, 1,801 hand decisions; menu-argmax reference in brackets):

| | frozen s1 | amended (bca_s1) |
|---|---|---|
| exact agreement | 0.429 | 0.481 |
| mean probability on the teacher's action | 0.155 | 0.331 |
| tie states, teacher's two options equal in value (n 505) | 0.358 | 0.513 [0.713] |
| shortcut states, teacher just plays its best hand (n 650) | 0.611 | 0.634 [0.646] |
| searched non-tie states (n 646) | 0.302 | 0.302 |
| play-or-discard right | 0.760 | 0.802 |
| kind wrong on searched non-tie | 172 of 646 | 213 of 646 |
| student discard share (teacher 0.269) | 0.417 | 0.280 |
| teacher discards, student plays | 0.171 | 0.347 |
| teacher strongly prefers discard (v gap >= 0.1, n 225): student discards | 0.836 | 0.724 |
| teacher strongly prefers play (gap <= -0.1, n 50): student plays | 0.460 | 0.700 |
| teacher plays a slot the menu scored (n 932) | 0.650 | 0.767 |
| teacher plays a slot the menu left at zero (n 385) | 0.013 | 0.047 |

The +0.052 is 94 decisions: 78 of them on tie states, where the teacher's label is the tie-break toward "play"
(`baselines.py` line 231) and either option is worth the same; the rest on scored play slots. On the 646 decisions
where the two options differ in value, nothing moved, and the kind decision got worse: the amended clone discards
less where a discard is clearly better (0.724 against 0.836) and plays more where the teacher discards (0.347 against
0.171). The mechanism is the loss: cross-entropy on argmax labels weights every decision the same, 29% of hand
decisions are ties broken toward play, and the better-fitted clone learned "play when unsure" more faithfully. The
frozen clone's over-discard was the opposite error, and on the panel they cancel to the same blinds.

**On the panel** the two clones lose in different places with the same result: deaths by the end of Ante 2 are the
same (74 against 73; run07 40), by Ante 4 199 against 186 (run07 156), Ante 5+ 101 against 114 (run07 144). Steps per
blind beaten 7.98 against 8.51 (run07 8.30): the amended clone plays through. On the 14 seeds where run07 scored 18
or more it averages 13.9 against the frozen clone's 17.6 (run07 20.6); on the 40 seeds where run07 died early it is
ahead of both (5.7 against 5.0 and 3.2). Jokers at the end of Ante 4 games 4.68 / 4.65 / 4.67: boards the same.

**What the agreement readout should have been.** Agreement on searched non-tie decisions (flat at 0.302) and the
kind error weighted by the value gap (worse) predicted the panel; exact agreement (up) did not. Readout 2 in the
write-up should report the non-tie figure beside the exact one, and any future bar should be set on it.

## 3. What the write-up may and may not claim

**Supported by the evidence:**

- Behaviour cloning of the lookahead (draws 8, depth 2) with shop C, into the run10 network (ScoredMenuPolicy, 64x64
  Tanh, five menu weights) from 435 games / 29,198 decisions, cross-entropy on the teacher's action plus a value
  term, lands 1 to 2 blinds below run07 + C on the panel: -1.18 +/- 0.47, -2.19 +/- 0.56, -1.06 +/- 0.46 on three
  training seeds at the frozen 20 epochs, and -1.47 +/- 0.55 on seed 1 with the amended schedule; about 3 below
  lookahead + C (13.09).
- The loss is in Antes 1 to 3 with the same boards (shop C), on hand play: per-blind clear rates 2 to 4 points below
  run07 on blinds 1 to 9 and equal from blind 10; deaths by Ante 2 roughly double run07's (64 to 85 against 32 to 41).
- Held-out agreement with the teacher on hand decisions is 0.40 to 0.48 and plateaus near 0.50 under 10x the
  epochs or 10x the learning rate (D1 to D3, bca_s1); the plateau is followed by over-fitting (train 0.90 at 200
  epochs), so at this data size and class the fit is data-limited, not step-limited, after about 25 to 70 epochs.
- Exact agreement with the teacher's action is not a proxy for blinds: about 29% of hand decisions are tie-breaks,
  and the +0.052 bought there changed nothing on the panel.
- Structural coverage: the honest menu scores about 4 play slots and the discard menu about 3 discard slots per
  decision; 27.7% of the teacher's plays (49% of them five-card plays, 77% in states where no scored play clears)
  and 26.1% of its discards land on slots with no feature; the clones agree on those plays 1 to 5% of the time.
- The recorded `hands_left` / `discards_left` columns in `runs/teacher01_data` are stale (jackdaw's top-level
  field); labels and observations are not affected; the recorder is fixed for later recordings.
- The primary verdict (teacher01_sK after DAgger against run07_sK + C) was not measured: amendment 1's gate stopped
  the plan before step 3. The secondary readout 1 (pre-DAgger) is the result.

**Not supported; the write-up should say so where a reader might infer it:**

- *That DAgger would not have helped.* No DAgger round was run; compounding error on the student's own states was
  never measured. The evidence shows a fit defect on the teacher's own distribution large enough to explain the gap,
  which is why DAgger was not worth 5 h on these students, not that DAgger is ineffective.
- *That imitation of the lookahead cannot work, or that the lookahead is a poor teacher.* One policy class, one data
  size (29k), one loss (equal-weighted argmax cross-entropy), no value-weighted or ranking loss, no PPO fine-tune,
  greedy evaluation only. The teacher's own panel score (13.09) is unchanged.
- *That the network cannot represent the teacher.* Train accuracy reached 0.90 at 200 epochs: the class can fit the
  data; it does not generalise from 26k decisions. More data would raise the plateau by an unknown amount.
- *That the students are worse than run07 at hand play in general.* Conditional on reaching Ante 4 they clear blinds
  at run07's rate; the deficit is early deaths.
- *Anything about the students' own shop play.* The plain rows (2.0 to 2.4 blinds) measure a policy that never saw a
  shop state; they are a gate for model loading, not a result.
- *That the 0.481 is the student's agreement.* It was selected on the held-out set; report it as optimistic, and the
  frozen 20-epoch figures (0.429 / 0.462 / 0.399) as the unselected ones.

## 4. The next pre-registration

**Question.** Does a policy class with a route from each action slot's own features to that slot's logit hold the
lookahead's decisions, where the 64-unit bottleneck did not? Cloned from the same `runs/teacher01_data`, judged first
on held-out agreement on searched non-tie decisions and on the two uncovered sets (zero-menu plays, unrated
discards), then on the panel against run07_sK + C and, paired, against the frozen clones teacher01bc_sK + C.

**One change: a per-slot scoring head (audit item 6; run10_s1.md's "per-slot action head is next").** For each of
the 640 slots, build that slot's features from the recorded observation alone: the cards it selects (the slot-to-combo
map is fixed given the hand size, which I verified on every held-out decision: legal plays equal C(h, 1..5)), summed
or pooled from `hand_card` (8 x 15), the card count, the kind (play or discard), and the slot's five menu entries;
concatenate a context vector from the existing trunk (hands and discards left, chips needed, the hand summary, the
deck tallies, jokers); a small shared MLP gives one logit per slot; masking as now. The critic stays as it is. Reasons:

- It addresses both measured holes with the observation we have: a slot with zero menu entries still has its cards,
  so the 27.7% of plays and 26.1% of discards that currently have no route get one, and the exact-discard choice
  (0.28 to 0.35 even on rated slots) gets per-slot card information rather than a 64-unit summary.
- No env change, so recording, panels and a later PPO fine-tune run at today's speed, and the 435-game set is reused
  as recorded (observations and masks unchanged; only the two stale columns are unusable).
- The test is cheap: cloning is minutes; a seed-1 clone and one panel (about 35 min on 6 workers) settle whether to
  continue, as amendment 1 did.

**Main risk.** The lookahead's discards rest on depth-2 draw statistics (8 draws, two steps) that no per-slot feature
carries; the deck tallies in the hand summary are a one-step proxy. The head may lift play agreement a lot (the
teacher's play choice is a deterministic function of the cards and jokers) and discard agreement little; if the panel
then still trails run07 + C, the limit is the discard decision, and the next lever is the loss (weight the kind
decision by the recorded `v_discard - v_play`) or more data, not the head again. Second risk: engineering, a new
policy class in `scored_menu.py`'s style that `MaskablePPO.load` restores, with the slot map as a buffer per hand
size; a day or two of thread time with tests before any clone runs.

**Expected cost on the 8-core box.** Tooling 1 to 2 days (no CPU); clones 3 x about 5 min; gate panel 35 min;
three A + C panels about 1 h 45 min; DAgger as frozen (about 5 h, 6 workers) if the gate passes. Under a day of box
time to the cloning verdict.

**Alternative, weaker on cost: a full menu.** Score every legal play with `Scorer.bounds` (about 205 slots x 2
bounds at about 1 ms each, about 0.4 s per hand decision) instead of the structural 4, and rate more discard keep
sets. It fills the same play hole through the existing linear bias with no new policy class, but the recorded
observations would have to be regenerated by replaying the 435 games (about 50 core-minutes, parallel), panels
slow to about 20 s per game, and PPO fine-tuning at 5M steps becomes impractical; the discard hole stays (rating
194 keep sets with 6 draws each is about 1 s per decision). Reasonable as a one-off ceiling check, not as the recipe.

**An add-on the owner can take or leave, independent of the class:** record another 435 TEACH games (seeds 435 to
869, about 6.7 h unattended on 6 workers, recorder already fixed). D1's over-fit says every class will be
data-limited at 26k decisions; doubling the set is the cheapest way to find out by how much, and it keeps the box
busy while the head is written.
