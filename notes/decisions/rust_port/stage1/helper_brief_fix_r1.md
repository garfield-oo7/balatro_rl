# Helper brief: Stage 1 council round 1 fixes (obs exactness, G12-obs reproducer, harness, install_game)

Opus 5.5 helper on the jackdaw Rust 0.2.3 port. Worktree `/home/lostcase/.t3/worktrees/balatro_rl/jackdaw-rust-upgrade`.
You may edit `scripts/obs_compat.py`, `tests/test_rs_*.py`, and write under `notes/decisions/rust_port/stage1/fix_r1/`. No
commits, pushes, installs. At most 1 core (`taskset -c 5`, `OMP_NUM_THREADS=1`); Mac allowed for batches (`ssh mac`, see
`notes/decisions/rust_port/mac_setup.md`). Never game seeds 100000-100299 or 200000-200029. No sub-agents. If the harness
refuses a write, put the text in your final reply.

## Read

`notes/decisions/advisor/rust_port/stage1_sol.md` (objections 1, 3, 4, 5), `notes/decisions/rust_port/stage1.md`,
`stage1/classify/report.md` (G12-obs section), `stage1/build/notes_7.md`, the code and tests.

## Tasks

1. **Obs exactness (Sol objection 1, BLOCKING).** `scripts/obs_compat.py:184-190` rebuilds [226] and [234] from
   `_unlog(v[223]) * _unlog(v[224])`, which is lossy (Sol's in-memory reproducer: 761,266 vs 761,265). Compute the best
   hand's base chips and mult exactly as 42404f6's encoder does (installed `py-42404f6` `jackdaw/env/observation.py:870-904,
   949-956`: from the hand type and its level), from exact engine inputs (Rust `Game` hand levels / `game_state()` /
   `to_dict()` at most once per step where needed; say what you read and its cost). Replace the self-referential oracle in
   `tests/test_rs_obs_compat.py:107-116` with the original integer calculation, add Sol's boundary case as a regression, and
   one through a real pack-opening observation if reachable. Audit the rest of `obs_compat.py` for any other inverse of a
   lossy feature and fix it the same way. Rerun the lockstep and the 2,251 transferred-state observation gates.
2. **G12-obs reproducer (Sol objection 3, BLOCKING).** Build a small transferred-state reproducer for deeper tape 710035
   b218_a640 t=21 -> 22 (Luchador sold at blind select after a beaten boss) with test-local class B (empty blind outside a
   round) and class C (chips 0 outside a round) normalization, audited (state exactly which fields it changes and why each
   is a Stage 0 convention), showing obs [123] 1 on 42404f6 and 0 on Rust without the spurious round transition, with a
   control. Lua lines: blind.lua:276-344, card.lua:2355-2359.
3. **Harness (Sol refinement 4).** If cheap, fold `stage1/classify/scan.py`'s continue-after-divergence matched diff into
   the strict test so new classes inside ungated stretches are labelled too, with a planted-new-class negative control;
   otherwise write it as a Stage 3 obligation with the design. Do not weaken the existing strict checks.
4. **`install_game` (Sol refinement 5).** Reset every episode counter (`_blinds`, `_agent_steps`, `_action_counts`,
   `_episode_blinds_beaten`, inner step count) or enforce a fresh env, with a test that installs after real steps.

Keep all tests green (`JRU_P1_STRICT=1`). Output: `stage1/fix_r1/notes.md` (changes, tests, results, commands). Final reply:
10 lines.
