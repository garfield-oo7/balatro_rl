# shop26 (Round 26): questions for the owner and the answers

Planning thread. Times in SGT. One row per question; the answer and the rule taken from it.

## Before Round 26's question round (19 Nov 2026)

| # | Question | Options | Recommendation | Owner's answer | Rule taken |
|---|---|---|---|---|---|
| 0a | What form joker order takes in training (asked by the training review, 19 Nov) | (a) AO as a free automatic reorder at each shop exit in training; (b) learned swaps with a cap, no step cost, no undo of the last swap | (a), with (b) as the follow-up | (a) (19 Nov; `notes/research/training_review_2026-11-19/owner_decision_joker_order.md`) | AO runs inside training as a scripted step; never a reward term |
| 0b | The owner, after the copy-joker facts (about 14:05 SGT): "how can we prioritize buying good jokers like a blueprint which are very necessary sometimes to win games ... re-ordering jokers was so important to begin from because that is a fundamental part of the game". Then: ask the advisor what it would do and to review everything; "I think this has been a big mistake" | - | - | - | Built-in advisor consulted (`rust_port/advisor/shop26_builtin_advisor_2026-11-19.md`); post-mortem goes into the plan |
| 0c | Should shop26's goal widen from "reorder jokers in training" to "get the agent to learn what copy jokers are worth, buying included"? | A. Yes: the reorder in training stays as one part; the plan is redesigned around buying and comes back after the buy-probability measurement. B. No: keep shop26 as the reorder alone | A | **A: "yes do this, this is the main priority now"** (19 Nov, about 14:20 SGT) | shop26's goal is that the agent learns the value of copy jokers (buying, keeping and order). AO in training is one component. No reward terms. This is the project's main priority |
