---
tags: [concept]
---
# Observation v3 (what the network sees)

**Used by:** [[notes/map/v3-0|v3.0]] and every v3 run since. Hub: [[notes/map/Concepts|Concepts]].

The observation is what the network sees at each step. The project uses only information a human player could see. Observation v2 (from shop09) fixed earlier leaks of hidden information ([[README]], "Observation versions").

Observation v3, from Neon's plan, adds:
- the upcoming and the active Boss Blind;
- the tags offered for skipping the Small and Big blinds ([[notes/map/Blind skipping and skip tags|Blind skipping and skip tags]]);
- a summary of the deck's remaining enhancements, editions and seals;
- a few joker-specific values, such as the target suit or rank of conditional jokers;
- room for 8 jokers instead of 5, and 4 consumables instead of 2. With 5 rows, 3,290 of 60,000 games in an earlier run (shop26c) held more jokers than the network could see, through Negative jokers.

It also fixes two older observation bugs (`DiscardsLeftMemo` and Gate F). When cards are face down, deck counts use the public unseen pool, so the hidden cards cannot be worked out by subtraction. A test (check N1) scrambles the hidden information (draw order, face-down cards, Stone card bases, a face-down joker order) and requires the observation to stay exactly the same. The shop moves are stored as [[notes/map/Reference shop rows|Reference shop rows]], and [[notes/map/v3-1|v3.1]] adds `hand_refs` and up to 32 hand cards ([[notes/map/Slot head and hand_refs|Slot head and hand_refs]]).

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 1 (Change #3), [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2 and the checks table, [[README]].
