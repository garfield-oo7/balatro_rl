---
tags: [concept]
---
# Expert strategy report (REPORT.md)

**Source:** [[notes/decisions/v3/REPORT|REPORT.md]], written by Gemini Neon for the v3 reset and added to the repository on 12 Dec 2026. See also [[notes/map/Observation v3|Observation v3]], [[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]] and [[notes/map/v3-0|v3.0]]. Hub: [[notes/map/Concepts|Concepts]].

Neon read the transcripts of 468 videos from Dr. Spectred's Balatro University channel to learn what an expert player does that the old agents did not. The videos hold 593 finished runs: 550 wins and 43 losses, a 92.75% win rate. On Red Deck the expert won 29 of 30 runs, and on Red Deck, White Stake, the project's target, 3 of 3.

The project's rule is that strategy ideas like these shape what the network can see and do, or serve as teachers and baselines. They never become reward terms ([[AGENTS|AGENTS.md]]).

## Why Red Deck, White Stake suits a learner

The expert says that every White Stake run can be won. The report gives three reasons. Score targets are a quarter of Gold Stake's: 100,000 for the Ante 8 Boss against 400,000. There are no sticker penalties on jokers, so joker packs are safer to buy. And Red Deck keeps 4 discards every blind. Its weakness is that it has no early cash or scoring help, so the first few rounds need care.

## The expert's main habits

Each habit lists the share of the 468 videos where it appears.

1. **Reach $25 early and keep 1-2 money jokers (76.1%).** Running short of money caused 37.2% of the expert's losses. The old agents did the opposite. In shop26c the median cash on entering an Ante 8 shop was $153, money that never became late-game scoring ([[notes/decisions/v3/system_audit|system audit]]).
2. **Build scoring in stages (74.4%).** Flat Mult comes early, then Chips, then one Mult that grows, then times-Mult late.
3. **Level up hands with Planets and Blue Seals (75.2%), and improve the deck's cards with Gold, Steel and Glass (71.6%).** The report's first proposed change restores buying and using a card in one move, and stops Arcana and Spectral packs being cut off. It argues that these moves open the deck-building half of the game.
4. **Look at the coming Boss early and plan for it (64.1%).** The report asked for the current and coming Boss in the network's input, and observation v3 added both ([[notes/map/Observation v3|Observation v3]]).
5. **Prefer steady draws and vouchers that add hand size or rerolls (62.6%).** Paint Brush takes the hand from 8 cards to 9. The report asks for hands above 8 cards to be supported, naming Paint Brush, Juggler and Turtle Bean. v3.1 allows up to 32 ([[notes/map/v3-1|v3.1]]).
6. **Thin the deck (52.6%)** with Hanged Man, Trading Card and Immolate. The report asks that cards a Tarot targets be chosen from their own descriptions, which is the idea behind [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]].
7. **Do not skip blinds by default (37.4%).** A skip gives up a shop, the blind's money and interest. The report finds only a few tags worth it, such as an Ante 1 Investment Tag. When A2 skipped 4.84 blinds per game, the owner cited this advice from Balatro University and asked for a thread to watch skips ([[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]).
8. **Mind the order of scoring (43.6%) and of shop moves (36.8%).** Jokers score left to right. Open joker and standard packs before buying, and plan around The Fool, which copies the last Tarot or Planet used. Observation v3 shows that last card. Neon's plan judged that ordering jokers once at the shop exit covers most of the joker-order value on White Stake ([[notes/decisions/v3/ADVICE|ADVICE.md]] section 6). The joker reorder itself was kept by the owner's choice, on its measured gain of +0.31 blinds per game ([[notes/map/Joker reorder AO1|Joker reorder AO1]]).

Sources: [[notes/decisions/v3/REPORT|REPORT.md]] sections 1, 2 and 5, [[notes/decisions/v3/system_audit|system audit]], [[notes/decisions/v3/decisions|decisions.md]] row "After A2", [[notes/decisions/v3/ADVICE|ADVICE.md]] section 6, [[notes/decisions/v3/build_plan|v3.0 build plan]] (observation layout), [[AGENTS|AGENTS.md]].
