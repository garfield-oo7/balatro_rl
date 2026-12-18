# Council brief: Verdant Leaf, keep or sell (19 Dec 2026)

You are one seat of a three-seat council (Gemini 4 Neon, GPT-6.3-Astra, Opus 5.5). Work alone and **read-only**: write
only your output file (below); edit, commit or launch nothing. At most 2 cores of small diagnostics. You may run the
teacher and `notes/decisions/v3/bu_bc_ppo/verdant_branch.py` on scratch deals 1452000-1459999 only, output under
`/tmp`. Never play a trained network, never touch 1401000-1401999 or any evaluation block.

Worktree: `/Users/garfield007/.t3/worktrees/balatro_rl/bu-bc-ppo-b6bd0b73050c69e1` (branch `bu-bc-ppo`, head
`a81b4ef1`). Python `.venvs/py-j130/bin/python`. Pinned engine source (read-only clone at 02635fb9):
`/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-bu-bc-ppo-b6bd0b73050c69e1/a3537a2c-574e-45e8-8f2b-bb13fb4dec9b/scratchpad/jd_src`.

## The owner's point

"It is not necessary to sell jokers for Verdant Leaf. If you are able to score well without selling jokers, sometimes
the score is just dependent on the jokers itself. I hope this behaviour can be learnt as well." The project rule: no
script may play any part of the game; the network learns every decision (`AGENTS.md`, "The network learns
everything"). The rule teacher (`scripts/bu_teacher.py`) is offline only: it labels demonstration games for behaviour
cloning and never plays in training or evaluation.

## Facts so far (verify them)

- Verdant Leaf (Ante 8 showdown boss) debuffs every playing card, not jokers (`jd_src/crates/jackdaw-core/src/blind.rs:250`);
  selling any joker disables it (`jd_src/crates/jackdaw-core/src/shop.rs:338-350`).
- The agent's score menu (`obs["menu"]`, its own observation) already scores the debuffed cards: on three Ante 8 boards
  the debuff cost 7-9% of the best hand, selling one joker 35-75%.
- Paired replay of 37 teacher games at Verdant Leaf (`notes/decisions/v3/bu_bc_ppo/verdant_branch.py`, results
  `verdant_branch.json`, write-up `teacher_dev.md` last section): wins of 37: judge 25, never sell 22, sell only if the
  menu's best hand times hands left is short 17, always sell one joker 13. judge vs always 12-0, vs if_needed 8-0, vs
  never 4-1.
- "judge" (`bu_teacher.py`, `Teacher._verdant_sell` and `Scorer.best_now`): at each hand decision while the boss is
  active, sell the joker whose sale gives the highest best-play score on the current hand, but only if that beats
  keeping all jokers with the debuff.
- The swarm brief read A2's "78/80 Verdant Leaf no-sell" as a failure:
  `/Users/garfield007/.t3/userdata/providers/antigravity/ac0a3dfd6dddb20962cecff6ee5fe65e19d3923be20e52c5ab52ff877f7e4c32/antigravity-acp/brain/4cab6b99-5b51-4747-a787-a25930c35644/scratch/bu_swarm_brief.md`.

## Questions

1. **The teacher's rule.** Is "judge" sound as an offline labelling rule? Try to refute it: flaws in comparing only the
   current hand, in when it fires (every decision, not only the first), in which joker it sells, in hidden-information
   use (the scorer injects a copy of the live snapshot; check that only the menu is read), and in the paired test (37
   games, rules evaluated on the same games that chose them). Propose a better rule only with evidence.
2. **Can PPO learn it with no script, on untouched obs v3?** What the network sees here (the active boss in `v3`,
   the debuffed menu, joker rows, whether SellJoker is legal during hand play), what it cannot see (the score after a
   sale), how often the state occurs in training (Ante 8 showdown, one of five showdown bosses), and the credit
   assignment. Cite the obs code (`native/crates/balatro_native/src/obscompat.rs`, `public.rs`, `menus.rs`) and the
   mask. Say whether anything should change, and if so, whether it adds a script (forbidden) or only information (an
   obs change is the owner's call and would break the frozen fast trainer).
3. **Does this change the Path 2 recommendation** (option A, a pure-PPO control first; `bu_bc_ppo_decision_brief.md`)?

Return per question: a verdict, the strongest argument against your own answer, and file:line evidence for every
factual claim. Plain language: the owner is new to RL. No style nits.

Output file (only this):
- Neon: `notes/decisions/advisor/verdant_council_neon.md`
- Astra: `notes/decisions/advisor/verdant_council_astra.md`
- Opus: `notes/decisions/advisor/verdant_council_opus.md`
