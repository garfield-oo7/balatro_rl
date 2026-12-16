# Council brief: build plan for the card choice and card order arms (16 Dec 2026)

Goal: the project (balatro_rl: a Balatro RL agent, MaskablePPO on the jackdaw Rust engine) wants the network to make
every in-game choice itself, including which hand cards a Tarot targets, the order played cards score in, the order
of cards kept in hand, and the joker order. The owner retired the scripted joker reorder (AO) and asked for five arms
on the base recipe A2: a no-AO baseline B, and four treatments T (Tarot targets in steps), O (ordered play), M (hand
moves in steps) and J (joker moves in steps). Your job: review the build plan before any code is written.

Read, in this order (all in `notes/decisions/v3/two_step_tarot/` of the worktree
`/Users/garfield007/.t3/worktrees/balatro_rl/a2-two-step-tarot-cfa6d62d2c14528c`):
1. `build_plan.md` (the plan; its last section lists the four questions to answer first)
2. `move_share.md`, `joker_survey.md`, `scripted_play_audit.md` (measured and surveyed inputs)
3. `code_survey.json` (six code readers and a critic, with file:line evidence) as needed
4. The code itself: `native/crates/balatro_native/src/` (table.rs, native.rs, obscompat.rs, shop.rs), `scripts/`
   (compat_env.py, balatro_wrappers.py, v3_policy.py, slot_head.py, train_ppo_baseline.py, v3_eval.py,
   rust_scripted_shop.py, joker_order_layer.py), and the read-only jackdaw copy at
   `~/personal_projects/balatro_rl/jobs/v3a2/run/native/third_party/jackdaw/crates/jackdaw-core/src/`.

Report **blockers only** (owner rule, AGENTS.md "No Sol reviews"): a problem that would waste a night of compute,
make a result untrustworthy, or make the plan unbuildable as written. For each: the problem, the evidence (file:line
or a measurement), and the smallest fix. Then answer the plan's four council questions in one or two sentences each,
and give a score out of 10 for "build as written".

Rules: read-only. Do not edit or commit any file except your report. Do not run training or evaluation. Do not touch
`jobs/` except to read. Another job trains on this Mac tonight: any probe must be tiny (one core, under two minutes).
Label every claim you did not verify against code or data as unverified. Keep the report under 120 lines.
