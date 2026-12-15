---
tags: [concept]
---
# The v3 reward (blind ladder, skip-neutral)

**Used by:** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A2|Ablation A2]], [[notes/map/v3-1|v3.1]]. **Not used by:** [[notes/map/Ablation A|Ablation A]], which used the legacy reward. Hub: [[notes/map/Concepts|Concepts]].

The reward is the number the agent learns to make large. The 24 blinds of a run are numbered 1 to 24, like the rungs of a ladder. When the agent beats a blind, it gets +1 for every rung it has passed since it was last paid. Skipping a blind pays 0 at once, but beating the next blind pays the skipped rung too. A run that wins therefore earns exactly +24 for blinds whether it skipped or not. That is what "skip-neutral" means.

The other terms: +1 for each new highest ante, +25 for a win, -1 for a loss, 0 per step. A shop visit is capped at 30 moves instead of charging a step cost.

**Why this shape.** Paying for a skip at once would let an agent skip, skip, then lose and still come out ahead, which is reward hacking. The ladder pays only when a blind is beaten. A blind replayed after an ante-lowering voucher pays nothing until the agent passes its old highest rung, which closes the [[notes/map/Replay loophole|Replay loophole]].

**What it changed.** Under the legacy reward, Ablation A never skipped a blind and bought Hieroglyph in 902 of its 3,000 development games. Under the v3 reward, A2 skipped 4.84 blinds per game and bought Hieroglyph or Petroglyph in none.

The legacy reward, for comparison: +1 per blind beaten, +1 per ante, +10 for a win, -1 for a loss, -0.02 per step. Strategy ideas never go into the reward ([[AGENTS|AGENTS.md]], design ideas rule). A softlock counts as a loss under the v3 reward ([[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]]).

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 5, [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2.5, [[notes/decisions/v3/decisions|decisions.md]] row D2-D7, [[notes/decisions/v3/ablation_a2/readout|A2 readout]] (skips, Hieroglyph), [[01_rl_primer|RL primer]] section 5 (reward design).
