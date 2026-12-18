# Can imitation help the network win more games?

Choose A with a launch fix. Defer the split. The teacher's scratch result argues against spending a day chasing a lower bar. It leaves open whether learning from its moves before training through play would help.

Reviewed at `22a5bd77`. Paths below use `V/` for `notes/decisions/v3/`, `D/` for `V/bu_bc_ppo/teacher_dev/`, and `N/` for `V/noao_baseline/`. "Brief" means `notes/decisions/advisor/bu_bc_ppo_decision_brief.md`. "Plan" means the external `bu_swarm_brief.md` identified at Brief:22. Times are estimates.

## What the numbers establish

I summed the corrected histogram. It contains 600 games, 12.615 blinds beaten per game and 17 games at 24 blinds. The teacher skipped none. The recorded 17 wins give 2.83% with a descriptive 95% Wilson interval of 1.78% to 4.49%. The runner and evaluator both use the environment's final `run/won`. The old summaries counted 20 + 25 wins on these same deals, an excess of 28 that matches the 15 + 13 losses at 23 blinds. Those files add no independent games. The reserved test remains unplayed. This is evidence against passing the 30% gate, not a formal gate result or a ceiling on a clone. The claim that a clone "cannot" reach 10% goes beyond the evidence. (`D/dev_v5c_summary.json:2-14,27-52,91-95`, `D/dev_v5_summary.json:2-6,47-48,87`, `D/dev_v5b_summary.json:2-6,47-48,86`, `scripts/bu_teacher_run.py:85-94`, `scripts/v3_play.py:177-179`, `V/bu_bc_ppo/teacher_dev.md:10-17,67`, `V/bu_bc_ppo/log.tsv:6`.)

## Decisions

### A. Run the control first · sound with fix

The strongest objection is that a control alone cannot measure the effect of imitation. Seeing its weaknesses before designing the other arm also makes the comparison exploratory. Still, this control answers how the current network performs without scripted joker ordering. A2 changed engine and scoring route as well. Run the three training seeds for 30M steps each, then score each on the same 1,000 V3_DEV game seeds. Preserve the planned validity and collapse checks. Freeze the comparison rule before seeing results if this control will serve twice. (`N/hypothesis.md:9-18,39-48,62-89,94-109`, Plan:82-89.)

Budget 90M steps plus evaluation. The quoted 30 minutes requires 50,000 combined steps per second. The combined speed in the cited performance work is a projection, and its short three-copy test used two native threads per copy versus three in this recipe. Use the first logged pace to update the estimate. Splitting the approved joint run needs an owner amendment and nightly approval. (Brief:42-43, `V/mps_train_turbo2/report.md:116-125`, `N/env.sh:41-47`, `V/decisions.md:80`, `notes/campaign_protocol.md:17-22,30-36,64-65`.)

### B. Spend another day targeting 13% · unsound

A genuine bug fix helped once, so another could matter. But 13% requires roughly 4.6 times the observed win rate. A2's 13.6% came from different deals and scripted ordering. Matching that percentage would establish neither parity nor the clone's ability to win 10%. A day of tuning risks fitting the familiar deals and spending the one reserved test on an arbitrary threshold. Reopen only for a specific defect with a prediction testable on fresh scratch deals. (Brief:19-21,44, `V/ablation_a2/readout.md:3-5,11-14`, `V/bu_bc_ppo/teacher_dev.md:23-31,50-55,67`.)

### C. Replace win gates with behavior checks · sound with fix

This directly tests whether imitation helps after training through play. Its strongest weakness is that copying shop habits can preserve mistakes. The teacher already clears the skip and Arcana targets while winning rarely. It prices purchases using up to four earlier hands that the network cannot see together. Check decisions on unseen demonstration games and retain the clone's starting win rate, exploration check and final paired win rule. Keep the teacher offline. (`D/dev_v5c_summary.json:2-9,74-80`, `scripts/bu_teacher.py:313-335,354-364,529-546`, `V/bu_bc_ppo/teacher_dev.md:68-70`, Plan:74-89.)

Allow half a day to build plus demonstration generation, cloning and 180M training steps. At the recorded single-worker pace, 10,000 games would take about 83 minutes and yield 1.24M moves before filtering, short of 1.5M to 2M. The 42-minute estimate covers the six-copy race alone. (Brief:45-47, Plan:75-81, `D/dev_v5c_summary.json:2,14-15,94-95`.)

### Decision 2. Repeat the split · unsound as proposed

