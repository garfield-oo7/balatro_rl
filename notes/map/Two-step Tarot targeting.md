---
tags: [experiment, planned]
---
# Two-step Tarot targeting (planned next)

**Status:** planned, now on [[notes/map/Ablation A2|Ablation A2]]. The owner decided on 15 Dec 2026 to build it "next, alongside" v3.1 and to test it against v3.1. On 16 Dec, after v3.1 lost, the owner moved it onto A2 and into its own thread. Testing it against a base that wins 2.7% would say little about the best network, and A2 is the base. **Before:** [[notes/map/v3-1|v3.1]]. Hub: [[notes/map/Experiments|Experiments]].

**First step: count the chances.** The Opus reviewer asked for a count of the targeting Tarots that A2 is offered, buys, picks and uses, so that the work goes ahead only if there is room to gain. The Neon reviewer ran a first count on A2's 3,000 games and found 405 Arcana packs opened and 560 targeting Tarots picked or used, 0.135 and 0.19 per game, and recommended deferring the work. The fuller count of targeting chances is running in the A2 Tarot thread and has not reported yet. The [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] and [[notes/decisions/v3/v31/readout|the v3.1 readout]] count Arcana packs from the evaluator instead and give 0.18 per game. Either way they are rare.

**One extra cost on A2.** A2 flattens its hand cards into one list, so a second step that picks cards from their own descriptions needs a per-card encoder, which is an architecture change in its own right ([[notes/map/Entity network|Entity network]]).

**The idea.** Many Tarot cards act on chosen cards in hand. Today each Tarot-plus-target combination is a separate action in the shop rows, with up to three target cards per row ([[notes/map/Reference shop rows|Reference shop rows]]). On an 8-card hand, a suit-changing Tarot such as The Star fills 92 rows, one per set of 1 to 3 target cards, while a Tarot with no target fills 1. An untrained network picking evenly therefore tries The Star 92 times as often ([[notes/decisions/v3/p0/report|P0 report]], [[notes/decisions/advisor/v3_caps_review_astra|Astra caps review]]). Two-step targeting splits this. First the agent picks the Tarot. Then it picks the hand cards from their own descriptions. Neon's plan proposed it for the case where the large row count hurts speed or Tarot learning.

**Why it was deferred.** The two reviews of the shop-row limits in December (decision D-caps) both put two-step targeting off until v3.1. The simulator uses a Tarot in one move, so a two-step version needs a new in-between step in both the Rust and Python code. Neon's review estimated 3-5 build days ([[notes/decisions/advisor/v3_caps_review_neon|Neon caps review]]). The v3.1 build plan then left it out of scope. Neon's plan places it after v3.1 "if Arcana packs are underused".

**How it will be judged.** Not yet written. By the project's usual rule it needs a one-page hypothesis before launch and the V3_DEV readout after ([[notes/map/Evaluation blocks|Evaluation blocks]]).

Sources: [[notes/decisions/v3/decisions|decisions.md]] rows "v3.1 scope" and "D-caps", [[notes/decisions/v3/v31_tests/hypothesis|the tests L and S hypothesis]] (the owner's 16 Dec words), [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] (out of scope, section 1 facts), [[notes/decisions/advisor/v3_31_deepdive_council_neon|Neon council review]] (the pack and Tarot counts), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 1 and Week 4.
