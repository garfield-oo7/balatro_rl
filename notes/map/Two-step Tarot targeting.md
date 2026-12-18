---
tags: [experiment, planned]
---
# Two-step Tarot targeting (planned next)

**Status:** planned. The owner decided on 15 Dec 2026 to build it "next, alongside" v3.1: v3.1 launched without it, and it is built while v3.1 trains, then tested as its own run against v3.1. No build plan or hypothesis file for it existed in this checkout or on any branch as of 15 Dec. **Before:** [[notes/map/v3-1|v3.1]]. Hub: [[notes/map/Experiments|Experiments]].

**The idea.** Many Tarot cards act on chosen cards in hand. Today each Tarot-plus-target combination is a separate action in the shop rows, with up to three target cards per row ([[notes/map/Reference shop rows|Reference shop rows]]). On an 8-card hand, a suit-changing Tarot such as The Star fills 92 rows, one per set of 1 to 3 target cards, while a Tarot with no target fills 1. An untrained network picking evenly therefore tries The Star 92 times as often ([[notes/decisions/v3/p0/report|P0 report]], [[notes/decisions/advisor/v3_caps_review_astra|Astra caps review]]). Two-step targeting splits this. First the agent picks the Tarot. Then it picks the hand cards from their own descriptions. Neon's plan proposed it for the case where the large row count hurts speed or Tarot learning.

**Why it was deferred.** The two reviews of the shop-row limits in December (decision D-caps) both put two-step targeting off until v3.1. The simulator uses a Tarot in one move, so a two-step version needs a new in-between step in both the Rust and Python code. Neon's review estimated 3-5 build days ([[notes/decisions/advisor/v3_caps_review_neon|Neon caps review]]). The v3.1 build plan then left it out of scope. Neon's plan places it after v3.1 "if Arcana packs are underused". A2 opened 0.18 Arcana packs per game.

**How it will be judged.** Not yet written. By the project's usual rule it needs a one-page hypothesis before launch and the V3_DEV readout after ([[notes/map/Evaluation blocks|Evaluation blocks]]).

Sources: [[notes/decisions/v3/decisions|decisions.md]] rows "v3.1 scope" and "D-caps", [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] (out of scope, section 1 facts), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 1 and Week 4.
