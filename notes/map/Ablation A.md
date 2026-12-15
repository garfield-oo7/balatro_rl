---
tags: [experiment]
aliases: [v3.0-myopic]
---
# Ablation A (v3.0-myopic)

**Dates:** started 13 Dec 2026 in the afternoon, evaluated early on 14 Dec. **Before:** [[notes/map/v3-0|v3.0]]. **Led to:** [[notes/map/Ablation A2|Ablation A2]]. **Twin of:** v3.0 (same training seeds 1, 2, 3, so each copy saw the same training games). Hub: [[notes/map/Experiments|Experiments]].

**The question.** v3.0 changed the network, the actions, the critic, the horizon and the reward together. Did the gain come from the long horizon and the new reward, or from what the network sees and can do?

**What changed.** Only three settings: gamma 0.99, GAE lambda 0.95 ([[notes/map/Gamma and GAE lambda|Gamma and GAE lambda]]) and the legacy reward (+1 per blind, +1 per ante, +10 for a win, -1 for a loss, -0.02 per step). It ran 30M steps, not the 20M in Neon's plan, so the learning-rate and entropy schedules matched v3.0's.

**Result.** 347 of 3,000 V3_DEV games won (11.6%), against v3.0's 249 (8.3%). All 3 copies beat their v3.0 twin (94, 129 and 124 wins). For these six models on these games the gain is solid (95% interval +1.7 to +4.9 points). For the recipe on new seeds it is only suggestive (paired t 2.3, p about 0.15).

**What else it found.**
- The old reward paid again for blinds replayed after an ante-lowering voucher. The agent bought Hieroglyph in about 30% of games. See [[notes/map/Replay loophole|Replay loophole]]. Its games without Hieroglyph still won more than v3.0's.
- It never skipped a blind, because the old reward paid nothing for a skipped one ([[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]).
- Its reported blinds beaten (18.92) count replays. Distinct blinds are 17.88 in the A readout and the [[README]], and 17.84 in the later [[notes/decisions/v3/ablation_a2/readout|A2 readout]] after a reviewer's correction. The difference is what is counted: the A readout counts Ante 0 blinds replayed after an Ante 1 Hieroglyph (73 games), and the A2 readout counts Antes 1-8 only (17.54 / 18.05 / 17.94 per copy). 17.84 is the like-for-like number. See [[notes/map/Where sources disagree|Where sources disagree]].
- The 13.7% in its learning-curve table is the first 200 games only. The full result is 11.6%.

**What it led to.** The reward differs from v3's in four ways besides the horizon, so the cause stayed open. All three council members recommended [[notes/map/Ablation A2|Ablation A2]]: the short horizon with the v3 reward.

Sources: [[notes/decisions/v3/ablation_a/hypothesis|A hypothesis]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]], [[notes/decisions/v3/ablation_a/curve_table|curve table]], `data/v3/v3_dev_eval.csv`.
