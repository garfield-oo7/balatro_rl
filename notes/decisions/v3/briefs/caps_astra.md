Independent review, read-only. You are reviewing one design decision for a reinforcement-learning project that trains a network to play Balatro (Red Deck, White Stake). Do not edit any tracked file; write only your output file (path at the end).

Repository: /home/lostcase/.t3/worktrees/balatro_rl/v3-build-10547085191444df (branch v3-build). The owner's principle for this reset: the network makes every decision itself; no script chooses moves (one exception, a joker-reorder rule at shop exits). Training: MaskablePPO (sb3-contrib 2.9.0) on a Rust env, 8 envs x n_steps 1024 = 8,192 steps per rollout, batch 2,048, 5 epochs; three training copies run side by side on a MacBook (M5 Pro, 15 CPU cores, 24 GB RAM, CPU only), nights only, about 8.5 h per night, about 30M steps per copy planned. Evaluation runs a Python route that must match the Rust env exactly.

The decision: how the action space and the shop/pack "row" descriptions should be sized for v3.0, given measurements that the planned sizes overflow.

Read first:
- notes/decisions/v3/p0/report.md (the measurements; scripts beside it) — the facts.
- notes/decisions/v3/ADVICE.md (the accepted plan; see lines 61-69 on N_ROWS 192 and target features, line 69 on two-step factored targeting planned for v3.1, line 234 on memory risk).
- notes/decisions/v3/build_plan.md sections 2.2 and 2.6 (the planned v3 shop rows: row i = action-table entry i in shop/pack phases, 93 columns; and the policy).
- notes/decisions/advisor/astra_v3_review_2026-12-12.md (an earlier independent review; its launch-blocker items 2 and 6 concern this).
- Code: scripts/shop_head.py (the shop head scores the first n_rows action indices from their rows; indices past n_rows get logit -1e8), scripts/slot_head.py (the hand-play head assumes PlayHand/Discard combos sit at fixed indices 0..435 for hands of up to 8 cards), native/crates/balatro_native/src/table.rs:32,75-83,123-210 (enumeration; per-consumable combo budget 218; the whole table is subsampled to A entries when longer), scripts/v3_policy.py, scripts/v3_shapes.py.

Facts in short (verify against the report): with the planned 192 shop rows, 101 of 399 natural Mega Arcana packs on an 8-card hand need more than 192 rows (median 139, max 341); constructed worst cases without Showman reach 410-521 rows, with Showman 652-745. With the planned 640-entry action table, holding two suit Tarots plus two jokers in hand play gives 642 entries; the table is then subsampled, dropping some PlayHand/Discard entries and shifting the indices the hand-play head relies on; with 5 jokers, 3 held targeting Tarots need 744 entries and 4 need 837.

Options on the table (evaluate each on its merits; you may propose a better one):
(a) Raise the caps for v3.0, e.g. a few hundred shop rows (some value between 384 and 768) and about 1,024 actions, possibly storing the shop rows at reduced precision (float16) in the rollout buffer to save memory.
(b) Keep 192 rows and 640 actions as the accepted plan says, and only count overflows.
(c) Build two-step factored targeting now (pick the consumable/pack card first, then its target cards), which the plan had deferred to v3.1; estimated 2-3 extra build days before the first training night.

Questions to answer:
1. For each option: what the network can and cannot choose, effect on learning (credit assignment, exploration, gradient noise of many near-duplicate rows), risks of silent bugs, and memory/speed per training copy (compute the rollout-buffer memory for the observation keys yourself from the shapes; SB3's DictRolloutBuffer stores every obs key at its space dtype for n_steps x n_envs; also consider the per-minibatch forward cost of the shop head over rows).
2. Is float16 storage of the shop rows safe (columns hold one-hots, log costs, a raw integer key id up to a few hundred, card features in [0, 1])? Any SB3 pitfalls?
3. Is there a fix for the 640-action hand-play overflow that does not move the play/discard indices (e.g. a larger A only, or a guaranteed play/discard prefix before any subsample)?
4. Your recommendation for v3.0 with concrete numbers, and what must be measured on the first Mac night to confirm it (with pass/fail thresholds).

Be concrete; cite file:line for code claims; mark estimates as estimates. Report blockers and substantive points only; no style comments. Keep it under 120 lines.

Write your answer to notes/decisions/advisor/v3_caps_review_astra.md and end with a 5-line summary in your final message.
