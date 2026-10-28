# gapw01 pre-registration

Draft of 28 Oct 2026 by the gapw01 thread, from the advisor note that proposed the experiment
(`notes/decisions/advisor/next_after_slot01.md`) and the facts gathered in `notes/decisions/gapw01_facts.md`.
Revised the same day after the fresh advisor's review (`notes/decisions/advisor/gapw01_draft_review.md`: seven
required changes, all applied; numbers checked in the log). Revision check by the same reviewer: freeze after three wording fixes (applied). Frozen: sha256 and commit in the
`freeze` row of the campaign log; later changes are dated amendment rows written before they take effect. Under the owner's standing instruction (28 Oct, "ask the advisor and finish autonomously") a fresh Fable
advisor, not the one that proposed gapw01, reviews this draft in place of the owner; the freeze is a log row with
the sha256 and commit of the final file (`notes/decisions/gapw01_campaign.tsv`).

## Question and hypothesis
slot01's copies play through where the teacher discards. On held-out teacher states, the student's play-or-discard
choice (the "kind") is wrong on decisions that hold 33% of the teacher's value gap (slot01_s1 0.330, s2 0.306,
s3 0.328), and most of that loss sits where the teacher discards and the student plays (149 of slot01_s1's 196
wrong-kind non-ties, 25.5 of 29.7 gap units). On the panel, slot01_s1 dies holding a discard in 53% of its deaths
(run07 19%), and from those positions the lookahead clears 71% of the blinds. The cloning loss weights every
decision equally: the 3.5 decisions per game where the gap is 0.2 or more carry 65% of the total gap.

**Question:** does a loss that pays for the kind in proportion to the teacher's value gap teach the student to
discard where the teacher does, and does that buy blinds?

**Hypothesis:** the gap-weighted kind term cuts the share of gap lost on the second recorded batch (below) from
about 0.31 to 0.24 or less, the copies die holding discards less often, and gapw01_sK + C beats slot01_sK + C per
panel seed.

