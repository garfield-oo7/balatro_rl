---
tags: [concept]
---
# Training seed and game seed

**Used by:** every experiment, and the "twin" links between them. Hub: [[notes/map/Concepts|Concepts]].

The word "seed" has two meanings in this project. The owner asked on 8 Nov that every note says which one.

- **Training seed (agent copy).** One trained copy of a recipe. It fixes the starting weights and the stream of training games. Names end in `_s1`, `_s2`, `_s3`. A recipe usually has 3 copies.
- **Game seed (deal).** One game: deck order, shops and bosses. Training deals have names like `TRAIN<K>x<worker>_<episode>` and are never reused. Evaluation deals are fixed numbers in an [[notes/map/Evaluation blocks|evaluation block]].

**Twins.** [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]], [[notes/map/Ablation A2|Ablation A2]] and [[notes/map/v3-1|v3.1]] all use training seeds 1, 2 and 3. Copy s1 of each run sees the same stream of training deals, so each copy is compared with its twin. A training seed does not fix matched starting weights when the networks differ, as in v3.1 against A2.

Copies of the same recipe can differ a lot. v3.0's three copies won 6.6%, 11.8% and 6.5%, which is why a recipe is judged on several copies. An exploratory run uses 3, the confirmatory run 6.

**Two kinds of uncertainty.** The readouts give two intervals, one for each kind of seed. The first asks whether these trained copies beat the others on these deals. For A2 minus v3.0 it is +3.8 to +6.8 points. The second asks whether the recipe would win again with new training seeds. With only three copies it is much wider, +0.5 to +10.1 points.

Sources: [[AGENTS|AGENTS.md]] glossary, [[notes/decisions/v3/v31/hypothesis|v3.1 hypothesis]] confounds, `data/v3/v3_dev_eval.csv`, [[notes/decisions/v3/ablation_a2/readout|A2 readout]] ("How sure"), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 7 (copy counts).
