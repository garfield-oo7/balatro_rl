# Council review, round 3: the jackdaw Rust porting plan (balatro_rl)

You are one of two independent reviewers (the other is a different model, working in parallel with the same brief). The stage passes only when both of you say AGREE with no open objection. Be concrete; every objection must cite file:line or a command you ran.

## Context
balatro_rl trains a MaskablePPO agent to win Balatro (Red Deck, White Stake) in the `jackdaw` simulator. The owner (new to RL) decided on 8 Nov 2026 to move from jackdaw 42404f6 (old Python engine, pinned in requirements.txt:9) to upstream Rust jackdaw 0.2.3, and set these rules:
- "Make sure everything is ported over one to one": wrappers, scripts, shop C and its valuation, the lookahead, the observation and action layouts, the reward, the evaluation and the tests move with the same behaviour, proven by parity checks. The only allowed differences: game-rule fixes Rust jackdaw already has (e.g. Spectral M1-M5, notes/upstream/jackdaw_spectral_fixes.md), each listed and explained, plus one deliberate improvement: Aura gets a choosable target (one action per editionless hand card, in hand and in packs).
- Every stage is reviewed by two reviewers in parallel; council agreement replaces owner approval for the plan; main switches to Rust only after the full port and its parity checks pass the council. Questions that genuinely need the owner go to the owner.
- Spectral v1 needs (pack-card identity, held-consumable observation, targeted pick/use actions, masking Ectoplasm) are follow-on, not the core port.

## Read (repo root /home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade, branch jackdaw-rust-upgrade)
- The plan under review: notes/decisions/advisor/jackdaw_rust_upgrade_plan.md, now **v3** (v1 at commit 1e35014, v2 at 6ed4082; `git diff 6ed4082 -- notes/decisions/advisor/jackdaw_rust_upgrade_plan.md`). Section 13 answers round 1, section 14 answers round 2.
- Round 2 reviews: notes/decisions/advisor/council_r2_sol.md (Sol: OBJECT, 5) and notes/decisions/advisor/council_r2_opus.md (Opus: AGREE WITH CHANGES, 6). Read BOTH.
- **This is the last council round.** Any objection you still hold after it goes to the owner as a question. So separate clearly: blocking objections (the plan cannot be frozen) vs refinements the build stages can settle under the plan's own gates (non-blocking).
- Round 1 reviews: notes/decisions/advisor/council_r1_sol.md (Sol: OBJECT, 11) and notes/decisions/advisor/council_r1_opus.md (Opus: AGREE WITH CHANGES, 7). Read BOTH, not only your own.
- Coordinator checks since round 1 (campaign log rows): exact bounds by board edit verified (rust_upgrade_023/verify_r1.py: low 13, high 318, live 78); same first deal on both engines (deal_py.py / deal_rs.py, 8/8 cards); Psychic one-card preview 0 on Rust (verify_v2.py). Coordinator decisions: port everything (no cuts); allowed differences only named Rust rule fixes and Aura; no residual passes a gate (blocks, becomes an owner question); remaining owner questions only retrain scope and new upstream filings. Coordinator check after round 2: _passives returns (hand_size, probabilities) only (scripted_shop.py:124-136); 42404f6 sampler numpy default_rng seeded at reset (gymnasium_wrapper.py:72,238,254).
- The facts it rests on: notes/decisions/jackdaw_rust_upgrade_facts.md, raw outputs notes/decisions/rust_upgrade_023/. Note the coordinator has accepted two plan corrections to the facts: the `_MASK_TABLE` IndexError is a real blocker for 640 slots (gymnasium_wrapper.py on upstream dev lines 358, 382, 487-490 call the base env's action_masks), and the empty-hand board route works (rust_upgrade_023/board_check.py: refilled hand scores as dealt).
- Earlier decision: notes/decisions/advisor/rust_port_decision.md. Campaign log: notes/decisions/jackdaw_rust_upgrade_campaign.tsv. Project rules: AGENTS.md, notes/decisions/handoff.md.
- Code: scripts/ (balatro_wrappers.py, pure_score.py, scripted_shop.py, baselines.py, honest_view.py, shop_view.py, shop_head.py, discard_menu.py, hand_features.py, reevaluate.py), tests/.
- Upstream source, read only: `git -C /home/lostcase/personal_projects/jackdaw-balatro show upstream/dev:<path>` (never switch, commit to or modify that checkout). Venvs: Rust 0.2.3 `~/.cache/jdvenvs/py-rust023/bin/python`; Python 42404f6 `~/.cache/jdvenvs/py-42404f6/bin/python`.

## Questions to answer
0. For each round-1 objection (yours and the other reviewer's): is it resolved by v2? Answer per objection: RESOLVED / PARTLY (what is missing) / NOT RESOLVED.
1. Is the plan a faithful one-to-one port under the owner's rule? List every place it changes behaviour beyond the allowed differences (e.g. the bounds interim in section 3, the scope cuts in decision 5, per-board RNG correlation, masking action types 21/22, preview_play raising on refused selections). For each: is it unavoidable on 0.2.3, and if so is it correctly listed; if avoidable, what would make it one-to-one?
2. Is the hypothetical-state route (section 3) correct and faithful: no peeking at future RNG, deck/tally fidelity, face-down handling? Are the parity checks (section 5) strong enough to prove one-to-one when no seed plays the same game across engines?
3. Env layer (section 4): is the Python-table path via a composition adapter right; are the required fixes complete?
4. Stages and gates (section 2), retrain chain (section 6), version break and reporting (section 7), install (section 8), Spectral/Aura (section 9), upstream (section 10): any errors, gaps or missing tests?
5. Which of the plan's six "Decision needed" items still need the owner, given the owner's rules above, and which the council can settle? Give your answer for each.
6. Verdict: AGREE (plan can be frozen as is), AGREE WITH CHANGES (list exact changes; you would agree once they are made), or OBJECT (list blocking objections).

## Limits
Read-only: do not edit any repo file except your output file; do not commit; do not modify the upstream checkout. Small diagnostics only, at most 1 core (`taskset -c 6` or 7), check `uptime` first (other projects load this box). Never use game seeds 100000-100299 (panel) or 200000-200029 (pilot); notes/decisions/rust_speed_bench/bench_py.py defaults to 100000, do not run it unchanged. No training, no panels, no reevaluate.py, no scripted_shop.py --record. No reward-shaping ideas. Do not file anything upstream.

## Output
Write your review to OUTPUT_PATH (sections: Verdict; Objections (numbered, each with evidence and the exact change you want); Answers to questions 1-5; What you verified). Reply with the verdict and the numbered objections in under 40 lines.
