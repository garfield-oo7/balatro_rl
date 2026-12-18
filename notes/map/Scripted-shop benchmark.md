---
tags: [experiment]
---
# Scripted-shop benchmark: LHF2RR78AOa4

**Before:** [[notes/map/Before v3 - learned shops|Before v3 - learned shops]]. **Led to:** [[notes/map/v3-0|v3.0]]. Hub: [[notes/map/Experiments|Experiments]].

LHF2RR78AOa4 is the shop13c networks with scripted parts added. The name lists them:

- **LH** is a scripted lookahead that plays hands and discards. **a4** means it starts at Ante 4.
- **F** lets the lookahead also play the bosses that turn cards face down, using only public information (Round 29).
- **RR78** is score-checked rerolls at the shop exit (shop25). RR runs on top of R, a score-checked trade of one joker for another (shop21): when R finds no good trade, RR rerolls and checks again. **78** extends both to the Ante 7 and 8 shops (Round 27).
- **AO** is the [[notes/map/Joker reorder AO1|joker reorder]].

**Result.** It won 105 of 3,000 games on fresh deals 980000-980999 (3.5%) and 28 of 900 on the 300-seed panel (3.1%), from the Round 29 row of the [[README]] results table. Neon's plan uses 3.50% as the bar a v3 agent must beat in the [[notes/map/January confirmatory run|January confirmatory run]] ([[notes/decisions/v3/ADVICE|ADVICE.md]], section 7).

**Why it is only a benchmark.** These games are not the V3_DEV games, so its rates cannot be compared game for game with v3 runs ([[notes/map/Evaluation blocks|Evaluation blocks]]). The scripts also make the moves, not the network. The owner's 12 Dec decision keeps it only as a reference ([[notes/map/Owner decisions|Owner decisions]]).

Sources: [[README]] rows Round 27 and Round 29, [[notes/decisions/v3/ADVICE|ADVICE.md]] sections 1, 3 and 7, [[notes/decisions/v3/decisions|decisions.md]] row "Direction".
