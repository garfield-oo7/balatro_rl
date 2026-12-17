---
tags: [experiment]
---
# v3.1 tests L and S

**Status:** done. Arm L ran from 17:14 SGT on 16 Dec to 03:25 SGT on 17 Dec, with an owner pause from 17:57 to 00:31; arm S ran 03:27 to 06:32 SGT on 17 Dec. Arm L passed its 5M gate and arm S failed; the owner chose no 15M continuation. **Before:** [[notes/map/v3-1 deep dive|v3.1 deep dive]]. Hub: [[notes/map/Experiments|Experiments]].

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

## Result (17 Dec 2026)

Neither arm changed anything except the one fix it tested. Both were trained to 5M steps on A2's settings and judged by the gate fixed before launch: a training mean ante of at least 3.65 in two of three copies, and at least 30% of 600 evaluation games beating the Ante 5 Boss.

**Arm L**, which adds a LayerNorm to keep the network's internal signal (its "latent") bounded, passed both bars. Its training antes were 3.82, 3.95 and 3.81, and it beat the Ante 5 Boss in 34.0% of games, level with A2 (35.3%) and well ahead of plain v3.1 (24.3%).

**Arm S**, which gives the shop decisions A2's direct view of the game state, failed both. Its training antes were 3.46, 3.54 and 3.54, and its 24.2% Ante 5 Boss share was no different from plain v3.1's.

So v3.1's main flaw was its growing latent: arm L fixed it, and the shop inputs arm S added mattered little.

Arm L still has weaknesses:
- The pass on the boss bar was narrow; the three copies scored 23.5%, 34.5% and 44%.
- approx_kl, a measure of how far each update moves the policy, fell but stayed above A2's.
- Two of its three copies almost never sell jokers.
- It holds more cash than A2 at Ante 4-6 shops, a median of $30 against $15.

Four independent reviewers, two Opus 5.5 and two Gemini Neon, reproduced every gate number and found no bug. The finding to carry forward is to keep the LayerNorm on the latent in any future entity network. The owner decided not to continue arm L to 15M.

Sources: [[notes/decisions/v3/v31_tests/results|tests L and S results]], [[notes/decisions/v3/v31_tests/hypothesis|tests L and S hypothesis]], `notes/decisions/v3/v31_tests/launch_log.tsv`, `notes/decisions/v3/v31_tests/gate_5m.py`, `notes/decisions/v3/v31_tests/review/` (blind review: two analysts and two council seats per arm).
