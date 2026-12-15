---
tags: [concept]
---
# Wins vs blinds beaten

**Matters for:** comparing [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]] and [[notes/map/Ablation A2|Ablation A2]]. Hub: [[notes/map/Concepts|Concepts]].

The headline number is the **win rate**: the share of games that beat the Ante 8 Boss. **Blinds beaten** measured progress while wins were too rare to count, and it was the main number before v3.

In v3 the two numbers can disagree. A2 won the most (13.6%) but beat the fewest blinds (13.28 per game, against v3.0's 14.72 and A's 18.92):
- A skipped blind is not "beaten", and A2 skips 4.84 blinds per game ([[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]).
- A's count includes blinds replayed after Hieroglyph ([[notes/map/Replay loophole|Replay loophole]]).

So for these recipes, compare wins, the share of games that beat each ante's Boss, and the highest Boss ante reached. A Boss cannot be skipped, and a replayed Boss counts once. The mean highest Boss ante was 5.29 for v3.0, 5.45 for A and 5.54 for A2.

The word "round" is avoided, because the simulator's "rounds beaten" counted rounds reached, which misled an early write-up ([[AGENTS|AGENTS.md]] glossary).

Sources: [[notes/decisions/v3/ablation_a2/readout|A2 readout]] "Why blinds beaten went down while wins went up", [[notes/decisions/v3/ADVICE|ADVICE.md]] section 5 item 4, `data/v3/v3_dev_eval.csv`.
