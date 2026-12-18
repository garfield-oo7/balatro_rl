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

**The lesson.** A small approx_kl alone does not mean slow learning. It measures how far the policy moves, not whether it moves the right way. Nothing in the live run was changed. The early lag cost about 50k to 100k steps, and a recipe that started faster would save under 5% of a 30M-step run.

**Watch item.** By 2M steps v3.1's updates are larger than A2's (approx_kl 0.023 against 0.013), mostly in the shop and pack choices. That is fine while blinds keep rising. If the 5M evaluation point disappoints, the analysis says to check whether this shop movement has turned into back-and-forth churn.

Sources: [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]], [[01_rl_primer|RL primer]] section 4.2 (PPO).