## Recipe (one change from a named baseline)
**Baseline:** slot01's frozen recipe, `train_bc.py --data runs/teacher01_data --policy slot --lr 3e-3 --epochs 70
--keep-best --seed K --torch-threads 1` (`notes/decisions/slot01_preregistration.md`, sha256 72bdcf87…); its copies
`slot01_s1`, `slot01_s2`, `slot01_s3`. Same data, held-out games per seed, trunk and head initialisation, batch
order, keep-best criterion (exact held-out hand-play agreement) and critic loss.

**The change: one extra loss term**, `--gap-weight LAMBDA`:

    loss = CE(label) + vf_coef * MSE(value) + LAMBDA * mean_over_batch( e_i * gap_i * -log P_i(teacher's kind) )

- `gap_i = |v_discard - v_play|`, the teacher's recorded option values (chance of clearing the blind).
- `e_i = 1` on a hand decision the teacher searched (both values recorded), with a gap above zero, and the slot
  head on (`slot_head.slot_layout`'s `on`: hand play, hand-size setting 8 or less, at least one card in hand);
  `e_i = 0` elsewhere. In the training data: 5,280 of the 5,889 searched non-ties (the other 609 have the head off,
  where the slot-to-cards map does not hold).
- `P_i(kind)` is the masked policy distribution's total probability over that kind's slots (play slots or discard
  slots, `slot_layout`'s kind table), the distribution greedy play takes its argmax from.
- The teacher's kind is the kind of its label. On every eligible decision this equals the side with the higher
  value (0 mismatches of 5,280; facts section 1).
- The mean is over the whole batch (256 decisions, about 18% of them eligible: 4,733 of seed 1's 26,255 training
  decisions). Per decision, the term weighs LAMBDA x gap against the label cross-entropy's 1: at the mean eligible
  gap 0.144 that is 0.7 / 2.2 / 6.5 for LAMBDA 5 / 15 / 45. The gradient-norm clip (0.5) rescales the whole gradient,
  so a large term also shrinks the cross-entropy's effective step: watched in the exact-agreement curve.
- The term reaches head-off states (609 non-ties) only through the shared trunk. On the panel the head is off on 5.8
  to 8.7% of slot01's hand decisions.
- The log's `kind_term` is the unweighted term (before LAMBDA).
- `--gap-weight 0` (the default) gives slot01's loss bit for bit (test below).

The label cross-entropy stays: the term only adds weight to the kind; which discard (the slot within the kind) is
still learned from the label alone.

**The gate set: batch 2.** `runs/teacher01_data2` (435 TEACH games, seeds 435 to 869; the training data is seeds 0
to 434, overlap 0) was never used to train slot01 or gapw01. The LAMBDA choice and the mechanism gate are evaluated
on all of it (`agreement_readout.py --run R --eval-data runs/teacher01_data2`; 17,307 hand decisions, 5,774
non-ties). slot01_s1 / s2 / s3 lose 0.311 / 0.308 / 0.312 of the gap there (head-on part 0.271 / 0.274 / 0.249,
head-off 0.040 / 0.033 / 0.063; `data/gapw01/batch2_slot01_sK.json`), bootstrap sd by game about 0.014. The 44
held-out games (sd about 0.04; keep-best already selects on them) stay as readout 1, labelled optimistic. Batch 2 is
spent as the gate set: it is not added to any training data while gapw01 is open.

**Lambda pilot, seed 1 only.** Three clones, LAMBDA = 5, 15 and 45, in parallel at 1 core each
(`--out runs/gapw01_l{5,15,45}_s1`). (The proposal's 2 / 5 / 15 was shifted up: at LAMBDA 2 a mean eligible
decision gets 0.3 of the cross-entropy's weight, and the discard mass must move from 0.24 to above 0.5 before the
greedy choice flips; facts section 2.) Choice: the lowest batch-2 share of gap lost, among clones whose batch-2
student discard share is 0.40 or less (above that is over-discarding, the frozen clones' failure; slot01_s1 0.251,
teacher 0.27). Boundary rules, stated now: if LAMBDA 45 is chosen, one more clone at 135 before the choice (135 is the last pilot point:
no further clone whatever it shows); if every
clone over-discards, one more at 2, then choose. The choice is a log amendment row before seeds 2 and 3 train, with
the source folder and the sha256 of its `final.zip`; that clone is copied to `runs/gapw01_s1` (gapw01_s1). All
pilot folders are kept.

## Gates on seed 1
1. **Mechanism gate, before any panel:** the chosen clone's batch-2 share of gap lost is 0.26 or less (slot01_s1
   0.311, about 3.5 sd above). If it fails: stop, no panel, advisor round (owner's standing instruction).
2. **Panel gate:** gapw01_s1 + C minus slot01_s1 + C, per panel seed: mean at or above +0.2, clone seeds 2 and 3;
   at or below -0.3, stop and report seed 1; between, an advisor decides (owner's standing instruction).

## Primary result and verdict rule
Per panel seed (300 seeds, offset 100000, greedy), gapw01_sK + shop C minus the recorded slot01_sK + shop C, K = 1,
2, 3. **IMPROVES** if every seed's mean difference is above zero and the three-copy mean (per panel seed, the
mean of the three gapw01 copies minus the mean of the three slot01 copies) has a 95% CI above zero; **WORSE** if every
seed's mean is below zero and that CI is below zero; otherwise no measured difference. No seed dropped or replaced.

Sizing: slot01's copies-mean CIs were +/- 0.32 to 0.42 (head alone +0.56 +/- 0.32; vs the frozen clones
+0.61 +/- 0.42). With a half-width near 0.35 the rule detects a true gain of about +0.5 with roughly 80% power and
will often miss +0.3 (a true +0.3 gives "no measured difference" more often than not). One seed's own CI is about +/- 0.5 and is not part of the rule.

Reported beside it, per seed: gapw01_sK + C minus run07_sK + C (the project bar: every CI above zero would be the
first clone past run07 + C), and the copies-mean minus the lookahead + C.

## Secondary readouts, predictions stated now
1. Agreement on batch 2 per seed (each copy; head-on and head-off parts reported): share of gap lost 0.24 or less
   (slot01 0.311 / 0.308 / 0.312), its head-on part 0.19 or less (0.271 / 0.274 / 0.249). On the held-out games,
   same games as slot01_sK (optimistic; `agreement_readout.py` with its kind-error-by-gap table): share of gap lost
   (slot01 0.330 / 0.306 / 0.328) reported; kind error in the gap >= 0.4 bin
   0.25 or less (slot01 0.47 / 0.36 / 0.37, n 40 / 42 / 43; that bin holds 13 to 17 of the 31 to 33 points of
   gap share lost); searched non-tie agreement above 0.40 (0.325 / 0.374 / 0.369); zero-menu play agreement unchanged at 1-3%; student discard share 0.29 to 0.34
   (slot01_s1 0.28, teacher 0.27), above 0.40 is over-discarding. Watch (no-harm check, not a prediction): exact
   agreement within +/- 0.03 of slot01_sK's.
   Keep-best interaction, per clone: the kept epoch's held-out share of gap lost beside the minimum over epochs
   (`heldout_gap_lost`, logged each epoch) and that epoch. A difference above 0.03 points to a kind-aware keep-best as
   the next experiment, not an amendment to this one.
2. Failure analysis of gapw01_s1 + C (method of entry 27): deaths holding discards 53% -> 40% or less; the
   lookahead still clears about 70% of those blinds; discards left unused per death 1.54 -> 1.0 or less (run07
   0.57); games ending by Ante 2 below slot01_s1's 63.
3. Panel: copies-mean minus slot01 +0.3 to +0.8; minus run07 -0.5 to +0.1; games scoring 0 blinds 12 or fewer per
   copy (slot01_s1 7, slot01both_s1 18).
4. Hand-play diagnostics on panel seeds 100000-100049, own shop (as slot01 readout 4): best combo on offer, discards
   per blind, cards per discard. slot01_s1 already discards 2.38 times per blind (lookahead 2.37), so the prediction
   is on what it throws: the share of five-card discards falls from 66% toward the lookahead's 40%.

## Monitoring and stop rules
- The two seed-1 gates are the only stops.
- Per clone: held-out exact and non-tie agreement per epoch (logged, as slot01), plus the new term's value per epoch.
  A clone with held-out hand agreement below 0.45, a kept epoch after 40, or a kept epoch of 3 or earlier (slot01
  kept 16 / 16 / 7) is reported, never dropped.
- Panels: 0 unexplained score checks; arm A identical to the plain row.

## Tooling, test-first, before the pilot
- `train_bc.py --gap-weight` (default 0) and the per-epoch log of the term.
- Tests (red, then green): with `--gap-weight 0` the loss and the parameters after a few steps equal the code
  without the term exactly; the term is zero on ties, unsearched decisions, head-off decisions and other phases;
  `P(kind)` sums the masked probabilities over the right block (play block and discard block, with and without a
  discard left); a positive weight raises the teacher's kind's probability after one step on a toy batch.
- `agreement_readout.py`: a kind-error-by-gap table (bins 0-0.1, 0.1-0.2, 0.2-0.4, 0.4+; per teacher kind), the share
  of gap lost split head on / head off, and `--eval-data` (score a run on a named folder; refuses its training games).
- Registration of the gapw01 model set in `reevaluate.py` and `scripted_shop.py` (same env flags as slot01).

## Expected cost on the Linux box (8 cores, 14.5 GB)
Tooling about 2 h of thread time. Pilot: three clones at 1 core each in parallel, 38 to 56 min each as measured
under load for slot01 (the term adds a sum over the slot blocks, small next to `slot_term`), plus about 1 h if a
boundary clone (135 or 2) is needed; batch-2 and held-out readouts a few minutes per clone. Seed-1 plain rows and
A + C panel about 40 min on 6 workers. Seeds 2 and 3: clones in parallel about 1 h, panels 2 x 30 min. Failure
analysis of seed 1 about 1 h on 6 workers. About 5 to 6 h of box time; no new recording.

## Risks stated now
- **Noisy weights, measured small where it matters.** The gap is an 8-draw, depth-2 estimate. On 569 re-searched
  held-out decisions (facts section 3) a fresh search keeps the sign of every gap >= 0.4 and 98 to 100% of gaps
  0.2 to 0.4, at about 0.9 of the recorded size; below 0.1 the sign holds 64 to 69% of the time, and those decisions
  get small weights.
- **Mass versus argmax.** Greedy play takes the single best slot. Where the teacher discards and slot01_s1 plays,
  the student's best play slot holds a median probability of 0.47 and its best discard slot 0.09 (facts section 2),
  so the discard mass must rise a long way before the argmax flips. The mechanism gate measures the argmax.
- **Over-fitting the high-gap decisions.** 1,529 training decisions with gap >= 0.2 over 70 epochs; keep-best selects
  on exact agreement, not on the term, so the kept epoch may come before the kind is learned. The per-epoch log shows
  both.
- The kind can improve while the discard slot within it does not (slot01_s1 picks the teacher's discard slot on 41%
  of its correct-kind discards), so blinds may move less than the gap readout.

## Exit from the cloning route (a recommendation, not a pre-registered consequence)
The advisor round after the verdict decides. The recommendation stated now: return to PPO (a fine-tune of the best clone with shop C in the loop) if the mechanism gate fails at every
pilot LAMBDA, or if the mechanism works on three seeds (batch-2 share of gap lost 0.24 or less) and the copies-mean
gain over slot01 has a CI including zero.
