# teacher01 pre-registration

Approved by the owner on 26 Oct 2026 (chat: "Approve", to the six settings below). Frozen: sha256 and commit of
this file in the `freeze` row of `notes/decisions/teacher01_campaign.tsv`. Later changes are dated amendment rows,
each with the owner's recorded answer before it takes effect. Drafted 21 Oct from the advisor's plan
(notes/decisions/advisor/run10_s1.md); settings folded in 25 Oct.

## Question and hypothesis
Every PPO recipe so far lands at 11.2 to 11.7 blinds per run with scripted shop C (run07, run08, run09 arm B,
run10: 11.1 to 11.8). The lookahead player with shop C scores 13.09 on the same panel (entry 30), +1.35 to +1.88
per panel seed over run07 + C. run10's discard feature changed which cards the network discards but not
when it discards, and the gap to the lookahead stayed the same (advisor, run10_s1.md).

**Hypothesis:** a network trained to copy the lookahead's whole decisions (when to play, what to play, what
to discard) closes part of that gap: student + C beats run07 + C on the panel.

## Recipe
1. **Data.** One shared set: `record_teacher.py --teacher lookahead --games 435 --first-seed 0 --workers 6
   --out runs/teacher01_data` (lookahead draws 8, depth 2, as step 0; shop C; "TEACH" deals 0-434, never panel
   or training deals; run10 encoding: honest menu, discard menu with 6 draws, 640 actions). About 30,000
   decisions at the timing run's 69 per game; the decision count is reported, not a stop condition. Systemd unit
   `teacher01-record`; one file per game, so it resumes after a reboot.
2. **Cloning.** `train_bc.py --data runs/teacher01_data --epochs 20 --seed K --out runs/teacher01bc_sK`, K = 1, 2, 3:
   the run10 network (ScoredMenuPolicy, 64x64 Tanh, five menu weights), cross-entropy on the teacher's label
   under the mask plus value regression on the recorded returns (vf-coef 0.5), 10% of games held out by seed.
3. **One DAgger round.** Student K plays 100 new TEACH games, seeds 10000 + 1000(K-1) to + 99, with beta 0.5
   (`record_teacher.py --student runs/teacher01bc_sK/final.zip --beta 0.5 --games 100 --first-seed ... --out
   runs/teacher01_dagger_sK`); every state labelled by the teacher. Then retrain from a fresh initialisation with
   the same seed on both sets: `train_bc.py --data runs/teacher01_data runs/teacher01_dagger_sK --epochs 20 --seed K
   --out runs/teacher01_sK`. **runs/teacher01_sK is the student** of the primary result.
4. **PPO fine-tune:** not in this pre-registration (owner, 26 Oct); a follow-up pre-registration after the verdict.

Evaluation registers `teacher01` in `scripted_shop.py` (RECIPE_FLAGS run10's, TRAINING_SEEDS 1-3) and the
students' plain rows in `reevaluate.py`, the same way run10 is registered; the panel is
`scripted_shop.py --run teacher01 --models teacher01_sK --arms A C --versus run07 --record --out runs/teacher01_sK_shopC_panel`.
Gate: arm A reproduces each student's plain greedy row.

## Primary result and verdict rule
Per panel seed (300, offset 100000, greedy), teacher01_sK (after the DAgger round) + shop C minus
the recorded run07_sK + shop C, K = 1, 2, 3, mean with 95% CI. **IMPROVES** if every seed's CI is
above zero; **WORSE** if every one is below; otherwise no measured difference. No seed dropped; a seed stopped
by a rule is reported and counts against robustness, as run10's amendment 4.

## Secondary readouts
1. Pre-DAgger students (teacher01bc_sK) + C, same pairing: what the DAgger round added.
2. Held-out agreement with the teacher, per phase, and on matched panel states (a per-decision tool not yet written; reported if built, otherwise stated as not run).
3. Student + C against lookahead + C on the panel: the remaining gap.
4. Ante 5+ share; plain rows (own shop); failure-analysis bands.
5. Jokers held at game end and sales made outside the shop per game (run10 seed 2's failure mode; shop C
   does not control selling at blind select).

## Monitoring and stop rules
- Cloning: held-out accuracy reported per epoch; no stop rule (no environment interaction).
- Recording: games finished and decisions recorded checked from the output folder; a worker error stops the
  unit and is diagnosed before a restart (resumes by skipping finished games).
- No PPO training in this pre-registration, so run09's kl, clip and blinds stop rules do not apply.

## Expected cost on the Linux box (6 workers)
Recording about 6 to 9 h (435 games; scaled from the 2-game timing run measured beside two trainings); cloning
minutes per student; DAgger about 3 to 5 h (300 games, the teacher labels every state); three A + C panels and
the readouts as run10's per seed. Total about two days of box time.

## Settings (proposed 25 Oct, approved by the owner 26 Oct)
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

## Advisor comments on the draft (22 Oct, notes/decisions/advisor/run10_s1.md addendum)
- Also report students against run10_sJ + C, the recipe whose encoding they use, beside run07_sJ + C.
- Done in the tooling: the recorder stores hands and discards left and the lookahead's option values
  (`v_play`, `v_discard`) per decision, for a value-weighted loss or a timing analysis later.
- Gate, done as a test (tests/test_teacher_route.py): recorded observations replay bit for bit in a fresh
  environment, so recorder and student see the same encoding.
- Suggested settings: three student seeds on one larger dataset (about 30,000 decisions) rather than five seeds;
  the PPO fine-tune as a follow-up pre-registration; record on the MacBook now, off the Linux lanes.
