---
tags: [concept]
---
# KL and PPO update size

**Measured in:** [[notes/map/v3-1|v3.1]] against [[notes/map/Ablation A2|Ablation A2]]. Hub: [[notes/map/Concepts|Concepts]].

PPO, the training method, changes the network in small steps. Four numbers in the training log describe those steps:
- **approx_kl:** how far one update moved the policy's choice probabilities. 0 means no change.
- **Clip fraction:** the share of samples where a probability moved more than 20%. PPO stops pushing on those.
- **Entropy:** how spread out the choices are. High is close to random.
- **Explained variance:** how much of the real returns the critic predicts. 1 is perfect.

**What was found (15 Dec, v3.1 at 2.25M steps).** v3.1's first updates were 4 to 6 times smaller than A2's. The cause is how each network scores plays at the start. In A2, each of the 436 play and discard slots has its own output row, and those rows move a lot from the first update. In v3.1 one shared hand head scores every slot and starts at zero, so at first the scores are the [[notes/map/Scored menu|Scored menu]] bias alone. The gap closed by about 600k-700k steps. After about 800k steps v3.1's updates were larger than A2's.

v3.1 beat fewer blinds per training game than A2 from 150k to 650k steps, then more from 1M steps on. These are training games with sampled moves, not the evaluation. v3.1 is also more decisive by then, and sampled play favours a decisive policy, so part of its lead may vanish under greedy evaluation. That the small early updates caused the lag is inferred, not tested.

**The lesson, and its scope.** A small approx_kl alone does not mean slow learning. It measures how far the policy moves, not whether it moves the right way. The 16 Dec correction adds the limit: that holds for the first 700k steps, which is what the tests covered. The later rise had another cause, and reusing the rule for it hid that cause. Nothing in the live run was changed. The early lag cost about 50k to 100k steps, and a recipe that started faster would save under 5% of a 30M-step run.

**The watch item it left.** By 2M steps v3.1's updates were larger than A2's, approx_kl 0.023 against 0.013, mostly in the shop and pack choices. The note called that "not a problem while blinds keep rising", and said to check for back-and-forth churn "if the 5M curve point disappoints".

## What the full run showed (16 Dec)

The watch item named the right risk. v3.1's updates stayed larger than A2's for the whole run, by 2.0 times over 2M to 5M and by about 3 times from 10M on. At 10M, approx_kl was 0.034 against 0.012 and clip fraction 0.15 against 0.08. v3.1 won 80 of 3,000 games against A2's 408. The likely reason the updates grew is [[notes/map/Latent growth|Latent growth]], which no training run has yet tested.

**Post-mortem of the mid-run call.** Five things went wrong, from the deep dive and the note's own correction.

1. The condition stopped holding and nobody re-read it. v3.1's training blinds beaten went flat from about 4M steps: 8.06 at 4M, 8.00 at 5M, 8.12 at 10M.
2. The yardstick favoured v3.1. A skipped blind is not beaten, and over 3M to 12M steps A2 skipped 2 to 4 times as often, so v3.1 stayed ahead on blinds beaten through 12M while already behind on ante reached from 4M. See [[notes/map/Wins vs blinds beaten|Wins vs blinds beaten]].
3. The trigger could not fire. The supervisor ran the 5M curve point only after the final evaluation, so it arrived at 12:03 SGT on 16 Dec, after the run had finished and about 18 hours after the copies passed 5M steps.
4. The trigger would not have fired on time either. At 5M v3.1 won 1 of 600 curve games against A2's 2, a gap the note itself calls noise. A trigger needs a measure whose gap at that step is larger than its noise, which is why the arms L and S bars use training ante reached and the Ante 5 Boss share instead ([[notes/map/v3-1 tests L and S|v3.1 tests L and S]]).
5. Nothing re-checked the churn question the note itself raised.

A decision point at 4M to 5M, where both the update size and the ante reached had separated, could have saved about 25M steps on 3 copies, close to two nights of compute.

**Proposed rule, for the owner.** Compare runs that skip at different rates on ante reached or wins, never on blinds beaten, and schedule any evaluation that a watch item depends on to run during the run. The owner has not yet decided on it. The 16 Dec correction adds two more: pick a measure whose gap at the trigger's step beats its noise, and write a rule's scope beside the rule.

Sources: [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]] and its 16 Dec correction, [[notes/decisions/v3/v31/deep_dive/OPUS_REPORT|OPUS_REPORT.md]] section 6, [[notes/decisions/v3/v31/readout|the v3.1 readout]], [[01_rl_primer|RL primer]] section 4.2 (PPO).
