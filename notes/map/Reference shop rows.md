---
tags: [concept]
---
# Reference shop rows (decision D-caps)

**Used by:** [[notes/map/v3-0|v3.0]] and every v3 run since. **Leads to:** [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]]. Hub: [[notes/map/Concepts|Concepts]].

In the shop and when a pack is open, each possible move (buy this joker, use this Tarot on these cards) is one action. Before v3, the shop view had 32 rows and showed only how many cards a Tarot targets, not which ones. A planning probe found that the first v3 design, 192 dense rows and 640 actions, also overflowed. In 101 of 399 natural Mega Arcana packs (25%) the moves needed more than 192 rows. Two reviewers, Astra and Neon, rejected it. On 13 Dec the owner chose Astra's version, called (a2):

- 2,304 actions in total.
- Shop moves are stored as references. Each move points to one item row and up to three target hand cards, instead of a full copy of the row.
- Rows are built only for moves that exist, so the network does no work for empty slots.
- Hand plays and discards always keep their places in the action list.

Overflow of these rows is counted and must stay at 0 during training. The guard stops a run if it is not ([[notes/map/Guard and supervisor|Guard and supervisor]]). Both reviewers deferred two-step targeting to v3.1. The owner then moved it to its own run. A Tarot that targets up to three cards still has up to 92 moves in an 8-card hand, which is what two-step targeting addresses.

Sources: [[notes/decisions/v3/decisions|decisions.md]] row "D-caps", [[notes/decisions/v3/build_plan|v3.0 build plan]] sections 1 and 2.2, [[notes/decisions/v3/p0/report|P0 probe report]], [[notes/decisions/advisor/v3_caps_review_astra|Astra caps review]], [[notes/decisions/advisor/v3_caps_review_neon|Neon caps review]].
