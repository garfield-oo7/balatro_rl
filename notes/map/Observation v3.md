---
tags: [concept]
---
# Observation v3 (what the network sees)

**Used by:** [[v3-0|v3.0]] and every v3 run since. Hub: [[Concepts]].

The observation is what the network sees at each step. The project uses only information a human player could see. Observation v2 (from shop09) fixed earlier leaks of hidden information ([[README]], "Observation versions").

Observation v3, from Neon's plan, adds:
- the upcoming and the active Boss Blind;
- the tags offered for skipping the Small and Big blinds ([[Blind skipping and skip tags]]);
- a summary of the deck's remaining enhancements, editions and seals;
- a few joker-specific values, such as the target suit or rank of conditional jokers;
- room for 8 jokers instead of 5, and 4 consumables instead of 2.

It also fixes two older observation bugs (`DiscardsLeftMemo` and Gate F). When cards are face down, deck counts use the public unseen pool, so the hidden cards cannot be worked out by subtraction. The shop moves are stored as [[Reference shop rows]], and [[v3-1|v3.1]] adds `hand_refs` and up to 32 hand cards ([[Slot head and hand_refs]]).

Sources: [[notes/decisions/v3/ADVICE|ADVICE.md]] section 1 (Change #3), [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2, [[README]].
