---
tags: [experiment]
aliases: [v3.0-short]
---
# Ablation A2 (v3.0-short)

**Dates:** launched 17:27 SGT on 14 Dec 2026, training ended about 06:57 SGT on 15 Dec. **Before:** [[notes/map/Ablation A|Ablation A]]. **Led to:** [[notes/map/v3-1|v3.1]], which uses its recipe. **Twin of:** v3.0 and Ablation A (same training seeds). Hub: [[notes/map/Experiments|Experiments]].

**The question.** Does the shorter horizon alone carry Ablation A's gain, with the [[notes/map/v3 reward|v3 reward]] unchanged?

**What changed.** From v3.0, only gamma 0.99 and GAE lambda 0.95 ([[notes/map/Gamma and GAE lambda|Gamma and GAE lambda]]). Everything else, the reward included, is v3.0's.

**Result.** 408 of 3,000 V3_DEV games won (13.6%). The copies won 133, 149 and 126, and each beat its v3.0 twin (66, 118, 65). The rule fixed before launch read this as "the shorter horizon carries A's gain". For the recipe on new seeds the evidence is directional (paired t 4.8 on 2 degrees of freedom, p about 0.04). A2 against A (+2.0 points) is within noise.

**What else it found.**
- A2 is level with v3.0 through Ante 4 and pulls ahead from Ante 5. It beat the Ante 7 Boss in 33.7% of games, against 26.5% for v3.0.
- Its blinds beaten went down (13.28) while wins went up, because it skips 4.84 blinds per game. See [[notes/map/Wins vs blinds beaten|Wins vs blinds beaten]] and [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]].
- It never bought Hieroglyph or Petroglyph. Under the v3 reward a replayed blind pays nothing ([[notes/map/Replay loophole|Replay loophole]]).
- It was still improving at 30M steps (15.7% on the first 200 games at 30M).

**Process.** At 01:36 SGT the guard stopped all copies because another project's transcription job filled the Mac's swap. At about 02:58 SGT the owner asked for a resume once that job finished, and the copies resumed at 03:00 SGT from checked checkpoints. Nobody told the owner for about 75 minutes. See [[notes/map/Guard and supervisor|Guard and supervisor]]. One training game hit a dead end and counted as a loss, the new rule ([[notes/map/Dead ends and softlock-as-loss|Dead ends and softlock-as-loss]]).

**What it led to.** On 15 Dec the owner adopted gamma 0.99 and lambda 0.95 for v3.1 without a separate confirmation run ([[notes/map/Owner decisions|Owner decisions]], row "After A2"). The [[notes/map/January confirmatory run|January confirmatory run]] tests the whole recipe instead.

Sources: [[notes/decisions/v3/ablation_a2/hypothesis|A2 hypothesis]], [[notes/decisions/v3/ablation_a2/readout|A2 readout]], [[notes/decisions/v3/ablation_a2/council|A2 council]], `data/v3/v3_dev_eval.csv`.
