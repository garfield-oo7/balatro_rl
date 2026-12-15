---
tags: [concept]
---
# Reference shop rows (decision D-caps)

**Used by:** [[notes/map/v3-0|v3.0]] and every v3 run since. **Leads to:** [[notes/map/Two-step Tarot targeting|Two-step Tarot targeting]]. Hub: [[notes/map/Concepts|Concepts]].

In the shop and when a pack is open, each possible move (buy this joker, use this Tarot on these cards) is one action. A planning probe found that the first design, 192 dense rows and 640 actions, overflowed. Two reviewers, Astra and Neon, rejected it. On 13 Dec the owner chose Astra's version, called (a2):

- 2,304 actions in total.
- Shop moves are stored as references. Each move points to one item row and up to three target hand cards, instead of a full copy of the row.
- Rows are built only for moves that exist, so the network does no work for empty slots.
- Hand plays and discards always keep their places in the action list.

Overflow of these rows is counted and must stay at 0 during training. The guard stops a run if it is not ([[notes/map/Guard and supervisor|Guard and supervisor]]). Both reviewers deferred two-step targeting to v3.1; the owner then moved it to its own run.

Sources: [[notes/decisions/v3/decisions|decisions.md]] row "D-caps", [[notes/decisions/v3/build_plan|v3.0 build plan]] section 2.2, [[notes/decisions/advisor/v3_caps_review_astra|Astra caps review]], [[notes/decisions/advisor/v3_caps_review_neon|Neon caps review]].
