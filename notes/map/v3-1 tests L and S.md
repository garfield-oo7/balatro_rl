---
tags: [experiment]
---
# v3.1 tests L and S (paused)

**Status:** arm L launched at 17:14:53 SGT on 16 Dec 2026, 3 copies, and the owner paused it at 17:57 SGT at about 0.97M steps (SIGSTOP to the three copy process groups; the supervisor, guard and sampler keep running). As of 19:00 SGT on 16 Dec its three copies are still paused and wait on the owner's word to resume. Arm S starts when all three of L's finals are verified. Each arm takes about 3.2 hours of running time. **Before:** [[notes/map/v3-1 deep dive|v3.1 deep dive]]. Hub: [[notes/map/Experiments|Experiments]].

The deep dive left two design suspects, neither linked to wins. These two runs change one thing each and stop at 5M steps, so each arm sits at the same point in the training schedule that A2 and v3.1 reached at 5M.

- **Arm L** adds a LayerNorm on the actor trunk's output, before every head. The critic is unchanged. See [[notes/map/Latent growth|Latent growth]].
- **Arm S** gives the shop head A2's direct context: money and ante, the joker rows, the consumable rows, the pooled held-joker embeddings and the pooled offers, alongside the latent. See [[notes/map/Shop context|Shop context]].

Everything else is v3.1's recipe, including the entity network, hands of up to 32 cards, seeds 1 to 3 and the same training games. Both flags are off by default, so every earlier recipe stays byte for byte identical.

## The bars at 5M (fixed before the code was written)

Both must hold for an arm to pass.

- **Training mean ante reached,** in the 0.5M window ending at 5M: 3.65 or more in at least 2 of 3 copies. A2's copies read 3.75, 3.89 and 3.87 there. v3.1's read 3.46, 3.47 and 3.42, so the bar separates every A2 copy from every v3.1 copy. Both sets come from `gate_5m.py` run on the two reference runs (launch log row T4).
- **Share of the 600 curve games beating the Ante 5 Boss:** 30% or more pooled. A2 reached 35.3%, v3.1 24.3%.

A pass means "worth a longer run", not "better than A2". A passing arm becomes a candidate for a 15M continuation, which needs 30 or more wins of 600 there, and the owner decides. If neither arm passes, the entity network is set aside and the following nights go to A2. If both pass, the owner picks.

Wins at 5M cannot judge the arms. A2 won 2 of 600 at that point and v3.1 won 1.

Sources: [[notes/decisions/v3/v31_tests/hypothesis|tests L and S hypothesis]], `notes/decisions/v3/v31_tests/launch_log.tsv`, `notes/decisions/v3/v31_tests/gate_5m.py`.
