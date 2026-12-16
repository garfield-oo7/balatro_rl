---
tags: [concept]
---
# Entity network

**Used by:** [[notes/map/v3-1|v3.1]]. **Compared with:** the flat network of [[notes/map/v3-0|v3.0]], [[notes/map/Ablation A|Ablation A]] and [[notes/map/Ablation A2|Ablation A2]]. Hub: [[notes/map/Concepts|Concepts]].

An entity network treats the game as sets of objects: hand cards, jokers, consumables, shop items and pack cards. One small shared network reads every object of a kind. What it learns about a joker in slot 2 then also applies in slot 5, and an extra joker adds one more row, not new weights. Each set is then summed, maxed and pooled with one attention step into a fixed-size summary.

The earlier v3 network flattened every input into one long list of about 12,400 numbers, 11,520 of them [[notes/map/Scored menu|menu]] numbers. Its critic already pooled the shop items and held jokers, a first small step toward this design. v3.1's main body reads about 1,400 numbers and takes no menu numbers. The menu still adds a bias to each action's score.

The cost is speed. At the speed check 10 minutes after launch, v3.1 ran at about 400 to 440 steps per second per copy. A2's flat network ran at 605 to 633 at the same check. Over the whole 30M steps v3.1 averaged 389 to 391 steps per second against A2's median of 736, so the same 30M steps cost about 1.7 times A2's wall time. It is the smaller network, 1.64M parameters against 2.16M.

**The result so far.** In its one test the entity network lost badly, 80 wins of 3,000 against A2's 408 ([[notes/map/v3-1|v3.1]]). No bug was found. Two design suspects are being tested one at a time: [[notes/map/Latent growth|Latent growth]] and [[notes/map/Shop context|Shop context]].

In v3.1 the actor and the critic each have their own encoders, so they do not share gradients. Every encoder output passes through a LayerNorm, and pack cards share the hand-card encoder. Both came from the council's review ([[notes/map/Councils and reviews|Councils and reviews]]).

Sources: [[notes/decisions/v3/v31/hypothesis|v3.1 hypothesis]], [[notes/decisions/v3/v31/build_plan|v3.1 build plan]] section 3, [[notes/decisions/v3/build_plan|v3.0 build plan]] (pooled critic), [[notes/decisions/v3/v31/kl_analysis/README|KL analysis]] (input counts), the v3.1 and A2 launch logs (speed), [[notes/decisions/v3/ADVICE|ADVICE.md]] section 1 (Change #2).
