# teacher01 pre-registration (DRAFT: not approved, not frozen; the owner reviews before anything trains)

Working name teacher01; rename freely. Drafted 21 Oct 2026 from the advisor's plan
(notes/decisions/advisor/run10_s1.md) while run10's seeds 3 to 6 train. Nothing here runs until the owner
approves it and it is frozen (sha256 and commit in a campaign log row); later changes are dated amendments.

## Question and hypothesis
Every PPO recipe so far lands at 11.2 to 11.7 blinds per run with scripted shop C (run07, run08, run09 arm B,
run10 seed 1). The lookahead player with shop C scores 13.09 on the same panel (entry 30), +1.35 to +1.88
per panel seed over run07 + C. run10's discard feature changed which cards the network discards but not
when it discards, and the gap to the lookahead stayed the same (advisor, run10_s1.md).

**Hypothesis:** a network trained to copy the lookahead's whole decisions (when to play, what to play, what
to discard) closes part of that gap: student + C beats run07 + C on the panel.

## Recipe
1. **Data.** `scripts/record_teacher.py --teacher lookahead` (draws 8, depth 2, as step 0) with shop C, on
   "TEACH" deals (never panel or training deals), recording every non-shop decision in the run10 encoding
   (honest menu, discard menu with 6 draws, 640 actions). Target about 20,000 decisions. Timing run (2 games,
   beside two run10 trainings, logs/teacher_timing.log): 69 recorded decisions per game, 4.8 to 6.4 s each,
   so about 290 games and about 112,000 CPU-seconds: about 4 h on 8 idle workers, about 8 h on 4 beside training.
2. **Cloning.** `scripts/train_bc.py`: the run10 network (ScoredMenuPolicy, 64x64 Tanh, five menu weights),
   cross-entropy on the teacher's label under the mask plus value regression on the recorded returns
   (vf-coef 0.5), 20 epochs, 10% of games held out. Student seeds K (network initialisation) as decided below.
3. **One DAgger round.** Each student plays 100 new TEACH games with beta 0.5 (each decision the teacher's with
   probability 0.5, the student's otherwise), every state labelled by the teacher; retrain on all data.
4. **PPO fine-tune** (secondary arm): `train_ppo_baseline.py --resume <student> --shop C --shop-pool 4` with
   the run10 flags, 2M agent steps per seed (shop C in training, as run08).

## Primary result and verdict rule
Per panel seed (300, offset 100000, greedy), student_sK (after the DAgger round, before PPO) + shop C minus
the recorded run07_sJ + shop C, J = ((K - 1) mod 3) + 1, mean with 95% CI. **IMPROVES** if every seed's CI is
above zero; **WORSE** if every one is below; otherwise no measured difference. No seed dropped; a seed stopped
by a rule is reported and counts against robustness, as run10's amendment 4.

## Secondary readouts
1. Fine-tuned students + C, same rule (does PPO keep, add to, or erode what was copied?).
2. Held-out agreement with the teacher, per phase, and on matched panel states (advisor's per-decision tool).
3. Student + C against lookahead + C on the panel: the remaining gap.
4. Ante 5+ share; plain rows (own shop); failure-analysis bands.
5. Jokers held at game end and sales made outside the shop per game (run10 seed 2's failure mode; shop C
   does not control selling at blind select).

## Monitoring and stop rules
- Cloning: held-out accuracy reported per epoch; no stop rule (no environment interaction).
- Fine-tune: training blinds falling more than 1.0 below the student's first 50k-step level over a 250k
  window -> stop and diagnose (forgetting what was copied); kl and clip as run09's.
- The 300k early-warning signs from run10 (pack openings, rerolls, card buys) reported, not gating.

## Open choices for the owner (to settle before freezing)
- Number of student seeds: three (cheap to clone; one dataset) or five (as run09 and run10).
- Whether the PPO fine-tune is in this pre-registration or a follow-up after the cloning verdict.
- Whether all students share one recorded dataset (cheaper; seeds then differ only in initialisation and
  DAgger states) or each gets its own deals.
- When to run: after run10's verdict (the box is busy until about midday 23 Oct SGT), or recording on the
  MacBook in parallel.

## Advisor comments on this draft (22 Oct, notes/decisions/advisor/run10_s1.md addendum)
- Also report students against run10_sJ + C, the recipe whose encoding they use, beside run07_sJ + C.
- Done in the tooling: the recorder stores hands and discards left and the lookahead's option values
  (`v_play`, `v_discard`) per decision, for a value-weighted loss or a timing analysis later.
- Gate, done as a test (tests/test_teacher_route.py): recorded observations replay bit for bit in a fresh
  environment, so recorder and student see the same encoding.
- Suggested settings: three student seeds on one larger dataset (about 30,000 decisions) rather than five seeds;
  the PPO fine-tune as a follow-up pre-registration; record on the MacBook now, off the Linux lanes.
