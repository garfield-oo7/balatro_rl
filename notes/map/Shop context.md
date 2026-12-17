---
tags: [concept]
---
# Shop context

**Suspect in:** [[notes/map/v3-1|v3.1]]. **Tested by:** arm S of [[notes/map/v3-1 tests L and S|v3.1 tests L and S]]. Hub: [[notes/map/Concepts|Concepts]].

**Result:** arm S gave the shop head A2's direct context and failed its 5M gate (training ante 3.46 / 3.54 / 3.54; Ante 5 Boss 24.2%), no different from plain v3.1. On its own, the missing shop context was not what held v3.1 back; the growing latent was.

A shop decision needs the money, the ante, the jokers already held and the items on offer. In [[notes/map/Ablation A2|Ablation A2]] the shop head reads those straight from the observation, 423 numbers, alongside the trunk's 128-number output. In v3.1 the shop head reads the trunk's output and nothing else, so every fact about the shop reaches it through one shared middle layer ([[notes/map/Entity network|Entity network]]).

That matters because the same middle layer also weakens those facts. v3.1 puts one LayerNorm across its whole input, where 960 of the 1,446 numbers are pooled card and item summaries. Those are large, so the rescaling shrinks the small blocks. Money and ante fall to 12% of the first layer's energy, against A2's 36%, and the skip tags fall to 0.1% against 0.6%. By the end of training v3.1's trunk responds to the money and ante block about 2.8 times more weakly than A2's. That last figure comes from copy s1 only.

**What the agent did.** At Antes 4 to 6, entering the shop with almost the same money as A2, v3.1 rerolled 0.58 times per visit against 1.07, bought 0.35 jokers per visit against 0.57 and sold 0.29 against 0.53. The sells per visit count sells made in the shop and mid-blind together, which is how the table builds that column. In games that reached Ante 5 or later, its final board held half as many xMult jokers (jokers that multiply the score) and Polychrome jokers, 0.74 against 1.50. At Antes 7 and 8 it sat on more unspent money, a median of 44 dollars against 34.

**What is not known.** Whether the weak path causes those habits, or the habits came from elsewhere. The gap in how strongly the trunk reads money was already 3.1 times at 1M steps, when v3.1 was still ahead. The Opus reviewer ranked this suspect first of the two, at about 45%, because v3.1 loses from Ante 4 on, where money and the joker build decide the game. Its reason also said v3.1 matches A2 up to Ante 3, which the data do not support: v3.1 is level only at the Ante 1 Boss and is already behind at Antes 2 and 3 (Boss-clear share 93.5% against 95.0%, then 90.7% against 93.3%; loss rate per Boss played 3.0% against 1.7% at Ante 2). What carries the argument is that the gap widens sharply from Ante 4. The Neon reviewer put it together with [[notes/map/Latent growth|Latent growth]] as one coupled cause, ranked first at 85% to 90% ([[notes/map/v3-1 deep dive|v3.1 deep dive]]).

**The proposed fix.** Give v3.1's shop head the same direct inputs A2's has, built from v3.1's own encoders. That is arm S.

Sources: [[notes/decisions/v3/v31/deep_dive/OPUS_REPORT|OPUS_REPORT.md]] section 2 item 4, [[notes/decisions/v3/v31/deep_dive/neon/REPORT|Neon report]] section 1.4, [[notes/decisions/advisor/v3_31_deepdive_council_opus|Opus council review]] section 3, `scripts/shop_head.py`.
