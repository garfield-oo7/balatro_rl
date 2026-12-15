---
tags: [concept]
---
# Joker reorder (AO and AO1)

**Used by:** every experiment since AO was found, all v3 runs included. Hub: [[notes/map/Concepts|Concepts]].

AO is a scripted rule that reorders the agent's jokers as it leaves the shop. Jokers act from left to right, so their order changes the score. AO picks the order that gives a plain hand the highest Mult. It was worth +0.31 blinds per game (lab notebook entry 47). It is the one scripted move the owner keeps. Every new arm must include it, and only the owner can waive that ([[AGENTS|AGENTS.md]], "Joker reorder: never drop it").

**AO1** is AO applied at Antes 1-8 (the first AO ran at Antes 3-8) and active inside training from step 0. The network then learns the value of buying a joker under the order it will really be played in. Neon's plan also asked for a faster AO, which reads the game state only at shop exit with 2 or more jokers. AO1's swaps do not count toward the 30-move cap on a shop visit.

**How it is checked.** `scripts/ao_check.py` fails an evaluation if an arm never logs a reorder. Every v3 evaluation passed it. v3.0 had 43,911 firings with 4,754 changes on 3,000 games ([[notes/map/v3-0|v3.0]], `data/v3/v3_dev_eval.csv`).

Joker swaps by the agent itself stay masked (decision D6), because an earlier run that unmasked them undid 33-41% of its own swaps at once.

Sources: [[AGENTS|AGENTS.md]], [[README]] (shop07 row), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 6, [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2.8, [[notes/decisions/v3/decisions|decisions.md]] rows D4, D6 and AO.
