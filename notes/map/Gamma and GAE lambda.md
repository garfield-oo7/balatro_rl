---
tags: [concept]
---
# Gamma and GAE lambda (the horizon)

**Used by:** every run. **Tested by:** [[notes/map/Ablation A|Ablation A]] and [[notes/map/Ablation A2|Ablation A2]]. **Adopted in:** [[notes/map/v3-1|v3.1]]. Hub: [[notes/map/Concepts|Concepts]].

**Gamma** is the discount. A reward k steps ahead counts gamma to the power k today. At 0.998 a reward 500 steps ahead still counts 37%. At 0.99 it counts 0.7%. A won game takes about 150-250 steps, so 0.99 looks short on paper.

**GAE lambda** sets how far ahead the advantage estimate looks before it trusts the critic's guess of the future. The [[01_rl_primer|RL primer]] explains gamma in section 2 ("Discount factor"). It names `gae_lambda` in section 4.2 (PPO) and defines GAE in its glossary. Gamma times lambda sets how fast that look-ahead fades. At 0.99 and 0.95 its weight halves about every 11 steps.

**What happened.** Neon's plan chose a long horizon (0.998 and 0.98) for [[notes/map/v3-0|v3.0]]. Ablation A tried 0.99 and 0.95 with the old reward and won more, 11.6% of 3,000 development games. Ablation A2 tried 0.99 and 0.95 with the v3 reward and won the most: 13.6% against v3.0's 8.3%. Both short-horizon runs also learned faster early. On 15 Dec the owner adopted 0.99 and 0.95 for v3.1.

**A caveat.** Gamma also scales the reward normalisation, because rewards are divided by the spread of returns discounted with the same gamma. So the A2 result is not only about the horizon. The A readout also notes v3.0 had not converged at 30M steps.

Sources: [[notes/decisions/v3/ablation_a2/hypothesis|A2 hypothesis]] (definitions and confounds), [[notes/decisions/v3/ADVICE|ADVICE.md]] corrections list item 2, [[notes/decisions/v3/ablation_a/readout_draft|A readout]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/map/Owner decisions|Owner decisions]].
