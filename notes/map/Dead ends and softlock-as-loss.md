---
tags: [concept]
---
# Dead ends and softlock-as-loss

**Found in:** [[notes/map/v3-0|v3.0]] training. **Applies from:** [[notes/map/Ablation A2|Ablation A2]] on. Hub: [[notes/map/Concepts|Concepts]].

A dead end is a state where the simulator offers no legal move. Copy s3 of v3.0 hit one in training, in an Ante 7 shop with an Arcana or Spectral pack that could not be skipped.

**The owner's decisions (13 Dec).** The first proposal was to cut the game short or count it as a loss. The owner asked for the bug's root cause instead. The diagnosis found that the deck was not empty: Immolate, used at hand size 5, destroyed the dealt hand. The owner then chose to keep the real game's rule and count the stuck game as a loss: "the agent made a mistake that caused the game to go into a soft lock". Under the v3 reward a dead end now ends the game with the loss reward (-1).

This applies only under the [[notes/map/v3 reward|v3 reward]]. Ablation A, on the legacy reward, still treats a dead end as a cut-short game. A2 had 1 training dead end in 90M steps and none in evaluation.

Sources: [[notes/decisions/v3/decisions|decisions.md]] rows "Stuck pack" and "Dead end under v3", [[notes/decisions/v3/day1_dead_end|day 1 dead-end note]], [[notes/decisions/v3/ablation_a/readout_draft|A readout]] "Next pass", [[notes/decisions/v3/ablation_a2/readout|A2 readout]].