A corrected split might guide teacher repairs. It cannot answer whether imitation improves later learning. The old comparison used one historical copy and a pre-fix shop. The network skipped 3.77 blinds per game while v5 skipped none, so similar blinds beaten can hide different progress. The script still reads the bad flag, lets the teacher choose live moves and saves only aggregate outcomes. The standard evaluator refuses A2. Skip this roughly ten-minute, one-core rerun. Any future hybrid diagnostic needs explicit owner clearance for scripted play and network use, v5, fixed blind-choice ownership, and per-deal final environment outcomes. (Brief:7,48, `V/bu_bc_ppo/teacher_dev.md:36-48,57-58`, `D/split_net.txt:1-3`, `D/split_net_hand_only.txt:1-3`, `D/split_diag.py:10-24,32-41`, `D/dev_v5c_summary.json:6`, `AGENTS.md:156-158,168-171,214-216`.)

## Blockers before launch or reuse

1. **The existing launcher will refuse A.** I computed `public_view.digest()` here and got `64cabfd4…`, matching `tests/test_noao_smoke_check.py:22`. The launcher expects `ba50e1b7…`. Installation exits on the mismatch. Even after a successful run, night-one mode exits before evaluation. Verify and update the pinned source hash and job plan together, keep the checks, and include evaluation in the approved schedule. (`scripts/public_view.py:619-641`, `N/hypothesis.md:54-58`, `N/env.sh:24`, `N/prelaunch_check.sh:23-42,70`, `N/install_night.sh:31`, `N/supervisor_v3noao.sh:139,155-164`.)

2. **The proposed comparison changes several things at once.** The control ends its linear learning rate at 0.00003 and reduces exploration from 0.03 to 0.005. The warm arm uses a cosine learning rate ending at 0.00001 and exploration from 0.015 to 0.002. Either change could explain a gain. Match both schedules for a test of the warm start. Pair each training seed and game seed, report each copy's difference, and keep all copies of a deal together for uncertainty estimates. (`N/env.sh:43-46`, Plan:67,80-84,89, `N/hypothesis.md:111-116`.)

3. **Loading the clone can change the value scale and step budget.** The critic predicts future reward. The plan fits its scale on demonstrations. The trainer creates fresh reward statistics and restores them only on resume. A clone can load with both accelerators active while its predictions use the wrong units. The zip also carries optimizer state and elapsed steps, which subtract from the budget. Require a fresh PPO optimizer, zero PPO steps, matching scale statistics with fresh live games, and one approved load check that verifies these plus both accelerators. (Plan:77-81, `scripts/train_ppo_baseline.py:414-415,930-937,992-994,1064-1078`, `scripts/v3_train.py:286-302`, `scripts/v3_buffer.py:987-990`.)

4. **A passing panel alone cannot certify the promised zero counts.** A forced shop exit can pass the panel checks. The evaluation recorder keeps forced exits and hand overflow but omits shop reference overflow and action-table subsampling. Preserve and check those end counters on both arms before collecting panels if applying the Wave 1 rule. Missing data cannot establish zero. (Plan:85-88, `scripts/panel_valid.py:131-144`, `scripts/v3_eval.py:164-167,583-604`, `native/crates/balatro_native/src/native.rs:603-607`.)

5. **Protect demonstration inputs before generating labels.** The numeric deal guard omits V3_SMOKE. A mistaken `--deals 1400000:1400010` would record reserved smoke games in the same format as demonstrations. Reject all reserved blocks and accept only documented, disjoint named training shards for cloning. I found no such overlap in v5c or demonstrated draw-order leak. The scramble test reuses the original menus and legal actions, so its coverage ends there. (`scripts/bu_teacher_run.py:130-165`, `scripts/v3_eval.py:30-34,87-88`, `D/dev_v5c_summary.json:91-95`, `tests/test_bu_teacher.py:23-28,58-70`.)

6. **An empty action table can abort a demonstration batch.** In an unskippable pack with no legal moves the teacher calls `next` on an empty collection before the environment records a dead end. The runner writes games only after all workers finish. Record the failed deal, fail the gate and preserve completed games. This is a potential failure during scale-up, absent from the completed scratch sample. (`tests/test_v3_stuck_pack.py:122-134`, `scripts/bu_teacher.py:175-177,424-425,627-641`, `scripts/bu_teacher_run.py:56-59,73-78,154-161`, `D/dev_v5c_summary.json:8-13`.)

## Recommendation

Request approval for A after fixing the launch check and freezing how the control will be used. Keep the reserved teacher deals untouched and skip the A2 split. If the control repeatedly misses a useful shop decision that the teacher handles well on fresh deals, ask for C as a separate experiment with matched training settings. Judge it by paired wins after equal training, with the clone's initial behavior as a diagnostic.
