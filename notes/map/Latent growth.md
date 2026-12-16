---
tags: [concept]
---
# Latent growth

**Suspect in:** [[notes/map/v3-1|v3.1]]. **Tested by:** arm L of [[notes/map/v3-1 tests L and S|v3.1 tests L and S]]. Hub: [[notes/map/Concepts|Concepts]].

Both v3 networks have a shared middle, the trunk, which reads the whole game state and turns it into one list of numbers. That list is the latent. Every decision head then works from it: the hand head, the shop head and the move scorer. A2's latent holds 128 numbers and v3.1's holds 256.

Nothing in v3.1 keeps the latent to a fixed size. A2's trunk has no such control either. The Neon reviewer's explanation for why A2 stays put is that A2 also feeds each head raw inputs, and that its move scorer is a plain linear layer, which anchors the scale. In v3.1 the latent grew as training went on. On hand decisions its length rose from about 30 at 1M steps to 96 at 20M, while A2's stayed at 17 to 19. The wider layer accounts for only a factor of 1.4 of that.

**Why it may matter.** The heads multiply the latent by their own weights. When the latent is large, a small change in the trunk's weights makes a large change in what every head scores. v3.1's updates moved the policy about 3 times as far as A2's for the same parameter step, and the gap grew with the latent: level at 1M, 1.9 times at 5M, 3 times from 10M on. Large updates also fit the batch in front of them more and carry over less. v3.1 kept 62% to 78% of an update's effect on decisions it did not train on, against A2's 85% to 96%, and its hand choices flipped back between checkpoints 24% of the time against 15%. See [[notes/map/KL and PPO update size|KL and PPO update size]].

**What is not known.** Nobody has shown that this costs wins. After 3M steps v3.1 gained 0.05 to 0.10 ante per 1M steps whatever its update size, and the three copies had nearly the same update size while winning 13, 36 and 31 games. The Opus reviewer ranked this suspect second of the two, at about 35%. The Neon reviewer treated it and the missing shop context as one coupled cause and ranked that first, at 85% to 90% ([[notes/map/v3-1 deep dive|v3.1 deep dive]]).

**The proposed fix.** A LayerNorm on the trunk's output rescales the latent to a fixed size before any head reads it. That is arm L.

Sources: [[notes/decisions/v3/v31/deep_dive/OPUS_REPORT|OPUS_REPORT.md]] sections 2 and 4, [[notes/decisions/v3/v31/deep_dive/neon/REPORT|Neon report]] rank 1, [[notes/decisions/advisor/v3_31_deepdive_council_opus|Opus council review]] section 1.
