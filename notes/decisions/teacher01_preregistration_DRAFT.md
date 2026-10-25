# teacher01 pre-registration (DRAFT: not approved, not frozen; the owner reviews before anything trains)

Working name teacher01; rename freely. Drafted 21 Oct 2026 from the advisor's plan
(notes/decisions/advisor/run10_s1.md) while run10's seeds 3 to 6 train. Nothing here runs until the owner
approves it and it is frozen (sha256 and commit in a campaign log row); later changes are dated amendments.

## Question and hypothesis
Every PPO recipe so far lands at 11.2 to 11.7 blinds per run with scripted shop C (run07, run08, run09 arm B,
run10). The lookahead player with shop C scores 13.09 on the same panel (entry 30), +1.35 to +1.88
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

## Settings proposed for approval (25 Oct 2026; the thread's recommendations, not yet the owner's answers)
1. **Student seeds:** three, K = 1, 2, 3, each paired with its own run07_sK + C (J = K). Five seeds would reuse two
   run07 partners and make the intervals share noise, as run10's did.
2. **PPO fine-tune:** a follow-up pre-registration after the cloning verdict, not in this one. Recipe step 4 and
   secondary readout 1 move to that follow-up.
3. **Dataset:** one shared recorded set of about 30,000 decisions (about 435 TEACH games) for all three students.
   Stated limit: the students then differ only in initialisation and DAgger states, so their spread understates
   the dataset's own variance.
4. **Where:** the Linux box, 6 workers (swap full; handoff), about 6 to 9 h estimated from the 2-game timing run
   (measured beside two trainings), as a systemd user unit with per-game output so it resumes after a reboot.
5. **Added secondary readouts** (advisor, after run10):
   6. Copies-mean readout: mean of the three students + C minus mean of run07's three copies + C, per panel seed,
      95% CI, with the recipe-level caveat run10's trail review added (copy-to-copy spread about +/-0.4).
   7. Students + C against run10_sK + C, same rule as the primary, reported beside it.
   8. Readout 1 of run10 (best combo on offer played, discards per blind, discarded while holding a clearing hand,
      non-clearing play with discards and hands to spare) for the students and for the lookahead, on panel seeds
      100000-100049 with their own play (diagnose_hand_play.py; the lookahead needs a scripted-player path).
   9. Sampled plain rows beside greedy (reevaluate.py --modes, torch seeded per row).
   10. Share of deaths that end holding discards, and the lookahead's clear rate on those blinds, for the
       students + C, run07 + C and lookahead + C (failure_analysis.py; the lookahead + C path is new tooling,
       written test-first before the readout runs).
6. **run10 5M -> 10M:** not run (expected +0.1 to +0.3 under C, below a panel interval).

## Advisor comments on this draft (22 Oct, notes/decisions/advisor/run10_s1.md addendum)
- Also report students against run10_sJ + C, the recipe whose encoding they use, beside run07_sJ + C.
- Done in the tooling: the recorder stores hands and discards left and the lookahead's option values
  (`v_play`, `v_discard`) per decision, for a value-weighted loss or a timing analysis later.
- Gate, done as a test (tests/test_teacher_route.py): recorded observations replay bit for bit in a fresh
  environment, so recorder and student see the same encoding.
- Suggested settings: three student seeds on one larger dataset (about 30,000 decisions) rather than five seeds;
  the PPO fine-tune as a follow-up pre-registration; record on the MacBook now, off the Linux lanes.
