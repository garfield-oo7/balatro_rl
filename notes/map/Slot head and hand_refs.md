---
tags: [concept]
---
# Slot head and hand_refs

**Used by:** v3.0, A and A2 (the slot head) and [[notes/map/v3-1|v3.1]] (the hand head with `hand_refs`). Hub: [[notes/map/Concepts|Concepts]].

**The slot head.** In the hand-play phase the action list is every play of 1 to 5 cards, then every discard, in a fixed order. With 8 cards or fewer, slot k always means the same cards, so a small shared network can score each slot from its own cards: their ranks, suits and the cards kept. Above 8 cards the simulator keeps a random 218 of the combinations, slot k no longer means fixed cards, and the slot head switches off. In A2's development games this happened in 719 of 131,577 hand decisions, in 155 of 3,000 games.

**hand_refs (v3.1).** v3.1 adds an input that says, for each play or discard action, exactly which hand positions it uses. A new hand head scores every such action from those cards, for any hand size. It replaces the old score that was tied to the slot number, where the v3.0 slot head only added to it. The network has 32 hand rows. A selected card past position 32 is written as 33, counted, and never dropped (the owner chose 32 on 15 Dec: "there is a very slim chance we ever get to that part").

The cap changed twice during planning. Neon's plan said 12. Both reviewers found that a Turtle Bean makes 13-card hands, which moved the cap to 16. The owner then set 32. Parts of the build plan body still say 16; amendment 3 at its top overrides them.

Sources: `scripts/slot_head.py` docstring, [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] sections 1-3, [[notes/decisions/v3/decisions|decisions.md]] row "v3.1 scope", [[notes/decisions/v3/v31/council|v3.1 council]].
